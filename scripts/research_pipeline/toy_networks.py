"""Shared small hydraulic networks for validation."""
import numpy as np


def toy_water_network():
    """A tiny connected WaterNetwork usable by the hydraulic solver.

    Node 0 is the fixed source/reference node. The topology is a 5-node ring so
    the graph is connected and has a cycle, which keeps the head solve
    non-degenerate.
    """
    from core.network import WaterNetwork

    num_nodes = 5
    nodes = np.arange(num_nodes)
    edges = np.array([[i, (i + 1) % num_nodes] for i in range(num_nodes)], dtype=int)
    demands = np.array([0.0, 0.004, 0.003, 0.005, 0.004], dtype=float)
    demands[0] = -float(np.sum(demands[1:]))
    params = {
        "roughness": np.full(len(edges), 130.0),
        "diameter": np.full(len(edges), 250.0),
        "length": np.array([800.0, 950.0, 1100.0, 900.0, 1000.0], dtype=float),
    }
    return WaterNetwork(nodes, edges, demands, params)
