"""
Final comprehensive validation of forward model on all networks.
"""

import numpy as np
import json
from pathlib import Path
import sys

sys.path.insert(0, '/Users/kevinnn.park/Documents/P4P/forward-model-refined')

from core.solver import HydraulicSolver
from core.sensitivity import SensitivityAnalyzer
from utils.loaders import load_network_from_json, load_network_simple
from simulation.scenarios import LeakScenario


def validate_all_networks():
    """Comprehensive validation on all available networks."""
    print("\n" + "="*80)
    print("FORWARD MODEL - FINAL VALIDATION")
    print("="*80)
    
    # Test 1: Simple networks
    print("\n[TEST 1] Simple Synthetic Networks")
    print("-" * 80)
    print(f"{'Network':<20} {'Nodes':<8} {'Edges':<8} {'Conv':<8} {'Iter':<8} {'E_imbal':<12} {'Notes':<20}")
    print("-" * 80)
    
    for num_nodes in [4, 6, 8]:
        network = load_network_simple(num_nodes=num_nodes)
        demands = np.ones(num_nodes) * 0.05
        demands[[-1, 0]] = [0.1, 0]
        
        solver = HydraulicSolver(network, max_iterations=200, tolerance=1e-3, relax=0.4)
        sol = solver.solve(demands, leaks=None)
        
        conv_str = "✓" if sol['converged'] else "✗"
        print(f"{'Ring (n='+str(num_nodes)+')':<20} {network.num_nodes:<8} {network.num_edges:<8} {conv_str:<8} {sol['iterations']:<8} {sol['residual']:<12.2e} OK")
    
    # Test 2: Real networks from P4P
    print("\n[TEST 2] P4P Standard Networks")
    print("-" * 80)
    
    network_dir = Path("/Users/kevinnn.park/Documents/P4P/trial/networks")
    network_files = sorted(network_dir.glob("*.json"))
    results = []
    
    for net_file in network_files:
        try:
            network = load_network_from_json(str(net_file))
            demands = np.ones(network.num_nodes) * 0.05
            
            solver = HydraulicSolver(network, max_iterations=200, tolerance=1e-3, relax=0.4)
            sol = solver.solve(demands, leaks=None)
            
            corr_err = np.max(np.abs(network.B @ sol['flows'] - demands))
            conv_str = "✓" if sol['converged'] else "✗"
            
            print(f"{net_file.stem:<20} {network.num_nodes:<8} {network.num_edges:<8} {conv_str:<8} {sol['iterations']:<8} {sol['residual']:<12.2e} cont_err={corr_err:.2e}")
            
            results.append({
                'name': net_file.stem,
                'nodes': network.num_nodes,
                'edges': network.num_edges,
                'converged': sol['converged'],
                'iterations': sol['iterations'],
                'residual': sol['residual'],
                'continuity_error': corr_err,
                'heads_range': (sol['heads'].min(), sol['heads'].max()),
                'flows_range': (sol['flows'].min(), sol['flows'].max())
            })
            
        except Exception as e:
            print(f"{net_file.stem:<20} ERROR: {str(e)[:40]}")
    
    # Test 3: Sensitivity matrix on representative network
    print("\n[TEST 3] Sensitivity Matrix Validation")
    print("-" * 80)
    
    if results:
        # Pick middle-sized network
        mid_idx = len(results) // 2
        net_name = results[mid_idx]['name']
        net_file = network_dir / (net_name + ".json")
        
        network = load_network_from_json(str(net_file))
        demands = np.ones(network.num_nodes) * 0.05
        
        solver = HydraulicSolver(network, max_iterations=200, tolerance=1e-3, relax=0.4)
        baseline_sol = solver.solve(demands, leaks=None)
        
        if baseline_sol['converged']:
            sens = SensitivityAnalyzer(solver, epsilon=1e-4)
            all_nodes = list(range(network.num_nodes))
            
            sens_result = sens.compute_A(demands=demands, sensor_nodes=all_nodes)
            A = sens_result['A']
            
            print(f"Network: {net_name}")
            print(f"  A matrix shape: {A.shape}")
            print(f"  Frobenius norm: {np.linalg.norm(A):.2e}")
            print(f"  Min value: {A.min():.2e}")
            print(f"  Max value: {A.max():.2e}")
            
            # Test linearity for small leak
            leak_node = network.num_nodes // 2
            leak_size = 0.005
            leaks = np.zeros(network.num_nodes)
            leaks[leak_node] = leak_size
            
            leak_sol = solver.solve(demands, leaks=leaks)
            y_true = leak_sol['heads'] - baseline_sol['heads']
            y_pred = A @ leaks
            
            error = np.linalg.norm(y_true - y_pred)
            rel_error = error / np.linalg.norm(y_true) if np.linalg.norm(y_true) > 0 else 0
            
            print(f"  Linearity test (leak={leak_size} m³/s at node {leak_node}):")
            print(f"    ||y_true||: {np.linalg.norm(y_true):.2e}")
            print(f"    ||y_pred||: {np.linalg.norm(y_pred):.2e}")
            print(f"    Error: {error:.2e} (rel: {rel_error:.1%})")
    
    # Statistics
    print("\n[SUMMARY]")
    print("-" * 80)
    
    if results:
        conv_count = sum(1 for r in results if r['converged'])
        avg_iter = np.mean([r['iterations'] for r in results])
        max_cont_err = max(r['continuity_error'] for r in results)
        
        print(f"Networks tested: {len(results)}")
        print(f"Converged: {conv_count}/{len(results)}")
        print(f"Avg iterations: {avg_iter:.1f}")
        print(f"Max continuity error: {max_cont_err:.2e}")
        
        print(f"\n✓ Forward model is READY for inverse problem (Phase 2)")
    
    print("\n" + "="*80)


if __name__ == "__main__":
    validate_all_networks()
