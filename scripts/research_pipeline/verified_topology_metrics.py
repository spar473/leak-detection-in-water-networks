"""Per-case metrics for the numerically verified topology-prior replication."""

from __future__ import annotations

from typing import Any, cast

import numpy as np
import pandas as pd
from scipy.optimize import linear_sum_assignment


def stable_ranking(scores: np.ndarray, *, exclude_node: int = 0) -> np.ndarray:
    """Rank absolute coefficient magnitude with deterministic node-index ties."""
    scores = np.asarray(scores, dtype=np.float64)
    nodes = np.arange(len(scores), dtype=int)
    order = np.lexsort((nodes, -np.abs(scores)))
    return order[order != exclude_node]


def _safe_correlation(left: np.ndarray, right: np.ndarray) -> float:
    if len(left) < 2 or np.std(left) == 0 or np.std(right) == 0:
        return float("nan")
    return float(np.corrcoef(left, right)[0, 1])


def case_metrics(
    truth: np.ndarray,
    prediction: np.ndarray,
    graph_distances: np.ndarray,
    geographic_distances: np.ndarray,
    laplacian: np.ndarray,
    active_nodes: list[int],
    *,
    support_threshold: float = 1e-8,
) -> dict[str, Any]:
    """Compute localisation, support, mass, reconstruction, and burden metrics."""
    truth = np.asarray(truth, dtype=np.float64)
    prediction = np.asarray(prediction, dtype=np.float64)
    if truth.shape != prediction.shape:
        raise ValueError("Truth and prediction must use the same full-node space.")
    true_nodes = np.flatnonzero(truth > support_threshold).astype(int)
    if not len(true_nodes):
        raise ValueError("At least one true leak is required.")
    ranking = stable_ranking(prediction)
    rank_lookup = {int(node): rank + 1 for rank, node in enumerate(ranking)}
    true_ranks = np.asarray([rank_lookup[int(node)] for node in true_nodes], dtype=int)
    top = int(ranking[0])
    top_graph_distance = float(np.min(graph_distances[top, true_nodes]))
    top_geographic_distance = (
        float(np.min(geographic_distances[top, true_nodes]))
        if geographic_distances.size
        else float("nan")
    )

    leak_count = len(true_nodes)
    predicted_known = ranking[:leak_count]
    cost = graph_distances[np.ix_(predicted_known, true_nodes)]
    predicted_assignment, truth_assignment = linear_sum_assignment(cost)
    matched = cost[predicted_assignment, truth_assignment]

    truth_set = set(true_nodes.tolist())
    predicted_support = set(np.flatnonzero(np.abs(prediction) > support_threshold).tolist()) - {0}
    intersection = truth_set & predicted_support
    precision = len(intersection) / len(predicted_support) if predicted_support else 0.0
    recall = len(intersection) / len(truth_set)
    f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0

    positive = np.clip(prediction, 0.0, None)
    positive[0] = 0.0
    total_mass = float(np.sum(positive))
    minimum_distance = np.min(graph_distances[:, true_nodes], axis=1)

    def mass_at(max_hops: int) -> float:
        return float(np.sum(positive[minimum_distance <= max_hops]))

    mass_zero = mass_at(0)
    mass_one = mass_at(1)
    mass_two = mass_at(2)
    mass_outside_two = float(np.sum(positive[minimum_distance > 2]))
    active_prediction = prediction[np.asarray(active_nodes, dtype=int)]
    if laplacian.shape != (len(active_nodes), len(active_nodes)):
        raise ValueError("Laplacian must match active-node prediction space.")
    roughness = float(active_prediction @ laplacian @ active_prediction)
    if total_mass > 0:
        probabilities = positive[positive > 0] / total_mass
        entropy = float(-np.sum(probabilities * np.log(probabilities)))
        normalised_entropy = entropy / np.log(len(active_nodes)) if len(active_nodes) > 1 else 0.0
        concentration = float(np.sum(probabilities**2))
    else:
        normalised_entropy = 0.0
        concentration = 0.0
    positive_l2 = float(np.linalg.norm(positive))
    effective_support = (total_mass / positive_l2) ** 2 if positive_l2 > 0 else 0.0

    true_mass = float(np.sum(truth))
    false_positive_mass = float(np.sum(positive[[node not in truth_set for node in range(len(truth))]]))
    missed_true_mass = float(np.sum(np.maximum(truth[true_nodes] - positive[true_nodes], 0.0)))
    reconstruction_delta = prediction - truth
    inspection_half_index = max(0, int(np.ceil(0.5 * leak_count)) - 1)

    return {
        "leak_count": leak_count,
        "true_nodes": ";".join(map(str, true_nodes.tolist())),
        "predicted_top_nodes": ";".join(map(str, ranking[: max(5, leak_count)].tolist())),
        "top_1_node": top,
        "top_1_any_hit": float(top in truth_set),
        "top_1_graph_distance": top_graph_distance,
        "top_1_geographic_distance_m": top_geographic_distance,
        "within_1_hop": float(top_graph_distance <= 1),
        "within_2_hop": float(top_graph_distance <= 2),
        "top_1_complete_support": float(truth_set.issubset(set(ranking[:1]))),
        "top_3_complete_support": float(truth_set.issubset(set(ranking[:3]))),
        "top_5_complete_support": float(truth_set.issubset(set(ranking[:5]))),
        "known_count_top_k_complete_support": float(
            truth_set.issubset(set(predicted_known.tolist()))
        ),
        "mean_matched_graph_distance": float(np.mean(matched)),
        "set_matching_graph_distance": float(np.sum(matched)),
        "worst_matched_graph_distance": float(np.max(matched)),
        "exact_support_recovery": float(predicted_support == truth_set),
        "partial_support_recovery": recall,
        "support_precision": precision,
        "support_recall": recall,
        "support_f1": f1,
        "support_size": len(predicted_support),
        "effective_support_size": float(effective_support),
        "reconstruction_l1_error": float(np.linalg.norm(reconstruction_delta, ord=1)),
        "reconstruction_l2_error": float(np.linalg.norm(reconstruction_delta)),
        "coefficient_correlation": _safe_correlation(truth, prediction),
        "true_leak_mass": true_mass,
        "total_recovered_positive_mass": total_mass,
        "leak_mass_bias": total_mass - true_mass,
        "false_positive_mass": false_positive_mass,
        "missed_true_leak_mass": missed_true_mass,
        "mass_at_true_nodes": mass_zero,
        "mass_within_1_hop": mass_one,
        "mass_within_2_hops": mass_two,
        "mass_outside_2_hops": mass_outside_two,
        "fraction_mass_at_true_nodes": mass_zero / total_mass if total_mass > 0 else 0.0,
        "fraction_mass_within_1_hop": mass_one / total_mass if total_mass > 0 else 0.0,
        "fraction_mass_within_2_hops": mass_two / total_mass if total_mass > 0 else 0.0,
        "fraction_mass_outside_2_hops": mass_outside_two / total_mass if total_mass > 0 else 0.0,
        "graph_roughness": roughness,
        "normalised_positive_mass_entropy": normalised_entropy,
        "positive_mass_concentration": concentration,
        "true_leak_ranks": ";".join(map(str, true_ranks.tolist())),
        "inspection_nodes_to_first_true": int(np.min(true_ranks)),
        "inspection_nodes_to_all_true": int(np.max(true_ranks)),
        "candidate_burden": len(active_nodes),
        "inspection_set_size_at_50_percent_recall": int(
            np.sort(true_ranks)[inspection_half_index]
        ),
        "inspection_set_size_at_100_percent_recall": int(np.max(true_ranks)),
    }


def aggregate_case_metrics(frame: pd.DataFrame) -> dict[str, float | int]:
    """Aggregate numeric per-case metrics without treating rows as clusters."""
    if frame.empty:
        return {"sample_count": 0}
    numeric = frame.select_dtypes(include=[np.number, "bool"])
    result: dict[str, float | int] = {"sample_count": int(len(frame))}
    for column in numeric.columns:
        if column in {"scenario_index", "parent_scenario_index", "component_index"}:
            continue
        series = cast(pd.Series, numeric[column])
        result[f"mean_{column}"] = float(cast(Any, series.mean()))
        result[f"median_{column}"] = float(cast(Any, series.median()))
    return result
