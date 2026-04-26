"""
Test inverse solvers on small synthetic networks.
"""

import sys
import numpy as np
from pathlib import Path

# Add paths
forward_model_path = Path(__file__).resolve().parent.parent.parent / "forward-model-refined"
sys.path.insert(0, str(forward_model_path))

from core.network import WaterNetwork
from core.solver import HydraulicSolver
from core.sensitivity import SensitivityAnalyzer

# Import solvers
sys.path.insert(0, str(Path(__file__).parent.parent))
from solvers import LassoSolver, RidgeSolver
from metrics import LeakLocalizationMetrics, print_metrics


def test_simple_4node():
    """Test on simple 4-node ring network."""
    print("\n" + "="*60)
    print("TEST 1: Simple 4-Node Ring Network")
    print("="*60)
    
    # Create 4-node ring
    nodes = np.array([0, 1, 2, 3])
    edges = np.array([[0, 1], [1, 2], [2, 3], [3, 0]])
    demands = np.array([0., 0.1, 0., 0.1])  # Nodes 1,3 demand; 0,2 supply
    
    params = {
        'roughness': 130 * np.ones(4),
        'diameter': 250 * np.ones(4),
        'length': 1000 * np.ones(4)
    }
    
    network = WaterNetwork(nodes, edges, demands, params)
    
    # Solver
    solver = HydraulicSolver(network, tolerance=1e-3, relax=0.4)
    
    # Sensitivity analyzer
    analyzer = SensitivityAnalyzer(solver, epsilon=1e-4)
    result = analyzer.compute_A(demands, sensor_nodes=[0, 1, 2, 3])
    A = result['A']
    
    print(f"Network: 4 nodes, 4 edges")
    print(f"Sensitivity matrix A shape: {A.shape}")
    print(f"A condition number: {np.linalg.cond(A):.2e}")
    
    # Generate synthetic leak scenarios
    num_scenarios = 50
    x_true = np.zeros((num_scenarios, 4))
    
    # Leak scenarios: 1-2 leaks per scenario
    rng = np.random.RandomState(42)
    for i in range(num_scenarios):
        num_leaks = rng.choice([1, 2])
        leak_nodes = rng.choice(4, num_leaks, replace=False)
        leak_rates = rng.uniform(0.001, 0.05, num_leaks)
        x_true[i, leak_nodes] = leak_rates
    
    # Compute measurements
    y_true = x_true @ A.T
    
    # Add noise
    noise_level = 0.02
    y_noisy = y_true + rng.normal(0, noise_level * np.abs(y_true), y_true.shape)
    
    # Split into train/test
    split = 40
    x_train, x_test = x_true[:split], x_true[split:]
    y_train, y_test = y_noisy[:split], y_noisy[split:]
    
    print(f"\nTrain set: {split} scenarios, Test set: {num_scenarios - split} scenarios")
    print(f"Noise level: {noise_level * 100:.1f}%")
    
    # ===== Test LASSO =====
    print("\n" + "-"*60)
    print("LASSO Solver")
    print("-"*60)
    
    lasso = LassoSolver(lambda_range=(1e-4, 1e-1), cv_folds=5, verbose=1)
    lasso.fit(A, y_train)
    x_lasso = lasso.solve(A, y_test)
    
    metrics_lasso = LeakLocalizationMetrics.all_metrics(x_test, x_lasso, A)
    print_metrics(metrics_lasso, "LASSO: ")
    
    # ===== Test Ridge =====
    print("\n" + "-"*60)
    print("Ridge Solver")
    print("-"*60)
    
    ridge = RidgeSolver(lambda_range=(1e-4, 1e-1), cv_folds=5, verbose=1)
    ridge.fit(A, y_train)
    x_ridge = ridge.solve(A, y_test)
    
    metrics_ridge = LeakLocalizationMetrics.all_metrics(x_test, x_ridge, A)
    print_metrics(metrics_ridge, "Ridge: ")
    
    # ===== Summary =====
    print("\n" + "="*60)
    print("Summary: LASSO vs Ridge")
    print("="*60)
    print(f"{'Metric':<30} {'LASSO':<15} {'Ridge':<15}")
    print("-" * 60)
    for key in metrics_lasso.keys():
        if key in metrics_ridge:
            print(f"{key:<30} {metrics_lasso[key]:<15.4f} {metrics_ridge[key]:<15.4f}")
    
    return {
        'A': A,
        'x_true': x_test,
        'x_lasso': x_lasso,
        'x_ridge': x_ridge,
        'metrics_lasso': metrics_lasso,
        'metrics_ridge': metrics_ridge,
    }


if __name__ == "__main__":
    results = test_simple_4node()
    print("\n✓ Test completed successfully!")
