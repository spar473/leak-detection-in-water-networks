"""Direct single-leak inversion using the nonlinear hydraulic model."""

from __future__ import annotations

import numpy as np
from scipy.optimize import minimize_scalar


def solve_single_leak_nonlinear(
    solver,
    observed_heads,
    sensor_nodes,
    *,
    demands=None,
    candidate_nodes=None,
    magnitude_bounds=(0.0, 0.01),
    baseline_leaks=None,
    weights=None,
    xatol=1e-8,
    maxiter=100,
):
    """Locate one leak by fitting its magnitude at every candidate node.

    The full hydraulic model is solved at every objective evaluation.  The
    returned estimate is globally exhaustive over nodes and bounded-optimal in
    the one-dimensional leak magnitude at each node.
    """
    network = solver.network
    num_nodes = network.num_nodes
    demands = np.asarray(network.demands if demands is None else demands, dtype=float)
    observed_heads = np.asarray(observed_heads, dtype=float)
    sensor_nodes = [int(node) for node in sensor_nodes]
    candidate_nodes = (
        [int(node) for node in solver.unknown_indices]
        if candidate_nodes is None
        else [int(node) for node in candidate_nodes]
    )
    baseline_leaks = (
        np.zeros(num_nodes, dtype=float) if baseline_leaks is None else np.asarray(baseline_leaks, dtype=float)
    )
    weights = np.ones(len(sensor_nodes), dtype=float) if weights is None else np.asarray(weights, dtype=float)

    if demands.shape != (num_nodes,) or baseline_leaks.shape != (num_nodes,):
        raise ValueError(f"demands and baseline_leaks must have shape ({num_nodes},)")
    if observed_heads.shape != (len(sensor_nodes),) or weights.shape != observed_heads.shape:
        raise ValueError("observed_heads and weights must match sensor_nodes")
    if not candidate_nodes or any(node < 0 or node >= num_nodes for node in candidate_nodes):
        raise ValueError("candidate_nodes must contain valid node indices")
    if any(node == solver.source_index for node in candidate_nodes):
        raise ValueError("the fixed source node cannot be a leak candidate")
    if not np.all(np.isfinite(observed_heads)) or not np.all(weights > 0.0):
        raise ValueError("observed_heads must be finite and weights must be positive")

    lower, upper = (float(value) for value in magnitude_bounds)
    if lower < 0.0 or upper <= lower:
        raise ValueError("magnitude_bounds must satisfy 0 <= lower < upper")

    operating_solution = solver.solve(demands, leaks=baseline_leaks)
    if not operating_solution.get("converged", False):
        raise RuntimeError("Baseline hydraulic solve did not converge for nonlinear inversion")
    initial_heads = operating_solution["heads"]

    candidate_results = []
    for node in candidate_nodes:
        cache = {}

        def evaluate(magnitude):
            magnitude = float(magnitude)
            key = float(np.round(magnitude, 15))
            if key in cache:
                return cache[key]
            leaks = baseline_leaks.copy()
            leaks[node] += magnitude
            solution = solver.solve(demands, leaks=leaks, initial_heads=initial_heads)
            if not solution.get("converged", False):
                result = (float("inf"), None)
            else:
                residual = solution["heads"][sensor_nodes] - observed_heads
                result = (float(np.dot(weights * residual, residual)), solution)
            cache[key] = result
            return result

        optimum = minimize_scalar(
            lambda magnitude: evaluate(magnitude)[0],
            bounds=(lower, upper),
            method="bounded",
            options={"xatol": float(xatol), "maxiter": int(maxiter)},
        )
        trial_magnitudes = [lower, float(optimum.x), upper]
        best_magnitude = min(trial_magnitudes, key=lambda value: evaluate(value)[0])
        objective, solution = evaluate(best_magnitude)
        candidate_results.append(
            {
                "node": int(node),
                "magnitude": float(best_magnitude),
                "objective": float(objective),
                "residual_l2": float(np.sqrt(objective)),
                "converged": bool(optimum.success and solution is not None),
                "optimizer_message": str(optimum.message),
                "forward_evaluations": int(len(cache)),
            }
        )

    finite_results = [result for result in candidate_results if np.isfinite(result["objective"])]
    if not finite_results:
        raise RuntimeError("No nonlinear leak candidate produced a converged hydraulic solution")
    best = min(finite_results, key=lambda result: result["objective"])
    leak_vector = np.zeros(num_nodes, dtype=float)
    leak_vector[best["node"]] = best["magnitude"]
    return {
        "leak_vector": leak_vector,
        "node": best["node"],
        "magnitude": best["magnitude"],
        "residual_l2": best["residual_l2"],
        "objective": best["objective"],
        "converged": best["converged"],
        "candidate_results": candidate_results,
        "magnitude_bounds": [lower, upper],
        "assumption": "exactly_one_unknown_leak",
    }


def solve_single_leak_multistate_nonlinear(
    solver,
    observed_heads_by_state,
    sensor_nodes,
    demands_by_state,
    *,
    candidate_nodes=None,
    magnitude_bounds=(0.0, 0.01),
    baseline_leaks=None,
    weights=None,
    xatol=1e-8,
    maxiter=100,
):
    """Fit one common leak node and magnitude across hydraulic states."""
    network = solver.network
    num_nodes = network.num_nodes
    sensor_nodes = [int(node) for node in sensor_nodes]
    observed = np.asarray(observed_heads_by_state, dtype=float)
    demands = np.asarray(demands_by_state, dtype=float)
    candidate_nodes = (
        [int(node) for node in solver.unknown_indices]
        if candidate_nodes is None
        else [int(node) for node in candidate_nodes]
    )
    baseline_leaks = (
        np.zeros(num_nodes, dtype=float) if baseline_leaks is None else np.asarray(baseline_leaks, dtype=float)
    )
    if observed.ndim != 2 or observed.shape[1] != len(sensor_nodes):
        raise ValueError("observed_heads_by_state must have shape (states, sensors)")
    if demands.shape != (observed.shape[0], num_nodes):
        raise ValueError("demands_by_state must have shape (states, nodes)")
    if baseline_leaks.shape != (num_nodes,):
        raise ValueError(f"baseline_leaks must have shape ({num_nodes},)")
    if not candidate_nodes or any(node < 0 or node >= num_nodes for node in candidate_nodes):
        raise ValueError("candidate_nodes must contain valid node indices")
    if any(node == solver.source_index for node in candidate_nodes):
        raise ValueError("the fixed source node cannot be a leak candidate")
    if not np.all(np.isfinite(observed)):
        raise ValueError("observed heads must be finite")
    weights = np.ones_like(observed) if weights is None else np.broadcast_to(np.asarray(weights, dtype=float), observed.shape)
    if not np.all(np.isfinite(weights)) or np.any(weights <= 0.0):
        raise ValueError("weights must be finite and positive")
    lower, upper = (float(value) for value in magnitude_bounds)
    if lower < 0.0 or upper <= lower:
        raise ValueError("magnitude_bounds must satisfy 0 <= lower < upper")

    operating_solutions = []
    previous_heads = None
    for state_demands in demands:
        solution = solver.solve(state_demands, leaks=baseline_leaks, initial_heads=previous_heads)
        operating_solutions.append(solution)
        if solution.get("converged", False):
            previous_heads = solution["heads"]
    if not all(solution.get("converged", False) for solution in operating_solutions):
        raise RuntimeError("A baseline hydraulic state did not converge for nonlinear inversion")

    candidate_results = []
    for node in candidate_nodes:
        cache = {}

        def evaluate(magnitude):
            magnitude = float(magnitude)
            key = float(np.round(magnitude, 15))
            if key in cache:
                return cache[key]
            leaks = baseline_leaks.copy()
            leaks[node] += magnitude
            objective = 0.0
            converged = True
            for state_index, state_demands in enumerate(demands):
                solution = solver.solve(
                    state_demands,
                    leaks=leaks,
                    initial_heads=operating_solutions[state_index]["heads"],
                )
                if not solution.get("converged", False):
                    converged = False
                    objective = float("inf")
                    break
                residual = solution["heads"][sensor_nodes] - observed[state_index]
                objective += float(np.dot(weights[state_index] * residual, residual))
            result = (objective, converged)
            cache[key] = result
            return result

        optimum = minimize_scalar(
            lambda magnitude: evaluate(magnitude)[0],
            bounds=(lower, upper),
            method="bounded",
            options={"xatol": float(xatol), "maxiter": int(maxiter)},
        )
        best_magnitude = min((lower, float(optimum.x), upper), key=lambda value: evaluate(value)[0])
        objective, converged = evaluate(best_magnitude)
        candidate_results.append(
            {
                "node": int(node),
                "magnitude": float(best_magnitude),
                "objective": float(objective),
                "residual_l2": float(np.sqrt(objective)),
                "converged": bool(optimum.success and converged),
                "optimizer_message": str(optimum.message),
                "forward_evaluations": int(len(cache) * observed.shape[0]),
            }
        )

    finite_results = [row for row in candidate_results if np.isfinite(row["objective"])]
    if not finite_results:
        raise RuntimeError("No multistate leak candidate produced converged hydraulic solutions")
    best = min(finite_results, key=lambda row: (row["objective"], row["node"]))
    leak_vector = np.zeros(num_nodes, dtype=float)
    leak_vector[best["node"]] = best["magnitude"]
    return {
        "leak_vector": leak_vector,
        "node": best["node"],
        "magnitude": best["magnitude"],
        "residual_l2": best["residual_l2"],
        "objective": best["objective"],
        "converged": best["converged"],
        "candidate_results": candidate_results,
        "magnitude_bounds": [lower, upper],
        "hydraulic_states": int(observed.shape[0]),
        "assumption": "one_common_unknown_leak_across_states",
    }


def bootstrap_single_leak_uncertainty(
    solver,
    observed_heads,
    sensor_nodes,
    *,
    measurement_std=0.0,
    model_error_samples=None,
    n_bootstrap=200,
    confidence=0.9,
    seed=0,
    **solve_options,
):
    """Bootstrap nonlinear location and magnitude under declared errors."""
    observed_heads = np.asarray(observed_heads, dtype=float)
    measurement_std = np.broadcast_to(np.asarray(measurement_std, dtype=float), observed_heads.shape)
    if np.any(measurement_std < 0.0):
        raise ValueError("measurement_std must be non-negative")
    if not 0.0 < confidence < 1.0 or int(n_bootstrap) < 2:
        raise ValueError("confidence must be in (0, 1) and n_bootstrap must be at least 2")

    if model_error_samples is None:
        model_error_samples = np.zeros((1, len(observed_heads)), dtype=float)
    model_error_samples = np.asarray(model_error_samples, dtype=float)
    if model_error_samples.ndim != 2 or model_error_samples.shape[1] != len(observed_heads):
        raise ValueError("model_error_samples must have shape (num_samples, num_sensors)")

    rng = np.random.RandomState(seed)
    nodes = []
    magnitudes = []
    for _ in range(int(n_bootstrap)):
        measurement_error = rng.normal(0.0, measurement_std)
        model_error = model_error_samples[rng.randint(len(model_error_samples))]
        result = solve_single_leak_nonlinear(
            solver,
            observed_heads + measurement_error + model_error,
            sensor_nodes,
            **solve_options,
        )
        nodes.append(result["node"])
        magnitudes.append(result["magnitude"])

    alpha = 1.0 - confidence
    magnitude_interval = np.quantile(magnitudes, [alpha / 2.0, 1.0 - alpha / 2.0])
    unique_nodes, counts = np.unique(nodes, return_counts=True)
    ordering = sorted(zip(unique_nodes, counts, strict=True), key=lambda item: (-item[1], item[0]))
    target = confidence * len(nodes)
    cumulative = 0
    candidate_set = []
    for node, count in ordering:
        candidate_set.append(int(node))
        cumulative += int(count)
        if cumulative >= target:
            break

    return {
        "magnitude_interval": [float(value) for value in magnitude_interval],
        "candidate_set": candidate_set,
        "node_frequency": {int(node): float(count / len(nodes)) for node, count in ordering},
        "nodes": np.asarray(nodes, dtype=int),
        "magnitudes": np.asarray(magnitudes, dtype=float),
        "confidence": float(confidence),
        "n_bootstrap": int(n_bootstrap),
        "includes_measurement_error": bool(np.any(measurement_std > 0.0)),
        "includes_model_error": bool(np.any(model_error_samples != 0.0)),
        "coverage_calibrated": False,
    }
