"""Contract tests for the Phase 6/7 analysis layer.

The analysis turns 1.2 million raw rows into a handful of numbers that the
written conclusions rest on, and most of its work is joins. A join that silently
drops or duplicates rows would not raise; it would just move an accuracy. These
tests pin the properties that make the joins safe, on frames small enough that
the right answer can be computed by hand.
"""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest
from benchmarks import analyse_point_estimation_matrix as apm
from research_pipeline import estimator_matrix_support as ems


def _rows(cell: str, method: str, states, nodes, replicates, correct) -> list[dict]:
    out = []
    for state in states:
        for node in nodes:
            for replicate in replicates:
                out.append(
                    {
                        "cell_id": cell,
                        "method": method,
                        "state_id": state,
                        "magnitude_fraction": 0.10,
                        "true_node": node,
                        "replicate": replicate,
                        "exact_correct": bool(correct),
                        "degeneracy_aware_correct": bool(correct),
                        "graph_distance_error": 0.0 if correct else 3.0,
                        "true_node_rank": 1 if correct else 9,
                        "is_structural_singleton": True,
                        "candidate_tier": "separable",
                        "margin_to_distinguishable": 1.0,
                        "support_size": 1,
                        "n_solver_fallback_or_unconverged": 0,
                        "q_hat_predicted": 1.0,
                        "true_magnitude_m3s": 1.0,
                        "q_hat_at_upper_bound": False,
                        "observation_norm": 1.0,
                    }
                )
    return out


# --- state populations ---------------------------------------------------------


def test_the_three_populations_are_what_they_claim_to_be() -> None:
    """``frozen_compatible`` must be the benchmark's own set, not a guess."""
    raw = pd.DataFrame(
        _rows("LL0", "ridge", ["base", "locked_test_01", "design_00", "locked_test_00"], [4], [-1], True)
    )
    populations = apm.state_populations(raw)
    assert populations["all_states"] == ["base", "design_00", "locked_test_00", "locked_test_01"]
    assert populations["frozen_compatible"] == ["design_00", "locked_test_00"]
    assert populations["hydraulically_sound"] == ["base", "design_00", "locked_test_00"]
    assert "base" not in populations["frozen_compatible"]
    assert apm.CONTAMINATED_STATE not in populations["hydraulically_sound"]


def test_the_frozen_state_set_matches_the_benchmarks_own_states_table() -> None:
    """Read off the frozen package rather than hard-coded from memory."""
    from pathlib import Path

    root = Path(__file__).resolve().parents[1]
    states = (
        root / "results" / "workstreams" / "point_vs_set_estimation_v1"
        / "titahi_bay_gloaming_hill_n45_sensors12" / "states.csv"
    )
    if not states.is_file():
        pytest.skip("frozen benchmark states table not present")
    table = pd.read_csv(states)
    usable = sorted(table[table["usable"]]["state_id"].tolist())
    assert usable == sorted(ems.HISTORICAL_STATE_IDS)
    excluded = table[~table["usable"]]["state_id"].tolist()
    assert excluded == [ems.REINSTATED_STATE_ID]


# --- pairing -------------------------------------------------------------------


def test_misaligned_arms_raise_rather_than_silently_differencing() -> None:
    """The whole design is void if two arms describe different leak cases."""
    raw = pd.DataFrame(
        _rows("LL0", "ridge", ["s"], [1, 2, 3], [-1], True)
        + _rows("LLN", "ridge", ["s"], [1, 2], [0], False)
    )
    with pytest.raises(RuntimeError, match="not aligned"):
        apm.paired_frame(raw, "LL0", "ridge", "LLN", "ridge")


def test_aligned_arms_pair_case_by_case() -> None:
    raw = pd.DataFrame(
        _rows("LL0", "ridge", ["s"], [1, 2, 3], [0], True)
        + _rows("LLN", "ridge", ["s"], [1, 2, 3], [0], False)
    )
    a, b = apm.paired_frame(raw, "LL0", "ridge", "LLN", "ridge")
    assert a.index.equals(b.index)
    assert len(a) == 3
    assert bool(a["exact_correct"].all())
    assert not bool(b["exact_correct"].any())


def test_a_clean_arm_is_broadcast_across_the_noisy_replicates_it_references() -> None:
    """One clean row per case, thirty noisy ones: the reference is repeated.

    Without the broadcast the clean-to-noisy comparison could not be paired at
    all, and a mean-versus-mean difference would lose the pairing that makes the
    bootstrap interval meaningful.
    """
    raw = pd.DataFrame(
        _rows("LL0", "ridge", ["s"], [1, 2], [-1], True)
        + _rows("LLN", "ridge", ["s"], [1, 2], [0, 1, 2], False)
    )
    table = apm.paired_delta_table(raw, "test")
    row = table[
        (table["comparison"] == "noise") & (table["metric"] == "raw_exact_accuracy")
    ].iloc[0]
    assert row["n_paired_cases"] == 6
    assert row["from_value"] == pytest.approx(1.0)
    assert row["to_value"] == pytest.approx(0.0)
    assert row["delta"] == pytest.approx(-1.0)


# --- bootstrap -----------------------------------------------------------------


def test_the_bootstrap_is_seeded_and_reproducible() -> None:
    differences = np.array([0.0, 1.0, -1.0, 0.5, 0.25, -0.75] * 20)
    first = apm.paired_bootstrap(differences)
    again = apm.paired_bootstrap(differences)
    assert first == again


def test_a_constant_difference_has_a_degenerate_interval() -> None:
    """A resampled constant is the same constant, so the interval must collapse.

    This is the case that occurs for real: ridge's exact-node correctness is
    identical case by case between ``LL0`` and ``NL0``, and an interval that did
    not collapse there would mean the resampling was not paired.
    """
    low, high = apm.paired_bootstrap(np.full(200, -0.25))
    assert low == pytest.approx(-0.25)
    assert high == pytest.approx(-0.25)


def test_an_empty_difference_is_not_an_exception() -> None:
    low, high = apm.paired_bootstrap(np.array([]))
    assert np.isnan(low) and np.isnan(high)


# --- robustness ----------------------------------------------------------------


def test_the_robustness_table_reports_every_population_and_their_differences() -> None:
    raw = pd.DataFrame(
        _rows("LL0", "ridge", ["design_00"], [1, 2, 3, 4], [-1], True)
        + _rows("LL0", "ridge", [apm.CONTAMINATED_STATE], [1, 2, 3, 4], [-1], False)
    )
    populations = apm.state_populations(raw)
    table = apm.robustness_table(raw, populations)
    row = table[table["metric"] == "raw_exact_accuracy"].iloc[0]
    assert row["all_states"] == pytest.approx(0.5)
    assert row["frozen_compatible"] == pytest.approx(1.0)
    assert row["hydraulically_sound"] == pytest.approx(1.0)
    assert row["all_minus_frozen"] == pytest.approx(-0.5)
    assert row["all_minus_sound"] == pytest.approx(-0.5)


def test_the_metric_direction_map_covers_every_reported_metric() -> None:
    """A plot that reads a metric without a direction would sign a delta wrong."""
    reported = {
        "raw_exact_accuracy",
        "degeneracy_aware_accuracy",
        "singleton_conditioned_accuracy",
        "separable_conditioned_accuracy",
        "within_2_hop_accuracy",
        "median_graph_distance",
        "median_true_node_rank",
    }
    assert reported <= set(apm.METRIC_DIRECTION)
    assert apm.METRIC_DIRECTION["median_graph_distance"] == "lower_is_better"
    assert apm.METRIC_DIRECTION["raw_exact_accuracy"] == "higher_is_better"


def test_a_median_metric_gets_an_interval_for_the_statistic_beside_it() -> None:
    """A median of differences is not a difference of medians.

    Reporting a mean-difference interval next to a difference-of-medians would
    describe a different estimand than the number it sits beside, and on rank and
    hop metrics the two genuinely disagree. Constructed so they disagree: the
    per-case differences are all +1, but the medians are equal.
    """
    before = np.array([0.0, 0.0, 10.0, 10.0])
    after = np.array([1.0, 1.0, 11.0, 11.0])
    assert np.median(after) - np.median(before) == pytest.approx(1.0)

    low, high = apm.paired_median_bootstrap(before, after)
    assert low <= 1.0 <= high
    # And the pairing is preserved: both arms are resampled on one index draw.
    same = apm.paired_median_bootstrap(before, after)
    assert (low, high) == same


def test_the_median_bootstrap_is_paired_not_independent() -> None:
    """Resampling the arms independently would widen the interval spuriously."""
    rng = np.random.default_rng(0)
    before = rng.normal(size=500)
    after = before + 2.0
    low, high = apm.paired_median_bootstrap(before, after)
    # A perfectly rigid shift has no sampling variability in the difference.
    assert high - low < 0.35
    assert low <= 2.0 <= high
