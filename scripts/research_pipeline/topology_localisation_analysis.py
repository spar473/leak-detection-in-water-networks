"""Topology and observability analysis for localisation failures."""

from __future__ import annotations

import argparse
import json
import os
import subprocess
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
from .ols_instability_analysis import DEFAULT_DATASETS, build_predictions, selected_sample_indices
from .research_analysis import column_metrics, ensure_output_dir, fail_missing, load_scenario_arrays, write_json


TOPOLOGY_NUMERIC_COLUMNS = (
    "degree",
    "weighted_degree_length",
    "weighted_degree_inverse_length",
    "betweenness_centrality",
    "closeness_centrality",
    "eigenvector_centrality",
    "clustering_coefficient",
    "articulation_point",
    "bridge_adjacent",
    "nearest_sensor_distance_hops",
    "nearest_sensor_distance_weighted",
    "sensors_within_1_hop",
    "sensors_within_2_hops",
    "sensors_within_3_hops",
    "distance_to_source_0_hops",
    "distance_to_source_0_weighted",
    "mean_node_connectivity_to_sensors",
    "min_node_connectivity_to_sensors",
    "mean_edge_disjoint_paths_to_sensors",
    "min_edge_disjoint_paths_to_sensors",
    "mean_alternative_edge_paths_to_sensors",
    "column_norm",
    "max_abs_column_correlation",
    "mean_top5_abs_column_correlation",
)

ERROR_COLUMNS = (
    "mean_graph_localisation_error",
    "median_graph_localisation_error",
    "top1_any_hit_rate",
    "top3_any_hit_rate",
    "top5_any_hit_rate",
    "true_leak_frequency",
)


def _git_info(root: Path) -> dict[str, str | None]:
    info: dict[str, str | None] = {"branch": None, "commit": None}
    try:
        info["branch"] = subprocess.check_output(["git", "rev-parse", "--abbrev-ref", "HEAD"], cwd=root, text=True, stderr=subprocess.DEVNULL).strip()
        info["commit"] = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=root, text=True, stderr=subprocess.DEVNULL).strip()
    except Exception:
        pass
    return info


def _safe_mean(values: Iterable[float]) -> float:
    vals = [float(v) for v in values if np.isfinite(v)]
    return float(np.mean(vals)) if vals else float("nan")


def _safe_min(values: Iterable[float]) -> float:
    vals = [float(v) for v in values if np.isfinite(v)]
    return float(np.min(vals)) if vals else float("nan")


def _safe_corr(df: pd.DataFrame, x_col: str, y_col: str, method: str) -> float:
    sub = df[[x_col, y_col]].replace([np.inf, -np.inf], np.nan).dropna()
    if len(sub) < 3 or sub[x_col].nunique() < 2 or sub[y_col].nunique() < 2:
        return float("nan")
    return float(sub[x_col].corr(sub[y_col], method=method))


def _shortest_lengths(graph: nx.Graph, source: int, weight: str | None = None) -> dict[int, float]:
    if source not in graph:
        return {}
    try:
        return {int(k): float(v) for k, v in nx.single_source_dijkstra_path_length(graph, source, weight=weight).items()}
    except Exception:
        return {int(k): float(v) for k, v in nx.single_source_shortest_path_length(graph, source).items()}


def _sensor_distance_tables(network: NetworkData, sensor_nodes: list[int]) -> tuple[dict[int, list[float]], dict[int, list[float]]]:
    hop_distances: dict[int, list[float]] = {node: [] for node in network.nodes}
    weighted_distances: dict[int, list[float]] = {node: [] for node in network.nodes}
    for sensor in sensor_nodes:
        if sensor not in network.graph:
            continue
        hops = _shortest_lengths(network.graph, sensor, weight=None)
        weighted = _shortest_lengths(network.graph, sensor, weight="weight")
        for node in network.nodes:
            hop_distances[node].append(float(hops.get(node, np.inf)))
            weighted_distances[node].append(float(weighted.get(node, np.inf)))
    return hop_distances, weighted_distances


def _edge_disjoint_count(graph: nx.Graph, source: int, target: int) -> float:
    if source == target:
        return float("inf")
    try:
        return float(len(list(nx.edge_disjoint_paths(graph, source, target))))
    except Exception:
        return float("nan")


def _node_connectivity_count(graph: nx.Graph, source: int, target: int) -> float:
    if source == target:
        return float("inf")
    try:
        return float(nx.node_connectivity(graph, source, target))
    except Exception:
        return float("nan")


def compute_topology_metric_table(network: NetworkData, A: np.ndarray, node_ids: list[int], sensor_nodes: list[int]) -> pd.DataFrame:
    """Return one row per node with topology, redundancy, and observability metrics."""
    graph = network.graph
    sensor_nodes = [int(s) for s in sensor_nodes if int(s) in graph]
    degree = dict(graph.degree())
    weighted_degree_length = dict(graph.degree(weight="weight"))
    weighted_degree_inverse = {}
    for node in graph.nodes:
        total = 0.0
        for _, _, data in graph.edges(node, data=True):
            length = float(data.get("weight", data.get("length", 1.0)))
            total += 1.0 / max(length, 1e-9)
        weighted_degree_inverse[int(node)] = total

    betweenness = nx.betweenness_centrality(graph, normalized=True, weight="weight")
    closeness = nx.closeness_centrality(graph, distance="weight")
    try:
        eigenvector = nx.eigenvector_centrality_numpy(graph, weight="weight")
    except Exception:
        eigenvector = {node: np.nan for node in graph.nodes}
    clustering = nx.clustering(graph)
    articulation = set(nx.articulation_points(graph))
    bridge_nodes = {int(u) for edge in nx.bridges(graph) for u in edge}
    bridge_nodes.update({int(v) for edge in nx.bridges(graph) for v in edge})
    hop_to_sensors, weighted_to_sensors = _sensor_distance_tables(network, sensor_nodes)
    source_hops = _shortest_lengths(graph, 0, weight=None)
    source_weighted = _shortest_lengths(graph, 0, weight="weight")

    norms, corr = column_metrics(A)
    abs_corr = np.abs(corr)
    rows = []
    for col_idx, node in enumerate(node_ids):
        node = int(node)
        hops = hop_to_sensors.get(node, [])
        weighted = weighted_to_sensors.get(node, [])
        finite_hops = [d for d in hops if np.isfinite(d)]
        connectivity = [_node_connectivity_count(graph, node, sensor) for sensor in sensor_nodes if node != sensor]
        edge_disjoint = [_edge_disjoint_count(graph, node, sensor) for sensor in sensor_nodes if node != sensor]
        other_corr = np.array(abs_corr[col_idx], copy=True)
        if other_corr.size:
            other_corr[col_idx] = -np.inf
        neighbour_idx = int(np.nanargmax(other_corr)) if other_corr.size and np.isfinite(np.nanmax(other_corr)) else col_idx
        top5 = np.sort(other_corr[np.isfinite(other_corr)])[::-1][:5]
        rows.append(
            {
                "node_id": node,
                "degree": int(degree.get(node, 0)),
                "weighted_degree_length": float(weighted_degree_length.get(node, 0.0)),
                "weighted_degree_inverse_length": float(weighted_degree_inverse.get(node, 0.0)),
                "betweenness_centrality": float(betweenness.get(node, 0.0)),
                "closeness_centrality": float(closeness.get(node, 0.0)),
                "eigenvector_centrality": float(eigenvector.get(node, np.nan)),
                "clustering_coefficient": float(clustering.get(node, 0.0)),
                "articulation_point": int(node in articulation),
                "bridge_adjacent": int(node in bridge_nodes),
                "nearest_sensor_distance_hops": _safe_min(finite_hops),
                "nearest_sensor_distance_weighted": _safe_min(weighted),
                "sensors_within_1_hop": int(np.sum(np.asarray(finite_hops) <= 1)),
                "sensors_within_2_hops": int(np.sum(np.asarray(finite_hops) <= 2)),
                "sensors_within_3_hops": int(np.sum(np.asarray(finite_hops) <= 3)),
                "distance_to_source_0_hops": float(source_hops.get(node, np.inf)),
                "distance_to_source_0_weighted": float(source_weighted.get(node, np.inf)),
                "mean_node_connectivity_to_sensors": _safe_mean(connectivity),
                "min_node_connectivity_to_sensors": _safe_min(connectivity),
                "mean_edge_disjoint_paths_to_sensors": _safe_mean(edge_disjoint),
                "min_edge_disjoint_paths_to_sensors": _safe_min(edge_disjoint),
                "mean_alternative_edge_paths_to_sensors": _safe_mean([max(0.0, v - 1.0) for v in edge_disjoint]),
                "column_norm": float(norms[col_idx]),
                "max_abs_column_correlation": float(max(0.0, other_corr[neighbour_idx])) if other_corr.size else 0.0,
                "mean_top5_abs_column_correlation": float(np.mean(top5)) if top5.size else 0.0,
                "nearest_indistinguishable_neighbour": int(node_ids[neighbour_idx]),
                "nearest_indistinguishable_correlation": float(max(0.0, other_corr[neighbour_idx])) if other_corr.size else 0.0,
            }
        )
    return pd.DataFrame(rows)


def _top_nodes(pred: np.ndarray, node_ids: list[int], k: int) -> list[int]:
    ranked = np.argsort(-np.abs(pred))[: max(1, int(k))]
    return [int(node_ids[i]) for i in ranked]


def _true_nodes(truth: np.ndarray, node_ids: list[int], threshold: float = 1e-8) -> list[int]:
    return [int(node_ids[i]) for i in np.where(truth > threshold)[0]]


def _mean_nearest_graph_error(network: NetworkData, true_node: int, pred_nodes: list[int]) -> float:
    distances = [graph_distance(network, int(true_node), int(pred)) for pred in pred_nodes]
    finite = [d for d in distances if np.isfinite(d)]
    return float(min(finite)) if finite else float("inf")


def aggregate_node_prediction_errors(
    network: NetworkData,
    x_true: np.ndarray,
    predictions: dict[str, np.ndarray],
    node_ids: list[int],
    sample_ids: Iterable[int],
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Aggregate localisation errors and confusion targets by true leak node."""
    per_event_rows = []
    node_model_rows = defaultdict(list)
    confusion_counter: Counter[tuple[str, int, int]] = Counter()
    sample_ids = [int(v) for v in sample_ids]
    for method, x_pred in predictions.items():
        for row_idx, sample_id in enumerate(sample_ids):
            truth = x_true[row_idx]
            pred = x_pred[row_idx]
            true_nodes = _true_nodes(truth, node_ids)
            leak_count = max(1, len(true_nodes))
            top1 = _top_nodes(pred, node_ids, 1)
            top3 = _top_nodes(pred, node_ids, 3)
            top5 = _top_nodes(pred, node_ids, 5)
            topm = _top_nodes(pred, node_ids, leak_count)
            for true_node in true_nodes:
                err = _mean_nearest_graph_error(network, true_node, topm)
                top1_target = int(top1[0]) if top1 else -1
                if top1_target != int(true_node):
                    confusion_counter[(method, int(true_node), top1_target)] += 1
                row = {
                    "sample_id": sample_id,
                    "method": method,
                    "true_node": int(true_node),
                    "pred_top1": top1_target,
                    "pred_top3": ";".join(map(str, top3)),
                    "pred_top5": ";".join(map(str, top5)),
                    "graph_error": err,
                    "euclidean_error": min(euclidean_distance(network, true_node, pred_node) for pred_node in topm),
                    "geographic_error_m": min(haversine_m(network, true_node, pred_node) for pred_node in topm),
                    "top1_any_hit": int(int(true_node) in set(top1)),
                    "top3_any_hit": int(int(true_node) in set(top3)),
                    "top5_any_hit": int(int(true_node) in set(top5)),
                }
                per_event_rows.append(row)
                node_model_rows[(int(true_node), method)].append(row)

    node_rows = []
    for (node, method), rows in node_model_rows.items():
        df = pd.DataFrame(rows)
        common_target = -1
        common_count = 0
        candidates = [(target, count) for (m, true_node, target), count in confusion_counter.items() if m == method and true_node == node]
        if candidates:
            common_target, common_count = max(candidates, key=lambda item: item[1])
        node_rows.append(
            {
                "node_id": int(node),
                "method": method,
                "true_leak_frequency": int(len(df)),
                "mean_graph_localisation_error": float(df["graph_error"].mean()),
                "median_graph_localisation_error": float(df["graph_error"].median()),
                "mean_euclidean_localisation_error": float(df["euclidean_error"].mean()),
                "mean_geographic_localisation_error_m": float(df["geographic_error_m"].mean()),
                "top1_any_hit_rate": float(df["top1_any_hit"].mean()),
                "top3_any_hit_rate": float(df["top3_any_hit"].mean()),
                "top5_any_hit_rate": float(df["top5_any_hit"].mean()),
                "common_confusion_target": int(common_target),
                "common_confusion_count": int(common_count),
            }
        )
    per_event = pd.DataFrame(per_event_rows)
    by_method = pd.DataFrame(node_rows)
    return per_event, by_method


def join_topology_and_errors(topology_df: pd.DataFrame, node_error_df: pd.DataFrame, primary_method: str) -> pd.DataFrame:
    """Join topology metrics with node-level error summaries."""
    if node_error_df.empty:
        out = topology_df.copy()
        out["true_leak_frequency"] = 0
        return out
    primary = node_error_df[node_error_df["method"] == primary_method].copy()
    if primary.empty:
        primary = node_error_df.sort_values("method").groupby("node_id", as_index=False).first()
    joined = topology_df.merge(primary.drop(columns=["method"], errors="ignore"), on="node_id", how="left")
    joined["true_leak_frequency"] = joined["true_leak_frequency"].fillna(0).astype(int)
    model_wide = node_error_df.pivot_table(
        index="node_id",
        columns="method",
        values=["mean_graph_localisation_error", "top3_any_hit_rate"],
        aggfunc="first",
    )
    model_wide.columns = [f"{metric}_{method}" for metric, method in model_wide.columns]
    return joined.merge(model_wide.reset_index(), on="node_id", how="left")


def compute_metric_correlations(node_df: pd.DataFrame) -> pd.DataFrame:
    """Compute Pearson and Spearman correlations between metrics and error outcomes."""
    usable = node_df[node_df["true_leak_frequency"].fillna(0) > 0].copy()
    rows = []
    for metric in TOPOLOGY_NUMERIC_COLUMNS:
        if metric not in usable.columns:
            continue
        for outcome in ERROR_COLUMNS:
            if outcome not in usable.columns:
                continue
            rows.append(
                {
                    "metric": metric,
                    "outcome": outcome,
                    "pearson": _safe_corr(usable, metric, outcome, "pearson"),
                    "spearman": _safe_corr(usable, metric, outcome, "spearman"),
                    "n": int(usable[[metric, outcome]].replace([np.inf, -np.inf], np.nan).dropna().shape[0]),
                }
            )
    return pd.DataFrame(rows).sort_values(["outcome", "spearman"], ascending=[True, False])


def commonly_confused_pairs(node_error_df: pd.DataFrame, per_event_df: pd.DataFrame) -> pd.DataFrame:
    """Summarise commonly confused true-predicted node pairs."""
    if per_event_df.empty:
        return pd.DataFrame(columns=["method", "true_node", "predicted_node", "count", "mean_graph_error"])
    misses = per_event_df[per_event_df["true_node"] != per_event_df["pred_top1"]].copy()
    if misses.empty:
        return pd.DataFrame(columns=["method", "true_node", "predicted_node", "count", "mean_graph_error"])
    return (
        misses.groupby(["method", "true_node", "pred_top1"], as_index=False)
        .agg(count=("sample_id", "count"), mean_graph_error=("graph_error", "mean"))
        .rename(columns={"pred_top1": "predicted_node"})
        .sort_values(["count", "mean_graph_error"], ascending=[False, False])
    )


def _node_values(network: NetworkData, values: pd.Series, default: float = 0.0) -> list[float]:
    lookup = {int(k): float(v) for k, v in values.items() if pd.notna(v)}
    return [lookup.get(int(node), default) for node in network.nodes]


def _plot_network_metric(
    network: NetworkData,
    node_df: pd.DataFrame,
    out_path: Path,
    value_col: str,
    title: str,
    sensor_nodes: list[int],
    confusion_df: pd.DataFrame | None = None,
    label_leak_candidates: bool = True,
) -> None:
    pos = {node: tuple(network.xy[network.id_to_index[node]]) for node in network.nodes}
    values = node_df.set_index("node_id")[value_col] if value_col in node_df.columns else pd.Series(dtype=float)
    sizes = node_df.set_index("node_id").get("betweenness_centrality", pd.Series(0.0, index=node_df["node_id"]))
    size_values = 70 + 450 * np.asarray(_node_values(network, sizes, 0.0))
    color_values = _node_values(network, values, 0.0)
    plt.figure(figsize=(9.5, 7.2))
    nx.draw_networkx_edges(network.graph, pos, alpha=0.32, width=1.0, edge_color="#6b7280")
    if confusion_df is not None and not confusion_df.empty:
        top_conf = confusion_df.head(12)
        for row in top_conf.itertuples(index=False):
            a = int(getattr(row, "true_node"))
            b = int(getattr(row, "predicted_node"))
            if a in pos and b in pos:
                nx.draw_networkx_edges(network.graph, pos, edgelist=[(a, b)], style="dashed", width=1.6, alpha=0.55, edge_color="#dc2626")
    nodes = nx.draw_networkx_nodes(
        network.graph,
        pos,
        node_color=color_values,
        cmap="magma",
        node_size=size_values,
        edgecolors="black",
        linewidths=0.35,
    )
    if sensor_nodes:
        nx.draw_networkx_nodes(network.graph, pos, nodelist=[s for s in sensor_nodes if s in network.graph], node_color="#38bdf8", node_shape="s", node_size=150, label="Sensors")
    if 0 in network.graph:
        nx.draw_networkx_nodes(network.graph, pos, nodelist=[0], node_color="#111827", node_shape="D", node_size=140, label="Source 0")
    if label_leak_candidates:
        leak_nodes = node_df[node_df["true_leak_frequency"].fillna(0) > 0]["node_id"].astype(int).tolist()
        labels = {node: str(node) for node in leak_nodes if node in network.graph}
        nx.draw_networkx_labels(network.graph, pos, labels=labels, font_size=7)
    plt.colorbar(nodes, label=value_col)
    plt.title(title)
    plt.legend(loc="best", fontsize=8)
    plt.axis("equal")
    plt.axis("off")
    plt.tight_layout()
    plt.savefig(out_path, dpi=230)
    plt.close()


def make_plots(out: Path, network: NetworkData, node_df: pd.DataFrame, corr_df: pd.DataFrame, confused_df: pd.DataFrame, sensor_nodes: list[int]) -> None:
    """Generate required topology/error plots."""
    active = node_df[node_df["true_leak_frequency"].fillna(0) > 0].copy()
    if active.empty:
        active = node_df.copy()

    scatter_specs = [
        ("topology_vs_error_scatter.png", "betweenness_centrality", "mean_graph_localisation_error", "Topology vs Localisation Error"),
        ("distance_to_sensor_vs_error.png", "nearest_sensor_distance_hops", "mean_graph_localisation_error", "Distance to Sensor vs Error"),
        ("observability_vs_error.png", "max_abs_column_correlation", "mean_graph_localisation_error", "Sensitivity Similarity vs Error"),
        ("redundancy_vs_error.png", "mean_edge_disjoint_paths_to_sensors", "mean_graph_localisation_error", "Redundancy vs Error"),
    ]
    for filename, x_col, y_col, title in scatter_specs:
        plt.figure(figsize=(7.5, 5.0))
        plt.scatter(active[x_col], active[y_col], c=active.get("top3_any_hit_rate", 0.0), cmap="viridis", s=72, edgecolors="black", linewidths=0.3)
        for row in active.sort_values(y_col, ascending=False).head(8).itertuples(index=False):
            plt.annotate(str(int(getattr(row, "node_id"))), (float(getattr(row, x_col)), float(getattr(row, y_col))), fontsize=7)
        plt.colorbar(label="Top-3 hit rate")
        plt.xlabel(x_col)
        plt.ylabel(y_col)
        plt.title(title)
        plt.grid(alpha=0.3)
        plt.tight_layout()
        plt.savefig(out / filename, dpi=220)
        plt.close()

    _plot_network_metric(network, node_df, out / "node_error_frequency_map.png", "true_leak_frequency", "True Leak Frequency by Node", sensor_nodes, None)
    _plot_network_metric(network, node_df, out / "improved_network_topology_metrics.png", "mean_graph_localisation_error", "Topology Metrics and Localisation Error", sensor_nodes, confused_df)
    _plot_network_metric(network, node_df, out / "confusion_edges_on_network.png", "mean_graph_localisation_error", "Common Confusion Edges", sensor_nodes, confused_df)


def _summary_payload(node_df: pd.DataFrame, corr_df: pd.DataFrame, confused_df: pd.DataFrame, primary_method: str, dataset: str) -> dict:
    active = node_df[node_df["true_leak_frequency"].fillna(0) > 0].copy()
    worst = active.sort_values("mean_graph_localisation_error", ascending=False).head(10).to_dict(orient="records")
    best_corr = corr_df.reindex(corr_df["spearman"].abs().sort_values(ascending=False).index).head(20).to_dict(orient="records") if not corr_df.empty else []
    return {
        "dataset": dataset,
        "primary_method": primary_method,
        "num_nodes": int(len(node_df)),
        "num_true_leak_nodes": int((node_df["true_leak_frequency"].fillna(0) > 0).sum()),
        "mean_graph_error_active_nodes": float(active["mean_graph_localisation_error"].mean()) if not active.empty else None,
        "worst_nodes": worst,
        "strongest_metric_correlations": best_corr,
        "common_confusions": confused_df.head(20).to_dict(orient="records"),
        "interpretation": {
            "distance_to_sensor": "Positive correlation with localisation error suggests remote nodes are harder to localise.",
            "column_similarity": "High max or top-5 column correlation indicates sensitivity signatures that sensors cannot easily distinguish.",
            "redundancy": "Redundancy metrics should be read together with sensitivity similarity; redundant regions can either help observability or create ambiguity.",
        },
    }


def run_analysis(args: argparse.Namespace) -> dict:
    network_path = fail_missing(args.network, "network.json")
    scenario_dir = fail_missing(args.scenario_dir, "scenario directory")
    out = ensure_output_dir(args.output_dir)
    if any(out.iterdir()) and not args.overwrite:
        raise FileExistsError(f"Output directory is not empty: {out}. Pass --overwrite to refresh outputs.")

    A = np.asarray(np.load(fail_missing(scenario_dir / "sensitivity_A.npy", "sensitivity matrix")), dtype=float)
    metadata_path = scenario_dir / "metadata.json"
    metadata = json.loads(metadata_path.read_text(encoding="utf-8")) if metadata_path.exists() else {}
    test_csv = fail_missing(scenario_dir / "test.csv", "test.csv")
    network = load_network_data(network_path)
    test_df, x_true_full, y_full, node_ids, sensor_nodes, measurement_cols = load_scenario_arrays(test_csv, A, metadata)
    sample_indices = selected_sample_indices(len(test_df), args.max_samples, args.seed)
    x_true = x_true_full[sample_indices]
    y = y_full[sample_indices]
    sample_ids = test_df.index.to_numpy()[sample_indices]

    predictions = build_predictions(
        A=A,
        y=y,
        models=[m.strip() for m in args.models.split(",")],
        tsvd_ranks=[8],
        ridge_alpha=args.ridge_alpha,
        lasso_alpha=args.lasso_alpha,
    )
    primary_method = args.primary_method
    if primary_method not in predictions:
        primary_method = next((m for m in predictions if m.startswith("ridge_alpha")), next(iter(predictions)))

    topology_df = compute_topology_metric_table(network, A, node_ids, sensor_nodes)
    per_event_df, node_error_by_method = aggregate_node_prediction_errors(network, x_true, predictions, node_ids, sample_ids)
    node_df = join_topology_and_errors(topology_df, node_error_by_method, primary_method=primary_method)
    corr_df = compute_metric_correlations(node_df)
    confused_df = commonly_confused_pairs(node_error_by_method, per_event_df)

    node_df.to_csv(out / "node_topology_error_analysis.csv", index=False)
    corr_df.to_csv(out / "topology_metric_correlations.csv", index=False)
    confused_df.to_csv(out / "commonly_confused_node_pairs.csv", index=False)
    per_event_df.to_csv(out / "per_true_node_prediction_events.csv", index=False)
    node_error_by_method.to_csv(out / "modelwise_node_error_summary.csv", index=False)
    write_json(out / "topology_error_summary.json", _summary_payload(node_df, corr_df, confused_df, primary_method, network_path.parent.name))
    write_json(
        out / "config.json",
        {
            "timestamp_utc": datetime.now(timezone.utc).isoformat(),
            "seed": int(args.seed),
            "network": str(network_path.resolve()),
            "scenario_dir": str(scenario_dir.resolve()),
            "output_dir": str(out.resolve()),
            "models": args.models,
            "primary_method": primary_method,
            "max_samples": args.max_samples,
            "selected_sample_ids": [int(v) for v in sample_ids],
            "sensor_nodes": sensor_nodes,
            "measurement_columns": measurement_cols,
            "git": _git_info(Path(__file__).resolve().parents[2]),
        },
    )
    if args.make_plots:
        make_plots(out, network, node_df, corr_df, confused_df, sensor_nodes)
    return {"output_dir": str(out), "node_csv": str(out / "node_topology_error_analysis.csv")}


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--network", required=True, type=Path)
    parser.add_argument("--scenario-dir", required=True, type=Path)
    parser.add_argument("--output-dir", required=True, type=Path)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--models", default="ols_pinv_raw,ols_pinv_clipped,ridge,lasso")
    parser.add_argument("--primary-method", default="ridge_alpha_0.001")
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
