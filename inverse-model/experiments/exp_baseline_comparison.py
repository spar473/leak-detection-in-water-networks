"""
Phase 2 Experiment: LASSO vs Ridge Baseline Comparison

Compare LASSO and Ridge performance on test networks.
"""

import sys
import numpy as np
from pathlib import Path
import argparse

# Add paths
forward_model_path = Path('/Users/kevinnn.park/Documents/P4P/forward-model-refined')
sys.path.insert(0, str(forward_model_path))

inverse_model_path = Path('/Users/kevinnn.park/Documents/P4P/inverse-model')
sys.path.insert(0, str(inverse_model_path))

from core.network import WaterNetwork
from core.solver import HydraulicSolver
from core.sensitivity import SensitivityAnalyzer
from solvers import LassoSolver, RidgeSolver
from metrics import LeakLocalizationMetrics, print_metrics


def run_comparison_on_network(network_path: Path, network_name: str):
    """
    Run LASSO vs Ridge comparison on a single network.
    
    Args:
        network_path: Path to network JSON
        network_name: Network identifier (e.g., "graph10")
    """
    print(f"\n{'='*70}")
    print(f"Network: {network_name}")
    print(f"{'='*70}")
    
    # Load network
    network = WaterNetwork.from_json(str(network_path))
    
    # Solver and sensitivity analyzer
    solver = HydraulicSolver(network, tolerance=1e-3, relax=0.4)
    analyzer = SensitivityAnalyzer(solver, epsilon=1e-4)
    
    # Compute A matrix
    nominal_demands = np.full(network.num_nodes, 0.05)
    result = analyzer.compute_A(nominal_demands, sensor_nodes=list(range(network.num_nodes)))
    A = result['A']
    
    print(f"Network: {network.num_nodes} nodes, {network.num_edges} edges")
    print(f"A matrix shape: {A.shape}")
    print(f"A condition number: {np.linalg.cond(A):.2e}")
    
    # Generate synthetic scenarios
    rng = np.random.RandomState(42)
    num_scenarios_train = 80
    num_scenarios_test = 40
    
    x_train_true = np.zeros((num_scenarios_train, network.num_nodes))
    x_test_true = np.zeros((num_scenarios_test, network.num_nodes))
    
    # Training data
    for i in range(num_scenarios_train):
        num_leaks = rng.choice([1, 2, 3])
        leak_nodes = rng.choice(network.num_nodes, min(num_leaks, network.num_nodes), replace=False)
        leak_rates = rng.uniform(0.001, 0.05, len(leak_nodes))
        x_train_true[i, leak_nodes] = leak_rates
    
    # Test data
    for i in range(num_scenarios_test):
        num_leaks = rng.choice([1, 2, 3])
        leak_nodes = rng.choice(network.num_nodes, min(num_leaks, network.num_nodes), replace=False)
        leak_rates = rng.uniform(0.001, 0.05, len(leak_nodes))
        x_test_true[i, leak_nodes] = leak_rates
    
    # Measurements
    y_train_clean = x_train_true @ A.T
    y_test_clean = x_test_true @ A.T
    
    noise_level = 0.02
    y_train_noisy = y_train_clean + rng.normal(0, noise_level * np.abs(y_train_clean), y_train_clean.shape)
    y_test_noisy = y_test_clean + rng.normal(0, noise_level * np.abs(y_test_clean), y_test_clean.shape)
    
    # ===== LASSO =====
    print(f"\nLASSO Solver:")
    lasso = LassoSolver(lambda_range=(1e-4, 1e-1), cv_folds=5, verbose=0)
    lasso.fit(A, y_train_noisy)
    x_lasso = lasso.solve(A, y_test_noisy)
    metrics_lasso = LeakLocalizationMetrics.all_metrics(x_test_true, x_lasso, A)
    
    # ===== RIDGE =====
    print(f"\nRidge Solver:")
    ridge = RidgeSolver(lambda_range=(1e-4, 1e-1), cv_folds=5, verbose=0)
    ridge.fit(A, y_train_noisy)
    x_ridge = ridge.solve(A, y_test_noisy)
    metrics_ridge = LeakLocalizationMetrics.all_metrics(x_test_true, x_ridge, A)
    
    # ===== SUMMARY =====
    print(f"\n{'='*70}")
    print("Results Summary")
    print(f"{'='*70}")
    print(f"{'Metric':<30} {'LASSO':<15} {'Ridge':<15} {'Winner':<10}")
    print("-" * 70)
    
    for key in sorted(metrics_lasso.keys()):
        if isinstance(metrics_lasso[key], (int, float)):
            lasso_val = metrics_lasso[key]
            ridge_val = metrics_ridge[key]
            
            # Determine winner (lower is better for errors, higher is better for accuracy)
            if 'error' in key or 'nrmse' in key:
                winner = 'Ridge' if ridge_val < lasso_val else 'LASSO' if lasso_val < ridge_val else 'Tie'
            else:
                winner = 'LASSO' if lasso_val > ridge_val else 'Ridge' if ridge_val > lasso_val else 'Tie'
            
            print(f"{key:<30} {lasso_val:<15.4f} {ridge_val:<15.4f} {winner:<10}")
    
    return {
        'network': network_name,
        'A_shape': A.shape,
        'metrics_lasso': metrics_lasso,
        'metrics_ridge': metrics_ridge,
    }


def main():
    parser = argparse.ArgumentParser(description="Phase 2: LASSO vs Ridge Comparison")
    parser.add_argument('--network', type=str, default=None, help='Network path (if None, test all)')
    parser.add_argument('--verbose', action='store_true', help='Verbose output')
    args = parser.parse_args()
    
    if args.network:
        # Test single network
        network_path = Path(args.network)
        network_name = network_path.stem
        results = [run_comparison_on_network(network_path, network_name)]
    else:
        # Test all P4P networks
        network_dir = Path('/Users/kevinnn.park/Documents/P4P/trial/networks')
        networks = ['graph10.json', 'graph20.json', 'random_n8_s10.json', 'random_n8_s3.json']
        results = []
        
        for network_file in networks:
            network_path = network_dir / network_file
            if network_path.exists():
                network_name = network_path.stem
                result = run_comparison_on_network(network_path, network_name)
                results.append(result)
            else:
                print(f"Skipping {network_file} (not found)")
    
    # Summary table
    print(f"\n\n{'='*70}")
    print("FINAL SUMMARY ACROSS ALL NETWORKS")
    print(f"{'='*70}\n")
    
    for result in results:
        print(f"{result['network']}:")
        lasso_f1 = result['metrics_lasso'].get('F1', 0)
        ridge_f1 = result['metrics_ridge'].get('F1', 0)
        print(f"  LASSO F1: {lasso_f1:.4f}, Ridge F1: {ridge_f1:.4f}")


if __name__ == "__main__":
    main()
