"""
Enhanced plotting utilities for network visualization with matplotlib.
"""

import numpy as np
import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
import matplotlib.patches as mpatches
from matplotlib.collections import LineCollection
from pathlib import Path


def plot_network_topology(network, heads=None, flows=None, title="Water Network Topology", 
                          output_file=None, figsize=(12, 8), leak_nodes=None):
    """
    Plot network topology with nodes and edges.
    
    Args:
        network (WaterNetwork): The water network
        heads (np.ndarray, optional): Nodal heads for color mapping
        flows (np.ndarray, optional): Pipe flows for edge color/width
        title (str): Plot title
        output_file (str, optional): Save plot to file
        figsize (tuple): Figure size
        leak_nodes (list, optional): Node indices with leaks to highlight
    """
    fig, ax = plt.subplots(figsize=figsize)
    
    try:
        import networkx as nx
        
        # Build networkx graph for layout
        G = nx.Graph()
        G.add_nodes_from(range(network.num_nodes))
        for edge in network.edges:
            G.add_edge(edge[0], edge[1])
        
        # Compute layout
        pos = nx.spring_layout(G, seed=42, k=2, iterations=50)
        
        # Draw nodes
        node_colors = 'lightblue'
        if heads is not None:
            node_colors = heads
            nodes = ax.scatter(
                [pos[i][0] for i in range(network.num_nodes)],
                [pos[i][1] for i in range(network.num_nodes)],
                c=node_colors, s=300, cmap='coolwarm', 
                vmin=heads.min(), vmax=heads.max(),
                edgecolors='black', linewidths=2, zorder=3
            )
            cbar = plt.colorbar(nodes, ax=ax, label='Head (m)')
        else:
            ax.scatter(
                [pos[i][0] for i in range(network.num_nodes)],
                [pos[i][1] for i in range(network.num_nodes)],
                c='lightblue', s=300, edgecolors='black', linewidths=2, zorder=3
            )
        
        # Draw node labels
        if leak_nodes:
            leak_x = [pos[i][0] for i in leak_nodes]
            leak_y = [pos[i][1] for i in leak_nodes]
            ax.scatter(
                leak_x,
                leak_y,
                c='#F59E0B',
                s=280,
                marker='*',
                edgecolors='#7C2D12',
                linewidths=1.2,
                zorder=4,
                label='Leak node'
            )
        for i in range(network.num_nodes):
            ax.text(pos[i][0], pos[i][1], str(i), ha='center', va='center',
                   fontsize=9, fontweight='bold', zorder=4)
        
        # Draw edges
        edge_colors = 'gray'
        edge_widths = 1.0
        
        if flows is not None:
            edge_widths = 1 + 3 * np.abs(flows) / np.abs(flows).max()
        
        for i, edge in enumerate(network.edges):
            x = [pos[edge[0]][0], pos[edge[1]][0]]
            y = [pos[edge[0]][1], pos[edge[1]][1]]
            
            color = 'green' if flows is not None and flows[i] > 0 else 'red' if flows is not None and flows[i] < 0 else 'gray'
            width = edge_widths[i] if isinstance(edge_widths, np.ndarray) else edge_widths
            
            ax.plot(x, y, color=color, linewidth=width, zorder=1, alpha=0.6)
        
        ax.set_title(title, fontsize=14, fontweight='bold')
        ax.axis('off')
        
        if leak_nodes:
            ax.legend(loc='best')
        if output_file:
            plt.savefig(output_file, dpi=150, bbox_inches='tight')
            print(f"  ✓ Saved plot: {output_file}")
        
        plt.tight_layout()
        return fig, ax
    
    except ImportError:
        # Fallback: text-based visualization
        print(f"[Plot: {title}]")
        print(f"  Nodes: {network.num_nodes}, Edges: {network.num_edges}")
        if heads is not None:
            print(f"  Head range: {heads.min():.3f} - {heads.max():.3f} m")
        if flows is not None:
            print(f"  Flow range: {flows.min():.3f} - {flows.max():.3f} m³/s")
        return None, None


def plot_heads_comparison(sensor_nodes, y_true, y_pred=None, title="Measured Heads at Sensors",
                         output_file=None, figsize=(12, 6)):
    """
    Plot measured vs predicted heads at sensors.
    
    Args:
        sensor_nodes (list): Sensor node indices
        y_true (np.ndarray): True sensor readings
        y_pred (np.ndarray, optional): Predicted sensor readings
        title (str): Plot title
        output_file (str, optional): Save plot to file
        figsize (tuple): Figure size
    """
    fig, ax = plt.subplots(figsize=figsize)
    
    x_pos = np.arange(len(sensor_nodes))
    width = 0.35
    
    bars1 = ax.bar(x_pos - width/2, y_true, width, label='True', color='steelblue', alpha=0.8)
    
    if y_pred is not None:
        bars2 = ax.bar(x_pos + width/2, y_pred, width, label='Predicted', color='coral', alpha=0.8)
        
        # Add error annotations
        errors = np.abs(y_true - y_pred)
        for i, (y_t, y_p, err) in enumerate(zip(y_true, y_pred, errors)):
            ax.text(i, max(y_t, y_p) + 0.01, f'{err:.3f}', ha='center', fontsize=9)
    
    ax.set_xlabel('Sensor Node', fontsize=11, fontweight='bold')
    ax.set_ylabel('Head (m)', fontsize=11, fontweight='bold')
    ax.set_title(title, fontsize=13, fontweight='bold')
    ax.set_xticks(x_pos)
    ax.set_xticklabels([f'N{n}' for n in sensor_nodes])
    ax.legend()
    ax.grid(axis='y', alpha=0.3)
    
    if output_file:
        plt.savefig(output_file, dpi=150, bbox_inches='tight')
        print(f"  ✓ Saved plot: {output_file}")
    
    plt.tight_layout()
    return fig, ax


def plot_leaks_heatmap(network, leaks_true, leaks_pred=None, title="Leak Detection", 
                       output_file=None, figsize=(12, 6)):
    """
    Plot leak magnitudes as a heatmap.
    
    Args:
        network (WaterNetwork): The water network
        leaks_true (np.ndarray): True leak rates [m³/s]
        leaks_pred (np.ndarray, optional): Predicted leak rates
        title (str): Plot title
        output_file (str, optional): Save plot to file
        figsize (tuple): Figure size
    """
    fig, axes = plt.subplots(1, 2 if leaks_pred is not None else 1, figsize=figsize)
    
    if leaks_pred is None:
        axes = [axes]
    
    # True leaks
    im1 = axes[0].bar(range(network.num_nodes), leaks_true, color='steelblue', alpha=0.8)
    axes[0].set_xlabel('Node', fontsize=11, fontweight='bold')
    axes[0].set_ylabel('Leak Rate (m³/s)', fontsize=11, fontweight='bold')
    axes[0].set_title('True Leaks', fontsize=12, fontweight='bold')
    axes[0].grid(axis='y', alpha=0.3)
    
    if leaks_pred is not None:
        # Predicted leaks
        im2 = axes[1].bar(range(network.num_nodes), leaks_pred, color='coral', alpha=0.8)
        axes[1].set_xlabel('Node', fontsize=11, fontweight='bold')
        axes[1].set_ylabel('Leak Rate (m³/s)', fontsize=11, fontweight='bold')
        axes[1].set_title('Predicted Leaks', fontsize=12, fontweight='bold')
        axes[1].grid(axis='y', alpha=0.3)
        
        # Add error bar subplot
        errors = np.abs(leaks_true - leaks_pred)
        axes[1].set_ylabel('Leak Rate (m³/s)', fontsize=11, fontweight='bold')
    
    fig.suptitle(title, fontsize=14, fontweight='bold')
    
    if output_file:
        plt.savefig(output_file, dpi=150, bbox_inches='tight')
        print(f"  ✓ Saved plot: {output_file}")
    
    plt.tight_layout()
    return fig, axes


def plot_convergence(iterations_list, residuals_list, title="Solver Convergence", 
                    output_file=None, figsize=(10, 6)):
    """
    Plot solver convergence (iterations vs residual).
    
    Args:
        iterations_list (list): Iteration counts for multiple runs
        residuals_list (list): Final residuals for multiple runs
        title (str): Plot title
        output_file (str, optional): Save plot to file
        figsize (tuple): Figure size
    """
    fig, ax = plt.subplots(figsize=figsize)
    
    ax.semilogy(iterations_list, residuals_list, 'o-', linewidth=2, markersize=8, color='steelblue')
    ax.set_xlabel('Iterations', fontsize=11, fontweight='bold')
    ax.set_ylabel('Residual (log scale)', fontsize=11, fontweight='bold')
    ax.set_title(title, fontsize=13, fontweight='bold')
    ax.grid(True, alpha=0.3)
    
    if output_file:
        plt.savefig(output_file, dpi=150, bbox_inches='tight')
        print(f"  ✓ Saved plot: {output_file}")
    
    plt.tight_layout()
    return fig, ax


# Text-based summary function for terminal output
def print_summary(network, result, leaks=None, title="Forward Model Results"):
    """Print text-based summary of network and simulation results."""
    print(f"\n{'='*70}")
    print(f"{title:^70}")
    print(f"{'='*70}")
    
    print(f"\nNetwork:")
    print(f"  Nodes: {network.num_nodes}")
    print(f"  Edges: {network.num_edges}")
    print(f"  Demands: sum = {network.demands.sum():.6f} m³/s")
    
    print(f"\nSolver Result:")
    print(f"  Converged: {result.get('converged', False)}")
    print(f"  Iterations: {result.get('iterations', 0)}")
    print(f"  Residual: {result.get('residual', np.nan):.2e} m")
    
    if 'heads' in result:
        heads = result['heads']
        print(f"  Heads: min={heads.min():.3f}m, max={heads.max():.3f}m, mean={heads.mean():.3f}m")
    
    if 'flows' in result:
        flows = result['flows']
        print(f"  Flows: min={flows.min():.4f}, max={flows.max():.4f}, total={flows.sum():.4f} m³/s")
    
    if leaks is not None:
        leak_nodes = np.where(leaks > 0)[0]
        if len(leak_nodes) > 0:
            print(f"\nLeaks:")
            for node in leak_nodes:
                print(f"  Node {node}: {leaks[node]:.5f} m³/s")
    
    print(f"{'='*70}\n")


def plot_network(network, heads=None, flows=None, title="Water Network Topology", output_file=None, figsize=(12, 8)):
    """Backward-compatible alias used by older examples."""
    return plot_network_topology(
        network,
        heads=heads,
        flows=flows,
        title=title,
        output_file=output_file,
        figsize=figsize,
    )


def plot_heads(sensor_nodes, y_true, y_pred=None, title="Measured Heads at Sensors", output_file=None, figsize=(12, 6)):
    """Backward-compatible alias used by older examples."""
    return plot_heads_comparison(
        sensor_nodes,
        y_true,
        y_pred=y_pred,
        title=title,
        output_file=output_file,
        figsize=figsize,
    )
