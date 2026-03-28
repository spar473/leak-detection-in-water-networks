from __future__ import annotations

"""Evaluation helpers for steady-state forward runs."""

import networkx as nx
import pulp


def edge_flows(edge_vars: dict[tuple[int, int], pulp.LpVariable]) -> dict[tuple[int, int], float]:
    """Extract solved edge flow values."""
    return {(u, v): float(pulp.value(var) or 0.0) for (u, v), var in edge_vars.items()}


def node_stats(G: nx.DiGraph, flows: dict[tuple[int, int], float]) -> dict[int, dict[str, float]]:
    """Compute arrived, leaked, and forwarded flow at each node."""
    out: dict[int, dict[str, float]] = {}
    for n in G.nodes():
        arrived = 0.0
        for u, v in G.in_edges(n):
            f = flows.get((u, v), 0.0)
            lr = float(G[u][v].get("leak_rate", 0.0))
            arrived += f * (1.0 - lr)

        nl = float(G.nodes[n].get("leak_rate", 0.0))
        lost = arrived * nl

        forwarded = 0.0
        for u, v in G.out_edges(n):
            forwarded += flows.get((u, v), 0.0)

        out[int(n)] = {
            "arrived": arrived,
            "lost_at_node": lost,
            "forwarded": forwarded,
        }
    return out


def sink_received(G: nx.DiGraph, stats: dict[int, dict[str, float]], roles: dict[int, str]) -> float:
    """Total sink intake after node leaks."""
    total = 0.0
    for n, r in roles.items():
        if r == "sink":
            total += stats[n]["arrived"] - stats[n]["lost_at_node"]
    return total
