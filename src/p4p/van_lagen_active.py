"""Synthetic Van Lagen-style inlet-pressure active leak isolation."""

from __future__ import annotations

import argparse
import json

import numpy as np
from scipy.optimize import brentq, minimize_scalar

from .active_binary_search import _best_balanced_partition
from .forward import HydraulicSolver
from .low_flow_passive import DEFAULT_LEAK_LPS, DEFAULT_NOISE_STD_M
from .titahi_bay import (
    DEMAND_CASE_POPULATION_SCALED,
    SENSOR_NODES,
    _perturb_demands_fixed_total,
    build_titahi_bay_network,
)

DEFAULT_SOURCE_HEAD_M = 50.0
DEFAULT_PRESSURE_ACTIONS_M = (45.0, 47.5, 52.5, 55.0)
DEFAULT_EMITTER_EXPONENT = 0.5
# The former 5e-5 ceiling only covered the old 0.005 L/s stress case.  This
# bound contains pressure-dependent leaks through the population-scale 1--3%
# comparison grid, including lower-pressure candidate nodes.
DEFAULT_COEFFICIENT_BOUNDS = (0.0, 5e-4)


def solve_single_emitter_multistate_nonlinear(
    solver,
    observed_heads_by_state,
    sensor_nodes,
    source_heads_m,
    *,
    candidate_nodes=None,
    coefficient_bounds=DEFAULT_COEFFICIENT_BOUNDS,
    leak_exponent=DEFAULT_EMITTER_EXPONENT,
    noise_std_m=DEFAULT_NOISE_STD_M,
):
    """Fit one common unknown emitter node and coefficient across pressures."""
    observed = np.asarray(observed_heads_by_state, dtype=float)
    sensor_nodes = [int(node) for node in sensor_nodes]
    source_heads = np.asarray(source_heads_m, dtype=float)
    candidates = (
        [int(node) for node in solver.unknown_indices]
        if candidate_nodes is None
        else [int(node) for node in candidate_nodes]
    )
    if observed.shape != (len(source_heads), len(sensor_nodes)):
        raise ValueError("observed_heads_by_state must match source heads and sensors")
    if not candidates or any(node not in solver.unknown_indices for node in candidates):
        raise ValueError("candidate_nodes must contain valid non-source nodes")
    if not np.all(np.isfinite(source_heads)) or np.any(source_heads <= 0.0):
        raise ValueError("source_heads_m must be finite and positive")
    if not np.isfinite(noise_std_m) or noise_std_m <= 0.0:
        raise ValueError("noise_std_m must be finite and positive")
    lower, upper = (float(value) for value in coefficient_bounds)
    if lower < 0.0 or upper <= lower:
        raise ValueError("coefficient_bounds must satisfy 0 <= lower < upper")

    relative = solver.solve(solver.network.demands)
    baselines = []
    for source_head in source_heads:
        baseline = solver.solve(
            solver.network.demands,
            source_head=source_head,
            initial_heads=relative["heads"] + source_head,
        )
        if not baseline.get("converged", False):
            raise RuntimeError(f"No-leak pressure state failed at source head {source_head}")
        baselines.append(baseline)

    rows = []
    for node in candidates:
        cache = {}

        def evaluate(coefficient):
            coefficient = float(coefficient)
            key = float(np.round(coefficient, 15))
            if key in cache:
                return cache[key]
            coefficients = np.zeros(solver.num_nodes)
            coefficients[node] = coefficient
            objective = 0.0
            flows = []
            for state_index, source_head in enumerate(source_heads):
                solution = solver.solve(
                    solver.network.demands,
                    source_head=source_head,
                    leak_coefficients=coefficients,
                    leak_exponent=leak_exponent,
                    initial_heads=baselines[state_index]["heads"],
                )
                if not solution.get("converged", False):
                    result = (float("inf"), [])
                    cache[key] = result
                    return result
                residual = solution["heads"][sensor_nodes] - observed[state_index]
                objective += float(np.sum((residual / noise_std_m) ** 2))
                flows.append(float(solution["pressure_dependent_leaks"][node]))
            result = (objective, flows)
            cache[key] = result
            return result

        optimum = minimize_scalar(
            lambda coefficient: evaluate(coefficient)[0],
            bounds=(lower, upper),
            method="bounded",
            options={"xatol": 1e-10, "maxiter": 100},
        )
        coefficient = min((lower, float(optimum.x), upper), key=lambda value: evaluate(value)[0])
        objective, flows = evaluate(coefficient)
        rows.append(
            {
                "node": int(node),
                "coefficient": float(coefficient),
                "objective": float(objective),
                "fitted_leak_lps_by_state": [flow * 1000.0 for flow in flows],
                "converged": bool(optimum.success and np.isfinite(objective)),
                "forward_evaluations": int(len(cache) * len(source_heads)),
            }
        )
    finite = [row for row in rows if np.isfinite(row["objective"])]
    if not finite:
        raise RuntimeError("No emitter candidate produced converged hydraulic states")
    ranking = sorted(finite, key=lambda row: (row["objective"], row["node"]))
    return {
        "node": ranking[0]["node"],
        "coefficient": ranking[0]["coefficient"],
        "candidate_results": rows,
        "source_heads_m": source_heads.tolist(),
        "magnitude_known_to_locator": False,
        "assumption": "one_common_pressure_dependent_emitter",
    }


def _emitter_predictions(solver, hypotheses, sensors, source_head_m, leak_exponent, relative_heads):
    baseline = solver.solve(
        solver.network.demands,
        source_head=source_head_m,
        initial_heads=relative_heads + source_head_m,
    )
    if not baseline.get("converged", False):
        return None
    predictions = []
    for node, coefficient in hypotheses:
        coefficients = np.zeros(solver.num_nodes)
        coefficients[node] = coefficient
        solution = solver.solve(
            solver.network.demands,
            source_head=source_head_m,
            leak_coefficients=coefficients,
            leak_exponent=leak_exponent,
            initial_heads=baseline["heads"],
        )
        if not solution.get("converged", False):
            return None
        predictions.append(solution["heads"][sensors])
    return np.asarray(predictions)


def select_pressure_action(
    solver,
    candidate_hypotheses,
    sensors,
    *,
    normal_source_head_m,
    action_source_heads_m,
    leak_exponent,
    noise_std_m,
):
    """Choose the inlet pressure with the strongest balanced shortlist split."""
    actions = [float(head) for head in action_source_heads_m]
    if not actions or any(not np.isfinite(head) or head <= 0.0 for head in actions):
        raise ValueError("action_source_heads_m must contain positive finite heads")
    relative = solver.solve(solver.network.demands)
    nodes = [node for node, _ in candidate_hypotheses]
    normal_predictions = _emitter_predictions(
        solver,
        candidate_hypotheses,
        sensors,
        normal_source_head_m,
        leak_exponent,
        relative["heads"],
    )
    repeat = _best_balanced_partition(normal_predictions, nodes, noise_std_m)
    rows = []
    infeasible = []
    for source_head in actions:
        predictions = _emitter_predictions(
            solver,
            candidate_hypotheses,
            sensors,
            source_head,
            leak_exponent,
            relative["heads"],
        )
        if predictions is None:
            infeasible.append(source_head)
            continue
        partition = _best_balanced_partition(predictions, nodes, noise_std_m)
        rows.append(
            {
                "source_head_m": source_head,
                **partition,
                "separation_gain_noise_units": (
                    partition["minimum_cross_group_separation_noise_units"]
                    - repeat["minimum_cross_group_separation_noise_units"]
                ),
            }
        )
    if not rows:
        raise RuntimeError("No pressure action produced converged candidate predictions")
    rows.sort(key=lambda row: (-row["separation_gain_noise_units"], row["source_head_m"]))
    return {
        "selected_source_head_m": rows[0]["source_head_m"],
        "separation_gain_noise_units": rows[0]["separation_gain_noise_units"],
        "selected_partition": rows[0],
        "repeat_partition": repeat,
        "all_actions": rows,
        "infeasible_source_heads_m": infeasible,
        "truth_used_by_design": False,
    }


def _calibrate_truth_coefficient(
    solver,
    true_node,
    target_leak_lps,
    source_head_m,
    leak_exponent,
    demands,
):
    relative = solver.solve(demands)
    baseline = solver.solve(
        demands,
        source_head=source_head_m,
        initial_heads=relative["heads"] + source_head_m,
    )
    target_m3_s = target_leak_lps / 1000.0

    def error(coefficient):
        coefficients = np.zeros(solver.num_nodes)
        coefficients[true_node] = coefficient
        solution = solver.solve(
            demands,
            source_head=source_head_m,
            leak_coefficients=coefficients,
            leak_exponent=leak_exponent,
            initial_heads=baseline["heads"],
        )
        return float(solution["pressure_dependent_leaks"][true_node] - target_m3_s)

    return float(brentq(error, 0.0, DEFAULT_COEFFICIENT_BOUNDS[1]))


def run_van_lagen_pressure_test(
    *,
    true_node=10,
    leak_lps=DEFAULT_LEAK_LPS,
    noise_std_m=DEFAULT_NOISE_STD_M,
    normal_source_head_m=DEFAULT_SOURCE_HEAD_M,
    action_source_heads_m=DEFAULT_PRESSURE_ACTIONS_M,
    shortlist_size=10,
    leak_exponent=DEFAULT_EMITTER_EXPONENT,
    demand_error_std_fraction=0.0,
    seed=7,
):
    """Run one blind synthetic inlet-pressure active localisation test."""
    network = build_titahi_bay_network(demand_case=DEMAND_CASE_POPULATION_SCALED)
    solver = HydraulicSolver(network, tolerance=1e-8)
    candidates = list(range(1, network.num_nodes))
    sensors = list(SENSOR_NODES)
    if true_node not in candidates:
        raise ValueError("true_node must be a valid non-source node")
    if not np.isfinite(leak_lps) or leak_lps <= 0.0:
        raise ValueError("leak_lps must be finite and positive")
    if not isinstance(shortlist_size, (int, np.integer)) or not 2 <= shortlist_size <= len(candidates):
        raise ValueError("shortlist_size must be between 2 and the candidate count")
    if not np.isfinite(demand_error_std_fraction) or demand_error_std_fraction < 0.0:
        raise ValueError("demand_error_std_fraction must be finite and non-negative")

    demand_rng = np.random.default_rng(np.random.SeedSequence([int(seed), 1]))
    actual_demands = _perturb_demands_fixed_total(
        network.demands,
        demand_rng,
        demand_error_std_fraction,
    )

    coefficient = _calibrate_truth_coefficient(
        solver,
        true_node,
        leak_lps,
        normal_source_head_m,
        leak_exponent,
        actual_demands,
    )
    truth_coefficients = np.zeros(network.num_nodes)
    truth_coefficients[true_node] = coefficient
    relative = solver.solve(actual_demands)
    normal_baseline = solver.solve(
        actual_demands,
        source_head=normal_source_head_m,
        initial_heads=relative["heads"] + normal_source_head_m,
    )
    normal_truth = solver.solve(
        actual_demands,
        source_head=normal_source_head_m,
        leak_coefficients=truth_coefficients,
        leak_exponent=leak_exponent,
        initial_heads=normal_baseline["heads"],
    )
    rng = np.random.default_rng(np.random.SeedSequence([int(seed), 2]))
    observed_normal = normal_truth["heads"][sensors] + rng.normal(0.0, noise_std_m, len(sensors))
    initial = solve_single_emitter_multistate_nonlinear(
        solver,
        observed_normal[None, :],
        sensors,
        [normal_source_head_m],
        candidate_nodes=candidates,
        leak_exponent=leak_exponent,
        noise_std_m=noise_std_m,
    )
    initial_ranking = sorted(initial["candidate_results"], key=lambda row: (row["objective"], row["node"]))
    hypotheses = [(row["node"], row["coefficient"]) for row in initial_ranking[:shortlist_size]]
    design = select_pressure_action(
        solver,
        hypotheses,
        sensors,
        normal_source_head_m=normal_source_head_m,
        action_source_heads_m=action_source_heads_m,
        leak_exponent=leak_exponent,
        noise_std_m=noise_std_m,
    )
    active_head = design["selected_source_head_m"]
    active_baseline = solver.solve(
        actual_demands,
        source_head=active_head,
        initial_heads=relative["heads"] + active_head,
    )
    active_truth = solver.solve(
        actual_demands,
        source_head=active_head,
        leak_coefficients=truth_coefficients,
        leak_exponent=leak_exponent,
        initial_heads=active_baseline["heads"],
    )
    follow_up_noise = rng.normal(0.0, noise_std_m, len(sensors))
    observed_active = active_truth["heads"][sensors] + follow_up_noise
    observed_repeat = normal_truth["heads"][sensors] + follow_up_noise
    active_fit = solve_single_emitter_multistate_nonlinear(
        solver,
        np.vstack((observed_normal, observed_active)),
        sensors,
        [normal_source_head_m, active_head],
        candidate_nodes=candidates,
        leak_exponent=leak_exponent,
        noise_std_m=noise_std_m,
    )
    repeat_fit = solve_single_emitter_multistate_nonlinear(
        solver,
        np.vstack((observed_normal, observed_repeat)),
        sensors,
        [normal_source_head_m, normal_source_head_m],
        candidate_nodes=candidates,
        leak_exponent=leak_exponent,
        noise_std_m=noise_std_m,
    )

    def summary(fit):
        ranking = sorted(fit["candidate_results"], key=lambda row: (row["objective"], row["node"]))
        rank = 1 + next(index for index, row in enumerate(ranking) if row["node"] == true_node)
        return {
            "top_node": ranking[0]["node"],
            "top_normal_leak_lps": ranking[0]["fitted_leak_lps_by_state"][0],
            "true_node_rank": rank,
            "exact": rank == 1,
            "top_three": rank <= 3,
        }

    return {
        "conditions": {
            "demand_case": DEMAND_CASE_POPULATION_SCALED,
            "normal_source_head_m": float(normal_source_head_m),
            "action_source_heads_m": [float(value) for value in action_source_heads_m],
            "leak_exponent": float(leak_exponent),
            "fixed_noise_std_m": float(noise_std_m),
            "magnitude_known_to_locator": False,
            "passive_comparator_included": False,
            "synthetic_zero_elevation_pressure_model": True,
            "demand_error_std_fraction": float(demand_error_std_fraction),
        },
        "synthetic_truth": {
            "node": int(true_node),
            "target_normal_leak_lps": float(leak_lps),
            "emitter_coefficient": coefficient,
            "normal_leak_lps": float(normal_truth["pressure_dependent_leaks"][true_node] * 1000.0),
            "active_leak_lps": float(active_truth["pressure_dependent_leaks"][true_node] * 1000.0),
            "seed": int(seed),
        },
        "initial": summary(initial),
        "design": design,
        "after_pressure_action": summary(active_fit),
        "repeat_without_pressure_action": summary(repeat_fit),
        "interpretation_limits": [
            "The 50 m source head and zero elevations are synthetic, not Titahi Bay pressure data.",
            "No PRV dynamics, service-pressure constraints, demand-pressure coupling, or transients are modelled.",
            "This tests the pressure-dependent isolation mechanism only; it is not a field-operable control plan.",
        ],
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--true-node", type=int, default=10)
    parser.add_argument("--leak-lps", type=float, default=DEFAULT_LEAK_LPS)
    parser.add_argument("--noise-std-m", type=float, default=DEFAULT_NOISE_STD_M)
    parser.add_argument("--normal-source-head-m", type=float, default=DEFAULT_SOURCE_HEAD_M)
    parser.add_argument("--shortlist-size", type=int, default=10)
    parser.add_argument("--seed", type=int, default=7)
    args = vars(parser.parse_args())
    try:
        result = run_van_lagen_pressure_test(**args)
    except ValueError as exc:
        parser.error(str(exc))
    print(json.dumps(result, indent=2, sort_keys=True, allow_nan=False))
