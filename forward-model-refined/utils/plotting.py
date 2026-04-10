"""
Plotting utilities for network visualization.
"""

import numpy as np


def plot_network(network, heads=None, flows=None, title="Water Network"):
    """
    Plot network topology (stub for now).
    
    Args:
        network (WaterNetwork): The water network
        heads (np.ndarray, optional): Nodal heads to color nodes
        flows (np.ndarray, optional): Pipe flows to color edges
        title (str): Plot title
    """
    print(f"[Plot: {title}]")
    print(f"  Nodes: {network.num_nodes}, Edges: {network.num_edges}")
    if heads is not None:
        print(f"  Head range: {heads.min():.2f} - {heads.max():.2f} m")
    if flows is not None:
        print(f"  Flow range: {flows.min():.2f} - {flows.max():.2f} m³/s")


def plot_heads(sensor_nodes, y_true, y_pred=None, title="Measured Heads"):
    """
    Plot measured vs predicted heads at sensors.
    
    Args:
        sensor_nodes (list): Sensor node indices
        y_true (np.ndarray): True sensor readings
        y_pred (np.ndarray, optional): Predicted sensor readings
        title (str): Plot title
    """
    print(f"[Plot: {title}]")
    for i in range(len(sensor_nodes)):
        node = sensor_nodes[i]
        y_t = y_true[i]
        msg = f"  Node {node}: {y_t:.3f} m"
        if y_pred is not None:
            y_p = y_pred[i]
            error = y_t - y_p
            msg += f" (pred: {y_p:.3f}, error: {error:.3f})"
        print(msg)
