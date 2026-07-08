"""Shared metrics and uncertainty helpers for localisation benchmarks."""

from __future__ import annotations

from collections.abc import Callable

import numpy as np

from .common import NetworkData, graph_distance, haversine_m


def mean_confidence_interval(
    values: np.ndarray,
    *,
    confidence: float = 0.95,
    n_resamples: int = 2_000,
    seed: int = 42,
    clusters: np.ndarray | None = None,
) -> tuple[float, float, float]:
    """Return a deterministic percentile bootstrap CI.

    When ``clusters`` is supplied, whole clusters (normally simulation seeds)
    are resampled. This preserves within-seed dependence instead of treating
    every generated case as an independent experiment.
    """
    raw_sample = np.asarray(values, dtype=float)
    finite = np.isfinite(raw_sample)
    sample = raw_sample[finite]
    if sample.size == 0:
        return float("nan"), float("nan"), float("nan")
    mean = float(np.mean(sample))
    cluster_values: np.ndarray | None = None
    unique_clusters: np.ndarray | None = None
    if clusters is not None:
        raw_clusters = np.asarray(clusters)
        if raw_clusters.shape != raw_sample.shape:
            raise ValueError("clusters must have the same shape as values")
        cluster_values = raw_clusters[finite]
        unique_clusters = np.unique(cluster_values)
        if unique_clusters.size == 0:
            raise ValueError("clusters must contain at least one finite observation")
    effective_sample_size = sample.size if unique_clusters is None else unique_clusters.size
    if effective_sample_size == 1 or n_resamples <= 0:
        return mean, mean, mean
    rng = np.random.default_rng(seed)
    bootstrap_means = np.empty(n_resamples, dtype=float)
    for i in range(n_resamples):
        if unique_clusters is None or cluster_values is None:
            resample = rng.choice(sample, size=sample.size, replace=True)
        else:
            selected = rng.choice(unique_clusters, size=unique_clusters.size, replace=True)
            resample = np.concatenate([sample[cluster_values == cluster] for cluster in selected])
        bootstrap_means[i] = float(np.mean(resample))
    alpha = (1.0 - confidence) / 2.0
    low, high = np.quantile(bootstrap_means, [alpha, 1.0 - alpha])
    return mean, float(low), float(high)


def _nearest_true(
    true_indices: np.ndarray,
    pred_index: int,
    distance: Callable[[int, int], float],
) -> tuple[int, float]:
    candidates = [(int(index), float(distance(int(index), pred_index))) for index in true_indices]
    return min(candidates, key=lambda item: (item[1], item[0]))


def evaluate_localisation(
    network: NetworkData,
    x_true: np.ndarray,
    x_hat: np.ndarray,
    eligible_indices: list[int] | np.ndarray | None = None,
) -> dict[str, object]:
    """Evaluate a prediction against every true leak, including multi-leak cases."""
    true_indices = np.flatnonzero(np.asarray(x_true) > 1e-12)
    if true_indices.size == 0:
        raise ValueError("x_true must contain at least one leak")
    if eligible_indices is None:
        eligible = np.arange(len(x_hat), dtype=int)
    else:
        eligible = np.asarray(sorted(set(map(int, eligible_indices))), dtype=int)
        if eligible.size == 0 or np.any(eligible < 0) or np.any(eligible >= len(x_hat)):
            raise ValueError("eligible_indices must contain valid node indices")
        if not set(map(int, true_indices)).issubset(set(map(int, eligible))):
            raise ValueError("Every true leak must be included in eligible_indices")
    ranking = eligible[np.argsort(-np.abs(np.asarray(x_hat)[eligible]), kind="stable")]
    pred_index = int(ranking[0])
    pred_node = int(network.nodes[pred_index])
    true_index_set = set(map(int, true_indices))
    true_nodes = [int(network.nodes[index]) for index in true_indices]

    nearest_graph_index, nearest_graph = _nearest_true(
        true_indices,
        pred_index,
        lambda true_idx, predicted_idx: graph_distance(
            network,
            int(network.nodes[true_idx]),
            int(network.nodes[predicted_idx]),
        ),
    )
    _, nearest_geo = _nearest_true(
        true_indices,
        pred_index,
        lambda true_idx, predicted_idx: haversine_m(
            network,
            int(network.nodes[true_idx]),
            int(network.nodes[predicted_idx]),
        ),
    )
    leak_count = len(true_index_set)
    predicted_set = set(map(int, ranking[:leak_count]))
    predicted_support = set(map(int, eligible[np.abs(np.asarray(x_hat)[eligible]) > 1e-12]))

    def hit(k: int) -> int:
        return int(bool(true_index_set.intersection(map(int, ranking[: min(k, ranking.size)]))))

    return {
        "true_leak_nodes": ";".join(map(str, true_nodes)),
        "nearest_true_node": int(network.nodes[nearest_graph_index]),
        "predicted_top_node": pred_node,
        "top_1_hit": hit(1),
        "top_3_hit": hit(3),
        "top_5_hit": hit(5),
        "exact_leak_set_hit": int(predicted_set == true_index_set),
        "support_exact_leak_set_hit": int(predicted_support == true_index_set),
        "predicted_leak_count": len(predicted_support),
        "leak_count_correct": int(len(predicted_support) == leak_count),
        "graph_distance_error": nearest_graph,
        "geographic_distance_error_m": nearest_geo,
    }
