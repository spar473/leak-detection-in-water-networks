"""Regional/effective-network inverse modelling analysis."""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import time
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Iterable

os.environ.setdefault("MPLCONFIGDIR", "/tmp/p4p-matplotlib-cache")

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import networkx as nx
import numpy as np
import pandas as pd

from .common import NetworkData, euclidean_distance, graph_distance, haversine_m, load_network_data
from .effective_network import _simple_kmeans, geographic_clusters, topology_clusters
from .ols_instability_analysis import selected_sample_indices
from .research_analysis import (
    ensure_output_dir,
    fail_missing,
    load_scenario_arrays,
    parse_int_list,
    solve_lasso,
    solve_nnls_batch,
    solve_ridge,
    write_json,
)


DEFAULT_GROUPINGS = ("topology", "geographic", "sensor_voronoi", "sensitivity", "hybrid")
DEFAULT_SOLVERS = ("ridge", "lasso", "nnls")
DEFAULT_AGGREGATIONS = ("mean", "sum")
TOP_REGION_KS = (1, 2, 3)
TOP_NODE_KS = (1, 3, 5)


def _git_info(root: Path) -> dict[str, str | None]:
    info: dict[str, str | None] = {"branch": None, "commit": None}
    try:
        info["branch"] = subprocess.check_output(["git", "rev-parse", "--abbrev-ref", "HEAD"], cwd=root, text=True, stderr=subprocess.DEVNULL).strip()
        info["commit"] = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=root, text=True, stderr=subprocess.DEVNULL).strip()
    except Exception:
        pass
    return info


def parse_cluster_counts(text: str, num_nodes: int) -> list[int]:
    counts = []
    for item in str(text).split(","):
        item = item.strip().lower()
        if not item:
            continue
        if item == "sqrt":
            counts.append(int(round(np.sqrt(num_nodes))))
        else:
            counts.append(int(item))
    return sorted({max(2, min(num_nodes, count)) for count in counts})


def _normalise_features(values: np.ndarray) -> np.ndarray:
    arr = np.asarray(values, dtype=float)
    if arr.ndim == 1:
        arr = arr.reshape(-1, 1)
    mins = np.nanmin(arr, axis=0, keepdims=True)
    maxs = np.nanmax(arr, axis=0, keepdims=True)
    span = np.where(maxs - mins > 1e-12, maxs - mins, 1.0)
    out = (arr - mins) / span
    return np.nan_to_num(out, nan=0.0, posinf=0.0, neginf=0.0)


def _canonical_mapping(mapping: dict[int, int]) -> dict[int, int]:
    unique = {cid: idx for idx, cid in enumerate(sorted(set(mapping.values())))}
    return {int(node): int(unique[cid]) for node, cid in mapping.items()}


def sensor_voronoi_clusters(network: NetworkData, sensor_nodes: list[int], n_clusters: int, seed: int) -> dict[int, int]:
    """Assign nodes to nearest sensor-seeded anchors."""
    rng = np.random.default_rng(seed)
    valid_sensors = [int(s) for s in sensor_nodes if int(s) in network.graph]
    if not valid_sensors:
        valid_sensors = [network.nodes[0]]
    anchors = list(dict.fromkeys(valid_sensors))
    degree = dict(network.graph.degree())
    while len(anchors) < n_clusters:
        best_node = None
        best_score = -np.inf
        for node in network.nodes:
            if node in anchors:
                continue
            distances = []
            for anchor in anchors:
                try:
                    distances.append(nx.shortest_path_length(network.graph, node, anchor, weight="weight"))
                except Exception:
                    distances.append(float(network.num_nodes))
            score = min(distances) + 0.01 * degree.get(node, 0) + float(rng.normal(0.0, 1e-7))
            if score > best_score:
                best_node = node
                best_score = score
        anchors.append(int(best_node))
    anchors = anchors[:n_clusters]
    mapping = {}
    for node in network.nodes:
        distances = []
        for anchor in anchors:
            try:
                distances.append(nx.shortest_path_length(network.graph, node, anchor, weight="weight"))
            except Exception:
                distances.append(float("inf"))
        mapping[int(node)] = int(np.argmin(distances))
    return _canonical_mapping(mapping)


def sensitivity_signature_clusters(A: np.ndarray, network: NetworkData, n_clusters: int, seed: int) -> dict[int, int]:
    """Cluster nodes by normalised sensitivity-column signatures."""
    norms = np.linalg.norm(A, axis=0)
    scaled = A.T / np.where(norms[:, None] > 1e-12, norms[:, None], 1.0)
    features = np.column_stack([scaled, _normalise_features(norms)])
    labels = _simple_kmeans(features, n_clusters, seed)
    return _canonical_mapping({node: int(labels[network.id_to_index[node]]) for node in network.nodes})


def hybrid_clusters(A: np.ndarray, network: NetworkData, n_clusters: int, seed: int) -> dict[int, int]:
    norms = np.linalg.norm(A, axis=0)
    scaled = A.T / np.where(norms[:, None] > 1e-12, norms[:, None], 1.0)
    features = np.column_stack([_normalise_features(network.xy), scaled, _normalise_features(norms)])
    labels = _simple_kmeans(features, n_clusters, seed)
    return _canonical_mapping({node: int(labels[network.id_to_index[node]]) for node in network.nodes})


def make_region_groupings(
    network: NetworkData,
    A: np.ndarray,
    sensor_nodes: list[int],
    cluster_counts: Iterable[int],
    methods: Iterable[str],
    seed: int,
) -> dict[tuple[str, int], dict[int, int]]:
    """Create all requested node-to-region mappings."""
    out: dict[tuple[str, int], dict[int, int]] = {}
    requested = [m.strip().lower() for m in methods if m.strip()]
    for count in cluster_counts:
        if "topology" in requested:
            out[("topology", int(count))] = _canonical_mapping(topology_clusters(network, int(count), seed + count))
        if "geographic" in requested:
            out[("geographic", int(count))] = _canonical_mapping(geographic_clusters(network, int(count), seed + 11 * count))
        if "sensor_voronoi" in requested:
            out[("sensor_voronoi", int(count))] = sensor_voronoi_clusters(network, sensor_nodes, int(count), seed + 17 * count)
        if "sensitivity" in requested:
            out[("sensitivity", int(count))] = sensitivity_signature_clusters(A, network, int(count), seed + 23 * count)
        if "hybrid" in requested:
            out[("hybrid", int(count))] = hybrid_clusters(A, network, int(count), seed + 31 * count)
    return out


def build_reduced_sensitivity_matrix(
    A: np.ndarray,
    network: NetworkData,
    node_to_region: dict[int, int],
    aggregation: str = "mean",
) -> tuple[np.ndarray, list[int], dict[int, list[int]]]:
    """Aggregate node sensitivity columns into region columns using mean or sum."""
    aggregation = aggregation.lower()
    if aggregation not in {"mean", "sum"}:
        raise ValueError(f"Unknown aggregation: {aggregation}")
    region_ids = sorted(set(node_to_region.values()))
    members = {region_id: [node for node, region in node_to_region.items() if region == region_id] for region_id in region_ids}
    A_region = np.zeros((A.shape[0], len(region_ids)), dtype=float)
    for col, region_id in enumerate(region_ids):
        idx = [network.id_to_index[node] for node in members[region_id]]
        if aggregation == "sum":
            A_region[:, col] = A[:, idx].sum(axis=1)
        else:
            A_region[:, col] = A[:, idx].mean(axis=1)
    return A_region, region_ids, members


def _solve_ridge_fast(A: np.ndarray, y: np.ndarray, alpha: float) -> np.ndarray:
    """Batch non-negative Ridge with a smaller inverse for underdetermined cases."""
    single = y.ndim == 1
    y2 = y.reshape(1, -1) if single else y
    if A.shape[1] > A.shape[0]:
        lhs = A @ A.T + float(alpha) * np.eye(A.shape[0])
        transform = A.T @ np.linalg.pinv(lhs)
    else:
        lhs = A.T @ A + float(alpha) * np.eye(A.shape[1])
        transform = np.linalg.pinv(lhs) @ A.T
    x = y2 @ transform.T
    x = np.clip(x, 0.0, None)
    return x[0] if single else x


def _solve_batch(A: np.ndarray, y: np.ndarray, solver: str, ridge_alpha: float, lasso_alpha: float) -> np.ndarray:
    solver = solver.lower()
    if solver == "ridge":
        return _solve_ridge_fast(A, y, ridge_alpha)
    if solver == "lasso":
        return solve_lasso(A, y, lasso_alpha, non_negative=True)
    if solver == "nnls":
        return solve_nnls_batch(A, y)
    raise ValueError(f"Unknown solver: {solver}")


def _top_indices(values: np.ndarray, k: int) -> list[int]:
    return np.argsort(-np.abs(values))[: max(1, min(int(k), len(values)))].astype(int).tolist()


def _true_nodes(truth: np.ndarray, node_ids: list[int]) -> list[int]:
    return [int(node_ids[i]) for i in np.where(truth > 1e-8)[0]]


def _graph_error(network: NetworkData, true_nodes: list[int], pred_nodes: list[int]) -> float:
    if not true_nodes or not pred_nodes:
        return float("nan")
    vals = []
    for true_node in true_nodes:
        distances = [graph_distance(network, true_node, pred_node) for pred_node in pred_nodes]
        finite = [d for d in distances if np.isfinite(d)]
        vals.append(min(finite) if finite else float("inf"))
    return float(np.mean(vals))


def _euclidean_error(network: NetworkData, true_nodes: list[int], pred_nodes: list[int]) -> float:
    if not true_nodes or not pred_nodes:
        return float("nan")
    return float(np.mean([min(euclidean_distance(network, true_node, pred_node) for pred_node in pred_nodes) for true_node in true_nodes]))


def _geo_error(network: NetworkData, true_nodes: list[int], pred_nodes: list[int]) -> float:
    if not true_nodes or not pred_nodes:
        return float("nan")
    return float(np.mean([min(haversine_m(network, true_node, pred_node) for pred_node in pred_nodes) for true_node in true_nodes]))


def _region_rank(true_regions: set[int], ranked_regions: list[int]) -> int:
    ranks = [rank + 1 for rank, region in enumerate(ranked_regions) if region in true_regions]
    return int(min(ranks)) if ranks else 0


def _node_topk_hits(true_nodes: list[int], pred_nodes_ranked: list[int]) -> dict[str, int]:
    true_set = set(true_nodes)
    out = {}
    for k in TOP_NODE_KS:
        pred = set(pred_nodes_ranked[:k])
        out[f"node_top{k}_any_hit"] = int(bool(true_set & pred)) if true_set else 0
        out[f"node_top{k}_all_hit"] = int(true_set.issubset(pred)) if true_set else 0
    return out


def _region_topk_hits(true_regions: set[int], ranked_regions: list[int]) -> dict[str, int]:
    out = {}
    for k in TOP_REGION_KS:
        pred = set(ranked_regions[:k])
        out[f"region_top{k}_any_hit"] = int(bool(true_regions & pred)) if true_regions else 0
        out[f"region_top{k}_all_hit"] = int(true_regions.issubset(pred)) if true_regions else 0
    return out


def _failure_mode(true_regions: set[int], selected_regions: set[int], node_hits: dict[str, int], region_rank: int, leak_region_pattern: str) -> str:
    if not true_regions & selected_regions:
        return "wrong_region"
    if node_hits.get("node_top3_all_hit", 0):
        return f"success_{leak_region_pattern}"
    if true_regions.issubset(selected_regions):
        return "correct_region_wrong_node"
    if region_rank in {2, 3}:
        return "true_region_ranked_second_or_third"
    return "partial_region_hit"


def _solve_local_candidate(
    A: np.ndarray,
    y_row: np.ndarray,
    candidate_indices: list[int],
    solver: str,
    ridge_alpha: float,
    lasso_alpha: float,
) -> np.ndarray:
    x = np.zeros(A.shape[1], dtype=float)
    if not candidate_indices:
        return x
    local = _solve_batch(A[:, candidate_indices], y_row, solver, ridge_alpha, lasso_alpha)
    local = np.asarray(local, dtype=float).reshape(-1)
    for idx, value in zip(candidate_indices, local):
        x[idx] = value
    return x


def direct_prediction_table(
    network: NetworkData,
    A: np.ndarray,
    y: np.ndarray,
    x_true: np.ndarray,
    node_ids: list[int],
    solvers: Iterable[str],
    ridge_alpha: float,
    lasso_alpha: float,
) -> tuple[dict[str, np.ndarray], pd.DataFrame]:
    """Compute direct full-network baselines."""
    predictions = {solver: _solve_batch(A, y, solver, ridge_alpha, lasso_alpha) for solver in solvers}
    rows = []
    for solver, pred in predictions.items():
        for sample_idx, (truth, x_hat) in enumerate(zip(x_true, pred)):
            true_nodes = _true_nodes(truth, node_ids)
            pred_nodes = [int(node_ids[i]) for i in _top_indices(x_hat, 5)]
            hits = _node_topk_hits(true_nodes, pred_nodes)
            rows.append(
                {
                    "solver": solver,
                    "sample_id": sample_idx,
                    "direct_graph_error": _graph_error(network, true_nodes, pred_nodes[: max(1, len(true_nodes))]),
                    "direct_euclidean_error": _euclidean_error(network, true_nodes, pred_nodes[: max(1, len(true_nodes))]),
                    "direct_residual_norm": float(np.linalg.norm(A @ x_hat - y[sample_idx])),
                    **{f"direct_{k}": v for k, v in hits.items()},
                }
            )
    return predictions, pd.DataFrame(rows)


def evaluate_regional_config(
    network: NetworkData,
    A: np.ndarray,
    y: np.ndarray,
    x_true: np.ndarray,
    node_ids: list[int],
    sample_ids: list[int],
    node_to_region: dict[int, int],
    grouping_method: str,
    cluster_count: int,
    aggregation: str,
    solver: str,
    ridge_alpha: float,
    lasso_alpha: float,
    top_region_count: int,
    direct_metrics: pd.DataFrame,
) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """Evaluate one regional grouping/aggregation/solver combination."""
    start = time.perf_counter()
    A_region, region_ids, region_members = build_reduced_sensitivity_matrix(A, network, node_to_region, aggregation)
    region_solution = _solve_batch(A_region, y, solver, ridge_alpha, lasso_alpha)
    rows = []
    confusion_rows = []
    local_predictions = []
    for local_idx, sample_id in enumerate(sample_ids):
        truth = x_true[local_idx]
        true_nodes = _true_nodes(truth, node_ids)
        true_regions = {int(node_to_region[node]) for node in true_nodes}
        ranked_region_cols = _top_indices(region_solution[local_idx], len(region_ids))
        ranked_regions = [int(region_ids[col]) for col in ranked_region_cols]
        selected_regions = set(ranked_regions[:top_region_count])
        candidate_nodes = sorted({node for region in selected_regions for node in region_members.get(region, [])})
        candidate_indices = [network.id_to_index[node] for node in candidate_nodes]
        local_x = _solve_local_candidate(A, y[local_idx], candidate_indices, solver, ridge_alpha, lasso_alpha)
        local_predictions.append(local_x)
        pred_nodes = [int(node_ids[i]) for i in _top_indices(local_x, 5)]
        leak_count = max(1, len(true_nodes))
        region_hits = _region_topk_hits(true_regions, ranked_regions)
        node_hits = _node_topk_hits(true_nodes, pred_nodes)
        region_rank = _region_rank(true_regions, ranked_regions)
        leak_region_pattern = "same_region" if len(true_regions) <= 1 and len(true_nodes) > 1 else "different_regions"
        if len(true_nodes) <= 1:
            leak_region_pattern = "single_leak"
        for true_region in true_regions:
            confusion_rows.append(
                {
                    "grouping_method": grouping_method,
                    "cluster_count": int(cluster_count),
                    "aggregation": aggregation,
                    "solver": solver,
                    "true_region": int(true_region),
                    "predicted_region": int(ranked_regions[0]) if ranked_regions else -1,
                    "sample_id": int(sample_id),
                }
            )
        direct_row = direct_metrics[(direct_metrics["solver"] == solver) & (direct_metrics["sample_id"] == local_idx)]
        direct_payload = direct_row.iloc[0].to_dict() if not direct_row.empty else {}
        direct_payload.pop("sample_id", None)
        direct_payload.pop("solver", None)
        rows.append(
            {
                "sample_id": int(sample_id),
                "grouping_method": grouping_method,
                "cluster_count": int(cluster_count),
                "aggregation": aggregation,
                "solver": solver,
                "region_count_actual": int(len(region_ids)),
                "true_nodes": ";".join(map(str, true_nodes)),
                "true_regions": ";".join(map(str, sorted(true_regions))),
                "ranked_regions_top3": ";".join(map(str, ranked_regions[:3])),
                "selected_regions": ";".join(map(str, sorted(selected_regions))),
                "candidate_node_count": int(len(candidate_nodes)),
                "search_space_reduction": float(1.0 - len(candidate_nodes) / max(1, len(node_ids))),
                "predicted_top5_nodes": ";".join(map(str, pred_nodes)),
                "region_rank_of_first_true": int(region_rank),
                "region_only_graph_error": 0.0 if true_regions & selected_regions else float("inf"),
                "refined_graph_error": _graph_error(network, true_nodes, pred_nodes[:leak_count]),
                "refined_euclidean_error": _euclidean_error(network, true_nodes, pred_nodes[:leak_count]),
                "refined_geographic_error_m": _geo_error(network, true_nodes, pred_nodes[:leak_count]),
                "refined_residual_norm": float(np.linalg.norm(A @ local_x - y[local_idx])),
                "refined_sparsity": int(np.sum(np.abs(local_x) > 1e-8)),
                "failure_mode": _failure_mode(true_regions, selected_regions, node_hits, region_rank, leak_region_pattern),
                "leak_region_pattern": leak_region_pattern,
                **region_hits,
                **node_hits,
                **direct_payload,
            }
        )
    elapsed = time.perf_counter() - start
    per_sample = pd.DataFrame(rows)
    per_sample["runtime_seconds_config"] = float(elapsed)
    confusion = pd.DataFrame(confusion_rows)
    local_pred_df = pd.DataFrame(np.vstack(local_predictions)) if local_predictions else pd.DataFrame()
    return per_sample, confusion, local_pred_df


def summarise_effective_network(per_sample: pd.DataFrame, dataset: str) -> pd.DataFrame:
    """Aggregate per-sample regional analysis into one row per configuration."""
    group_cols = ["grouping_method", "cluster_count", "aggregation", "solver"]
    rows = []
    for key, sub in per_sample.groupby(group_cols, dropna=False):
        rows.append(
            {
                "dataset": dataset,
                "grouping_method": key[0],
                "cluster_count": int(key[1]),
                "aggregation": key[2],
                "solver": key[3],
                "num_samples": int(sub["sample_id"].nunique()),
                "region_top1_any_hit_rate": float(sub["region_top1_any_hit"].mean()),
                "region_top2_any_hit_rate": float(sub["region_top2_any_hit"].mean()),
                "region_top3_any_hit_rate": float(sub["region_top3_any_hit"].mean()),
                "region_top3_all_hit_rate": float(sub["region_top3_all_hit"].mean()),
                "node_top1_any_hit_rate": float(sub["node_top1_any_hit"].mean()),
                "node_top3_any_hit_rate": float(sub["node_top3_any_hit"].mean()),
                "node_top5_any_hit_rate": float(sub["node_top5_any_hit"].mean()),
                "node_top3_all_hit_rate": float(sub["node_top3_all_hit"].mean()),
                "mean_refined_graph_error": float(sub["refined_graph_error"].replace([np.inf, -np.inf], np.nan).mean()),
                "median_refined_graph_error": float(sub["refined_graph_error"].replace([np.inf, -np.inf], np.nan).median()),
                "mean_direct_graph_error": float(sub["direct_graph_error"].replace([np.inf, -np.inf], np.nan).mean()),
                "mean_refined_residual_norm": float(sub["refined_residual_norm"].mean()),
                "mean_direct_residual_norm": float(sub["direct_residual_norm"].mean()),
                "mean_candidate_node_count": float(sub["candidate_node_count"].mean()),
                "mean_search_space_reduction": float(sub["search_space_reduction"].mean()),
                "runtime_seconds_config": float(sub["runtime_seconds_config"].iloc[0]),
                "most_common_failure_mode": str(sub["failure_mode"].mode().iloc[0]) if not sub["failure_mode"].mode().empty else "",
            }
        )
    return pd.DataFrame(rows).sort_values(["node_top3_any_hit_rate", "mean_refined_graph_error", "mean_search_space_reduction"], ascending=[False, True, False])


def region_assignment_table(groupings: dict[tuple[str, int], dict[int, int]]) -> pd.DataFrame:
    rows = []
    for (method, count), mapping in groupings.items():
        sizes = Counter(mapping.values())
        for node, region in mapping.items():
            rows.append(
                {
                    "grouping_method": method,
                    "cluster_count": int(count),
                    "node_id": int(node),
                    "region_id": int(region),
                    "region_size": int(sizes[region]),
                }
            )
    return pd.DataFrame(rows)


def region_confusion_matrix(confusion_rows: pd.DataFrame, best_row: pd.Series) -> pd.DataFrame:
    if confusion_rows.empty:
        return pd.DataFrame()
    mask = (
        (confusion_rows["grouping_method"] == best_row["grouping_method"])
        & (confusion_rows["cluster_count"] == int(best_row["cluster_count"]))
        & (confusion_rows["aggregation"] == best_row["aggregation"])
        & (confusion_rows["solver"] == best_row["solver"])
    )
    sub = confusion_rows[mask]
    if sub.empty:
        return pd.DataFrame()
    return sub.groupby(["true_region", "predicted_region"], as_index=False).agg(count=("sample_id", "count"))


def _plot_region_map(network: NetworkData, mapping: dict[int, int], sensor_nodes: list[int], out_path: Path, title: str) -> None:
    pos = {node: tuple(network.xy[network.id_to_index[node]]) for node in network.nodes}
    values = [mapping[node] for node in network.nodes]
    plt.figure(figsize=(9.0, 6.8))
    nx.draw_networkx_edges(network.graph, pos, alpha=0.32, width=1.0, edge_color="#6b7280")
    nodes = nx.draw_networkx_nodes(network.graph, pos, node_color=values, cmap="tab20", node_size=80, edgecolors="black", linewidths=0.3)
    if sensor_nodes:
        nx.draw_networkx_nodes(network.graph, pos, nodelist=[s for s in sensor_nodes if s in network.graph], node_color="#38bdf8", node_shape="s", node_size=140, label="Sensors")
    if 0 in network.graph:
        nx.draw_networkx_nodes(network.graph, pos, nodelist=[0], node_color="#111827", node_shape="D", node_size=130, label="Source 0")
    plt.colorbar(nodes, label="Region id")
    plt.legend(loc="best", fontsize=8)
    plt.title(title)
    plt.axis("equal")
    plt.axis("off")
    plt.tight_layout()
    plt.savefig(out_path, dpi=230)
    plt.close()


def make_plots(
    out: Path,
    network: NetworkData,
    summary: pd.DataFrame,
    per_sample: pd.DataFrame,
    assignments: pd.DataFrame,
    confusion_matrix: pd.DataFrame,
    groupings: dict[tuple[str, int], dict[int, int]],
    best_row: pd.Series,
    sensor_nodes: list[int],
) -> None:
    best_key = (str(best_row["grouping_method"]), int(best_row["cluster_count"]))
    if best_key in groupings:
        _plot_region_map(network, groupings[best_key], sensor_nodes, out / "region_assignments_map.png", f"Region Assignments: {best_key[0]} k={best_key[1]}")

    plt.figure(figsize=(8.5, 5.2))
    for method, sub in summary.groupby("grouping_method"):
        best_by_count = sub.groupby("cluster_count", as_index=False)["node_top3_any_hit_rate"].max()
        plt.plot(best_by_count["cluster_count"], best_by_count["node_top3_any_hit_rate"], marker="o", label=method)
    plt.xlabel("Cluster count")
    plt.ylabel("Best node top-3 any-hit rate")
    plt.title("Cluster Count vs Accuracy")
    plt.grid(alpha=0.3)
    plt.legend(fontsize=8)
    plt.tight_layout()
    plt.savefig(out / "cluster_count_vs_accuracy.png", dpi=220)
    plt.close()

    plt.figure(figsize=(8.5, 5.2))
    for method, sub in summary.groupby("grouping_method"):
        best_by_count = sub.groupby("cluster_count", as_index=False)["mean_refined_graph_error"].min()
        plt.plot(best_by_count["cluster_count"], best_by_count["mean_refined_graph_error"], marker="o", label=method)
    plt.xlabel("Cluster count")
    plt.ylabel("Best mean refined graph error")
    plt.title("Cluster Count vs Error")
    plt.grid(alpha=0.3)
    plt.legend(fontsize=8)
    plt.tight_layout()
    plt.savefig(out / "cluster_count_vs_error.png", dpi=220)
    plt.close()

    plt.figure(figsize=(8.5, 5.2))
    plt.scatter(summary["mean_search_space_reduction"], summary["node_top3_any_hit_rate"], c=summary["mean_refined_graph_error"], cmap="viridis", s=70)
    plt.colorbar(label="Mean refined graph error")
    plt.xlabel("Mean search-space reduction")
    plt.ylabel("Node top-3 any-hit rate")
    plt.title("Search-Space Reduction vs Accuracy")
    plt.grid(alpha=0.3)
    plt.tight_layout()
    plt.savefig(out / "search_space_reduction.png", dpi=220)
    plt.close()

    best_mask = (
        (per_sample["grouping_method"] == best_row["grouping_method"])
        & (per_sample["cluster_count"] == int(best_row["cluster_count"]))
        & (per_sample["aggregation"] == best_row["aggregation"])
        & (per_sample["solver"] == best_row["solver"])
    )
    best_samples = per_sample[best_mask].copy()
    plt.figure(figsize=(7.5, 5.2))
    data = [
        best_samples["direct_graph_error"].replace([np.inf, -np.inf], np.nan).dropna(),
        best_samples["refined_graph_error"].replace([np.inf, -np.inf], np.nan).dropna(),
    ]
    plt.boxplot(data, labels=["Direct", "Region then local"])
    plt.ylabel("Graph localisation error")
    plt.title("Direct vs Regional Refinement")
    plt.grid(axis="y", alpha=0.3)
    plt.tight_layout()
    plt.savefig(out / "direct_vs_regional_refinement.png", dpi=220)
    plt.close()

    if not confusion_matrix.empty:
        pivot = confusion_matrix.pivot(index="true_region", columns="predicted_region", values="count").fillna(0)
        plt.figure(figsize=(7.5, 6.0))
        image = plt.imshow(pivot.to_numpy(dtype=float), cmap="magma")
        plt.colorbar(image, label="Count")
        plt.xticks(np.arange(len(pivot.columns)), pivot.columns)
        plt.yticks(np.arange(len(pivot.index)), pivot.index)
        plt.xlabel("Predicted top region")
        plt.ylabel("True region")
        plt.title("Region Confusion Matrix")
        plt.tight_layout()
        plt.savefig(out / "region_confusion_matrix.png", dpi=220)
        plt.close()

    plt.figure(figsize=(10.5, 4.8))
    examples = best_samples.sort_values("refined_graph_error", ascending=False).head(8)
    plt.bar(np.arange(len(examples)), examples["refined_graph_error"], label="Regional refined")
    plt.plot(np.arange(len(examples)), examples["direct_graph_error"], marker="o", color="#dc2626", label="Direct")
    plt.xticks(np.arange(len(examples)), examples["sample_id"].astype(str), rotation=45)
    plt.xlabel("Sample id")
    plt.ylabel("Graph error")
    plt.title("Sample Regional Refinement Examples")
    plt.legend()
    plt.grid(axis="y", alpha=0.3)
    plt.tight_layout()
    plt.savefig(out / "sample_region_refinement_examples.png", dpi=220)
    plt.close()


def run_analysis(args: argparse.Namespace) -> dict:
    network_path = fail_missing(args.network, "network.json")
    scenario_dir = fail_missing(args.scenario_dir, "scenario directory")
    out = ensure_output_dir(args.output_dir)
    if any(out.iterdir()) and not args.overwrite:
        raise FileExistsError(f"Output directory is not empty: {out}. Pass --overwrite to refresh outputs.")

    A = np.asarray(np.load(fail_missing(scenario_dir / "sensitivity_A.npy", "sensitivity matrix")), dtype=float)
    metadata_path = scenario_dir / "metadata.json"
    metadata = json.loads(metadata_path.read_text(encoding="utf-8")) if metadata_path.exists() else {}
    test_df, x_true_full, y_full, node_ids, sensor_nodes, measurement_cols = load_scenario_arrays(fail_missing(scenario_dir / "test.csv", "test.csv"), A, metadata)
    sample_indices = selected_sample_indices(len(test_df), args.max_samples, args.seed)
    x_true = x_true_full[sample_indices]
    y = y_full[sample_indices]
    sample_ids = [int(v) for v in test_df.index.to_numpy()[sample_indices]]
    network = load_network_data(network_path)
    cluster_counts = parse_cluster_counts(args.cluster_counts, network.num_nodes)
    grouping_methods = [m.strip() for m in args.groupings.split(",") if m.strip()]
    aggregations = [m.strip().lower() for m in args.aggregations.split(",") if m.strip()]
    solvers = [m.strip().lower() for m in args.solvers.split(",") if m.strip()]

    groupings = make_region_groupings(network, A, sensor_nodes, cluster_counts, grouping_methods, args.seed)
    direct_predictions, direct_metrics = direct_prediction_table(network, A, y, x_true, node_ids, solvers, args.ridge_alpha, args.lasso_alpha)
    per_sample_parts = []
    confusion_parts = []
    for (grouping_method, cluster_count), mapping in groupings.items():
        for aggregation in aggregations:
            for solver in solvers:
                per_sample, confusion, _ = evaluate_regional_config(
                    network=network,
                    A=A,
                    y=y,
                    x_true=x_true,
                    node_ids=node_ids,
                    sample_ids=sample_ids,
                    node_to_region=mapping,
                    grouping_method=grouping_method,
                    cluster_count=cluster_count,
                    aggregation=aggregation,
                    solver=solver,
                    ridge_alpha=args.ridge_alpha,
                    lasso_alpha=args.lasso_alpha,
                    top_region_count=args.top_regions,
                    direct_metrics=direct_metrics,
                )
                per_sample_parts.append(per_sample)
                confusion_parts.append(confusion)

    per_sample_df = pd.concat(per_sample_parts, ignore_index=True) if per_sample_parts else pd.DataFrame()
    confusion_df = pd.concat(confusion_parts, ignore_index=True) if confusion_parts else pd.DataFrame()
    summary_df = summarise_effective_network(per_sample_df, network_path.parent.name)
    assignments_df = region_assignment_table(groupings)
    best_row = summary_df.iloc[0] if not summary_df.empty else pd.Series(dtype=object)
    confusion_matrix_df = region_confusion_matrix(confusion_df, best_row) if not summary_df.empty else pd.DataFrame()

    summary_df.to_csv(out / "effective_network_summary.csv", index=False)
    per_sample_df.to_csv(out / "effective_network_per_sample.csv", index=False)
    assignments_df.to_csv(out / "region_assignments.csv", index=False)
    summary_df.to_csv(out / "cluster_count_sweep.csv", index=False)
    confusion_matrix_df.to_csv(out / "region_confusion_matrix.csv", index=False)
    direct_metrics.to_csv(out / "direct_baseline_metrics.csv", index=False)
    write_json(
        out / "effective_network_summary.json",
        {
            "dataset": network_path.parent.name,
            "best_config": best_row.to_dict() if not summary_df.empty else {},
            "cluster_counts": cluster_counts,
            "grouping_methods": grouping_methods,
            "aggregations": aggregations,
            "solvers": solvers,
            "top_failure_modes": per_sample_df["failure_mode"].value_counts().head(12).to_dict() if not per_sample_df.empty else {},
            "interpretation": {
                "accuracy": "Compare node top-k rates and graph error against direct full-network baselines.",
                "interpretability": "Region top-k rates show whether the coarse problem identifies plausible areas even when node-level refinement misses.",
                "search_space": "Search-space reduction records how much the local inverse candidate set shrinks.",
            },
        },
    )
    write_json(
        out / "config.json",
        {
            "timestamp_utc": datetime.now(timezone.utc).isoformat(),
            "seed": int(args.seed),
            "network": str(network_path.resolve()),
            "scenario_dir": str(scenario_dir.resolve()),
            "output_dir": str(out.resolve()),
            "cluster_counts": cluster_counts,
            "grouping_methods": grouping_methods,
            "aggregations": aggregations,
            "solvers": solvers,
            "top_regions": int(args.top_regions),
            "ridge_alpha": float(args.ridge_alpha),
            "lasso_alpha": float(args.lasso_alpha),
            "max_samples": args.max_samples,
            "selected_sample_ids": sample_ids,
            "sensor_nodes": sensor_nodes,
            "measurement_columns": measurement_cols,
            "git": _git_info(Path(__file__).resolve().parents[2]),
        },
    )
    if args.make_plots and not summary_df.empty:
        make_plots(out, network, summary_df, per_sample_df, assignments_df, confusion_matrix_df, groupings, best_row, sensor_nodes)
    return {"output_dir": str(out), "summary_csv": str(out / "effective_network_summary.csv")}


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--network", required=True, type=Path)
    parser.add_argument("--scenario-dir", required=True, type=Path)
    parser.add_argument("--output-dir", required=True, type=Path)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--groupings", default=",".join(DEFAULT_GROUPINGS))
    parser.add_argument("--cluster-counts", default="4,6,8,10,12,sqrt")
    parser.add_argument("--aggregations", default=",".join(DEFAULT_AGGREGATIONS))
    parser.add_argument("--solvers", default=",".join(DEFAULT_SOLVERS))
    parser.add_argument("--top-regions", type=int, default=3)
    parser.add_argument("--ridge-alpha", type=float, default=1e-3)
    parser.add_argument("--lasso-alpha", type=float, default=1e-5)
    parser.add_argument("--max-samples", type=int, default=None)
    parser.add_argument("--make-plots", action="store_true")
    parser.add_argument("--overwrite", action="store_true")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> dict:
    return run_analysis(parse_args(argv))


if __name__ == "__main__":
    main()
