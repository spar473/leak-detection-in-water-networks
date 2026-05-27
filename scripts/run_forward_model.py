#!/usr/bin/env python3
"""
RUN FORWARD MODEL - Step-by-Step Guide

Solves water network hydraulics using the forward model.
Works with both generated networks and existing networks.

Before running:
  1. Generate networks: python network_generator.py --type ring --nodes 10 --seed 42
  2. Check the generated networks in: data/networks_generated/

Usage Examples:
  # Run on a generated ring network
  python run_forward_model.py --network data/networks_generated/network_n10_e10_*.json --plot
  
  # Run on an old network
  python run_forward_model.py --network networks/graph10.json
  
  # Test all generated networks
  python run_forward_model.py --batch data/networks_generated/ --plot
  
  # Run with custom demands
  python run_forward_model.py --network networks/graph20.json --demands 0.1 --plot
  
  # Run with leaks
  python run_forward_model.py --network networks/graph10.json --leak-nodes 2,5 --leak-rates 0.01,0.01
"""

import sys
import numpy as np
import json
import argparse
from pathlib import Path
from glob import glob
import networkx as nx

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

SCRIPT_DIR = Path(__file__).resolve().parent
ROOT = SCRIPT_DIR.parent if SCRIPT_DIR.name == "scripts" else SCRIPT_DIR
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from project_paths import add_project_paths  # noqa: E402

add_project_paths(include_root=False)

from core.network import WaterNetwork
from core.solver import HydraulicSolver
from core.sensitivity import SensitivityAnalyzer
from utils.loaders import load_network_from_json
from utils.plotting import (plot_network_topology, plot_heads_comparison, 
                           plot_leaks_heatmap, plot_convergence, print_summary)


def ensure_connected(network):
    """Raise a clear error when a network is disconnected."""
    graph = nx.Graph()
    graph.add_nodes_from(network.nodes.tolist())
    graph.add_edges_from(network.edges.tolist())
    if not nx.is_connected(graph):
        raise ValueError("Network is disconnected; hydraulic solve requires one connected component.")


def run_single_network(network_path, demands_per_node=None, leak_nodes=None, leak_rates=None,
                      plot=False, output_dir=None, verbose=True):
    """
    Run forward model on a single network.
    
    Args:
        network_path (str): Path to network JSON file
        demands_per_node (float, optional): Demand at each node (m³/s)
        leak_nodes (list, optional): Node indices with leaks
        leak_rates (list, optional): Leak rates at those nodes (m³/s)
        plot (bool): Create plots
        output_dir (str, optional): Directory to save plots
        verbose (bool): Print detailed output
    
    Returns:
        dict: Results with keys: 'converged', 'iterations', 'residual', 'heads', 'flows', 'network'
    """
    if verbose:
        print(f"\n{'='*70}")
        print(f"Running Forward Model")
        print(f"{'='*70}")
        print(f"\n[1] Loading network: {Path(network_path).name}")
    
    # Load network
    network = load_network_from_json(network_path)
    ensure_connected(network)
    
    if verbose:
        print(f"  ✓ Loaded: {network.num_nodes} nodes, {network.num_edges} edges")
    
    # Set demands
    if demands_per_node is not None:
        # Override demands
        demands = np.full(network.num_nodes, demands_per_node)
        # Make sure source has negative demand (supply)
        demands[0] = -demands[1:].sum()
        network.demands = demands
    
    if verbose:
        print(f"  Demands: sum = {network.demands.sum():.6e} m³/s")
    
    # Setup leaks
    leaks = np.zeros(network.num_nodes)
    if leak_nodes is not None and leak_rates is not None:
        for node, rate in zip(leak_nodes, leak_rates):
            leaks[node] = rate
    
    if verbose and leaks.sum() > 0:
        print(f"  Leaks at nodes: {np.where(leaks > 0)[0].tolist()}")
        print(f"  Total leak rate: {leaks.sum():.5f} m³/s")
    
    # Solve
    if verbose:
        print(f"\n[2] Solving hydraulic equations...")
    
    solver = HydraulicSolver(network, max_iterations=200, tolerance=1e-3)
    result = solver.solve(network.demands, leaks=leaks if leaks.sum() > 0 else None)
    
    result['network'] = network
    
    if verbose:
        print(f"  ✓ Converged: {result['converged']}")
        print(f"  Iterations: {result['iterations']}")
        print(f"  Residual: {result['residual']:.2e} m")
        
        heads = result['heads']
        flows = result['flows']
        print(f"  Heads: min={heads.min():.3f}m, max={heads.max():.3f}m, mean={heads.mean():.3f}m")
        print(f"  Flows: min={flows.min():.4f}, max={flows.max():.4f} m³/s")
    
    # Compute sensitivity matrix (optional, for Phase 2)
    if verbose:
        print(f"\n[3] Computing sensitivity matrix...")
    
    analyzer = SensitivityAnalyzer(solver)
    sensitivity_results = analyzer.compute_A(network.demands, baseline_leaks=None, sensor_nodes=None)
    
    A = sensitivity_results['A']
    result['A'] = A
    result['baseline_heads'] = sensitivity_results['baseline_heads']
    
    if verbose:
        print(f"  ✓ A matrix shape: {A.shape}")
        print(f"  Frobenius norm: {np.linalg.norm(A, 'fro'):.3f}")
    
    # Plotting
    if plot:
        output_dir = Path(output_dir) if output_dir else Path('./plots')
        output_dir.mkdir(exist_ok=True)
        
        if verbose:
            print(f"\n[4] Creating visualizations...")
        leak_nodes_for_plot = np.where(leaks > 0)[0].tolist() if leaks.sum() > 0 else []
        
        # Network topology
        plot_network_topology(
            network,
            heads=result['heads'],
            flows=result['flows'],
            leak_nodes=leak_nodes_for_plot,
            title=f"Network: {Path(network_path).stem}",
            output_file=str(output_dir / f"{Path(network_path).stem}_topology.png")
        )
        
        # Heads at all nodes
        plot_heads_comparison(
            list(range(network.num_nodes)),
            result['heads'],
            title=f"Heads: {Path(network_path).stem}",
            output_file=str(output_dir / f"{Path(network_path).stem}_heads.png")
        )
        
        # Leaks if present
        if leaks.sum() > 0:
            plot_leaks_heatmap(
                network,
                leaks,
                title=f"Leaks: {Path(network_path).stem}",
                output_file=str(output_dir / f"{Path(network_path).stem}_leaks.png")
            )
        
        if verbose:
            print(f"  ✓ Plots saved to: {output_dir}")
    
    # Summary
    if verbose:
        print_summary(network, result, leaks=leaks)
    
    return result


def run_batch(network_dir, max_networks=None, plot=False, output_dir=None, verbose=True):
    """
    Run forward model on all networks in a directory.
    
    Args:
        network_dir (str): Directory containing network JSON files
        max_networks (int, optional): Limit number of networks
        plot (bool): Create plots
        output_dir (str, optional): Directory to save plots
        verbose (bool): Print detailed output
    
    Returns:
        list: Results for each network
    """
    network_files = sorted(glob(str(Path(network_dir) / "*.json")))
    
    if max_networks:
        network_files = network_files[:max_networks]
    
    if verbose:
        print(f"\n{'='*70}")
        print(f"Running Batch Forward Model - {len(network_files)} networks")
        print(f"{'='*70}")
    
    results = []
    stats = {
        'total': len(network_files),
        'converged': 0,
        'failed': 0,
        'iterations': [],
        'residuals': []
    }
    
    for i, network_file in enumerate(network_files):
        if verbose:
            print(f"\n[{i+1}/{len(network_files)}] {Path(network_file).name}")
        
        try:
            result = run_single_network(
                network_file,
                plot=plot,
                output_dir=output_dir,
                verbose=False
            )
            
            results.append(result)
            stats['converged'] += 1
            stats['iterations'].append(result['iterations'])
            stats['residuals'].append(result['residual'])
            
            if verbose:
                print(f"  ✓ Converged in {result['iterations']} iterations, residual {result['residual']:.2e}")
        
        except Exception as e:
            stats['failed'] += 1
            if verbose:
                print(f"  ✗ Failed: {e}")
    
    # Summary statistics
    if verbose:
        print(f"\n{'='*70}")
        print(f"Batch Summary")
        print(f"{'='*70}")
        print(f"Networks: {stats['total']}")
        print(f"  Converged: {stats['converged']} ✓")
        print(f"  Failed: {stats['failed']} ✗")
        
        if stats['iterations']:
            print(f"Iterations:")
            print(f"  Mean: {np.mean(stats['iterations']):.1f}")
            print(f"  Min: {np.min(stats['iterations'])}")
            print(f"  Max: {np.max(stats['iterations'])}")
        
        if stats['residuals']:
            residuals = np.array(stats['residuals'])
            print(f"Residuals:")
            print(f"  Mean: {np.mean(residuals):.2e}")
            print(f"  Min: {np.min(residuals):.2e}")
            print(f"  Max: {np.max(residuals):.2e}")
        
        print(f"{'='*70}\n")
    
    return results


def main():
    parser = argparse.ArgumentParser(
        description="Run forward model on water networks",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # Run single generated network with plots
  python run_forward_model.py --network data/networks_generated/network_n10_e10_*.json --plot
  
  # Run all networks in a directory
  python run_forward_model.py --batch data/networks_generated/ --plot
  
  # Run with custom demands and leaks
  python run_forward_model.py --network networks/graph10.json --demands 0.1 --leak-nodes 2,5 --leak-rates 0.01,0.01
  
  # Run old network (backward compatible)
  python run_forward_model.py --network networks/graph20.json --plot
        """
    )
    
    parser.add_argument('--network', type=str, help='Path to network JSON file')
    parser.add_argument('--batch', type=str, help='Directory containing network JSON files')
    parser.add_argument('--demands', type=float, default=None, help='Demand per node (m³/s)')
    parser.add_argument('--leak-nodes', type=str, help='Comma-separated node indices with leaks')
    parser.add_argument('--leak-rates', type=str, help='Comma-separated leak rates (m³/s)')
    parser.add_argument('--plot', action='store_true', help='Create plots')
    parser.add_argument('--output-dir', type=str, default='./plots', help='Output directory for plots')
    parser.add_argument('--max-networks', type=int, default=None, help='Limit number of networks in batch')
    parser.add_argument('--quiet', action='store_true', help='Suppress verbose output')
    
    args = parser.parse_args()
    
    verbose = not args.quiet
    
    # Parse leak arguments
    leak_nodes = None
    leak_rates = None
    if args.leak_nodes and args.leak_rates:
        leak_nodes = [int(x) for x in args.leak_nodes.split(',')]
        leak_rates = [float(x) for x in args.leak_rates.split(',')]
    
    # Run batch or single
    if args.batch:
        run_batch(
            args.batch,
            max_networks=args.max_networks,
            plot=args.plot,
            output_dir=args.output_dir,
            verbose=verbose
        )
    elif args.network:
        # Handle wildcard patterns
        network_files = glob(args.network)
        if len(network_files) == 0:
            network_files = [args.network]
        
        for network_file in network_files:
            run_single_network(
                network_file,
                demands_per_node=args.demands,
                leak_nodes=leak_nodes,
                leak_rates=leak_rates,
                plot=args.plot,
                output_dir=args.output_dir,
                verbose=verbose
            )
    else:
        parser.print_help()
        print("\n❌ Please provide either --network or --batch")


if __name__ == '__main__':
    main()
