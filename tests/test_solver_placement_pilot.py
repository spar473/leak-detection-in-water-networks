"""Unit tests for the solver-placement generalisation pilot's estimators.

The assertions here are either analytically exact on a synthetic trial table with
known solver contrasts, or cross-checked against the shared
``pilot_evaluation.metric_value`` implementation. A failure means the estimand
definitions or the frozen decision rule have changed behaviour, not that a
tolerance drifted.
"""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest
from research_pipeline.pilot_evaluation import metric_value
from research_pipeline.pilot_solver_contrasts import (  # noqa: E402
    DIAGNOSTIC_PLACEMENTS,
    INTERACTION_REFERENCE,
    PRIMARY_PLACEMENTS,
    SOLVER_NEAREST_SIGNATURE,
    SOLVER_NNLS,
    SolverEffectThresholds,
    _nan_mean,
    _nan_p90,
    apply_practical_effect_rule,
    bootstrap_solver_estimands,
    build_solver_contrast_table,
    summarise_by_arm,
)

ALL_PLACEMENTS = PRIMARY_PLACEMENTS + DIAGNOSTIC_PLACEMENTS


def make_trials(
    within_2_hop: dict[tuple[str, str], float],
    graph_distance: dict[tuple[str, str], float],
    n_states: int = 12,
    n_scenarios: int = 4,
    n_replicates: int = 2,
) -> pd.DataFrame:
    """Build a trial table whose per-arm metrics are exactly the requested values.

    ``within_2_hop`` is a rate, so a constant column reproduces it exactly under a
    mean. ``graph_distance`` is constant per arm, so its 90th percentile is that
    same constant. Both are therefore invariant to any resample, which makes the
    contrasts deterministic and the bootstrap intervals degenerate — exactly what a
    correctness test wants.
    """
    rows = []
    for solver, placement in within_2_hop:
        for state in range(n_states):
            for scenario in range(n_scenarios):
                for replicate in range(n_replicates):
                    rows.append(
                        {
                            "state_id": f"locked_test_{state:02d}",
                            "scenario_id": f"locked_test_{state:02d}_s{scenario}",
                            "replicate_id": replicate,
                            "is_model_mismatch": state >= n_states // 2,
                            "method": placement,
                            "solver": solver,
                            "within_2_hop": within_2_hop[(solver, placement)],
                            "graph_distance": graph_distance[(solver, placement)],
                            "exact_top1": 0.0,
                            "top_3_any_hit": 0.0,
                            "top_5_any_hit": 0.0,
                            "inspection_burden": 1.0,
                            "abstained": 0.0,
                        }
                    )
    return pd.DataFrame(rows)


def constant_arms(nnls_value: float, nearest_offsets: dict[str, float]) -> dict[tuple[str, str], float]:
    """Every NNLS arm at one value; each nearest-signature arm offset from it."""
    values = {(SOLVER_NNLS, placement): nnls_value for placement in ALL_PLACEMENTS}
    for placement, offset in nearest_offsets.items():
        values[(SOLVER_NEAREST_SIGNATURE, placement)] = nnls_value + offset
    return values


# --- metric kernels agree with the shared implementation ---------------------


def test_metric_kernels_match_metric_value():
    rng = np.random.default_rng(20260804)
    frame = pd.DataFrame(
        {
            "within_2_hop": rng.integers(0, 2, size=500).astype(float),
            "graph_distance": rng.integers(0, 14, size=500).astype(float),
        }
    )
    assert _nan_mean(frame["within_2_hop"].to_numpy()) == pytest.approx(metric_value(frame, "within_2_hop"))
    assert _nan_p90(frame["graph_distance"].to_numpy()) == pytest.approx(metric_value(frame, "p90_graph_distance"))


def test_metric_kernels_ignore_nan_like_metric_value():
    values = np.array([1.0, 2.0, np.nan, 3.0])
    assert _nan_mean(values) == pytest.approx(2.0)
    assert np.isnan(_nan_mean(np.array([np.nan, np.nan])))
    assert np.isnan(_nan_p90(np.array([], dtype=float)))


# --- estimand algebra --------------------------------------------------------


def test_solver_contrast_is_nearest_signature_minus_nnls():
    offsets = {"current_reference": 0.10, "greedy_condition": 0.20, "nearest_competitor": 0.30, "d_optimal": 0.20}
    trials = make_trials(constant_arms(0.5, offsets), constant_arms(6.0, {p: -2.0 for p in ALL_PLACEMENTS}))

    table = bootstrap_solver_estimands(trials, "within_2_hop", ALL_PLACEMENTS, n_resamples=50, seed=1)
    contrasts = table[table["estimand"] == "solver_contrast"].set_index("placement")["estimate"]
    for placement, offset in offsets.items():
        assert contrasts[placement] == pytest.approx(offset)


def test_main_effect_excludes_the_diagnostic_placement():
    # d_optimal is given a wildly different offset; if it leaked into the main
    # effect the mean would move away from the primary-placement average.
    offsets = {"current_reference": 0.10, "greedy_condition": 0.20, "nearest_competitor": 0.30, "d_optimal": 9.0}
    trials = make_trials(constant_arms(0.5, offsets), constant_arms(6.0, {p: -2.0 for p in ALL_PLACEMENTS}))

    table = bootstrap_solver_estimands(trials, "within_2_hop", ALL_PLACEMENTS, n_resamples=50, seed=1)
    main = table[table["estimand"] == "solver_main_effect"]["estimate"].iloc[0]
    assert main == pytest.approx((0.10 + 0.20 + 0.30) / 3.0)


def test_interaction_is_measured_against_greedy_condition():
    offsets = {"current_reference": 0.10, "greedy_condition": 0.20, "nearest_competitor": 0.35, "d_optimal": 0.20}
    trials = make_trials(constant_arms(0.5, offsets), constant_arms(6.0, {p: -2.0 for p in ALL_PLACEMENTS}))

    table = bootstrap_solver_estimands(trials, "within_2_hop", ALL_PLACEMENTS, n_resamples=50, seed=1)
    interactions = table[table["estimand"] == "interaction"].set_index("placement")["estimate"]

    assert INTERACTION_REFERENCE not in interactions.index
    assert interactions["current_reference"] == pytest.approx(0.10 - 0.20)
    assert interactions["nearest_competitor"] == pytest.approx(0.35 - 0.20)


def test_main_effect_is_the_mean_of_its_component_contrasts_in_every_resample():
    """Coherence check: the estimands must share one draw, not be bootstrapped apart."""
    rng = np.random.default_rng(7)
    rows = []
    for solver in (SOLVER_NNLS, SOLVER_NEAREST_SIGNATURE):
        for placement in ALL_PLACEMENTS:
            for state in range(12):
                for scenario in range(3):
                    rows.append(
                        {
                            "state_id": f"locked_test_{state:02d}",
                            "scenario_id": f"locked_test_{state:02d}_s{scenario}",
                            "replicate_id": 0,
                            "method": placement,
                            "solver": solver,
                            "within_2_hop": float(rng.random()),
                            "graph_distance": float(rng.integers(0, 12)),
                        }
                    )
    trials = pd.DataFrame(rows)

    table = bootstrap_solver_estimands(trials, "within_2_hop", ALL_PLACEMENTS, n_resamples=200, seed=3)
    contrasts = table[table["estimand"] == "solver_contrast"].set_index("placement")["estimate"]
    main = table[table["estimand"] == "solver_main_effect"]["estimate"].iloc[0]
    assert main == pytest.approx(np.mean([contrasts[p] for p in PRIMARY_PLACEMENTS]))


def test_bootstrap_is_reproducible_and_seed_sensitive():
    offsets = {p: 0.2 for p in ALL_PLACEMENTS}
    rng = np.random.default_rng(11)
    rows = []
    for solver in (SOLVER_NNLS, SOLVER_NEAREST_SIGNATURE):
        for placement in ALL_PLACEMENTS:
            for state in range(12):
                for scenario in range(3):
                    rows.append(
                        {
                            "state_id": f"locked_test_{state:02d}",
                            "scenario_id": f"locked_test_{state:02d}_s{scenario}",
                            "replicate_id": 0,
                            "method": placement,
                            "solver": solver,
                            "within_2_hop": float(rng.random()),
                            "graph_distance": float(rng.integers(0, 12)),
                        }
                    )
    trials = pd.DataFrame(rows)
    del offsets

    first = bootstrap_solver_estimands(trials, "within_2_hop", ALL_PLACEMENTS, n_resamples=100, seed=42)
    again = bootstrap_solver_estimands(trials, "within_2_hop", ALL_PLACEMENTS, n_resamples=100, seed=42)
    different = bootstrap_solver_estimands(trials, "within_2_hop", ALL_PLACEMENTS, n_resamples=100, seed=43)

    pd.testing.assert_frame_equal(first, again)
    assert not np.allclose(first["ci_low"].to_numpy(), different["ci_low"].to_numpy())


def test_state_clustering_keeps_both_solvers_in_every_draw():
    """A drawn state must contribute its rows for both solvers, or pairing is broken."""
    offsets = {p: 0.25 for p in ALL_PLACEMENTS}
    trials = make_trials(constant_arms(0.4, offsets), constant_arms(8.0, {p: -3.0 for p in ALL_PLACEMENTS}))

    table = bootstrap_solver_estimands(trials, "within_2_hop", ALL_PLACEMENTS, n_resamples=200, seed=5)
    contrasts = table[table["estimand"] == "solver_contrast"]
    # With perfect pairing and constant arms the contrast cannot vary across draws.
    assert np.allclose(contrasts["ci_low"].to_numpy(), 0.25)
    assert np.allclose(contrasts["ci_high"].to_numpy(), 0.25)


# --- the frozen decision rule ------------------------------------------------


def _rule_inputs(within_offset: float, p90_offset: float, n_resamples: int = 50):
    trials = make_trials(
        constant_arms(0.5, {p: within_offset for p in ALL_PLACEMENTS}),
        constant_arms(8.0, {p: p90_offset for p in ALL_PLACEMENTS}),
    )
    thresholds = SolverEffectThresholds(n_resamples=n_resamples)
    table = build_solver_contrast_table(trials, thresholds, seed=9)
    return table, thresholds


def test_rule_calls_a_clear_improvement_when_both_bounds_clear():
    table, thresholds = _rule_inputs(within_offset=0.20, p90_offset=-3.0)
    verdicts = apply_practical_effect_rule(table, thresholds, n_usable_states=12)
    main = verdicts[verdicts["estimand"] == "solver_main_effect"].iloc[0]
    assert main["verdict"] == "meaningful_improvement"
    assert bool(main["within_2_hop_clears"]) and bool(main["p90_clears"])


def test_rule_calls_a_trade_off_when_the_adverse_tail_fails():
    # Primary clears easily; the tail improves by only 0.2 hops, short of -0.5.
    table, thresholds = _rule_inputs(within_offset=0.20, p90_offset=-0.2)
    verdicts = apply_practical_effect_rule(table, thresholds, n_usable_states=12)
    main = verdicts[verdicts["estimand"] == "solver_main_effect"].iloc[0]
    assert main["verdict"] == "trade_off"
    assert bool(main["within_2_hop_clears"]) and not bool(main["p90_clears"])


def test_rule_rejects_an_effect_below_the_primary_threshold():
    table, thresholds = _rule_inputs(within_offset=0.02, p90_offset=-3.0)
    verdicts = apply_practical_effect_rule(table, thresholds, n_usable_states=12)
    main = verdicts[verdicts["estimand"] == "solver_main_effect"].iloc[0]
    assert main["verdict"] == "no_meaningful_effect"


def test_primary_threshold_binds_on_the_interval_not_the_point_estimate():
    """A point estimate above +0.05 whose interval reaches below it must not pass."""
    rng = np.random.default_rng(20260805)
    rows = []
    for state in range(12):
        # Half the states show a large effect, half show none, so the point
        # estimate lands above +0.05 while the state-clustered interval is wide.
        effect = 0.30 if state % 2 == 0 else -0.15
        for placement in ALL_PLACEMENTS:
            for scenario in range(6):
                for replicate in range(2):
                    base = float(rng.random() * 0.2 + 0.4)
                    for solver, value in (
                        (SOLVER_NNLS, base),
                        (SOLVER_NEAREST_SIGNATURE, base + effect),
                    ):
                        rows.append(
                            {
                                "state_id": f"locked_test_{state:02d}",
                                "scenario_id": f"locked_test_{state:02d}_s{scenario}",
                                "replicate_id": replicate,
                                "method": placement,
                                "solver": solver,
                                "within_2_hop": value,
                                "graph_distance": 6.0,
                            }
                        )
    trials = pd.DataFrame(rows)
    thresholds = SolverEffectThresholds(n_resamples=400)
    table = build_solver_contrast_table(trials, thresholds, seed=2)

    main = table[(table["estimand"] == "solver_main_effect") & (table["metric"] == "within_2_hop")].iloc[0]
    assert main["estimate"] > 0.05
    assert main["ci_low"] < 0.05

    verdicts = apply_practical_effect_rule(table, thresholds, n_usable_states=12)
    assert verdicts[verdicts["estimand"] == "solver_main_effect"].iloc[0]["verdict"] == "no_meaningful_effect"


def test_feasibility_floor_suppresses_every_verdict():
    table, thresholds = _rule_inputs(within_offset=0.30, p90_offset=-5.0)
    verdicts = apply_practical_effect_rule(table, thresholds, n_usable_states=9)
    assert set(verdicts["verdict"]) == {"feasibility_limited"}
    # The estimates themselves survive the floor; only the verdict is withheld.
    assert verdicts["within_2_hop_estimate"].notna().all()


def test_verdicts_carry_the_unratified_label_until_sign_off():
    table, thresholds = _rule_inputs(within_offset=0.20, p90_offset=-3.0)
    assert thresholds.ratified is False
    verdicts = apply_practical_effect_rule(table, thresholds, n_usable_states=12)
    assert (verdicts["verdict_label"] == "threshold rule not yet ratified").all()

    ratified = SolverEffectThresholds(n_resamples=50, ratified=True)
    labelled = apply_practical_effect_rule(table, ratified, n_usable_states=12)
    assert (labelled["verdict_label"] == "").all()


def test_thresholds_match_the_frozen_protocol_values():
    thresholds = SolverEffectThresholds()
    assert thresholds.within_2_hop_ci_low_min == 0.05
    assert thresholds.p90_ci_high_max == -0.5
    assert thresholds.confidence == 0.95
    assert thresholds.n_resamples == 2000
    assert thresholds.min_usable_states == 10


# --- reporting helpers -------------------------------------------------------


def test_summarise_by_arm_covers_every_solver_placement_cell():
    trials = make_trials(
        constant_arms(0.5, {p: 0.1 for p in ALL_PLACEMENTS}),
        constant_arms(6.0, {p: -1.0 for p in ALL_PLACEMENTS}),
    )
    summary = summarise_by_arm(trials)
    assert len(summary) == len(ALL_PLACEMENTS) * 2
    assert set(summary["solver"]) == {SOLVER_NNLS, SOLVER_NEAREST_SIGNATURE}


def test_diagnostic_placement_is_flagged_in_the_contrast_table():
    trials = make_trials(
        constant_arms(0.5, {p: 0.1 for p in ALL_PLACEMENTS}),
        constant_arms(6.0, {p: -1.0 for p in ALL_PLACEMENTS}),
    )
    table = build_solver_contrast_table(trials, SolverEffectThresholds(n_resamples=20), seed=4)
    flagged = table[table["is_diagnostic_only"]]["placement"].unique().tolist()
    assert flagged == list(DIAGNOSTIC_PLACEMENTS)
