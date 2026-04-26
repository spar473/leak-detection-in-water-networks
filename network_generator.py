#!/usr/bin/env python3
"""
Comprehensive network generator for water distribution systems.

Generates diverse network topologies with customizable parameters.
Replaces static network files, enables reproducible experiments.

Supports:
- Ring networks (series loops)
- Random networks (Erdős-Rényi)
- Grid networks (2D mesh)
- Scale-free networks (power-law degree distribution)

Output: JSON files compatible with forward model loaders
"""

import numpy as np
import json
import argparse
import sys
from pathlib import Path
from typing import Tuple, List, Dict, Optional
import networkx as nx

from project_paths import GENERATED_NETWORK_DIR

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")


class NetworkTopologyGenerator:
    """Generate diverse water network topologies."""
    
    @staticmethod
    def ring_network(
        num_nodes: int,
        pipe_length: float = 1000.0,
        pipe_diameter: float = 250.0,
        roughness: float = 130.0,
        seed: Optional[int] = None
    ) -> nx.Graph:
        """
        Generate ring network topology (nodes connected in sequence).
        
        Args:
            num_nodes (int): Number of nodes
            pipe_length (float): Pipe length [m]
            pipe_diameter (float): Pipe diameter [mm]
            roughness (float): Roughness coefficient
            seed (int, optional): Random seed
        
        Returns:
            nx.Graph: Network graph with edge attributes
        """
        if seed is not None:
            np.random.seed(seed)
        
        G = nx.Graph()
        
        # Add nodes
        for i in range(num_nodes):
            G.add_node(i, demand=0.0)
        
        # Add edges (ring: 0-1, 1-2, ..., n-1-0)
        for i in range(num_nodes):
            next_node = (i + 1) % num_nodes
            
            # Vary pipe parameters slightly if desired
            length = pipe_length * np.random.uniform(0.9, 1.1)
            diameter = pipe_diameter * np.random.uniform(0.95, 1.05)
            
            G.add_edge(i, next_node, 
                      length=length,
                      diameter=diameter,
                      roughness=roughness)
        
        return G
    
    @staticmethod
    def random_network(
        num_nodes: int,
        edge_probability: float = 0.3,
        pipe_length_range: Tuple[float, float] = (800.0, 1200.0),
        pipe_diameter_range: Tuple[float, float] = (200.0, 300.0),
        roughness: float = 130.0,
        seed: Optional[int] = None
    ) -> nx.Graph:
        """
        Generate random Erdős-Rényi network.
        
        Args:
            num_nodes (int): Number of nodes
            edge_probability (float): Probability of edge between any two nodes
            pipe_length_range (tuple): [min, max] pipe length [m]
            pipe_diameter_range (tuple): [min, max] pipe diameter [mm]
            roughness (float): Roughness coefficient
            seed (int, optional): Random seed
        
        Returns:
            nx.Graph: Random network graph
        """
        if seed is not None:
            np.random.seed(seed)
        
        G = nx.erdos_renyi_graph(num_nodes, edge_probability, seed=seed)
        
        # Add demands to nodes
        for node in G.nodes():
            G.nodes[node]['demand'] = 0.0
        
        # Add pipe parameters to edges
        for i, j in G.edges():
            length = np.random.uniform(*pipe_length_range)
            diameter = np.random.uniform(*pipe_diameter_range)
            
            G[i][j]['length'] = length
            G[i][j]['diameter'] = diameter
            G[i][j]['roughness'] = roughness
        
        return G
    
    @staticmethod
    def grid_network(
        rows: int,
        cols: int,
        grid_spacing: float = 1000.0,
        pipe_diameter: float = 250.0,
        roughness: float = 130.0,
        seed: Optional[int] = None
    ) -> nx.Graph:
        """
        Generate 2D grid mesh network.
        
        Args:
            rows (int): Number of rows
            cols (int): Number of columns
            grid_spacing (float): Distance between adjacent nodes [m]
            pipe_diameter (float): Pipe diameter [mm]
            roughness (float): Roughness coefficient
            seed (int, optional): Random seed
        
        Returns:
            nx.Graph: Grid network graph
        """
        if seed is not None:
            np.random.seed(seed)
        
        G = nx.grid_2d_graph(rows, cols)
        
        # Relabel nodes to 0, 1, 2, ...
        mapping = {node: i for i, node in enumerate(G.nodes())}
        G = nx.relabel_nodes(G, mapping)
        
        # Add demands
        for node in G.nodes():
            G.nodes[node]['demand'] = 0.0
        
        # Add pipe parameters (based on grid position)
        for i, j in G.edges():
            # Horizontal vs vertical pipes may differ
            row_i, col_i = divmod(i, cols)
            row_j, col_j = divmod(j, cols)
            
            # Length varies slightly
            length = grid_spacing * np.random.uniform(0.95, 1.05)
            diameter = pipe_diameter * np.random.uniform(0.95, 1.05)
            
            G[i][j]['length'] = length
            G[i][j]['diameter'] = diameter
            G[i][j]['roughness'] = roughness
        
        return G
    
    @staticmethod
    def scale_free_network(
        num_nodes: int,
        attachment_edges: int = 2,
        pipe_length_range: Tuple[float, float] = (800.0, 1200.0),
        pipe_diameter_range: Tuple[float, float] = (200.0, 300.0),
        roughness: float = 130.0,
        seed: Optional[int] = None
    ) -> nx.Graph:
        """
        Generate scale-free (Barabási-Albert) network.
        
        Args:
            num_nodes (int): Number of nodes
            attachment_edges (int): New edges per node (preferential attachment)
            pipe_length_range (tuple): [min, max] pipe length [m]
            pipe_diameter_range (tuple): [min, max] pipe diameter [mm]
            roughness (float): Roughness coefficient
            seed (int, optional): Random seed
        
        Returns:
            nx.Graph: Scale-free network graph
        """
        if seed is not None:
            np.random.seed(seed)
        
        G = nx.barabasi_albert_graph(num_nodes, attachment_edges, seed=seed)
        
        # Add demands
        for node in G.nodes():
            G.nodes[node]['demand'] = 0.0
        
        # Add pipe parameters
        for i, j in G.edges():
            length = np.random.uniform(*pipe_length_range)
            diameter = np.random.uniform(*pipe_diameter_range)
            
            G[i][j]['length'] = length
            G[i][j]['diameter'] = diameter
            G[i][j]['roughness'] = roughness
        
        return G


class DemandProfileGenerator:
    """Generate diverse demand profiles for networks."""
    
    @staticmethod
    def uniform_demands(num_nodes: int, demand_per_node: float = 0.05) -> np.ndarray:
        """
        Uniform demand at all nodes except source (node 0).
        
        Args:
            num_nodes (int): Number of nodes
            demand_per_node (float): Demand at each node [m³/s]
        
        Returns:
            np.ndarray: Demand vector (sum = 0, node 0 is source)
        """
        demands = np.full(num_nodes, demand_per_node)
        demands[0] = -(num_nodes - 1) * demand_per_node  # Source supplies
        return demands
    
    @staticmethod
    def random_demands(
        num_nodes: int,
        demand_range: Tuple[float, float] = (0.01, 0.1),
        seed: Optional[int] = None
    ) -> np.ndarray:
        """
        Random demands at each node.
        
        Args:
            num_nodes (int): Number of nodes
            demand_range (tuple): [min, max] demand per node [m³/s]
            seed (int, optional): Random seed
        
        Returns:
            np.ndarray: Demand vector (balanced)
        """
        if seed is not None:
            np.random.seed(seed)
        
        demands = np.random.uniform(*demand_range, size=num_nodes - 1)
        source_demand = -np.sum(demands)  # Source supplies everything
        demands = np.concatenate([[source_demand], demands])
        
        return demands
    
    @staticmethod
    def peak_valley_demands(
        num_nodes: int,
        peak_demand: float = 0.1,
        valley_demand: float = 0.02,
        ratio: float = 0.5
    ) -> np.ndarray:
        """
        Demands concentrated in peak nodes, low in valley.
        
        Args:
            num_nodes (int): Number of nodes
            peak_demand (float): High demand [m³/s]
            valley_demand (float): Low demand [m³/s]
            ratio (float): Fraction of nodes with peak demand
        
        Returns:
            np.ndarray: Demand vector (balanced)
        """
        num_peaks = max(1, int(num_nodes * ratio))
        
        demands = np.full(num_nodes - 1, valley_demand)
        peak_indices = np.random.choice(num_nodes - 1, size=num_peaks, replace=False)
        demands[peak_indices] = peak_demand
        
        source_demand = -np.sum(demands)
        demands = np.concatenate([[source_demand], demands])
        
        return demands


class NetworkExporter:
    """Export networks to JSON format compatible with forward model."""
    
    @staticmethod
    def to_json(
        G: nx.Graph,
        demands: Optional[np.ndarray] = None,
        filename: Optional[str] = None,
        output_dir: str = str(GENERATED_NETWORK_DIR)
    ) -> Dict:
        """
        Export network to JSON (networkx format).
        
        Args:
            G (nx.Graph): Network graph
            demands (np.ndarray, optional): Demand vector
            filename (str, optional): Output filename (auto-generated if None)
            output_dir (str): Output directory
        
        Returns:
            dict: JSON-serializable network representation
        """
        output_dir = Path(output_dir)
        output_dir.mkdir(parents=True, exist_ok=True)
        
        num_nodes = G.number_of_nodes()
        num_edges = G.number_of_edges()
        
        # Generate filename if not provided
        if filename is None:
            filename = f"network_n{num_nodes}_e{num_edges}_{np.random.randint(1000, 9999)}.json"
        
        # Build nodes list
        nodes_list = []
        for node in sorted(G.nodes()):
            node_data = {'id': node}
            if demands is not None and node < len(demands):
                node_data['demand'] = float(demands[node])
            elif 'demand' in G.nodes[node]:
                node_data['demand'] = float(G.nodes[node]['demand'])
            nodes_list.append(node_data)
        
        # Build edges list
        edges_list = []
        for i, j in G.edges():
            edge_data = {
                'source': int(i),
                'target': int(j),
                'length': float(G[i][j].get('length', 1000.0)),
                'diameter': float(G[i][j].get('diameter', 250.0)),
                'roughness': float(G[i][j].get('roughness', 130.0))
            }
            edges_list.append(edge_data)
        
        # Build network dict
        network_dict = {
            'nodes': nodes_list,
            'edges': edges_list,
            'directed': False,
            'num_nodes': num_nodes,
            'num_edges': num_edges,
            'metadata': {
                'generated': True,
                'demands': demands.tolist() if demands is not None else None
            }
        }
        
        # Save to JSON
        output_path = output_dir / filename
        with open(output_path, 'w') as f:
            json.dump(network_dict, f, indent=2)
        
        print(f"✓ Saved: {output_path}")
        print(f"  Nodes: {num_nodes}, Edges: {num_edges}")
        if demands is not None:
            print(f"  Demands: sum={np.sum(demands):.2e} (should be ~0)")
        
        return network_dict


def build_connected_topology(args, seed):
    """Generate a topology and retry random graphs until connected."""
    if args.type == 'ring':
        return NetworkTopologyGenerator.ring_network(
            num_nodes=args.nodes,
            pipe_length=args.pipe_length,
            pipe_diameter=args.diameter,
            roughness=args.roughness,
            seed=seed,
        )

    if args.type == 'grid':
        return NetworkTopologyGenerator.grid_network(
            rows=args.rows,
            cols=args.cols,
            grid_spacing=args.pipe_length,
            pipe_diameter=args.diameter,
            roughness=args.roughness,
            seed=seed,
        )

    if args.type == 'scale-free':
        return NetworkTopologyGenerator.scale_free_network(
            num_nodes=args.nodes,
            attachment_edges=int(args.edges),
            pipe_length_range=(args.pipe_length, args.pipe_length_max),
            pipe_diameter_range=(args.diameter, args.diameter_max),
            roughness=args.roughness,
            seed=seed,
        )

    for attempt in range(25):
        local_seed = None if seed is None else seed + attempt
        graph = NetworkTopologyGenerator.random_network(
            num_nodes=args.nodes,
            edge_probability=args.edges,
            pipe_length_range=(args.pipe_length, args.pipe_length_max),
            pipe_diameter_range=(args.diameter, args.diameter_max),
            roughness=args.roughness,
            seed=local_seed,
        )
        if graph.number_of_edges() > 0 and nx.is_connected(graph):
            return graph

    raise RuntimeError("Failed to generate a connected random network after 25 attempts.")


def main():
    parser = argparse.ArgumentParser(
        description='Generate diverse water network topologies'
    )
    
    # Network topology
    parser.add_argument(
        '--type',
        type=str,
        choices=['ring', 'random', 'grid', 'scale-free'],
        default='ring',
        help='Network topology type'
    )
    
    # Size parameters
    parser.add_argument(
        '--nodes',
        type=int,
        default=10,
        help='Number of nodes'
    )
    parser.add_argument(
        '--edges',
        type=float,
        default=0.3,
        help='Edge density (for random) or attachment edges (for scale-free)'
    )
    parser.add_argument(
        '--rows',
        type=int,
        default=5,
        help='Number of rows (for grid)'
    )
    parser.add_argument(
        '--cols',
        type=int,
        default=5,
        help='Number of columns (for grid)'
    )
    
    # Pipe parameters
    parser.add_argument(
        '--pipe-length',
        type=float,
        default=1000.0,
        help='Pipe length [m] (or min for random range)'
    )
    parser.add_argument(
        '--pipe-length-max',
        type=float,
        default=1200.0,
        help='Max pipe length for random range [m]'
    )
    parser.add_argument(
        '--diameter',
        type=float,
        default=250.0,
        help='Pipe diameter [mm] (or min for random range)'
    )
    parser.add_argument(
        '--diameter-max',
        type=float,
        default=300.0,
        help='Max pipe diameter for random range [mm]'
    )
    parser.add_argument(
        '--roughness',
        type=float,
        default=130.0,
        help='Hazen-Williams roughness coefficient'
    )
    
    # Demand parameters
    parser.add_argument(
        '--demand-type',
        type=str,
        choices=['uniform', 'random', 'peak-valley'],
        default='uniform',
        help='Demand profile type'
    )
    parser.add_argument(
        '--demand-per-node',
        type=float,
        default=0.05,
        help='Demand per node [m³/s] (for uniform)'
    )
    parser.add_argument(
        '--demand-min',
        type=float,
        default=0.01,
        help='Min demand [m³/s] (for random)'
    )
    parser.add_argument(
        '--demand-max',
        type=float,
        default=0.1,
        help='Max demand [m³/s] (for random)'
    )
    
    # Output
    parser.add_argument(
        '--output',
        type=str,
        default=str(GENERATED_NETWORK_DIR),
        help='Output directory'
    )
    parser.add_argument(
        '--name',
        type=str,
        default=None,
        help='Output filename (auto-generated if not specified)'
    )
    parser.add_argument(
        '--seed',
        type=int,
        default=None,
        help='Random seed for reproducibility'
    )
    parser.add_argument(
        '--count',
        type=int,
        default=1,
        help='Generate multiple networks with different seeds'
    )
    
    args = parser.parse_args()
    
    print("\n" + "="*80)
    print("NETWORK GENERATOR")
    print("="*80)
    
    # Generate networks
    for run in range(args.count):
        print(f"\n[RUN {run + 1}/{args.count}]")
        
        seed = None if args.seed is None else args.seed + run
        
        # Generate topology
        print(f"Generating {args.type} network...")
        G = build_connected_topology(args, seed)
        
        # Generate demand profile
        print(f"Generating {args.demand_type} demands...")
        if args.demand_type == 'uniform':
            demands = DemandProfileGenerator.uniform_demands(
                num_nodes=G.number_of_nodes(),
                demand_per_node=args.demand_per_node
            )
        
        elif args.demand_type == 'random':
            demands = DemandProfileGenerator.random_demands(
                num_nodes=G.number_of_nodes(),
                demand_range=(args.demand_min, args.demand_max),
                seed=seed
            )
        
        elif args.demand_type == 'peak-valley':
            demands = DemandProfileGenerator.peak_valley_demands(
                num_nodes=G.number_of_nodes(),
                peak_demand=args.demand_max,
                valley_demand=args.demand_min
            )
        
        # Export
        filename = args.name
        if args.count > 1:
            base = args.name.replace('.json', '') if args.name else None
            filename = f"{base}_seed{seed}.json" if base else None
        
        NetworkExporter.to_json(
            G=G,
            demands=demands,
            filename=filename,
            output_dir=args.output
        )
    
    print("\n" + "="*80)
    print(f"✓ GENERATION COMPLETE ({args.count} network(s))")
    print("="*80 + "\n")


if __name__ == '__main__':
    main()
