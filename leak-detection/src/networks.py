from __future__ import annotations

import json
"""Network construction and persistence helpers for toy leak graphs."""

from dataclasses import dataclass
from pathlib import Path
from typing import Any, Hashable, Optional

import networkx as nx


@dataclass(frozen=True)
class GraphSpec:
    name: str
    source: Hashable = 0
    weight: Optional[str] = None  # set to "length" if you later add lengths


def make_graph10() -> tuple[nx.Graph, GraphSpec]:
    """Build a 10-node undirected graph with two loops (source at 0)."""
    G = nx.Graph()
    G.add_nodes_from(range(10))

    edges = [
        (0, 1),
        (1, 2),
        (2, 3),
        (3, 4),
        (2, 5),
        (5, 6),
        (6, 7),
        (3, 7),  # loop
        (4, 8),
        (8, 9),
        (7, 9),  # loop
    ]
    G.add_edges_from(edges)

    return G, GraphSpec(name="graph10", source=0, weight=None)


def make_graph20() -> tuple[nx.Graph, GraphSpec]:
    """Build a 20-node undirected graph with branches and cross-links."""
    G = nx.Graph()
    G.add_nodes_from(range(20))

    edges = [
        # trunk
        (0, 1),
        (1, 2),
        (2, 3),
        (3, 4),
        (4, 5),
        (5, 6),
        (6, 7),
        # branch A
        (2, 8),
        (8, 9),
        (9, 10),
        (10, 11),
        # branch B
        (4, 12),
        (12, 13),
        (13, 14),
        # branch C
        (6, 15),
        (15, 16),
        (16, 17),
        # tails + loops
        (7, 18),
        (18, 19),
        (11, 14),  # loop between branch A and B
        (14, 17),  # loop between branch B and C
        (10, 16),  # cross link
    ]
    G.add_edges_from(edges)

    return G, GraphSpec(name="graph20", source=0, weight=None)


def save_graph_json(G: nx.Graph, spec: GraphSpec, path: str | Path) -> None:
    """Serialize a graph and its metadata to JSON (undirected only)."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)

    data: dict[str, Any] = {
        "name": spec.name,
        "source": spec.source,
        "weight": spec.weight,
        "nodes": list(G.nodes()),
        "edges": [[u, v, dict(G.edges[u, v])] for (u, v) in G.edges()],
        "directed": False,
    }
    path.write_text(json.dumps(data, indent=2))


def load_graph_json(path: str | Path) -> tuple[nx.Graph, GraphSpec]:
    """Load an undirected graph and spec from JSON produced by ``save_graph_json``."""
    path = Path(path)
    data = json.loads(path.read_text())

    if data.get("directed", False):
        raise ValueError("This project assumes undirected graphs for now.")

    G = nx.Graph()
    G.add_nodes_from(data["nodes"])
    for u, v, attrs in data["edges"]:
        G.add_edge(u, v, **(attrs or {}))

    spec = GraphSpec(
        name=data.get("name", path.stem),
        source=data.get("source", 0),
        weight=data.get("weight", None),
    )
    return G, spec