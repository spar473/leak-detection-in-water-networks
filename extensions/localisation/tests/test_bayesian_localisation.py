"""Checks for finite-grid Bayesian leak localisation."""

import numpy as np
import pytest

from p4p.baseline import build_demo_network
from p4p.bayesian_active_validation import run_bayesian_withdrawal_case
from p4p.bayesian_followup_validation import run_bayesian_followup_case
from p4p.forward import HydraulicSolver
from p4p.inverse.bayesian import (
    solve_single_emitter_multistate_bayesian,
    solve_single_leak_multistate_bayesian,
)
from p4p.titahi_bay import FOLLOWUP_LEAK_MAGNITUDES_LPS


def test_bayesian_locator_normalises_and_recovers_clean_demo_leak():
    network = build_demo_network()
    solver = HydraulicSolver(network, tolerance=1e-8)
    leaks = np.zeros(network.num_nodes)
    leaks[3] = 1e-4
    observed = solver.solve(network.demands, leaks=leaks)["heads"][[1, 2, 3]]
    result = solve_single_leak_multistate_bayesian(
        solver,
        observed[None, :],
        [1, 2, 3],
        network.demands[None, :],
        candidate_nodes=[1, 2, 3],
        magnitude_grid=[5e-5, 1e-4, 1.5e-4],
        measurement_std=1e-4,
    )
    probabilities = [row["posterior_probability"] for row in result["candidate_results"]]
    assert sum(probabilities) == pytest.approx(1.0)
    assert result["node"] == 3
    assert result["map_magnitude"] == pytest.approx(1e-4)
    assert 3 in result["credible_nodes"]
    assert "exact_demands_and_pipe_parameters" in result["assumptions"]


def test_bayesian_locator_respects_declared_node_prior():
    network = build_demo_network()
    solver = HydraulicSolver(network, tolerance=1e-8)
    observed = solver.solve(network.demands)["heads"][[1, 2, 3]]
    result = solve_single_leak_multistate_bayesian(
        solver,
        observed[None, :],
        [1, 2, 3],
        network.demands[None, :],
        candidate_nodes=[1, 2, 3],
        magnitude_grid=[0.0],
        measurement_std=0.01,
        node_prior=[0.0, 0.25, 0.75],
    )
    by_node = {row["node"]: row["posterior_probability"] for row in result["candidate_results"]}
    assert by_node == pytest.approx({1: 0.0, 2: 0.25, 3: 0.75})


def test_matched_active_case_reports_both_locators_without_pipe_uncertainty():
    result = run_bayesian_withdrawal_case(
        true_node=10,
        leak_lps=FOLLOWUP_LEAK_MAGNITUDES_LPS[0],
        withdrawal_grid_lps=(0.1,),
        shortlist_size=4,
        magnitude_grid_points=4,
        seed=31,
    )
    assert set(result) >= {"least_squares", "bayesian", "design"}
    assert set(result["least_squares"]) == {"initial", "repeat", "active"}
    assert set(result["bayesian"]) == {"initial", "repeat", "active"}
    assert result["conditions"]["same_observations_and_action_for_both_locators"]
    assert result["conditions"]["pipe_condition_uncertainty_included"] is False
    assert result["design"]["truth_used_by_design"] is False


def test_bayesian_emitter_locator_accepts_different_sensor_sets_by_state():
    network = build_demo_network()
    solver = HydraulicSolver(network, tolerance=1e-8)
    source_head = 50.0
    relative = solver.solve(network.demands)
    baseline = solver.solve(
        network.demands,
        source_head=source_head,
        initial_heads=relative["heads"] + source_head,
    )
    coefficients = np.zeros(network.num_nodes)
    coefficients[3] = 1e-5
    truth = solver.solve(
        network.demands,
        source_head=source_head,
        leak_coefficients=coefficients,
        initial_heads=baseline["heads"],
    )
    flow = truth["pressure_dependent_leaks"][3]
    result = solve_single_emitter_multistate_bayesian(
        solver,
        [truth["heads"][[1, 2]], truth["heads"][[1, 2, 3]]],
        [[1, 2], [1, 2, 3]],
        np.vstack((network.demands, network.demands)),
        [source_head, source_head],
        candidate_nodes=[1, 2, 3],
        normal_leak_flow_grid=[0.75 * flow, flow, 1.25 * flow],
        measurement_std=1e-4,
    )
    assert result["node"] == 3
    assert sum(row["posterior_probability"] for row in result["candidate_results"]) == pytest.approx(1.0)
    assert result["hydraulic_states"] == 2


def test_five_arm_case_uses_bayesian_emitter_and_reports_resource_difference():
    result = run_bayesian_followup_case(
        true_node=10,
        leak_lps=FOLLOWUP_LEAK_MAGNITUDES_LPS[0],
        pressure_actions_m=(47.5,),
        withdrawal_grid_lps=(0.1,),
        shortlist_size=4,
        flow_grid_points=4,
        seed=37,
    )
    assert set(result["outcomes"]) == {
        "initial",
        "repeat",
        "passive_mobile",
        "withdrawal",
        "pressure",
        "pressure_withdrawal",
    }
    assert result["conditions"]["pressure_dependent_leak_used_in_every_arm"]
    assert result["conditions"]["pipe_condition_uncertainty_included"] is False
    assert result["resource_budgets"]["passive_mobile"]["followup_pressure_readings"] == 13
    assert result["resource_budgets"]["pressure_withdrawal"]["field_actions"] == 2
    assert all(design["truth_used_by_design"] is False for design in result["designs"].values())
