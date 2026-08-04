"""Contrasts, random-layout ranking, and pass/reject/Pareto verdicts for the pilot.

Three responsibilities:

1. **Paired contrasts** between a method and a baseline, via the clustered
   bootstrap in :mod:`research_pipeline.hierarchical_bootstrap`.
2. **Random-layout reporting** that keeps the two sources of uncertainty apart:
   variation *within* a layout (scenarios and noise) and variation *across*
   randomly drawn layouts. A deterministic method is reported as a percentile rank
   within the random-layout distribution, not as a single head-to-head contrast
   against one arbitrary random draw.
3. **The rejection rule**, expressed quantitatively so the verdict is reproducible
   rather than a judgement call, with three outcomes: pass, reject, or
   Pareto/inconclusive.

Thresholds are defaults to be ratified before the locked test is opened, not
settled truth; they are surfaced in :class:`RejectionThresholds` and echoed into
every output file.
"""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
import pandas as pd
from scipy.stats import percentileofscore

from research_pipeline.hierarchical_bootstrap import (
    STATE_COLUMN,
    hierarchical_bootstrap,
)
from research_pipeline.pilot_evaluation import PRIMARY_METRICS, metric_value

CONDITION_BASELINE = "greedy_condition"
RANDOM_BASELINE = "random"

# Predeclared primary contrasts, fixed before the locked test is opened.
PRIMARY_CONTRASTS: tuple[tuple[str, str], ...] = (
    ("d_optimal", CONDITION_BASELINE),
    ("nearest_competitor", "d_optimal"),
    ("min_mean_coherence", "d_optimal"),
    ("min_max_coherence", "d_optimal"),
)

DECISION_METRICS: tuple[str, ...] = ("within_2_hop", "median_graph_distance", "p90_graph_distance")


@dataclass(frozen=True)
class RejectionThresholds:
    """Practical-significance thresholds. Defaults; calibrate before locking."""

    hop2_improvement: float = 0.02
    median_improvement_hops: float = -0.25
    p90_degradation_hops: float = 0.5
    random_percentile_required: float = 90.0
    confidence: float = 0.95

    def as_dict(self) -> dict:
        return {
            "delta_within_2_hop_required": float(self.hop2_improvement),
            "delta_median_graph_distance_required_hops": float(self.median_improvement_hops),
            "delta_p90_graph_distance_unacceptable_hops": float(self.p90_degradation_hops),
            "random_percentile_required": float(self.random_percentile_required),
            "confidence": float(self.confidence),
            "note": "defaults, to be ratified with supervisors before the locked test is opened",
        }


@dataclass
class MethodVerdict:
    """Verdict for one method under one solver."""

    method: str
    solver: str
    verdict: str
    reasons: list[str] = field(default_factory=list)
    details: dict = field(default_factory=dict)

    def as_row(self) -> dict:
        return {
            "method": self.method,
            "solver": self.solver,
            "verdict": self.verdict,
            "reasons": "; ".join(self.reasons),
            **{k: v for k, v in self.details.items() if not isinstance(v, (list, dict))},
        }


def _metric_statistic(metric: str):
    def statistic(frame: pd.DataFrame) -> float:
        return metric_value(frame, metric)

    return statistic


def paired_metric_contrast(
    trials: pd.DataFrame,
    method: str,
    baseline: str,
    metric: str,
    n_resamples: int = 1000,
    confidence: float = 0.95,
    seed: int = 20260802,
) -> dict:
    """Clustered-bootstrap contrast ``metric(method) - metric(baseline)``.

    Both arms are recomputed inside every resample from the *same* drawn states and
    scenarios, so the difference is paired at the state level. A metric such as a
    median or a p90 cannot be paired row-by-row, so the pairing is applied to the
    resampled index set rather than to individual rows.
    """
    subset = trials[trials["method"].isin([method, baseline])]
    if subset.empty:
        return {"method": method, "baseline": baseline, "metric": metric, "delta": float("nan")}

    def statistic(frame: pd.DataFrame) -> float:
        method_rows = frame[frame["method"] == method]
        baseline_rows = frame[frame["method"] == baseline]
        if method_rows.empty or baseline_rows.empty:
            return float("nan")
        return metric_value(method_rows, metric) - metric_value(baseline_rows, metric)

    result = hierarchical_bootstrap(subset, statistic, n_resamples=n_resamples, confidence=confidence, seed=seed)
    return {
        "method": method,
        "baseline": baseline,
        "metric": metric,
        "delta": result.point_estimate,
        "ci_low": result.ci_low,
        "ci_high": result.ci_high,
        "ci_excludes_zero": bool(
            np.isfinite(result.ci_low) and np.isfinite(result.ci_high) and (result.ci_low > 0.0 or result.ci_high < 0.0)
        ),
        "n_states": result.n_states,
        "n_resamples": result.n_resamples,
        "confidence": result.confidence,
    }


def random_layout_distribution(trials: pd.DataFrame, metrics: tuple[str, ...] = DECISION_METRICS) -> pd.DataFrame:
    """Per-random-layout performance, keeping layout variation explicit.

    Each randomly drawn layout contributes one row per metric. The spread across
    those rows is the *layout* uncertainty; the per-row bootstrap interval would be
    the *scenario* uncertainty. Collapsing random to a single number would discard
    the first and overstate confidence in the comparison.
    """
    random_rows = trials[trials["base_method"] == RANDOM_BASELINE]
    if random_rows.empty:
        return pd.DataFrame()
    records = []
    for (method, solver), group in random_rows.groupby(["method", "solver"], sort=True):
        record = {"method": method, "solver": solver, "n_trials": int(len(group))}
        for metric in metrics:
            record[metric] = metric_value(group, metric)
        records.append(record)
    return pd.DataFrame(records)


def percentile_rank_among_random(reference: float, random_values: np.ndarray, direction: str) -> float:
    """Percentage of random layouts the reference beats, respecting metric direction."""
    values = np.asarray(random_values, dtype=float)
    values = values[np.isfinite(values)]
    if values.size == 0 or not np.isfinite(reference):
        return float("nan")
    below = float(percentileofscore(values, reference, kind="mean"))
    return float(100.0 - below) if direction == "lower_is_better" else below


def random_baseline_comparison(
    trials: pd.DataFrame,
    metrics: tuple[str, ...] = DECISION_METRICS,
) -> pd.DataFrame:
    """Compare every deterministic method against the random-layout distribution."""
    layout_table = random_layout_distribution(trials, metrics)
    if layout_table.empty:
        return pd.DataFrame()

    deterministic = trials[trials["base_method"] != RANDOM_BASELINE]
    rows = []
    for (method, solver), group in deterministic.groupby(["method", "solver"], sort=True):
        for metric in metrics:
            reference = metric_value(group, metric)
            random_values = layout_table[layout_table["solver"] == solver][metric].to_numpy()
            direction = PRIMARY_METRICS.get(metric, "lower_is_better")
            mean = float(np.nanmean(random_values)) if random_values.size else float("nan")
            sd = float(np.nanstd(random_values, ddof=1)) if random_values.size > 1 else float("nan")
            n = int(np.count_nonzero(np.isfinite(random_values)))
            half_width = 1.96 * sd / np.sqrt(n) if n > 1 and np.isfinite(sd) else float("nan")
            rows.append(
                {
                    "method": method,
                    "solver": solver,
                    "metric": metric,
                    "direction": direction,
                    "reference_value": reference,
                    "random_layout_mean": mean,
                    "random_layout_sd": sd,
                    "random_layout_ci_low": mean - half_width if np.isfinite(half_width) else float("nan"),
                    "random_layout_ci_high": mean + half_width if np.isfinite(half_width) else float("nan"),
                    "n_random_layouts": n,
                    "percentile_rank_vs_random": percentile_rank_among_random(reference, random_values, direction),
                }
            )
    return pd.DataFrame(rows)


def required_random_layout_count(layout_table: pd.DataFrame, metric: str, half_width: float) -> dict:
    """Sequential precision rule: ``B_req ~ (1.96 s / h)^2``, capped at 200."""
    values = layout_table[metric].to_numpy(dtype=float) if metric in layout_table.columns else np.array([])
    values = values[np.isfinite(values)]
    if values.size < 2:
        return {"metric": metric, "observed_sd": float("nan"), "b_required": float("nan"), "b_used": int(values.size)}
    sd = float(np.std(values, ddof=1))
    required = float((1.96 * sd / float(half_width)) ** 2) if half_width > 0 else float("inf")
    return {
        "metric": metric,
        "observed_sd": sd,
        "target_half_width": float(half_width),
        "b_required": min(float(np.ceil(required)), 200.0),
        "b_used": int(values.size),
        "b_sufficient": bool(values.size >= min(np.ceil(required), 200.0)),
    }


def per_state_variation(trials: pd.DataFrame, metrics: tuple[str, ...] = DECISION_METRICS) -> pd.DataFrame:
    """Per-state metric values, so pooled results can be checked for state dominance.

    With only 12 locked-test states the effective sample size is small; if a pooled
    difference is driven by one or two states, that must be visible rather than
    hidden behind a pooled interval.
    """
    if trials.empty:
        return pd.DataFrame()
    rows = []
    for (method, solver, state), group in trials.groupby(["method", "solver", STATE_COLUMN], sort=True):
        record = {"method": method, "solver": solver, "state_id": state, "n_trials": int(len(group))}
        for metric in metrics:
            record[metric] = metric_value(group, metric)
        rows.append(record)
    return pd.DataFrame(rows)


def evaluate_rejection_rule(
    trials: pd.DataFrame,
    method: str,
    solver: str,
    thresholds: RejectionThresholds,
    contrasts: pd.DataFrame,
    random_comparison: pd.DataFrame,
) -> MethodVerdict:
    """Apply the three-way rule to one method under one solver."""
    reasons: list[str] = []
    details: dict = {}

    def contrast_for(metric: str, baseline: str = CONDITION_BASELINE) -> dict | None:
        rows = contrasts[
            (contrasts["method"] == method)
            & (contrasts["baseline"] == baseline)
            & (contrasts["metric"] == metric)
            & (contrasts["solver"] == solver)
        ]
        return rows.iloc[0].to_dict() if not rows.empty else None

    hop2 = contrast_for("within_2_hop")
    median = contrast_for("median_graph_distance")
    p90 = contrast_for("p90_graph_distance")

    hop2_meaningful = bool(
        hop2 and np.isfinite(hop2["delta"]) and hop2["delta"] >= thresholds.hop2_improvement and hop2["ci_excludes_zero"]
    )
    median_meaningful = bool(
        median
        and np.isfinite(median["delta"])
        and median["delta"] <= thresholds.median_improvement_hops
        and median["ci_excludes_zero"]
    )
    beats_condition = hop2_meaningful or median_meaningful

    details["delta_within_2_hop_vs_condition"] = hop2["delta"] if hop2 else float("nan")
    details["delta_median_graph_distance_vs_condition"] = median["delta"] if median else float("nan")
    details["delta_p90_graph_distance_vs_condition"] = p90["delta"] if p90 else float("nan")

    random_rows = random_comparison[
        (random_comparison["method"] == method) & (random_comparison["solver"] == solver)
    ]
    percentiles = {row["metric"]: row["percentile_rank_vs_random"] for _, row in random_rows.iterrows()}
    details["percentile_vs_random_within_2_hop"] = percentiles.get("within_2_hop", float("nan"))
    details["percentile_vs_random_median_graph_distance"] = percentiles.get("median_graph_distance", float("nan"))
    beats_random = any(
        np.isfinite(percentiles.get(metric, np.nan)) and percentiles[metric] >= thresholds.random_percentile_required
        for metric in ("within_2_hop", "median_graph_distance")
    )

    tail_breach = bool(p90 and np.isfinite(p90["delta"]) and p90["delta"] >= thresholds.p90_degradation_hops)

    if beats_condition:
        reasons.append("meaningful improvement over the condition-number baseline")
    else:
        reasons.append("no meaningful improvement over the condition-number baseline")
    if beats_random:
        reasons.append(f"beats >= {thresholds.random_percentile_required:.0f}% of random layouts")
    else:
        reasons.append(f"does not beat {thresholds.random_percentile_required:.0f}% of random layouts")
    if tail_breach:
        reasons.append(f"p90 graph distance degrades by >= {thresholds.p90_degradation_hops} hops")

    if tail_breach:
        verdict = "reject"
    elif beats_condition and beats_random:
        verdict = "pass"
    elif not beats_condition and not beats_random:
        verdict = "reject"
    else:
        verdict = "pareto_inconclusive"
        reasons.append("mixed evidence against the two baselines")

    return MethodVerdict(method=method, solver=solver, verdict=verdict, reasons=reasons, details=details)


def build_contrast_table(
    trials: pd.DataFrame,
    contrasts: tuple[tuple[str, str], ...] = PRIMARY_CONTRASTS,
    metrics: tuple[str, ...] = DECISION_METRICS,
    n_resamples: int = 1000,
    seed: int = 20260802,
    confidence: float = 0.95,
) -> pd.DataFrame:
    """Run every predeclared contrast, plus each method against the condition baseline."""
    if trials.empty:
        return pd.DataFrame()
    available = set(trials["method"].unique())
    pairs = {pair for pair in contrasts if set(pair) <= available}
    for method in sorted(available):
        if method != CONDITION_BASELINE and not method.startswith(f"{RANDOM_BASELINE}#"):
            pairs.add((method, CONDITION_BASELINE))

    rows = []
    for solver, solver_rows in trials.groupby("solver", sort=True):
        solver_methods = set(solver_rows["method"].unique())
        for method, baseline in sorted(pairs):
            if not {method, baseline} <= solver_methods:
                continue
            for metric in metrics:
                record = paired_metric_contrast(
                    solver_rows,
                    method,
                    baseline,
                    metric,
                    n_resamples=n_resamples,
                    confidence=confidence,
                    seed=seed,
                )
                record["solver"] = solver
                rows.append(record)
    return pd.DataFrame(rows)


def build_verdicts(
    trials: pd.DataFrame,
    contrasts: pd.DataFrame,
    random_comparison: pd.DataFrame,
    thresholds: RejectionThresholds,
) -> pd.DataFrame:
    """Verdict per (method, solver), excluding the random layouts themselves."""
    if trials.empty:
        return pd.DataFrame()
    rows = []
    for (method, solver), _ in trials.groupby(["method", "solver"], sort=True):
        if method.startswith(f"{RANDOM_BASELINE}#") or method == CONDITION_BASELINE:
            continue
        verdict = evaluate_rejection_rule(trials, method, solver, thresholds, contrasts, random_comparison)
        rows.append(verdict.as_row())
    return pd.DataFrame(rows)


def stage_final_verdicts(primary: pd.DataFrame, secondary: pd.DataFrame) -> pd.DataFrame:
    """Combine primary- and secondary-solver verdicts into a final staged verdict.

    A method is only *finally* rejected when it fails under both solvers. If it
    passes or lands Pareto under the second, structurally different solver, the
    rejection is downgraded and flagged as solver-sensitive: that difference is
    evidence about the solver, not proof that the placement objective is worthless.
    """
    if primary.empty:
        return pd.DataFrame()
    secondary_lookup = (
        {row["method"]: row["verdict"] for _, row in secondary.iterrows()} if not secondary.empty else {}
    )
    rows = []
    for _, row in primary.iterrows():
        provisional = str(row["verdict"])
        second = secondary_lookup.get(row["method"])
        if second is None:
            final, note = provisional, "no secondary-solver check available"
        elif provisional == "reject" and second in {"pass", "pareto_inconclusive"}:
            final, note = "pareto_inconclusive", f"solver-sensitive: rejected under primary, {second} under secondary"
        elif provisional == "reject" and second == "reject":
            final, note = "reject", "rejected under both solvers"
        elif provisional == "pass" and second == "reject":
            final, note = "pareto_inconclusive", "solver-sensitive: passed under primary, rejected under secondary"
        else:
            final, note = provisional, f"secondary solver agrees or is compatible ({second})"
        rows.append(
            {
                "method": row["method"],
                "provisional_verdict_primary_solver": provisional,
                "secondary_solver_verdict": second or "",
                "final_verdict": final,
                "staging_note": note,
            }
        )
    return pd.DataFrame(rows)
