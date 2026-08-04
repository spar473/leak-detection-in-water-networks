"""Clustered/hierarchical bootstrap for the sensor-placement rejection pilot.

The pilot's trial rows are nested, not independent: one hydraulic state supplies
many leak scenarios, and one scenario supplies many noise replicates. Treating
those rows as IID would understate the standard error badly, because the
effective sample size is closer to the number of *states* (12 in the locked test)
than to the number of rows (~10,560).

This module therefore resamples in the nested order

1. hydraulic states, with replacement,
2. leak scenarios within each resampled state, with replacement,
3. noise replicates within each resampled scenario, with replacement,

and preserves pairing across methods at every level: all methods are evaluated on
exactly the same resampled index set, so a paired contrast measures the method
difference rather than independent sampling noise in two separate draws.

The bootstrap distribution is *not* a field-confidence statement. It quantifies
variation of this synthetic experiment across the states it happens to contain.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

STATE_COLUMN = "state_id"
SCENARIO_COLUMN = "scenario_id"
REPLICATE_COLUMN = "replicate_id"


@dataclass(frozen=True)
class BootstrapResult:
    """Point estimate plus a percentile interval from the clustered bootstrap."""

    point_estimate: float
    ci_low: float
    ci_high: float
    n_resamples: int
    n_states: int
    confidence: float

    def as_dict(self, prefix: str = "") -> dict:
        return {
            f"{prefix}point_estimate": float(self.point_estimate),
            f"{prefix}ci_low": float(self.ci_low),
            f"{prefix}ci_high": float(self.ci_high),
            f"{prefix}n_resamples": int(self.n_resamples),
            f"{prefix}n_states": int(self.n_states),
            f"{prefix}confidence": float(self.confidence),
        }


def _require_columns(frame: pd.DataFrame, columns: tuple[str, ...]) -> None:
    missing = [column for column in columns if column not in frame.columns]
    if missing:
        raise ValueError(f"trial frame is missing required clustering columns: {missing}")


def build_nested_index(frame: pd.DataFrame) -> dict:
    """Precompute the state -> scenario -> replicate row index tree.

    Doing this once keeps each bootstrap draw to array indexing rather than
    repeated dataframe grouping, which matters when thousands of resamples are
    requested.
    """
    _require_columns(frame, (STATE_COLUMN, SCENARIO_COLUMN, REPLICATE_COLUMN))
    # Reset to a clean RangeIndex so every stored index is a *positional* offset
    # into the caller's frame, matching the `.iloc` lookups used when resampling.
    positional = frame.reset_index(drop=True)
    tree: dict = {}
    for state, state_rows in positional.groupby(STATE_COLUMN, sort=True):
        scenarios: dict = {}
        for scenario, scenario_rows in state_rows.groupby(SCENARIO_COLUMN, sort=True):
            scenarios[scenario] = scenario_rows.index.to_numpy(dtype=int)
        tree[state] = scenarios
    return tree


def resample_indices(tree: dict, rng: np.random.Generator) -> np.ndarray:
    """Draw one clustered bootstrap resample and return the selected row positions.

    States are drawn with replacement; within each drawn state, scenarios are
    drawn with replacement; within each drawn scenario, replicates are drawn with
    replacement. The same returned index set is applied to every method, which is
    what makes the contrasts paired.
    """
    states = list(tree)
    if not states:
        return np.empty(0, dtype=int)
    drawn_states = rng.choice(len(states), size=len(states), replace=True)

    selected: list[np.ndarray] = []
    for state_position in drawn_states:
        scenarios = tree[states[state_position]]
        scenario_keys = list(scenarios)
        if not scenario_keys:
            continue
        drawn_scenarios = rng.choice(len(scenario_keys), size=len(scenario_keys), replace=True)
        for scenario_position in drawn_scenarios:
            rows = scenarios[scenario_keys[scenario_position]]
            if rows.size == 0:
                continue
            selected.append(rng.choice(rows, size=rows.size, replace=True))
    if not selected:
        return np.empty(0, dtype=int)
    return np.concatenate(selected)


def hierarchical_bootstrap(
    frame: pd.DataFrame,
    statistic,
    n_resamples: int = 2000,
    confidence: float = 0.95,
    seed: int = 20260802,
) -> BootstrapResult:
    """Bootstrap ``statistic(frame_subset)`` with nested state/scenario/replicate resampling."""
    _require_columns(frame, (STATE_COLUMN, SCENARIO_COLUMN, REPLICATE_COLUMN))
    if frame.empty:
        return BootstrapResult(float("nan"), float("nan"), float("nan"), 0, 0, confidence)

    tree = build_nested_index(frame)
    rng = np.random.default_rng(seed)
    point_estimate = float(statistic(frame))

    draws = np.empty(int(n_resamples), dtype=float)
    for index in range(int(n_resamples)):
        positions = resample_indices(tree, rng)
        draws[index] = float(statistic(frame.iloc[positions])) if positions.size else np.nan

    finite = draws[np.isfinite(draws)]
    if finite.size == 0:
        return BootstrapResult(point_estimate, float("nan"), float("nan"), int(n_resamples), len(tree), confidence)

    alpha = (1.0 - float(confidence)) / 2.0
    return BootstrapResult(
        point_estimate=point_estimate,
        ci_low=float(np.quantile(finite, alpha)),
        ci_high=float(np.quantile(finite, 1.0 - alpha)),
        n_resamples=int(n_resamples),
        n_states=len(tree),
        confidence=float(confidence),
    )


def paired_contrast_bootstrap(
    frame: pd.DataFrame,
    method_column: str,
    method_a: str,
    method_b: str,
    value_column: str,
    aggregator=np.mean,
    n_resamples: int = 2000,
    confidence: float = 0.95,
    seed: int = 20260802,
) -> BootstrapResult:
    """Bootstrap the paired difference ``stat(method_a) - stat(method_b)``.

    Both methods are read from the *same* resampled rows, so the state, scenario,
    and noise draws they face are identical within every resample. That pairing is
    the point: it removes the shared scenario variance that would otherwise swamp
    a modest method difference.
    """
    _require_columns(frame, (STATE_COLUMN, SCENARIO_COLUMN, REPLICATE_COLUMN))
    if method_column not in frame.columns or value_column not in frame.columns:
        raise ValueError(f"frame must contain '{method_column}' and '{value_column}'")

    wide = frame.pivot_table(
        index=[STATE_COLUMN, SCENARIO_COLUMN, REPLICATE_COLUMN],
        columns=method_column,
        values=value_column,
        aggfunc="mean",
    ).reset_index()
    for method in (method_a, method_b):
        if method not in wide.columns:
            raise ValueError(f"method '{method}' not present in {method_column}")

    wide = wide.dropna(subset=[method_a, method_b])

    def statistic(subset: pd.DataFrame) -> float:
        if subset.empty:
            return float("nan")
        return float(aggregator(subset[method_a].to_numpy()) - aggregator(subset[method_b].to_numpy()))

    return hierarchical_bootstrap(
        wide,
        statistic,
        n_resamples=n_resamples,
        confidence=confidence,
        seed=seed,
    )


def naive_iid_bootstrap(
    frame: pd.DataFrame,
    statistic,
    n_resamples: int = 2000,
    confidence: float = 0.95,
    seed: int = 20260802,
) -> BootstrapResult:
    """Row-level IID bootstrap, retained only as a comparison for the honest interval.

    This is *not* a valid interval for nested pilot data. It exists so the
    reporting layer and the test suite can demonstrate how much narrower, and
    therefore how much more overconfident, the naive interval is.
    """
    if frame.empty:
        return BootstrapResult(float("nan"), float("nan"), float("nan"), 0, 0, confidence)
    rng = np.random.default_rng(seed)
    point_estimate = float(statistic(frame))
    draws = np.empty(int(n_resamples), dtype=float)
    for index in range(int(n_resamples)):
        positions = rng.integers(0, len(frame), size=len(frame))
        draws[index] = float(statistic(frame.iloc[positions]))
    finite = draws[np.isfinite(draws)]
    alpha = (1.0 - float(confidence)) / 2.0
    n_states = int(frame[STATE_COLUMN].nunique()) if STATE_COLUMN in frame.columns else 0
    return BootstrapResult(
        point_estimate=point_estimate,
        ci_low=float(np.quantile(finite, alpha)) if finite.size else float("nan"),
        ci_high=float(np.quantile(finite, 1.0 - alpha)) if finite.size else float("nan"),
        n_resamples=int(n_resamples),
        n_states=n_states,
        confidence=float(confidence),
    )
