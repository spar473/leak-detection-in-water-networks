"""Solver main effects and solver-by-placement interactions for the generalisation pilot.

This module implements the estimands frozen in
``results/current/solver_placement_generalisation_pilot_v1/PREREGISTRATION.md``.
It is deliberately *not* an extension of :mod:`research_pipeline.pilot_reporting`,
because the two contrast along orthogonal axes:

``pilot_reporting``
    contrasts **placements against each other, within one solver**. That is the
    rejection-pilot question ("is this objective worth carrying forward?").

this module
    contrasts **solvers against each other, within one placement**, and then
    asks whether that solver contrast *depends on* the placement. That is the
    generalisation-pilot question ("does solver choice matter more than layout,
    and does the answer travel across networks?").

Three properties of the frozen protocol drive the implementation.

**State-level clustering, blocks kept intact.** The preregistration specifies a
bootstrap that "resamples whole hydraulic states, retaining the nested scenarios,
noise replicates, placements, and solver pairing inside each sampled state". That
is a *cluster* bootstrap at the state level only. It is intentionally shallower
than :func:`research_pipeline.hierarchical_bootstrap.resample_indices`, which
also resamples scenarios and rows within a scenario. Resampling below the state
level would break the exact solver pairing this study depends on: the whole point
is that both solvers saw the *same* observation, so the two arms must be drawn or
dropped together, never independently.

**One resample, all estimands.** The main effect is a mean of three placement
contrasts and each interaction is a difference of two of them. If each estimand
were bootstrapped separately, the draws would not line up and the main effect's
interval would not be coherent with its components. Every estimand is therefore
evaluated on the *same* drawn state set inside a single loop.

**Estimates first, rule second.** Point estimates and intervals are computed and
written independently of the practical-effect thresholds. The threshold rule is
applied afterwards, as a separate labelled layer, so a later change to a
threshold re-applies in seconds without re-running the pilot. See
``THRESHOLD_RATIFICATION.md`` in the results directory.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

STATE_COLUMN = "state_id"

SOLVER_NNLS = "nnls_bvls"
SOLVER_NEAREST_SIGNATURE = "nearest_signature"

#: Placements that enter the main effect. Frozen by the preregistration.
PRIMARY_PLACEMENTS: tuple[str, ...] = ("current_reference", "greedy_condition", "nearest_competitor")

#: Reported, but excluded from the main effect and from every interaction average.
DIAGNOSTIC_PLACEMENTS: tuple[str, ...] = ("d_optimal",)

#: Every interaction is measured against this placement's solver contrast.
INTERACTION_REFERENCE = "greedy_condition"

PRIMARY_METRIC = "within_2_hop"
SAFEGUARD_METRIC = "p90_graph_distance"
CONTRAST_METRICS: tuple[str, ...] = (PRIMARY_METRIC, SAFEGUARD_METRIC)


@dataclass(frozen=True)
class SolverEffectThresholds:
    """Practical-effect rule frozen before any locked-test state was generated.

    ``within_2_hop_ci_low_min`` is a bound on the interval's *lower* end, not on
    the point estimate: the whole interval must clear it. ``p90_ci_high_max`` is a
    bound on the *upper* end of the adverse-tail interval, and is negative because
    graph distance is an error metric where improvement means a decrease.

    ``ratified`` records governance, not statistics. It stays ``False`` until the
    sign-off block in ``THRESHOLD_RATIFICATION.md`` is completed; while it is
    ``False`` every emitted verdict carries a "not yet ratified" label. The
    estimates and intervals never carry that label because they do not depend on
    the rule.
    """

    within_2_hop_ci_low_min: float = 0.05
    p90_ci_high_max: float = -0.5
    confidence: float = 0.95
    n_resamples: int = 2000
    min_usable_states: int = 10
    ratified: bool = False

    def as_dict(self) -> dict:
        return {
            "primary_metric": PRIMARY_METRIC,
            "primary_rule": "95% CI lower bound >= +0.05",
            "within_2_hop_ci_low_min": float(self.within_2_hop_ci_low_min),
            "safeguard_metric": SAFEGUARD_METRIC,
            "safeguard_rule": "95% CI upper bound <= -0.5 hops",
            "p90_ci_high_max": float(self.p90_ci_high_max),
            "confidence": float(self.confidence),
            "n_resamples": int(self.n_resamples),
            "min_usable_locked_test_states": int(self.min_usable_states),
            "threshold_rule_ratified": bool(self.ratified),
            "ratification_note": (
                "thresholds frozen and checksummed before locked-test generation; "
                "supervisor ratification tracked in THRESHOLD_RATIFICATION.md"
            ),
        }


# --- metric kernels ----------------------------------------------------------
#
# These are numpy equivalents of ``pilot_evaluation.metric_value`` for the two
# contrast metrics. They exist because the bootstrap evaluates them 2,000 times
# per estimand and DataFrame grouping dominates the runtime at that count.
# ``tests/test_solver_placement_pilot.py`` asserts they agree with
# ``metric_value`` on the same data, so the fast path cannot silently diverge.


def _nan_mean(values: np.ndarray) -> float:
    finite = values[np.isfinite(values)]
    return float(finite.mean()) if finite.size else float("nan")


def _nan_p90(values: np.ndarray) -> float:
    finite = values[np.isfinite(values)]
    return float(np.percentile(finite, 90)) if finite.size else float("nan")


_METRIC_KERNELS = {PRIMARY_METRIC: _nan_mean, SAFEGUARD_METRIC: _nan_p90}

#: Source column each contrast metric reads from the trial table.
_METRIC_COLUMNS = {PRIMARY_METRIC: "within_2_hop", SAFEGUARD_METRIC: "graph_distance"}


@dataclass
class _ArmBlocks:
    """Per-state value blocks for one (solver, placement) arm and one metric.

    Storing one array per state is what lets a resample be assembled by
    concatenating whole blocks, which is exactly the "keep the state intact"
    semantics the preregistration asks for.
    """

    metric: str
    blocks: list[np.ndarray]

    def evaluate(self, drawn: np.ndarray) -> float:
        if drawn.size == 0:
            return float("nan")
        stacked = np.concatenate([self.blocks[index] for index in drawn])
        return _METRIC_KERNELS[self.metric](stacked)


def _prepare_arm_blocks(
    trials: pd.DataFrame,
    placements: tuple[str, ...],
    metric: str,
) -> tuple[list[str], dict[tuple[str, str], _ArmBlocks]]:
    """Slice the trial table into per-(solver, placement, state) value blocks.

    Every arm is indexed against the *same* ordered state list, so drawing a state
    position draws that state's rows from all arms at once. Arms that are missing a
    state contribute an empty block rather than shifting the index, which keeps the
    pairing aligned even if one solver failed on one state.
    """
    column = _METRIC_COLUMNS[metric]
    states = sorted(trials[STATE_COLUMN].unique().tolist())
    blocks: dict[tuple[str, str], _ArmBlocks] = {}

    for solver in (SOLVER_NNLS, SOLVER_NEAREST_SIGNATURE):
        for placement in placements:
            arm_rows = trials[(trials["solver"] == solver) & (trials["method"] == placement)]
            by_state = {state: group[column].to_numpy(dtype=float) for state, group in arm_rows.groupby(STATE_COLUMN)}
            blocks[(solver, placement)] = _ArmBlocks(
                metric=metric,
                blocks=[by_state.get(state, np.empty(0, dtype=float)) for state in states],
            )
    return states, blocks


def _estimands_for_draw(
    drawn: np.ndarray,
    blocks: dict[tuple[str, str], _ArmBlocks],
    placements: tuple[str, ...],
) -> dict[str, float]:
    """Every frozen estimand, evaluated on one drawn state set.

    Order matters: the per-placement solver contrasts are computed first, then the
    main effect and the interactions are built *from those same numbers*. That is
    what makes the main effect's interval coherent with its components.
    """
    contrasts: dict[str, float] = {}
    for placement in placements:
        nearest = blocks[(SOLVER_NEAREST_SIGNATURE, placement)].evaluate(drawn)
        nnls = blocks[(SOLVER_NNLS, placement)].evaluate(drawn)
        contrasts[placement] = nearest - nnls

    values = {f"solver_contrast::{placement}": value for placement, value in contrasts.items()}

    primary = [contrasts[placement] for placement in PRIMARY_PLACEMENTS if placement in contrasts]
    values["solver_main_effect"] = float(np.mean(primary)) if primary else float("nan")

    reference = contrasts.get(INTERACTION_REFERENCE, float("nan"))
    for placement in placements:
        if placement == INTERACTION_REFERENCE:
            continue
        values[f"interaction::{placement}"] = contrasts[placement] - reference
    return values


def bootstrap_solver_estimands(
    trials: pd.DataFrame,
    metric: str,
    placements: tuple[str, ...],
    n_resamples: int = 2000,
    confidence: float = 0.95,
    seed: int = 20260804,
) -> pd.DataFrame:
    """State-clustered bootstrap of every solver estimand for one metric.

    Whole states are drawn with replacement; everything nested inside a drawn
    state — scenarios, noise replicates, placements, and both solvers — comes along
    intact. All estimands share each draw.
    """
    if trials.empty:
        return pd.DataFrame()

    states, blocks = _prepare_arm_blocks(trials, placements, metric)
    n_states = len(states)
    if n_states == 0:
        return pd.DataFrame()

    point = _estimands_for_draw(np.arange(n_states), blocks, placements)

    rng = np.random.default_rng(seed)
    draws: dict[str, list[float]] = {name: [] for name in point}
    for _ in range(int(n_resamples)):
        drawn = rng.integers(0, n_states, size=n_states)
        for name, value in _estimands_for_draw(drawn, blocks, placements).items():
            draws[name].append(value)

    alpha = (1.0 - float(confidence)) / 2.0
    rows = []
    for name, estimate in point.items():
        sample = np.asarray(draws[name], dtype=float)
        finite = sample[np.isfinite(sample)]
        kind, _, subject = name.partition("::")
        rows.append(
            {
                "estimand": kind,
                "placement": subject or "",
                "metric": metric,
                "estimate": float(estimate),
                "ci_low": float(np.quantile(finite, alpha)) if finite.size else float("nan"),
                "ci_high": float(np.quantile(finite, 1.0 - alpha)) if finite.size else float("nan"),
                "n_states": int(n_states),
                "n_resamples": int(n_resamples),
                "confidence": float(confidence),
                "n_finite_resamples": int(finite.size),
            }
        )
    return pd.DataFrame(rows)


def build_solver_contrast_table(
    trials: pd.DataFrame,
    thresholds: SolverEffectThresholds,
    placements: tuple[str, ...] | None = None,
    seed: int = 20260804,
) -> pd.DataFrame:
    """Bootstrap every estimand on every contrast metric, for one dataset."""
    if trials.empty:
        return pd.DataFrame()
    placements = placements or (PRIMARY_PLACEMENTS + DIAGNOSTIC_PLACEMENTS)
    available = set(trials["method"].unique())
    placements = tuple(placement for placement in placements if placement in available)

    frames = [
        bootstrap_solver_estimands(
            trials,
            metric,
            placements,
            n_resamples=thresholds.n_resamples,
            confidence=thresholds.confidence,
            seed=seed,
        )
        for metric in CONTRAST_METRICS
    ]
    table = pd.concat([frame for frame in frames if not frame.empty], ignore_index=True)
    table["is_diagnostic_only"] = table["placement"].isin(DIAGNOSTIC_PLACEMENTS)
    return table


# --- the frozen decision rule ------------------------------------------------


def _row_for(table: pd.DataFrame, estimand: str, placement: str, metric: str) -> dict | None:
    rows = table[
        (table["estimand"] == estimand) & (table["placement"] == placement) & (table["metric"] == metric)
    ]
    return rows.iloc[0].to_dict() if not rows.empty else None


def apply_practical_effect_rule(
    table: pd.DataFrame,
    thresholds: SolverEffectThresholds,
    n_usable_states: int,
) -> pd.DataFrame:
    """Apply the frozen rule to each estimand and return one verdict row per estimand.

    The rule has three outcomes and one override:

    ``meaningful_improvement``
        the primary interval clears ``+0.05`` **and** the adverse-tail interval
        clears ``-0.5`` hops.
    ``trade_off``
        the primary clears but the safeguard does not. The preregistration is
        explicit that this must not be reported as a clear improvement.
    ``no_meaningful_effect``
        the primary does not clear, whatever the safeguard did.
    ``feasibility_limited`` (override)
        fewer than ``min_usable_states`` usable locked-test states. No verdict is
        issued at all; the attempted and failed counts stay visible elsewhere.
    """
    if table.empty:
        return pd.DataFrame()

    feasible = int(n_usable_states) >= int(thresholds.min_usable_states)
    subjects = table[["estimand", "placement"]].drop_duplicates().to_dict("records")

    rows = []
    for subject in subjects:
        estimand, placement = subject["estimand"], subject["placement"]
        primary = _row_for(table, estimand, placement, PRIMARY_METRIC)
        safeguard = _row_for(table, estimand, placement, SAFEGUARD_METRIC)
        if primary is None or safeguard is None:
            continue

        primary_clears = bool(np.isfinite(primary["ci_low"]) and primary["ci_low"] >= thresholds.within_2_hop_ci_low_min)
        safeguard_clears = bool(
            np.isfinite(safeguard["ci_high"]) and safeguard["ci_high"] <= thresholds.p90_ci_high_max
        )

        if not feasible:
            verdict = "feasibility_limited"
            reason = (
                f"only {int(n_usable_states)} usable locked-test states "
                f"(< {int(thresholds.min_usable_states)}); no practical-effect verdict is issued"
            )
        elif primary_clears and safeguard_clears:
            verdict = "meaningful_improvement"
            reason = "primary interval clears +0.05 and the adverse tail clears -0.5 hops"
        elif primary_clears:
            verdict = "trade_off"
            reason = "primary interval clears +0.05 but the adverse-tail safeguard does not"
        else:
            verdict = "no_meaningful_effect"
            reason = "primary interval does not clear +0.05"

        rows.append(
            {
                "estimand": estimand,
                "placement": placement,
                "verdict": verdict,
                "reason": reason,
                "is_diagnostic_only": placement in DIAGNOSTIC_PLACEMENTS,
                "within_2_hop_estimate": primary["estimate"],
                "within_2_hop_ci_low": primary["ci_low"],
                "within_2_hop_ci_high": primary["ci_high"],
                "within_2_hop_clears": primary_clears,
                "p90_estimate": safeguard["estimate"],
                "p90_ci_low": safeguard["ci_low"],
                "p90_ci_high": safeguard["ci_high"],
                "p90_clears": safeguard_clears,
                "n_usable_locked_test_states": int(n_usable_states),
                "threshold_rule_ratified": bool(thresholds.ratified),
                "verdict_label": "" if thresholds.ratified else "threshold rule not yet ratified",
            }
        )
    return pd.DataFrame(rows)


def summarise_by_arm(trials: pd.DataFrame) -> pd.DataFrame:
    """Pooled per-(placement, solver) metric table for the report."""
    if trials.empty:
        return pd.DataFrame()
    rows = []
    for (method, solver), group in trials.groupby(["method", "solver"], sort=True):
        graph_distance = group["graph_distance"].to_numpy(dtype=float)
        rows.append(
            {
                "placement": method,
                "solver": solver,
                "n_trials": int(len(group)),
                "exact_top1": _nan_mean(group["exact_top1"].to_numpy(dtype=float)),
                "within_2_hop": _nan_mean(group["within_2_hop"].to_numpy(dtype=float)),
                "median_graph_distance": float(np.nanmedian(graph_distance)),
                "p90_graph_distance": _nan_p90(graph_distance),
                "top_3_any_hit": _nan_mean(group["top_3_any_hit"].to_numpy(dtype=float)),
                "top_5_any_hit": _nan_mean(group["top_5_any_hit"].to_numpy(dtype=float)),
                "inspection_burden": _nan_mean(group["inspection_burden"].to_numpy(dtype=float)),
                "abstention_rate": _nan_mean(group["abstained"].to_numpy(dtype=float)),
            }
        )
    return pd.DataFrame(rows)


def summarise_by_stratum(trials: pd.DataFrame) -> pd.DataFrame:
    """Matched-versus-mismatch breakdown; secondary and descriptive only."""
    if trials.empty:
        return pd.DataFrame()
    rows = []
    for (method, solver, mismatch), group in trials.groupby(["method", "solver", "is_model_mismatch"], sort=True):
        rows.append(
            {
                "placement": method,
                "solver": solver,
                "stratum": "model_mismatch" if bool(mismatch) else "matched",
                "n_trials": int(len(group)),
                "within_2_hop": _nan_mean(group["within_2_hop"].to_numpy(dtype=float)),
                "p90_graph_distance": _nan_p90(group["graph_distance"].to_numpy(dtype=float)),
                "exact_top1": _nan_mean(group["exact_top1"].to_numpy(dtype=float)),
            }
        )
    return pd.DataFrame(rows)
