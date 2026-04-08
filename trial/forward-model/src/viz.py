from __future__ import annotations

"""Visualization for steady-state forward runs."""

import matplotlib.pyplot as plt
import networkx as nx


def plot_graph(G: nx.DiGraph, flows: dict[tuple[int, int], float], roles: dict[int, str], title: str) -> None:
    """Plot network with flow/capacity labels."""
    fig, ax = plt.subplots(figsize=(10, 6))
    pos = nx.spring_layout(G, seed=42, k=1.8)

    color_map = {"source": "#2ecc71", "sink": "#e74c3c", "transit": "#3498db"}
    node_colors = [color_map.get(roles.get(n, "transit"), "#3498db") for n in G.nodes()]

    widths = []
    edge_colors = []
    for u, v in G.edges():
        cap = float(G[u][v].get("capacity", 1.0))
        util = flows.get((u, v), 0.0) / cap if cap > 0 else 0.0
        widths.append(1.0 + 4.0 * util)
        edge_colors.append("#c0392b" if util > 0.8 else "#2980b9" if util > 0 else "#bdc3c7")

    nx.draw_networkx_nodes(G, pos, node_color=node_colors, node_size=1600, ax=ax)
    nx.draw_networkx_labels(G, pos, font_size=10, font_color="white", ax=ax)
    nx.draw_networkx_edges(G, pos, edge_color=edge_colors, width=widths, arrows=True, arrowsize=18, ax=ax)

    labels = {
        (u, v): f"{flows.get((u, v), 0.0):.1f}/{float(G[u][v].get('capacity', 0.0)):.1f}"
        for u, v in G.edges()
    }
    nx.draw_networkx_edge_labels(G, pos, edge_labels=labels, font_size=8, ax=ax)

    ax.set_title(title)
    ax.set_axis_off()
    plt.tight_layout()
    plt.show()
