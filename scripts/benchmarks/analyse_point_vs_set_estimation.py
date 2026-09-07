#!/usr/bin/env python3
"""Derive every point-, rank-, and set-estimation metric from a stored score table.

This script touches no solver and no hydraulic model. It reads the score vectors
written by ``run_point_vs_set_estimation.py`` and turns them into the comparison
tables. Changing a tolerance, a set rule, a threshold, or adding a metric is a
re-run of this script alone, in seconds, not a re-run of the inversions.

The headline artefact is the **coverage-burden curve**: sweep the candidate-set
size ``k`` from 1 to the full candidate count and plot coverage against the metres
of pipe a crew would have to survey. Point estimation is the ``k=1`` left endpoint
of that curve, which is what makes point and set estimation commensurable rather
than two tables printed next to each other.

Reporting rules enforced here
-----------------------------
* The headline is the **locked-test** partition. Design and validation numbers are
  written too, clearly labelled, so the tuning path is auditable.
* Adaptive set rules are tuned on the **validation** partition and then evaluated
  once on locked test.
* Coverage is never reported without its set size and burden.
* Every subsample or truncation is logged into the output, never silently applied.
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

from research_pipeline import point_set_estimation as pse  # noqa: E402
from research_pipeline.hierarchical_bootstrap import (  # noqa: E402
    hierarchical_bootstrap,
    naive_iid_bootstrap,
    paired_contrast_bootstrap,
)
from scipy.sparse.csgraph import connected_components  # noqa: E402

HEADLINE_PARTITION = "locked_test"
TUNING_PARTITION = "validation"

#: Contrasts declared before the locked test was read. Each is (a, b, metric):
#: the reported quantity is the paired difference ``a - b``.
DECLARED_CONTRASTS: tuple[tuple[str, str, str], ...] = (
    ("nearest_signature", "nnls_bvls", "exact_hit"),
    ("nearest_signature", "nnls_bvls", "within_2_hop"),
    ("nearest_signature", "nnls_bvls", "point_error_hop"),
    ("ridge", "nnls_bvls", "exact_hit"),
    ("lasso", "nnls_bvls", "exact_hit"),
    ("nearest_signature", "nnls_bvls", "top5_coverage"),
)

#: Component counting is the one metric with no vectorised form, so it runs on a
#: seeded subsample. The size is recorded in the output; it is not a silent cap.
COMPONENT_SUBSAMPLE = 8000
COMPONENT_K_VALUES: tuple[int, ...] = (1, 2, 3, 5, 7, 10, 15, 20)
COMPONENT_SEED = 20260816

BOOTSTRAP_RESAMPLES = 1000
BOOTSTRAP_SEED = 20260817

# The top of this grid is deliberately dense. On strongly collinear columns a
# large block of candidates sits within a few percent of the maximum score, so
# tau = 0.98 can still admit thirty nodes; without the near-one values the tuner
# cannot reach a small set at all and the "matched size" comparison is not matched.
TAU_GRID = tuple(np.round(np.concatenate([
    np.linspace(0.02, 0.98, 49),
    [0.985, 0.99, 0.995, 0.999, 0.9995, 0.9999, 0.99999],
]), 6))
MASS_GRID = tuple(np.round(np.linspace(0.05, 0.99, 48), 4))
MATCHED_SIZE_TARGETS: tuple[int, ...] = (3, 5, 7)


def _repo_relative(path: Path) -> str:
    """Repository-relative path when possible, absolute otherwise (smoke packages)."""
    try:
        return str(path.relative_to(ROOT)).replace("\\", "/")
    except ValueError:
        return str(path).replace("\\", "/")


def load_package(package: Path):
    """Read the trial table, score/order arrays, and precompute bundle."""
    trials = pd.read_csv(package / "trials.csv.gz")
    scores = np.load(package / "scores.npy")
    order = np.load(package / "order.npy").astype(int)
    precompute = np.load(package / "precompute.npz")
    config = json.loads((package / "run_config.json").read_text(encoding="utf-8"))
    state_index = pd.read_csv(package / "precompute_state_index.csv")
    if len(trials) != scores.shape[0] or len(trials) != order.shape[0]:
        raise RuntimeError("stored arrays are not row-aligned with the trial table")
    return trials, scores, order, precompute, config, state_index


def candidate_geometry(precompute) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """Hop/length distances over candidates plus the pipe-incidence structure."""
    positions = precompute["candidate_positions"]
    hop = precompute["hop_all"][np.ix_(positions, positions)]
    length = precompute["length_all"][np.ix_(positions, positions)]
    return hop, length, positions, precompute["edge_ends"], precompute["edge_lengths"]


def node_edge_incidence(positions: np.ndarray, ends: np.ndarray) -> np.ndarray:
    """Boolean ``(n_candidates, n_edges)`` matrix: which pipes touch each candidate."""
    incidence = np.zeros((len(positions), ends.shape[0]), dtype=bool)
    for index, node in enumerate(positions):
        incidence[index] = (ends[:, 0] == node) | (ends[:, 1] == node)
    return incidence


def confusable_masks(trials: pd.DataFrame, precompute, state_index: pd.DataFrame, alpha: float) -> np.ndarray:
    """Per-row boolean mask of candidates confusable with the truth at its magnitude."""
    separability = precompute["separability"]
    lookup = {row.state_id: int(row.state_index) for row in state_index.itertuples()}
    critical = pse.separability_critical_distance(alpha)

    truth = trials["true_column"].to_numpy(dtype=int)
    magnitude = trials["magnitude"].to_numpy(dtype=float)
    state_position = trials["state_id"].map(lookup).to_numpy(dtype=int)

    rows = np.empty((len(trials), separability.shape[1]), dtype=bool)
    for position in np.unique(state_position):
        selector = state_position == position
        distances = separability[position][truth[selector]]
        rows[selector] = (magnitude[selector][:, None] * distances) < critical
    rows[np.arange(len(trials)), truth] = True
    return rows


# --- summaries ---------------------------------------------------------------


def point_summary(trials: pd.DataFrame, d_cat: int) -> pd.DataFrame:
    """Point-estimate table, one row per partition x method."""
    records = []
    for (partition, method), group in trials.groupby(["partition", "method"], sort=True):
        records.append({"partition": partition, "method": method, **pse.point_metrics(group, d_cat)})
    return pd.DataFrame(records)


def rank_summary(trials: pd.DataFrame) -> pd.DataFrame:
    """Ranked-estimate table, one row per partition x method."""
    records = []
    for (partition, method), group in trials.groupby(["partition", "method"], sort=True):
        records.append({"partition": partition, "method": method, **pse.rank_metrics(group)})
    return pd.DataFrame(records)


def cmc_table(trials: pd.DataFrame, n_candidates: int) -> pd.DataFrame:
    """CMC curves at hop tolerance 0, 1, 2 for the headline partition."""
    frames = []
    subset = trials[trials["partition"] == HEADLINE_PARTITION]
    for method, group in subset.groupby("method", sort=True):
        for tolerance in (0, 1, 2):
            curve = pse.cmc_curve(group, f"tolerant_rank_d{tolerance}", n_candidates)
            curve["method"] = method
            curve["tolerance_hops"] = tolerance
            frames.append(curve)
    return pd.concat(frames, ignore_index=True)


def coverage_burden_curve(
    trials: pd.DataFrame,
    order: np.ndarray,
    hop: np.ndarray,
    length: np.ndarray,
    incidence: np.ndarray,
    edge_lengths: np.ndarray,
    confusable: np.ndarray,
    partition: str,
) -> pd.DataFrame:
    """Sweep top-k and record coverage against burden, size, and near-miss geometry.

    Every quantity is accumulated *incrementally* in k. A naive implementation
    would rebuild each candidate set from scratch and cost 44x more; the
    incremental form is what makes the full sweep a few seconds instead of an hour.
    """
    selector = (trials["partition"] == partition).to_numpy()
    rows = np.flatnonzero(selector)
    if rows.size == 0:
        return pd.DataFrame()

    sub_order = order[rows]
    truth = trials["true_column"].to_numpy(dtype=int)[rows]
    methods = trials["method"].to_numpy()[rows]
    true_rank = trials["true_rank"].to_numpy(dtype=int)[rows]
    sub_confusable = confusable[rows]
    confusable_size = sub_confusable.sum(axis=1).astype(float)

    n_rows, n_candidates = sub_order.shape
    truth_hop = hop[truth]
    truth_len = length[truth]

    reached = np.zeros((n_rows, incidence.shape[1]), dtype=bool)
    running_min_hop = np.full(n_rows, np.inf)
    running_min_len = np.full(n_rows, np.inf)
    running_diameter = np.zeros(n_rows)
    intersection = np.zeros(n_rows)

    records: list[dict] = []
    unique_methods = np.unique(methods)

    for k in range(1, n_candidates + 1):
        newest = sub_order[:, k - 1]
        reached |= incidence[newest]
        burden = reached @ edge_lengths

        running_min_hop = np.minimum(running_min_hop, truth_hop[np.arange(n_rows), newest])
        running_min_len = np.minimum(running_min_len, truth_len[np.arange(n_rows), newest])

        if k > 1:
            previous = sub_order[:, : k - 1]
            pairwise = hop[newest][np.arange(n_rows)[:, None], previous]
            running_diameter = np.maximum(running_diameter, pairwise.max(axis=1))

        intersection += sub_confusable[np.arange(n_rows), newest]
        union = confusable_size + k - intersection
        jaccard = np.where(union > 0, intersection / np.where(union > 0, union, 1.0), np.nan)

        covered = (true_rank <= k).astype(float)
        for method in unique_methods:
            mask = methods == method
            records.append(
                {
                    "partition": partition,
                    "method": method,
                    "k": k,
                    "coverage": float(covered[mask].mean()),
                    "mean_set_size": float(k),
                    "mean_survey_length_m": float(burden[mask].mean()),
                    "mean_miss_distance_hop": float(np.where(covered[mask] > 0, 0.0, running_min_hop[mask]).mean()),
                    "mean_miss_distance_len_m": float(np.where(covered[mask] > 0, 0.0, running_min_len[mask]).mean()),
                    "mean_set_diameter_hop": float(running_diameter[mask].mean()),
                    "mean_family_jaccard": float(np.nanmean(jaccard[mask])),
                }
            )
    return pd.DataFrame(records)


def component_subsample(
    trials: pd.DataFrame,
    order: np.ndarray,
    positions: np.ndarray,
    ends: np.ndarray,
    partition: str,
) -> tuple[pd.DataFrame, dict]:
    """Connected-component count of the induced subgraph, on a seeded subsample.

    A 5-node connected chunk is one site visit; 5 scattered nodes is five. Nobody
    reports this, and it is the metric most likely to separate a genuinely useful
    region estimate from a merely large one.
    """
    selector = np.flatnonzero((trials["partition"] == partition).to_numpy())
    rng = np.random.default_rng(COMPONENT_SEED)
    methods = trials["method"].to_numpy()

    chosen: list[np.ndarray] = []
    for method in np.unique(methods[selector]):
        pool = selector[methods[selector] == method]
        take = min(COMPONENT_SUBSAMPLE, pool.size)
        chosen.append(rng.choice(pool, size=take, replace=False))
    sample = np.concatenate(chosen)

    node_of = {int(node): index for index, node in enumerate(positions)}
    edge_pairs = [
        (node_of[int(a)], node_of[int(b)])
        for a, b in ends
        if int(a) in node_of and int(b) in node_of
    ]

    records: list[dict] = []
    for k in COMPONENT_K_VALUES:
        sets = order[sample][:, :k]
        for method in np.unique(methods[sample]):
            mask = methods[sample] == method
            counts = []
            for row in sets[mask]:
                members = set(int(v) for v in row)
                if len(members) == 1:
                    counts.append(1.0)
                    continue
                index = {node: position for position, node in enumerate(sorted(members))}
                adjacency = np.eye(len(members), dtype=bool)
                for a, b in edge_pairs:
                    if a in members and b in members:
                        adjacency[index[a], index[b]] = adjacency[index[b], index[a]] = True
                counts.append(float(connected_components(adjacency, directed=False)[0]))
            records.append(
                {
                    "partition": partition,
                    "method": method,
                    "k": k,
                    "mean_components": float(np.mean(counts)),
                    "fraction_single_component": float(np.mean(np.asarray(counts) == 1.0)),
                    "n_sampled": int(mask.sum()),
                }
            )
    provenance = {
        "component_subsample_per_method": int(COMPONENT_SUBSAMPLE),
        "component_subsample_seed": int(COMPONENT_SEED),
        "component_k_values": list(COMPONENT_K_VALUES),
        "note": "component counting has no vectorised form; every other set metric uses all rows",
    }
    return pd.DataFrame(records), provenance


def adaptive_rule_comparison(
    trials: pd.DataFrame,
    scores: np.ndarray,
    order: np.ndarray,
    incidence: np.ndarray,
    edge_lengths: np.ndarray,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Tune adaptive set rules on validation, then evaluate once on locked test.

    The comparison is at *matched mean set size*: an adaptive rule that simply
    returns bigger sets is not better, it is more expensive. If the adaptive rule
    ties or loses at matched size, the score magnitudes carry no usable confidence
    information -- an honest negative result that motivates calibration as future
    work rather than a failure to report.
    """
    truth = trials["true_column"].to_numpy(dtype=int)
    methods = trials["method"].to_numpy()
    partitions = trials["partition"].to_numpy()
    rows_all = np.arange(len(trials))

    def evaluate_chunked(mask: np.ndarray, rows_of: np.ndarray, selector: np.ndarray, chunk: int = 4000) -> dict:
        """Coverage, size, and burden for a membership mask, bounded in memory.

        The obvious vectorised form materialises an ``(n_rows, n_candidates,
        n_edges)`` array, which is tens of gigabytes here; accumulating pipe
        incidence candidate-by-candidate keeps it to one boolean block per chunk.
        """
        covered_total = 0.0
        size_total = 0.0
        burden_total = 0.0
        count = 0
        for start in range(0, selector.size, chunk):
            block = selector[start : start + chunk]
            chosen = mask[block]
            truth_block = truth[rows_of[block]]
            covered_total += float(chosen[np.arange(chosen.shape[0]), truth_block].sum())
            size_total += float(chosen.sum())
            reached = np.zeros((chosen.shape[0], incidence.shape[1]), dtype=bool)
            for candidate in range(chosen.shape[1]):
                hit = chosen[:, candidate]
                if hit.any():
                    reached[hit] |= incidence[candidate]
            burden_total += float((reached @ edge_lengths).sum())
            count += block.size
        return {
            "coverage": covered_total / count,
            "mean_set_size": size_total / count,
            "mean_survey_length_m": burden_total / count,
        }

    tuning_records: list[dict] = []
    result_records: list[dict] = []

    for method in np.unique(methods):
        # The oracle is excluded: its scores are a shifted residual, not a
        # magnitude or a confidence, so a relative threshold on them has no
        # meaning and a "set" built from them would not be interpretable.
        if method in pse.ORACLE_METHODS:
            continue
        is_method = methods == method
        validation = rows_all[is_method & (partitions == TUNING_PARTITION)]
        locked = rows_all[is_method & (partitions == HEADLINE_PARTITION)]
        if validation.size == 0 or locked.size == 0:
            continue

        rules: list[tuple[str, tuple]] = [("relative_threshold", TAU_GRID)]
        if method in pse.MASS_LIKE_METHODS:
            rules.append(("cumulative_mass", MASS_GRID))

        for rule_name, grid in rules:
            sizes = []
            for parameter in grid:
                if rule_name == "relative_threshold":
                    mask = pse.relative_threshold_sets(scores[validation], float(parameter))
                else:
                    mask = pse.cumulative_mass_sets(scores[validation], order[validation], float(parameter))
                mean_size = float(mask.sum(axis=1).mean())
                sizes.append(mean_size)
                tuning_records.append(
                    {"method": method, "rule": rule_name, "parameter": float(parameter), "validation_mean_set_size": mean_size}
                )

            for target in MATCHED_SIZE_TARGETS:
                best = int(np.argmin(np.abs(np.asarray(sizes) - target)))
                parameter = float(grid[best])

                if rule_name == "relative_threshold":
                    locked_mask = pse.relative_threshold_sets(scores[locked], parameter)
                else:
                    locked_mask = pse.cumulative_mass_sets(scores[locked], order[locked], parameter)
                adaptive = evaluate_chunked(locked_mask, locked, np.arange(locked.size))
                adaptive_mask_rows = locked

                fixed_mask = pse.fixed_size_sets(order[locked], target)
                fixed = evaluate_chunked(fixed_mask, locked, np.arange(locked.size))

                # A rule that simply returns bigger sets is not better, it is more
                # expensive. If the tuner could not hit the target mean size, the
                # honest comparison is against the fixed-k rule of the size the
                # adaptive rule *actually* produced, not the size it was aiming for.
                realised = int(round(adaptive["mean_set_size"]))
                realised = min(max(realised, 1), int(order.shape[1]))
                fair_mask = pse.fixed_size_sets(order[locked], realised)
                fair = evaluate_chunked(fair_mask, locked, np.arange(locked.size))
                size_error = abs(adaptive["mean_set_size"] - target)

                result_records.append(
                    {
                        "method": method,
                        "rule": rule_name,
                        "matched_target_k": target,
                        "tuned_parameter": parameter,
                        "validation_mean_set_size": sizes[best],
                        "adaptive_coverage": adaptive["coverage"],
                        "adaptive_mean_set_size": adaptive["mean_set_size"],
                        "adaptive_mean_survey_length_m": adaptive["mean_survey_length_m"],
                        "fixed_coverage": fixed["coverage"],
                        "fixed_mean_set_size": fixed["mean_set_size"],
                        "fixed_mean_survey_length_m": fixed["mean_survey_length_m"],
                        "coverage_advantage_adaptive_minus_fixed": adaptive["coverage"] - fixed["coverage"],
                        "size_match_error": size_error,
                        "size_matched": bool(size_error <= 0.5),
                        "fair_fixed_k": realised,
                        "fair_fixed_coverage": fair["coverage"],
                        "fair_fixed_mean_survey_length_m": fair["mean_survey_length_m"],
                        "coverage_advantage_at_realised_size": adaptive["coverage"] - fair["coverage"],
                        "n_locked_rows": int(adaptive_mask_rows.size),
                    }
                )

    return pd.DataFrame(tuning_records), pd.DataFrame(result_records)


def decomposition_table(trials: pd.DataFrame) -> pd.DataFrame:
    """Exact / confusable / genuine-failure shares under every ambiguity construction."""
    constructions = ["sep"]
    for threshold in (95, 98, 99):
        constructions.extend([f"single{threshold}", f"clique{threshold}"])

    records = []
    subset = trials[trials["partition"] == HEADLINE_PARTITION]
    for method, group in subset.groupby("method", sort=True):
        for construction in constructions:
            if f"{construction}_same_group" not in group.columns:
                continue
            records.append(
                {
                    "partition": HEADLINE_PARTITION,
                    "method": method,
                    "construction": construction,
                    **pse.error_decomposition(group, construction),
                }
            )
    return pd.DataFrame(records)


def ambiguity_reference_table(trials: pd.DataFrame, confusable: np.ndarray) -> pd.DataFrame:
    """The achievable ceiling, measured rather than assumed.

    An earlier version of this table reported ``mean(1 / |C|)`` -- the accuracy of
    an estimator that identifies the confusable set and then guesses uniformly
    inside it -- as an upper bound. That is wrong, and the data said so: the
    deployable estimators beat it. Confusability at a 5% *pairwise* error rate does
    not force uniform guessing, because a pair just inside the threshold is still
    resolved correctly about 95% of the time. The quantity is far too pessimistic
    to be a bound and is retained here only as a descriptive measure of how large
    the ambiguous neighbourhood is.

    The ``matched_filter_*`` columns are the empirical accuracy of ``oracle_ml``,
    the known-magnitude matched filter. That is *also* not a ceiling: it is optimal
    only for the idealised linear, matched forward model, and the amplitude-free
    nearest-signature rule beats it on this data because the real observations come
    from a nonlinear solve and, on half the locked-test states, from perturbed
    parameters. It is reported as a reference whose degradation with leak size and
    with model mismatch quantifies that departure.

    The honest summary is that this study has no clean closed-form ceiling. What it
    has is a measured best-achieved rule and a measured cost of model error.
    """
    one_method = trials["method"].iloc[0]
    selector = (trials["method"] == one_method).to_numpy()
    sizes = confusable[selector].sum(axis=1).astype(float)
    subset = trials.loc[selector, ["partition", "magnitude_fraction"]].copy()
    subset["confusable_set_size"] = sizes

    oracle = trials[trials["method"] == "oracle_ml"]
    matched_exact = {}
    matched_within2 = {}
    if not oracle.empty:
        for keys, group in oracle.groupby(["partition", "magnitude_fraction"], sort=True):
            matched_exact[keys] = float((group["point_error_hop"] == 0).mean())
            matched_within2[keys] = float((group["point_error_hop"] <= 2).mean())
        for partition, group in oracle.groupby("partition", sort=True):
            matched_exact[(partition, "all")] = float((group["point_error_hop"] == 0).mean())
            matched_within2[(partition, "all")] = float((group["point_error_hop"] <= 2).mean())

    def _record(partition: str, level, group_sizes: np.ndarray) -> dict:
        return {
            "partition": partition,
            "magnitude_fraction": level,
            "n_scenarios": int(len(group_sizes)),
            "mean_confusable_set_size": float(group_sizes.mean()),
            "median_confusable_set_size": float(np.median(group_sizes)),
            "share_uniquely_identifiable": float(np.mean(group_sizes == 1.0)),
            "uniform_guess_within_set": float(np.mean(1.0 / group_sizes)),
            "matched_filter_exact_accuracy": matched_exact.get((partition, level), float("nan")),
            "matched_filter_within_2_hop": matched_within2.get((partition, level), float("nan")),
        }

    records = []
    for (partition, fraction), group in subset.groupby(["partition", "magnitude_fraction"], sort=True):
        records.append(_record(partition, fraction, group["confusable_set_size"].to_numpy()))
    for partition, group in subset.groupby("partition", sort=True):
        records.append(_record(partition, "all", group["confusable_set_size"].to_numpy()))
    return pd.DataFrame(records)


def conditioning_table(trials: pd.DataFrame, d_cat: int) -> pd.DataFrame:
    """Headline metrics sliced by magnitude, demand period, mismatch, and difficulty."""
    subset = trials[trials["partition"] == HEADLINE_PARTITION].copy()
    quartiles = subset["nearest_competitor_separation"].quantile([0.25, 0.5, 0.75]).to_numpy()
    subset["separation_quartile"] = np.digitize(subset["nearest_competitor_separation"], quartiles) + 1
    subset["sep_group_size_band"] = pd.cut(
        subset["sep_group_size"], bins=[0, 1, 2, 4, 8, 1000], labels=["1", "2", "3-4", "5-8", "9+"]
    )

    records = []
    axes = {
        "magnitude_fraction": "magnitude_fraction",
        "demand_period": "demand_period",
        "is_model_mismatch": "is_model_mismatch",
        "separation_quartile": "separation_quartile",
        "sep_group_size_band": "sep_group_size_band",
    }
    for axis_name, column in axes.items():
        for (method, level), group in subset.groupby(["method", column], observed=True, sort=True):
            records.append(
                {
                    "axis": axis_name,
                    "level": str(level),
                    "method": method,
                    **pse.point_metrics(group, d_cat),
                    "top5_coverage": float((group["true_rank"] <= 5).mean()),
                }
            )
    return pd.DataFrame(records)


def bootstrap_table(trials: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Paired hierarchical bootstrap on the pre-declared contrasts, plus a pairing check."""
    subset = trials[trials["partition"] == HEADLINE_PARTITION].copy()
    subset["exact_hit"] = (subset["point_error_hop"] == 0).astype(float)
    subset["within_2_hop"] = (subset["point_error_hop"] <= 2).astype(float)
    subset["top5_coverage"] = (subset["true_rank"] <= 5).astype(float)

    records = []
    for method_a, method_b, metric in DECLARED_CONTRASTS:
        available = set(subset["method"].unique())
        if method_a not in available or method_b not in available:
            continue
        result = paired_contrast_bootstrap(
            subset,
            method_column="method",
            method_a=method_a,
            method_b=method_b,
            value_column=metric,
            n_resamples=BOOTSTRAP_RESAMPLES,
            seed=BOOTSTRAP_SEED,
        )
        records.append(
            {
                "contrast": f"{method_a} - {method_b}",
                "metric": metric,
                **result.as_dict(),
                "excludes_zero": bool(result.ci_low > 0.0 or result.ci_high < 0.0),
            }
        )

    # Phase-5 check: the paired interval must be tighter than the unpaired one, or
    # the pairing is not actually wired through.
    pairing_records = []
    for metric in ("exact_hit", "within_2_hop"):
        for method in sorted(subset["method"].unique()):
            arm = subset[subset["method"] == method]

            def statistic(frame: pd.DataFrame, _metric=metric) -> float:
                return float(frame[_metric].mean())

            clustered = hierarchical_bootstrap(
                arm, statistic, n_resamples=BOOTSTRAP_RESAMPLES, seed=BOOTSTRAP_SEED
            )
            naive = naive_iid_bootstrap(arm, statistic, n_resamples=BOOTSTRAP_RESAMPLES, seed=BOOTSTRAP_SEED)
            pairing_records.append(
                {
                    "method": method,
                    "metric": metric,
                    "clustered_point": clustered.point_estimate,
                    "clustered_ci_low": clustered.ci_low,
                    "clustered_ci_high": clustered.ci_high,
                    "clustered_width": clustered.ci_high - clustered.ci_low,
                    "naive_iid_ci_low": naive.ci_low,
                    "naive_iid_ci_high": naive.ci_high,
                    "naive_iid_width": naive.ci_high - naive.ci_low,
                }
            )
    return pd.DataFrame(records), pd.DataFrame(pairing_records)


def check_invariants(curve: pd.DataFrame) -> list[str]:
    """Phase-4 definition of done: coverage must be monotone non-decreasing in k."""
    problems = []
    for (partition, method), group in curve.groupby(["partition", "method"], sort=True):
        ordered = group.sort_values("k")["coverage"].to_numpy()
        if np.any(np.diff(ordered) < -1e-12):
            problems.append(f"coverage is not monotone in k for {method} ({partition})")
    return problems


def check_confusability_roundtrip(trials: pd.DataFrame, confusable: np.ndarray) -> dict:
    """Confirm the analysis reproduces the confusability the runner recorded.

    The runner evaluates separability in float64 and stores the distance matrix as
    float32; this layer recomputes membership from the stored copy. Rows whose
    amplitude-scaled separation sits within rounding distance of the critical value
    could therefore be classified differently in the two places. The disagreement
    count is measured and reported rather than assumed to be zero.
    """
    recomputed = confusable[np.arange(len(trials)), trials["n_hat_column"].to_numpy(dtype=int)]
    stored = trials["sep_same_group"].to_numpy(dtype=bool)
    disagreements = int(np.count_nonzero(recomputed != stored))
    return {
        "confusability_roundtrip_disagreements": disagreements,
        "confusability_roundtrip_rate": float(disagreements / max(len(trials), 1)),
        "confusability_roundtrip_note": (
            "runner computes in float64 and stores float32; a non-zero count is rounding at the "
            "critical distance, not a logic error, and is reported so it cannot hide"
        ),
    }


def analyse(package: Path) -> dict:
    """Run the whole derivation and write every table beside the trial data."""
    trials, scores, order, precompute, config, state_index = load_package(package)
    d_cat = int(config["d_cat_hops"])
    alpha = float(config["separability_alpha"])

    hop, length, positions, ends, edge_lengths = candidate_geometry(precompute)
    incidence = node_edge_incidence(positions, ends)
    confusable = confusable_masks(trials, precompute, state_index, alpha)
    n_candidates = hop.shape[0]

    output = package / "analysis"
    output.mkdir(parents=True, exist_ok=True)

    points = point_summary(trials, d_cat)
    ranks = rank_summary(trials)
    cmc = cmc_table(trials, n_candidates)
    decomposition = decomposition_table(trials)
    ceiling = ambiguity_reference_table(trials, confusable)
    conditioning = conditioning_table(trials, d_cat)

    curves = []
    for partition in sorted(trials["partition"].unique()):
        curves.append(
            coverage_burden_curve(
                trials, order, hop, length, incidence, edge_lengths, confusable, partition
            )
        )
    curve = pd.concat([c for c in curves if not c.empty], ignore_index=True)

    components, component_provenance = component_subsample(trials, order, positions, ends, HEADLINE_PARTITION)
    tuning, adaptive = adaptive_rule_comparison(trials, scores, order, incidence, edge_lengths)
    contrasts, pairing = bootstrap_table(trials)

    problems = check_invariants(curve)

    points.to_csv(output / "point_estimation_summary.csv", index=False)
    ranks.to_csv(output / "rank_estimation_summary.csv", index=False)
    cmc.to_csv(output / "cmc_curves.csv", index=False)
    curve.to_csv(output / "coverage_burden_curve.csv", index=False)
    components.to_csv(output / "set_components.csv", index=False)
    tuning.to_csv(output / "adaptive_rule_tuning_validation.csv", index=False)
    adaptive.to_csv(output / "adaptive_vs_fixed_locked_test.csv", index=False)
    decomposition.to_csv(output / "error_decomposition.csv", index=False)
    ceiling.to_csv(output / "ambiguity_reference.csv", index=False)
    conditioning.to_csv(output / "conditioning_slices.csv", index=False)
    contrasts.to_csv(output / "bootstrap_contrasts.csv", index=False)
    pairing.to_csv(output / "bootstrap_pairing_check.csv", index=False)

    manifest = {
        "package": _repo_relative(package),
        "headline_partition": HEADLINE_PARTITION,
        "tuning_partition": TUNING_PARTITION,
        "n_rows": int(len(trials)),
        "n_candidates": int(n_candidates),
        "d_cat_hops": d_cat,
        "separability_alpha": alpha,
        "declared_contrasts": [list(c) for c in DECLARED_CONTRASTS],
        "bootstrap_resamples": BOOTSTRAP_RESAMPLES,
        "bootstrap_seed": BOOTSTRAP_SEED,
        "matched_size_targets": list(MATCHED_SIZE_TARGETS),
        **component_provenance,
        **check_confusability_roundtrip(trials, confusable),
        "invariant_violations": problems,
    }
    (output / "analysis_manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    return manifest


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument(
        "--package",
        default=str(
            ROOT
            / "results"
            / "workstreams"
            / "point_vs_set_estimation_v1"
            / "titahi_bay_gloaming_hill_n45_sensors12"
        ),
    )
    args = parser.parse_args()
    manifest = analyse(Path(args.package))
    print(json.dumps(manifest, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
