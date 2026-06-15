"""Hierarchical regional leak search."""

from __future__ import annotations

from pathlib import Path

import matplotlib.pyplot as plt
import networkx as nx
import numpy as np

from .effective_network import geographic_clusters, reduced_matrix
from .inverse_solvers import solve_all_methods
from .common import NetworkData


def regional_search(
    network: NetworkData,
    A: np.ndarray,
    y: np.ndarray,
    n_clusters: int = 8,
    top_k: int = 2,
    max_depth: int = 2,
    min_region_size: int = 4,
    solver_type: str = "Ridge",
    seed: int = 42,
) -> dict[str, object]:
    """Run coarse-to-fine inverse search over regions."""
    candidate_nodes = list(network.nodes)
    steps = []
    selected_regions: list[int] = []

    for depth in range(max_depth):
        sub_network = network
        mapping_all = geographic_clusters(sub_network, min(n_clusters, len(candidate_nodes)), seed + depth)
        active_clusters = sorted({mapping_all[node] for node in candidate_nodes})
        remapped = {node: cid for node, cid in mapping_all.items() if node in candidate_nodes}
        A_cluster, cluster_ids = reduced_matrix(A, network, remapped)
        solution = solve_all_methods(A_cluster, y)[solver_type].x_hat
        ranked_cluster_cols = np.argsort(-np.abs(solution))[: max(1, min(top_k, len(solution)))]
        selected_regions = [int(cluster_ids[col]) for col in ranked_cluster_cols]
        next_nodes = [node for node in candidate_nodes if remapped[node] in selected_regions]
        steps.append(
            {
                "depth": depth,
                "candidate_count": len(candidate_nodes),
                "cluster_count": len(active_clusters),
                "selected_regions": selected_regions,
                "selected_node_count": len(next_nodes),
            }
        )
        candidate_nodes = next_nodes
        if len(candidate_nodes) <= min_region_size:
            break

    candidate_idx = [network.id_to_index[node] for node in candidate_nodes]
    local_solution = solve_all_methods(A[:, candidate_idx], y)[solver_type].x_hat
    pred_node = int(candidate_nodes[int(np.argmax(np.abs(local_solution)))])
    return {
        "pred_node": pred_node,
        "candidate_nodes": candidate_nodes,
        "steps": steps,
        "solver_type": solver_type,
    }


def plot_regional_search(network: NetworkData, result: dict[str, object], true_node: int, out_path: Path, title: str) -> None:
    """Plot final regional-search candidates and prediction."""
    pos = {node: tuple(network.xy[network.id_to_index[node]]) for node in network.nodes}
    candidate_nodes = set(result["candidate_nodes"])
    pred_node = int(result["pred_node"])
    colors = ["#f59e0b" if node in candidate_nodes else "#d1d5db" for node in network.nodes]
    plt.figure(figsize=(8.5, 6.4))
    nx.draw_networkx_edges(network.graph, pos, width=1.0, alpha=0.35, edge_color="#6b7280")
    nx.draw_networkx_nodes(network.graph, pos, node_color=colors, node_size=70, edgecolors="black", linewidths=0.25)
    nx.draw_networkx_nodes(network.graph, pos, nodelist=[true_node], node_color="#16a34a", node_shape="*", node_size=260, label="True leak")
    nx.draw_networkx_nodes(network.graph, pos, nodelist=[pred_node], node_color="#dc2626", node_shape="X", node_size=190, label="Regional prediction")
    plt.legend(loc="best")
    plt.title(title)
    plt.axis("equal")
    plt.axis("off")
    plt.tight_layout()
    plt.savefig(out_path, dpi=230)
    plt.close()
