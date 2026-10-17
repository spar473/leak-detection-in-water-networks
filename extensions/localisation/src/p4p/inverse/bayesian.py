"""Finite-catalogue Bayesian localisation for one persistent leak."""

from __future__ import annotations

import numpy as np
from scipy.optimize import brentq
from scipy.special import logsumexp


def _log_prior(prior, size, name):
    if prior is None:
        values = np.full(size, 1.0 / size, dtype=float)
    else:
        values = np.asarray(prior, dtype=float)
        if values.shape != (size,):
            raise ValueError(f"{name} must have shape ({size},)")
        if not np.all(np.isfinite(values)) or np.any(values < 0.0) or not np.any(values > 0.0):
            raise ValueError(f"{name} must be finite, non-negative, and contain positive mass")
        values = values / np.sum(values)
    logged = np.full(size, -np.inf, dtype=float)
    positive = values > 0.0
    logged[positive] = np.log(values[positive])
    return values, logged


def solve_single_leak_multistate_bayesian(
    solver,
    observed_heads_by_state,
    sensor_nodes,
    demands_by_state,
    *,
    magnitude_grid,
    measurement_std,
    candidate_nodes=None,
    baseline_leaks=None,
    node_prior=None,
    magnitude_prior=None,
    credible_mass=0.9,
):
    """Rank leak nodes by marginal posterior probability.

    The likelihood assumes independent Gaussian measurement errors.  Leak
    magnitude is unknown and is marginalised over the supplied discrete grid.
    Priors are uniform unless explicitly supplied.  Demand and pipe parameters
    are treated as exact in this first implementation.
    """
    network = solver.network
    num_nodes = network.num_nodes
    sensors = [int(node) for node in sensor_nodes]
    observed = np.asarray(observed_heads_by_state, dtype=float)
    demands = np.asarray(demands_by_state, dtype=float)
    magnitudes = np.asarray(magnitude_grid, dtype=float)
    candidates = (
        [int(node) for node in solver.unknown_indices]
        if candidate_nodes is None
        else [int(node) for node in candidate_nodes]
    )
    baseline_leaks = (
        np.zeros(num_nodes, dtype=float)
        if baseline_leaks is None
        else np.asarray(baseline_leaks, dtype=float)
    )

    if observed.ndim != 2 or observed.shape[1] != len(sensors):
        raise ValueError("observed_heads_by_state must have shape (states, sensors)")
    if demands.shape != (observed.shape[0], num_nodes):
        raise ValueError("demands_by_state must have shape (states, nodes)")
    if baseline_leaks.shape != (num_nodes,):
        raise ValueError(f"baseline_leaks must have shape ({num_nodes},)")
    if not candidates or len(set(candidates)) != len(candidates):
        raise ValueError("candidate_nodes must contain unique non-source nodes")
    if any(node not in solver.unknown_indices for node in candidates):
        raise ValueError("candidate_nodes must contain valid non-source nodes")
    if magnitudes.ndim != 1 or not len(magnitudes):
        raise ValueError("magnitude_grid must be a non-empty one-dimensional sequence")
    if not np.all(np.isfinite(magnitudes)) or np.any(magnitudes < 0.0):
        raise ValueError("magnitude_grid must contain finite non-negative values")
    if len(np.unique(magnitudes)) != len(magnitudes):
        raise ValueError("magnitude_grid values must be unique")
    if not np.all(np.isfinite(observed)) or not np.all(np.isfinite(demands)):
        raise ValueError("observations and demands must be finite")
    if not 0.0 < credible_mass < 1.0:
        raise ValueError("credible_mass must be between zero and one")

    standard_deviation = np.broadcast_to(np.asarray(measurement_std, dtype=float), observed.shape)
    if not np.all(np.isfinite(standard_deviation)) or np.any(standard_deviation <= 0.0):
        raise ValueError("measurement_std must broadcast to the observations and be positive")
    node_prior_values, log_node_prior = _log_prior(node_prior, len(candidates), "node_prior")
    magnitude_prior_values, log_magnitude_prior = _log_prior(
        magnitude_prior,
        len(magnitudes),
        "magnitude_prior",
    )

    operating_solutions = []
    previous_heads = None
    for state_demands in demands:
        solution = solver.solve(
            state_demands,
            leaks=baseline_leaks,
            initial_heads=previous_heads,
        )
        if not solution.get("converged", False):
            raise RuntimeError("A baseline hydraulic state did not converge")
        operating_solutions.append(solution)
        previous_heads = solution["heads"]

    log_likelihood = np.full((len(candidates), len(magnitudes)), -np.inf, dtype=float)
    converged = np.zeros_like(log_likelihood, dtype=bool)
    forward_evaluations = 0
    for node_index, node in enumerate(candidates):
        for magnitude_index, magnitude in enumerate(magnitudes):
            leaks = baseline_leaks.copy()
            leaks[node] += magnitude
            objective = 0.0
            valid = True
            for state_index, state_demands in enumerate(demands):
                forward_evaluations += 1
                solution = solver.solve(
                    state_demands,
                    leaks=leaks,
                    initial_heads=operating_solutions[state_index]["heads"],
                )
                if not solution.get("converged", False):
                    valid = False
                    break
                residual = solution["heads"][sensors] - observed[state_index]
                objective += float(np.sum((residual / standard_deviation[state_index]) ** 2))
            if valid:
                log_likelihood[node_index, magnitude_index] = -0.5 * objective
                converged[node_index, magnitude_index] = True

    log_marginal_by_node = logsumexp(log_likelihood + log_magnitude_prior[None, :], axis=1)
    log_node_posterior = log_node_prior + log_marginal_by_node
    log_evidence = float(logsumexp(log_node_posterior))
    if not np.isfinite(log_evidence):
        raise RuntimeError("No Bayesian leak hypothesis produced a converged hydraulic solution")
    node_posterior = np.exp(log_node_posterior - log_evidence)

    log_joint = (
        log_likelihood
        + log_node_prior[:, None]
        + log_magnitude_prior[None, :]
        - log_evidence
    )
    joint_posterior = np.exp(log_joint)
    magnitude_posterior = np.sum(joint_posterior, axis=0)

    rows = []
    for node_index, node in enumerate(candidates):
        conditional_log = log_likelihood[node_index] + log_magnitude_prior
        conditional_normalizer = float(logsumexp(conditional_log))
        if np.isfinite(conditional_normalizer):
            conditional = np.exp(conditional_log - conditional_normalizer)
            map_index = int(np.argmax(conditional))
            posterior_mean = float(np.dot(conditional, magnitudes))
            map_magnitude = float(magnitudes[map_index])
        else:
            posterior_mean = None
            map_magnitude = None
        rows.append(
            {
                "node": int(node),
                "posterior_probability": float(node_posterior[node_index]),
                "log_marginal_likelihood": float(log_marginal_by_node[node_index]),
                "posterior_mean_magnitude": posterior_mean,
                "map_magnitude": map_magnitude,
                "converged_grid_points": int(np.sum(converged[node_index])),
            }
        )
    ranking = sorted(rows, key=lambda row: (-row["posterior_probability"], row["node"]))
    cumulative = 0.0
    credible_nodes = []
    for row in ranking:
        credible_nodes.append(row["node"])
        cumulative += row["posterior_probability"]
        if cumulative >= credible_mass:
            break

    positive_probabilities = node_posterior[node_posterior > 0.0]
    return {
        "node": ranking[0]["node"],
        "posterior_probability": ranking[0]["posterior_probability"],
        "posterior_mean_magnitude": ranking[0]["posterior_mean_magnitude"],
        "map_magnitude": ranking[0]["map_magnitude"],
        "candidate_results": rows,
        "credible_nodes": credible_nodes,
        "credible_mass": float(credible_mass),
        "posterior_entropy_nats": float(-np.sum(positive_probabilities * np.log(positive_probabilities))),
        "magnitude_grid": magnitudes.tolist(),
        "magnitude_posterior": magnitude_posterior.tolist(),
        "node_prior": node_prior_values.tolist(),
        "magnitude_prior": magnitude_prior_values.tolist(),
        "log_evidence_up_to_gaussian_constant": log_evidence,
        "hydraulic_states": int(observed.shape[0]),
        "forward_evaluations": int(forward_evaluations),
        "assumptions": [
            "exactly_one_persistent_leak",
            "independent_gaussian_measurement_error",
            "exact_demands_and_pipe_parameters",
            "discrete_leak_magnitude_prior",
        ],
    }


def solve_single_emitter_multistate_bayesian(
    solver,
    observed_heads_by_state,
    sensor_nodes_by_state,
    demands_by_state,
    source_heads_m,
    *,
    normal_leak_flow_grid,
    measurement_std,
    coefficient_grid=None,
    candidate_nodes=None,
    leak_exponent=0.5,
    node_prior=None,
    flow_prior=None,
    credible_mass=0.9,
):
    """Bayesian node ranking for one pressure-dependent emitter.

    The discrete nuisance parameter is normal-state leak flow.  For each node,
    its flow grid is converted to hydraulically calibrated emitter coefficients
    at the first state.  A precomputed grid can be supplied when several
    follow-up methods share the same normal state.
    """
    network = solver.network
    num_nodes = network.num_nodes
    observations = [np.asarray(values, dtype=float) for values in observed_heads_by_state]
    sensors_by_state = [[int(node) for node in nodes] for nodes in sensor_nodes_by_state]
    demands = np.asarray(demands_by_state, dtype=float)
    source_heads = np.asarray(source_heads_m, dtype=float)
    flow_grid = np.asarray(normal_leak_flow_grid, dtype=float)
    candidates = (
        [int(node) for node in solver.unknown_indices]
        if candidate_nodes is None
        else [int(node) for node in candidate_nodes]
    )
    state_count = len(observations)

    if not state_count or len(sensors_by_state) != state_count:
        raise ValueError("observations and sensor_nodes_by_state must contain the same states")
    if demands.shape != (state_count, num_nodes) or source_heads.shape != (state_count,):
        raise ValueError("demands and source_heads_m must match the hydraulic states")
    if any(values.shape != (len(nodes),) for values, nodes in zip(observations, sensors_by_state, strict=True)):
        raise ValueError("each observation vector must match its state sensor nodes")
    if not candidates or len(set(candidates)) != len(candidates):
        raise ValueError("candidate_nodes must contain unique non-source nodes")
    if any(node not in solver.unknown_indices for node in candidates):
        raise ValueError("candidate_nodes must contain valid non-source nodes")
    if flow_grid.ndim != 1 or not len(flow_grid):
        raise ValueError("normal_leak_flow_grid must be a non-empty one-dimensional sequence")
    if not np.all(np.isfinite(flow_grid)) or np.any(flow_grid <= 0.0):
        raise ValueError("normal_leak_flow_grid must contain positive finite values")
    if len(np.unique(flow_grid)) != len(flow_grid):
        raise ValueError("normal_leak_flow_grid values must be unique")
    if not np.all(np.isfinite(demands)) or not np.all(np.isfinite(source_heads)) or np.any(source_heads <= 0.0):
        raise ValueError("demands and source heads must be finite, with positive source heads")
    if any(not np.all(np.isfinite(values)) for values in observations):
        raise ValueError("observations must be finite")
    if not np.isfinite(measurement_std) or measurement_std <= 0.0:
        raise ValueError("measurement_std must be finite and positive")
    if not np.isfinite(leak_exponent) or leak_exponent <= 0.0:
        raise ValueError("leak_exponent must be finite and positive")
    if not 0.0 < credible_mass < 1.0:
        raise ValueError("credible_mass must be between zero and one")

    node_prior_values, log_node_prior = _log_prior(node_prior, len(candidates), "node_prior")
    flow_prior_values, log_flow_prior = _log_prior(flow_prior, len(flow_grid), "flow_prior")
    operating_solutions = []
    for state_demands, source_head in zip(demands, source_heads, strict=True):
        relative = solver.solve(state_demands)
        if not relative.get("converged", False):
            raise RuntimeError("A relative baseline hydraulic state did not converge")
        solution = solver.solve(
            state_demands,
            source_head=source_head,
            initial_heads=relative["heads"] + source_head,
        )
        if not solution.get("converged", False):
            raise RuntimeError("A pressurised baseline hydraulic state did not converge")
        operating_solutions.append(solution)

    if coefficient_grid is None:
        coefficient_grid = calibrate_emitter_coefficient_grid(
            solver,
            demands[0],
            source_heads[0],
            candidates,
            flow_grid,
            leak_exponent=leak_exponent,
        )
    else:
        coefficient_grid = np.asarray(coefficient_grid, dtype=float)
        if coefficient_grid.shape != (len(candidates), len(flow_grid)):
            raise ValueError("coefficient_grid must have shape (candidate nodes, flow grid)")
        if not np.all(np.isfinite(coefficient_grid)) or np.any(coefficient_grid <= 0.0):
            raise ValueError("coefficient_grid must contain positive finite values")
    log_likelihood = np.full((len(candidates), len(flow_grid)), -np.inf, dtype=float)
    converged = np.zeros_like(log_likelihood, dtype=bool)
    forward_evaluations = 0
    for node_index, node in enumerate(candidates):
        for flow_index, coefficient in enumerate(coefficient_grid[node_index]):
            coefficients = np.zeros(num_nodes, dtype=float)
            coefficients[node] = coefficient
            objective = 0.0
            valid = True
            for state_index, (state_demands, source_head) in enumerate(
                zip(demands, source_heads, strict=True)
            ):
                forward_evaluations += 1
                solution = solver.solve(
                    state_demands,
                    source_head=source_head,
                    leak_coefficients=coefficients,
                    leak_exponent=leak_exponent,
                    initial_heads=operating_solutions[state_index]["heads"],
                )
                if not solution.get("converged", False):
                    valid = False
                    break
                residual = solution["heads"][sensors_by_state[state_index]] - observations[state_index]
                objective += float(np.sum((residual / measurement_std) ** 2))
            if valid:
                log_likelihood[node_index, flow_index] = -0.5 * objective
                converged[node_index, flow_index] = True

    log_marginal_by_node = logsumexp(log_likelihood + log_flow_prior[None, :], axis=1)
    log_node_posterior = log_node_prior + log_marginal_by_node
    log_evidence = float(logsumexp(log_node_posterior))
    if not np.isfinite(log_evidence):
        raise RuntimeError("No Bayesian emitter hypothesis produced a converged hydraulic solution")
    node_posterior = np.exp(log_node_posterior - log_evidence)

    rows = []
    for node_index, node in enumerate(candidates):
        conditional_log = log_likelihood[node_index] + log_flow_prior
        conditional_normalizer = float(logsumexp(conditional_log))
        if np.isfinite(conditional_normalizer):
            conditional = np.exp(conditional_log - conditional_normalizer)
            map_index = int(np.argmax(conditional))
            posterior_mean_flow = float(np.dot(conditional, flow_grid))
            map_flow = float(flow_grid[map_index])
            posterior_mean_coefficient = float(np.dot(conditional, coefficient_grid[node_index]))
        else:
            posterior_mean_flow = None
            map_flow = None
            posterior_mean_coefficient = None
        rows.append(
            {
                "node": int(node),
                "posterior_probability": float(node_posterior[node_index]),
                "log_marginal_likelihood": float(log_marginal_by_node[node_index]),
                "posterior_mean_normal_flow": posterior_mean_flow,
                "map_normal_flow": map_flow,
                "posterior_mean_coefficient": posterior_mean_coefficient,
                "converged_grid_points": int(np.sum(converged[node_index])),
            }
        )
    ranking = sorted(rows, key=lambda row: (-row["posterior_probability"], row["node"]))
    cumulative = 0.0
    credible_nodes = []
    for row in ranking:
        credible_nodes.append(row["node"])
        cumulative += row["posterior_probability"]
        if cumulative >= credible_mass:
            break
    positive_probabilities = node_posterior[node_posterior > 0.0]
    return {
        "node": ranking[0]["node"],
        "posterior_probability": ranking[0]["posterior_probability"],
        "posterior_mean_normal_flow": ranking[0]["posterior_mean_normal_flow"],
        "candidate_results": rows,
        "credible_nodes": credible_nodes,
        "credible_mass": float(credible_mass),
        "posterior_entropy_nats": float(-np.sum(positive_probabilities * np.log(positive_probabilities))),
        "normal_leak_flow_grid": flow_grid.tolist(),
        "node_prior": node_prior_values.tolist(),
        "flow_prior": flow_prior_values.tolist(),
        "hydraulic_states": state_count,
        "forward_evaluations": int(forward_evaluations),
        "assumptions": [
            "exactly_one_persistent_pressure_dependent_emitter",
            "independent_gaussian_measurement_error",
            "exact_demands_and_pipe_parameters",
            "discrete_normal_leak_flow_prior",
        ],
    }


def calibrate_emitter_coefficient_grid(
    solver,
    demands,
    source_head_m,
    candidate_nodes,
    normal_leak_flow_grid,
    *,
    leak_exponent=0.5,
):
    """Calibrate each node's coefficient grid to exact reference-state flows."""
    demands = np.asarray(demands, dtype=float)
    candidates = [int(node) for node in candidate_nodes]
    flow_grid = np.asarray(normal_leak_flow_grid, dtype=float)
    if demands.shape != (solver.num_nodes,):
        raise ValueError(f"demands must have shape ({solver.num_nodes},)")
    if not candidates or any(node not in solver.unknown_indices for node in candidates):
        raise ValueError("candidate_nodes must contain valid non-source nodes")
    if flow_grid.ndim != 1 or not len(flow_grid) or np.any(flow_grid <= 0.0):
        raise ValueError("normal_leak_flow_grid must contain positive values")
    relative = solver.solve(demands)
    baseline = solver.solve(
        demands,
        source_head=source_head_m,
        initial_heads=relative["heads"] + source_head_m,
    )
    if not baseline.get("converged", False):
        raise RuntimeError("Reference no-leak state did not converge")

    result = np.zeros((len(candidates), len(flow_grid)), dtype=float)
    for node_index, node in enumerate(candidates):
        pressure_scale = float(max(baseline["heads"][node], 1e-12) ** leak_exponent)
        for flow_index, target_flow in enumerate(flow_grid):
            def flow_error(coefficient):
                solution = None
                for increments in (1, 4, 10):
                    heads = baseline["heads"]
                    usable = True
                    for fraction in np.linspace(1.0 / increments, 1.0, increments):
                        coefficients = np.zeros(solver.num_nodes)
                        coefficients[node] = coefficient * fraction
                        solution = solver.solve(
                            demands,
                            source_head=source_head_m,
                            leak_coefficients=coefficients,
                            leak_exponent=leak_exponent,
                            initial_heads=heads,
                        )
                        if not solution.get("converged", False):
                            usable = False
                            break
                        heads = solution["heads"]
                    if usable:
                        break
                if not usable or solution is None:
                    return np.nan
                return float(solution["pressure_dependent_leaks"][node] - target_flow)

            upper = float(2.0 * target_flow / pressure_scale)
            upper_error = flow_error(upper)
            for _ in range(12):
                if np.isfinite(upper_error) and upper_error >= 0.0:
                    break
                upper *= 2.0
                upper_error = flow_error(upper)
            else:
                raise RuntimeError(f"Could not bracket emitter coefficient at node {node}")
            result[node_index, flow_index] = brentq(
                flow_error,
                0.0,
                upper,
                xtol=1e-12,
                rtol=1e-10,
            )
    return result
