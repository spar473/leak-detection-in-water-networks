"""Topology-aware sensor selection helpers shared by experiment runners."""

from __future__ import annotations

from typing import Literal

import networkx as nx
import numpy as np

SensorStrategy = Literal["random", "high-degree", "centrality", "clustered"]


def network_graph(network) -> nx.Graph:
    """Build a NetworkX graph in contiguous node-index space."""
    graph = nx.Graph()
    graph.add_nodes_from(range(network.num_nodes))
    node_map = {int(node_id): idx for idx, node_id in enumerate(network.nodes)}
    for src, tgt in network.edges:
        graph.add_edge(node_map[int(src)], node_map[int(tgt)])
    return graph


def choose_sensor_nodes(
    network,
    sensor_count: int | None,
    strategy: SensorStrategy | str,
    seed: int,
) -> list[int]:
    """Pick sensor nodes using a repeatable topology-aware strategy."""
    if sensor_count is None or sensor_count <= 0 or sensor_count >= network.num_nodes:
        return list(range(network.num_nodes))

    rng = np.random.RandomState(seed)
    graph = network_graph(network)

    if strategy == "random":
        return sorted(rng.choice(network.num_nodes, size=sensor_count, replace=False).tolist())

    if strategy == "high-degree":
        degree_sorted = sorted(graph.degree, key=lambda item: item[1], reverse=True)
        return sorted([node for node, _ in degree_sorted[:sensor_count]])

    if strategy == "centrality":
        centrality = nx.betweenness_centrality(graph, normalized=True)
        nodes_sorted = sorted(centrality.items(), key=lambda item: item[1], reverse=True)
        return sorted([node for node, _ in nodes_sorted[:sensor_count]])

    if strategy == "clustered":
        degree_sorted = sorted(graph.degree, key=lambda item: item[1], reverse=True)
        seed_node = degree_sorted[0][0] if degree_sorted else 0
        distances = nx.single_source_shortest_path_length(graph, seed_node)
        nodes_sorted = sorted(distances.items(), key=lambda item: item[1])
        return sorted([node for node, _ in nodes_sorted[:sensor_count]])

    raise ValueError(f"Unknown sensor strategy: {strategy}")
