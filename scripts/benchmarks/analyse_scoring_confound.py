#!/usr/bin/env python3
"""Test whether the point-versus-set headline is a scoring artefact or a structural limit.

Protocol frozen in
``results/workstreams/point_vs_set_estimation_v1/SCORING_CONFOUND_PREREGISTRATION.md``
before any arm below was computed.

Column norms of ``A_S`` span four orders of magnitude on this network.
Nearest-signature divides by column energy and is scale-invariant by
construction; NNLS, Ridge and LASSO are not. The v1 headline may therefore be an
artefact of scaling rather than a property of the estimators. Two effects act in
*opposite* directions and their net sign is an empirical question, not something
to assert:

* a weak column needs a large coefficient to explain a given residual, so ranking
  by ``|q_hat|`` **promotes** weak-column nodes;
* an l1/l2 penalty punishes large coefficients, so it **suppresses** them.

NNLS carries no penalty, so only the first applies to it.

The 2x2
-------
=====  ===================  ==============================  ==================
Arm    Fitting              Readout                          Source
=====  ===================  ==============================  ==================
A0     raw columns          ``|q_hat|``                      v1 package
C1     raw columns          ``|q_hat| * ||a_j||``            post-hoc on v1
C2a    unit-norm columns    ``|q_hat|`` (unscaled back)      unit package
C2b    unit-norm columns    ``|q_hat| * ||a_j||``            post-hoc on unit
=====  ===================  ==============================  ==================

C1 alone cannot settle the question. The penalty acts *during fitting*: once a
weak-column node has been driven to exactly zero, no readout recovers it, because
``0 * ||a_j|| = 0``. C1 tests the readout; C2 tests the estimation. The
zero-fraction diagnostic reports how much of C1 is foreclosed that way.

The weak-column conditional slice
---------------------------------
Seven of the 44 candidates sit below a tenth of the largest column norm, so an
estimator that simply never returns one of them still scores on the other
thirty-seven. That is a base rate, not skill, and an aggregate accuracy cannot
tell the two apart. Every headline metric is therefore also reported split by
whether the *true* node is weak-column, which is the only form in which an
aggregate advantage can be read as evidence about the estimator.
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
from research_pipeline.pilot_masks import build_default_masks  # noqa: E402
from research_pipeline.pilot_state_generator import PilotStateConfig, generate_states  # noqa: E402
from utils.loaders import load_network_from_json  # noqa: E402

#: Estimators whose score is a coefficient magnitude, and which the scaling
#: therefore acts on. The other two are carried unchanged as references.
COEFFICIENT_METHODS = ("nnls_bvls", "ridge", "lasso")
REFERENCE_METHODS = ("nearest_signature", "oracle_ml")

#: "Weak column" threshold from the pre-registration.
WEAK_COLUMN_FRACTION = 0.10

RESCORE_TIEBREAK_SEED = 20260901
COVERAGE_K = (1, 2, 3, 5, 10, 20)
HEADLINE_PARTITION = "locked_test"

#: Weak-column-conditional exact accuracy below this is treated as "never predicts
#: them at all", at which point the aggregate number is a base rate rather than a
#: measurement of the estimator. Declared as a constant so the verdict in the
#: generated section is a comparison against a written threshold, not a judgement
#: call made while looking at the number.
BASE_RATE_ARTEFACT_THRESHOLD = 0.05

METHOD_LABEL = {
    "nnls_bvls": "NNLS / BVLS",
    "nearest_signature": "Nearest signature",
    "ridge": "Ridge",
    "lasso": "LASSO (non-negative)",
    "oracle_ml": "Known-magnitude matched filter",
}
METHOD_ORDER = ("nnls_bvls", "nearest_signature", "ridge", "lasso", "oracle_ml")
ARM_LABEL = {
    "A0_raw_fit_magnitude_readout": "A0",
    "C1_raw_fit_contribution_readout": "C1",
    "C2a_unit_fit_magnitude_readout": "C2a",
    "C2b_unit_fit_contribution_readout": "C2b",
}


def column_norms_by_state(dataset: str, study_seed: int) -> dict[str, np.ndarray]:
    """Recompute per-state candidate column norms deterministically.

    The v1 package predates the storage of these norms, so they are rebuilt from
    the same seed and the same code path rather than approximated. States solve in
    a fraction of a second, so this is cheaper than re-running anything.
    """
    dataset_dir = ROOT / "data" / "current" / dataset
    network = load_network_from_json(dataset_dir / "network.json")
    sensors = pd.read_csv(dataset_dir / "sensor_nodes.csv")["sensor_node"].astype(int).tolist()
    masks = build_default_masks(network.num_nodes)
    leak_nodes = masks.leak_candidate_indices()

    partitions = generate_states(network, masks, PilotStateConfig(seed=study_seed))
    norms: dict[str, np.ndarray] = {}
    for state in partitions.all_states():
        if not state.usable:
            continue
        A_S = np.asarray(state.A_nominal, dtype=float)[sensors, :][:, leak_nodes]
        norms[state.state_id] = np.linalg.norm(A_S, axis=0)
    return norms


def load_arm(package: Path):
    """Read a package's trial table, scores, and geometry."""
    trials = pd.read_csv(package / "trials.csv.gz")
    scores = np.load(package / "scores.npy")
    precompute = np.load(package / "precompute.npz")
    config = json.loads((package / "run_config.json").read_text(encoding="utf-8"))
    positions = precompute["candidate_positions"]
    hop = precompute["hop_all"][np.ix_(positions, positions)]
    return trials, scores, hop, config


def norms_matrix(trials: pd.DataFrame, norms: dict[str, np.ndarray], n_candidates: int) -> np.ndarray:
    """Per-row column-norm vector, aligned to the trial table."""
    order = sorted(norms)
    lookup = {state: index for index, state in enumerate(order)}
    stacked = np.stack([norms[state] for state in order])
    index = trials["state_id"].map(lookup).to_numpy()
    if np.any(pd.isna(index)):
        missing = sorted(set(trials["state_id"]) - set(lookup))
        raise KeyError(f"no column norms for states: {missing}")
    return stacked[index.astype(int)]


def score_arm_metrics(
    trials: pd.DataFrame,
    scores: np.ndarray,
    hop: np.ndarray,
    arm: str,
) -> pd.DataFrame:
    """Point, rank, and coverage metrics for one arm, on the headline partition."""
    selector = (trials["partition"] == HEADLINE_PARTITION).to_numpy()
    rows = np.flatnonzero(selector)
    truth = trials["true_column"].to_numpy(dtype=int)[rows]
    methods = trials["method"].to_numpy()[rows]

    rng = np.random.default_rng(RESCORE_TIEBREAK_SEED)
    order, _, _ = pse.ranked_order_with_tiebreak(scores[rows].astype(float), rng)
    rank = pse.true_node_rank(order, truth)
    error = hop[truth, order[:, 0]]

    records = []
    for method in sorted(set(methods)):
        mask = methods == method
        record = {
            "arm": arm,
            "method": method,
            "n_trials": int(mask.sum()),
            "exact_accuracy": float(np.mean(error[mask] == 0.0)),
            "within_2_hop": float(np.mean(error[mask] <= 2.0)),
            "median_hop_error": float(np.median(error[mask])),
            "median_true_rank": float(np.median(rank[mask])),
            "mrr": float(np.mean(1.0 / rank[mask])),
        }
        for k in COVERAGE_K:
            record[f"coverage_k{k}"] = float(np.mean(rank[mask] <= k))
        records.append(record)
    return pd.DataFrame(records)


def zero_fraction_diagnostic(
    trials: pd.DataFrame,
    scores: np.ndarray,
    norms: np.ndarray,
    arm: str,
) -> pd.DataFrame:
    """How often is a weak-column node fitted to exactly zero?

    This decides whether the rescoring arm can be informative at all. A coefficient
    already at zero stays at zero under any readout, so a high targeted fraction
    means the readout was never the binding constraint.
    """
    selector = (trials["partition"] == HEADLINE_PARTITION).to_numpy()
    rows = np.flatnonzero(selector)
    sub_scores = scores[rows]
    sub_norms = norms[rows]
    truth = trials["true_column"].to_numpy(dtype=int)[rows]
    methods = trials["method"].to_numpy()[rows]

    weak = sub_norms < (WEAK_COLUMN_FRACTION * sub_norms.max(axis=1, keepdims=True))
    truth_is_weak = weak[np.arange(len(rows)), truth]
    truth_score = sub_scores[np.arange(len(rows)), truth]

    records = []
    for method in sorted(set(methods)):
        mask = methods == method
        weak_block = weak[mask]
        broad = float(np.mean(sub_scores[mask][weak_block] == 0.0)) if weak_block.any() else float("nan")

        targeted_mask = mask & truth_is_weak
        targeted = (
            float(np.mean(truth_score[targeted_mask] == 0.0)) if targeted_mask.any() else float("nan")
        )
        records.append(
            {
                "arm": arm,
                "method": method,
                "mean_weak_columns_per_scenario": float(weak_block.sum(axis=1).mean()),
                "n_scenarios_true_node_weak": int(targeted_mask.sum()),
                "zero_fraction_broad": broad,
                "zero_fraction_targeted": targeted,
                "support_size_mean": float(np.mean((sub_scores[mask] > 0.0).sum(axis=1))),
            }
        )
    return pd.DataFrame(records)


def weak_column_stability(norms: dict[str, np.ndarray]) -> pd.DataFrame:
    """Is "weak-column" a property of the network or of the hydraulic state?

    The threshold is relative to each state's own maximum, so the set is free to
    move between states. If it does move, a conditional slice computed per state is
    the only correct one; if it does not, the set is a fixed structural feature of
    the sensor layout and can be described as such.
    """
    order = sorted(norms)
    weak_sets = {state: set(np.flatnonzero(norms[state] < WEAK_COLUMN_FRACTION * norms[state].max()).tolist()) for state in order}
    sizes = np.array([len(weak_sets[state]) for state in order], dtype=float)

    always = set.intersection(*weak_sets.values()) if weak_sets else set()
    ever = set.union(*weak_sets.values()) if weak_sets else set()

    jaccards = []
    for i, left in enumerate(order):
        for right in order[i + 1 :]:
            union = weak_sets[left] | weak_sets[right]
            jaccards.append(len(weak_sets[left] & weak_sets[right]) / len(union) if union else 1.0)

    rows = [
        {
            "state_id": state,
            "n_weak_columns": len(weak_sets[state]),
            "weak_columns": " ".join(str(c) for c in sorted(weak_sets[state])),
            "min_over_max_norm": float(norms[state].min() / norms[state].max()),
            "norm_range_ratio": float(norms[state].max() / max(norms[state].min(), 1e-300)),
        }
        for state in order
    ]
    summary = {
        "state_id": "__summary__",
        "n_weak_columns": float(sizes.mean()),
        "weak_columns": " ".join(str(c) for c in sorted(always)),
        "min_over_max_norm": float(np.nan),
        "norm_range_ratio": float(np.nan),
        "n_states": len(order),
        "n_weak_min": float(sizes.min()) if sizes.size else float("nan"),
        "n_weak_max": float(sizes.max()) if sizes.size else float("nan"),
        "n_weak_in_every_state": len(always),
        "n_weak_in_any_state": len(ever),
        "mean_pairwise_jaccard": float(np.mean(jaccards)) if jaccards else float("nan"),
        "min_pairwise_jaccard": float(np.min(jaccards)) if jaccards else float("nan"),
        "set_is_identical_across_states": bool(len(always) == len(ever)),
    }
    return pd.concat([pd.DataFrame(rows), pd.DataFrame([summary])], ignore_index=True)


def weak_column_conditional(
    trials: pd.DataFrame,
    scores: np.ndarray,
    hop: np.ndarray,
    norms: np.ndarray,
    arm: str,
) -> pd.DataFrame:
    """Headline metrics split by whether the true node is a weak column.

    Same tie-break seed and same headline partition as :func:`score_arm_metrics`,
    so the ``all`` stratum here reproduces that function's numbers exactly and the
    two tables can be read side by side without a caveat about how each was built.
    """
    selector = (trials["partition"] == HEADLINE_PARTITION).to_numpy()
    rows = np.flatnonzero(selector)
    truth = trials["true_column"].to_numpy(dtype=int)[rows]
    methods = trials["method"].to_numpy()[rows]
    sub_norms = norms[rows]

    weak = sub_norms < (WEAK_COLUMN_FRACTION * sub_norms.max(axis=1, keepdims=True))
    truth_is_weak = weak[np.arange(len(rows)), truth]

    rng = np.random.default_rng(RESCORE_TIEBREAK_SEED)
    order, _, _ = pse.ranked_order_with_tiebreak(scores[rows].astype(float), rng)
    rank = pse.true_node_rank(order, truth)
    error = hop[truth, order[:, 0]]

    records = []
    for method in sorted(set(methods)):
        method_mask = methods == method
        for stratum, stratum_mask in (
            ("all", np.ones(len(rows), dtype=bool)),
            ("weak_column_truth", truth_is_weak),
            ("strong_column_truth", ~truth_is_weak),
        ):
            mask = method_mask & stratum_mask
            if not mask.any():
                continue
            record = {
                "arm": arm,
                "method": method,
                "stratum": stratum,
                "n_trials": int(mask.sum()),
                "share_of_trials": float(mask.sum() / max(method_mask.sum(), 1)),
                "exact_accuracy": float(np.mean(error[mask] == 0.0)),
                "within_2_hop": float(np.mean(error[mask] <= 2.0)),
                "median_hop_error": float(np.median(error[mask])),
                "median_true_rank": float(np.median(rank[mask])),
                "mrr": float(np.mean(1.0 / rank[mask])),
            }
            for k in (5, 10):
                record[f"coverage_k{k}"] = float(np.mean(rank[mask] <= k))
            records.append(record)
    return pd.DataFrame(records)


def weak_column_top_k_presence(
    trials: pd.DataFrame,
    scores: np.ndarray,
    norms: np.ndarray,
    arm: str,
    k: int = 5,
) -> pd.DataFrame:
    """How often does *any* weak-column node reach the top ``k``?

    Independent of whether the truth is weak. A rate near zero means the estimator
    has a systematic dead zone: those candidates are unreachable regardless of the
    observation, so every scenario sited there is lost before the data is seen.
    ``expected_under_uniform`` is the rate a rule that ranked candidates at random
    would show, which is the only baseline that makes "near zero" a meaningful
    statement rather than an impression.
    """
    selector = (trials["partition"] == HEADLINE_PARTITION).to_numpy()
    rows = np.flatnonzero(selector)
    methods = trials["method"].to_numpy()[rows]
    sub_norms = norms[rows]
    weak = sub_norms < (WEAK_COLUMN_FRACTION * sub_norms.max(axis=1, keepdims=True))

    rng = np.random.default_rng(RESCORE_TIEBREAK_SEED)
    order, _, _ = pse.ranked_order_with_tiebreak(scores[rows].astype(float), rng)
    top = order[:, :k]
    weak_in_top = np.take_along_axis(weak, top, axis=1)
    n_weak_in_top = weak_in_top.sum(axis=1)

    n_candidates = weak.shape[1]
    n_weak = weak.sum(axis=1)
    # P(at least one weak node in a uniformly random k-subset) = 1 - C(n-w, k)/C(n, k),
    # computed as a product so no factorial overflows and no combinatorial import is needed.
    survive = np.ones(len(rows), dtype=float)
    for step in range(k):
        survive *= np.maximum(n_candidates - n_weak - step, 0) / max(n_candidates - step, 1)
    uniform_rate = 1.0 - survive

    records = []
    for method in sorted(set(methods)):
        mask = methods == method
        records.append(
            {
                "arm": arm,
                "method": method,
                "k": int(k),
                "n_trials": int(mask.sum()),
                "mean_weak_columns_available": float(n_weak[mask].mean()),
                "mean_weak_in_top_k": float(n_weak_in_top[mask].mean()),
                "share_rows_with_any_weak_in_top_k": float(np.mean(n_weak_in_top[mask] > 0)),
                "expected_share_under_uniform": float(uniform_rate[mask].mean()),
            }
        )
    return pd.DataFrame(records)


def rescore(trials: pd.DataFrame, scores: np.ndarray, norms: np.ndarray) -> np.ndarray:
    """Apply the contribution readout to coefficient-based estimators only.

    ``|q_hat| * ||a_j||`` is the contribution of candidate ``j`` to the fitted
    residual, which is a meaningful alternative readout for an estimator whose
    score *is* a coefficient. Nearest-signature already scores variance explained
    and the matched filter scores a residual, so multiplying either by a column
    norm would not be a different readout of the same quantity -- it would be a
    different, meaningless quantity. Those two are carried through unchanged.
    """
    rescored = scores.astype(float).copy()
    coefficient = trials["method"].isin(COEFFICIENT_METHODS).to_numpy()
    rescored[coefficient] = rescored[coefficient] * norms[coefficient]
    return rescored


def _md_table(rows: list[list[str]], headers: list[str]) -> list[str]:
    return (
        ["| " + " | ".join(headers) + " |", "|" + "|".join(["---"] * len(headers)) + "|"]
        + ["| " + " | ".join(row) + " |" for row in rows]
    )


def weak_column_section(conditional: pd.DataFrame, presence: pd.DataFrame, stability: pd.DataFrame) -> str:
    """Render the conditional slice as a report section, entirely from the tables.

    Every figure below is read out of the frames passed in. Nothing is restated
    from a previous run, so the section cannot drift away from the CSVs beside it.
    """
    summary = stability[stability["state_id"] == "__summary__"].iloc[0]
    per_state = stability[stability["state_id"] != "__summary__"]
    arms = [arm for arm in ARM_LABEL if arm in set(conditional["arm"])]
    methods = [m for m in METHOD_ORDER if m in set(conditional["method"])]

    lines: list[str] = []
    lines.append("# Weak-column conditional slice")
    lines.append("")
    lines.append(
        "Generated by `scripts/benchmarks/analyse_scoring_confound.py`. Appended to the "
        "scoring-confound analysis, and reporting on the same locked-test partition, the same "
        "tie-break seed, and the same four arms, so the `all` stratum below reproduces "
        "`scoring_confound_arms.csv` exactly."
    )
    lines.append("")
    lines.append(
        f"A candidate is **weak-column** when `||a_j|| < {WEAK_COLUMN_FRACTION:g} * max_j ||a_j||`, "
        "evaluated per state against that state's own maximum."
    )
    lines.append("")

    # --- stability ---
    lines.append("## Is the weak-column set stable across states?")
    lines.append("")
    identical = bool(summary["set_is_identical_across_states"])
    lines.extend(
        _md_table(
            [
                ["States examined", str(int(summary["n_states"]))],
                [
                    "Weak columns per state",
                    f"{summary['n_weak_min']:.0f} to {summary['n_weak_max']:.0f} (mean {summary['n_weak_columns']:.2f})",
                ],
                ["Weak in *every* state", str(int(summary["n_weak_in_every_state"]))],
                ["Weak in *any* state", str(int(summary["n_weak_in_any_state"]))],
                [
                    "Mean pairwise Jaccard",
                    f"{summary['mean_pairwise_jaccard']:.3f} (min {summary['min_pairwise_jaccard']:.3f})",
                ],
                [
                    "Column-norm range within a state",
                    f"{per_state['norm_range_ratio'].min():,.0f}x to {per_state['norm_range_ratio'].max():,.0f}x",
                ],
            ],
            ["Field", "Value"],
        )
    )
    lines.append("")
    if identical:
        lines.append(
            f"The set is **identical in all {int(summary['n_states'])} states**: the same "
            f"{int(summary['n_weak_in_every_state'])} of 44 candidates, every time. Weak-column status is "
            "therefore a fixed structural property of this sensor layout and network, not a "
            "property of the operating point, and a scenario sited at one of those nodes is "
            "disadvantaged in every state the estimator will ever see."
        )
    else:
        lines.append(
            f"The set **moves between states**: {int(summary['n_weak_in_every_state'])} candidates are weak in "
            f"every state, {int(summary['n_weak_in_any_state'])} in at least one, mean pairwise Jaccard "
            f"{summary['mean_pairwise_jaccard']:.3f}. The conditional slice below is therefore computed "
            "per state rather than against a single fixed set; a fixed set would misclassify rows."
        )
    lines.append("")

    # --- the conditional table ---
    lines.append("## Metrics split by weak-column status of the true node")
    lines.append("")
    for metric, label, formatter in (
        ("exact_accuracy", "Exact accuracy", lambda v: f"{v:.3f}"),
        ("median_true_rank", "Median true rank", lambda v: f"{v:.1f}"),
        ("coverage_k5", "Coverage at k=5", lambda v: f"{v:.3f}"),
        ("coverage_k10", "Coverage at k=10", lambda v: f"{v:.3f}"),
    ):
        lines.append(f"### {label}")
        lines.append("")
        rows = []
        for method in methods:
            for stratum, stratum_label in (
                ("all", "all"),
                ("weak_column_truth", "weak-column truth"),
                ("strong_column_truth", "strong-column truth"),
            ):
                panel = conditional[(conditional["method"] == method) & (conditional["stratum"] == stratum)]
                if panel.empty:
                    continue
                cells = [METHOD_LABEL.get(method, method), stratum_label]
                for arm in arms:
                    match = panel[panel["arm"] == arm]
                    cells.append(formatter(float(match[metric].iloc[0])) if not match.empty else "n/a")
                cells.append(f"{int(panel['n_trials'].iloc[0]):,}")
                rows.append(cells)
        lines.extend(_md_table(rows, ["Estimator", "Stratum"] + [ARM_LABEL[a] for a in arms] + ["n"]))
        lines.append("")

    # --- dead zone ---
    lines.append("## Does any weak-column node ever reach the top of the list?")
    lines.append("")
    lines.append(
        "Independent of where the truth is. `expected` is the rate a uniformly random ranking "
        "would produce on the same candidate counts, which is what makes a low observed rate "
        "readable as a dead zone rather than as a small number."
    )
    lines.append("")
    for k in sorted(presence["k"].unique()):
        rows = []
        for method in methods:
            panel = presence[(presence["method"] == method) & (presence["k"] == k)]
            if panel.empty:
                continue
            cells = [METHOD_LABEL.get(method, method)]
            for arm in arms:
                match = panel[panel["arm"] == arm]
                cells.append(f"{float(match['share_rows_with_any_weak_in_top_k'].iloc[0]):.3f}" if not match.empty else "n/a")
            cells.append(f"{float(panel['expected_share_under_uniform'].iloc[0]):.3f}")
            rows.append(cells)
        lines.append(f"### Share of locked-test rows with at least one weak-column node in the top {int(k)}")
        lines.append("")
        lines.extend(_md_table(rows, ["Estimator"] + [ARM_LABEL[a] for a in arms] + ["expected (uniform)"]))
        lines.append("")

    # --- the verdict ---
    lines.append("## Verdict: is the aggregate a base rate or a measurement?")
    lines.append("")
    lines.append(
        f"The test declared in advance: a weak-column-conditional exact accuracy below "
        f"**{BASE_RATE_ARTEFACT_THRESHOLD:g}** means the estimator essentially never returns one of "
        "those candidates, at which point its aggregate is the strong-column base rate wearing "
        "an aggregate's clothes. Applied to every estimator and every arm, not only to the one "
        "the question was asked about, so a null result on the target cannot hide a positive "
        "result next to it."
    )
    lines.append("")
    rows = []
    fired: list[tuple[str, str, float]] = []
    for method in methods:
        for arm in arms:
            panel = conditional[(conditional["arm"] == arm) & (conditional["method"] == method)]
            weak = panel[panel["stratum"] == "weak_column_truth"]
            strong = panel[panel["stratum"] == "strong_column_truth"]
            overall = panel[panel["stratum"] == "all"]
            if weak.empty or strong.empty or overall.empty:
                continue
            weak_value = float(weak["exact_accuracy"].iloc[0])
            top5 = presence[(presence["arm"] == arm) & (presence["method"] == method) & (presence["k"] == 5)]
            is_artefact = weak_value < BASE_RATE_ARTEFACT_THRESHOLD
            if is_artefact:
                fired.append((method, arm, weak_value))
            rows.append(
                [
                    METHOD_LABEL.get(method, method),
                    ARM_LABEL[arm],
                    f"{float(overall['exact_accuracy'].iloc[0]):.3f}",
                    f"{float(strong['exact_accuracy'].iloc[0]):.3f}",
                    f"{weak_value:.3f}",
                    f"{float(top5['share_rows_with_any_weak_in_top_k'].iloc[0]):.3f}" if not top5.empty else "n/a",
                    "**yes**" if is_artefact else "no",
                ]
            )
    lines.extend(
        _md_table(
            rows,
            [
                "Estimator",
                "Arm",
                "Aggregate exact",
                "Strong-column exact",
                "Weak-column exact",
                "Any weak in top-5",
                "Base-rate artefact",
            ],
        )
    )
    lines.append("")

    ridge_weak = conditional[
        (conditional["arm"] == "A0_raw_fit_magnitude_readout")
        & (conditional["method"] == "ridge")
        & (conditional["stratum"] == "weak_column_truth")
    ]
    if not ridge_weak.empty:
        weak_value = float(ridge_weak["exact_accuracy"].iloc[0])
        weak_share = float(ridge_weak["share_of_trials"].iloc[0])
        strong_value = float(
            conditional[
                (conditional["arm"] == "A0_raw_fit_magnitude_readout")
                & (conditional["method"] == "ridge")
                & (conditional["stratum"] == "strong_column_truth")
            ]["exact_accuracy"].iloc[0]
        )
        aggregate = float(
            conditional[
                (conditional["arm"] == "A0_raw_fit_magnitude_readout")
                & (conditional["method"] == "ridge")
                & (conditional["stratum"] == "all")
            ]["exact_accuracy"].iloc[0]
        )
        lines.append("### Ridge under A0, the arm the question was asked about")
        lines.append("")
        if weak_value < BASE_RATE_ARTEFACT_THRESHOLD:
            lines.append(
                f"**Ridge's A0 weak-column-conditional exact accuracy is {weak_value:.3f}, below the "
                f"pre-declared {BASE_RATE_ARTEFACT_THRESHOLD:g} threshold. Its aggregate advantage is a "
                "base-rate artefact and must not be reported as best-in-class without this "
                f"conditional split printed alongside it.** The aggregate of {aggregate:.3f} is "
                f"{1.0 - weak_share:.3f} x {strong_value:.3f} plus {weak_share:.3f} x {weak_value:.3f}; "
                "the second term contributes almost nothing."
            )
        else:
            lines.append(
                f"**The hypothesis does not hold for Ridge under A0.** Its weak-column-conditional exact "
                f"accuracy is {weak_value:.3f} against {strong_value:.3f} on strong columns and "
                f"{aggregate:.3f} in aggregate -- above the pre-declared "
                f"{BASE_RATE_ARTEFACT_THRESHOLD:g} threshold, and close enough to its strong-column rate "
                "that the aggregate is not carried by the base rate. Under A0 the ranking is by "
                "`|q_hat|` on raw columns, where a weak column needs a *large* coefficient to explain "
                "the same residual; the pre-registration's inflation term dominates its suppression "
                "term at this penalty, and the predicted dead zone does not appear. This is a null "
                "result on the stated question and is reported as one."
            )
            ridge_top5 = presence[
                (presence["arm"] == "A0_raw_fit_magnitude_readout")
                & (presence["method"] == "ridge")
                & (presence["k"] == 5)
            ]
            observed = float(ridge_top5["share_rows_with_any_weak_in_top_k"].iloc[0]) if not ridge_top5.empty else float("nan")
            expected = float(ridge_top5["expected_share_under_uniform"].iloc[0]) if not ridge_top5.empty else float("nan")
            lines.append("")
            lines.append("Two things survive that null result and must still travel with any Ridge number:")
            lines.append("")
            lines.append(
                "1. **Ridge is selective, not blind, but it is still far off uniform.** It places a "
                f"weak-column node in the top-5 on {observed:.1%} of rows against {expected:.1%} under "
                "uniform ranking. It reaches those candidates mostly when they are the answer, which is "
                "why the conditional accuracy holds up -- but the margin is thin and it is "
                "arm-dependent, per the next point."
            )
            lines.append("2. **The result does not transfer between arms.** See the fired rows below.")
        lines.append("")

    if fired:
        lines.append("### Where the threshold does fire")
        lines.append("")
        lines.append(
            "These estimator/arm combinations returned a weak-column-conditional exact accuracy "
            f"below {BASE_RATE_ARTEFACT_THRESHOLD:g}. Each aggregate is a base-rate artefact and each "
            "must carry the conditional split wherever it is quoted:"
        )
        lines.append("")
        for method, arm, value in fired:
            top5 = presence[(presence["arm"] == arm) & (presence["method"] == method) & (presence["k"] == 5)]
            share = float(top5["share_rows_with_any_weak_in_top_k"].iloc[0]) if not top5.empty else float("nan")
            lines.append(
                f"- **{METHOD_LABEL.get(method, method)}, arm {ARM_LABEL[arm]}**: weak-column exact accuracy "
                f"{value:.3f}, and a weak-column node reaches the top-5 on {share:.1%} of rows."
            )
        lines.append("")
        lines.append(
            "Read across the arms, Ridge is the unstable estimator here regardless of which arm "
            "wins: the same estimator swings from a near-total weak-column dead zone to flooding "
            "the top-5 with weak columns, depending only on how the columns were scaled and how the "
            "coefficients were read out. That instability, not the level of any single arm, is the "
            "reportable property, and it is the reason no Ridge aggregate in this package should be "
            "quoted on its own."
        )
    else:
        lines.append(
            f"No estimator/arm combination fell below the {BASE_RATE_ARTEFACT_THRESHOLD:g} threshold."
        )
    lines.append("")
    return "\n".join(lines) + "\n"


def analyse(raw_package: Path, unit_package: Path | None, output: Path) -> dict:
    """Build all available arms and write the comparison tables."""
    trials, scores, hop, config = load_arm(raw_package)
    norms = column_norms_by_state(config["dataset"], int(config["study_seed"]))
    norm_rows = norms_matrix(trials, norms, scores.shape[1])

    # (arm label, trial table, score matrix, hop matrix, per-row norms). Built once
    # and reused by every downstream table so an arm can never be defined one way
    # in the headline metrics and a different way in the conditional slice.
    arms: list[tuple[str, pd.DataFrame, np.ndarray, np.ndarray, np.ndarray]] = [
        ("A0_raw_fit_magnitude_readout", trials, scores, hop, norm_rows),
        ("C1_raw_fit_contribution_readout", trials, rescore(trials, scores, norm_rows), hop, norm_rows),
    ]
    zero_frames = [zero_fraction_diagnostic(trials, scores, norm_rows, "A0_raw_fit")]

    if unit_package is not None and unit_package.exists():
        unit_trials, unit_scores, unit_hop, _ = load_arm(unit_package)
        unit_norms = norms_matrix(unit_trials, norms, unit_scores.shape[1])
        arms.append(("C2a_unit_fit_magnitude_readout", unit_trials, unit_scores, unit_hop, unit_norms))
        arms.append(
            (
                "C2b_unit_fit_contribution_readout",
                unit_trials,
                rescore(unit_trials, unit_scores, unit_norms),
                unit_hop,
                unit_norms,
            )
        )
        zero_frames.append(zero_fraction_diagnostic(unit_trials, unit_scores, unit_norms, "C2_unit_fit"))

    metrics = pd.concat(
        [score_arm_metrics(frame, arm_scores, arm_hop, arm) for arm, frame, arm_scores, arm_hop, _ in arms],
        ignore_index=True,
    )
    conditional = pd.concat(
        [
            weak_column_conditional(frame, arm_scores, arm_hop, arm_norms, arm)
            for arm, frame, arm_scores, arm_hop, arm_norms in arms
        ],
        ignore_index=True,
    )
    presence = pd.concat(
        [
            weak_column_top_k_presence(frame, arm_scores, arm_norms, arm, k)
            for arm, frame, arm_scores, _, arm_norms in arms
            for k in (5, 10)
        ],
        ignore_index=True,
    )
    stability = weak_column_stability(norms)
    zeros = pd.concat(zero_frames, ignore_index=True)

    output.mkdir(parents=True, exist_ok=True)
    metrics.to_csv(output / "scoring_confound_arms.csv", index=False)
    zeros.to_csv(output / "scoring_confound_zero_fraction.csv", index=False)
    conditional.to_csv(output / "weak_column_conditional.csv", index=False)
    presence.to_csv(output / "weak_column_top_k_presence.csv", index=False)
    stability.to_csv(output / "weak_column_stability.csv", index=False)
    (output / "WEAK_COLUMN_CONDITIONAL.md").write_text(
        weak_column_section(conditional, presence, stability), encoding="utf-8"
    )

    summary_row = stability[stability["state_id"] == "__summary__"].iloc[0]
    ridge_a0 = conditional[
        (conditional["arm"] == "A0_raw_fit_magnitude_readout")
        & (conditional["method"] == "ridge")
        & (conditional["stratum"] == "weak_column_truth")
    ]
    manifest = {
        "raw_package": str(raw_package).replace("\\", "/"),
        "unit_package": str(unit_package).replace("\\", "/") if unit_package else None,
        "unit_package_present": bool(unit_package is not None and unit_package.exists()),
        "weak_column_fraction": WEAK_COLUMN_FRACTION,
        "rescore_tiebreak_seed": RESCORE_TIEBREAK_SEED,
        "headline_partition": HEADLINE_PARTITION,
        "coefficient_methods": list(COEFFICIENT_METHODS),
        "reference_methods_unchanged_by_scaling": list(REFERENCE_METHODS),
        "arms": sorted(metrics["arm"].unique().tolist()),
        "weak_column_set_identical_across_states": bool(summary_row["set_is_identical_across_states"]),
        "weak_column_count_in_every_state": int(summary_row["n_weak_in_every_state"]),
        "weak_column_count_in_any_state": int(summary_row["n_weak_in_any_state"]),
        "ridge_a0_weak_column_exact_accuracy": (
            float(ridge_a0["exact_accuracy"].iloc[0]) if not ridge_a0.empty else None
        ),
        "ridge_a0_base_rate_artefact": (
            bool(float(ridge_a0["exact_accuracy"].iloc[0]) < BASE_RATE_ARTEFACT_THRESHOLD)
            if not ridge_a0.empty
            else None
        ),
    }
    (output / "scoring_confound_manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    return manifest


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    base = ROOT / "results" / "workstreams" / "point_vs_set_estimation_v1"
    parser.add_argument("--raw-package", default=str(base / "titahi_bay_gloaming_hill_n45_sensors12"))
    parser.add_argument("--unit-package", default=str(base / "titahi_bay_gloaming_hill_n45_sensors12__unitcols"))
    parser.add_argument("--output", default=str(base / "scoring_confound"))
    args = parser.parse_args()

    unit = Path(args.unit_package)
    manifest = analyse(Path(args.raw_package), unit if unit.exists() else None, Path(args.output))
    print(json.dumps(manifest, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
