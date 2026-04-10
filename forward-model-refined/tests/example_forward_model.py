"""
Minimal forward model example.

This is the first validation checkpoint:
1. Create a simple network
2. Run forward solver with single leak
3. Compute sensitivity matrix
4. Verify outputs make sense

Success criterion: Solver converges, sensitivity matrix has correct shape, 
and leak causes measurable pressure changes.
"""

import numpy as np
import sys

sys.path.insert(0, '/Users/kevinnn.park/Documents/P4P/forward-model-refined')

from core.network import WaterNetwork
from core.solver import HydraulicSolver
from core.sensitivity import SensitivityAnalyzer
from simulation.measurement import MeasurementModel
from simulation.scenarios import LeakScenario
from utils.metrics import compute_metrics
from utils.plotting import plot_network, plot_heads


def create_simple_network():
    """
    Create a minimal 4-node network for testing.
    
    Topology:
        [0] ---e0--- [1]
         |            |
        e2           e1
         |            |
        [3] ---e3--- [2]
    
    Returns:
        WaterNetwork: Simple test network
    """
    nodes = np.array([0, 1, 2, 3])
    edges = np.array([
        [0, 1],  # e0
        [1, 2],  # e1
        [0, 3],  # e2
        [3, 2],  # e3
    ])
    
    # Demands: 0.1 m³/s at nodes 2 and 3
    demands = np.array([0.0, 0.0, 0.1, 0.1])
    
    # Pipe parameters (all identical for simplicity)
    params = {
        'roughness': np.array([130, 130, 130, 130]),  # Hazen-Williams C
        'diameter': np.array([250, 250, 250, 250]),   # mm
        'length': np.array([1000, 1000, 1000, 1000])  # m
    }
    
    return WaterNetwork(nodes, edges, demands, params)


def main():
    """Run minimal forward model validation."""
    
    print("=" * 60)
    print("MINIMAL FORWARD MODEL TEST")
    print("=" * 60)
    
    # Step 1: Create network
    print("\n[1] Creating network...")
    network = create_simple_network()
    print(f"  Nodes: {network.num_nodes}")
    print(f"  Edges: {network.num_edges}")
    print(f"  Demands: {network.demands}")
    
    # Step 2: Initialize solver
    print("\n[2] Initializing solver...")
    solver = HydraulicSolver(network, max_iterations=100, tolerance=1e-4)
    print(f"  Max iterations: 100")
    print(f"  Tolerance: 1e-4 m")
    
    # Step 3: Run forward model WITHOUT leaks
    print("\n[3] Solving forward model (no leaks)...")
    baseline_demands = network.demands.copy()
    baseline_leaks = np.zeros(network.num_nodes)
    
    baseline_sol = solver.solve(baseline_demands, leaks=baseline_leaks)
    
    print(f"  Converged: {baseline_sol['converged']}")
    print(f"  Iterations: {baseline_sol['iterations']}")
    print(f"  Residual: {baseline_sol['residual']:.2e}")
    print(f"  Heads (m):")
    for i, h in enumerate(baseline_sol['heads']):
        print(f"    Node {i}: {h:.4f}")
    print(f"  Flows (m³/s):")
    for i, q in enumerate(baseline_sol['flows']):
        print(f"    Pipe {i}: {q:.4f}")
    
    plot_network(network, heads=baseline_sol['heads'], 
                 flows=baseline_sol['flows'], title="Network: No Leaks")
    
    # Step 4: Run forward model WITH single leak
    print("\n[4] Solving forward model (with leak at node 2)...")
    leak_vector = np.zeros(network.num_nodes)
    leak_vector[2] = 0.05  # 0.05 m³/s leak at node 2
    
    leak_sol = solver.solve(baseline_demands, leaks=leak_vector)
    
    print(f"  Converged: {leak_sol['converged']}")
    print(f"  Iterations: {leak_sol['iterations']}")
    print(f"  Residual: {leak_sol['residual']:.2e}")
    print(f"  Heads (m):")
    for i, h in enumerate(leak_sol['heads']):
        delta_h = h - baseline_sol['heads'][i]
        print(f"    Node {i}: {h:.4f} (Δh: {delta_h:.4f})")
    
    plot_network(network, heads=leak_sol['heads'], 
                 flows=leak_sol['flows'], title="Network: With Leak at Node 2")
    
    # Step 5: Compute sensitivity matrix
    print("\n[5] Computing sensitivity matrix A...")
    sensitivity = SensitivityAnalyzer(solver, epsilon=1e-5)
    
    sensor_nodes = [0, 1, 2, 3]  # All nodes have sensors
    
    sens_result = sensitivity.compute_A(
        demands=baseline_demands,
        baseline_leaks=baseline_leaks,
        sensor_nodes=sensor_nodes
    )
    
    A = sens_result['A']
    print(f"  A shape: {A.shape} (num_sensors × num_nodes)")
    print(f"  Sensitivity matrix (∂h/∂l):")
    print(A)
    
    # Step 6: Measurement simulation
    print("\n[6] Simulating sensor measurements...")
    measurement_model = MeasurementModel(
        sensor_nodes=sensor_nodes,
        noise_std=0.01  # 1 cm std dev noise
    )
    
    # Baseline measurements
    y_baseline = measurement_model.measure(baseline_sol['heads'], seed=42)
    print(f"  Baseline measurements (no leaks): {y_baseline}")
    
    # Measurements with leak
    y_with_leak = measurement_model.measure(leak_sol['heads'], seed=42)
    print(f"  Measurements with leak: {y_with_leak}")
    print(f"  Measurement difference: {y_with_leak - y_baseline}")
    
    plot_heads(sensor_nodes, y_baseline, y_with_leak, 
              title="Sensor Measurements: Baseline vs With Leak")
    
    # Step 7: Verify linear model (y ≈ A @ x)
    print("\n[7] Verifying linear approximation y ≈ A @ x...")
    y_predicted = A @ leak_vector
    print(f"  True leak vector: {leak_vector}")
    print(f"  Measurement change (true): {y_with_leak - y_baseline}")
    print(f"  Predicted by A@x: {y_predicted}")
    print(f"  Linear model error: {np.linalg.norm(y_predicted - (y_with_leak - y_baseline)):.4f}")
    
    print("\n" + "=" * 60)
    print("TEST COMPLETE")
    print("=" * 60)


if __name__ == "__main__":
    main()
