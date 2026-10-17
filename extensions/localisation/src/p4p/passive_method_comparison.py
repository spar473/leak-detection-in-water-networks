"""Compare passive localisation scores and two one-sensor follow-up rules.

The comparison deliberately does not implement the Casillas et al. sensor
placement optimiser.  Cosine localisation is evaluated on the fixed supplied
sensors and on the sensor configurations independently selected by the
Cholewa-style and existing pair-separation rules.
"""

from __future__ import annotations

import argparse
import json

import numpy as np

from .additional_testing import (
    COST_TIE_ATOL,
    MAGNITUDES_M3_S,
    closest_pair,
    hypothesis_costs,
    predict_heads,
    rank_nodes,
    select_passive_sensor,
)
from .evaluation import network_distance
from .forward import HydraulicSolver
from .titahi_bay import SENSOR_NODES, build_titahi_bay_network

CASILLAS_REFERENCE_MAGNITUDE_M3_S = 8e-5
COSINE_TIE_ATOL = 1e-10
CONFIGURATIONS = ("initial_12", "cholewa_add_one", "current_add_one")
SCORERS = ("current_catalogue_sse", "cholewa_catalogue_rmse", "casillas_cosine")


def rmse_scores(predicted, observed, noise_std_m):
    """Cholewa-style RMSE in noise units for each catalogue hypothesis."""
    residuals = (np.asarray(predicted) - np.asarray(observed)) / noise_std_m
    return np.sqrt(np.mean(residuals**2, axis=1))


def cosine_costs(signatures, observed_residual):
    """Return one minus cosine similarity for each candidate signature."""
    signatures = np.asarray(signatures, dtype=float)
    observed_residual = np.asarray(observed_residual, dtype=float)
    if signatures.ndim != 2 or observed_residual.shape != (signatures.shape[1],):
        raise ValueError("signatures and observed_residual have incompatible shapes")
    signature_norms = np.linalg.norm(signatures, axis=1)
    observed_norm = np.linalg.norm(observed_residual)
    if observed_norm == 0 or np.any(signature_norms == 0):
        raise ValueError("cosine similarity requires non-zero signatures and residual")
    similarities = signatures @ observed_residual / (signature_norms * observed_norm)
    return 1.0 - np.clip(similarities, -1.0, 1.0)


def select_cholewa_sensor(network, top_node, available_nodes):
    """Place at the top-ranked node, or its nearest accessible alternative."""
    if not available_nodes:
        raise ValueError("No available additional sensor locations")
    if top_node in available_nodes:
        return int(top_node)
    return int(min(available_nodes, key=lambda node: (network_distance(network, top_node, node), node)))


def _trial_metrics(costs, true_index, distances, tie_atol):
    costs = np.asarray(costs)
    best = np.flatnonzero(costs <= costs.min() + tie_atol)
    true_cost = costs[true_index]
    better = np.sum(costs < true_cost - tie_atol)
    tied_truth = np.sum(np.abs(costs - true_cost) <= tie_atol)
    return np.array(
        [
            float(true_index in best) / len(best),
            float(true_index in best and len(best) == 1),
            np.mean(distances[best, true_index]),
            np.mean(distances[best, true_index] <= 500),
            np.clip((3 - better) / tied_truth, 0, 1),
        ]
    )


def _summarize(values, initial):
    values = np.asarray(values)
    initial = np.asarray(initial)
    return {
        "exact_pct": float(100 * np.mean(values[:, 0])),
        "unique_correct_pct": float(100 * np.mean(values[:, 1])),
        "mean_distance_m": float(np.mean(values[:, 2])),
        "median_distance_m": float(np.median(values[:, 2])),
        "within_500m_pct": float(100 * np.mean(values[:, 3])),
        "top_three_pct": float(100 * np.mean(values[:, 4])),
        "distance_improved_pct": float(100 * np.mean(values[:, 2] < initial[:, 2] - 1e-6)),
        "distance_worsened_pct": float(100 * np.mean(values[:, 2] > initial[:, 2] + 1e-6)),
    }


def _paired_exact_gain(values, control, truth_nodes, seed):
    """Bootstrap paired exact-credit differences over whole node clusters."""
    differences = np.asarray(values)[:, 0] - np.asarray(control)[:, 0]
    truth_nodes = np.asarray(truth_nodes)
    node_means = np.array([np.mean(differences[truth_nodes == node]) for node in np.unique(truth_nodes)])
    rng = np.random.default_rng(seed)
    samples = rng.choice(node_means, size=(2000, len(node_means)), replace=True).mean(axis=1)
    return {
        "exact_gain_percentage_points": float(100 * np.mean(differences)),
        "node_cluster_bootstrap_95_interval_pp": (100 * np.quantile(samples, [0.025, 0.975])).tolist(),
    }


def run_passive_method_comparison(*, replicates=20, seed=20260907, noise_std_m=0.001, nodes=None):
    """Run an exact-model, on-grid, paired comparison without retained output."""
    if not isinstance(replicates, int) or replicates < 1:
        raise ValueError("replicates must be a positive integer")
    if not isinstance(seed, int) or seed < 0:
        raise ValueError("seed must be a non-negative integer")
    if not np.isfinite(noise_std_m) or noise_std_m <= 0:
        raise ValueError("noise_std_m must be finite and positive")

    network = build_titahi_bay_network()
    solver = HydraulicSolver(network, tolerance=1e-8)
    all_nodes = list(range(1, network.num_nodes))
    nodes = all_nodes if nodes is None else list(nodes)
    if not nodes or len(set(nodes)) != len(nodes) or any(node not in all_nodes for node in nodes):
        raise ValueError("nodes must be unique valid non-source indices")

    sensors = list(SENSOR_NODES)
    available = [node for node in all_nodes if node not in sensors]
    hypotheses = [(node, magnitude) for node in all_nodes for magnitude in MAGNITUDES_M3_S]
    predictions = predict_heads(solver, network.demands, hypotheses)
    no_leak_heads = solver.solve(network.demands)["heads"]
    reference_indices = [
        index for index, (_, magnitude) in enumerate(hypotheses) if magnitude == CASILLAS_REFERENCE_MAGNITUDE_M3_S
    ]
    reference_hypotheses = [hypotheses[index] for index in reference_indices]
    reference_predictions = predictions[reference_indices]
    distances = np.array([[network_distance(network, a, b) for b in all_nodes] for a in all_nodes])
    metrics = {configuration: {scorer: [] for scorer in SCORERS} for configuration in CONFIGURATIONS}
    same_sensor = []
    selected = {"cholewa": [], "current": []}
    truth_node_clusters = []

    for true_node in nodes:
        for true_magnitude in MAGNITUDES_M3_S:
            truth_index = hypotheses.index((true_node, true_magnitude))
            true_heads = predictions[truth_index]
            for replicate in range(replicates):
                key = [seed, true_node, int(round(true_magnitude * 1e9)), replicate]
                noise = np.random.default_rng(np.random.SeedSequence(key)).normal(
                    0, noise_std_m, network.num_nodes
                )
                observed_all = true_heads + noise
                initial_costs = hypothesis_costs(predictions[:, sensors], observed_all[sensors], noise_std_m)
                initial_ranking = rank_nodes(hypotheses, initial_costs)
                shortlist = initial_ranking[:3]
                pair = closest_pair(
                    predictions[:, sensors], [row["hypothesis_index"] for row in shortlist], noise_std_m
                )
                current_node = select_passive_sensor(predictions[list(pair)], available, noise_std_m)[0]["node"]
                cholewa_node = select_cholewa_sensor(network, initial_ranking[0]["node"], available)
                selected["current"].append(current_node)
                selected["cholewa"].append(cholewa_node)
                same_sensor.append(current_node == cholewa_node)
                truth_node_clusters.append(true_node)

                configurations = {
                    "initial_12": sensors,
                    "cholewa_add_one": [*sensors, cholewa_node],
                    "current_add_one": [*sensors, current_node],
                }
                for configuration, measured_nodes in configurations.items():
                    predicted = predictions[:, measured_nodes]
                    observed = observed_all[measured_nodes]
                    sse = hypothesis_costs(predicted, observed, noise_std_m)
                    rmse = rmse_scores(predicted, observed, noise_std_m)
                    # RMSE is a monotonic transform of SSE for a fixed sensor
                    # configuration, so their profiled node rankings must match.
                    if [row["node"] for row in rank_nodes(hypotheses, sse)] != [
                        row["node"] for row in rank_nodes(hypotheses, rmse)
                    ]:
                        raise RuntimeError("RMSE and SSE rankings unexpectedly differ")
                    metrics[configuration]["current_catalogue_sse"].append(
                        _trial_metrics(
                            np.min(sse.reshape(len(all_nodes), len(MAGNITUDES_M3_S)), axis=1),
                            true_node - 1,
                            distances,
                            COST_TIE_ATOL,
                        )
                    )
                    # Use the SSE-scale tie convention so an arbitrary score
                    # transform cannot change how numerical ties are credited.
                    metrics[configuration]["cholewa_catalogue_rmse"].append(
                        metrics[configuration]["current_catalogue_sse"][-1].copy()
                    )
                    signatures = reference_predictions[:, measured_nodes] - no_leak_heads[measured_nodes]
                    observed_residual = observed - no_leak_heads[measured_nodes]
                    cosine = cosine_costs(signatures, observed_residual)
                    metrics[configuration]["casillas_cosine"].append(
                        _trial_metrics(cosine, true_node - 1, distances, COSINE_TIE_ATOL)
                    )

    summaries = {}
    for configuration in CONFIGURATIONS:
        summaries[configuration] = {}
        for scorer in SCORERS:
            values = np.asarray(metrics[configuration][scorer])
            initial = np.asarray(metrics["initial_12"][scorer])
            summaries[configuration][scorer] = _summarize(values, initial)

    paired_comparisons = {
        "current_vs_cholewa_placement_with_catalogue_score": _paired_exact_gain(
            metrics["current_add_one"]["current_catalogue_sse"],
            metrics["cholewa_add_one"]["current_catalogue_sse"],
            truth_node_clusters,
            seed,
        ),
        "current_vs_cholewa_placement_with_cosine_score": _paired_exact_gain(
            metrics["current_add_one"]["casillas_cosine"],
            metrics["cholewa_add_one"]["casillas_cosine"],
            truth_node_clusters,
            seed + 1,
        ),
        "cosine_vs_catalogue_on_initial_12": _paired_exact_gain(
            metrics["initial_12"]["casillas_cosine"],
            metrics["initial_12"]["current_catalogue_sse"],
            truth_node_clusters,
            seed + 2,
        ),
        "cosine_vs_catalogue_on_current_sensor": _paired_exact_gain(
            metrics["current_add_one"]["casillas_cosine"],
            metrics["current_add_one"]["current_catalogue_sse"],
            truth_node_clusters,
            seed + 3,
        ),
    }

    return {
        "experiment": "paired passive placement and localisation-score comparison",
        "settings": {
            "synthetic_only": True,
            "exact_hydraulic_model": True,
            "truth_magnitudes_lps": [magnitude * 1000 for magnitude in MAGNITUDES_M3_S],
            "catalogue_magnitudes_lps": [magnitude * 1000 for magnitude in MAGNITUDES_M3_S],
            "casillas_reference_magnitude_lps": CASILLAS_REFERENCE_MAGNITUDE_M3_S * 1000,
            "noise_std_m": noise_std_m,
            "replicates": replicates,
            "truth_nodes": nodes,
            "initial_sensor_nodes": sensors,
            "casillas_sensor_placement_implemented": False,
            "paired_noise": "one deterministic noise field shared by every scorer and sensor configuration",
            "cholewa_adaptation": "place at the top-ranked node or nearest accessible node by pipe distance",
            "current_rule": "maximize separation of the closest pair among the three best catalogue fits",
            "rmse_sse_ranking_equivalence": True,
        },
        "trials": len(nodes) * len(MAGNITUDES_M3_S) * replicates,
        "placement": {
            "same_selected_sensor_pct": float(100 * np.mean(same_sensor)),
            "cholewa_selected_sensor_counts": {
                str(node): selected["cholewa"].count(node) for node in sorted(set(selected["cholewa"]))
            },
            "current_selected_sensor_counts": {
                str(node): selected["current"].count(node) for node in sorted(set(selected["current"]))
            },
        },
        "results": summaries,
        "paired_comparisons": paired_comparisons,
        "interpretation_limits": [
            "Casillas cosine uses the supplied or independently selected sensor sets; its placement optimiser is absent.",
            "This is one synthetic network with fixed-flow leaks, an exact model, and on-grid truth.",
            "The Cholewa rule is adapted to one steady-state reading rather than the paper's time-series experiment.",
            "Cosine localisation estimates a node from signature direction and does not estimate leak magnitude.",
        ],
        "casillas_reference_hypotheses": [
            {"node": node, "magnitude_lps": magnitude * 1000} for node, magnitude in reference_hypotheses
        ],
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--replicates", type=int, default=20)
    parser.add_argument("--seed", type=int, default=20260907)
    parser.add_argument("--noise-std-m", type=float, default=0.001)
    args = vars(parser.parse_args())
    try:
        result = run_passive_method_comparison(**args)
    except ValueError as exc:
        parser.error(str(exc))
    print(json.dumps(result, indent=2, sort_keys=True, allow_nan=False))
