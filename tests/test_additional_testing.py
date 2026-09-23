"""Checks for discrimination, persistent hypotheses, and synthetic test limits."""

import numpy as np
import pytest

from p4p.active_binary_search import (
    _best_balanced_partition,
    run_active_binary_search,
    run_sequential_active_search,
    select_active_binary_withdrawal_grid,
)
from p4p.additional_testing import (
    closest_pair,
    hypothesis_costs,
    predict_heads,
    rank_nodes,
    run_additional_test,
    select_active_withdrawal,
    select_passive_sensor,
    withdrawal_demands,
)
from p4p.additional_testing_sweep import run_sweep
from p4p.baseline import build_demo_network
from p4p.blind_active_validation import METHODS, run_blind_active_validation
from p4p.blind_passive import run_blind_passive_case, run_blind_passive_validation
from p4p.detection_limit import run_detection_limit
from p4p.followup_budget_validation import METHODS as BUDGET_METHODS
from p4p.followup_budget_validation import run_followup_budget_validation
from p4p.forward import HydraulicSolver
from p4p.mobile_sensor_validation import run_mobile_sensor_case, run_mobile_sensor_validation
from p4p.paired_followup_validation import METHODS as PAIRED_METHODS
from p4p.paired_followup_validation import run_paired_followup_validation
from p4p.passive_method_comparison import (
    cosine_costs,
    rmse_scores,
    run_passive_method_comparison,
    select_cholewa_sensor,
)
from p4p.titahi_bay import SENSOR_NODES
from p4p.traditional_search import (
    best_first_single_leak_search,
    linearised_candidate_queue,
    run_traditional_search_evaluation,
)
from p4p.van_lagen_active import run_van_lagen_pressure_test


def test_passive_selects_difference_not_largest_head_and_respects_access():
    heads = np.array([[0, 100, 2, 4], [0, 100, 5, 3]])
    scores = select_passive_sensor(heads, [1, 2, 3], 0.5)
    assert scores[0] == {"node": 2, "separation_noise_units": 6.0}
    assert select_passive_sensor(heads, [1, 3], 0.5)[0]["node"] == 3
    assert closest_pair(np.array([[0, 0], [1, 0], [1.1, 0]]), [0, 1, 2], 0.5) == (1, 2)


def test_joint_ranking_cannot_switch_magnitude_between_measurements():
    hypotheses = [(1, 4e-5), (1, 8e-5), (2, 4e-5)]
    before = hypothesis_costs(np.array([[0], [10], [2]]), np.array([0]), 1.0)
    after = hypothesis_costs(np.array([[10], [0], [2]]), np.array([0]), 1.0)
    ranking = rank_nodes(hypotheses, before + after)
    assert ranking[0]["node"] == 2
    assert ranking[0]["cost"] == 8
    assert ranking[1]["cost"] == 100


def test_withdrawal_conserves_mass_and_does_not_mutate_demands():
    demands = np.array([-0.003, 0.001, 0.002])
    changed = withdrawal_demands(demands, 2, 0.0001)
    np.testing.assert_array_equal(demands, [-0.003, 0.001, 0.002])
    assert changed[2] == pytest.approx(0.0021)
    assert changed.sum() == pytest.approx(0, abs=1e-15)
    with pytest.raises(ValueError, match="non-source"):
        withdrawal_demands(demands, 0, 0.0001)


def test_active_does_not_confuse_common_pressure_change_with_discrimination():
    network = build_demo_network()
    solver = HydraulicSolver(network, tolerance=1e-8)
    pair = [(2, 1e-4), (3, 1e-4)]
    # Sensor 1 sees the same upstream total flow for both branch-leak locations.
    normal = predict_heads(solver, network.demands, pair)
    changed = predict_heads(solver, withdrawal_demands(network.demands, 2, 1e-3), pair)
    assert abs(changed[0, 1] - normal[0, 1]) > 1e-4
    selected, _, separation = select_active_withdrawal(solver, network.demands, pair, [1], [1, 2, 3], 1e-3, 0.001)
    assert selected is None
    assert separation < 1e-6


def test_passive_resolves_numerical_tie_without_truth_in_selection():
    result = run_additional_test("passive")
    assert {22, 27}.issubset(result["before"]["numerically_tied_best_nodes"])
    assert result["design"]["selected_sensor_node"] == 27
    assert result["design"]["selected_sensor_node"] not in result["initial_sensor_nodes"]
    assert result["after"]["numerically_tied_best_nodes"] == [27]
    assert not result["assumptions"]["coverage_calibrated"]


def test_active_selected_and_zero_flow_control():
    result = run_additional_test("active", true_node=30)
    design = result["design"]
    assert design["selected_withdrawal_node"] == 32
    assert (
        design["top_five_test_locations"][0]["separation_noise_units"] > (design["repeat_pair_separation_noise_units"])
    )
    repeat = run_additional_test("active", true_node=30, test_flow_lps=0)
    assert repeat["design"]["selected_withdrawal_node"] is None
    assert repeat["after"] == repeat["repeat_without_intervention"]


def test_off_grid_truth_is_not_inserted_and_runs_are_repeatable():
    first = run_additional_test("passive", leak_lps=0.07)
    assert first == run_additional_test("passive", leak_lps=0.07)
    assert 0.07 not in first["assumptions"]["magnitude_grid_lps"]


def test_rmse_and_squared_error_rank_catalogue_identically():
    predicted = np.array([[1.0, 2.0], [1.5, 1.5], [4.0, 5.0]])
    observed = np.array([1.0, 1.0])
    squared = hypothesis_costs(predicted, observed, 0.5)
    rmse = rmse_scores(predicted, observed, 0.5)
    assert np.array_equal(np.argsort(squared), np.argsort(rmse))


def test_cosine_localisation_uses_signature_direction_not_scale():
    signatures = np.array([[-1.0, -2.0], [-2.0, 1.0], [1.0, 2.0]])
    costs = cosine_costs(signatures, np.array([-4.0, -8.0]))
    assert costs[0] == pytest.approx(0.0)
    assert costs[2] == pytest.approx(2.0)
    with pytest.raises(ValueError, match="non-zero"):
        cosine_costs(signatures, np.zeros(2))


def test_cholewa_sensor_uses_top_node_or_nearest_available_node():
    network = build_demo_network()
    assert select_cholewa_sensor(network, 2, [1, 2, 3]) == 2
    assert select_cholewa_sensor(network, 2, [1, 3]) in (1, 3)


def test_small_passive_method_comparison_keeps_casillas_placement_out():
    result = run_passive_method_comparison(replicates=1, nodes=[27])
    assert result["trials"] == 3
    assert not result["settings"]["casillas_sensor_placement_implemented"]
    assert set(result["results"]) == {"initial_12", "cholewa_add_one", "current_add_one"}
    assert "current_vs_cholewa_placement_with_catalogue_score" in result["paired_comparisons"]
    for configuration in result["results"].values():
        assert configuration["current_catalogue_sse"] == configuration["cholewa_catalogue_rmse"]


def test_detection_limit_works_downward_and_separates_detection_from_localisation():
    result = run_detection_limit(magnitudes_lps=(0.2, 0.01), nodes=[27])
    rows = result["by_magnitude_descending"]
    assert rows[0]["leak_lps"] > rows[1]["leak_lps"]
    assert rows[0]["mean_node_detection_power_pct"] >= rows[1]["mean_node_detection_power_pct"]
    assert result["conditions"]["false_alarm_probability"] == 0.01
    assert "not exact leak localisation" in result["interpretation_limits"][1]


@pytest.mark.parametrize(
    "options",
    [
        {"magnitudes_lps": (0.01, 0.02)},
        {"magnitudes_lps": (0.01, 0.01)},
        {"noise_std_m": 0},
        {"false_alarm_probability": 1},
    ],
)
def test_detection_limit_rejects_invalid_settings(options):
    with pytest.raises(ValueError):
        run_detection_limit(nodes=[27], **options)


def test_small_sweep_covers_each_regime_without_writing_results():
    result = run_sweep(replicates=1, nodes=[27], seed=11)
    assert result["total_paired_trials"] == 14
    assert set(result["regimes"]) == {"grid_1mm", "grid_5mm", "grid_25mm", "off_grid_1mm", "demand_error_1mm"}
    assert result["regimes"]["grid_1mm"]["methods"]["passive"]["exact_pct"] >= 0.0


@pytest.mark.parametrize(
    "options", [{"true_node": 0}, {"noise_std_m": 0}, {"test_flow_lps": -1}, {"leak_lps": float("nan")}]
)
def test_invalid_experiment_inputs(options):
    with pytest.raises(ValueError):
        run_additional_test("active", **options)


def test_linearised_queue_fits_unknown_magnitude_without_truth():
    queue = linearised_candidate_queue(
        np.zeros(4),
        np.array([-2.0, -1.0]),
        np.array([[0.0, -1.0, 0.0, -1.0], [0.0, 0.0, -1.0, -0.5]]),
        [1, 2],
        [1, 2, 3],
        noise_std_m=1.0,
        magnitude_bounds=(0.0, 3.0),
    )
    assert queue[0]["node"] == 3
    assert queue[0]["heuristic_magnitude_lps"] == pytest.approx(2000.0)


def test_best_first_search_hides_truth_and_can_be_exhaustive():
    network = build_demo_network()
    solver = HydraulicSolver(network, tolerance=1e-8)
    leaks = np.zeros(network.num_nodes)
    leaks[3] = 1e-4
    observed = solver.solve(network.demands, leaks=leaks)["heads"][[1, 2, 3]]
    result = best_first_single_leak_search(
        solver,
        observed,
        [1, 2, 3],
        noise_std_m=0.001,
        candidate_nodes=[1, 2, 3],
        magnitude_bounds=(0.0, 3e-4),
    )
    assert result["node"] == 3
    assert result["truth_used_by_search"] is False
    assert result["exhaustive_guarantee"] is True


def test_small_traditional_search_evaluation_is_repeatable_and_unknown_magnitude():
    options = {"nodes": [10], "replicates_per_node": 1, "best_first_budget": 2, "seed": 13}
    first = run_traditional_search_evaluation(**options)
    assert first == run_traditional_search_evaluation(**options)
    assert first["conditions"]["magnitude_known_to_locator"] is False
    assert first["conditions"]["truth_used_only_for_scoring"] is True
    assert first["total_trials"] == 1
    summary = run_traditional_search_evaluation(**options, include_trials=False)
    assert "trials" not in summary


def test_balanced_partition_keeps_similar_candidates_together():
    partition = _best_balanced_partition(np.array([[0.0], [0.1], [5.0], [5.1]]), [1, 2, 3, 4], 1.0)
    groups = {frozenset(partition["left_nodes"]), frozenset(partition["right_nodes"])}
    assert groups == {frozenset((1, 2)), frozenset((3, 4))}


def test_active_binary_search_keeps_truth_out_of_design_and_magnitude_unknown():
    result = run_active_binary_search(true_node=10, shortlist_size=4, seed=17)
    assert result["design"]["truth_used_by_design"] is False
    assert result["conditions"]["magnitude_known_to_locator"] is False
    assert result["conditions"]["passive_comparator_included"] is False
    assert "repeat_without_intervention" in result


def test_location_flow_grid_and_sequential_search_remain_blind():
    network = build_demo_network()
    solver = HydraulicSolver(network, tolerance=1e-8)
    design = select_active_binary_withdrawal_grid(
        solver,
        network.demands,
        [(2, 1e-4), (3, 1e-4)],
        [1, 2, 3],
        [1, 2, 3],
        withdrawal_grid_lps=(0.1, 0.2),
        noise_std_m=0.001,
    )
    assert design["tested_action_flow_pairs"] == 6
    assert design["truth_used_by_design"] is False

    result = run_sequential_active_search(
        true_node=10,
        shortlist_size=4,
        max_actions=1,
        withdrawal_grid_lps=(0.1,),
        strategy="greedy",
        seed=19,
    )
    assert result["conditions"]["magnitude_known_to_locator"] is False
    assert result["conditions"]["passive_comparator_included"] is False
    assert len(result["steps"]) == 1


def test_van_lagen_pressure_test_fits_emitter_without_truth():
    result = run_van_lagen_pressure_test(true_node=10, shortlist_size=4, seed=23)
    assert result["conditions"]["magnitude_known_to_locator"] is False
    assert result["conditions"]["passive_comparator_included"] is False
    assert result["design"]["truth_used_by_design"] is False
    assert result["synthetic_truth"]["normal_leak_lps"] == pytest.approx(0.005, rel=1e-6)


def test_small_blind_active_validation_has_no_passive_or_known_magnitude():
    result = run_blind_active_validation(
        nodes=[10],
        magnitudes_lps=(0.005,),
        demand_error_std_fractions=(0.0,),
        replicates_per_node=1,
        withdrawal_grid_lps=(0.1,),
        n_jobs=1,
    )
    assert result["conditions"]["magnitudes_known_to_locator"] is False
    assert result["conditions"]["passive_comparator_included"] is False
    assert result["conditions"]["total_paired_cases"] == 1
    assert set(next(iter(result["regimes"].values()))["methods"]) == set(METHODS)


def test_blind_passive_case_estimates_magnitude_and_adds_unique_sensors():
    result = run_blind_passive_case(true_node=10, max_additional_sensors=2, seed=29)
    assert result["conditions"]["magnitude_known_to_locator"] is False
    assert result["conditions"]["active_comparator_included"] is False
    assert (
        result["one_sensor_at_exact_top_candidate"]["selected_sensor_node"]
        == result["initial"]["top_node"]
    )
    for strategy in result["strategies"].values():
        selected = [step["design"]["selected_sensor_node"] for step in strategy["steps"]]
        assert len(selected) == len(set(selected))
        assert not set(selected).intersection(SENSOR_NODES)


def test_small_blind_passive_validation_has_expected_sensor_curve():
    result = run_blind_passive_validation(
        nodes=[10],
        magnitudes_lps=(0.005,),
        demand_error_std_fractions=(0.0,),
        replicates_per_node=1,
        max_additional_sensors=1,
        n_jobs=1,
    )
    assert result["conditions"]["magnitudes_known_to_locator"] is False
    regime = next(iter(result["regimes"].values()))
    assert set(regime["localisation"]) == {
        "initial_12",
        "exact_top_candidate_plus_1",
        "random_sensor_plus_1",
        "pair_separation_plus_1",
        "top_candidate_plus_1",
    }


def test_small_paired_followup_validation_matches_cases_and_budgets():
    result = run_paired_followup_validation(
        nodes=[10],
        magnitudes_lps=(0.005,),
        demand_error_std_fractions=(0.0,),
        replicates_per_node=1,
        withdrawal_grid_lps=(0.1,),
        n_jobs=1,
    )
    assert result["conditions"]["total_paired_cases"] == 1
    assert result["conditions"]["same_initial_noise_and_demand_error_across_methods"]
    regime = next(iter(result["regimes"].values()))
    assert set(regime["methods"]) == set(PAIRED_METHODS)
    assert set(result["overall"]["methods"]) == set(PAIRED_METHODS)
    assert set(regime["measurement_matched_comparisons"]) == {
        "selected_sensor_vs_random_sensor",
        "selected_withdrawal_vs_random_withdrawal",
        "selected_withdrawal_vs_repeat_only",
    }
    assert result["resource_budgets"]["selected_sensor_pair_1"]["additional_pressure_readings"] == 1
    assert result["resource_budgets"]["selected_withdrawal_12"]["additional_pressure_readings"] == 12


def test_small_followup_budget_validation_reports_every_action_count():
    result = run_followup_budget_validation(
        nodes=[10],
        magnitudes_lps=(0.1643125,),
        demand_error_std_fractions=(0.0,),
        replicates_per_node=1,
        max_actions=2,
        withdrawal_grid_lps=(0.1,),
        n_jobs=1,
    )

    assert result["conditions"]["total_cases"] == 1
    assert set(result["overall"]["curves"]) == set(BUDGET_METHODS)
    assert all(len(curve) == 3 for curve in result["overall"]["curves"].values())
    assert result["overall"]["curves"]["selected_passive_sensor"][2][
        "additional_pressure_readings"
    ] == 2
    assert result["overall"]["curves"]["selected_active_withdrawal"][2][
        "additional_pressure_readings"
    ] == 24


def test_mobile_sensor_case_reuses_one_physical_sensor_and_accumulates_rounds():
    result = run_mobile_sensor_case(true_node=10, leak_lps=0.1643125, rounds=2, seed=41)

    assert result["conditions"]["physical_mobile_sensors"] == 1
    assert result["conditions"]["fixed_sensors_reread_each_round"]
    assert result["conditions"]["historical_readings_retained"]
    assert len(result["outcomes"]["selected_mobile"]) == 3
    assert len(result["designs"]["selected_mobile"]) == 2


def test_small_mobile_sensor_validation_reports_round_and_reading_budgets():
    result = run_mobile_sensor_validation(
        nodes=[10],
        magnitudes_lps=(0.1643125,),
        rounds=2,
        n_jobs=1,
    )

    selected = result["overall"]["curves"]["selected_mobile"]
    repeat = result["overall"]["curves"]["repeat_only"]
    assert [row["round"] for row in selected] == [0, 1, 2]
    assert selected[2]["physical_mobile_sensors"] == 1
    assert selected[2]["additional_pressure_readings"] == 26
    assert repeat[2]["additional_pressure_readings"] == 24


@pytest.mark.parametrize(
    "options",
    [
        {"nodes": []},
        {"magnitudes_lps": (0.0,)},
        {"demand_error_std_fractions": (-0.1,)},
        {"replicates_per_node": 0},
    ],
)
def test_paired_followup_validation_rejects_invalid_settings(options):
    with pytest.raises(ValueError):
        run_paired_followup_validation(**options)
