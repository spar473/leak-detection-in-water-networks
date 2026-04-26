"""
Detailed forward-model checks with balanced demand configurations.
"""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from project_paths import add_project_paths, default_network_dir

add_project_paths()

from core.hydraulics import HeadLossModel
from core.sensitivity import SensitivityAnalyzer
from core.solver import HydraulicSolver
from utils.loaders import load_network_from_json, load_network_simple


def balance_demands(demands: np.ndarray, source_idx: int = 0) -> np.ndarray:
    """Adjust one source node so the demand vector sums to zero."""
    balanced = np.asarray(demands, dtype=float).copy()
    balanced[source_idx] = -np.sum(np.delete(balanced, source_idx))
    return balanced


def test_solver_physics():
    print("\n" + "=" * 70)
    print("TEST: SOLVER PHYSICS")
    print("=" * 70)

    network = load_network_simple(num_nodes=4)
    demands = balance_demands(np.array([0.0, 0.0, 0.05, 0.05]))
    solver = HydraulicSolver(network, max_iterations=100, tolerance=1e-3, relax=0.5)
    sol = solver.solve(demands, leaks=None)

    print(f"Converged: {sol['converged']} ({sol['iterations']} iterations)")
    print(f"Residual: {sol['residual']:.2e}")
    print(f"Heads: {sol['heads']}")
    print(f"Flows: {sol['flows']}")

    print("\nEnergy balance check:")
    for i in range(network.num_edges):
        src, tgt = network.edges[i]
        src_idx = np.where(network.nodes == src)[0][0]
        tgt_idx = np.where(network.nodes == tgt)[0][0]
        head_diff = sol["heads"][src_idx] - sol["heads"][tgt_idx]
        resistance = HeadLossModel.compute_resistance_coefficient(
            network.params["roughness"][i],
            network.params["diameter"][i],
            network.params["length"][i],
        )
        head_loss = HeadLossModel.head_loss(sol["flows"][i], resistance)
        print(f"  Pipe {i}: h_diff={head_diff:.4f}, h_loss={head_loss:.4f}, error={head_diff - head_loss:.4e}")

    print("\nContinuity check:")
    print(f"  max |Bq-d| = {np.max(np.abs(network.B @ sol['flows'] - demands)):.2e}")


def test_sensitivity_matrix_properties():
    print("\n" + "=" * 70)
    print("TEST: SENSITIVITY MATRIX")
    print("=" * 70)

    network = load_network_simple(num_nodes=6)
    demands = balance_demands(np.array([0.0, 0.0, 0.05, 0.05, 0.0, 0.0]))
    solver = HydraulicSolver(network, max_iterations=200, tolerance=1e-4, relax=0.3)
    sensitivity = SensitivityAnalyzer(solver, epsilon=1e-4)
    baseline = solver.solve(demands, leaks=None)

    print(f"Converged baseline: {baseline['converged']}")
    if baseline["converged"]:
        A = sensitivity.compute_A(demands=demands, sensor_nodes=list(range(network.num_nodes)))["A"]
        print(f"A shape: {A.shape}")
        print(f"A Frobenius norm: {np.linalg.norm(A):.4f}")
        print(f"A condition number: {np.linalg.cond(A):.2e}")

        leaks = np.zeros(network.num_nodes)
        leaks[2] = 0.005
        leak_sol = solver.solve(demands, leaks=leaks)
        y_true = leak_sol["heads"] - baseline["heads"]
        y_pred = A @ leaks
        print(f"Linearity error: {np.linalg.norm(y_true - y_pred):.4e}")


def test_all_networks_quick():
    print("\n" + "=" * 70)
    print("TEST: ALL NETWORKS (Quick)")
    print("=" * 70)

    network_dir = default_network_dir()
    network_files = sorted(network_dir.glob("*.json"))

    print(f"{'Network':<25} {'Nodes':<8} {'Edges':<8} {'Converged':<12} {'Iter':<8}")
    print("-" * 61)

    for net_file in network_files:
        try:
            network = load_network_from_json(str(net_file))
            solver = HydraulicSolver(network, max_iterations=100, tolerance=1e-3, relax=0.3)
            sol = solver.solve(network.demands, leaks=None)
            conv_str = "YES" if sol["converged"] else "NO"
            print(f"{net_file.stem:<25} {network.num_nodes:<8} {network.num_edges:<8} {conv_str:<12} {sol['iterations']:<8}")
        except Exception as exc:
            print(f"{net_file.stem:<25} ERROR: {str(exc)[:40]}")


def test_robustness():
    print("\n" + "=" * 70)
    print("TEST: ROBUSTNESS")
    print("=" * 70)

    network = load_network_simple(num_nodes=6)
    solver = HydraulicSolver(network, max_iterations=100, tolerance=1e-3, relax=0.3)

    configs = [
        ("Uniform", balance_demands(np.full(6, 0.03))),
        ("Central", balance_demands(np.array([0.0, 0.0, 0.1, 0.1, 0.0, 0.0]))),
        ("End-fed", balance_demands(np.array([0.0, 0.0, 0.0, 0.0, 0.05, 0.05]))),
        ("Distributed", balance_demands(np.array([0.0, 0.02, 0.02, 0.02, 0.02, 0.02]))),
    ]

    print(f"{'Config':<15} {'Converged':<12} {'Iter':<8} {'Head range':<20} {'Flow range':<20}")
    print("-" * 75)

    for name, demands in configs:
        sol = solver.solve(demands, leaks=None)
        conv_str = "YES" if sol["converged"] else "NO"
        h_range = f"[{sol['heads'].min():.2f}, {sol['heads'].max():.2f}]"
        q_range = f"[{sol['flows'].min():.3f}, {sol['flows'].max():.3f}]"
        print(f"{name:<15} {conv_str:<12} {sol['iterations']:<8} {h_range:<20} {q_range:<20}")


def main():
    print("\n" + "=" * 70)
    print("FORWARD MODEL - DETAILED TESTING")
    print("=" * 70)

    test_solver_physics()
    test_sensitivity_matrix_properties()
    test_all_networks_quick()
    test_robustness()

    print("\n" + "=" * 70)
    print("TESTING COMPLETE")
    print("=" * 70)


if __name__ == "__main__":
    main()
