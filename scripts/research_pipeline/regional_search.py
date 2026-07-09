"""Hierarchical regional leak search."""

from __future__ import annotations

import itertools
from pathlib import Path

import matplotlib.pyplot as plt
import networkx as nx
import numpy as np

from .effective_network import geographic_clusters, reduced_matrix
from .inverse_solvers import solve_all_methods
from .common import NetworkData


def _candidate_solution(A: np.ndarray, candidate_idx: list[int], coeffs: np.ndarray) -> np.ndarray:
    x = np.zeros(A.shape[1], dtype=float)
    x[np.asarray(candidate_idx, dtype=int)] = coeffs
    return x


def _combination_search(
    A: np.ndarray,
    y: np.ndarray,
    candidate_nodes: list[int],
    candidate_idx: list[int],
    shortlist_nodes: list[int],
    max_leaks: int,
) -> tuple[int, list[dict[str, object]]]:
    """Try small leak combinations inside one cluster and rank by residual."""
    rows: list[dict[str, object]] = []
    shortlist_idx = [candidate_idx[candidate_nodes.index(node)] for node in shortlist_nodes]
    for leak_count in range(1, max(1, int(max_leaks)) + 1):
        for combo_nodes, combo_idx in zip(
            itertools.combinations(shortlist_nodes, leak_count),
            itertools.combinations(shortlist_idx, leak_count),
        ):
            A_sub = A[:, list(combo_idx)]
            coeffs = np.linalg.lstsq(A_sub, y, rcond=None)[0]
            coeffs = np.clip(coeffs, 0.0, None)
            residual = float(np.linalg.norm(A_sub @ coeffs - y))
            rows.append(
                {
                    "strategy": "combinatorial_check",
                    "nodes": ";".join(map(str, combo_nodes)),
                    "leak_count": int(leak_count),
                    "residual_norm": residual,
                    "score": float(-residual),
                    "winner_node": int(combo_nodes[int(np.argmax(np.abs(coeffs)))]) if len(combo_nodes) else -1,
                }
            )
    rows = sorted(rows, key=lambda row: float(row["residual_norm"]))
    winner = int(rows[0]["winner_node"]) if rows else int(candidate_nodes[0])
    return winner, rows


def within_cluster_search(
    network: NetworkData,
    A: np.ndarray,
    y: np.ndarray,
    candidate_nodes: list[int],
    solver_type: str = "Ridge",
    max_leaks: int = 2,
    shortlist_size: int = 12,
    resample_repeats: int = 50,
    resample_noise_fraction: float = 0.01,
    seed: int = 42,
) -> dict[str, object]:
    """
    Search inside a selected region using local solvers, combinations, and resampling.

    The goal is not to invent new information, but to test whether a suspected
    cluster contains a stable, defensible node-level candidate.
    """
    if not candidate_nodes:
        raise ValueError("candidate_nodes cannot be empty")

    rng = np.random.default_rng(seed)
    candidate_idx = [network.id_to_index[node] for node in candidate_nodes]
    A_local = A[:, candidate_idx]
    local_results = solve_all_methods(A_local, y)
    local_solution = local_results[solver_type].x_hat
    local_order = np.argsort(-np.abs(local_solution))
    local_pred = int(candidate_nodes[int(local_order[0])])
    shortlist = [int(candidate_nodes[int(i)]) for i in local_order[: min(shortlist_size, len(candidate_nodes))]]

    trial_rows: list[dict[str, object]] = []
    for method, result in local_results.items():
        winner = int(candidate_nodes[int(np.argmax(np.abs(result.x_hat)))])
        trial_rows.append(
            {
                "strategy": "local_solver",
                "method": method,
                "nodes": str(winner),
                "leak_count": 1,
                "residual_norm": float(result.residual_norm),
                "score": float(np.max(np.abs(result.x_hat))),
                "winner_node": winner,
            }
        )

    combo_pred, combo_rows = _combination_search(A, y, candidate_nodes, candidate_idx, shortlist, max_leaks)
    trial_rows.extend(combo_rows[: min(100, len(combo_rows))])

    votes: dict[int, int] = {node: 0 for node in candidate_nodes}
    noise_scale = resample_noise_fraction * max(float(np.std(y)), 1e-12)
    repeats = max(0, int(resample_repeats))
    for _ in range(repeats):
        y_resampled = y + rng.normal(0.0, noise_scale, size=y.shape)
        resampled = solve_all_methods(A_local, y_resampled)[solver_type].x_hat
        node = int(candidate_nodes[int(np.argmax(np.abs(resampled)))])
        votes[node] = votes.get(node, 0) + 1
    resample_pred = max(votes.items(), key=lambda item: (item[1], -item[0]))[0] if votes else local_pred
    vote_total = max(sum(votes.values()), 1)
    resample_confidence = float(votes.get(resample_pred, 0) / vote_total)
    trial_rows.append(
        {
            "strategy": "resample_vote",
            "method": solver_type,
            "nodes": str(resample_pred),
            "leak_count": 1,
            "residual_norm": float("nan"),
            "score": resample_confidence,
            "winner_node": int(resample_pred),
        }
    )

    preferred = combo_pred if combo_rows and float(combo_rows[0]["residual_norm"]) <= float(local_results[solver_type].residual_norm) else local_pred
    if resample_confidence >= 0.5 and resample_pred in {preferred, combo_pred, local_pred}:
        preferred = int(resample_pred)

    return {
        "pred_node": int(preferred),
        "local_pred_node": int(local_pred),
        "combo_pred_node": int(combo_pred),
        "resample_pred_node": int(resample_pred),
        "resample_confidence": resample_confidence,
        "candidate_nodes": candidate_nodes,
        "shortlist_nodes": shortlist,
        "local_solution": _candidate_solution(A, candidate_idx, local_solution),
        "trial_rows": trial_rows,
    }


def regional_search(
    network: NetworkData,
    A: np.ndarray,
    y: np.ndarray,
    n_clusters: int = 8,
    top_k: int = 2,
    max_depth: int = 2,
    min_region_size: int = 4,
    solver_type: str = "Ridge",
    within_cluster_max_leaks: int = 2,
    within_cluster_shortlist_size: int = 12,
    resample_repeats: int = 50,
    resample_noise_fraction: float = 0.01,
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

    local = within_cluster_search(
        network,
        A,
        y,
        candidate_nodes,
        solver_type=solver_type,
        max_leaks=within_cluster_max_leaks,
        shortlist_size=within_cluster_shortlist_size,
        resample_repeats=resample_repeats,
        resample_noise_fraction=resample_noise_fraction,
        seed=seed + 10_000,
    )
    pred_node = int(local["pred_node"])
    return {
        "pred_node": pred_node,
        "candidate_nodes": candidate_nodes,
        "steps": steps,
        "solver_type": solver_type,
        "within_cluster": local,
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
