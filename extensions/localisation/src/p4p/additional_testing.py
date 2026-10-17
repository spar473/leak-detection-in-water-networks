"""One-step synthetic test selection using a finite catalogue of leak hypotheses.

Only the in-memory steady-state forward model is used. A hypothesis is one
node and one fixed leak flow; the same hypothesis must explain both readings.
The shortlist and separation scores are heuristics, not posterior probabilities.
"""

from __future__ import annotations

import argparse
import json
from itertools import combinations

import numpy as np

from .evaluation import network_distance
from .forward import HydraulicSolver
from .titahi_bay import SENSOR_NODES, build_titahi_bay_network

MAGNITUDES_M3_S = (4e-5, 8e-5, 1.2e-4)
COST_TIE_ATOL = 1e-6


def predict_heads(solver, demands, hypotheses):
    """Evaluate (node index, fixed leak m3/s) pairs, failing on bad hydraulics."""
    baseline = solver.solve(demands)
    for _ in range(3):
        if baseline["converged"] or baseline["residual"] < solver.tolerance:
            break
        baseline = solver.solve(demands, initial_heads=np.zeros(solver.num_nodes))
    if not baseline["converged"] and baseline["residual"] >= solver.tolerance:
        raise RuntimeError("Additional-test baseline hydraulic solve failed")
    predictions = []
    for node, magnitude in hypotheses:
        leaks = np.zeros(solver.num_nodes)
        leaks[node] = magnitude
        solution = solver.solve(demands, leaks=leaks, initial_heads=baseline["heads"])
        # HYBR can report a non-success status at a numerically usable point
        # after a large operating-point change; retry once from its default
        # zero-head guess before declaring the synthetic scenario invalid.
        for _ in range(3):
            if solution["converged"] or solution["residual"] < solver.tolerance:
                break
            solution = solver.solve(demands, leaks=leaks)
        if not solution["converged"] and solution["residual"] >= solver.tolerance:
            raise RuntimeError(f"Additional-test hydraulic solve failed at leak node {node}")
        predictions.append(solution["heads"])
    return np.asarray(predictions)


def hypothesis_costs(predicted, observed, noise_std_m):
    """Sum squared residuals in units of the declared independent sensor noise."""
    return np.sum(((predicted - observed) / noise_std_m) ** 2, axis=1)


def rank_nodes(hypotheses, costs):
    """Profile over the magnitude grid; stable node/flow order breaks exact ties."""
    best = {}
    for index, (node, magnitude) in enumerate(hypotheses):
        row = {
            "node": int(node),
            "magnitude_lps": magnitude * 1000.0,
            "cost": float(costs[index]),
            "hypothesis_index": index,
        }
        if node not in best or row["cost"] < best[node]["cost"]:
            best[node] = row
    return sorted(best.values(), key=lambda row: (row["cost"], row["node"]))


def closest_pair(predictions, hypothesis_indices, noise_std_m):
    """Find the least separated pair among shortlisted, fitted hypotheses."""
    return min(
        combinations(hypothesis_indices, 2),
        key=lambda pair: float(np.linalg.norm((predictions[pair[0]] - predictions[pair[1]]) / noise_std_m)),
    )


def select_passive_sensor(pair_heads, available_nodes, noise_std_m):
    """Choose the accessible extra sensor with the largest pair separation."""
    if not available_nodes:
        raise ValueError("No available additional sensor locations")
    scores = [
        {
            "node": int(node),
            "separation_noise_units": float(abs(pair_heads[0, node] - pair_heads[1, node]) / noise_std_m),
        }
        for node in available_nodes
    ]
    return sorted(scores, key=lambda row: (-row["separation_noise_units"], row["node"]))


def withdrawal_demands(demands, node, flow_m3_s, source_index=0):
    """Return a copy with a known withdrawal and compensating source inflow."""
    result = np.asarray(demands, dtype=float).copy()
    if node == source_index or not 0 <= node < result.size:
        raise ValueError("Withdrawal must be at a valid non-source node")
    if not np.isfinite(flow_m3_s) or flow_m3_s < 0:
        raise ValueError("Withdrawal flow must be finite and non-negative")
    result[node] += flow_m3_s
    result[source_index] = -np.sum(np.delete(result, source_index))
    return result


def select_active_withdrawal(solver, demands, pair_hypotheses, sensors, action_nodes, flow_m3_s, noise_std_m):
    """Compare each withdrawal with an equally sized repeat at normal demand.

    The score is pair separation at existing sensors, not total pressure change
    caused by the withdrawal. Thus a large response common to both hypotheses
    does not earn a large score. No truth or post-test observations enter here.
    """
    normal = predict_heads(solver, demands, pair_hypotheses)[:, sensors]
    repeat_separation = float(np.linalg.norm((normal[0] - normal[1]) / noise_std_m))
    scores = []
    for node in action_nodes:
        changed = withdrawal_demands(demands, node, flow_m3_s, solver.source_index)
        predictions = predict_heads(solver, changed, pair_hypotheses)[:, sensors]
        separation = float(np.linalg.norm((predictions[0] - predictions[1]) / noise_std_m))
        scores.append({"node": int(node), "separation_noise_units": separation})
    scores.sort(key=lambda row: (-row["separation_noise_units"], row["node"]))
    # Avoid recommending an action on floating-point differences alone.
    selected = None
    if scores and scores[0]["separation_noise_units"] > repeat_separation + 1e-6:
        selected = scores[0]["node"]
    return selected, scores, repeat_separation


def run_additional_test(mode, *, true_node=27, leak_lps=0.08, noise_std_m=0.001, test_flow_lps=0.1, seed=7):
    """Run a deterministic, model-consistent Titahi Bay synthetic experiment.

    The default three-point magnitude grid is intentionally coarse. Truth can
    lie off-grid; it is never inserted into the inference catalogue. All 44
    non-source nodes remain eligible during final ranking, even outside the
    top-three shortlist used to design the test.
    """
    if mode not in ("passive", "active"):
        raise ValueError("mode must be passive or active")
    if not isinstance(true_node, (int, np.integer)) or not 1 <= true_node < 45:
        raise ValueError("true_node must be an integer from 1 to 44")
    if not np.isfinite(leak_lps) or leak_lps <= 0:
        raise ValueError("leak_lps must be finite and positive")
    if not np.isfinite(noise_std_m) or noise_std_m <= 0:
        raise ValueError("noise_std_m must be finite and positive")
    if not np.isfinite(test_flow_lps) or test_flow_lps < 0:
        raise ValueError("test_flow_lps must be finite and non-negative")
    if not isinstance(seed, (int, np.integer)) or seed < 0:
        raise ValueError("seed must be a non-negative integer")

    network = build_titahi_bay_network()
    solver = HydraulicSolver(network, tolerance=1e-8)
    sensors = list(SENSOR_NODES)
    nodes = list(range(1, network.num_nodes))
    hypotheses = [(node, magnitude) for node in nodes for magnitude in MAGNITUDES_M3_S]
    predictions = predict_heads(solver, network.demands, hypotheses)
    truth = [(true_node, leak_lps / 1000.0)]
    true_heads = predict_heads(solver, network.demands, truth)[0]
    rng = np.random.default_rng(seed)
    observed = true_heads[sensors] + rng.normal(0, noise_std_m, len(sensors))
    before_costs = hypothesis_costs(predictions[:, sensors], observed, noise_std_m)
    before = rank_nodes(hypotheses, before_costs)
    shortlist = before[:3]
    pair = closest_pair(predictions[:, sensors], [row["hypothesis_index"] for row in shortlist], noise_std_m)
    pair_hypotheses = [hypotheses[index] for index in pair]
    selected_node = None
    repeat = None
    if mode == "passive":
        available = [node for node in nodes if node not in sensors]
        actions = select_passive_sensor(predictions[list(pair)], available, noise_std_m)
        selected_node = actions[0]["node"]
        extra_observed = true_heads[[selected_node]] + rng.normal(0, noise_std_m, 1)
        after_costs = before_costs + hypothesis_costs(predictions[:, [selected_node]], extra_observed, noise_std_m)
        design = {
            "selected_sensor_node": selected_node,
            "available_sensor_nodes": available,
            "additional_measurement_count": 1,
        }
    else:
        selected_node, actions, repeat_separation = select_active_withdrawal(
            solver,
            network.demands,
            pair_hypotheses,
            sensors,
            nodes,
            test_flow_lps / 1000.0,
            noise_std_m,
        )
        # Paired repeat control: same number of measurements and same noise draw.
        extra_noise = rng.normal(0, noise_std_m, len(sensors))
        repeat_costs = before_costs + hypothesis_costs(
            predictions[:, sensors], true_heads[sensors] + extra_noise, noise_std_m
        )
        repeat = rank_nodes(hypotheses, repeat_costs)
        after_costs = repeat_costs
        if selected_node is not None:
            changed = withdrawal_demands(network.demands, selected_node, test_flow_lps / 1000.0)
            changed_predictions = predict_heads(solver, changed, hypotheses)[:, sensors]
            changed_observed = predict_heads(solver, changed, truth)[0, sensors] + extra_noise
            after_costs = before_costs + hypothesis_costs(changed_predictions, changed_observed, noise_std_m)
        design = {
            "selected_withdrawal_node": selected_node,
            "withdrawal_lps": test_flow_lps if selected_node is not None else 0.0,
            "status": "withdrawal_selected" if selected_node is not None else "repeat_only_no_predicted_gain",
            "repeat_pair_separation_noise_units": repeat_separation,
            "additional_measurement_count": len(sensors),
        }

    def summary(ranking):
        true_cost = next(row["cost"] for row in ranking if row["node"] == true_node)
        # Numerical near-ties must not be presented as unique identification.
        tied_best = [row["node"] for row in ranking if row["cost"] <= ranking[0]["cost"] + COST_TIE_ATOL]
        return {
            "top_five": [
                {key: value for key, value in row.items() if key != "hypothesis_index"} for row in ranking[:5]
            ],
            "true_node_rank": next(i + 1 for i, row in enumerate(ranking) if row["node"] == true_node),
            "true_node_rank_interval_with_numerical_ties": [
                1 + sum(row["cost"] < true_cost - COST_TIE_ATOL for row in ranking),
                sum(row["cost"] <= true_cost + COST_TIE_ATOL for row in ranking),
            ],
            "numerically_tied_best_nodes": sorted(tied_best),
            "distance_to_truth_m": float(network_distance(network, ranking[0]["node"], true_node)),
        }

    result = {
        "mode": mode,
        "assumptions": {
            "synthetic_only": True,
            "exactly_one_fixed_flow_leak": True,
            "magnitude_grid_lps": [round(value * 1000, 8) for value in MAGNITUDES_M3_S],
            "measurement_noise_std_m": noise_std_m,
            "independent_gaussian_noise": True,
            "model_error_included": False,
            "coverage_calibrated": False,
            "all_non_source_nodes_assumed_accessible": True,
            "operational_pressure_limits_checked": False,
            "numerical_cost_tie_atol": COST_TIE_ATOL,
            "ranking": "minimum joint squared residual over the same node/magnitude hypothesis",
        },
        "synthetic_case": {"true_node": true_node, "leak_lps": leak_lps, "seed": int(seed)},
        "initial_sensor_nodes": sensors,
        "design_shortlist_nodes": [row["node"] for row in shortlist],
        "target_pair": [{"node": node, "magnitude_lps": magnitude * 1000} for node, magnitude in pair_hypotheses],
        "design": {**design, "top_five_test_locations": actions[:5]},
        "before": summary(before),
        "after": summary(rank_nodes(hypotheses, after_costs)),
    }
    if repeat is not None:
        result["repeat_without_intervention"] = summary(repeat)
    return result


def main(mode):
    """Print results only; never write generated files or operate real equipment."""
    parser = argparse.ArgumentParser(description=f"Synthetic {mode} additional leak-localisation test")
    parser.add_argument("--true-node", type=int, default=27)
    parser.add_argument(
        "--leak-lps",
        type=float,
        default=0.08,
        help="Synthetic truth; inference grid stays fixed at 0.04, 0.08, 0.12 L/s",
    )
    parser.add_argument("--noise-std-m", type=float, default=0.001)
    parser.add_argument("--seed", type=int, default=7)
    if mode == "active":
        parser.add_argument("--test-flow-lps", type=float, default=0.1)
    args = vars(parser.parse_args())
    try:
        result = run_additional_test(mode, **args)
    except ValueError as exc:
        parser.error(str(exc))
    print(json.dumps(result, indent=2, sort_keys=True, allow_nan=False))
