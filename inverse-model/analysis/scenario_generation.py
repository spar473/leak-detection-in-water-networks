"""Scenario generation helpers for controlled multi-leak experiments."""

from __future__ import annotations

from typing import Literal

import networkx as nx
import numpy as np


def _cluster_nodes(graph: nx.Graph, seed_node: int, k: int) -> list[int]:
    distances = nx.single_source_shortest_path_length(graph, seed_node)
    ranked = sorted(distances.items(), key=lambda item: item[1])
    return [node for node, _ in ranked[:k]]


def generate_leak_matrix(
    num_samples: int,
    num_nodes: int,
    min_leaks: int,
    max_leaks: int,
    min_leak_rate: float,
    max_leak_rate: float,
    rng: np.random.RandomState,
    sampling: Literal["random", "clustered"] = "random",
    graph: nx.Graph | None = None,
) -> np.ndarray:
    """Generate leak scenarios with controllable leak cardinality and topology mode."""
    if min_leaks <= 0:
        raise ValueError("min_leaks must be >= 1")
    if max_leaks < min_leaks:
        raise ValueError("max_leaks must be >= min_leaks")

    x = np.zeros((num_samples, num_nodes), dtype=float)

    for i in range(num_samples):
        leak_count = int(rng.randint(min_leaks, max_leaks + 1))
        leak_count = min(leak_count, num_nodes)

        if sampling == "clustered" and graph is not None:
            seed_node = int(rng.randint(0, num_nodes))
            leak_nodes = _cluster_nodes(graph, seed_node, leak_count)
        else:
            leak_nodes = rng.choice(num_nodes, size=leak_count, replace=False).tolist()

        leak_rates = rng.uniform(min_leak_rate, max_leak_rate, size=len(leak_nodes))
        x[i, leak_nodes] = leak_rates

    return x
