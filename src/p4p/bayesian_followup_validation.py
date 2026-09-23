"""Bayesian comparison of passive, withdrawal, pressure, and combined tests."""

from __future__ import annotations

import argparse
import json

import numpy as np
from joblib import Parallel, delayed

from .active_binary_search import _best_balanced_partition
from .additional_testing import withdrawal_demands
from .evaluation import network_distance
from .forward import HydraulicSolver
from .inverse.bayesian import (
    calibrate_emitter_coefficient_grid,
    solve_single_emitter_multistate_bayesian,
)
from .low_flow_passive import DEFAULT_NOISE_STD_M
from .mobile_sensor_validation import _selected_mobile_location
from .titahi_bay import (
    DEMAND_CASE_POPULATION_SCALED,
    FOLLOWUP_LEAK_MAGNITUDES_LPS,
    POPULATION_SCALED_NOMINAL_DMA_DEMAND_LPS,
    SENSOR_NODES,
    _perturb_demands_fixed_total,
    build_titahi_bay_network,
)
from .van_lagen_active import (
    DEFAULT_EMITTER_EXPONENT,
    DEFAULT_PRESSURE_ACTIONS_M,
    DEFAULT_SOURCE_HEAD_M,
    _calibrate_truth_coefficient,
)

METHODS = ("initial", "repeat", "passive_mobile", "withdrawal", "pressure", "pressure_withdrawal")


def _case_seed(seed, node, magnitude_lps, replicate):
    sequence = np.random.SeedSequence(
        [int(seed), int(node), int(round(magnitude_lps * 1e6)), int(replicate)]
    )
    return int(sequence.generate_state(1, dtype=np.uint32)[0])


def _predict_emitter_state(
    solver,
    hypotheses,
    sensors,
    demands,
    source_head_m,
    leak_exponent,
):
    relative = solver.solve(demands)
    if not relative.get("converged", False):
        return None
    baseline = solver.solve(
        demands,
        source_head=source_head_m,
        initial_heads=relative["heads"] + source_head_m,
    )
    if not baseline.get("converged", False):
        return None
    predictions = []
    for node, coefficient in hypotheses:
        coefficients = np.zeros(solver.num_nodes)
        coefficients[node] = coefficient
        solution = solver.solve(
            demands,
            source_head=source_head_m,
            leak_coefficients=coefficients,
            leak_exponent=leak_exponent,
            initial_heads=baseline["heads"],
        )
        if not solution.get("converged", False):
            return None
        predictions.append(solution["heads"][sensors])
    return np.asarray(predictions)


def _select_emitter_action(
    solver,
    hypotheses,
    sensors,
    *,
    normal_source_head_m,
    source_head_options,
    withdrawal_nodes,
    withdrawal_grid_lps,
    leak_exponent,
    noise_std_m,
    method,
):
    normal_predictions = _predict_emitter_state(
        solver,
        hypotheses,
        sensors,
        solver.network.demands,
        normal_source_head_m,
        leak_exponent,
    )
    if normal_predictions is None:
        raise RuntimeError("Normal shortlist predictions did not converge")
    repeat_partition = _best_balanced_partition(
        normal_predictions,
        [node for node, _ in hypotheses],
        noise_std_m,
    )
    rows = []
    infeasible = []
    for source_head in source_head_options:
        for action_node in withdrawal_nodes:
            for flow_lps in withdrawal_grid_lps:
                demands = (
                    solver.network.demands
                    if action_node is None
                    else withdrawal_demands(
                        solver.network.demands,
                        action_node,
                        flow_lps / 1000.0,
                        solver.source_index,
                    )
                )
                predictions = _predict_emitter_state(
                    solver,
                    hypotheses,
                    sensors,
                    demands,
                    source_head,
                    leak_exponent,
                )
                action = {
                    "source_head_m": float(source_head),
                    "withdrawal_node": None if action_node is None else int(action_node),
                    "withdrawal_lps": float(flow_lps),
                }
                if predictions is None:
                    infeasible.append(action)
                    continue
                partition = _best_balanced_partition(
                    predictions,
                    [node for node, _ in hypotheses],
                    noise_std_m,
                )
                rows.append(
                    {
                        **action,
                        **partition,
                        "separation_gain_noise_units": (
                            partition["minimum_cross_group_separation_noise_units"]
                            - repeat_partition["minimum_cross_group_separation_noise_units"]
                        ),
                    }
                )
    if not rows:
        raise RuntimeError(f"No feasible {method} action was found")
    rows.sort(
        key=lambda row: (
            -row["separation_gain_noise_units"],
            row["source_head_m"],
            -1 if row["withdrawal_node"] is None else row["withdrawal_node"],
            row["withdrawal_lps"],
        )
    )
    return {
        "method": method,
        "selected": rows[0],
        "repeat_partition": repeat_partition,
        "tested_actions": len(rows) + len(infeasible),
        "infeasible_actions": len(infeasible),
        "top_five": rows[:5],
        "truth_used_by_design": False,
    }


def _solve_emitter_truth(
    solver,
    demands,
    source_head_m,
    truth_coefficients,
    leak_exponent,
):
    relative = solver.solve(demands)
    if not relative.get("converged", False):
        return None
    baseline = solver.solve(
        demands,
        source_head=source_head_m,
        initial_heads=relative["heads"] + source_head_m,
    )
    if not baseline.get("converged", False):
        return None
    solution = solver.solve(
        demands,
        source_head=source_head_m,
        leak_coefficients=truth_coefficients,
        leak_exponent=leak_exponent,
        initial_heads=baseline["heads"],
    )
    return solution if solution.get("converged", False) else None


def _summary(fit, true_node):
    ranking = sorted(
        fit["candidate_results"],
        key=lambda row: (-row["posterior_probability"], row["node"]),
    )
    rank = 1 + next(index for index, row in enumerate(ranking) if row["node"] == true_node)
    true_row = next(row for row in ranking if row["node"] == true_node)
    return {
        "top_node": ranking[0]["node"],
        "top_node_probability": ranking[0]["posterior_probability"],
        "true_node_probability": true_row["posterior_probability"],
        "true_node_rank": rank,
        "exact": rank == 1,
        "top_three": rank <= 3,
        "credible_set_size_90pct": len(fit["credible_nodes"]),
    }


def run_bayesian_followup_case(
    *,
    true_node=10,
    leak_lps=FOLLOWUP_LEAK_MAGNITUDES_LPS[1],
    noise_std_m=DEFAULT_NOISE_STD_M,
    normal_source_head_m=DEFAULT_SOURCE_HEAD_M,
    pressure_actions_m=DEFAULT_PRESSURE_ACTIONS_M,
    withdrawal_grid_lps=(0.1, 0.4, 1.6),
    shortlist_size=10,
    flow_grid_points=8,
    leak_exponent=DEFAULT_EMITTER_EXPONENT,
    demand_error_std_fraction=0.0,
    seed=7,
):
    """Run all five follow-up arms on one shared Bayesian leak case."""
    network = build_titahi_bay_network(demand_case=DEMAND_CASE_POPULATION_SCALED)
    solver = HydraulicSolver(network, tolerance=1e-8)
    candidates = list(range(1, network.num_nodes))
    fixed_sensors = list(SENSOR_NODES)
    if true_node not in candidates:
        raise ValueError("true_node must be a valid non-source node")
    if not np.isfinite(leak_lps) or leak_lps <= 0.0:
        raise ValueError("leak_lps must be finite and positive")
    if not np.isfinite(noise_std_m) or noise_std_m <= 0.0:
        raise ValueError("noise_std_m must be finite and positive")
    if not isinstance(shortlist_size, (int, np.integer)) or not 2 <= shortlist_size <= len(candidates):
        raise ValueError("shortlist_size must be between 2 and the candidate count")
    if not isinstance(flow_grid_points, (int, np.integer)) or flow_grid_points < 2:
        raise ValueError("flow_grid_points must be an integer of at least two")
    if not np.isfinite(demand_error_std_fraction) or demand_error_std_fraction < 0.0:
        raise ValueError("demand_error_std_fraction must be finite and non-negative")

    demand_rng = np.random.default_rng(np.random.SeedSequence([int(seed), 1]))
    actual_demands = _perturb_demands_fixed_total(
        network.demands,
        demand_rng,
        demand_error_std_fraction,
    )
    truth_coefficient = _calibrate_truth_coefficient(
        solver,
        true_node,
        leak_lps,
        normal_source_head_m,
        leak_exponent,
        actual_demands,
    )
    truth_coefficients = np.zeros(network.num_nodes)
    truth_coefficients[true_node] = truth_coefficient
    normal_truth = _solve_emitter_truth(
        solver,
        actual_demands,
        normal_source_head_m,
        truth_coefficients,
        leak_exponent,
    )
    if normal_truth is None:
        raise RuntimeError("Normal truth state did not converge")

    noise_rng = np.random.default_rng(np.random.SeedSequence([int(seed), 2]))
    initial_noise = noise_rng.normal(0.0, noise_std_m, len(fixed_sensors))
    shared_followup_noise = noise_rng.normal(0.0, noise_std_m, len(fixed_sensors))
    mobile_noise = noise_rng.normal(0.0, noise_std_m, network.num_nodes)
    observed_initial = normal_truth["heads"][fixed_sensors] + initial_noise
    maximum_flow_m3s = 0.04 * POPULATION_SCALED_NOMINAL_DMA_DEMAND_LPS / 1000.0
    normal_flow_grid = np.linspace(
        maximum_flow_m3s / flow_grid_points,
        maximum_flow_m3s,
        flow_grid_points,
    )
    coefficient_grid = calibrate_emitter_coefficient_grid(
        solver,
        network.demands,
        normal_source_head_m,
        candidates,
        normal_flow_grid,
        leak_exponent=leak_exponent,
    )
    common_bayesian = {
        "normal_leak_flow_grid": normal_flow_grid,
        "measurement_std": noise_std_m,
        "coefficient_grid": coefficient_grid,
        "candidate_nodes": candidates,
        "leak_exponent": leak_exponent,
    }
    initial_fit = solve_single_emitter_multistate_bayesian(
        solver,
        [observed_initial],
        [fixed_sensors],
        network.demands[None, :],
        [normal_source_head_m],
        **common_bayesian,
    )
    initial_ranking = sorted(
        initial_fit["candidate_results"],
        key=lambda row: (-row["posterior_probability"], row["node"]),
    )
    hypotheses = [
        (row["node"], row["posterior_mean_coefficient"])
        for row in initial_ranking[:shortlist_size]
    ]

    withdrawal_design = _select_emitter_action(
        solver,
        hypotheses,
        fixed_sensors,
        normal_source_head_m=normal_source_head_m,
        source_head_options=[normal_source_head_m],
        withdrawal_nodes=candidates,
        withdrawal_grid_lps=withdrawal_grid_lps,
        leak_exponent=leak_exponent,
        noise_std_m=noise_std_m,
        method="withdrawal",
    )
    pressure_design = _select_emitter_action(
        solver,
        hypotheses,
        fixed_sensors,
        normal_source_head_m=normal_source_head_m,
        source_head_options=pressure_actions_m,
        withdrawal_nodes=[None],
        withdrawal_grid_lps=[0.0],
        leak_exponent=leak_exponent,
        noise_std_m=noise_std_m,
        method="pressure",
    )
    combined_design = _select_emitter_action(
        solver,
        hypotheses,
        fixed_sensors,
        normal_source_head_m=normal_source_head_m,
        source_head_options=pressure_actions_m,
        withdrawal_nodes=candidates,
        withdrawal_grid_lps=withdrawal_grid_lps,
        leak_exponent=leak_exponent,
        noise_std_m=noise_std_m,
        method="pressure_withdrawal",
    )
    mobile_node, mobile_target = _selected_mobile_location(network, initial_ranking, fixed_sensors)

    method_states = {
        "repeat": {
            "source_head_m": normal_source_head_m,
            "demands_nominal": network.demands,
            "demands_truth": actual_demands,
            "sensors": fixed_sensors,
        },
        "passive_mobile": {
            "source_head_m": normal_source_head_m,
            "demands_nominal": network.demands,
            "demands_truth": actual_demands,
            "sensors": fixed_sensors + [mobile_node],
        },
    }
    for method, design in (
        ("withdrawal", withdrawal_design),
        ("pressure", pressure_design),
        ("pressure_withdrawal", combined_design),
    ):
        selected = design["selected"]
        action_node = selected["withdrawal_node"]
        flow_lps = selected["withdrawal_lps"]
        nominal_demands = (
            network.demands
            if action_node is None
            else withdrawal_demands(network.demands, action_node, flow_lps / 1000.0, solver.source_index)
        )
        truth_demands = (
            actual_demands
            if action_node is None
            else withdrawal_demands(actual_demands, action_node, flow_lps / 1000.0, solver.source_index)
        )
        method_states[method] = {
            "source_head_m": selected["source_head_m"],
            "demands_nominal": nominal_demands,
            "demands_truth": truth_demands,
            "sensors": fixed_sensors,
        }

    summaries = {"initial": _summary(initial_fit, true_node)}
    action_failures = {}
    for method, state in method_states.items():
        truth = _solve_emitter_truth(
            solver,
            state["demands_truth"],
            state["source_head_m"],
            truth_coefficients,
            leak_exponent,
        )
        if truth is None:
            action_failures[method] = True
            summaries[method] = {
                "top_node": None,
                "true_node_rank": None,
                "exact": False,
                "top_three": False,
                "action_failure": True,
            }
            continue
        sensors = state["sensors"]
        followup_noise = (
            np.concatenate((shared_followup_noise, [mobile_noise[mobile_node]]))
            if method == "passive_mobile"
            else shared_followup_noise
        )
        observed_followup = truth["heads"][sensors] + followup_noise
        fit = solve_single_emitter_multistate_bayesian(
            solver,
            [observed_initial, observed_followup],
            [fixed_sensors, sensors],
            np.vstack((network.demands, state["demands_nominal"])),
            [normal_source_head_m, state["source_head_m"]],
            **common_bayesian,
        )
        summaries[method] = {**_summary(fit, true_node), "action_failure": False}
        action_failures[method] = False

    return {
        "conditions": {
            "demand_case": DEMAND_CASE_POPULATION_SCALED,
            "fixed_sensors": fixed_sensors,
            "noise_std_m": float(noise_std_m),
            "demand_error_std_fraction": float(demand_error_std_fraction),
            "normal_source_head_m": float(normal_source_head_m),
            "pressure_actions_m": [float(value) for value in pressure_actions_m],
            "withdrawal_grid_lps": [float(value) for value in withdrawal_grid_lps],
            "normal_leak_flow_grid_lps": [float(value * 1000.0) for value in normal_flow_grid],
            "pipe_condition_uncertainty_included": False,
            "shared_initial_case_and_fixed_sensor_noise": True,
            "pressure_dependent_leak_used_in_every_arm": True,
        },
        "synthetic_truth": {
            "node": int(true_node),
            "target_normal_leak_lps": float(leak_lps),
            "emitter_coefficient": float(truth_coefficient),
            "seed": int(seed),
        },
        "designs": {
            "passive_mobile": {
                "mobile_sensor_node": int(mobile_node),
                "target_top_candidate_node": int(mobile_target),
                "truth_used_by_design": False,
            },
            "withdrawal": withdrawal_design,
            "pressure": pressure_design,
            "pressure_withdrawal": combined_design,
        },
        "outcomes": summaries,
        "resource_budgets": {
            "repeat": {"field_actions": 0, "followup_pressure_readings": 12},
            "passive_mobile": {"field_actions": 1, "followup_pressure_readings": 13},
            "withdrawal": {"field_actions": 1, "followup_pressure_readings": 12},
            "pressure": {"field_actions": 1, "followup_pressure_readings": 12},
            "pressure_withdrawal": {"field_actions": 2, "followup_pressure_readings": 12},
        },
        "action_failures": action_failures,
        "interpretation_limits": [
            "All states use a synthetic zero-elevation pressure model and are not field-operable controls.",
            "The finite-grid Bayesian likelihood includes measurement noise but exact nominal demands and pipes.",
            "The passive arm has one extra follow-up reading; the combined arm requires two field actions.",
            "Action selection maximises a balanced-shortlist separation heuristic, not expected information gain.",
        ],
    }


def _method_metrics(rows, method, network):
    outcomes = [row["outcomes"][method] for row in rows]
    feasible = [outcome.get("action_failure") is not True for outcome in outcomes]
    distances = [
        network_distance(network, outcome["top_node"], row["synthetic_truth"]["node"])
        if is_feasible
        else np.inf
        for row, outcome, is_feasible in zip(rows, outcomes, feasible, strict=True)
    ]
    ranks = [outcome["true_node_rank"] for outcome, is_feasible in zip(outcomes, feasible, strict=True) if is_feasible]
    return {
        "exact_pct": float(100.0 * np.mean([outcome["exact"] for outcome in outcomes])),
        "top_three_pct": float(100.0 * np.mean([outcome["top_three"] for outcome in outcomes])),
        "within_500m_pct": float(100.0 * np.mean(np.asarray(distances) <= 500.0)),
        "action_failure_pct": float(100.0 * (1.0 - np.mean(feasible))),
        "mean_distance_m_conditional_on_feasible": (
            float(np.mean([distance for distance in distances if np.isfinite(distance)]))
            if any(feasible)
            else None
        ),
        "mean_true_node_rank_conditional_on_feasible": float(np.mean(ranks)) if ranks else None,
    }


def run_bayesian_followup_validation(
    *,
    nodes=None,
    magnitudes_lps=FOLLOWUP_LEAK_MAGNITUDES_LPS,
    replicates_per_node=1,
    n_jobs=1,
    seed=20260915,
    include_trials=False,
    **case_options,
):
    """Run all five follow-up arms over a shared all-node case grid."""
    candidates = list(range(1, 45))
    truth_nodes = candidates if nodes is None else [int(node) for node in nodes]
    magnitudes = [float(value) for value in magnitudes_lps]
    if not truth_nodes or len(set(truth_nodes)) != len(truth_nodes) or any(node not in candidates for node in truth_nodes):
        raise ValueError("nodes must contain unique valid non-source nodes")
    if not magnitudes or any(not np.isfinite(value) or value <= 0.0 for value in magnitudes):
        raise ValueError("magnitudes_lps must contain positive finite values")
    if not isinstance(replicates_per_node, (int, np.integer)) or replicates_per_node < 1:
        raise ValueError("replicates_per_node must be a positive integer")
    cases = [
        (node, magnitude, replicate)
        for magnitude in magnitudes
        for node in truth_nodes
        for replicate in range(int(replicates_per_node))
    ]
    rows = Parallel(n_jobs=n_jobs)(
        delayed(run_bayesian_followup_case)(
            true_node=node,
            leak_lps=magnitude,
            seed=_case_seed(seed, node, magnitude, replicate),
            **case_options,
        )
        for node, magnitude, replicate in cases
    )
    network = build_titahi_bay_network(demand_case=DEMAND_CASE_POPULATION_SCALED)

    def summarise(selected):
        metrics = {method: _method_metrics(selected, method, network) for method in METHODS}
        repeat_exact = metrics["repeat"]["exact_pct"]
        return {
            "cases": len(selected),
            "methods": metrics,
            "exact_gain_vs_repeat_pp": {
                method: metrics[method]["exact_pct"] - repeat_exact
                for method in METHODS
                if method not in ("initial", "repeat")
            },
        }

    result = {
        "conditions": {
            "truth_nodes": len(truth_nodes),
            "magnitudes_lps": magnitudes,
            "replicates_per_node": int(replicates_per_node),
            "total_cases": len(rows),
            "case_conditions": rows[0]["conditions"],
            "resource_budgets": rows[0]["resource_budgets"],
            "seed": int(seed),
            **case_options,
        },
        "overall": summarise(rows),
        "regimes": {
            f"leak_{magnitude:g}_lps": summarise(
                [row for row in rows if row["synthetic_truth"]["target_normal_leak_lps"] == magnitude]
            )
            for magnitude in magnitudes
        },
        "interpretation_limits": rows[0]["interpretation_limits"],
    }
    if include_trials:
        result["trials"] = rows
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--true-node", type=int)
    parser.add_argument("--all-nodes", action="store_true")
    parser.add_argument("--leak-lps", type=float)
    parser.add_argument("--n-jobs", type=int, default=1)
    parser.add_argument("--seed", type=int, default=20260915)
    args = parser.parse_args()
    if args.all_nodes:
        magnitudes = FOLLOWUP_LEAK_MAGNITUDES_LPS if args.leak_lps is None else (args.leak_lps,)
        result = run_bayesian_followup_validation(
            magnitudes_lps=magnitudes,
            n_jobs=args.n_jobs,
            seed=args.seed,
        )
    else:
        result = run_bayesian_followup_case(
            true_node=10 if args.true_node is None else args.true_node,
            leak_lps=FOLLOWUP_LEAK_MAGNITUDES_LPS[1] if args.leak_lps is None else args.leak_lps,
            seed=args.seed,
        )
    print(json.dumps(result, indent=2, sort_keys=True, allow_nan=False))
