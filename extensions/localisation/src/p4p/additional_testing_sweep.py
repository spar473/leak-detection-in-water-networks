"""Paired, no-write evaluation of the existing one-step test-selection rules."""

from __future__ import annotations

import argparse
import json
import sys

import numpy as np

from .additional_testing import (
    COST_TIE_ATOL,
    MAGNITUDES_M3_S,
    closest_pair,
    hypothesis_costs,
    predict_heads,
    rank_nodes,
    select_passive_sensor,
    withdrawal_demands,
)
from .evaluation import network_distance
from .forward import HydraulicSolver
from .titahi_bay import SENSOR_NODES, build_titahi_bay_network

METHODS = ("initial", "repeat_one", "random_sensor", "passive", "repeat_all", "random_withdrawal", "active")
REGIMES = (
    ("grid_1mm", (0.04, 0.08, 0.12), 0.001, 0.0),
    ("grid_5mm", (0.04, 0.08, 0.12), 0.005, 0.0),
    ("grid_25mm", (0.04, 0.08, 0.12), 0.025, 0.0),
    ("off_grid_1mm", (0.06, 0.10), 0.001, 0.0),
    ("demand_error_1mm", (0.04, 0.08, 0.12), 0.001, 0.10),
)


def trial_metrics(costs, true_index, distances, magnitude_count):
    """Avoid rewarding arbitrary ordering of numerically tied node scores.

    Exact accuracy and distance average uniformly over tied best nodes. Unique
    correct counts only a sole best node. Top-three accuracy also splits ties
    at the third-place boundary. These are scoring conventions, not confidence.
    """
    node_costs = np.min(np.asarray(costs).reshape(-1, magnitude_count), axis=1)
    best = np.flatnonzero(node_costs <= node_costs.min() + COST_TIE_ATOL)
    correct = true_index in best
    true_cost = node_costs[true_index]
    better = np.sum(node_costs < true_cost - COST_TIE_ATOL)
    tied_truth = np.sum(np.abs(node_costs - true_cost) <= COST_TIE_ATOL)
    return np.array(
        [
            float(correct) / len(best),
            float(correct and len(best) == 1),
            np.mean(distances[best, true_index]),
            np.mean(distances[best, true_index] <= 500),
            float(len(best) > 1),
            np.clip((3 - better) / tied_truth, 0, 1),
        ]
    )


def summarize(values, initial):
    return {
        "exact_pct": float(100 * np.mean(values[:, 0])),
        "unique_correct_pct": float(100 * np.mean(values[:, 1])),
        "mean_distance_m": float(np.mean(values[:, 2])),
        "median_distance_m": float(np.median(values[:, 2])),
        "p90_distance_m": float(np.quantile(values[:, 2], 0.9)),
        "within_500m_pct": float(100 * np.mean(values[:, 3])),
        "numerically_tied_best_pct": float(100 * np.mean(values[:, 4])),
        "top_three_pct": float(100 * np.mean(values[:, 5])),
        "distance_improved_pct": float(100 * np.mean(values[:, 2] < initial[:, 2] - 1e-6)),
        "distance_worsened_pct": float(100 * np.mean(values[:, 2] > initial[:, 2] + 1e-6)),
    }


def paired_gain(values, control, truth_nodes, seed):
    """Paired exact-accuracy gain; bootstrap whole node clusters, not readings."""
    differences = values[:, 0] - control[:, 0]
    node_means = np.array([np.mean(differences[truth_nodes == node]) for node in np.unique(truth_nodes)])
    rng = np.random.default_rng(seed)
    samples = rng.choice(node_means, size=(2000, len(node_means)), replace=True).mean(axis=1)
    return {
        "exact_gain_percentage_points": float(100 * differences.mean()),
        "node_cluster_bootstrap_95_interval_pp": (100 * np.quantile(samples, [0.025, 0.975])).tolist(),
    }


def run_sweep(*, replicates=20, seed=20260903, test_flow_lps=0.1, nodes=None, progress=None):
    """Reuse forward predictions while testing paired sensor/action policies.

    No parameter tuning uses evaluation outcomes. The inference grid, sensors,
    shortlist size, pair objective and active no-gain threshold are unchanged.
    Truth affects only observation generation and evaluation. Demand error is
    held fixed before/after a test and is hidden from the inference model.
    """
    if not isinstance(replicates, int) or replicates < 1:
        raise ValueError("replicates must be a positive integer")
    if not isinstance(seed, int) or seed < 0:
        raise ValueError("seed must be a non-negative integer")
    if not np.isfinite(test_flow_lps) or test_flow_lps < 0:
        raise ValueError("test_flow_lps must be finite and non-negative")
    network = build_titahi_bay_network()
    # The sweep includes perturbed demand allocations; use the solver's
    # ordinary numerical tolerance so a HYBR status-code quirk does not discard
    # an otherwise converged operating point.
    solver = HydraulicSolver(network, tolerance=1e-3)
    all_nodes = list(range(1, network.num_nodes))
    nodes = all_nodes if nodes is None else list(nodes)
    if not nodes or len(set(nodes)) != len(nodes) or any(node not in all_nodes for node in nodes):
        raise ValueError("nodes must be unique valid non-source indices")
    sensors = list(SENSOR_NODES)
    available = [node for node in all_nodes if node not in sensors]
    hypotheses = [(node, magnitude) for node in all_nodes for magnitude in MAGNITUDES_M3_S]
    baseline = predict_heads(solver, network.demands, hypotheses)
    base_sensed = baseline[:, sensors]
    # Axis order: action, hypothesis, sensor. Built once; kept only in memory.
    action_predictions = []
    for action in all_nodes:
        demands = withdrawal_demands(network.demands, action, test_flow_lps / 1000)
        action_predictions.append(predict_heads(solver, demands, hypotheses)[:, sensors])
    action_predictions = np.asarray(action_predictions)
    if progress:
        progress("Prepared predictions for all 44 withdrawals and 132 inference hypotheses")
    distances = np.array([[network_distance(network, a, b) for b in all_nodes] for a in all_nodes])
    nominal_truth_cache = {}
    design_cache = {}
    results = {}
    for regime_name, magnitudes, sigma, demand_std in REGIMES:
        metrics = {method: [] for method in METHODS}
        truth_nodes, truth_magnitudes = [], []
        acted, covered = [], []
        for true_node in nodes:
            for magnitude_lps in magnitudes:
                truth = [(true_node, magnitude_lps / 1000)]
                magnitude_seed = int(round(magnitude_lps * 1e6))
                for replicate in range(replicates):
                    # Separate streams keep control choices independent of observations.
                    key = [seed, true_node, magnitude_seed, replicate]
                    rng = np.random.default_rng(np.random.SeedSequence(key + [1]))
                    control_rng = np.random.default_rng(np.random.SeedSequence(key + [2]))
                    actual_demands = network.demands.copy()
                    if demand_std:
                        demand_rng = np.random.default_rng(np.random.SeedSequence(key + [3]))
                        factors = 1 + demand_rng.normal(0, demand_std, len(all_nodes))
                        if np.any(factors <= 0):
                            raise RuntimeError("Demand perturbation produced a non-positive demand factor")
                        actual_demands[1:] *= factors
                        actual_demands[1:] *= network.demands[1:].sum() / actual_demands[1:].sum()
                        actual_demands[0] = -actual_demands[1:].sum()
                    actual_cache = {} if demand_std else nominal_truth_cache

                    def actual_heads(action):
                        cache_key = (true_node, magnitude_lps, action)
                        if cache_key not in actual_cache:
                            demands = (
                                actual_demands
                                if action is None
                                else withdrawal_demands(actual_demands, action, test_flow_lps / 1000)
                            )
                            actual_cache[cache_key] = predict_heads(solver, demands, truth)[0]
                        return actual_cache[cache_key]

                    normal_truth = actual_heads(None)
                    observed = normal_truth[sensors] + rng.normal(0, sigma, len(sensors))
                    extra_noise = rng.normal(0, sigma, len(sensors))
                    initial_costs = hypothesis_costs(base_sensed, observed, sigma)
                    ranking = rank_nodes(hypotheses, initial_costs)
                    covered.append(true_node in [row["node"] for row in ranking[:3]])
                    pair = closest_pair(base_sensed, [row["hypothesis_index"] for row in ranking[:3]], sigma)
                    design_key = (pair, sigma)
                    if design_key not in design_cache:
                        sensor = select_passive_sensor(baseline[list(pair)], available, sigma)[0]["node"]
                        existing = sensors[int(np.argmax(np.abs(base_sensed[pair[0]] - base_sensed[pair[1]])))]
                        separation = np.linalg.norm(
                            (action_predictions[:, pair[0]] - action_predictions[:, pair[1]]) / sigma, axis=1
                        )
                        repeat_separation = np.linalg.norm((base_sensed[pair[0]] - base_sensed[pair[1]]) / sigma)
                        best_action = int(np.argmax(separation))
                        action = all_nodes[best_action] if separation[best_action] > repeat_separation + 1e-6 else None
                        design_cache[design_key] = sensor, existing, action
                    sensor, existing, action = design_cache[design_key]
                    random_sensor = int(control_rng.choice(available))
                    random_action = int(control_rng.choice(all_nodes))
                    acted.append(action is not None)
                    costs = {"initial": initial_costs}
                    for method, extra_sensor in (
                        ("repeat_one", existing),
                        ("random_sensor", random_sensor),
                        ("passive", sensor),
                    ):
                        costs[method] = initial_costs + hypothesis_costs(
                            baseline[:, [extra_sensor]], normal_truth[[extra_sensor]] + extra_noise[0], sigma
                        )
                    costs["repeat_all"] = initial_costs + hypothesis_costs(
                        base_sensed, normal_truth[sensors] + extra_noise, sigma
                    )
                    for method, chosen in (("random_withdrawal", random_action), ("active", action)):
                        costs[method] = (
                            costs["repeat_all"]
                            if chosen is None
                            else initial_costs
                            + hypothesis_costs(
                                action_predictions[chosen - 1], actual_heads(chosen)[sensors] + extra_noise, sigma
                            )
                        )
                    for method in METHODS:
                        metrics[method].append(
                            trial_metrics(costs[method], true_node - 1, distances, len(MAGNITUDES_M3_S))
                        )
                    truth_nodes.append(true_node)
                    truth_magnitudes.append(magnitude_lps)
        metrics = {method: np.asarray(values) for method, values in metrics.items()}
        truth_nodes, truth_magnitudes = np.asarray(truth_nodes), np.asarray(truth_magnitudes)
        results[regime_name] = {
            "trials": len(truth_nodes),
            "noise_std_m": sigma,
            "demand_error_std_fraction": demand_std,
            "truth_magnitudes_lps": list(magnitudes),
            "active_withdrawal_selected_pct": float(100 * np.mean(acted)),
            "truth_in_design_shortlist_pct": float(100 * np.mean(covered)),
            "methods": {method: summarize(values, metrics["initial"]) for method, values in metrics.items()},
            "exact_pct_by_magnitude": {
                str(magnitude): {
                    method: float(100 * np.mean(values[truth_magnitudes == magnitude, 0]))
                    for method, values in metrics.items()
                }
                for magnitude in magnitudes
            },
            "paired_comparisons": {
                f"{method}_vs_{control}": paired_gain(metrics[method], metrics[control], truth_nodes, seed)
                for method, control in (
                    ("passive", "random_sensor"),
                    ("passive", "repeat_one"),
                    ("active", "repeat_all"),
                    ("active", "random_withdrawal"),
                )
            },
        }
        if progress:
            progress(f"Completed {regime_name}: {len(truth_nodes)} paired trials")
    return {
        "settings": {
            "replicates": replicates,
            "seed": seed,
            "truth_nodes": nodes,
            "sensor_nodes": sensors,
            "inference_magnitudes_lps": [round(magnitude * 1000, 8) for magnitude in MAGNITUDES_M3_S],
            "withdrawal_lps": test_flow_lps,
            "synthetic_only": True,
            "passive_extra_measurements": 1,
            "active_extra_measurements": len(sensors),
            "noise": "independent Gaussian; shared draws across paired methods",
            "demand_error": "Gaussian nodal allocation, fixed total, persistent across before/after",
            "exact_scoring": "uniform credit across numerically tied best nodes; also report unique correct",
            "distance_scoring": "mean distance across numerically tied best nodes",
            "interval_scope": "paired bootstrap over 44 node clusters on this one network; not field coverage",
            "method_tuning_on_evaluation": False,
        },
        "total_paired_trials": sum(regime["trials"] for regime in results.values()),
        "regimes": results,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--replicates", type=int, default=20)
    parser.add_argument("--seed", type=int, default=20260903)
    parser.add_argument("--test-flow-lps", type=float, default=0.1)
    args = vars(parser.parse_args())
    try:
        result = run_sweep(**args, progress=lambda message: print(message, file=sys.stderr, flush=True))
    except ValueError as exc:
        parser.error(str(exc))
    print(json.dumps(result, indent=2, sort_keys=True, allow_nan=False))
