"""Topology and map-backed visualisations for leak experiments."""

from __future__ import annotations

from pathlib import Path

import matplotlib.pyplot as plt
import networkx as nx
import numpy as np
import pandas as pd

from .common import NetworkData


METHOD_STYLE = {
    "OLS": ("#7c3aed", "P"),
    "Ridge": ("#2563eb", "X"),
    "LASSO": ("#dc2626", "D"),
}


def _positions(network: NetworkData, map_backed: bool = False) -> dict[int, tuple[float, float]]:
    arr = network.lonlat if map_backed else network.xy
    return {node: tuple(arr[network.id_to_index[node]]) for node in network.nodes}


def plot_prediction_overlay(
    network: NetworkData,
    x_true: np.ndarray,
    predictions: dict[str, np.ndarray],
    sensors: list[int],
    out_path: Path,
    title: str,
    importance: pd.DataFrame | None = None,
    map_backed: bool = False,
) -> None:
    """Plot true leak, solver predictions, sensors, and optional importance colouring."""
    pos = _positions(network, map_backed=map_backed)
    true_node = int(network.nodes[int(np.argmax(x_true))])
    if importance is not None and "importance_score" in importance:
        value_map = importance.set_index("node_id")["importance_score"].to_dict()
        values = np.asarray([value_map.get(node, 0.0) for node in network.nodes])
        cmap = "viridis"
    else:
        values = np.asarray([np.mean([abs(pred[network.id_to_index[node]]) for pred in predictions.values()]) for node in network.nodes])
        cmap = "magma"

    plt.figure(figsize=(9.2, 7.0))
    nx.draw_networkx_edges(network.graph, pos, width=1.4, alpha=0.42, edge_color="#374151")
    nodes = nx.draw_networkx_nodes(network.graph, pos, node_color=values, cmap=cmap, node_size=80, edgecolors="black", linewidths=0.35)
    plt.colorbar(nodes, label="Importance" if importance is not None else "Mean predicted magnitude")
    nx.draw_networkx_nodes(network.graph, pos, nodelist=sensors, node_color="#fbbf24", node_shape="s", node_size=110, label="Sensors")
    nx.draw_networkx_nodes(network.graph, pos, nodelist=[true_node], node_color="#22c55e", node_shape="*", node_size=310, label="True leak")

    for method, pred in predictions.items():
        pred_node = int(network.nodes[int(np.argmax(np.abs(pred)))])
        color, marker = METHOD_STYLE.get(method, ("#111827", "o"))
        nx.draw_networkx_nodes(network.graph, pos, nodelist=[pred_node], node_color=color, node_shape=marker, node_size=180, label=f"{method} pred")

    labels = {}
    if importance is not None:
        for node in importance.head(6)["node_id"].astype(int):
            labels[node] = str(node)
    labels[true_node] = str(true_node)
    nx.draw_networkx_labels(network.graph, pos, labels=labels, font_size=7)
    plt.legend(loc="best", fontsize=8)
    plt.title(title)
    plt.axis("equal")
    plt.axis("off")
    plt.tight_layout()
    plt.savefig(out_path, dpi=240)
    plt.close()


def plot_model_comparison(summary_df: pd.DataFrame, out_path: Path) -> None:
    """Plot method comparison over localisation and residual metrics."""
    grouped = summary_df.groupby("method", as_index=False).agg(
        mean_graph_error=("graph_distance_error", "mean"),
        mean_residual=("residual_norm", "mean"),
        mean_sparsity=("sparsity", "mean"),
    )
    fig, axes = plt.subplots(1, 3, figsize=(12.5, 4.0))
    metrics = [("mean_graph_error", "Graph distance"), ("mean_residual", "Residual norm"), ("mean_sparsity", "Sparsity")]
    for ax, (col, label) in zip(axes, metrics):
        ax.bar(grouped["method"], grouped[col], color=["#7c3aed", "#2563eb", "#dc2626"][: len(grouped)])
        ax.set_ylabel(label)
        ax.grid(axis="y", alpha=0.25)
    fig.suptitle("OLS / Ridge / LASSO Comparison")
    plt.tight_layout()
    plt.savefig(out_path, dpi=230)
    plt.close()


def plot_error_heatmap(network: NetworkData, scores: pd.Series, out_path: Path, title: str, map_backed: bool = True) -> None:
    """Plot node-level scalar scores on topology or lon/lat coordinates."""
    pos = _positions(network, map_backed=map_backed)
    values = np.asarray([scores.get(node, 0.0) for node in network.nodes])
    plt.figure(figsize=(8.8, 6.6))
    nx.draw_networkx_edges(network.graph, pos, width=1.2, alpha=0.35, edge_color="#374151")
    nodes = nx.draw_networkx_nodes(network.graph, pos, node_color=values, cmap="inferno", node_size=85, edgecolors="black", linewidths=0.25)
    plt.colorbar(nodes, label="Score")
    plt.title(title)
    plt.axis("equal")
    plt.axis("off")
    plt.tight_layout()
    plt.savefig(out_path, dpi=240)
    plt.close()


def write_prediction_html(
    network: NetworkData,
    x_true: np.ndarray,
    predictions: dict[str, np.ndarray],
    sensors: list[int],
    out_path: Path,
    title: str,
) -> None:
    """Write a lightweight interactive SVG/HTML map-backed visualisation."""
    lon = network.lonlat[:, 0]
    lat = network.lonlat[:, 1]
    min_lon, max_lon = float(lon.min()), float(lon.max())
    min_lat, max_lat = float(lat.min()), float(lat.max())

    def sx(value: float) -> float:
        return 40 + 820 * (value - min_lon) / max(max_lon - min_lon, 1e-12)

    def sy(value: float) -> float:
        return 620 - 560 * (value - min_lat) / max(max_lat - min_lat, 1e-12)

    true_node = int(network.nodes[int(np.argmax(x_true))])
    pred_nodes = {method: int(network.nodes[int(np.argmax(np.abs(pred)))]) for method, pred in predictions.items()}
    sensor_set = set(sensors)
    edge_lines = []
    for src, tgt in network.edges:
        lon1, lat1 = network.node_lonlat(src)
        lon2, lat2 = network.node_lonlat(tgt)
        edge_lines.append(f'<line x1="{sx(lon1):.2f}" y1="{sy(lat1):.2f}" x2="{sx(lon2):.2f}" y2="{sy(lat2):.2f}" stroke="#475569" stroke-width="2" opacity="0.55" />')

    node_circles = []
    for node in network.nodes:
        lon_i, lat_i = network.node_lonlat(node)
        color = "#fbbf24" if node in sensor_set else "#94a3b8"
        radius = 5
        if node == true_node:
            color, radius = "#22c55e", 9
        for method, pred_node in pred_nodes.items():
            if node == pred_node:
                color, radius = METHOD_STYLE.get(method, ("#111827", "o"))[0], 8
        node_circles.append(f'<circle cx="{sx(lon_i):.2f}" cy="{sy(lat_i):.2f}" r="{radius}" fill="{color}"><title>Node {node}</title></circle>')

    html = f"""<!doctype html>
<html>
<head><meta charset="utf-8"><title>{title}</title></head>
<body style="font-family: -apple-system, BlinkMacSystemFont, Segoe UI, sans-serif;">
<h2>{title}</h2>
<svg width="900" height="660" viewBox="0 0 900 660" style="border:1px solid #cbd5e1;background:#f8fafc">
{''.join(edge_lines)}
{''.join(node_circles)}
</svg>
<p>Yellow squares/circles are sensors, green is the true leak, coloured prediction nodes correspond to OLS, Ridge, and LASSO.</p>
</body>
</html>
"""
    out_path.write_text(html, encoding="utf-8")
