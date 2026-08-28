#!/usr/bin/env python3
"""Phase 6/7 analysis: turn the eight-cell raw rows into the answer tables.

Every table this writes is the source of a figure or of a paragraph in
``RESULTS.md``, and every figure is generated from a table written here rather
than from the raw rows, so a plot can be changed without re-reading 1.2 million
rows or re-running a single hydraulic solve.

Three state populations are carried side by side throughout:

``all_states``
    the 25-state primary design: ``base`` plus all 24 locked-design states.
``frozen_compatible``
    the 23 states the frozen point-versus-set benchmark actually evaluated -- the
    locked design minus ``locked_test_01``, and no ``base``.
``hydraulically_sound``
    the 24 states whose Jacobian has no column resting on a solve that fails the
    relative continuity criterion; that is, ``all_states`` minus
    ``locked_test_01``.

The third exists because ``locked_test_01`` was reinstated on the grounds that
its historical exclusion was numerical rather than physical, and that turns out
to be only half true: its *baseline* is sound at the validated tolerance, but its
Jacobian column 3 still rests on a solve with a continuity residual of ``5.4e-4``
of total demand, which opens a structural-twin gap of ``1.8e-3`` -- four orders
worse than the ``2.5e-8`` artefact Phase 2A declared blocking. Carrying the third
population costs one filter and turns that from an argument into a measurement.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
for _path in (ROOT / "scripts", ROOT / "forward-model-refined", ROOT / "inverse-model"):
    if str(_path) not in sys.path:
        sys.path.insert(0, str(_path))

from research_pipeline import estimator_matrix_support as ems  # noqa: E402
from research_pipeline import experiment_matrix as xm  # noqa: E402

DEFAULT_STUDY = ROOT / "results" / "workstreams" / "point_estimation_model_validation_v1"
DEFAULT_DATASET = "titahi_bay_gloaming_hill_n45_sensors12"

STRUCTURAL_CEILING: float = 37.0 / 44.0
BOOTSTRAP_RESAMPLES: int = 4000
BOOTSTRAP_SEED: int = 20260828

#: The state this study reinstates and the frozen benchmark excluded.
CONTAMINATED_STATE: str = "locked_test_01"

#: Metrics carried through every comparison. Accuracy-like metrics are
#: "higher is better"; the distance and rank metrics are not, and the sign
#: convention is recorded here so a plot cannot get it backwards.
METRIC_DIRECTION: dict[str, str] = {
    "raw_exact_accuracy": "higher_is_better",
    "degeneracy_aware_accuracy": "higher_is_better",
    "singleton_conditioned_accuracy": "higher_is_better",
    "structural_conditioned_accuracy": "higher_is_better",
    "noise_equivalent_conditioned_accuracy": "higher_is_better",
    "separable_conditioned_accuracy": "higher_is_better",
    "within_1_hop_accuracy": "higher_is_better",
    "within_2_hop_accuracy": "higher_is_better",
    "mean_graph_distance": "lower_is_better",
    "median_graph_distance": "lower_is_better",
    "p90_graph_distance": "lower_is_better",
    "mean_true_node_rank": "lower_is_better",
    "median_true_node_rank": "lower_is_better",
    "p90_true_node_rank": "lower_is_better",
}

#: The paired comparisons the brief asks the analysis to answer, in its order.
PAIRED_COMPARISONS: tuple[tuple[str, str, str, str], ...] = (
    ("LL0", "LLN", "noise", "measurement noise alone, matched linear model"),
    ("LL0", "NL0", "linearisation", "hydraulic linearisation alone, no noise"),
    ("LL0", "NLN", "combined", "linearisation and noise together, realistic linear inverse"),
    ("NN0", "NNN", "nonlinear_noise", "measurement noise on the matched nonlinear inverse"),
    ("LL0", "LN0", "off_diagonal_clean", "deliberate off-diagonal model mismatch, no noise"),
    ("LLN", "LNN", "off_diagonal_noisy", "deliberate off-diagonal model mismatch, noisy"),
)

#: The controlled linear-versus-nonlinear comparison. Both estimators assume one
#: leak, search all candidates and profile the magnitude out per candidate, so
#: the only thing that differs is forward-model fidelity.
ONE_SPARSE_COMPARISONS: tuple[tuple[str, str, str], ...] = (
    ("NL0", "NN0", "clean"),
    ("NLN", "NNN", "noisy"),
)

CASE_KEYS: tuple[str, ...] = ("state_id", "magnitude_fraction", "true_node", "replicate")


# --- state populations ---------------------------------------------------------


def state_populations(raw: pd.DataFrame) -> dict[str, list[str]]:
    """The three state sets, intersected with what the run actually contains."""
    present = set(raw["state_id"].unique())
    return {
        "all_states": sorted(present),
        "frozen_compatible": sorted(present & set(ems.HISTORICAL_STATE_IDS)),
        "hydraulically_sound": sorted(present - {CONTAMINATED_STATE}),
    }


def subset(raw: pd.DataFrame, states: list[str]) -> pd.DataFrame:
    return raw[raw["state_id"].isin(states)]


# --- paired statistics ---------------------------------------------------------


def paired_bootstrap(differences: np.ndarray, seed: int = BOOTSTRAP_SEED) -> tuple[float, float]:
    """Percentile bootstrap CI for a paired *mean* difference.

    Resampling is over *cases*, which is the unit the pairing is defined on. The
    replicates within a case are not independent of each other in the way a naive
    row bootstrap would assume, but they are paired across the arms being
    differenced, so the difference is what carries the pairing and the difference
    is what is resampled.
    """
    differences = np.asarray(differences, dtype=float)
    if differences.size == 0:
        return (np.nan, np.nan)
    rng = np.random.default_rng(seed)
    size = differences.size
    draws = np.array(
        [float(differences[rng.integers(0, size, size)].mean()) for _ in range(BOOTSTRAP_RESAMPLES)]
    )
    return float(np.quantile(draws, 0.025)), float(np.quantile(draws, 0.975))


def paired_median_bootstrap(
    before: np.ndarray, after: np.ndarray, seed: int = BOOTSTRAP_SEED
) -> tuple[float, float]:
    """Percentile bootstrap CI for a paired *difference of medians*.

    A median metric needs its own resampling. Bootstrapping the mean of the
    per-case differences would report an interval for a different estimand than
    the ``delta`` beside it -- and on rank and hop metrics the two genuinely
    disagree, because a median of differences is not a difference of medians. The
    case indices are resampled once and applied to *both* arms, which is what
    keeps the pairing.
    """
    before = np.asarray(before, dtype=float)
    after = np.asarray(after, dtype=float)
    if before.size == 0:
        return (np.nan, np.nan)
    rng = np.random.default_rng(seed)
    size = before.size
    draws = np.empty(BOOTSTRAP_RESAMPLES, dtype=float)
    for index in range(BOOTSTRAP_RESAMPLES):
        pick = rng.integers(0, size, size)
        draws[index] = float(np.median(after[pick]) - np.median(before[pick]))
    return float(np.quantile(draws, 0.025)), float(np.quantile(draws, 0.975))


def paired_frame(
    raw: pd.DataFrame, cell_a: str, method_a: str, cell_b: str, method_b: str
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Two arms aligned on the identical case keys, or an explicit failure.

    Alignment is asserted rather than assumed: if the two arms do not describe
    exactly the same cases, every difference below would be partly a difference
    in which leaks were drawn, and the whole design would be silently void.
    """
    a = raw[(raw["cell_id"] == cell_a) & (raw["method"] == method_a)].set_index(list(CASE_KEYS)).sort_index()
    b = raw[(raw["cell_id"] == cell_b) & (raw["method"] == method_b)].set_index(list(CASE_KEYS)).sort_index()
    if not a.index.equals(b.index):
        raise RuntimeError(
            f"{cell_a}/{method_a} and {cell_b}/{method_b} are not aligned on the case keys: "
            f"{len(a)} vs {len(b)} rows"
        )
    return a, b


def paired_delta_table(raw: pd.DataFrame, population: str) -> pd.DataFrame:
    """Every §11 paired comparison, per estimator, with bootstrap intervals."""
    rows: list[dict] = []
    present = set(raw["cell_id"].unique())
    for base_cell, other_cell, label, question in PAIRED_COMPARISONS:
        # A run that carries only some cells -- the linear-only scaling arm, or a
        # partial re-run -- should produce the comparisons it can and stay silent
        # about the rest, rather than failing the alignment assertion on cells
        # that were never meant to be there.
        if base_cell not in present or other_cell not in present:
            continue
        base_spec, other_spec = xm.CELL_BY_ID[base_cell], xm.CELL_BY_ID[other_cell]
        methods = (
            [xm.NONLINEAR_METHOD]
            if base_spec.inversion_model == "nonlinear"
            else list(xm.LINEAR_METHODS)
        )
        if other_spec.inversion_model != base_spec.inversion_model:
            methods = [xm.NONLINEAR_METHOD] if other_spec.inversion_model == "nonlinear" else methods
            # An off-diagonal comparison changes the inverse model, so it is not a
            # per-estimator comparison at all; it is reported at the cell level
            # against nearest signature, the linear one-sparse estimator.
            methods = ["__cross__"]
        for method in methods:
            if method == "__cross__":
                a, b = paired_frame(raw, base_cell, "nearest_signature", other_cell, xm.NONLINEAR_METHOD)
                label_a, label_b = "nearest_signature", xm.NONLINEAR_METHOD
            else:
                if base_spec.noise_enabled != other_spec.noise_enabled and base_spec.noise_enabled:
                    continue
                # A clean arm has one replicate per case and a noisy arm thirty,
                # so the two cannot be indexed against each other directly: the
                # clean value is broadcast across the noisy replicates it is the
                # reference for.
                a_raw = raw[(raw["cell_id"] == base_cell) & (raw["method"] == method)]
                b_raw = raw[(raw["cell_id"] == other_cell) & (raw["method"] == method)]
                if a_raw.empty or b_raw.empty:
                    # An estimator absent from this run, not a misalignment.
                    continue
                if base_spec.noise_enabled == other_spec.noise_enabled:
                    a, b = paired_frame(raw, base_cell, method, other_cell, method)
                else:
                    keys = ["state_id", "magnitude_fraction", "true_node"]
                    a = a_raw.set_index(keys).sort_index()
                    b = b_raw.set_index(keys).sort_index()
                    a = a.loc[b.index]
                label_a = label_b = method
            for metric, column in (
                ("raw_exact_accuracy", "exact_correct"),
                ("degeneracy_aware_accuracy", "degeneracy_aware_correct"),
                ("within_2_hop_accuracy", None),
                ("median_graph_distance", "graph_distance_error"),
                ("median_true_node_rank", "true_node_rank"),
            ):
                if column is None:
                    va = (a["graph_distance_error"].to_numpy() <= 2.0).astype(float)
                    vb = (b["graph_distance_error"].to_numpy() <= 2.0).astype(float)
                    summary_a, summary_b = float(va.mean()), float(vb.mean())
                    differences = vb - va
                elif metric.startswith("median"):
                    va = a[column].to_numpy(dtype=float)
                    vb = b[column].to_numpy(dtype=float)
                    summary_a, summary_b = float(np.median(va)), float(np.median(vb))
                    differences = vb - va
                else:
                    va = a[column].to_numpy().astype(float)
                    vb = b[column].to_numpy().astype(float)
                    summary_a, summary_b = float(va.mean()), float(vb.mean())
                    differences = vb - va
                low, high = (
                    paired_median_bootstrap(va, vb)
                    if metric.startswith("median")
                    else paired_bootstrap(differences)
                )
                rows.append(
                    {
                        "population": population,
                        "comparison": label,
                        "question": question,
                        "from_cell": base_cell,
                        "to_cell": other_cell,
                        "from_method": label_a,
                        "to_method": label_b,
                        "metric": metric,
                        "direction": METRIC_DIRECTION[metric],
                        "n_paired_cases": int(len(a)),
                        "from_value": summary_a,
                        "to_value": summary_b,
                        "delta": summary_b - summary_a,
                        "mean_paired_delta": float(np.mean(differences)),
                        "ci_estimand": "difference of medians"
                        if metric.startswith("median")
                        else "mean paired difference",
                        "ci_low": low,
                        "ci_high": high,
                        "relative_change": (summary_b - summary_a) / summary_a
                        if summary_a
                        else np.nan,
                    }
                )
    return pd.DataFrame(rows)


def one_sparse_table(raw: pd.DataFrame, population: str) -> pd.DataFrame:
    """Nearest signature against the nonlinear one-sparse estimator, case by case.

    The cleanest forward-model-fidelity comparison the study can make: identical
    observations, identical one-leak support, identical exhaustive candidate
    search, magnitude profiled out per candidate in both. The only difference is
    whether the forward model is ``A`` or the hydraulics.
    """
    rows: list[dict] = []
    present = set(raw["cell_id"].unique())
    for linear_cell, nonlinear_cell, regime in ONE_SPARSE_COMPARISONS:
        if linear_cell not in present or nonlinear_cell not in present:
            continue
        a, b = paired_frame(raw, linear_cell, "nearest_signature", nonlinear_cell, xm.NONLINEAR_METHOD)
        for metric, column, kind in (
            ("raw_exact_accuracy", "exact_correct", "mean"),
            ("degeneracy_aware_accuracy", "degeneracy_aware_correct", "mean"),
            ("within_2_hop_accuracy", "graph_distance_error", "within2"),
            ("median_graph_distance", "graph_distance_error", "median"),
            ("median_true_node_rank", "true_node_rank", "median"),
        ):
            if kind == "within2":
                va = (a[column].to_numpy() <= 2.0).astype(float)
                vb = (b[column].to_numpy() <= 2.0).astype(float)
            else:
                va = a[column].to_numpy().astype(float)
                vb = b[column].to_numpy().astype(float)
            summary = (np.median if kind == "median" else np.mean)
            differences = vb - va
            low, high = (
                paired_median_bootstrap(va, vb)
                if kind == "median"
                else paired_bootstrap(differences)
            )
            rows.append(
                {
                    "population": population,
                    "regime": regime,
                    "linear_cell": linear_cell,
                    "nonlinear_cell": nonlinear_cell,
                    "metric": metric,
                    "direction": METRIC_DIRECTION[metric],
                    "n_paired_cases": int(len(a)),
                    "nearest_signature": float(summary(va)),
                    "nonlinear_one_sparse": float(summary(vb)),
                    "delta": float(summary(vb) - summary(va)),
                    "mean_paired_delta": float(np.mean(differences)),
                    "ci_estimand": "difference of medians"
                    if kind == "median"
                    else "mean paired difference",
                    "ci_low": low,
                    "ci_high": high,
                }
            )
        # The 2x2 agreement table, which says whether the two estimators are
        # solving the same cases or different ones.
        ea, eb = a["exact_correct"].to_numpy(), b["exact_correct"].to_numpy()
        rows.append(
            {
                "population": population,
                "regime": regime,
                "linear_cell": linear_cell,
                "nonlinear_cell": nonlinear_cell,
                "metric": "case_agreement",
                "direction": "n/a",
                "n_paired_cases": int(len(a)),
                "nearest_signature": float(np.sum(ea & ~eb)),
                "nonlinear_one_sparse": float(np.sum(~ea & eb)),
                "delta": float(np.sum(ea & eb)),
                "mean_paired_delta": float(np.sum(~ea & ~eb)),
                "ci_low": np.nan,
                "ci_high": np.nan,
            }
        )
    return pd.DataFrame(rows)


def tier_table(raw: pd.DataFrame, population: str) -> pd.DataFrame:
    """Performance split by identifiability tier, which is a split by mechanism."""
    frame = xm.summarise(raw, by=("cell_id", "method", "candidate_tier"))
    frame.insert(0, "population", population)
    return frame


def robustness_table(raw: pd.DataFrame, populations: dict[str, list[str]]) -> pd.DataFrame:
    """Headline metrics for each state population, side by side.

    This is the table that says whether reinstating ``locked_test_01`` changes a
    conclusion. It is deliberately compact: one row per (cell, method, metric),
    three value columns, and the differences.
    """
    summaries = {
        name: xm.summarise(subset(raw, states), by=("cell_id", "method"))
        for name, states in populations.items()
    }
    metrics = [
        "raw_exact_accuracy",
        "degeneracy_aware_accuracy",
        "singleton_conditioned_accuracy",
        "separable_conditioned_accuracy",
        "within_2_hop_accuracy",
        "median_graph_distance",
        "median_true_node_rank",
    ]
    rows: list[dict] = []
    reference = summaries["all_states"]
    for _, row in reference.iterrows():
        for metric in metrics:
            record = {
                "cell_id": row["cell_id"],
                "method": row["method"],
                "metric": metric,
                "direction": METRIC_DIRECTION[metric],
            }
            for name, table in summaries.items():
                match = table[
                    (table["cell_id"] == row["cell_id"]) & (table["method"] == row["method"])
                ]
                record[name] = float(match[metric].iloc[0]) if len(match) else np.nan
                record[f"n_cases_{name}"] = int(match["n_cases"].iloc[0]) if len(match) else 0
            record["all_minus_frozen"] = record["all_states"] - record["frozen_compatible"]
            record["all_minus_sound"] = record["all_states"] - record["hydraulically_sound"]
            record["exceeds_structural_ceiling_all_states"] = bool(
                metric == "raw_exact_accuracy" and record["all_states"] > STRUCTURAL_CEILING + 1e-12
            )
            rows.append(record)
    return pd.DataFrame(rows)


def scaling_table(raw_columns: pd.DataFrame, unit_columns: pd.DataFrame) -> pd.DataFrame:
    """NNLS/BVLS under raw and unit column scaling, on identical observations.

    Phase 2B established that the two scalings leave the mathematical optimal
    face unchanged and differ only in which point of a non-unique optimum the
    active-set algorithm walks to. This measures whether that algorithmic
    selection effect survives once the observations carry linearisation error and
    noise -- which is the question the clean-data result cannot answer.
    """
    frames = []
    for label, frame in (("raw", raw_columns), ("unit", unit_columns)):
        summary = xm.summarise(frame, by=("cell_id", "method"))
        summary.insert(0, "column_scaling", label)
        frames.append(summary)
    combined = pd.concat(frames, ignore_index=True)
    wide = combined.pivot_table(
        index=["cell_id", "method"], columns="column_scaling", values=[
            "raw_exact_accuracy", "degeneracy_aware_accuracy",
            "singleton_conditioned_accuracy", "separable_conditioned_accuracy",
            "median_true_node_rank", "mean_support_size",
            "solver_fallback_or_unconverged_rate",
        ],
    )
    wide.columns = [f"{metric}__{scaling}" for metric, scaling in wide.columns]
    wide = wide.reset_index()
    for metric in ("raw_exact_accuracy", "degeneracy_aware_accuracy",
                   "singleton_conditioned_accuracy", "separable_conditioned_accuracy",
                   "median_true_node_rank", "mean_support_size"):
        wide[f"{metric}__unit_minus_raw"] = wide[f"{metric}__unit"] - wide[f"{metric}__raw"]
    return wide


def observability_table(study: Path, dataset: str, raw: pd.DataFrame) -> pd.DataFrame:
    """Candidate response magnitude against the sensor-noise scale, and outcomes.

    The noise-norm reference ``3 sigma sqrt(n_sensors)`` is a *visual* scale for
    reading the response magnitudes against, not a detector threshold: no
    estimator in this study tests against it.
    """
    taxonomy = pd.read_csv(study / dataset / "tables" / "phase2b" / "candidate_taxonomy.csv")
    noise_sd = xm.MatrixConfig().noise_sd
    n_sensors = 12
    reference = 3.0 * noise_sd * np.sqrt(n_sensors)

    outcomes = (
        raw[raw["cell_id"].isin(["NLN", "NNN"])]
        .groupby(["true_node", "cell_id", "method"])["exact_correct"]
        .mean()
        .unstack(["cell_id", "method"])
    )
    outcomes.columns = [f"{cell}_{method}" for cell, method in outcomes.columns]
    outcomes = outcomes.reset_index()

    norms = (
        raw[(raw["cell_id"] == "NL0") & (raw["method"] == "nearest_signature")]
        .groupby(["true_node", "magnitude_fraction"])["observation_norm"]
        .mean()
        .unstack("magnitude_fraction")
    )
    norms.columns = [f"observation_norm_f{c:.2f}" for c in norms.columns]
    norms = norms.reset_index()

    merged = taxonomy.merge(norms, left_on="node", right_on="true_node", how="left").merge(
        outcomes, on="true_node", how="left"
    )
    merged["noise_norm_reference_m"] = reference
    for column in [c for c in merged.columns if c.startswith("observation_norm_f")]:
        merged[f"snr_{column.split('_f')[1]}"] = merged[column] / reference
    return merged


def run(study: Path, dataset: str, phase: str = "phase6", scaling_phase: str = "phase6_scaling_unit") -> Path:
    workstream = study / dataset
    raw_path = workstream / "raw" / phase / "point_estimation_matrix_raw.csv.gz"
    if not raw_path.is_file():
        raise FileNotFoundError(f"Phase 6 raw table not found: {raw_path}")
    out = workstream / "tables" / "phase7"
    out.mkdir(parents=True, exist_ok=True)

    print(f"[1/7] loading {raw_path.name} ...", flush=True)
    raw = pd.read_csv(raw_path)
    populations = state_populations(raw)
    print(
        "      populations: "
        + ", ".join(f"{name}={len(states)}" for name, states in populations.items()),
        flush=True,
    )

    print("[2/7] headline summaries per population ...", flush=True)
    summaries = []
    for name, states in populations.items():
        for by, tag in ((("cell_id", "method"), "overall"),
                        (("cell_id", "method", "magnitude_fraction"), "by_magnitude")):
            table = xm.summarise(subset(raw, states), by=by)
            table.insert(0, "grouping", tag)
            table.insert(0, "population", name)
            summaries.append(table)
    pd.concat(summaries, ignore_index=True).to_csv(out / "cell_method_summary_by_population.csv", index=False)

    print("[3/7] state-population robustness ...", flush=True)
    robustness = robustness_table(raw, populations)
    robustness.to_csv(out / "state_population_robustness.csv", index=False)

    print("[4/7] paired decompositions ...", flush=True)
    primary = subset(raw, populations["all_states"])
    deltas = pd.concat(
        [paired_delta_table(primary, "all_states"),
         paired_delta_table(subset(raw, populations["frozen_compatible"]), "frozen_compatible")],
        ignore_index=True,
    )
    deltas.to_csv(out / "paired_error_decomposition.csv", index=False)

    print("[5/7] linear versus nonlinear one-sparse ...", flush=True)
    one_sparse = pd.concat(
        [one_sparse_table(primary, "all_states"),
         one_sparse_table(subset(raw, populations["frozen_compatible"]), "frozen_compatible")],
        ignore_index=True,
    )
    one_sparse.to_csv(out / "one_sparse_comparison.csv", index=False)

    print("[6/7] candidate tiers and observability ...", flush=True)
    tier_table(primary, "all_states").to_csv(out / "candidate_tier_performance.csv", index=False)
    observability_table(study, dataset, primary).to_csv(out / "observability.csv", index=False)

    print("[7/7] NNLS raw-versus-unit scaling ...", flush=True)
    unit_path = workstream / "raw" / scaling_phase / "point_estimation_matrix_raw.csv.gz"
    if unit_path.is_file():
        unit = pd.read_csv(unit_path)
        linear_cells = [c.cell_id for c in xm.CELLS if c.inversion_model == "linear"]
        scaling = scaling_table(
            primary[primary["cell_id"].isin(linear_cells)],
            unit[unit["cell_id"].isin(linear_cells)],
        )
        scaling.to_csv(out / "column_scaling_sensitivity.csv", index=False)
    else:
        print(f"      (skipped: {unit_path} not present)", flush=True)

    manifest = {
        "study": "point_estimation_model_validation_v1 / phase7_analysis",
        "dataset": dataset,
        "source_raw": str(raw_path.relative_to(ROOT)).replace("\\", "/"),
        "n_raw_rows": int(len(raw)),
        "state_populations": {name: states for name, states in populations.items()},
        "population_notes": {
            "all_states": "the 25-state primary design",
            "frozen_compatible": (
                "the 23 states the frozen benchmark evaluated: the locked design minus "
                "locked_test_01, and no base state"
            ),
            "hydraulically_sound": (
                "all_states minus locked_test_01, whose Jacobian column 3 rests on a solve with a "
                "continuity residual of 5.4e-4 of total demand and opens a structural-twin gap of "
                "1.8e-3 -- four orders worse than the 2.5e-8 artefact Phase 2A declared blocking"
            ),
        },
        "structural_ceiling": STRUCTURAL_CEILING,
        "bootstrap_resamples": BOOTSTRAP_RESAMPLES,
        "bootstrap_seed": BOOTSTRAP_SEED,
    }
    (out / "analysis_manifest.json").write_text(json.dumps(manifest, indent=1), encoding="utf-8")
    print(f"  -> {out.relative_to(ROOT)}")
    return out


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--study", type=Path, default=DEFAULT_STUDY)
    parser.add_argument("--dataset", default=DEFAULT_DATASET)
    parser.add_argument("--phase", default="phase6")
    parser.add_argument("--scaling-phase", default="phase6_scaling_unit")
    args = parser.parse_args()
    run(args.study, args.dataset, args.phase, args.scaling_phase)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
