"""Guards the clustered-bootstrap contract for nested pilot trial data.

The pilot's rows are nested (state -> scenario -> noise replicate). If the
bootstrap collapses to IID row resampling, every interval in the synthesis report
becomes too narrow and the rejection rule fires on noise.
"""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest
from research_pipeline.hierarchical_bootstrap import (  # noqa: E402
    build_nested_index,
    hierarchical_bootstrap,
    naive_iid_bootstrap,
    paired_contrast_bootstrap,
    resample_indices,
)


def _nested_frame(
    n_states: int = 12,
    n_scenarios: int = 8,
    n_replicates: int = 10,
    state_effect_sd: float = 3.0,
    noise_sd: float = 0.05,
    seed: int = 5,
) -> pd.DataFrame:
    """Strongly state-clustered data: nearly all variance sits at the state level."""
    rng = np.random.default_rng(seed)
    rows = []
    for state in range(n_states):
        state_effect = rng.normal(0.0, state_effect_sd)
        for scenario in range(n_scenarios):
            for replicate in range(n_replicates):
                rows.append(
                    {
                        "state_id": f"s{state:02d}",
                        "scenario_id": f"c{scenario:02d}",
                        "replicate_id": replicate,
                        "value": state_effect + rng.normal(0.0, noise_sd),
                    }
                )
    return pd.DataFrame(rows)


def _mean_value(frame: pd.DataFrame) -> float:
    return float(np.mean(frame["value"].to_numpy()))


def test_nested_index_covers_every_row_exactly_once() -> None:
    frame = _nested_frame(n_states=3, n_scenarios=2, n_replicates=4)

    tree = build_nested_index(frame)
    collected = np.concatenate([rows for scenarios in tree.values() for rows in scenarios.values()])

    assert len(tree) == 3
    assert sorted(collected.tolist()) == list(range(len(frame)))


def test_resample_preserves_total_row_count_structure() -> None:
    frame = _nested_frame(n_states=4, n_scenarios=3, n_replicates=5)
    tree = build_nested_index(frame)

    positions = resample_indices(tree, np.random.default_rng(0))

    assert positions.size == len(frame)
    assert positions.min() >= 0
    assert positions.max() < len(frame)


def test_resample_draws_states_with_replacement() -> None:
    """A clustered draw should sometimes repeat and sometimes omit whole states."""
    frame = _nested_frame(n_states=12, n_scenarios=2, n_replicates=2)
    tree = build_nested_index(frame)
    rng = np.random.default_rng(3)

    saw_omitted_state = False
    for _ in range(40):
        positions = resample_indices(tree, rng)
        drawn_states = set(frame.iloc[positions]["state_id"])
        if len(drawn_states) < 12:
            saw_omitted_state = True
            break

    assert saw_omitted_state


def test_clustered_interval_is_wider_than_the_naive_iid_interval() -> None:
    """The headline property: honest intervals must not shrink with correlated rows."""
    frame = _nested_frame()

    clustered = hierarchical_bootstrap(frame, _mean_value, n_resamples=400, seed=1)
    naive = naive_iid_bootstrap(frame, _mean_value, n_resamples=400, seed=1)

    clustered_width = clustered.ci_high - clustered.ci_low
    naive_width = naive.ci_high - naive.ci_low

    assert clustered_width > 5.0 * naive_width


def test_clustered_interval_reflects_the_state_count_not_the_row_count() -> None:
    """~10k rows over 12 states carry roughly 12 states' worth of information."""
    frame = _nested_frame(n_states=12, n_scenarios=8, n_replicates=10, state_effect_sd=3.0, noise_sd=0.01)

    result = hierarchical_bootstrap(frame, _mean_value, n_resamples=600, seed=2)

    assert result.n_states == 12
    # Standard error of a mean over 12 clusters with SD 3 is ~0.87, so the 95%
    # interval should be on the order of several units wide, not near-zero.
    assert (result.ci_high - result.ci_low) > 1.5


def test_point_estimate_is_the_unresampled_statistic() -> None:
    frame = _nested_frame(n_states=3, n_scenarios=2, n_replicates=2)

    result = hierarchical_bootstrap(frame, _mean_value, n_resamples=50, seed=7)

    assert np.isclose(result.point_estimate, _mean_value(frame))


def test_paired_contrast_is_tighter_than_two_independent_intervals() -> None:
    """Pairing must remove the shared scenario variance, not just re-add it."""
    rng = np.random.default_rng(11)
    rows = []
    for state in range(12):
        state_effect = rng.normal(0.0, 5.0)
        for scenario in range(6):
            scenario_effect = rng.normal(0.0, 2.0)
            for replicate in range(4):
                shared = state_effect + scenario_effect + rng.normal(0.0, 0.1)
                # method_b is a constant 0.5 worse than method_a on every single row.
                rows.append(
                    {
                        "state_id": f"s{state:02d}",
                        "scenario_id": f"c{scenario:02d}",
                        "replicate_id": replicate,
                        "method": "a",
                        "value": shared,
                    }
                )
                rows.append(
                    {
                        "state_id": f"s{state:02d}",
                        "scenario_id": f"c{scenario:02d}",
                        "replicate_id": replicate,
                        "method": "b",
                        "value": shared + 0.5,
                    }
                )
    frame = pd.DataFrame(rows)

    contrast = paired_contrast_bootstrap(frame, "method", "a", "b", "value", n_resamples=300, seed=4)

    assert np.isclose(contrast.point_estimate, -0.5, atol=1e-9)
    # The difference is deterministic, so a correctly paired bootstrap collapses.
    assert (contrast.ci_high - contrast.ci_low) < 1e-6


def test_missing_clustering_columns_are_rejected() -> None:
    frame = pd.DataFrame({"value": [1.0, 2.0], "state_id": ["a", "b"]})

    with pytest.raises(ValueError, match="clustering columns"):
        hierarchical_bootstrap(frame, _mean_value, n_resamples=10)


def test_empty_frame_returns_nan_without_raising() -> None:
    frame = pd.DataFrame(columns=["state_id", "scenario_id", "replicate_id", "value"])

    result = hierarchical_bootstrap(frame, _mean_value, n_resamples=10)

    assert np.isnan(result.point_estimate)
    assert result.n_states == 0
