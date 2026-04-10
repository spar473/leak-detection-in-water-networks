"""
Comprehensive test suite for forward model validation.

Tests solver on multiple networks with various scenarios.
"""

import numpy as np
import sys
import json
from pathlib import Path

sys.path.insert(0, '/Users/kevinnn.park/Documents/P4P/forward-model-refined')

from core.solver import HydraulicSolver
from core.sensitivity import SensitivityAnalyzer
from utils.loaders import load_network_from_json, load_network_simple
from utils.metrics import compute_metrics
from simulation.scenarios import LeakScenario


def test_simple_networks():
    """Test solver on synthetic simple networks."""
    print("\n" + "="*70)
    print("TEST 1: SIMPLE NETWORKS")
    print("="*70)
    
    for num_nodes in [4, 6, 8]:
        print(f"\n[Test] {num_nodes}-node ring network")
        network = load_network_simple(num_nodes=num_nodes)
        solver = HydraulicSolver(network, max_iterations=50, tolerance=1e-3, relax=0.5)
        
        # Test 1a: No leaks
        sol = solver.solve(network.demands, leaks=None)
        print(f"  No leaks:")
        print(f"    Converged: {sol['converged']} (iter: {sol['iterations']}, residual: {sol['residual']:.2e})")
        print(f"    Head range: {sol['heads'].min():.4f} - {sol['heads'].max():.4f} m")
        print(f"    Flow range: {sol['flows'].min():.4f} - {sol['flows'].max():.4f} m³/s")
        
        # Test 1b: Single small leak
        leaks = np.zeros(num_nodes)
        leak_node = num_nodes // 2
        leaks[leak_node] = 0.01  # Small leak
        sol_leak = solver.solve(network.demands, leaks=leaks)
        print(f"  With 0.01 m³/s leak at node {leak_node}:")
        print(f"    Converged: {sol_leak['converged']} (iter: {sol_leak['iterations']}, residual: {sol_leak['residual']:.2e})")
        print(f"    Head delta (max): {np.max(np.abs(sol_leak['heads'] - sol['heads'])):.4f} m")
        print(f"    ✓ PASS" if sol['converged'] else "    ✗ FAIL")


def test_standard_networks():
    """Test solver on P4P standard networks (JSON)."""
    print("\n" + "="*70)
    print("TEST 2: STANDARD NETWORKS (JSON)")
    print("="*70)
    
    network_dir = Path("/Users/kevinnn.park/Documents/P4P/trial/networks")
    network_files = list(network_dir.glob("*.json"))
    
    for net_file in sorted(network_files)[:4]:  # Test first 4
        print(f"\n[Test] {net_file.stem}")
        try:
            network = load_network_from_json(str(net_file))
            print(f"  Nodes: {network.num_nodes}, Edges: {network.num_edges}")
            
            solver = HydraulicSolver(network, max_iterations=50, tolerance=1e-3, relax=0.5)
            
            # Test 2a: Baseline solve
            sol = solver.solve(network.demands, leaks=None)
            print(f"  Baseline solve:")
            print(f"    Converged: {sol['converged']} (iter: {sol['iterations']}, residual: {sol['residual']:.2e})")
            print(f"    Head range: {sol['heads'].min():.2f} - {sol['heads'].max():.2f} m")
            
            # Test 2b: Sensitivity matrix on first 3 nodes
            if network.num_nodes >= 3:
                sensitivity = SensitivityAnalyzer(solver, epsilon=1e-5)
                sens_result = sensitivity.compute_A(
                    demands=network.demands,
                    baseline_leaks=np.zeros(network.num_nodes),
                    sensor_nodes=[0, network.num_nodes//2, network.num_nodes-1]
                )
                A = sens_result['A']
                print(f"  Sensitivity matrix A: shape {A.shape}")
                print(f"    Diagonal magnitude: {np.diag(A).mean():.2e}")
                
            print(f"    ✓ PASS" if sol['converged'] else "    ✗ FAIL")
            
        except Exception as e:
            print(f"  ✗ ERROR: {str(e)[:60]}")


def test_convergence_behavior():
    """Test solver convergence on scaled problems."""
    print("\n" + "="*70)
    print("TEST 3: CONVERGENCE BEHAVIOR")
    print("="*70)
    
    network = load_network_simple(num_nodes=6)
    solver = HydraulicSolver(network, max_iterations=50, tolerance=1e-3, relax=0.5)
    
    # Test with different leak magnitudes
    leak_sizes = [0.0, 0.005, 0.01, 0.02, 0.05]
    
    print(f"\nLeakConvergence vs leak magnitude:")
    print(f"{'Leak (m³/s)':<15} {'Converged':<12} {'Iterations':<12} {'Residual':<15}")
    print("-" * 54)
    
    for leak_size in leak_sizes:
        leaks = np.zeros(network.num_nodes)
        leaks[3] = leak_size
        sol = solver.solve(network.demands, leaks=leaks)
        conv_str = "YES" if sol['converged'] else "NO"
        print(f"{leak_size:<15.4f} {conv_str:<12} {sol['iterations']:<12} {sol['residual']:<15.2e}")
    
    print(f"\n  Assessment: Check if convergence fails at high leak rates")


def test_sensitivity_properties():
    """Test properties of sensitivity matrix."""
    print("\n" + "="*70)
    print("TEST 4: SENSITIVITY MATRIX PROPERTIES")
    print("="*70)
    
    network = load_network_simple(num_nodes=6)
    solver = HydraulicSolver(network, max_iterations=50, tolerance=1e-3, relax=0.5)
    sensitivity = SensitivityAnalyzer(solver, epsilon=1e-5)
    
    # Compute A on all nodes
    all_nodes = list(range(network.num_nodes))
    sens_result = sensitivity.compute_A(
        demands=network.demands,
        baseline_leaks=np.zeros(network.num_nodes),
        sensor_nodes=all_nodes
    )
    
    A = sens_result['A']
    print(f"\nSensitivity matrix A: {A.shape}")
    print(f"  Full rank: {np.linalg.matrix_rank(A) == min(A.shape)}")
    print(f"  Condition number: {np.linalg.cond(A):.2e}")
    print(f"  Min |entry|: {np.abs(A[A != 0]).min():.2e}")
    print(f"  Max |entry|: {np.abs(A).max():.2e}")
    
    # Locality property: leak at node i should affect sensor i most
    diag_strength = np.diag(np.abs(A)).mean()
    off_diag_strength = np.abs(np.linalg.norm(A - np.diag(np.diag(A))) / np.linalg.norm(A))
    
    print(f"\nLocality property:")
    print(f"  Avg diagonal |A[i,i]|: {diag_strength:.2e}")
    print(f"  Relative off-diagonal: {off_diag_strength:.2e}")
    print(f"  ✓ Local (diagonal-dominant) " if diag_strength > off_diag_strength else "  ⚠ Weak locality")


def test_linear_regime():
    """Test validity of linear model y ≈ A@x."""
    print("\n" + "="*70)
    print("TEST 5: LINEAR REGIME VALIDATION")
    print("="*70)
    
    network = load_network_simple(num_nodes=6)
    solver = HydraulicSolver(network, max_iterations=50, tolerance=1e-3, relax=0.5)
    sensitivity = SensitivityAnalyzer(solver, epsilon=1e-5)
    
    # Compute baseline and A
    baseline_sol = solver.solve(network.demands, leaks=None)
    sens_result = sensitivity.compute_A(
        demands=network.demands,
        baseline_leaks=np.zeros(network.num_nodes),
        sensor_nodes=list(range(network.num_nodes))
    )
    A = sens_result['A']
    y_baseline = baseline_sol['heads'][list(range(network.num_nodes))]
    
    # Test with varying leak sizes
    leak_sizes = [0.001, 0.005, 0.01, 0.02, 0.05]
    leak_node = 2
    
    print(f"\nLinear model error vs leak size (leak at node {leak_node}):")
    print(f"{'Leak (m³/s)':<15} {'y_true norm':<15} {'A@x norm':<15} {'Error':<15}")
    print("-" * 60)
    
    for leak_size in leak_sizes:
        leaks = np.zeros(network.num_nodes)
        leaks[leak_node] = leak_size
        
        sol = solver.solve(network.demands, leaks=leaks)
        y_true = sol['heads'][list(range(network.num_nodes))]
        dy_true = y_true - y_baseline
        
        dy_pred = A @ leaks
        
        error = np.linalg.norm(dy_true - dy_pred)
        print(f"{leak_size:<15.4f} {np.linalg.norm(dy_true):<15.2e} {np.linalg.norm(dy_pred):<15.2e} {error:<15.2e}")


def main():
    """Run all tests."""
    print("\n" + "="*70)
    print("FORWARD MODEL TEST SUITE")
    print("="*70)
    
    test_simple_networks()
    test_standard_networks()
    test_convergence_behavior()
    test_sensitivity_properties()
    test_linear_regime()
    
    print("\n" + "="*70)
    print("TEST SUITE COMPLETE")
    print("="*70)


if __name__ == "__main__":
    main()
