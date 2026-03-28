"""Unified random network generation for both forward and inverse models."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Optional
import numpy as np
import networkx as nx


@dataclass(frozen=True)
class NetworkParams:
    """Parameters for random network generation."""
    n_nodes: int = 15
    n_edges: Optional[int] = None  # if None, use n_nodes + random_ratio
    random_ratio: float = 1.5  # edges = n_nodes * ratio
    seed: int = 0
    
    # Physical parameters (used by both models)
    capacity_min: float = 40.0
    capacity_max: float = 80.0
    pipe_leak_rate_min: float = 0.0
    pipe_leak_rate_max: float = 0.05
    node_leak_rate_min: float = 0.0
    node_leak_rate_max: float = 0.25
    demand_min: float = 5.0
    demand_max: float = 30.0


def generate_random_network(
    params: NetworkParams,
) -> tuple[nx.DiGraph, dict[tuple[int, int], dict[str, float]], dict[int, dict[str, float]]]:
    """
    Generate a random directed network with random edge and node attributes.
    
    Returns:
        G: NetworkX DiGraph with edge attributes (capacity, leak_rate)
        edge_attrs: Dict mapping (u,v) -> {capacity, leak_rate}
        node_attrs: Dict mapping node -> {demand, leak_rate}
    """
    rng = np.random.default_rng(params.seed)
    
    # Generate random graph structure
    n_nodes = params.n_nodes
    n_edges = params.n_edges or int(n_nodes * params.random_ratio)
    
    # Create connected directed graph via a spanning star + random edges
    G = nx.DiGraph()
    G.add_nodes_from(range(n_nodes))
    
    # Ensure source-reachable connectivity: create a directed chain from source.
    visited = {0}
    current = 0
    for _ in range(n_nodes - 1):
        candidates = [v for v in range(n_nodes) if v not in visited]
        if not candidates:
            break
        next_node = int(rng.choice(candidates))
        G.add_edge(current, next_node)
        visited.add(next_node)
        current = next_node
    
    # Add remaining edges randomly
    edges_so_far = G.number_of_edges()
    while edges_so_far < n_edges:
        u = int(rng.integers(0, n_nodes))
        v = int(rng.integers(0, n_nodes))
        if u != v and not G.has_edge(u, v):
            G.add_edge(u, v)
            edges_so_far += 1
    
    # Add edge attributes (capacity, pipe leak rate)
    edge_attrs = {}
    for u, v in G.edges():
        capacity = float(rng.uniform(params.capacity_min, params.capacity_max))
        leak_rate = float(rng.uniform(params.pipe_leak_rate_min, params.pipe_leak_rate_max))
        G[u][v]["capacity"] = capacity
        G[u][v]["leak_rate"] = leak_rate
        edge_attrs[(u, v)] = {"capacity": capacity, "leak_rate": leak_rate}
    
    # Add node attributes (demand, node leak rate).
    # For LP feasibility in Main_v2:
    # - Source gets fixed negative supply based on source-out capacity.
    # - All non-source nodes have demand 0.0 and act as transit/sink.
    node_attrs: dict[int, dict[str, float]] = {}

    source_out_capacity = sum(float(G[0][v]["capacity"]) for _, v in G.out_edges(0))
    source_supply = max(1.0, 0.5 * source_out_capacity)
    
    # Source supplies total demand (negative = supply)
    node_attrs[0] = {
        "demand": -source_supply,
        "leak_rate": 0.0,  # source doesn't leak
    }
    G.nodes[0]["demand"] = -source_supply
    G.nodes[0]["leak_rate"] = 0.0
    
    # Other nodes: zero demand and random node leak.
    for node in range(1, n_nodes):
        demand = 0.0
        leak_rate = float(rng.uniform(params.node_leak_rate_min, params.node_leak_rate_max))
        node_attrs[node] = {"demand": demand, "leak_rate": leak_rate}
        G.nodes[node]["demand"] = demand
        G.nodes[node]["leak_rate"] = leak_rate
    
    return G, edge_attrs, node_attrs


def export_to_csv_format(
    G: nx.DiGraph,
    edge_attrs: dict,
    node_attrs: dict,
) -> tuple[str, str]:
    """
    Export network to CSV format compatible with Main.py.
    
    Returns:
        (edges_csv, demands_csv)
    """
    # Build edges CSV
    edges_lines = ["u,v,capacity,leak_rate"]
    for (u, v), attrs in edge_attrs.items():
        edges_lines.append(
            f"{u},{v},{attrs['capacity']:.2f},{attrs['leak_rate']:.4f}"
        )
    edges_csv = "\n".join(edges_lines)
    
    # Build demands CSV
    demands_lines = ["node,demand,leak_rate"]
    for node in sorted(node_attrs.keys()):
        attrs = node_attrs[node]
        demands_lines.append(
            f"{node},{attrs['demand']:.2f},{attrs['leak_rate']:.4f}"
        )
    demands_csv = "\n".join(demands_lines)
    
    return edges_csv, demands_csv
