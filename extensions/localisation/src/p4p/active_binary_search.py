"""Active binary-partition search using a known controlled withdrawal."""

from __future__ import annotations

import argparse
import json
from itertools import combinations

import numpy as np

from .additional_testing import predict_heads, withdrawal_demands
from .forward import HydraulicSolver
from .inverse.nonlinear import solve_single_leak_multistate_nonlinear, solve_single_leak_nonlinear
from .low_flow_passive import DEFAULT_LEAK_LPS, DEFAULT_NOISE_STD_M
from .titahi_bay import (
    DEMAND_CASE_POPULATION_SCALED,
    POPULATION_SCALED_NONLINEAR_MAGNITUDE_BOUNDS,
    SENSOR_NODES,
    _perturb_demands_fixed_total,
    build_titahi_bay_network,
)


def _best_balanced_partition(predictions, nodes, noise_std_m):
    """Find the balanced two-way split with maximum cross-group spacing."""
    predictions = np.asarray(predictions, dtype=float)
    nodes = [int(node) for node in nodes]
    count = len(nodes)
    if predictions.shape[0] != count or count < 2:
        raise ValueError("predictions and nodes must describe at least two candidates")
    left_size = count // 2
    indices = tuple(range(count))
    pair_distances = np.linalg.norm(
        (predictions[:, None, :] - predictions[None, :, :]) / noise_std_m,
        axis=2,
    )
    best = None
    # Requiring candidate zero in the left group removes symmetric duplicates
    # when the two groups have equal size.
    for left in combinations(indices, left_size):
        if count % 2 == 0 and 0 not in left:
            continue
        left_set = set(left)
        right = tuple(index for index in indices if index not in left_set)
        margin = float(np.min(pair_distances[np.ix_(left, right)]))
        row = {
            "left_nodes": [nodes[index] for index in left],
            "right_nodes": [nodes[index] for index in right],
            "minimum_cross_group_separation_noise_units": margin,
        }
        if best is None or (margin, tuple(-node for node in row["left_nodes"])) > (
            best["minimum_cross_group_separation_noise_units"],
            tuple(-node for node in best["left_nodes"]),
        ):
            best = row
    return best


def _predict_changed_state(solver, demands, hypotheses, initial_heads):
    """Predict one action state with a nearby warm start; return ``None`` if infeasible."""
    baseline = solver.solve(demands, initial_heads=initial_heads)
    if not baseline.get("converged", False):
        return None
    predictions = []
    for node, magnitude in hypotheses:
        leaks = np.zeros(solver.num_nodes)
        leaks[node] = magnitude
        solution = solver.solve(demands, leaks=leaks, initial_heads=baseline["heads"])
        if not solution.get("converged", False):
            return None
        predictions.append(solution["heads"])
    return np.asarray(predictions)


def _solve_truth_withdrawal_continuation(
    solver,
    base_demands,
    leaks,
    action_node,
    withdrawal_lps,
    initial_heads,
):
    """Reach a selected truth state by progressively applying its withdrawal."""
    for increments in (4, 10, 25):
        heads = np.asarray(initial_heads, dtype=float)
        solution = None
        usable = True
        for fraction in np.linspace(1.0 / increments, 1.0, increments):
            demands = withdrawal_demands(
                base_demands,
                action_node,
                withdrawal_lps * fraction / 1000.0,
                solver.source_index,
            )
            solution = solver.solve(demands, leaks=leaks, initial_heads=heads)
            if not solution.get("converged", False) and solution["residual"] >= solver.tolerance:
                usable = False
                break
            heads = solution["heads"]
        if usable:
            return solution
    return None


def select_active_binary_withdrawal(
    solver,
    demands,
    candidate_hypotheses,
    sensors,
    action_nodes,
    *,
    withdrawal_lps,
    noise_std_m,
):
    """Exhaustively select the action giving the strongest balanced split."""
    if len(candidate_hypotheses) < 2:
        raise ValueError("candidate_hypotheses must contain at least two entries")
    if not np.isfinite(withdrawal_lps) or withdrawal_lps < 0.0:
        raise ValueError("withdrawal_lps must be finite and non-negative")
    if not np.isfinite(noise_std_m) or noise_std_m <= 0.0:
        raise ValueError("noise_std_m must be finite and positive")
    candidate_nodes = [node for node, _ in candidate_hypotheses]
    normal_predictions = predict_heads(solver, demands, candidate_hypotheses)[:, sensors]
    normal_solution = solver.solve(demands)
    if not normal_solution.get("converged", False):
        raise RuntimeError("Normal action-design state did not converge")
    repeat_partition = _best_balanced_partition(normal_predictions, candidate_nodes, noise_std_m)
    actions = []
    infeasible_action_nodes = []
    for action_node in action_nodes:
        changed_demands = withdrawal_demands(
            demands,
            action_node,
            withdrawal_lps / 1000.0,
            solver.source_index,
        )
        predictions = _predict_changed_state(
            solver,
            changed_demands,
            candidate_hypotheses,
            normal_solution["heads"],
        )
        if predictions is None:
            infeasible_action_nodes.append(int(action_node))
            continue
        predictions = predictions[:, sensors]
        partition = _best_balanced_partition(predictions, candidate_nodes, noise_std_m)
        actions.append({"action_node": int(action_node), **partition})
    actions.sort(
        key=lambda row: (
            -row["minimum_cross_group_separation_noise_units"],
            row["action_node"],
        )
    )
    if not actions:
        raise RuntimeError("No candidate withdrawal produced converged hydraulic predictions")
    selected = actions[0]
    gain = (
        selected["minimum_cross_group_separation_noise_units"]
        - repeat_partition["minimum_cross_group_separation_noise_units"]
    )
    return {
        "selected_action_node": selected["action_node"] if gain > 1e-6 else None,
        "selected_partition": selected,
        "repeat_partition": repeat_partition,
        "separation_gain_noise_units": float(gain),
        "top_five_actions": actions[:5],
        "feasible_action_count": len(actions),
        "infeasible_action_nodes": infeasible_action_nodes,
        "truth_used_by_design": False,
    }


def select_active_binary_withdrawal_grid(
    solver,
    demands,
    candidate_hypotheses,
    sensors,
    action_nodes,
    *,
    withdrawal_grid_lps,
    noise_std_m,
):
    """Exhaustively search withdrawal location and a predeclared flow grid."""
    flows = [float(flow) for flow in withdrawal_grid_lps]
    if not flows or any(not np.isfinite(flow) or flow <= 0.0 for flow in flows):
        raise ValueError("withdrawal_grid_lps must contain positive finite flows")
    rows = []
    infeasible = []
    repeat_partition = None
    for flow in flows:
        try:
            result = select_active_binary_withdrawal(
                solver,
                demands,
                candidate_hypotheses,
                sensors,
                action_nodes,
                withdrawal_lps=flow,
                noise_std_m=noise_std_m,
            )
        except RuntimeError:
            infeasible.extend({"action_node": int(node), "withdrawal_lps": flow} for node in action_nodes)
            continue
        repeat_partition = result["repeat_partition"]
        infeasible.extend(
            {"action_node": node, "withdrawal_lps": flow} for node in result["infeasible_action_nodes"]
        )
        for action in result["top_five_actions"]:
            # The underlying selector sorts all actions before truncating. The
            # best row for each flow is sufficient to find the global best flow.
            if action is result["top_five_actions"][0]:
                rows.append(
                    {
                        **action,
                        "withdrawal_lps": flow,
                        "separation_gain_noise_units": (
                            action["minimum_cross_group_separation_noise_units"]
                            - repeat_partition["minimum_cross_group_separation_noise_units"]
                        ),
                    }
                )
    if not rows:
        raise RuntimeError("No location-flow action produced converged hydraulic predictions")
    rows.sort(
        key=lambda row: (
            -row["separation_gain_noise_units"],
            row["withdrawal_lps"],
            row["action_node"],
        )
    )
    selected = rows[0]
    return {
        "strategy": "balanced_binary_partition",
        "selected_action_node": selected["action_node"],
        "selected_withdrawal_lps": selected["withdrawal_lps"],
        "selected_partition": selected,
        "repeat_partition": repeat_partition,
        "separation_gain_noise_units": selected["separation_gain_noise_units"],
        "best_action_by_flow": rows,
        "tested_action_flow_pairs": len(action_nodes) * len(flows),
        "infeasible_action_flow_pairs": infeasible,
        "truth_used_by_design": False,
    }


def _minimum_pair_separation(predictions, noise_std_m):
    predictions = np.asarray(predictions, dtype=float)
    if predictions.ndim != 2 or predictions.shape[0] < 2:
        raise ValueError("predictions must contain at least two candidate rows")
    distances = np.linalg.norm(
        (predictions[:, None, :] - predictions[None, :, :]) / noise_std_m,
        axis=2,
    )
    return float(np.min(distances[np.triu_indices(predictions.shape[0], k=1)]))


def select_active_greedy_withdrawal_grid(
    solver,
    demands,
    candidate_hypotheses,
    sensors,
    action_nodes,
    *,
    withdrawal_grid_lps,
    noise_std_m,
):
    """Greedily maximise the shortlist's worst pairwise separation."""
    flows = [float(flow) for flow in withdrawal_grid_lps]
    if not flows or any(not np.isfinite(flow) or flow <= 0.0 for flow in flows):
        raise ValueError("withdrawal_grid_lps must contain positive finite flows")
    normal = predict_heads(solver, demands, candidate_hypotheses)[:, sensors]
    repeat_score = _minimum_pair_separation(normal, noise_std_m)
    normal_solution = solver.solve(demands)
    rows = []
    infeasible = []
    for flow in flows:
        for action_node in action_nodes:
            changed = withdrawal_demands(demands, action_node, flow / 1000.0, solver.source_index)
            predictions = _predict_changed_state(
                solver,
                changed,
                candidate_hypotheses,
                normal_solution["heads"],
            )
            if predictions is None:
                infeasible.append({"action_node": int(action_node), "withdrawal_lps": flow})
                continue
            score = _minimum_pair_separation(predictions[:, sensors], noise_std_m)
            rows.append(
                {
                    "action_node": int(action_node),
                    "withdrawal_lps": flow,
                    "minimum_pair_separation_noise_units": score,
                    "separation_gain_noise_units": score - repeat_score,
                }
            )
    if not rows:
        raise RuntimeError("No location-flow action produced converged hydraulic predictions")
    rows.sort(
        key=lambda row: (
            -row["separation_gain_noise_units"],
            row["withdrawal_lps"],
            row["action_node"],
        )
    )
    selected = rows[0]
    return {
        "strategy": "greedy_maximin",
        "selected_action_node": selected["action_node"],
        "selected_withdrawal_lps": selected["withdrawal_lps"],
        "repeat_minimum_pair_separation_noise_units": repeat_score,
        "separation_gain_noise_units": selected["separation_gain_noise_units"],
        "top_five_action_flow_pairs": rows[:5],
        "tested_action_flow_pairs": len(action_nodes) * len(flows),
        "infeasible_action_flow_pairs": infeasible,
        "truth_used_by_design": False,
    }


def run_sequential_active_search(
    *,
    true_node=10,
    leak_lps=DEFAULT_LEAK_LPS,
    noise_std_m=DEFAULT_NOISE_STD_M,
    withdrawal_grid_lps=(0.1, 0.4, 1.6),
    shortlist_size=10,
    max_actions=5,
    strategy="binary",
    demand_error_std_fraction=0.0,
    seed=7,
):
    """Adaptively select up to five blind controlled-withdrawal states."""
    if strategy not in ("binary", "greedy"):
        raise ValueError("strategy must be binary or greedy")
    if not isinstance(max_actions, (int, np.integer)) or not 1 <= max_actions <= 5:
        raise ValueError("max_actions must be an integer from 1 to 5")
    network = build_titahi_bay_network(demand_case=DEMAND_CASE_POPULATION_SCALED)
    solver = HydraulicSolver(network, tolerance=1e-3)
    candidates = list(range(1, network.num_nodes))
    sensors = list(SENSOR_NODES)
    if true_node not in candidates:
        raise ValueError("true_node must be a valid non-source node")
    if not np.isfinite(leak_lps) or leak_lps <= 0.0:
        raise ValueError("leak_lps must be finite and positive")
    if not np.isfinite(noise_std_m) or noise_std_m <= 0.0:
        raise ValueError("noise_std_m must be finite and positive")
    if not np.isfinite(demand_error_std_fraction) or demand_error_std_fraction < 0.0:
        raise ValueError("demand_error_std_fraction must be finite and non-negative")
    if not isinstance(shortlist_size, (int, np.integer)) or not 2 <= shortlist_size <= len(candidates):
        raise ValueError("shortlist_size must be between 2 and the candidate count")

    baseline = solver.solve(network.demands)
    demand_rng = np.random.default_rng(np.random.SeedSequence([int(seed), 1]))
    actual_demands = _perturb_demands_fixed_total(
        network.demands,
        demand_rng,
        demand_error_std_fraction,
    )
    leaks = np.zeros(network.num_nodes)
    leaks[true_node] = leak_lps / 1000.0
    normal_truth = solver.solve(actual_demands, leaks=leaks, initial_heads=baseline["heads"])
    if not normal_truth.get("converged", False):
        raise RuntimeError("Truth hydraulic solve did not converge")
    rng = np.random.default_rng(np.random.SeedSequence([int(seed), 2]))
    normal_truth_heads = normal_truth["heads"][sensors]
    first_noise = rng.normal(0.0, noise_std_m, len(sensors))
    observed_states = [normal_truth_heads + first_noise]
    demand_states = [network.demands.copy()]
    repeat_observed = [normal_truth_heads + first_noise]
    repeat_demands = [network.demands.copy()]
    random_observed = [normal_truth_heads + first_noise]
    random_demands = [network.demands.copy()]
    random_remaining_action_nodes = candidates.copy()
    control_rng = np.random.default_rng(np.random.SeedSequence([int(seed), 3]))
    weights = np.full((1, len(sensors)), 1.0 / noise_std_m**2)
    fit = solve_single_leak_multistate_nonlinear(
        solver,
        np.asarray(observed_states),
        sensors,
        np.asarray(demand_states),
        candidate_nodes=candidates,
        magnitude_bounds=POPULATION_SCALED_NONLINEAR_MAGNITUDE_BOUNDS,
        weights=weights,
    )
    ranking = sorted(fit["candidate_results"], key=lambda row: (row["objective"], row["node"]))
    repeat_ranking = ranking
    remaining_action_nodes = candidates.copy()
    steps = []

    def rank_summary(rows):
        rank = 1 + next(index for index, row in enumerate(rows) if row["node"] == true_node)
        return {
            "top_node": rows[0]["node"],
            "top_magnitude_lps": rows[0]["magnitude"] * 1000.0,
            "true_node_rank": rank,
            "exact": rank == 1,
            "top_three": rank <= 3,
        }

    initial_summary = rank_summary(ranking)
    final_active_summary = initial_summary
    final_repeat_summary = initial_summary
    final_random_summary = initial_summary
    for step_index in range(1, max_actions + 1):
        shortlist = ranking[:shortlist_size]
        hypotheses = [(row["node"], row["magnitude"]) for row in shortlist]
        selector = (
            select_active_binary_withdrawal_grid
            if strategy == "binary"
            else select_active_greedy_withdrawal_grid
        )
        design = selector(
            solver,
            network.demands,
            hypotheses,
            sensors,
            remaining_action_nodes,
            withdrawal_grid_lps=withdrawal_grid_lps,
            noise_std_m=noise_std_m,
        )
        action_node = design["selected_action_node"]
        action_flow = design["selected_withdrawal_lps"]
        remaining_action_nodes.remove(action_node)

        random_pairs = [
            (node, float(flow))
            for node in random_remaining_action_nodes
            for flow in withdrawal_grid_lps
        ]
        random_choice = None
        for pair_index in control_rng.permutation(len(random_pairs)):
            candidate_node, candidate_flow = random_pairs[int(pair_index)]
            candidate_demands = withdrawal_demands(
                network.demands,
                candidate_node,
                candidate_flow / 1000.0,
                solver.source_index,
            )
            if _predict_changed_state(solver, candidate_demands, hypotheses, baseline["heads"]) is not None:
                random_choice = candidate_node, candidate_flow
                break
        if random_choice is None:
            raise RuntimeError("No feasible random withdrawal control remains")
        random_action_node, random_action_flow = random_choice
        random_remaining_action_nodes.remove(random_action_node)
        inference_active_demands = withdrawal_demands(
            network.demands,
            action_node,
            action_flow / 1000.0,
            solver.source_index,
        )
        active_truth = _solve_truth_withdrawal_continuation(
            solver,
            actual_demands,
            leaks,
            action_node,
            action_flow,
            normal_truth["heads"],
        )
        follow_up_noise = rng.normal(0.0, noise_std_m, len(sensors))
        repeat_observed.append(normal_truth_heads + follow_up_noise)
        repeat_demands.append(network.demands.copy())
        state_weights = np.full((len(repeat_observed), len(sensors)), 1.0 / noise_std_m**2)
        repeat_fit = solve_single_leak_multistate_nonlinear(
            solver,
            np.asarray(repeat_observed),
            sensors,
            np.asarray(repeat_demands),
            candidate_nodes=candidates,
            magnitude_bounds=POPULATION_SCALED_NONLINEAR_MAGNITUDE_BOUNDS,
            weights=state_weights,
        )
        repeat_ranking = sorted(
            repeat_fit["candidate_results"],
            key=lambda row: (row["objective"], row["node"]),
        )
        final_repeat_summary = rank_summary(repeat_ranking)

        inference_random_demands = withdrawal_demands(
            network.demands,
            random_action_node,
            random_action_flow / 1000.0,
            solver.source_index,
        )
        random_truth = _solve_truth_withdrawal_continuation(
            solver,
            actual_demands,
            leaks,
            random_action_node,
            random_action_flow,
            normal_truth["heads"],
        )
        if random_truth is None:
            final_random_summary = {
                "status": "random_hydraulic_state_infeasible",
                "top_node": None,
                "top_magnitude_lps": None,
                "true_node_rank": None,
                "exact": False,
                "top_three": False,
            }
        else:
            random_observed.append(random_truth["heads"][sensors] + follow_up_noise)
            random_demands.append(inference_random_demands)
            random_fit = solve_single_leak_multistate_nonlinear(
                solver,
                np.asarray(random_observed),
                sensors,
                np.asarray(random_demands),
                candidate_nodes=candidates,
                magnitude_bounds=POPULATION_SCALED_NONLINEAR_MAGNITUDE_BOUNDS,
                weights=np.full((len(random_observed), len(sensors)), 1.0 / noise_std_m**2),
            )
            random_ranking = sorted(
                random_fit["candidate_results"],
                key=lambda row: (row["objective"], row["node"]),
            )
            final_random_summary = rank_summary(random_ranking)
        if active_truth is None:
            final_active_summary = {
                "status": "selected_hydraulic_state_infeasible",
                "top_node": None,
                "top_magnitude_lps": None,
                "true_node_rank": None,
                "exact": False,
                "top_three": False,
            }
            steps.append(
                {
                    "step": step_index,
                    "design": design,
                    "active": final_active_summary,
                    "paired_repeat": final_repeat_summary,
                    "random_design": {
                        "selected_action_node": random_action_node,
                        "selected_withdrawal_lps": random_action_flow,
                        "truth_used_by_design": False,
                    },
                    "random_action": final_random_summary,
                }
            )
            break
        observed_states.append(active_truth["heads"][sensors] + follow_up_noise)
        demand_states.append(inference_active_demands)
        fit = solve_single_leak_multistate_nonlinear(
            solver,
            np.asarray(observed_states),
            sensors,
            np.asarray(demand_states),
            candidate_nodes=candidates,
            magnitude_bounds=POPULATION_SCALED_NONLINEAR_MAGNITUDE_BOUNDS,
            weights=state_weights,
        )
        ranking = sorted(fit["candidate_results"], key=lambda row: (row["objective"], row["node"]))
        final_active_summary = rank_summary(ranking)
        steps.append(
            {
                "step": step_index,
                "design": design,
                "active": final_active_summary,
                "paired_repeat": final_repeat_summary,
                "random_design": {
                    "selected_action_node": random_action_node,
                    "selected_withdrawal_lps": random_action_flow,
                    "truth_used_by_design": False,
                },
                "random_action": final_random_summary,
            }
        )
    return {
        "conditions": {
            "demand_case": DEMAND_CASE_POPULATION_SCALED,
            "leak_lps_known_to_simulator_only": float(leak_lps),
            "magnitude_known_to_locator": False,
            "fixed_noise_std_m": float(noise_std_m),
            "withdrawal_grid_lps": [float(flow) for flow in withdrawal_grid_lps],
            "shortlist_size": int(shortlist_size),
            "max_actions": int(max_actions),
            "strategy": strategy,
            "demand_error_std_fraction": float(demand_error_std_fraction),
            "passive_comparator_included": False,
            "random_withdrawal_control_included": True,
        },
        "synthetic_truth": {"node": int(true_node), "seed": int(seed)},
        "initial": initial_summary,
        "steps": steps,
        "completed_active_actions": sum(step["active"].get("status") is None for step in steps),
        "final_active": final_active_summary,
        "final_paired_repeat": final_repeat_summary,
        "final_random_action": final_random_summary,
    }


def run_active_binary_search(
    *,
    true_node=10,
    leak_lps=DEFAULT_LEAK_LPS,
    noise_std_m=DEFAULT_NOISE_STD_M,
    withdrawal_lps=0.1,
    shortlist_size=10,
    demand_error_std_fraction=0.0,
    seed=7,
):
    """Run one hidden-truth, unknown-magnitude active localisation test."""
    network = build_titahi_bay_network(demand_case=DEMAND_CASE_POPULATION_SCALED)
    solver = HydraulicSolver(network, tolerance=1e-3)
    candidates = list(range(1, network.num_nodes))
    sensors = list(SENSOR_NODES)
    if true_node not in candidates:
        raise ValueError("true_node must be a valid non-source node")
    if not np.isfinite(leak_lps) or leak_lps <= 0.0:
        raise ValueError("leak_lps must be finite and positive")
    if not isinstance(shortlist_size, (int, np.integer)) or not 2 <= shortlist_size <= len(candidates):
        raise ValueError("shortlist_size must be between 2 and the candidate count")
    if not isinstance(seed, (int, np.integer)) or seed < 0:
        raise ValueError("seed must be a non-negative integer")
    if not np.isfinite(demand_error_std_fraction) or demand_error_std_fraction < 0.0:
        raise ValueError("demand_error_std_fraction must be finite and non-negative")

    baseline = solver.solve(network.demands)
    demand_rng = np.random.default_rng(np.random.SeedSequence([int(seed), 1]))
    actual_demands = _perturb_demands_fixed_total(
        network.demands,
        demand_rng,
        demand_error_std_fraction,
    )
    leaks = np.zeros(network.num_nodes)
    leaks[true_node] = leak_lps / 1000.0
    truth_normal = solver.solve(actual_demands, leaks=leaks, initial_heads=baseline["heads"])
    if not truth_normal.get("converged", False):
        raise RuntimeError("Truth hydraulic solve did not converge")
    rng = np.random.default_rng(np.random.SeedSequence([int(seed), 2]))
    observed_normal = truth_normal["heads"][sensors] + rng.normal(0.0, noise_std_m, len(sensors))
    weights = np.full(len(sensors), 1.0 / noise_std_m**2)
    initial = solve_single_leak_nonlinear(
        solver,
        observed_normal,
        sensors,
        candidate_nodes=candidates,
        magnitude_bounds=POPULATION_SCALED_NONLINEAR_MAGNITUDE_BOUNDS,
        weights=weights,
    )
    initial_ranking = sorted(initial["candidate_results"], key=lambda row: (row["objective"], row["node"]))
    shortlist = initial_ranking[:shortlist_size]
    hypotheses = [(row["node"], row["magnitude"]) for row in shortlist]
    design = select_active_binary_withdrawal(
        solver,
        network.demands,
        hypotheses,
        sensors,
        candidates,
        withdrawal_lps=withdrawal_lps,
        noise_std_m=noise_std_m,
    )
    action_node = design["selected_action_node"]
    inference_active_demands = (
        network.demands
        if action_node is None
        else withdrawal_demands(network.demands, action_node, withdrawal_lps / 1000.0, solver.source_index)
    )
    truth_active = (
        truth_normal
        if action_node is None
        else _solve_truth_withdrawal_continuation(
            solver,
            actual_demands,
            leaks,
            action_node,
            withdrawal_lps,
            truth_normal["heads"],
        )
    )
    if truth_active is None:
        raise RuntimeError("Active truth hydraulic solve did not converge")
    follow_up_noise = rng.normal(0.0, noise_std_m, len(sensors))
    observed_active = truth_active["heads"][sensors] + follow_up_noise
    observed_repeat = truth_normal["heads"][sensors] + follow_up_noise
    final = solve_single_leak_multistate_nonlinear(
        solver,
        np.vstack((observed_normal, observed_active)),
        sensors,
        np.vstack((network.demands, inference_active_demands)),
        candidate_nodes=candidates,
        magnitude_bounds=POPULATION_SCALED_NONLINEAR_MAGNITUDE_BOUNDS,
        weights=np.full((2, len(sensors)), 1.0 / noise_std_m**2),
    )
    final_ranking = sorted(final["candidate_results"], key=lambda row: (row["objective"], row["node"]))
    repeat = solve_single_leak_multistate_nonlinear(
        solver,
        np.vstack((observed_normal, observed_repeat)),
        sensors,
        np.vstack((network.demands, network.demands)),
        candidate_nodes=candidates,
        magnitude_bounds=POPULATION_SCALED_NONLINEAR_MAGNITUDE_BOUNDS,
        weights=np.full((2, len(sensors)), 1.0 / noise_std_m**2),
    )
    repeat_ranking = sorted(repeat["candidate_results"], key=lambda row: (row["objective"], row["node"]))

    def summary(ranking):
        return {
            "top_five": [
                {
                    "node": row["node"],
                    "magnitude_lps": row["magnitude"] * 1000.0,
                    "cost": row["objective"],
                }
                for row in ranking[:5]
            ],
            "true_node_rank": 1 + next(index for index, row in enumerate(ranking) if row["node"] == true_node),
            "exact": ranking[0]["node"] == true_node,
        }

    return {
        "conditions": {
            "demand_case": DEMAND_CASE_POPULATION_SCALED,
            "fixed_noise_std_m": float(noise_std_m),
            "withdrawal_lps": float(withdrawal_lps),
            "shortlist_size": int(shortlist_size),
            "demand_error_std_fraction": float(demand_error_std_fraction),
            "magnitude_known_to_locator": False,
            "truth_used_only_for_simulation_and_scoring": True,
            "fresh_same_variance_noise_after_action": True,
            "passive_comparator_included": False,
        },
        "synthetic_truth": {"node": int(true_node), "leak_lps": float(leak_lps), "seed": int(seed)},
        "initial": summary(initial_ranking),
        "design": design,
        "after_active_test": summary(final_ranking),
        "repeat_without_intervention": summary(repeat_ranking),
        "interpretation_limits": [
            "The binary split is an exhaustive balanced-partition heuristic over the current shortlist.",
            "A controlled withdrawal is simulated as a known fixed demand, not a field operation or transient.",
            "Relative-head hydraulics cannot verify operational pressure limits.",
        ],
    }


def run_active_binary_sweep(*, replicates_per_node=1, nodes=None, seed=7, include_trials=False, **test_options):
    """Run paired active/repeat tests across hidden truth nodes."""
    candidates = list(range(1, 45))
    truth_nodes = candidates if nodes is None else [int(node) for node in nodes]
    if not truth_nodes or any(node not in candidates for node in truth_nodes):
        raise ValueError("nodes must contain valid non-source node indices")
    if not isinstance(replicates_per_node, (int, np.integer)) or replicates_per_node < 1:
        raise ValueError("replicates_per_node must be a positive integer")
    if not isinstance(seed, (int, np.integer)) or seed < 0:
        raise ValueError("seed must be a non-negative integer")

    trials = []
    trial_seed = int(seed)
    for true_node in truth_nodes:
        for replicate in range(int(replicates_per_node)):
            result = run_active_binary_search(true_node=true_node, seed=trial_seed, **test_options)
            trial_seed += 1
            trials.append(
                {
                    "true_node": true_node,
                    "replicate": replicate,
                    "initial_rank": result["initial"]["true_node_rank"],
                    "repeat_rank": result["repeat_without_intervention"]["true_node_rank"],
                    "active_rank": result["after_active_test"]["true_node_rank"],
                    "selected_action_node": result["design"]["selected_action_node"],
                    "separation_gain_noise_units": result["design"]["separation_gain_noise_units"],
                    "feasible_action_count": result["design"]["feasible_action_count"],
                }
            )

    def method_summary(rank_key):
        ranks = [row[rank_key] for row in trials]
        return {
            "exact_pct": _percentage([rank == 1 for rank in ranks]),
            "top_three_pct": _percentage([rank <= 3 for rank in ranks]),
            "mean_true_node_rank": float(np.mean(ranks)),
        }

    gains = [row["separation_gain_noise_units"] for row in trials]
    result = {
        "conditions": {
            "truth_nodes": len(truth_nodes),
            "replicates_per_node": int(replicates_per_node),
            "total_trials": len(trials),
            "passive_comparator_included": False,
            "active_and_repeat_use_paired_follow_up_noise": True,
            "magnitude_known_to_locator": False,
            **test_options,
        },
        "initial": method_summary("initial_rank"),
        "repeat_without_intervention": method_summary("repeat_rank"),
        "active_binary_withdrawal": method_summary("active_rank"),
        "paired_active_vs_repeat": {
            "active_better_rank_pct": _percentage(
                [row["active_rank"] < row["repeat_rank"] for row in trials]
            ),
            "same_rank_pct": _percentage([row["active_rank"] == row["repeat_rank"] for row in trials]),
            "active_worse_rank_pct": _percentage(
                [row["active_rank"] > row["repeat_rank"] for row in trials]
            ),
            "mean_separation_gain_noise_units": float(np.mean(gains)),
            "maximum_separation_gain_noise_units": float(np.max(gains)),
            "actions_reaching_one_sigma_gain_pct": _percentage([gain >= 1.0 for gain in gains]),
        },
    }
    if include_trials:
        result["trials"] = trials
    return result


def _percentage(values):
    return float(100.0 * np.mean(values))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--true-node", type=int, default=10)
    parser.add_argument("--leak-lps", type=float, default=DEFAULT_LEAK_LPS)
    parser.add_argument("--noise-std-m", type=float, default=DEFAULT_NOISE_STD_M)
    parser.add_argument("--withdrawal-lps", type=float, default=0.1)
    parser.add_argument("--shortlist-size", type=int, default=10)
    parser.add_argument("--seed", type=int, default=7)
    parser.add_argument("--all-nodes", action="store_true")
    parser.add_argument("--replicates-per-node", type=int, default=1)
    parser.add_argument("--summary-only", action="store_true")
    args = vars(parser.parse_args())
    try:
        all_nodes = args.pop("all_nodes")
        replicates = args.pop("replicates_per_node")
        summary_only = args.pop("summary_only")
        if all_nodes:
            args.pop("true_node")
            result = run_active_binary_sweep(
                replicates_per_node=replicates,
                include_trials=not summary_only,
                **args,
            )
        else:
            result = run_active_binary_search(**args)
    except ValueError as exc:
        parser.error(str(exc))
    print(json.dumps(result, indent=2, sort_keys=True, allow_nan=False))
