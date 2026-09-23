"""Classical candidate search for single-leak localisation.

The search routines receive measurements, a hydraulic model, and declared
noise/magnitude bounds.  Synthetic truth is deliberately absent from their
interfaces and is used only by the evaluation helper at the bottom of this
module.
"""

from __future__ import annotations

import argparse
import json

import numpy as np
from scipy.stats import chi2

from .forward import HydraulicSolver, SensitivityAnalyzer
from .inverse.nonlinear import solve_single_leak_nonlinear
from .low_flow_passive import DEFAULT_LEAK_LPS, DEFAULT_NOISE_STD_M
from .titahi_bay import (
    DEMAND_CASE_POPULATION_SCALED,
    NONLINEAR_MAGNITUDE_BOUNDS,
    SENSOR_NODES,
    build_titahi_bay_network,
)


def linearised_candidate_queue(
    baseline_heads,
    observed_heads,
    sensitivity,
    sensor_nodes,
    candidate_nodes,
    *,
    noise_std_m,
    magnitude_bounds,
):
    """Order candidate nodes by a cheap fitted linearised residual.

    A separate non-negative, bounded magnitude is fitted at each node.  This is
    a best-first heuristic, not a proof that later candidates cannot win after
    evaluation with the nonlinear hydraulic model.
    """
    baseline_heads = np.asarray(baseline_heads, dtype=float)
    observed_heads = np.asarray(observed_heads, dtype=float)
    sensitivity = np.asarray(sensitivity, dtype=float)
    sensor_nodes = [int(node) for node in sensor_nodes]
    candidate_nodes = [int(node) for node in candidate_nodes]
    lower, upper = (float(value) for value in magnitude_bounds)

    if not candidate_nodes:
        raise ValueError("candidate_nodes must not be empty")
    if observed_heads.shape != (len(sensor_nodes),):
        raise ValueError("observed_heads must match sensor_nodes")
    if sensitivity.ndim != 2 or sensitivity.shape[0] != len(sensor_nodes):
        raise ValueError("sensitivity rows must match sensor_nodes")
    if baseline_heads.ndim != 1 or sensitivity.shape[1] != baseline_heads.size:
        raise ValueError("sensitivity columns must match baseline_heads")
    if any(node < 0 or node >= baseline_heads.size for node in candidate_nodes):
        raise ValueError("candidate_nodes must contain valid node indices")
    if not np.isfinite(noise_std_m) or noise_std_m <= 0.0:
        raise ValueError("noise_std_m must be finite and positive")
    if lower < 0.0 or upper <= lower:
        raise ValueError("magnitude_bounds must satisfy 0 <= lower < upper")

    residual = observed_heads - baseline_heads[sensor_nodes]
    queue = []
    for node in candidate_nodes:
        signature = sensitivity[:, node]
        denominator = float(np.dot(signature, signature))
        if denominator <= np.finfo(float).tiny:
            magnitude = lower
        else:
            magnitude = float(np.clip(np.dot(signature, residual) / denominator, lower, upper))
        fitted_residual = baseline_heads[sensor_nodes] + signature * magnitude - observed_heads
        queue.append(
            {
                "node": node,
                "heuristic_magnitude_lps": magnitude * 1000.0,
                "heuristic_cost": float(np.sum((fitted_residual / noise_std_m) ** 2)),
            }
        )
    return sorted(queue, key=lambda row: (row["heuristic_cost"], row["node"]))


def best_first_single_leak_search(
    solver,
    observed_heads,
    sensor_nodes,
    *,
    noise_std_m,
    candidate_nodes=None,
    magnitude_bounds=NONLINEAR_MAGNITUDE_BOUNDS,
    max_evaluations=None,
    stop_at_first_plausible=False,
    acceptance_probability=0.99,
):
    """Evaluate nonlinear node fits in linearised best-first order.

    ``stop_at_first_plausible`` uses a predeclared chi-square lack-of-fit gate.
    Passing that gate means only that a candidate is statistically compatible
    with the assumed noise; it does not prove that its node is unique or true.
    """
    sensor_nodes = [int(node) for node in sensor_nodes]
    candidate_nodes = (
        [int(node) for node in solver.unknown_indices]
        if candidate_nodes is None
        else [int(node) for node in candidate_nodes]
    )
    if not 0.0 < acceptance_probability < 1.0:
        raise ValueError("acceptance_probability must be in (0, 1)")
    if max_evaluations is None:
        max_evaluations = len(candidate_nodes)
    if not isinstance(max_evaluations, (int, np.integer)) or not 1 <= max_evaluations <= len(candidate_nodes):
        raise ValueError("max_evaluations must be an integer within the candidate count")

    baseline = solver.solve(solver.network.demands)
    if not baseline.get("converged", False):
        raise RuntimeError("Baseline hydraulic solve did not converge")
    sensitivity = SensitivityAnalyzer(solver).compute_A_autodiff(
        solver.network.demands,
        sensor_nodes=sensor_nodes,
    )["A"]
    queue = linearised_candidate_queue(
        baseline["heads"],
        observed_heads,
        sensitivity,
        sensor_nodes,
        candidate_nodes,
        noise_std_m=noise_std_m,
        magnitude_bounds=magnitude_bounds,
    )
    degrees_of_freedom = max(len(sensor_nodes) - 1, 1)
    threshold = float(chi2.ppf(acceptance_probability, degrees_of_freedom))
    weights = np.full(len(sensor_nodes), 1.0 / float(noise_std_m) ** 2)
    evaluated = []
    stopped_on_plausible = False
    for position, heuristic in enumerate(queue[:max_evaluations], start=1):
        fit = solve_single_leak_nonlinear(
            solver,
            observed_heads,
            sensor_nodes,
            candidate_nodes=[heuristic["node"]],
            magnitude_bounds=magnitude_bounds,
            weights=weights,
        )["candidate_results"][0]
        evaluated.append(
            {
                **heuristic,
                "search_position": position,
                "magnitude_lps": fit["magnitude"] * 1000.0,
                "nonlinear_cost": fit["objective"],
                "forward_evaluations": fit["forward_evaluations"],
            }
        )
        if stop_at_first_plausible and fit["objective"] <= threshold:
            stopped_on_plausible = True
            break

    selected = min(evaluated, key=lambda row: (row["nonlinear_cost"], row["node"]))
    return {
        "node": selected["node"],
        "magnitude_lps": selected["magnitude_lps"],
        "nonlinear_cost": selected["nonlinear_cost"],
        "evaluated_candidates": evaluated,
        "evaluations_used": len(evaluated),
        "candidate_count": len(candidate_nodes),
        "queue": queue,
        "stop_at_first_plausible": bool(stop_at_first_plausible),
        "stopped_on_plausible": stopped_on_plausible,
        "plausibility_threshold": threshold,
        "exhaustive_guarantee": len(evaluated) == len(candidate_nodes),
        "truth_used_by_search": False,
    }


def _percentage(values):
    return float(100.0 * np.mean(values))


def run_traditional_search_evaluation(
    *,
    leak_lps=DEFAULT_LEAK_LPS,
    noise_std_m=DEFAULT_NOISE_STD_M,
    replicates_per_node=1,
    nodes=None,
    best_first_budget=5,
    seed=7,
    include_trials=True,
):
    """Evaluate exhaustive and best-first localisation on hidden synthetic truth."""
    if not np.isfinite(leak_lps) or leak_lps <= 0.0:
        raise ValueError("leak_lps must be finite and positive")
    if not np.isfinite(noise_std_m) or noise_std_m <= 0.0:
        raise ValueError("noise_std_m must be finite and positive")
    if not isinstance(replicates_per_node, (int, np.integer)) or replicates_per_node < 1:
        raise ValueError("replicates_per_node must be a positive integer")
    if not isinstance(seed, (int, np.integer)) or seed < 0:
        raise ValueError("seed must be a non-negative integer")

    network = build_titahi_bay_network(demand_case=DEMAND_CASE_POPULATION_SCALED)
    solver = HydraulicSolver(network, tolerance=1e-8)
    sensors = list(SENSOR_NODES)
    candidates = list(range(1, network.num_nodes))
    truth_nodes = candidates if nodes is None else [int(node) for node in nodes]
    if not truth_nodes or any(node not in candidates for node in truth_nodes):
        raise ValueError("nodes must contain valid non-source node indices")
    if not isinstance(best_first_budget, (int, np.integer)) or not 1 <= best_first_budget <= len(candidates):
        raise ValueError("best_first_budget must be within the candidate count")

    baseline = solver.solve(network.demands)
    if not baseline.get("converged", False):
        raise RuntimeError("Baseline hydraulic solve did not converge")
    sensitivity = SensitivityAnalyzer(solver).compute_A_autodiff(
        network.demands,
        sensor_nodes=sensors,
    )["A"]
    rng = np.random.default_rng(seed)
    weights = np.full(len(sensors), 1.0 / float(noise_std_m) ** 2)
    truth_heads = {}
    for true_node in truth_nodes:
        leaks = np.zeros(network.num_nodes)
        leaks[true_node] = leak_lps / 1000.0
        solution = solver.solve(network.demands, leaks=leaks, initial_heads=baseline["heads"])
        if not solution.get("converged", False):
            raise RuntimeError(f"Truth hydraulic solve failed at node {true_node}")
        truth_heads[true_node] = solution["heads"][sensors]

    trials = []
    for true_node in truth_nodes:
        for replicate in range(int(replicates_per_node)):
            observed = truth_heads[true_node] + rng.normal(0.0, noise_std_m, len(sensors))
            exhaustive = solve_single_leak_nonlinear(
                solver,
                observed,
                sensors,
                candidate_nodes=candidates,
                magnitude_bounds=NONLINEAR_MAGNITUDE_BOUNDS,
                weights=weights,
            )
            ranked = sorted(exhaustive["candidate_results"], key=lambda row: (row["objective"], row["node"]))
            queue = linearised_candidate_queue(
                baseline["heads"],
                observed,
                sensitivity,
                sensors,
                candidates,
                noise_std_m=noise_std_m,
                magnitude_bounds=NONLINEAR_MAGNITUDE_BOUNDS,
            )
            queue_nodes = [row["node"] for row in queue]
            results_by_node = {row["node"]: row for row in ranked}
            budget_rows = [results_by_node[node] for node in queue_nodes[:best_first_budget]]
            budget_winner = min(budget_rows, key=lambda row: (row["objective"], row["node"]))
            trials.append(
                {
                    "true_node": true_node,
                    "replicate": replicate,
                    "exhaustive_node": exhaustive["node"],
                    "exhaustive_magnitude_lps": exhaustive["magnitude"] * 1000.0,
                    "true_node_rank": 1 + next(i for i, row in enumerate(ranked) if row["node"] == true_node),
                    "best_first_node": budget_winner["node"],
                    "best_first_magnitude_lps": budget_winner["magnitude"] * 1000.0,
                    "true_node_search_position": 1 + queue_nodes.index(true_node),
                    "exhaustive_winner_search_position": 1 + queue_nodes.index(exhaustive["node"]),
                    "truth_evaluated_within_budget": true_node in queue_nodes[:best_first_budget],
                }
            )

    exhaustive_exact = [row["exhaustive_node"] == row["true_node"] for row in trials]
    best_first_exact = [row["best_first_node"] == row["true_node"] for row in trials]
    matches_exhaustive = [row["best_first_node"] == row["exhaustive_node"] for row in trials]
    result = {
        "conditions": {
            "network": "Titahi Bay 45-node compact synthetic network",
            "demand_case": DEMAND_CASE_POPULATION_SCALED,
            "fixed_leak_lps": float(leak_lps),
            "fixed_noise_std_m": float(noise_std_m),
            "magnitude_known_to_locator": False,
            "magnitude_bounds_lps": [value * 1000.0 for value in NONLINEAR_MAGNITUDE_BOUNDS],
            "candidate_nodes": len(candidates),
            "truth_nodes": len(truth_nodes),
            "replicates_per_node": int(replicates_per_node),
            "best_first_budget": int(best_first_budget),
            "truth_used_only_for_scoring": True,
        },
        "total_trials": len(trials),
        "exhaustive_nonlinear": {
            "exact_pct": _percentage(exhaustive_exact),
            "top_three_pct": _percentage([row["true_node_rank"] <= 3 for row in trials]),
            "mean_absolute_magnitude_error_lps": float(
                np.mean([abs(row["exhaustive_magnitude_lps"] - leak_lps) for row in trials])
            ),
            "nonlinear_candidates_per_trial": len(candidates),
        },
        "linearised_best_first_then_nonlinear": {
            "exact_pct": _percentage(best_first_exact),
            "matches_exhaustive_pct": _percentage(matches_exhaustive),
            "truth_evaluated_within_budget_pct": _percentage(
                [row["truth_evaluated_within_budget"] for row in trials]
            ),
            "mean_true_node_search_position": float(np.mean([row["true_node_search_position"] for row in trials])),
            "median_true_node_search_position": float(
                np.median([row["true_node_search_position"] for row in trials])
            ),
            "mean_exhaustive_winner_search_position": float(
                np.mean([row["exhaustive_winner_search_position"] for row in trials])
            ),
            "nonlinear_candidates_per_trial": int(best_first_budget),
            "guaranteed_global_best": best_first_budget == len(candidates),
        },
        "interpretation_limits": [
            "The best-first queue is a linearised heuristic; a finite budget can miss the best nonlinear candidate.",
            "At low signal-to-noise ratio, a low residual means compatibility, not unique identification.",
            "This exact-model synthetic evaluation is not field validation.",
        ],
    }
    if include_trials:
        result["trials"] = trials
    return result


def main():
    """Print a deterministic no-write evaluation."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--leak-lps", type=float, default=DEFAULT_LEAK_LPS)
    parser.add_argument("--noise-std-m", type=float, default=DEFAULT_NOISE_STD_M)
    parser.add_argument("--replicates-per-node", type=int, default=1)
    parser.add_argument("--best-first-budget", type=int, default=5)
    parser.add_argument("--seed", type=int, default=7)
    parser.add_argument("--summary-only", action="store_true")
    args = vars(parser.parse_args())
    args["include_trials"] = not args.pop("summary_only")
    try:
        result = run_traditional_search_evaluation(**args)
    except ValueError as exc:
        parser.error(str(exc))
    print(json.dumps(result, indent=2, sort_keys=True, allow_nan=False))
