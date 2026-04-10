"""
Network loaders - construct WaterNetwork from JSON or CSV formats.
"""

import json
import numpy as np
from core.network import WaterNetwork


def load_network_from_json(json_path, roughness=130.0, diameter_mm=250.0):
    """
    Load network from JSON file (networkx-style in P4P format).
    
    Args:
        json_path (str): Path to JSON network file
        roughness (float): Hazen-Williams roughness coefficient for all pipes
        diameter_mm (float): Pipe diameter in mm for all pipes
    
    Returns:
        WaterNetwork: Constructed network
    """
    with open(json_path, 'r') as f:
        data = json.load(f)
    
    nodes = np.array(data['nodes'])
    
    # Extract edges: list of [src, tgt, {attr}]
    edges_raw = data['edges']
    edges = []
    lengths = []
    
    for edge_data in edges_raw:
        if len(edge_data) == 3:
            src, tgt, attrs = edge_data
            edges.append([src, tgt])
            # Use capacity as proxy for length if available
            if 'capacity' in attrs:
                lengths.append(attrs['capacity'] * 10)  # Heuristic scaling
            else:
                lengths.append(1000.0)
        else:
            src, tgt = edge_data[:2]
            edges.append([src, tgt])
            lengths.append(1000.0)
    
    edges = np.array(edges, dtype=int)
    lengths = np.array(lengths, dtype=float)
    
    # Create demands - assume uniform 0.01 m³/s at each node
    # (will be overridden by specific scenarios)
    num_nodes = len(nodes)
    demands = np.ones(num_nodes) * 0.01
    
    # Create pipe parameters
    params = {
        'roughness': np.ones(len(edges)) * roughness,
        'diameter': np.ones(len(edges)) * diameter_mm,
        'length': lengths,
    }
    
    return WaterNetwork(nodes, edges, demands, params)


def load_network_simple(num_nodes=4, num_edges=4, seed=None):
    """
    Create a simple ring or grid network for testing.
    
    Args:
        num_nodes (int): Number of nodes
        num_edges (int): Number of edges
        seed (int, optional): Random seed
    
    Returns:
        WaterNetwork: Test network
    """
    if seed is not None:
        np.random.seed(seed)
    
    nodes = np.arange(num_nodes)
    
    # Simple ring topology
    edges = []
    for i in range(num_nodes):
        edges.append([i, (i + 1) % num_nodes])
    
    edges = np.array(edges[:num_edges], dtype=int)
    
    # Demands: concentrate at last few nodes
    demands = np.zeros(num_nodes)
    demands[-2:] = 0.1 / 2
    
    params = {
        'roughness': 130 * np.ones(len(edges)),
        'diameter': 250 * np.ones(len(edges)),
        'length': 1000 * np.ones(len(edges)),
    }
    
    return WaterNetwork(nodes, edges, demands, params)
