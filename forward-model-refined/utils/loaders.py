"""
Network loaders - construct WaterNetwork from JSON or CSV formats.
"""

import json
import numpy as np
from core.network import WaterNetwork


#: A network JSON opts into explicit solver resistances by setting this
#: top-level key. Datasets that omit it keep the historical behaviour, where
#: r is always recomputed from length/diameter/roughness. The opt-in is
#: deliberately explicit so that a *reporting* resistance column present on an
#: existing artefact (for example the rounded ``hazen_williams_r_si`` in the
#: canonical parent package) can never become hydraulic input by accident.
EXPLICIT_RESISTANCE_MODE = "explicit_equivalent_hazen_williams_r_si"
RESISTANCE_MODE_KEY = "solver_resistance_mode"
EXPLICIT_RESISTANCE_EDGE_FIELD = "equivalent_hazen_williams_r_si"


def load_network_from_json(json_path, roughness=130.0, diameter_mm=250.0):
    """
    Load network from JSON file (networkx-style in P4P or generator format).
    
    Supports both old P4P format and new generator format.

    If the JSON declares ``solver_resistance_mode ==
    "explicit_equivalent_hazen_williams_r_si"``, each edge's
    ``equivalent_hazen_williams_r_si`` value is passed to the solver as the
    authoritative resistance instead of being recomputed. Without that
    declaration the loader behaves exactly as before.
    
    Args:
        json_path (str): Path to JSON network file
        roughness (float): Hazen-Williams roughness coefficient for all pipes
        diameter_mm (float): Pipe diameter in mm for all pipes
    
    Returns:
        WaterNetwork: Constructed network
    """
    with open(json_path, 'r') as f:
        data = json.load(f)
    
    # Determine format and extract nodes
    if 'nodes' in data and isinstance(data['nodes'], list):
        # New generator format: list of dicts with 'id' key
        if len(data['nodes']) > 0 and isinstance(data['nodes'][0], dict):
            nodes = np.array([node['id'] for node in data['nodes']], dtype=int)
            # Extract demands if available
            if 'demand' in data['nodes'][0]:
                demands = np.array([node.get('demand', 0.0) for node in data['nodes']], dtype=float)
            else:
                demands = None
        else:
            # Old format: list of node IDs
            nodes = np.array(data['nodes'], dtype=int)
            demands = None
    else:
        nodes = np.array(data.get('nodes', []), dtype=int)
        demands = None
    
    # Extract edges with parameters
    edges_raw = data.get('edges', [])
    edges = []
    lengths = []
    diameters = []
    roughnesses = []
    
    for edge_data in edges_raw:
        if isinstance(edge_data, dict):
            # New generator format: dict with source, target, length, diameter, roughness
            src = edge_data['source']
            tgt = edge_data['target']
            length = edge_data.get('length', 1000.0)
            diameter = edge_data.get('diameter', diameter_mm)
            rough = edge_data.get('roughness', roughness)
            
            edges.append([src, tgt])
            lengths.append(length)
            diameters.append(diameter)
            roughnesses.append(rough)
        elif isinstance(edge_data, (list, tuple)):
            # Old format: [src, tgt] or [src, tgt, {attrs}]
            if len(edge_data) >= 3 and isinstance(edge_data[2], dict):
                src, tgt, attrs = edge_data[0], edge_data[1], edge_data[2]
                edges.append([src, tgt])
                if 'capacity' in attrs:
                    lengths.append(attrs['capacity'] * 10)
                else:
                    lengths.append(1000.0)
            else:
                src, tgt = edge_data[0], edge_data[1]
                edges.append([src, tgt])
                lengths.append(1000.0)
            diameters.append(diameter_mm)
            roughnesses.append(roughness)
    
    edges = np.array(edges, dtype=int)
    lengths = np.array(lengths, dtype=float)
    diameters = np.array(diameters, dtype=float)
    roughnesses = np.array(roughnesses, dtype=float)
    
    # Prefer metadata demands when available and node-level demands are missing
    # or effectively all zeros (common in generated JSON files).
    metadata_demands = None
    if 'metadata' in data and isinstance(data['metadata'], dict) and 'demands' in data['metadata']:
        metadata_demands = np.array(data['metadata']['demands'], dtype=float)

    if metadata_demands is not None and len(metadata_demands) == len(nodes):
        if demands is None or np.allclose(demands, 0.0):
            demands = metadata_demands

    # Final fallback if no demand information is available
    if demands is None:
        num_nodes = len(nodes)
        demands = np.ones(num_nodes) * 0.01
    
    # Create pipe parameters
    params = {
        'roughness': roughnesses,
        'diameter': diameters,
        'length': lengths,
    }

    if data.get(RESISTANCE_MODE_KEY) == EXPLICIT_RESISTANCE_MODE:
        explicit = []
        for edge_data in edges_raw:
            if not isinstance(edge_data, dict) or EXPLICIT_RESISTANCE_EDGE_FIELD not in edge_data:
                raise ValueError(
                    f"{json_path}: declares {RESISTANCE_MODE_KEY}="
                    f"{EXPLICIT_RESISTANCE_MODE} but an edge is missing "
                    f"'{EXPLICIT_RESISTANCE_EDGE_FIELD}'"
                )
            explicit.append(float(edge_data[EXPLICIT_RESISTANCE_EDGE_FIELD]))
        params['hazen_williams_r_si'] = np.array(explicit, dtype=float)

    return WaterNetwork(nodes, edges, demands, params)


def load_network_simple(num_nodes=4, num_edges=None, seed=None):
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
    
    if num_edges is None:
        num_edges = num_nodes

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
