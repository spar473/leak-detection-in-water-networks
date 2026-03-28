from __future__ import annotations

"""Random directed network generation for steady-state forward experiments."""

from dataclasses import dataclass
import sys
from pathlib import Path

import networkx as nx
import numpy as np

if __package__ is None or __package__ == "":
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from networks import GraphSpec
else:
    from .networks import GraphSpec


@dataclass(frozen=True)
class GenParams:
    n_nodes: int = 10
    n_edges: int | None = None
    edge_ratio: float = 1.8
    source: int = 0
    capacity_min: float = 40.0
    capacity_max: float = 90.0
    edge_leak_min: float = 0.0
    edge_leak_max: float = 0.04
    node_leak_min: float = 0.0
    node_leak_max: float = 0.20
    source_dispatch_factor: float = 0.5


def generate_random_graph(seed: int, params: GenParams, name: str) -> tuple[nx.DiGraph, GraphSpec]:
    """Generate one source-reachable directed graph with steady-state attributes."""
    if params.n_nodes < 3:
        raise ValueError("n_nodes must be >= 3")

    rng = np.random.default_rng(seed)
    n_nodes = params.n_nodes
    n_edges_target = params.n_edges if params.n_edges is not None else int(n_nodes * params.edge_ratio)
    n_edges_target = max(n_edges_target, n_nodes - 1)
    max_dag_edges = (n_nodes * (n_nodes - 1)) // 2
    n_edges_target = min(n_edges_target, max_dag_edges)

    G = nx.DiGraph()
    G.add_nodes_from(range(n_nodes))

    # Build a guaranteed source-reachable chain from source to a terminal sink.
    remaining = [n for n in range(n_nodes) if n != params.source]
    rng.shuffle(remaining)
    order = [params.source, *remaining]
    for i in range(len(order) - 1):
        G.add_edge(int(order[i]), int(order[i + 1]))

    sink = int(order[-1])

    while G.number_of_edges() < n_edges_target:
        i = int(rng.integers(0, n_nodes - 1))
        j = int(rng.integers(i + 1, n_nodes))
        u = int(order[i])
        v = int(order[j])

        # Keep terminal sink as pure sink (no outgoing edges).
        if u == sink:
            continue

        if not G.has_edge(u, v):
            G.add_edge(u, v)

    for u, v in G.edges():
        G[u][v]["capacity"] = float(rng.uniform(params.capacity_min, params.capacity_max))
        G[u][v]["leak_rate"] = float(rng.uniform(params.edge_leak_min, params.edge_leak_max))

    source_out_cap = sum(float(G[params.source][v]["capacity"]) for _, v in G.out_edges(params.source))
    source_dispatch = max(1.0, params.source_dispatch_factor * source_out_cap)

    for n in G.nodes():
        if n == params.source:
            G.nodes[n]["demand"] = -float(source_dispatch)
            G.nodes[n]["leak_rate"] = 0.0
        else:
            G.nodes[n]["demand"] = 0.0
            G.nodes[n]["leak_rate"] = float(rng.uniform(params.node_leak_min, params.node_leak_max))

    return G, GraphSpec(name=name, source=params.source)


def generate_random_cases(seed: int, n_cases: int, params: GenParams) -> list[tuple[nx.DiGraph, GraphSpec]]:
    """Generate n_cases random graph inputs by incrementing the base seed."""
    cases: list[tuple[nx.DiGraph, GraphSpec]] = []
    for i in range(n_cases):
        case_seed = seed + i
        name = f"random_n{params.n_nodes}_s{case_seed}"
        cases.append(generate_random_graph(case_seed, params, name))
    return cases
