from __future__ import annotations

"""Network persistence helpers for forward steady-state experiments."""

from dataclasses import dataclass
from pathlib import Path
from typing import Any
import json

import networkx as nx


@dataclass(frozen=True)
class GraphSpec:
    name: str
    source: int = 0


def save_graph_json(G: nx.DiGraph, spec: GraphSpec, path: str | Path) -> None:
    """Serialize a directed graph and metadata to JSON."""
    out = Path(path)
    out.parent.mkdir(parents=True, exist_ok=True)

    data: dict[str, Any] = {
        "name": spec.name,
        "source": int(spec.source),
        "directed": True,
        "nodes": [
            {
                "id": int(n),
                "demand": float(G.nodes[n].get("demand", 0.0)),
                "leak_rate": float(G.nodes[n].get("leak_rate", 0.0)),
            }
            for n in G.nodes()
        ],
        "edges": [
            {
                "u": int(u),
                "v": int(v),
                "capacity": float(G[u][v].get("capacity", 0.0)),
                "leak_rate": float(G[u][v].get("leak_rate", 0.0)),
            }
            for u, v in G.edges()
        ],
    }
    out.write_text(json.dumps(data, indent=2))


def load_graph_json(path: str | Path) -> tuple[nx.DiGraph, GraphSpec]:
    """Load a directed graph saved by save_graph_json."""
    p = Path(path)
    data = json.loads(p.read_text())

    if not data.get("directed", False):
        raise ValueError("Expected directed graph JSON for forward model.")

    G = nx.DiGraph()
    for node in data["nodes"]:
        nid = int(node["id"])
        G.add_node(
            nid,
            demand=float(node.get("demand", 0.0)),
            leak_rate=float(node.get("leak_rate", 0.0)),
        )

    for edge in data["edges"]:
        u = int(edge["u"])
        v = int(edge["v"])
        G.add_edge(
            u,
            v,
            capacity=float(edge.get("capacity", 0.0)),
            leak_rate=float(edge.get("leak_rate", 0.0)),
        )

    spec = GraphSpec(name=data.get("name", p.stem), source=int(data.get("source", 0)))
    return G, spec
