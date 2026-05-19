#!/usr/bin/env python3
"""
Network generator for water distribution leak-detection experiments.

Supports connected random and scale-free topologies with:
- exact total node count
- exact source-node count
- exact demand-node count
- exact pipe/edge count
- balanced nodal demands

Output JSON files are compatible with the forward model loader.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Dict, Optional, Tuple

import networkx as nx
import numpy as np

from project_paths import GENERATED_NETWORK_DIR

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")


class NetworkTopologyGenerator:
    """Generate connected water network topologies."""

    @staticmethod
    def _validate_edge_count(num_nodes: int, num_edges: int) -> None:
        """Validate exact edge count for a connected undirected simple graph."""
        if num_nodes < 1:
            raise ValueError("--nodes must be at least 1")

        min_edges = max(0, num_nodes - 1)
        max_edges = num_nodes * (num_nodes - 1) // 2

        if num_edges < min_edges:
            raise ValueError(
                f"--edges must be at least {min_edges} to keep {num_nodes} nodes connected"
            )
        if num_edges > max_edges:
            raise ValueError(
                f"--edges must be at most {max_edges} for a simple graph with {num_nodes} nodes"
            )

    @staticmethod
    def _add_pipe_parameters(
        G: nx.Graph,
        pipe_length_range: Tuple[float, float],
        pipe_diameter_range: Tuple[float, float],
        roughness: float,
    ) -> nx.Graph:
        """Attach randomized pipe parameters to every edge."""
        for i, j in G.edges():
            G[i][j]["length"] = float(np.random.uniform(*pipe_length_range))
            G[i][j]["diameter"] = float(np.random.uniform(*pipe_diameter_range))
            G[i][j]["roughness"] = float(roughness)
        return G

    @staticmethod
    def random_network(
        num_nodes: int,
        num_edges: int,
        pipe_length_range: Tuple[float, float] = (800.0, 1200.0),
        pipe_diameter_range: Tuple[float, float] = (200.0, 300.0),
        roughness: float = 130.0,
        seed: Optional[int] = None,
    ) -> nx.Graph:
        """
        Generate a connected random network with exactly `num_edges` pipes.

        The generator first creates a random spanning tree, then adds random
        missing edges until the requested edge count is reached.
        """
        if seed is not None:
            np.random.seed(seed)

        NetworkTopologyGenerator._validate_edge_count(num_nodes, num_edges)

        G = nx.Graph()
        G.add_nodes_from(range(num_nodes))

        if num_nodes > 1:
            for node in range(1, num_nodes):
                parent = int(np.random.randint(0, node))
                G.add_edge(parent, node)

        missing_edges = [
            (i, j)
            for i in range(num_nodes)
            for j in range(i + 1, num_nodes)
            if not G.has_edge(i, j)
        ]
        np.random.shuffle(missing_edges)

        extra_needed = num_edges - G.number_of_edges()
        for edge in missing_edges[:extra_needed]:
            G.add_edge(*edge)

        if G.number_of_edges() != num_edges:
            raise RuntimeError(f"Could not generate random graph with exactly {num_edges} edges")

        return NetworkTopologyGenerator._add_pipe_parameters(
            G,
            pipe_length_range=pipe_length_range,
            pipe_diameter_range=pipe_diameter_range,
            roughness=roughness,
        )

    @staticmethod
    def scale_free_network(
        num_nodes: int,
        num_edges: int,
        attachment_edges: int = 2,
        pipe_length_range: Tuple[float, float] = (800.0, 1200.0),
        pipe_diameter_range: Tuple[float, float] = (200.0, 300.0),
        roughness: float = 130.0,
        seed: Optional[int] = None,
    ) -> nx.Graph:
        """
        Generate a scale-free network adjusted to exactly `num_edges` pipes.

        A Barabasi-Albert graph provides the degree structure. The generator
        removes random non-bridge edges if it has too many edges, or adds random
        missing edges if it has too few.
        """
        if seed is not None:
            np.random.seed(seed)

        NetworkTopologyGenerator._validate_edge_count(num_nodes, num_edges)

        if num_nodes == 1:
            G = nx.empty_graph(1)
        else:
            attachment_edges = max(1, min(int(attachment_edges), num_nodes - 1))
            G = nx.barabasi_albert_graph(num_nodes, attachment_edges, seed=seed)

            while G.number_of_edges() > num_edges:
                bridges = {tuple(sorted(edge)) for edge in nx.bridges(G)}
                removable = [
                    edge for edge in G.edges()
                    if tuple(sorted(edge)) not in bridges
                ]
                if not removable:
                    break
                edge_idx = int(np.random.randint(0, len(removable)))
                G.remove_edge(*removable[edge_idx])

            missing_edges = [
                (i, j)
                for i in range(num_nodes)
                for j in range(i + 1, num_nodes)
                if not G.has_edge(i, j)
            ]
            np.random.shuffle(missing_edges)

            extra_needed = num_edges - G.number_of_edges()
            for edge in missing_edges[:extra_needed]:
                G.add_edge(*edge)

            if G.number_of_edges() != num_edges:
                raise RuntimeError(
                    f"Could not adjust scale-free graph to exactly {num_edges} edges"
                )

        return NetworkTopologyGenerator._add_pipe_parameters(
            G,
            pipe_length_range=pipe_length_range,
            pipe_diameter_range=pipe_diameter_range,
            roughness=roughness,
        )


class DemandProfileGenerator:
    """Generate balanced demand profiles with explicit source and demand nodes."""

    @staticmethod
    def choose_source_and_demand_nodes(
        num_nodes: int,
        num_sources: int,
        num_demand_nodes: int,
        seed: Optional[int] = None,
    ) -> Tuple[np.ndarray, np.ndarray]:
        """Choose source nodes and demand nodes without overlap."""
        if num_sources < 1:
            raise ValueError("--sources must be at least 1")
        if num_sources > num_nodes:
            raise ValueError("--sources cannot exceed --nodes")
        if num_demand_nodes < 0:
            raise ValueError("--demand-nodes cannot be negative")
        if num_sources + num_demand_nodes > num_nodes:
            raise ValueError("--sources + --demand-nodes cannot exceed --nodes")

        rng = np.random.RandomState(seed)
        nodes = np.arange(num_nodes)

        # Keep node 0 as a source for compatibility with the forward solver.
        remaining = nodes[1:]
        extra_sources = (
            rng.choice(remaining, size=num_sources - 1, replace=False)
            if num_sources > 1
            else np.array([], dtype=int)
        )
        source_nodes = np.sort(np.concatenate([[0], extra_sources]).astype(int))

        candidate_demands = np.array([node for node in nodes if node not in set(source_nodes)])
        demand_nodes = (
            rng.choice(candidate_demands, size=num_demand_nodes, replace=False)
            if num_demand_nodes > 0
            else np.array([], dtype=int)
        )

        return source_nodes, np.sort(demand_nodes.astype(int))

    @staticmethod
    def generate_demands(
        num_nodes: int,
        source_nodes: np.ndarray,
        demand_nodes: np.ndarray,
        demand_type: str = "random",
        demand_per_node: float = 0.05,
        demand_range: Tuple[float, float] = (0.01, 0.1),
        peak_ratio: float = 0.5,
        seed: Optional[int] = None,
    ) -> np.ndarray:
        """
        Generate a balanced nodal demand vector.

        Sources receive negative demand. Demand nodes receive positive demand.
        Any remaining nodes are neutral junctions with zero demand.
        """
        rng = np.random.RandomState(seed)
        demands = np.zeros(num_nodes, dtype=float)

        if len(demand_nodes) == 0:
            return demands

        if demand_type == "uniform":
            positive_demands = np.full(len(demand_nodes), demand_per_node, dtype=float)
        elif demand_type == "random":
            positive_demands = rng.uniform(*demand_range, size=len(demand_nodes))
        elif demand_type == "peak-valley":
            positive_demands = np.full(len(demand_nodes), demand_range[0], dtype=float)
            num_peaks = max(1, int(np.ceil(len(demand_nodes) * peak_ratio)))
            peak_indices = rng.choice(len(demand_nodes), size=num_peaks, replace=False)
            positive_demands[peak_indices] = demand_range[1]
        else:
            raise ValueError(f"Unsupported demand type: {demand_type}")

        demands[demand_nodes] = positive_demands
        total_demand = float(np.sum(positive_demands))
        demands[source_nodes] = -total_demand / len(source_nodes)
        return demands


class NetworkExporter:
    """Export networks to JSON format compatible with forward model."""

    @staticmethod
    def to_json(
        G: nx.Graph,
        demands: Optional[np.ndarray] = None,
        filename: Optional[str] = None,
        output_dir: str = str(GENERATED_NETWORK_DIR),
        source_nodes: Optional[np.ndarray] = None,
        demand_nodes: Optional[np.ndarray] = None,
    ) -> Dict:
        """
        Export network to JSON.

        Args:
            G: Network graph.
            demands: Nodal demand vector.
            filename: Output filename. Auto-generated if not specified.
            output_dir: Output directory.
            source_nodes: Optional list/array of source node IDs.
            demand_nodes: Optional list/array of demand node IDs.
        """
        output_dir = Path(output_dir)
        output_dir.mkdir(parents=True, exist_ok=True)

        num_nodes = G.number_of_nodes()
        num_edges = G.number_of_edges()

        if filename is None:
            filename = f"network_n{num_nodes}_e{num_edges}_{np.random.randint(1000, 9999)}.json"

        source_set = set(np.asarray(source_nodes if source_nodes is not None else [], dtype=int))
        demand_set = set(np.asarray(demand_nodes if demand_nodes is not None else [], dtype=int))

        nodes_list = []
        for node in sorted(G.nodes()):
            if node in source_set:
                role = "source"
            elif node in demand_set:
                role = "demand"
            else:
                role = "junction"

            node_data = {"id": int(node), "role": role}
            if demands is not None and node < len(demands):
                node_data["demand"] = float(demands[node])
            nodes_list.append(node_data)

        edges_list = []
        for i, j in G.edges():
            edges_list.append(
                {
                    "source": int(i),
                    "target": int(j),
                    "length": float(G[i][j].get("length", 1000.0)),
                    "diameter": float(G[i][j].get("diameter", 250.0)),
                    "roughness": float(G[i][j].get("roughness", 130.0)),
                }
            )

        network_dict = {
            "nodes": nodes_list,
            "edges": edges_list,
            "directed": False,
            "num_nodes": num_nodes,
            "num_edges": num_edges,
            "metadata": {
                "generated": True,
                "demands": demands.tolist() if demands is not None else None,
                "source_nodes": sorted(int(node) for node in source_set),
                "demand_nodes": sorted(int(node) for node in demand_set),
                "junction_nodes": [
                    int(node)
                    for node in sorted(G.nodes())
                    if node not in source_set and node not in demand_set
                ],
            },
        }

        output_path = output_dir / filename
        with open(output_path, "w", encoding="utf-8") as f:
            json.dump(network_dict, f, indent=2)

        print(f"Saved: {output_path}")
        print(f"  Nodes: {num_nodes}, Edges: {num_edges}")
        if demands is not None:
            print(f"  Sources: {len(source_set)}, Demand nodes: {len(demand_set)}")
            print(f"  Demands: sum={np.sum(demands):.2e} (should be ~0)")

        return network_dict


def build_connected_topology(args, seed):
    """Generate a connected topology with exactly the requested edge count."""
    if args.type == "scale-free":
        return NetworkTopologyGenerator.scale_free_network(
            num_nodes=args.nodes,
            num_edges=args.edges,
            attachment_edges=args.attachment_edges,
            pipe_length_range=(args.pipe_length, args.pipe_length_max),
            pipe_diameter_range=(args.diameter, args.diameter_max),
            roughness=args.roughness,
            seed=seed,
        )

    return NetworkTopologyGenerator.random_network(
        num_nodes=args.nodes,
        num_edges=args.edges,
        pipe_length_range=(args.pipe_length, args.pipe_length_max),
        pipe_diameter_range=(args.diameter, args.diameter_max),
        roughness=args.roughness,
        seed=seed,
    )


def build_demand_profile(args, seed):
    """Build source/demand node assignments and balanced demands."""
    source_nodes, demand_nodes = DemandProfileGenerator.choose_source_and_demand_nodes(
        num_nodes=args.nodes,
        num_sources=args.sources,
        num_demand_nodes=args.demand_nodes,
        seed=seed,
    )
    demands = DemandProfileGenerator.generate_demands(
        num_nodes=args.nodes,
        source_nodes=source_nodes,
        demand_nodes=demand_nodes,
        demand_type=args.demand_type,
        demand_per_node=args.demand_per_node,
        demand_range=(args.demand_min, args.demand_max),
        peak_ratio=args.peak_ratio,
        seed=seed,
    )
    return demands, source_nodes, demand_nodes


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Generate water network topologies")

    parser.add_argument("--type", choices=["random", "scale-free"], default="random")
    parser.add_argument("--nodes", type=int, default=10, help="Total number of nodes")
    parser.add_argument("--edges", type=int, default=15, help="Exact number of pipes/edges")
    parser.add_argument("--sources", type=int, default=1, help="Number of source nodes")
    parser.add_argument(
        "--demand-nodes",
        type=int,
        default=None,
        help="Number of demand nodes. Defaults to all non-source nodes.",
    )
    parser.add_argument(
        "--attachment-edges",
        type=int,
        default=2,
        help="Preferential-attachment edges for scale-free topology before exact-edge adjustment",
    )

    parser.add_argument("--pipe-length", type=float, default=1000.0, help="Min pipe length [m]")
    parser.add_argument("--pipe-length-max", type=float, default=1200.0, help="Max pipe length [m]")
    parser.add_argument("--diameter", type=float, default=250.0, help="Min pipe diameter [mm]")
    parser.add_argument("--diameter-max", type=float, default=300.0, help="Max pipe diameter [mm]")
    parser.add_argument("--roughness", type=float, default=130.0, help="Hazen-Williams roughness")

    parser.add_argument(
        "--demand-type",
        choices=["uniform", "random", "peak-valley"],
        default="random",
        help="Demand profile type",
    )
    parser.add_argument("--demand-per-node", type=float, default=0.05, help="Demand per demand node")
    parser.add_argument("--demand-min", type=float, default=0.01, help="Min demand for random/valley")
    parser.add_argument("--demand-max", type=float, default=0.1, help="Max demand for random/peak")
    parser.add_argument("--peak-ratio", type=float, default=0.5, help="Peak fraction for peak-valley")

    parser.add_argument("--output", type=str, default=str(GENERATED_NETWORK_DIR))
    parser.add_argument("--name", type=str, default=None, help="Output filename")
    parser.add_argument("--seed", type=int, default=None)
    parser.add_argument("--count", type=int, default=1)

    args = parser.parse_args()
    if args.demand_nodes is None:
        args.demand_nodes = args.nodes - args.sources
    return args


def main():
    args = parse_args()

    print("\n" + "=" * 80)
    print("NETWORK GENERATOR")
    print("=" * 80)

    for run in range(args.count):
        print(f"\n[RUN {run + 1}/{args.count}]")
        seed = None if args.seed is None else args.seed + run

        print(f"Generating {args.type} network...")
        G = build_connected_topology(args, seed)

        print(f"Generating {args.demand_type} demands...")
        demands, source_nodes, demand_nodes = build_demand_profile(args, seed)

        filename = args.name
        if args.count > 1:
            base = args.name.replace(".json", "") if args.name else None
            filename = f"{base}_seed{seed}.json" if base else None

        NetworkExporter.to_json(
            G=G,
            demands=demands,
            filename=filename,
            output_dir=args.output,
            source_nodes=source_nodes,
            demand_nodes=demand_nodes,
        )

    print("\n" + "=" * 80)
    print(f"GENERATION COMPLETE ({args.count} network(s))")
    print("=" * 80 + "\n")


if __name__ == "__main__":
    main()
