"""Report-support tables from stored rows only (code-agent brief, 2026-09-28).

Post-hoc descriptive. No hydraulic solve, inference, refit or rerun. Every
number is computed at run time from a retained file whose SHA-256 is recorded
in the package ``manifest.json``. Existing result packages are read-only; the
single output package is ``results/additional_report_figures/report_support_20260928/``.

Uncertainty uses the retained hierarchy of ``research_pipeline.hierarchical_bootstrap``
(``build_nested_index`` / ``resample_indices``; B = 2,000, seed 20260802,
state -> case -> (sigma, repeat)), applied within each displayed group as the
SNR derivation and the wrap-up did. Estimators are paired: both are resampled
with identical draws because their frames share sorted trial keys.

Approved deviation (Kevin, 2026-09-28): the run environment pins CPython
3.12.10, NumPy 2.5.1 and SciPy 1.18.1 but may run on Linux rather than the
Windows representation-study interpreter. The manifest records the platform.

Run from the repository root::

    python scripts/representation_study/candidate_density/report_support.py
"""
from __future__ import annotations

import argparse
import ast
import hashlib
import json
import platform
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import scipy

ROOT = Path(__file__).resolve().parents[3]
if str(ROOT / "scripts") not in sys.path:
    sys.path.insert(0, str(ROOT / "scripts"))

from research_pipeline.hierarchical_bootstrap import (  # noqa: E402
    build_nested_index,
    hierarchical_bootstrap,
    resample_indices,
)

OUT = ROOT / "results/additional_report_figures/report_support_20260928"
CD = ROOT / "results/candidate_density"
SNR = CD / "snr_detectability_20260926_v2"
P178 = CD / "candidate_density_20260921"
FOLLOWUP = CD / "candidate_density_followup_20260923"
SENSOR = CD / "sensor_count_20260926"
WRAPUP = CD / "candidate_density_wrapup_20260926_v2"
REPRESENTATION = ROOT / "results/representation"
NETWORK = ROOT / "data/network_design/titahi_bay_gloaming_hill"

INPUTS = {
    "snr_trials": SNR / "05_analysis/trial_rows.csv",
    "snr_accuracy_by_snr": SNR / "05_analysis/accuracy_by_snr.csv",
    "snr_noiseless": SNR / "05_analysis/noiseless_accuracy.csv",
    "snr_bin_edges": SNR / "05_analysis/bin_edges.json",
    "snr_bin_support_v3": SNR / "06_figures_v3/snr_bin_support.csv",
    "snr_delivery_verification": SNR / "07_verification/delivery_verification.json",
    "snr_inference_verification": SNR / "07_verification/validated/inference_verification.json",
    "snr_g_head": SNR / "01_g_head/verdict.json",
    "sensor_trials": SENSOR / "trial_rows.csv",
    "sensor_subsets": SENSOR / "subsets.csv",
    "sensor_manifest": SENSOR / "manifest.json",
    "p178_cases": P178 / "04_inference_pool178/case_results.csv",
    "p178_run_complete": P178 / "04_inference_pool178/RUN_COMPLETE.json",
    "p178_candidate_columns": P178 / "01_sensitivity_pool178/candidate_columns.csv",
    "p178_a1": P178 / "08_posthoc_blindspot/a1_primary_claim_location_sensitivity.csv",
    "coverage_burden_curve": P178 / "06_tables/set_coverage_burden_curve.csv",
    "followup_trials": FOLLOWUP / "03_inference/trial_rows.csv",
    "followup_manifest": FOLLOWUP / "03_inference/manifest.json",
    "wrapup_tie_intervals": WRAPUP / "tie_trial_intervals.csv.gz",
    "e5_nonlinear_tractability": REPRESENTATION / "e5_rungs_clean_20260921/figures/tables/nonlinear_tractability.csv",
    "e5_rungs_clean_manifest": REPRESENTATION / "e5_rungs_clean_20260921/manifest.json",
    "e5_linear_rerun_summary": REPRESENTATION / "e5_rerun_noisebank_20260916/1F_linear/1F_linear_summary.json",
    "e5_forward_map_gate": REPRESENTATION / "e5_20260915/e5_forward_map_gate.json",
    "sensitivity_validation_summary": NETWORK / "sensitivity_validation/validation_summary.json",
    "study_config_source": ROOT / "scripts/representation_study/config.py",
    "nonlinear_estimation_source": ROOT / "scripts/research_pipeline/nonlinear_estimation.py",
}

B = 2000
SEED = 20260802
CONFIDENCE = 0.95
HEADLINE = (0.05, 0.10, 0.20)
HEADLINE_SIGMA_MM = 0.1
TINY = (0.001, 0.002)
COLLAPSE_M3S = 1e-9
SENSOR_TRUTHS = frozenset({"PN0019", "PN0048", "PN0466", "PN0520"})
METHODS = ("linear_nearest_signature", "nonlinear_one_sparse")
METRICS = ("top1", "top3", "top5", "top10", "within500")
#: Reporting bands are unions of the stored SNR bins; each edge must be a bin edge.
SNR_BANDS = (("snr_lt_0.5", 0.0, 0.5), ("snr_0.5_to_5", 0.5, 5.0), ("snr_5_to_10", 5.0, 10.0),
             ("snr_10_to_50", 10.0, 50.0), ("snr_ge_50", 50.0, np.inf))
#: Unit conversion convention for sigma in pascals (not evidence): fresh water, standard gravity.
RHO_WATER = 1000.0
G_STANDARD = 9.80665
POSTHOC = "post-hoc descriptive"


class AssertionFailure(RuntimeError):
    """A brief definition, control total or gate did not hold: the run stops."""


def require(condition, name: str, **details) -> None:
    if not bool(condition):
        raise AssertionFailure(f"{name}: {json.dumps(details, default=str)}")


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def rel(path: Path) -> str:
    return path.resolve().relative_to(ROOT).as_posix()


def environment_gate() -> dict:
    versions = {"python": platform.python_version(), "numpy": np.__version__, "scipy": scipy.__version__,
                "pandas": pd.__version__}
    require(versions["python"] == "3.12.10" and versions["numpy"] == "2.5.1" and versions["scipy"] == "1.18.1",
            "environment", **versions)
    require(".venv" not in Path(sys.prefix).parts, "refuse_repository_venv", prefix=sys.prefix)
    return {**versions, "platform": platform.platform(), "executable": sys.executable,
            "approved_deviation": ("Kevin 2026-09-28: pinned CPython/NumPy/SciPy versions may run outside the "
                                   "Windows representation-study interpreter; platform recorded here")}


def source_constant(path: Path, name: str):
    """Read a module-level or dataclass-default literal from source without importing it."""
    tree = ast.parse(path.read_text(encoding="utf-8"))
    for node in ast.walk(tree):
        if isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name) and node.target.id == name:
            value = node.value
            if isinstance(value, ast.Call):
                return {kw.arg: ast.literal_eval(kw.value) for kw in value.keywords}
            return ast.literal_eval(value)
        if isinstance(node, ast.Assign) and any(isinstance(t, ast.Name) and t.id == name for t in node.targets):
            return ast.literal_eval(node.value)
    raise AssertionFailure(f"constant {name} not found in {rel(path)}")


# --------------------------------------------------------------------------- bootstrap
def bootstrap_indices(frame: pd.DataFrame) -> list[np.ndarray]:
    """Draw B hierarchical resamples: state -> case -> (sigma, repeat), seed 20260802.

    Identical to ``wrapup_density.bootstrap_weights``: the retained module's
    tree and resampler with scenario = case and replicate = (sigma, repeat).
    """
    block = frame.reset_index(drop=True)
    tree_frame = pd.DataFrame({
        "state_id": block["state_id"].to_numpy(),
        "scenario_id": block["case_id"].to_numpy(),
        "replicate_id": block["sigma_mm"].astype(str).to_numpy() + "|" + block["replicate"].astype(str).to_numpy(),
    })
    tree = build_nested_index(tree_frame)
    rng = np.random.default_rng(SEED)
    return [resample_indices(tree, rng) for _ in range(B)]


def weights(indices: list[np.ndarray], n: int) -> np.ndarray:
    return np.vstack([np.bincount(index, minlength=n) for index in indices]).astype(float)


def ci(draws: np.ndarray) -> tuple[float, float]:
    finite = draws[np.isfinite(draws)]
    if finite.size == 0:
        return float("nan"), float("nan")
    alpha = (1.0 - CONFIDENCE) / 2.0
    return float(np.quantile(finite, alpha)), float(np.quantile(finite, 1.0 - alpha))


def mean_with_ci(w: np.ndarray, values: np.ndarray, mask: np.ndarray | None = None) -> tuple[float, float, float]:
    """Ratio estimator sum(w*v*m)/sum(w*m); mask defaults to all rows."""
    values = np.asarray(values, dtype=float)
    mask = np.ones_like(values) if mask is None else np.asarray(mask, dtype=float)
    denominator = w @ mask
    with np.errstate(invalid="ignore", divide="ignore"):
        draws = (w @ (values * mask)) / denominator
    draws[denominator == 0] = np.nan
    point = float((values * mask).sum() / mask.sum()) if mask.sum() else float("nan")
    low, high = ci(draws)
    return point, low, high


def statistic_with_ci(indices: list[np.ndarray], values: np.ndarray, function) -> tuple[float, float, float]:
    values = np.asarray(values, dtype=float)
    if values.size == 0:
        return float("nan"), float("nan"), float("nan")
    draws = np.array([function(values[index]) for index in indices])
    low, high = ci(draws)
    return float(function(values)), low, high


def check_bootstrap_equivalence(frame: pd.DataFrame, column: str) -> dict:
    """The weight shortcut must equal a direct ``hierarchical_bootstrap`` call."""
    block = frame.reset_index(drop=True)
    direct_frame = block.assign(scenario_id=block["case_id"],
                                replicate_id=block["sigma_mm"].astype(str) + "|" + block["replicate"].astype(str))
    direct = hierarchical_bootstrap(direct_frame, lambda f: f[column].mean(), n_resamples=B,
                                    confidence=CONFIDENCE, seed=SEED)
    w = weights(bootstrap_indices(block), len(block))
    point, low, high = mean_with_ci(w, block[column].to_numpy())
    difference = max(abs(point - direct.point_estimate), abs(low - direct.ci_low), abs(high - direct.ci_high))
    require(difference < 1e-12, "bootstrap_shortcut_equals_hierarchical_bootstrap", difference=difference)
    return {"column": column, "n_rows": len(block), "max_abs_difference": difference}


# --------------------------------------------------------------------------- loading
def truth_type(node_ids: pd.Series) -> np.ndarray:
    return np.where(node_ids.isin(SENSOR_TRUTHS), "sensor_node", "non_sensor")


def load_sensor_set() -> list[str]:
    subsets = pd.read_csv(INPUTS["sensor_subsets"])
    anchor = subsets[(subsets.sensor_count == 12) & (subsets.subset == 0)]
    require(len(anchor) == 1, "sensor_set_row_12_0")
    sensors = json.loads(anchor.sensor_node_ids.iloc[0])
    require(len(sensors) == 12 and len(set(sensors)) == 12, "sensor_set_size")
    return sensors


def load_snr() -> pd.DataFrame:
    frame = pd.read_csv(INPUTS["snr_trials"])
    require(len(frame) == 9504 and frame.groupby("estimator").size().to_dict() == dict.fromkeys(METHODS, 4752),
            "snr_accounting")
    require((frame.winner_gate_disposition == "ok").all(), "snr_all_winners_passed")
    frame["truth_type"] = truth_type(frame.true_parent_node_id)
    frame["correct"] = frame.top1.eq(1.0)
    return frame


def paired_blocks(frame: pd.DataFrame, keys=("case_id", "sigma_mm", "replicate")) -> dict[str, pd.DataFrame]:
    """Per-estimator frames in identical sorted key order (pairing requirement)."""
    blocks = {m: frame[frame.estimator.eq(m)].sort_values(list(keys)).reset_index(drop=True) for m in METHODS}
    require(blocks[METHODS[0]][list(keys)].equals(blocks[METHODS[1]][list(keys)]), "paired_estimator_keys")
    return blocks


def p178_tie_intervals(cases: pd.DataFrame) -> pd.DataFrame:
    """Seeded top-1 plus tie endpoints from the retained wrap-up tie intervals.

    The wrap-up file lists only P=178 trials whose truth sits in a tie block
    (rank_low < rank_high). Untied trials have one rank, so both endpoints equal
    the seeded value. Pessimistic top-1 = (rank_high == 1); optimistic = (rank_low == 1).
    """
    ties = pd.read_csv(INPUTS["wrapup_tie_intervals"], low_memory=False)
    ties = ties[ties.pool_size.eq(178)]
    require((ties.rank_low <= ties.rank_high).all(), "tie_interval_order")
    keys = ["case_id", "sigma_mm", "replicate", "estimator"]
    frame = cases.copy()
    frame["top1_seeded"] = frame.exact_location_correct.astype(bool).astype(float)
    frame["top1_low"] = frame["top1_seeded"]
    frame["top1_high"] = frame["top1_seeded"]
    primary = ties[ties.package.eq("primary")].set_index(keys)
    index = frame.set_index(keys).index
    hit = index.isin(primary.index)
    matched = primary.reindex(index[hit])
    frame.loc[hit, "top1_low"] = (matched.rank_high.to_numpy() == 1).astype(float)
    frame.loc[hit, "top1_high"] = (matched.rank_low.to_numpy() == 1).astype(float)
    require((frame.top1_low <= frame.top1_seeded).all() and (frame.top1_seeded <= frame.top1_high).all(),
            "p178_seeded_within_tie_interval")
    return frame


def followup_tie_intervals(trials: pd.DataFrame) -> pd.DataFrame:
    ties = pd.read_csv(INPUTS["wrapup_tie_intervals"], low_memory=False)
    ties = ties[ties.pool_size.eq(178) & ties.package.eq("followup")]
    keys = ["case_id", "sigma_mm", "replicate", "estimator"]
    frame = trials.copy()
    frame["top1_seeded"] = frame.predicted_parent_node_id.eq(frame.true_parent_node_id).astype(float)
    require((frame.top1_seeded == frame.true_location_rank.eq(1).astype(float)).all(), "followup_seeded_is_rank1")
    frame["top1_low"] = frame["top1_seeded"]
    frame["top1_high"] = frame["top1_seeded"]
    lookup = ties.set_index(keys)
    index = frame.set_index(keys).index
    hit = index.isin(lookup.index)
    matched = lookup.reindex(index[hit])
    frame.loc[hit, "top1_low"] = (matched.rank_high.to_numpy() == 1).astype(float)
    frame.loc[hit, "top1_high"] = (matched.rank_low.to_numpy() == 1).astype(float)
    require((frame.top1_low <= frame.top1_seeded).all() and (frame.top1_seeded <= frame.top1_high).all(),
            "followup_seeded_within_tie_interval")
    frame["within500_seeded"] = frame.graph_distance_m.le(500).astype(float)
    return frame


# --------------------------------------------------------------------------- control totals
def control_totals(snr: pd.DataFrame, sensors: list[str]) -> dict:
    truth_sites = set(snr.true_parent_node_id)
    require(truth_sites & set(sensors) == SENSOR_TRUTHS, "sensor_node_truth_definition",
            observed=sorted(truth_sites & set(sensors)))
    headline = snr[snr.sigma_mm.eq(HEADLINE_SIGMA_MM) & snr.magnitude_fraction.round(6).isin(HEADLINE)]
    totals = {}
    for method, block in headline.groupby("estimator"):
        totals[method] = {"n": len(block), "top1_seeded": int(block.top1.sum()),
                          "top1_low": int(block.top1_low.sum()), "top1_high": int(block.top1_high.sum()),
                          "n_non_sensor": int(block.truth_type.eq("non_sensor").sum()),
                          "n_sensor_node": int(block.truth_type.eq("sensor_node").sum())}
    require(totals[METHODS[0]]["top1_seeded"] == 72 and totals[METHODS[0]]["n"] == 243, "control_linear_72_of_243",
            **totals[METHODS[0]])
    require(totals[METHODS[1]]["top1_seeded"] == 87 and totals[METHODS[1]]["n"] == 243, "control_nonlinear_87_of_243",
            **totals[METHODS[1]])
    for method in METHODS:
        require(totals[method]["n_non_sensor"] == 135 and totals[method]["n_sensor_node"] == 108,
                "control_truth_type_counts", method=method)
    return totals


# --------------------------------------------------------------------------- T-a
def group_metric_rows(block: pd.DataFrame, indices, metrics=METRICS) -> dict:
    w = weights(indices, len(block))
    row = {}
    for metric in metrics:
        for label, column in (("seeded", metric), ("low", f"{metric}_low"), ("high", f"{metric}_high")):
            point, low, high = mean_with_ci(w, block[column].to_numpy())
            row[f"{metric}_{label}"] = point
            row[f"{metric}_{label}_ci_low"] = low
            row[f"{metric}_{label}_ci_high"] = high
    return row


def describe(block: pd.DataFrame) -> dict:
    return {"n_trials": len(block), "n_sites": block.true_parent_node_id.nunique(),
            "n_states": block.state_id.nunique(), "n_cases": block.case_id.nunique(),
            "n_magnitudes": block.magnitude_fraction.nunique()}


def table_sensor_split_headline(snr: pd.DataFrame) -> pd.DataFrame:
    headline = snr[snr.sigma_mm.eq(HEADLINE_SIGMA_MM) & snr.magnitude_fraction.round(6).isin(HEADLINE)]
    rows = []
    for kind in ("all", "non_sensor", "sensor_node"):
        subset = headline if kind == "all" else headline[headline.truth_type.eq(kind)]
        blocks = paired_blocks(subset)
        indices = bootstrap_indices(blocks[METHODS[0]])
        for method in METHODS:
            block = blocks[method]
            for metric in METRICS:
                values = group_metric_rows(block, indices, (metric,))
                rows.append({"grid": "snr_detectability_20260926_v2", "sigma_mm": HEADLINE_SIGMA_MM,
                             "magnitudes": "0.05/0.10/0.20", "estimator": method, "truth_type": kind,
                             "metric": metric, **{k.replace(f"{metric}_", "", 1): v for k, v in values.items()},
                             **describe(block), "evidence_status": POSTHOC})
    return pd.DataFrame(rows)


# --------------------------------------------------------------------------- T-b / T-c / T-d
def bin_edges() -> list[float]:
    stored = json.loads(INPUTS["snr_bin_edges"].read_text(encoding="utf-8"))
    edges = [np.inf if value is None else float(value) for value in stored["edges"]]
    for _, low, high in SNR_BANDS:
        require(low in edges and high in edges, "snr_band_edges_are_bin_edges", low=low, high=high)
    return edges


def snr_groups(snr: pd.DataFrame):
    """Yield (group_label, group_kind, lower, upper, finite rows) for bins then bands."""
    edges = bin_edges()
    finite = snr[snr.snr_bin.ge(0)]
    for index in sorted(finite.snr_bin.unique()):
        yield f"bin_{index:02d}", "pooled_bin", edges[index], edges[index + 1], finite[finite.snr_bin.eq(index)]
    for label, low, high in SNR_BANDS:
        yield label, "band", low, high, finite[(finite.snr >= low) & (finite.snr < high)]


def table_sensor_split_snr(snr: pd.DataFrame) -> tuple[pd.DataFrame, dict]:
    rows = []
    for label, kind, low, high, group in snr_groups(snr):
        for truth in ("all", "non_sensor", "sensor_node"):
            subset = group if truth == "all" else group[group.truth_type.eq(truth)]
            if subset.empty:
                continue
            blocks = paired_blocks(subset)
            indices = bootstrap_indices(blocks[METHODS[0]])
            for method in METHODS:
                block = blocks[method]
                values = group_metric_rows(block, indices, ("top1", "within500"))
                rows.append({"snr_group": label, "group_kind": kind, "snr_lower": low, "snr_upper": high,
                             "truth_type": truth, "estimator": method, **values, **describe(block),
                             "evidence_status": POSTHOC})
    table = pd.DataFrame(rows)
    return table, reconcile_pooled_bins(table)


def reconcile_pooled_bins(table: pd.DataFrame) -> dict:
    """Pooled (all-truth) bin rows must reproduce the stored accuracy_by_snr.csv exactly."""
    stored = pd.read_csv(INPUTS["snr_accuracy_by_snr"])
    ours = table[table.group_kind.eq("pooled_bin") & table.truth_type.eq("all")]
    worst = 0.0
    for row in ours.itertuples():
        index = int(row.snr_group.split("_")[1])
        for metric in ("top1", "within500"):
            reference = stored[(stored.snr_bin == index) & (stored.estimator == row.estimator) & (stored.metric == metric)]
            require(len(reference) == 1, "stored_bin_row", bin=index, metric=metric)
            reference = reference.iloc[0]
            require(int(reference.n_trials) == row.n_trials, "stored_bin_n", bin=index)
            pairs = [("value", "seeded"), ("low", "low"), ("high", "high")]
            for stored_name, ours_name in pairs:
                for suffix in ("", "_ci_low", "_ci_high"):
                    left = float(reference[stored_name + suffix])
                    right = float(getattr(row, f"{metric}_{ours_name}{suffix}"))
                    if suffix:
                        right = min(max(right, 0.0), 1.0)  # stored CIs are clipped to [0, 1]
                    worst = max(worst, abs(left - right))
    require(worst < 1e-12, "reproduce_stored_accuracy_by_snr", max_abs_difference=worst)
    return {"compared_rows": int(len(ours)), "max_abs_difference": worst}


def table_snr_support(snr: pd.DataFrame) -> tuple[pd.DataFrame, dict]:
    rows = []
    for label, kind, low, high, group in snr_groups(snr):
        counts = group.groupby("estimator").size().to_dict()
        require(counts.get(METHODS[0]) == counts.get(METHODS[1]), "support_paired", group=label)
        block = group[group.estimator.eq(METHODS[0])]
        rows.append({"snr_group": label, "group_kind": kind, "snr_lower": low, "snr_upper": high,
                     "n_trials_per_estimator": len(block), "n_sites": block.true_parent_node_id.nunique(),
                     "n_states": block.state_id.nunique(), "n_magnitudes": block.magnitude_fraction.nunique(),
                     "n_sigma_levels": block.sigma_mm.nunique(),
                     "share_sensor_node_truths": float(block.truth_type.eq("sensor_node").mean()),
                     "n_sensor_node_trials": int(block.truth_type.eq("sensor_node").sum()),
                     "snr_min": float(block.snr.min()), "snr_max": float(block.snr.max()),
                     "sites": ";".join(sorted(block.true_parent_node_id.unique())), "evidence_status": POSTHOC})
    table = pd.DataFrame(rows)
    stored = pd.read_csv(INPUTS["snr_bin_support_v3"])
    # snr_bin_support.csv is per magnitude; its per-bin totals must match ours.
    totals = stored[stored.estimator.eq(METHODS[0])].groupby("snr_bin").n_trials.sum()
    ours = table[table.group_kind.eq("pooled_bin")]
    for row in ours.itertuples():
        index = int(row.snr_group.split("_")[1])
        require(int(totals.loc[index]) == row.n_trials_per_estimator, "support_matches_stored", bin=index)
    return table, {"bins_compared": int(len(ours)), "status": "matched per-bin totals of snr_bin_support.csv"}


def table_sensor_attractor(snr: pd.DataFrame, sensors: list[str]) -> pd.DataFrame:
    columns = pd.read_csv(INPUTS["p178_candidate_columns"])
    pool_ids = set(columns.parent_node_id)
    require(len(pool_ids) == 178, "pool_178", n=len(pool_ids))
    require(set(sensors) <= pool_ids, "sensors_in_pool")
    reference = len(sensors) / len(pool_ids)
    snr = snr.assign(predicted_is_sensor=snr.predicted_parent_node_id.isin(sensors).astype(float))
    groups = list(snr_groups(snr))
    noiseless = snr[snr.snr_bin.eq(-1)]
    groups.append(("noiseless", "noiseless", np.inf, np.inf, noiseless))
    rows = []
    for label, kind, low, high, group in groups:
        blocks = paired_blocks(group)
        indices = bootstrap_indices(blocks[METHODS[0]])
        for method in METHODS:
            block = blocks[method]
            point, ci_low, ci_high = mean_with_ci(weights(indices, len(block)), block.predicted_is_sensor.to_numpy())
            rows.append({"snr_group": label, "group_kind": kind, "snr_lower": low, "snr_upper": high,
                         "estimator": method, "share_predictions_on_sensor_nodes": point,
                         "ci_low": ci_low, "ci_high": ci_high, "n_trials": len(block),
                         "share_sensor_node_truths": float(block.truth_type.eq("sensor_node").mean()),
                         "pool_share_reference": reference, "n_sensor_nodes": len(sensors),
                         "pool_size": len(pool_ids), "evidence_status": POSTHOC})
    return pd.DataFrame(rows)


# --------------------------------------------------------------------------- T-e
def table_sensor_count_mechanism() -> pd.DataFrame:
    trials = pd.read_csv(INPUTS["sensor_trials"])
    subsets = pd.read_csv(INPUTS["sensor_subsets"])
    require(len(trials) == 3888 and trials.accepted.all(), "sensor_count_accounting")
    require(set(trials.estimator) == {METHODS[0]}, "sensor_count_linear_only")
    active = {(int(r.sensor_count), int(r.subset)): set(json.loads(r.sensor_node_ids)) for r in subsets.itertuples()}
    keys = ["case_id", "sigma_mm", "replicate"]
    anchor = trials[(trials.sensor_count == 12) & (trials.subset == 0)].sort_values(keys).reset_index(drop=True)
    require(len(anchor) == 243 and int(anchor.top1_value.sum()) == 72, "sensor_count_anchor_is_72_of_243")
    indices = bootstrap_indices(anchor)
    w = weights(indices, len(anchor))
    base = anchor[keys]
    rows = []
    for count in sorted(trials.sensor_count.unique(), reverse=True):
        subset_ids = sorted(trials[trials.sensor_count == count].subset.unique())
        stacked = {}
        for subset in subset_ids:
            block = trials[(trials.sensor_count == count) & (trials.subset == subset)].sort_values(keys).reset_index(drop=True)
            require(block[keys].equals(base), "sensor_count_common_trials", count=int(count), subset=int(subset))
            on = block.true_parent_node_id.isin(active[(count, subset)]).to_numpy(float)
            stacked[subset] = (block, on)
        kept = {s: sorted(active[(count, s)] & SENSOR_TRUTHS) for s in subset_ids}
        scopes = [(str(s), [s]) for s in subset_ids] + ([("pooled", subset_ids)] if len(subset_ids) > 1 else [])
        for scope, members in scopes:
            row = {"sensor_count": int(count), "subset": scope, "n_subsets": len(members),
                   "design": "designed layout" if count == 12 else "seeded random subset",
                   "n_trials": 243 * len(members)}
            on_all = np.column_stack([stacked[s][1] for s in members])
            row["share_truth_on_active_sensor"] = float(on_all.mean())
            point, low, high = mean_with_ci(w, on_all.mean(axis=1))
            row.update(share_truth_on_active_sensor_ci_low=low, share_truth_on_active_sensor_ci_high=high)
            for side, flag in (("on_active", 1.0), ("off_active", 0.0)):
                mask = (on_all == flag).astype(float)
                row[f"n_{side}"] = int(mask.sum())
                for column in ("top1_value", "top1_low", "top1_high", "within500_value", "within500_low", "within500_high"):
                    values = np.column_stack([stacked[s][0][column].to_numpy(float) for s in members])
                    # Common trial resamples across subsets: ratio of weighted sums over the stacked subsets.
                    numerator = w @ (values * mask).sum(axis=1)
                    denominator = w @ mask.sum(axis=1)
                    with np.errstate(invalid="ignore", divide="ignore"):
                        draws = numerator / denominator
                    draws[denominator == 0] = np.nan
                    name = f"{side}_{column.replace('_value', '_seeded')}"
                    row[name] = float((values * mask).sum() / mask.sum()) if mask.sum() else float("nan")
                    row[f"{name}_ci_low"], row[f"{name}_ci_high"] = ci(draws)
            row["truth_sensors_kept"] = ";".join(sorted({n for s in members for n in kept[s]})) if scope != "pooled" else ""
            for node in sorted(SENSOR_TRUTHS):
                row[f"subsets_keeping_{node}"] = int(sum(node in kept[s] for s in members))
            row["evidence_status"] = POSTHOC
            rows.append(row)
    return pd.DataFrame(rows)


# --------------------------------------------------------------------------- T-f
QUANTILES = (("median", 0.5), ("p90", 0.9), ("p95", 0.95))


def magnitude_frames() -> dict[str, pd.DataFrame]:
    cases = pd.read_csv(INPUTS["p178_cases"])
    require(len(cases) == 3456 and cases.disposition.eq("ok").all(), "p178_accounting")
    p178 = pd.DataFrame({
        "grid": "p178_density_20260921", "estimator": cases.estimator, "state_id": cases.state_id,
        "case_id": cases.case_id, "sigma_mm": cases.sigma_mm, "replicate": cases.replicate,
        "magnitude_fraction": cases.magnitude_fraction, "true_parent_node_id": cases.true_parent_node_id,
        "q": cases.true_magnitude_m3s, "q_hat": cases.estimated_magnitude_m3s,
        "stored_relative_error": cases.relative_magnitude_error,
        "correct": cases.exact_location_correct.astype(bool)})
    snr = pd.read_csv(INPUTS["snr_trials"])
    grid = pd.DataFrame({
        "grid": "snr_detectability_20260926_v2", "estimator": snr.estimator, "state_id": snr.state_id,
        "case_id": snr.case_id, "sigma_mm": snr.sigma_mm, "replicate": snr.replicate,
        "magnitude_fraction": snr.magnitude_fraction, "true_parent_node_id": snr.true_parent_node_id,
        "q": snr.true_magnitude_m3s, "q_hat": snr.q_hat, "stored_relative_error": snr.relative_magnitude_error,
        "correct": snr.top1.eq(1.0)})
    frames = {}
    for name, frame in (("p178", p178), ("snr", grid)):
        frame = frame.copy()
        frame["relative_error"] = (frame.q_hat - frame.q).abs() / frame.q
        require(np.allclose(frame.relative_error, frame.stored_relative_error, rtol=1e-6, atol=1e-9),
                "relative_error_matches_stored", grid=name)
        frame["absolute_error_ls"] = (frame.q_hat - frame.q).abs() * 1000.0
        frame["q_ratio"] = frame.q_hat / frame.q
        frame["collapsed"] = (frame.q_hat < COLLAPSE_M3S).astype(float)
        frame["truth_type"] = truth_type(frame.true_parent_node_id)
        frames[name] = frame
    return frames


def quantile(q):
    return lambda values: float(np.quantile(values, q)) if values.size else float("nan")


def table_magnitude(frames: dict[str, pd.DataFrame]) -> pd.DataFrame:
    rows = []
    splits = (("all", None), ("correct_location", ("correct", True)), ("incorrect_location", ("correct", False)),
              ("sensor_node_truth", ("truth_type", "sensor_node")), ("non_sensor_truth", ("truth_type", "non_sensor")),
              ("correct_sensor_node", "both_sensor"), ("correct_non_sensor", "both_non"))
    sigma_scopes = (("sigma_0.1mm", lambda f: f.sigma_mm.eq(HEADLINE_SIGMA_MM)),
                    ("all_noisy_sigma", lambda f: f.sigma_mm.gt(0)), ("noiseless", lambda f: f.sigma_mm.eq(0)))
    for name, frame in frames.items():
        bands = [("headline_5_10_20pct", HEADLINE)] + ([("tiny_0.1_0.2pct", TINY)] if name == "snr" else [])
        for band, fractions in bands:
            for scope, selector in sigma_scopes:
                block = frame[frame.magnitude_fraction.round(6).isin(fractions) & selector(frame)]
                for split, rule in splits:
                    if rule is None:
                        subset = block
                    elif rule == "both_sensor":
                        subset = block[block.correct & block.truth_type.eq("sensor_node")]
                    elif rule == "both_non":
                        subset = block[block.correct & block.truth_type.eq("non_sensor")]
                    else:
                        subset = block[block[rule[0]].eq(rule[1])]
                    if subset.empty:
                        continue
                    # Subgroups are resampled within themselves (subset first), as the a1 table does.
                    for method in METHODS:
                        part = subset[subset.estimator.eq(method)].sort_values(["case_id", "sigma_mm", "replicate"])
                        part = part.reset_index(drop=True)
                        if part.empty:
                            continue
                        indices = bootstrap_indices(part)
                        row = {"grid": frame.grid.iloc[0], "magnitude_band": band, "sigma_scope": scope,
                               "split": split, "estimator": method, **describe(part)}
                        for column, prefix in (("relative_error", "rel_err"), ("absolute_error_ls", "abs_err_ls")):
                            for label, q in QUANTILES:
                                point, low, high = statistic_with_ci(indices, part[column].to_numpy(), quantile(q))
                                row.update({f"{prefix}_{label}": point, f"{prefix}_{label}_ci_low": low,
                                            f"{prefix}_{label}_ci_high": high})
                        point, low, high = mean_with_ci(weights(indices, len(part)), part.collapsed.to_numpy())
                        row.update(collapse_rate=point, collapse_rate_ci_low=low, collapse_rate_ci_high=high,
                                   n_collapsed=int(part.collapsed.sum()))
                        point, low, high = statistic_with_ci(indices, part.q_ratio.to_numpy(), quantile(0.5))
                        row.update(q_ratio_median=point, q_ratio_median_ci_low=low, q_ratio_median_ci_high=high)
                        row.update(collapse_threshold_m3s=COLLAPSE_M3S, correct_definition="seeded top-1 == 1",
                                   evidence_status=POSTHOC)
                        rows.append(row)
    return pd.DataFrame(rows)


# --------------------------------------------------------------------------- T-g
def table_h1_by_truth_type() -> pd.DataFrame:
    source = INPUTS["p178_a1"]
    frame = pd.read_csv(source)
    wanted = ("all nine", "non-sensor truths only", "sensor-node truths only")
    rows = frame[frame.subset.isin(wanted)].copy()
    require(len(rows) == 6, "a1_truth_type_rows")
    rows.insert(0, "source_path", rel(source))
    rows.insert(1, "source_sha256", sha256(source))
    rows["copied_verbatim"] = True
    return rows


# --------------------------------------------------------------------------- T-h
def table_assumptions_units(snr: pd.DataFrame) -> pd.DataFrame:
    summary = json.loads(INPUTS["sensitivity_validation_summary"].read_text(encoding="utf-8"))
    definition = summary["sensitivity_definition"]
    epsilon = float(definition["epsilon_m3s"])
    rows = []

    def add(quantity, scope, value, unit, source, note=""):
        rows.append({"quantity": quantity, "scope": scope, "value": value, "unit": unit,
                     "source_path": rel(source), "note": note})

    totals = snr.true_magnitude_m3s / snr.magnitude_fraction
    snr = snr.assign(total_m3s=totals)
    per_state = snr.groupby("state_id").total_m3s
    require((per_state.max() / per_state.min() - 1).abs().max() < 1e-9, "state_total_constant")
    trials = INPUTS["snr_trials"]
    for state, total in per_state.first().sort_values().items():
        add("total_consumer_demand", f"state_{state}", total * 1000.0, "L/s", trials,
            "true_magnitude_m3s / magnitude_fraction, constant within state")
    add("state_order_by_demand", "all", ";".join(str(s) for s in per_state.first().sort_values().index), "state_id", trials)
    headline = snr[snr.magnitude_fraction.round(6).isin(HEADLINE)]
    for scope, block in (("headline_grid_5_10_20pct", headline), ("snr_grid_0.1_to_20pct", snr)):
        add("leak_magnitude_min", scope, block.true_magnitude_m3s.min() * 1000.0, "L/s", trials)
        add("leak_magnitude_max", scope, block.true_magnitude_m3s.max() * 1000.0, "L/s", trials)
    cases = snr.drop_duplicates("case_id")
    require(snr.groupby("case_id").clean_norm_m.nunique().max() == 1, "clean_norm_constant_per_case")
    for scope, block in (("headline_magnitudes", cases[cases.magnitude_fraction.round(6).isin(HEADLINE)]),
                         ("all_snr_magnitudes", cases)):
        for label, value in (("median", block.clean_norm_m.median()), ("min", block.clean_norm_m.min()),
                             ("max", block.clean_norm_m.max())):
            add(f"clean_signal_norm_{label}", f"{scope}_all_states", value * 1000.0, "mm", trials,
                f"L2 norm of the noiseless 12-sensor head signal; n_cases={len(block)}")
        for state, part in block.groupby("state_id"):
            add("clean_signal_norm_median", f"{scope}_state_{state}", part.clean_norm_m.median() * 1000.0, "mm", trials,
                f"n_cases={len(part)}")
    for sigma in sorted(snr.sigma_mm.unique()):
        add("noise_sigma", f"sigma_{sigma:g}mm", float(sigma), "mm", trials, "i.i.d. Gaussian head noise, chosen synthetic")
        add("noise_sigma_pressure", f"sigma_{sigma:g}mm", float(sigma) / 1000.0 * RHO_WATER * G_STANDARD, "Pa", trials,
            f"rho*g*sigma with rho={RHO_WATER:g} kg/m3, g={G_STANDARD} m/s2 (unit convention)")
    smallest = snr[snr.magnitude_fraction.eq(snr.magnitude_fraction.min())].groupby("state_id").true_magnitude_m3s.first()
    add("finite_difference_step_epsilon", "sensitivity_matrix", epsilon, "m3/s", INPUTS["sensitivity_validation_summary"],
        definition["epsilon_sensitivity_note"])
    for state, leak in smallest.sort_values().items():
        add("epsilon_over_smallest_leak", f"state_{state}", epsilon / leak, "ratio", trials,
            f"smallest SNR-grid leak = {snr.magnitude_fraction.min():g} x state total")
    add("head_convention", "all", definition["head_convention"], "text", INPUTS["sensitivity_validation_summary"])
    add("leak_convention", "all", definition["leak_convention"], "text", INPUTS["sensitivity_validation_summary"])
    add("sign_convention", "all", definition["sign_convention"], "text", INPUTS["sensitivity_validation_summary"])
    return pd.DataFrame(rows)


# --------------------------------------------------------------------------- T-i
def table_numerical_gates(snr: pd.DataFrame) -> pd.DataFrame:
    config = INPUTS["study_config_source"]
    operational = source_constant(config, "operational")
    verification = source_constant(config, "verification")
    precision_factor = source_constant(config, "precision_factor")
    winner_gate = source_constant(INPUTS["nonlinear_estimation_source"], "RELATIVE_CONTINUITY_TOLERANCE")
    profiles = {"operational": operational, "verification": verification}

    def profile_text(names):
        return "; ".join(f"{n} (tolerance {profiles[n]['tolerance']:g}, root_tolerance {profiles[n]['root_tolerance']:g})"
                         for n in sorted(names))

    residual_units = "relative continuity residual = |mass imbalance| / total consumer demand (dimensionless)"
    acceptance = f"candidate fit acceptable iff relative continuity <= {winner_gate:g}; unacceptable fits retained, score zero"
    rows = []
    # E5 rungs (clean nonlinear ladder) and forward-map exactness.
    tract = pd.read_csv(INPUTS["e5_nonlinear_tractability"])
    gate = json.loads(INPUTS["e5_forward_map_gate"].read_text(encoding="utf-8"))
    rows.append({"study": "E5 rungs (clean nonlinear ladder)", "package": "results/representation/e5_rungs_clean_20260921",
                 "solver_profile": f"forward-map gate: {gate['interpretation']}",
                 "residual_units": f"sensor head difference vs k=610 rung (m); gate {gate['tolerance_m']:g} m",
                 "acceptance_test": "forward-map identity: max |dH| over 12 sensors x 108 cases per rung <= gate",
                 "winner_verification": "nonlinear trials retained with completion and top-1 recorded per rung",
                 "failure_disposition": "all declared trials retained; none dropped or imputed",
                 "n_trials": int(tract.trials_declared.sum()), "n_trials_completed": int(tract.trials_completed.sum()),
                 "n_trials_retained_failure": int(tract.trials_retained_failure.sum()),
                 "n_unacceptable_fits": np.nan, "n_candidate_fits": np.nan, "n_rejected_candidates": np.nan,
                 "n_bounded_fallbacks": np.nan, "n_winner_gate_failures": np.nan,
                 "max_gate_statistic": max(r["max_abs_diff_m"] for r in gate["per_rung"]),
                 "gate_threshold": gate["tolerance_m"], "gate_statistic": "max forward-map |dH| (m) over 6 rungs",
                 "precision_flag_count": np.nan, "precision_flag_denominator": np.nan,
                 "sources": f"{rel(INPUTS['e5_nonlinear_tractability'])}; {rel(INPUTS['e5_forward_map_gate'])}"})
    # Candidate density P=178.
    cases = pd.read_csv(INPUTS["p178_cases"])
    complete = json.loads(INPUTS["p178_run_complete"].read_text(encoding="utf-8"))
    nonlinear = cases[cases.estimator.eq(METHODS[1])]
    headline = cases[cases.magnitude_fraction.round(6).isin(HEADLINE)]
    flags = headline.groupby("estimator").below_numerical_resolution.sum()
    require(flags.nunique() == 1, "precision_flag_identical_across_estimators")
    rows.append({"study": "Candidate density P=178", "package": rel(P178),
                 "solver_profile": profile_text(cases.solver_tolerance_profile.unique()),
                 "residual_units": residual_units, "acceptance_test": acceptance,
                 "winner_verification": "independent winner re-solve; winning-fit gate failures counted in RUN_COMPLETE.json",
                 "failure_disposition": "unacceptable candidate fits retained; failed winners would score zero",
                 "n_trials": len(cases), "n_trials_completed": int(cases.disposition.eq("ok").sum()),
                 "n_trials_retained_failure": int((~cases.disposition.eq("ok")).sum()),
                 "n_unacceptable_fits": int(nonlinear.n_unacceptable_fits.sum()),
                 "n_candidate_fits": int(len(nonlinear) * complete["pool_size"]),
                 "n_rejected_candidates": int(cases.true_candidate_unacceptable.sum()),
                 "n_bounded_fallbacks": int(cases.n_bounded_fallbacks.sum()),
                 "n_winner_gate_failures": int(complete["winning_fit_gate_failed"]),
                 "max_gate_statistic": float(nonlinear.max_relative_continuity.max()), "gate_threshold": winner_gate,
                 "gate_statistic": "max relative continuity over all candidate search evaluations (not winners)",
                 "precision_flag_count": int(flags.iloc[0]),
                 "precision_flag_denominator": int(headline.groupby("estimator").size().iloc[0]),
                 "sources": f"{rel(INPUTS['p178_cases'])}; {rel(INPUTS['p178_run_complete'])}"})
    rows[-1]["precision_flag_definition"] = (f"below_numerical_resolution: clean signal < {precision_factor:g} x largest "
                                             "warm/cold head discrepancy; headline rows per estimator; diagnostic, not a gate")
    # Follow-up.
    follow = pd.read_csv(INPUTS["followup_trials"])
    fmanifest = json.loads(INPUTS["followup_manifest"].read_text(encoding="utf-8"))
    fnon = follow[follow.estimator.eq(METHODS[1])]
    rows.append({"study": "Candidate-density follow-up (36 new truths)", "package": rel(FOLLOWUP),
                 "solver_profile": "as parent study (row-level profile not stored in trial_rows.csv)",
                 "residual_units": residual_units, "acceptance_test": acceptance,
                 "winner_verification": "rejected winners recorded in rejected_winner_id; gates GF0-GF3: " + ", ".join(
                     f"{k}={'pass' if v.get('passed') else 'fail'}" for k, v in fmanifest["gate_results"].items()),
                 "failure_disposition": "disposition column; all rows ok",
                 "n_trials": len(follow), "n_trials_completed": int(follow.disposition.eq("ok").sum()),
                 "n_trials_retained_failure": int((~follow.disposition.eq("ok")).sum()),
                 "n_unacceptable_fits": int(fnon.n_unacceptable_fits.sum()),
                 "n_candidate_fits": int(len(fnon) * 178), "n_rejected_candidates": np.nan,
                 "n_bounded_fallbacks": np.nan, "n_winner_gate_failures": int(follow.rejected_winner_id.notna().sum()),
                 "max_gate_statistic": np.nan, "gate_threshold": winner_gate,
                 "gate_statistic": "not stored per row", "precision_flag_count": np.nan, "precision_flag_denominator": np.nan,
                 "sources": f"{rel(INPUTS['followup_trials'])}; {rel(INPUTS['followup_manifest'])}"})
    # Sensor count.
    smanifest = json.loads(INPUTS["sensor_manifest"].read_text(encoding="utf-8"))
    rows.append({"study": "Sensor count (linear only)", "package": rel(SENSOR),
                 "solver_profile": "no hydraulic solves (retained sensitivity rows)", "residual_units": "not applicable",
                 "acceptance_test": "accepted flag per trial; anchor comparison is diagnostic",
                 "winner_verification": (f"anchor comparison: {smanifest['anchor_comparison']['comparisons']} comparisons, "
                                         f"{smanifest['anchor_comparison']['prediction_mismatches']} prediction and "
                                         f"{smanifest['anchor_comparison']['rank_mismatches']} rank mismatches"),
                 "failure_disposition": "failed trials would be retained and counted",
                 "n_trials": int(smanifest["attempted_trials"]), "n_trials_completed": int(smanifest["accepted_trials"]),
                 "n_trials_retained_failure": int(smanifest["failed_trials"]), "n_unacceptable_fits": np.nan,
                 "n_candidate_fits": np.nan, "n_rejected_candidates": np.nan, "n_bounded_fallbacks": np.nan,
                 "n_winner_gate_failures": np.nan, "max_gate_statistic": np.nan, "gate_threshold": np.nan,
                 "gate_statistic": "not applicable", "precision_flag_count": np.nan, "precision_flag_denominator": np.nan,
                 "sources": rel(INPUTS["sensor_manifest"])})
    # SNR.
    ghead = json.loads(INPUTS["snr_g_head"].read_text(encoding="utf-8"))
    delivery = json.loads(INPUTS["snr_delivery_verification"].read_text(encoding="utf-8"))
    snon = snr[snr.estimator.eq(METHODS[1])]
    rows.append({"study": "SNR detectability grid", "package": rel(SNR),
                 "solver_profile": profile_text(snr.solver_profile.unique()),
                 "residual_units": residual_units, "acceptance_test": acceptance + (
                     f"; G-head {ghead['completed_comparisons']}/{ghead['declared_comparisons']} passed, max ratio "
                     f"{ghead['maximum_ratio_to_allowed_difference']:.3e}"),
                 "winner_verification": "every selected winner re-solved against the strict relative continuity gate",
                 "failure_disposition": "unacceptable fits, verification failures and fallbacks retained in records",
                 "n_trials": len(snr), "n_trials_completed": int(snr.winner_gate_disposition.eq("ok").sum()),
                 "n_trials_retained_failure": int((~snr.winner_gate_disposition.eq("ok")).sum()),
                 "n_unacceptable_fits": int(snon.n_unacceptable_fits.sum()),
                 "n_candidate_fits": int(len(snon) * 178),
                 "n_rejected_candidates": int(snon.n_candidate_verification_failures.sum()),
                 "n_bounded_fallbacks": int(snon.bounded_fallbacks.sum()),
                 "n_winner_gate_failures": int((~snr.winner_gate_passed).sum()),
                 "max_gate_statistic": float(snon.winner_relative_continuity.max()), "gate_threshold": winner_gate,
                 "gate_statistic": "max selected-winner relative continuity",
                 "precision_flag_count": np.nan, "precision_flag_denominator": np.nan,
                 "limitations_verbatim": " | ".join(delivery["limitations"]),
                 "sources": f"{rel(INPUTS['snr_trials'])}; {rel(INPUTS['snr_g_head'])}; {rel(INPUTS['snr_delivery_verification'])}"})
    table = pd.DataFrame(rows)
    snr_row = table.iloc[-1]
    verified = json.loads(INPUTS["snr_inference_verification"].read_text(encoding="utf-8"))["diagnostics"][METHODS[1]]
    require(snr_row.n_unacceptable_fits == verified["n_unacceptable_fits"]
            and snr_row.n_rejected_candidates == verified["n_candidate_verification_failures"]
            and snr_row.n_bounded_fallbacks == verified["bounded_fallbacks"]
            and abs(snr_row.max_gate_statistic - verified["max_winner_relative_continuity"]) < 1e-24
            and snr_row.max_gate_statistic < winner_gate, "snr_gate_counts_match_verification")
    return table


# --------------------------------------------------------------------------- expected vs regenerated
#: Claude's recount in the brief. Used only for comparison; never written as a result.
EXPECTED_SOURCE = "report_kit/code_agent_brief_2026-09-28.md, Stage 1 'Expected values (Claude recount)'"


def _pick(table, **match):
    rows = table
    for key, value in match.items():
        rows = rows[rows[key] == value]
    require(len(rows) == 1, "expected_lookup_unique", match=match, n=len(rows))
    return rows.iloc[0]


def expected_checks(t: dict[str, pd.DataFrame]) -> pd.DataFrame:
    lin, nl = METHODS
    a, b, c, d, e, f, h, i = (t[k] for k in ("T-a", "T-b", "T-c", "T-d", "T-e", "T-f", "T-h", "T-i"))
    checks = []

    def add(table, item, expected, decimals, value, note=""):
        tolerance = 0.5 * 10 ** (-decimals)
        checks.append({"table": table, "item": item, "expected": expected, "regenerated": float(value),
                       "difference": float(value) - expected, "tolerance_rounding": tolerance,
                       "within_rounding": abs(float(value) - expected) <= tolerance + 1e-12, "note": note})

    for method, low, high in ((lin, 0.067, 0.089), (nl, 0.178, 0.200)):
        row = _pick(a, estimator=method, truth_type="non_sensor", metric="top1")
        add("T-a", f"top-1 non-sensor tie low ({method})", low, 3, row.low)
        add("T-a", f"top-1 non-sensor tie high ({method})", high, 3, row.high)
    for method in METHODS:
        add("T-a", f"top-1 sensor-node seeded ({method})", 0.583, 3,
            _pick(a, estimator=method, truth_type="sensor_node", metric="top1").seeded)
        add("T-a", f"within 500 m non-sensor seeded ({method})", 0.47, 2,
            _pick(a, estimator=method, truth_type="non_sensor", metric="within500").seeded)
        add("T-a", f"within 500 m sensor-node seeded ({method})", 0.69, 2,
            _pick(a, estimator=method, truth_type="sensor_node", metric="within500").seeded)
    for group, lin_value, nl_value, n in (("snr_10_to_50", 0.38, 0.67, 153), ("snr_ge_50", 0.29, 0.92, 51)):
        add("T-b", f"non-sensor {group} top-1 seeded (linear)", lin_value, 2,
            _pick(b, snr_group=group, truth_type="non_sensor", estimator=lin).top1_seeded)
        add("T-b", f"non-sensor {group} top-1 seeded (nonlinear)", nl_value, 2,
            _pick(b, snr_group=group, truth_type="non_sensor", estimator=nl).top1_seeded)
        add("T-b", f"non-sensor {group} n trials", n, 0, _pick(b, snr_group=group, truth_type="non_sensor", estimator=lin).n_trials)
    tail = c[c.group_kind.eq("pooled_bin") & c.n_trials_per_estimator.lt(50)]
    add("T-c", "tail bins (<50 trials): min trials", 9, 0, tail.n_trials_per_estimator.min())
    add("T-c", "tail bins (<50 trials): max trials", 48, 0, tail.n_trials_per_estimator.max())
    add("T-c", "tail bins (<50 trials): min sites", 2, 0, tail.n_sites.min())
    add("T-c", "tail bins (<50 trials): max sites", 6, 0, tail.n_sites.max())
    for method, value in ((lin, 0.879), (nl, 0.852)):
        add("T-d", f"SNR < 0.5 sensor-node prediction share ({method})", value, 3,
            _pick(d, snr_group="snr_lt_0.5", estimator=method).share_predictions_on_sensor_nodes)
    pooled = e.set_index(["sensor_count", "subset"])
    for count, share, off_top1, off_w500 in ((12, 0.444, 0.067, 0.474), (9, 0.311, 0.050, 0.368),
                                             (6, 0.244, 0.036, 0.215), (3, 0.089, 0.019, 0.242)):
        scope = "0" if count == 12 else "pooled"
        row = pooled.loc[(count, scope)]
        add("T-e", f"{count} sensors: share truth on active sensor", share, 3, row.share_truth_on_active_sensor)
        add("T-e", f"{count} sensors: off-active top-1 seeded", off_top1, 3, row.off_active_top1_seeded)
        add("T-e", f"{count} sensors: off-active within 500 m seeded", off_w500, 3, row.off_active_within500_seeded)
    add("T-e", "PN0019 kept in 9-sensor subsets (of 5)", 0, 0, pooled.loc[(9, "pooled")].subsets_keeping_PN0019)
    add("T-e", "PN0019 kept in 6-sensor subsets (of 5)", 4, 0, pooled.loc[(6, "pooled")].subsets_keeping_PN0019)
    snr_f = f[f.grid.eq("snr_detectability_20260926_v2")]
    base = dict(magnitude_band="headline_5_10_20pct", sigma_scope="sigma_0.1mm")
    row = _pick(snr_f, **base, split="correct_location", estimator=nl)
    add("T-f", "SNR 0.1 mm correct: nonlinear median relative error", 0.014, 3, row.rel_err_median)
    add("T-f", "SNR 0.1 mm correct: nonlinear p90 relative error", 0.133, 3, row.rel_err_p90)
    add("T-f", "SNR 0.1 mm correct: nonlinear n", 87, 0, row.n_trials)
    row = _pick(snr_f, **base, split="correct_location", estimator=lin)
    add("T-f", "SNR 0.1 mm correct: linear median relative error", 0.67, 2, row.rel_err_median)
    add("T-f", "SNR 0.1 mm correct: linear p90 relative error", 2.26, 2, row.rel_err_p90)
    add("T-f", "SNR 0.1 mm correct: linear n", 72, 0, row.n_trials)
    for band, scope, method, value in (("headline_5_10_20pct", "all_noisy_sigma", lin, 0.014),
                                       ("headline_5_10_20pct", "all_noisy_sigma", nl, 0.017),
                                       ("tiny_0.1_0.2pct", "all_noisy_sigma", lin, 0.089),
                                       ("tiny_0.1_0.2pct", "all_noisy_sigma", nl, 0.101)):
        add("T-f", f"SNR collapse rate {band} {scope} ({method})", value, 3,
            _pick(snr_f, magnitude_band=band, sigma_scope=scope, split="all", estimator=method).collapse_rate,
            "brief pooled all noisy sigma; the sigma_0.1mm rows are reported alongside (approved)")
    row = _pick(snr_f, **base, split="correct_sensor_node", estimator=lin)
    add("T-f", "SNR 0.1 mm correct sensor-node: linear q_hat/q median", 2.0, 1, row.q_ratio_median)
    add("T-f", "SNR 0.1 mm correct sensor-node: linear n", 63, 0, row.n_trials)
    add("T-f", "SNR 0.1 mm correct sensor-node: nonlinear q_hat/q median", 1.00, 2,
        _pick(snr_f, **base, split="correct_sensor_node", estimator=nl).q_ratio_median)
    values = h.set_index(["quantity", "scope"]).value
    for state, total in ((195, 0.2575), (34, 0.6868), (114, 1.4505)):
        add("T-h", f"total consumer demand state {state} (L/s)", total, 4, values[("total_consumer_demand", f"state_{state}")])
    add("T-h", "headline leak min (L/s)", 0.0129, 4, values[("leak_magnitude_min", "headline_grid_5_10_20pct")])
    add("T-h", "headline leak max (L/s)", 0.290, 3, values[("leak_magnitude_max", "headline_grid_5_10_20pct")])
    add("T-h", "signal norm median, headline (mm)", 0.64, 2, values[("clean_signal_norm_median", "headline_magnitudes_all_states")])
    add("T-h", "signal norm min, headline (mm)", 0.012, 3, values[("clean_signal_norm_min", "headline_magnitudes_all_states")])
    add("T-h", "signal norm max, headline (mm)", 104, 0, values[("clean_signal_norm_max", "headline_magnitudes_all_states")])
    ratios = h[h.quantity.eq("epsilon_over_smallest_leak")].value.astype(float)
    add("T-h", "epsilon / smallest leak, min", 7, 0, ratios.min())
    add("T-h", "epsilon / smallest leak, max", 39, 0, ratios.max())
    gates = i.set_index("study")
    snr_row = gates.loc["SNR detectability grid"]
    add("T-i", "SNR unacceptable fits", 453, 0, snr_row.n_unacceptable_fits)
    add("T-i", "SNR rejected candidates", 2, 0, snr_row.n_rejected_candidates)
    add("T-i", "SNR bounded fallbacks", 3, 0, snr_row.n_bounded_fallbacks)
    add("T-i", "SNR max winner continuity", 9.93e-10, 12, snr_row.max_gate_statistic)
    dens = gates.loc["Candidate density P=178"]
    add("T-i", "density unacceptable fits", 115, 0, dens.n_unacceptable_fits)
    add("T-i", "density candidate fits", 307584, 0, dens.n_candidate_fits)
    add("T-i", "density precision flags", 704, 0, dens.precision_flag_count)
    add("T-i", "density precision denominator", 1296, 0, dens.precision_flag_denominator)
    return pd.DataFrame(checks)


# --------------------------------------------------------------------------- run
TABLE_FILES = {
    "T-a": "sensor_split_headline.csv", "T-b": "sensor_split_snr.csv", "T-c": "snr_support.csv",
    "T-d": "sensor_attractor.csv", "T-e": "sensor_count_mechanism.csv", "T-f": "magnitude_tables.csv",
    "T-g": "h1_by_truth_type.csv", "T-h": "t1_assumptions_units.csv", "T-i": "t2_numerical_gates.csv",
}


def write_json(path: Path, value) -> None:
    path.write_text(json.dumps(value, indent=2, allow_nan=False, default=str) + "\n", encoding="utf-8")


def run(out: Path) -> dict:
    environment = environment_gate()
    tables_dir = out / "tables"
    require(not tables_dir.exists(), "new_output_package_required", path=str(tables_dir))
    for name, path in INPUTS.items():
        require(path.exists(), "input_exists", input=name, path=rel(path))
    input_hashes = {rel(path): sha256(path) for path in INPUTS.values()}
    sensors = load_sensor_set()
    snr = load_snr()
    controls = control_totals(snr, sensors)
    equivalence = check_bootstrap_equivalence(
        paired_blocks(snr[snr.sigma_mm.eq(HEADLINE_SIGMA_MM) & snr.magnitude_fraction.round(6).isin(HEADLINE)])[METHODS[1]],
        "top1")
    tables = {"T-a": table_sensor_split_headline(snr)}
    tables["T-b"], reconciliation_b = table_sensor_split_snr(snr)
    tables["T-c"], reconciliation_c = table_snr_support(snr)
    tables["T-d"] = table_sensor_attractor(snr, sensors)
    tables["T-e"] = table_sensor_count_mechanism()
    tables["T-f"] = table_magnitude(magnitude_frames())
    tables["T-g"] = table_h1_by_truth_type()
    tables["T-h"] = table_assumptions_units(snr)
    tables["T-i"] = table_numerical_gates(snr)
    # Stage 4 control totals, recomputed from the new tables.
    for method, expected in ((METHODS[0], 72), (METHODS[1], 87)):
        row = _pick(tables["T-a"], estimator=method, truth_type="all", metric="top1")
        require(round(row.seeded * row.n_trials) == expected and row.n_trials == 243, "stage4_control_from_T-a", method=method)
        n = {k: _pick(tables["T-a"], estimator=method, truth_type=k, metric="top1").n_trials for k in ("non_sensor", "sensor_node")}
        require(n == {"non_sensor": 135, "sensor_node": 108}, "stage4_truth_type_n_from_T-a", method=method)
    checks = expected_checks(tables)
    tables_dir.mkdir(parents=True)
    (out / "checks").mkdir(exist_ok=True)
    outputs = {}
    for key, filename in TABLE_FILES.items():
        path = tables_dir / filename
        tables[key].to_csv(path, index=False, lineterminator="\n")
        outputs[rel(path)] = sha256(path)
    check_path = out / "checks/expected_vs_regenerated.csv"
    checks.to_csv(check_path, index=False, lineterminator="\n")
    outputs[rel(check_path)] = sha256(check_path)
    manifest = {
        "package": "results/additional_report_figures/report_support_20260928",
        "brief": "report_kit/code_agent_brief_2026-09-28.md (Claude project doc)",
        "evidence_status": POSTHOC,
        "purpose": "Report-support tables and figures from stored rows only; no solves, inference, refits or reruns",
        "no_rerun_of_locked_tests": True, "no_modification_of_retained_evidence": True, "hydraulic_solves": 0,
        "environment": environment,
        "generators": {rel(Path(__file__)): sha256(Path(__file__))},
        "definitions": {
            "sensor_node_set": sensors, "sensor_node_truths": sorted(SENSOR_TRUTHS),
            "truth_on_active_sensor": "truth in that subset's sensor_node_ids (sensor-count study)",
            "headline_cells": list(HEADLINE), "headline_noise_slice_mm": HEADLINE_SIGMA_MM,
            "correct_location": "seeded top-1 == 1 (SNR top1; sensor-count top1_value; P178 exact_location_correct; "
                                "follow-up predicted == truth); tie endpoints reported as intervals",
            "tie_endpoints_p178_followup": "from results/candidate_density/candidate_density_wrapup_20260926_v2/"
                                           "tie_trial_intervals.csv.gz: pessimistic = rank_high == 1, optimistic = rank_low == 1",
            "within_500m": "graph_distance_m <= 500 (Parent pipe-path metres)",
            "collapsed_fit_m3s": COLLAPSE_M3S, "magnitude_bias": "q_hat / q",
            "collapse_rate_scopes": "reported for sigma = 0.1 mm and pooled over all noisy sigma (approved 2026-09-28)",
            "snr_bands": [{"label": label, "lower": low, "upper": None if np.isinf(high) else high}
                          for label, low, high in SNR_BANDS],
            "pressure_conversion": {"rho_kg_m3": RHO_WATER, "g_m_s2": G_STANDARD},
        },
        "bootstrap": {"B": B, "seed": SEED, "confidence": CONFIDENCE,
                      "clustering": "state_id -> case_id -> (sigma_mm, replicate)",
                      "implementation": "research_pipeline.hierarchical_bootstrap.build_nested_index/resample_indices "
                                        "(weight form, as wrapup_density.bootstrap_weights)",
                      "grouping": "applied within each displayed group (subset first); estimators paired by identical "
                                  "sorted trial keys; sensor-count pools subsets with common trial resamples",
                      "equivalence_check": equivalence},
        "assertions_passed": ["environment", "input_exists", "sensor_set_row_12_0", "sensor_node_truth_definition",
                              "control_linear_72_of_243", "control_nonlinear_87_of_243", "control_truth_type_counts",
                              "paired_estimator_keys", "reproduce_stored_accuracy_by_snr", "support_matches_stored",
                              "sensor_count_anchor_is_72_of_243", "sensor_count_common_trials",
                              "relative_error_matches_stored", "p178/followup seeded within tie interval",
                              "snr_gate_counts_match_verification", "stage4_control_from_T-a"],
        "control_totals": controls,
        "reconciliations": {"T-b_pooled_bins_vs_accuracy_by_snr": reconciliation_b, "T-c_vs_snr_bin_support": reconciliation_c},
        "expected_vs_regenerated": {"source": EXPECTED_SOURCE, "n_checks": int(len(checks)),
                                    "n_outside_rounding": int((~checks.within_rounding).sum())},
        "inputs_sha256": input_hashes,
        "outputs_sha256": outputs,
    }
    write_json(out / "manifest.json", manifest)
    return manifest


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--out", type=Path, default=OUT)
    args = parser.parse_args()
    manifest = run(args.out)
    print(json.dumps({"outputs": list(manifest["outputs_sha256"]), **manifest["expected_vs_regenerated"]}, indent=2))


if __name__ == "__main__":
    main()
