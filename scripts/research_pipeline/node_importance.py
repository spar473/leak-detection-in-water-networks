"""Node importance and redundancy analysis for water network graphs."""

from __future__ import annotations

import json
from pathlib import Path

import matplotlib.pyplot as plt
import networkx as nx
import numpy as np
import pandas as pd

from .common import NetworkData, normalise_series


def compute_node_importance(network: NetworkData, A_all: np.ndarray | None = None) -> pd.DataFrame:
    """Compute graph, redundancy, and optional sensitivity importance metrics."""
    graph = network.graph
    n = network.num_nodes
    degree = nx.degree_centrality(graph)
    betweenness = nx.betweenness_centrality(graph, weight="weight", normalized=True)
    closeness = nx.closeness_centrality(graph, distance="weight")
    articulation = set(nx.articulation_points(graph))
    bridge_nodes = {node for edge in nx.bridges(graph) for node in edge}
    base_components = nx.number_connected_components(graph)

    rows = []
    for node in network.nodes:
        g_removed = graph.copy()
        g_removed.remove_node(node)
        components = [len(c) for c in nx.connected_components(g_removed)] if g_removed.number_of_nodes() else [0]
        num_components = len(components)
        largest = max(components)
        disconnected_nodes = n - 1 - largest
        connectivity_loss = disconnected_nodes / max(n - 1, 1)
        adjacent_edges = list(graph.edges(node, data=True))
        flow_importance = float(sum(float(attrs.get("diameter", 1.0)) / max(float(attrs.get("length", 1.0)), 1e-9) for _, _, attrs in adjacent_edges))
        idx = network.id_to_index[node]
        sensitivity_score = float(np.linalg.norm(A_all[:, idx])) if A_all is not None else 0.0
        rows.append(
            {
                "node_id": node,
                "degree_centrality": float(degree.get(node, 0.0)),
                "betweenness_centrality": float(betweenness.get(node, 0.0)),
                "closeness_centrality": float(closeness.get(node, 0.0)),
                "articulation_point": bool(node in articulation),
                "bridge_adjacent": bool(node in bridge_nodes),
                "components_after_removal": int(num_components),
                "largest_component_after_removal": int(largest),
                "connectivity_loss_score": float(connectivity_loss),
                "dependent_nodes": int(disconnected_nodes),
                "sensor_sensitivity_score": sensitivity_score,
                "flow_importance": flow_importance,
            }
        )

    df = pd.DataFrame(rows)
    score_cols = [
        "degree_centrality",
        "betweenness_centrality",
        "closeness_centrality",
        "connectivity_loss_score",
        "sensor_sensitivity_score",
        "flow_importance",
    ]
    df["importance_score"] = sum(normalise_series(df[col]) for col in score_cols) / len(score_cols)
    df["base_connected_components"] = base_components
    return df.sort_values("importance_score", ascending=False).reset_index(drop=True)


def save_node_importance_outputs(df: pd.DataFrame, network: NetworkData, results_dir: Path, figures_dir: Path) -> None:
    """Save node importance tables, summary, and plots."""
    df.to_csv(results_dir / "node_importance.csv", index=False)
    summary = {
        "top_nodes": df.head(10).to_dict(orient="records"),
        "num_articulation_points": int(df["articulation_point"].sum()),
        "num_bridge_adjacent_nodes": int(df["bridge_adjacent"].sum()),
    }
    (results_dir / "node_importance_summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")

    pos = {node: tuple(network.xy[network.id_to_index[node]]) for node in network.nodes}
    plt.figure(figsize=(8.5, 6.5))
    nx.draw_networkx_edges(network.graph, pos, width=1.2, alpha=0.45, edge_color="#6b7280")
    values = np.asarray(df.set_index("node_id").loc[network.nodes, "importance_score"], dtype=float)
    nodes = nx.draw_networkx_nodes(network.graph, pos, node_color=values, cmap="viridis", node_size=80, linewidths=0.4, edgecolors="black")
    top = df.head(8)
    labels = {int(row.node_id): str(int(row.node_id)) for row in top.itertuples()}
    nx.draw_networkx_labels(network.graph, pos, labels=labels, font_size=8)
    plt.colorbar(nodes, label="Importance score")
    plt.title("Node Importance Heatmap")
    plt.axis("equal")
    plt.axis("off")
    plt.tight_layout()
    plt.savefig(figures_dir / "node_importance_heatmap.png", dpi=240)
    plt.close()

    ranked = df.head(20).iloc[::-1]
    plt.figure(figsize=(8.0, 6.0))
    plt.barh(ranked["node_id"].astype(str), ranked["importance_score"], color="#2563eb")
    plt.xlabel("Importance score")
    plt.ylabel("Node")
    plt.title("Top Ranked Important Nodes")
    plt.tight_layout()
    plt.savefig(figures_dir / "node_importance_ranked.png", dpi=220)
    plt.close()
