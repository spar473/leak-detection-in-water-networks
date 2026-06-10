"""Effective-network clustering and reduced inverse solves."""

from __future__ import annotations

from pathlib import Path

import matplotlib.pyplot as plt
import networkx as nx
import numpy as np
import pandas as pd

from .inverse_solvers import solve_all_methods
from .common import NetworkData, euclidean_distance, graph_distance


def _simple_kmeans(points: np.ndarray, n_clusters: int, seed: int, max_iter: int = 100) -> np.ndarray:
    """Small deterministic k-means implementation to avoid heavyweight clustering runtime issues."""
    rng = np.random.default_rng(seed)
    n_clusters = min(max(int(n_clusters), 1), len(points))
    first = int(rng.integers(0, len(points)))
    centres = [points[first]]
    while len(centres) < n_clusters:
        dist2 = np.min(
            np.stack([np.sum((points - centre) ** 2, axis=1) for centre in centres], axis=1),
            axis=1,
        )
        next_idx = int(np.argmax(dist2))
        centres.append(points[next_idx])
    centres_arr = np.asarray(centres, dtype=float)

    labels = np.zeros(len(points), dtype=int)
    for _ in range(max_iter):
        distances = np.stack([np.sum((points - centre) ** 2, axis=1) for centre in centres_arr], axis=1)
        new_labels = np.argmin(distances, axis=1)
        if np.array_equal(new_labels, labels):
            break
        labels = new_labels
        for cid in range(n_clusters):
            members = points[labels == cid]
            if len(members):
                centres_arr[cid] = members.mean(axis=0)
    return labels


def geographic_clusters(network: NetworkData, n_clusters: int, seed: int) -> dict[int, int]:
    """Cluster nodes by stored x/y coordinates."""
    n_clusters = min(max(int(n_clusters), 1), network.num_nodes)
    labels = _simple_kmeans(network.xy, n_clusters, seed)
    return {node: int(labels[network.id_to_index[node]]) for node in network.nodes}


def topology_clusters(network: NetworkData, n_clusters: int, seed: int) -> dict[int, int]:
    """Cluster nodes using greedy topology communities, split/merge to approximate n_clusters."""
    communities = [set(c) for c in nx.community.greedy_modularity_communities(network.graph)]
    while len(communities) < n_clusters:
        largest_idx = int(np.argmax([len(c) for c in communities]))
        largest = list(communities.pop(largest_idx))
        if len(largest) <= 1:
            communities.append(set(largest))
            break
        coords = np.asarray([network.xy[network.id_to_index[n]] for n in largest])
        labels = _simple_kmeans(coords, 2, seed + len(communities))
        communities.extend([{node for node, lab in zip(largest, labels) if lab == value} for value in [0, 1]])
    if len(communities) > n_clusters:
        communities = communities[: n_clusters - 1] + [set().union(*communities[n_clusters - 1 :])]
    mapping: dict[int, int] = {}
    for cid, members in enumerate(communities):
        for node in members:
            mapping[int(node)] = int(cid)
    return mapping


def reduced_matrix(A: np.ndarray, network: NetworkData, node_to_cluster: dict[int, int]) -> tuple[np.ndarray, list[int]]:
    """Aggregate node columns into cluster-level sensitivity columns."""
    cluster_ids = sorted(set(node_to_cluster.values()))
    A_reduced = np.zeros((A.shape[0], len(cluster_ids)), dtype=float)
    for col, cid in enumerate(cluster_ids):
        node_indices = [network.id_to_index[node] for node, cluster in node_to_cluster.items() if cluster == cid]
        A_reduced[:, col] = A[:, node_indices].mean(axis=1)
    return A_reduced, cluster_ids


def run_effective_network_case(
    network: NetworkData,
    A: np.ndarray,
    y: np.ndarray,
    x_true: np.ndarray,
    node_to_cluster: dict[int, int],
    method: str = "Ridge",
) -> dict[str, object]:
    """Solve on clusters, refine inside the top cluster, and compare with full-network solve."""
    A_cluster, cluster_ids = reduced_matrix(A, network, node_to_cluster)
    cluster_solution = solve_all_methods(A_cluster, y)[method].x_hat
    top_cluster = int(cluster_ids[int(np.argmax(np.abs(cluster_solution)))])
    candidate_nodes = [node for node in network.nodes if node_to_cluster[node] == top_cluster]
    candidate_idx = [network.id_to_index[node] for node in candidate_nodes]
    local_solution = solve_all_methods(A[:, candidate_idx], y)[method].x_hat
    refined_node = int(candidate_nodes[int(np.argmax(np.abs(local_solution)))])
    full_solution = solve_all_methods(A, y)[method].x_hat
    full_node = int(network.nodes[int(np.argmax(np.abs(full_solution)))])
    true_node = int(network.nodes[int(np.argmax(x_true))])
    return {
        "method": method,
        "true_node": true_node,
        "top_cluster": top_cluster,
        "refined_node": refined_node,
        "full_node": full_node,
        "refined_graph_error": graph_distance(network, true_node, refined_node),
        "full_graph_error": graph_distance(network, true_node, full_node),
        "refined_euclidean_error": euclidean_distance(network, true_node, refined_node),
        "full_euclidean_error": euclidean_distance(network, true_node, full_node),
        "cluster_solution": cluster_solution,
        "full_solution": full_solution,
        "candidate_nodes": candidate_nodes,
    }


def save_cluster_map(
    network: NetworkData,
    maps: dict[str, dict[int, int]],
    results_dir: Path,
) -> pd.DataFrame:
    """Save node-to-cluster assignments for every clustering method."""
    rows = []
    for method, mapping in maps.items():
        for node, cluster in mapping.items():
            rows.append({"cluster_method": method, "node_id": node, "cluster_id": cluster})
    df = pd.DataFrame(rows)
    df.to_csv(results_dir / "node_to_cluster_map.csv", index=False)
    return df


def plot_clusters(network: NetworkData, node_to_cluster: dict[int, int], out_path: Path, title: str) -> None:
    """Plot effective-network clusters on the topology."""
    pos = {node: tuple(network.xy[network.id_to_index[node]]) for node in network.nodes}
    values = np.asarray([node_to_cluster[node] for node in network.nodes])
    plt.figure(figsize=(8.5, 6.4))
    nx.draw_networkx_edges(network.graph, pos, width=1.1, alpha=0.45, edge_color="#4b5563")
    nx.draw_networkx_nodes(network.graph, pos, node_color=values, cmap="tab20", node_size=80, edgecolors="black", linewidths=0.3)
    plt.title(title)
    plt.axis("equal")
    plt.axis("off")
    plt.tight_layout()
    plt.savefig(out_path, dpi=230)
    plt.close()
