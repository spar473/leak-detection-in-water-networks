#!/usr/bin/env python3
"""
Demo: Using generated networks with the forward model.

Shows the complete workflow:
1. Generate a network
2. Load it in the forward model
3. Solve and get sensitivity matrix
4. Add noise and simulate measurements
"""

import sys
import numpy as np
from pathlib import Path

# Add forward model to path
sys.path.insert(0, '/Users/kevinnn.park/Documents/P4P/forward-model-refined')

from core.network import WaterNetwork
from core.solver import HydraulicSolver
from core.sensitivity import SensitivityAnalyzer
from simulation.measurement import MeasurementModel
from simulation.scenarios import LeakScenario
from utils.loaders import load_network_from_json
from utils.metrics import compute_metrics


def main():
    """Complete workflow demo."""
    
    print("\n" + "="*80)
    print("DEMO: Generated Network → Forward Model → Sensitivity")
    print("="*80)
    
    # 1. Load a generated network
    print("\n[1] Loading generated network...")
    network_path = Path("/Users/kevinnn.park/Documents/P4P/data/networks_generated/network_n8_e8_5555.json")
    
    if not network_path.exists():
        print(f"  ⚠ Network not found: {network_path}")
        print("  Generating one first...")
        import subprocess
        subprocess.run([
            "python", "/Users/kevinnn.park/Documents/P4P/network_generator.py",
            "--type", "ring",
            "--nodes", "8",
            "--seed", "42"
        ])
    
    network = load_network_from_json(str(network_path))
    print(f"  ✓ Loaded: {network.num_nodes} nodes, {network.num_edges} edges")
    print(f"  Network file: {network_path.name}")
    
    # Get demands from network
    demands = network.get_total_demands()
    print(f"  Demands: {demands[:3]}... (sum: {np.sum(demands):.2e} ≈ 0)")
    
    # 2. Solve forward model (no leaks)
    print("\n[2] Solving forward model (no leaks)...")
    solver = HydraulicSolver(network, max_iterations=200, tolerance=1e-3, relax=0.4)
    result_baseline = solver.solve(demands=demands, leaks=None)
    
    print(f"  ✓ Converged: {result_baseline['converged']}")
    print(f"  Iterations: {result_baseline['iterations']}")
    print(f"  Residual: {result_baseline['residual']:.2e}")
    print(f"  Heads range: [{result_baseline['heads'].min():.3f}, {result_baseline['heads'].max():.3f}] m")
    
    # 3. Compute sensitivity matrix (A = ∂heads/∂leaks)
    print("\n[3] Computing sensitivity matrix A...")
    analyzer = SensitivityAnalyzer(solver, epsilon=1e-4)
    A_result = analyzer.compute_A(demands=demands, sensor_nodes=list(range(network.num_nodes)))
    
    A = A_result['A']
    print(f"  ✓ A matrix shape: {A.shape}")
    print(f"  A matrix Frobenius norm: {np.linalg.norm(A, 'fro'):.3f}")
    print(f"  A matrix range: [{A.min():.4f}, {A.max():.4f}]")
    
    # 4. Generate a random leak scenario
    print("\n[4] Generating random leak scenario...")
    leak_gen = LeakScenario(
        num_nodes=network.num_nodes,
        num_leaks=2,
        max_leak_rate=0.03,
        seed=42
    )
    leaks_true = leak_gen.generate(seed=42)
    
    leak_locations = np.nonzero(leaks_true)[0]
    print(f"  ✓ True leaks at nodes: {leak_locations.tolist()}")
    print(f"  Leak rates: {leaks_true[leak_locations]}")
    
    # 5. Solve with leaks
    print("\n[5] Solving with leaks...")
    result_leaky = solver.solve(demands=demands, leaks=leaks_true)
    
    print(f"  ✓ Converged: {result_leaky['converged']}")
    print(f"  Iterations: {result_leaky['iterations']}")
    heads_with_leak = result_leaky['heads']
    
    # 6. Linear approximation: y ≈ A @ x
    print("\n[6] Linear model validation...")
    y_linear = A @ leaks_true
    y_true = heads_with_leak - result_baseline['heads']  # Head changes due to leaks
    
    error_linear = np.linalg.norm(y_linear - y_true)
    error_relative = error_linear / np.linalg.norm(y_true) if np.linalg.norm(y_true) > 0 else 0
    
    print(f"  Linear approx error: {error_linear:.4f} m")
    print(f"  Relative error: {error_relative*100:.2f}%")
    print(f"  (Small error = good linear regime validity)")
    
    # 7. Add measurement noise
    print("\n[7] Simulating noisy measurements...")
    sensor_nodes = list(range(network.num_nodes))  # All nodes are sensors
    measurement_model = MeasurementModel(sensor_nodes=sensor_nodes, noise_std=0.02)
    heads_measured = measurement_model.measure(heads_with_leak, seed=42)
    
    y_measured = heads_measured - result_baseline['heads']
    noise_levels = np.abs(y_measured - y_true)
    
    print(f"  ✓ Added Gaussian noise (σ = 0.02 m)")
    print(f"  Noise levels: {noise_levels[:4]}...")
    print(f"  Max noise: {noise_levels.max():.4f} m")
    
    # 8. Summary for Phase 2
    print("\n[8] Summary (Ready for Phase 2 - Inverse Model)...")
    print(f"  Given: A matrix (shape {A.shape})")
    print(f"  Given: y_measured (noisy heads, {len(y_measured)} sensors)")
    print(f"  Find: x (leak vector, {len(leaks_true)} nodes)")
    print(f"  Formulation: min ||Ax - y||² + λ||x||₁  (LASSO)")
    
    print("\n  Inverse problem setup:")
    print(f"    - A matrix ready from forward model sensitivity")
    print(f"    - Noisy measurements ready")
    print(f"    - True solution known: x = {leaks_true}")
    
    # Sample metrics
    metrics = compute_metrics(leaks_true, leaks_true*0.5)  # Dummy prediction for demo
    print(f"\n  Metric example (L2 error for this scenario): {metrics['l2_error']:.4f}")
    
    print("\n" + "="*80)
    print("✓ READY FOR PHASE 2: LASSO/Ridge/Bayesian solvers")
    print("="*80 + "\n")
    
    # Save state for next phase
    return {
        'network': network,
        'A': A,
        'y_measured': y_measured,
        'leaks_true': leaks_true,
        'demands': demands,
        'heads_baseline': result_baseline['heads']
    }


if __name__ == '__main__':
    state = main()
    print("State ready for phase 2 inverse solvers!")
