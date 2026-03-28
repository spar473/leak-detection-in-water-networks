from __future__ import annotations

"""Sensor selection and feature naming utilities for leak experiments."""

from dataclasses import dataclass
from typing import Hashable, Optional

import networkx as nx


@dataclass(frozen=True)
class SensorConfig:
    source: Hashable
    p_nodes: tuple[Hashable, ...]  # 3 pressure sensor nodes
    q_edges: tuple[tuple[Hashable, Hashable], ...]  # 2 flow sensor edges
    weight: Optional[str] = None


def _sorted_nodes_by_distance(G: nx.Graph, source: Hashable, weight: Optional[str]):
    """Return nodes sorted by distance from the source (then by id)."""
    if weight:
        d = nx.single_source_dijkstra_path_length(G, source, weight=weight)
    else:
        d = nx.single_source_shortest_path_length(G, source)

    items = list(d.items())
    items.sort(key=lambda kv: (kv[1], str(kv[0])))
    return items


def _pick_middle_node(nodes_by_dist, exclude: set[Hashable]) -> Hashable:
    """Pick a middle-distance node not in ``exclude`` for pressure sensing."""
    eligible = [(n, dist) for n, dist in nodes_by_dist if n not in exclude]
    if not eligible:
        raise ValueError("No eligible nodes left to pick middle pressure sensor.")

    dists = [dist for _, dist in eligible]
    median = dists[len(dists) // 2]
    eligible.sort(key=lambda nd: (abs(nd[1] - median), nd[1], str(nd[0])))
    return eligible[0][0]


def _canonical_edge(u: Hashable, v: Hashable) -> tuple[Hashable, Hashable]:
    """Return a deterministic ordering of an undirected edge."""
    # Deterministic canonicalization using string order (works for int node ids too)
    return (u, v) if str(u) < str(v) else (v, u)


def choose_sensors_deterministic(
    G: nx.Graph,
    source: Hashable = 0,
    n_p: int = 3,
    n_q: int = 2,
    weight: Optional[str] = None,
) -> SensorConfig:
    """Choose deterministic pressure/flow sensor locations based on distances."""
    if n_p != 3:
        raise ValueError("Heuristic implemented for n_p=3 only.")
    if n_q != 2:
        raise ValueError("Heuristic implemented for n_q=2 only.")

    nodes_by_dist = _sorted_nodes_by_distance(G, source, weight)

    # pressure sensors: near/mid/far
    p1 = next(n for n, _ in nodes_by_dist if n != source)  # closest non-source
    p3 = max(nodes_by_dist, key=lambda kv: (kv[1], str(kv[0])))[0]  # farthest
    p2 = _pick_middle_node(nodes_by_dist, exclude={source, p1, p3})

    p_nodes = (p1, p2, p3)

    # flow sensors: first & last edge along shortest path source->farthest
    path = nx.shortest_path(G, source=source, target=p3, weight=weight) if weight else \
        nx.shortest_path(G, source=source, target=p3)

    e1 = _canonical_edge(path[0], path[1])
    e2 = _canonical_edge(path[-2], path[-1])

    if e2 == e1:
        # fallback to second-farthest
        second_farthest = sorted(nodes_by_dist, key=lambda kv: (kv[1], str(kv[0])))[-2][0]
        path2 = nx.shortest_path(G, source=source, target=second_farthest, weight=weight) if weight else \
            nx.shortest_path(G, source=source, target=second_farthest)
        e2 = _canonical_edge(path2[-2], path2[-1])

    q_edges = (e1, e2)

    return SensorConfig(source=source, p_nodes=p_nodes, q_edges=q_edges, weight=weight)


def pressure_feature_columns(cfg: SensorConfig) -> list[str]:
    """Column names for pressure sensors given a config."""
    return [f"p_n{n}" for n in cfg.p_nodes]


def flow_feature_columns(cfg: SensorConfig) -> list[str]:
    """Column names for flow sensors given a config."""
    cols = []
    for u, v in cfg.q_edges:
        cols.append(f"q_e{u}_{v}")
    return cols