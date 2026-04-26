"""
Forward-model smoke suite for simple regression checks.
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

from core.sensitivity import SensitivityAnalyzer
from core.solver import HydraulicSolver
from utils.loaders import load_network_from_json, load_network_simple


def test_simple_networks():
    print("\n" + "=" * 70)
    print("TEST 1: SIMPLE NETWORKS")
    print("=" * 70)

    for num_nodes in [4, 6, 8]:
        print(f"\n[Test] {num_nodes}-node ring network")
        network = load_network_simple(num_nodes=num_nodes)
        solver = HydraulicSolver(network, max_iterations=50, tolerance=1e-3, relax=0.5)

        sol = solver.solve(network.demands, leaks=None)
        print(f"  No leaks: converged={sol['converged']} iter={sol['iterations']} residual={sol['residual']:.2e}")

        leaks = np.zeros(num_nodes)
        leak_node = num_nodes // 2
        leaks[leak_node] = 0.01
        sol_leak = solver.solve(network.demands, leaks=leaks)
        print(
            f"  With leak at node {leak_node}: converged={sol_leak['converged']} "
            f"iter={sol_leak['iterations']} residual={sol_leak['residual']:.2e}"
        )


def test_standard_networks():
    print("\n" + "=" * 70)
    print("TEST 2: STANDARD NETWORKS (JSON)")
    print("=" * 70)

    network_dir = default_network_dir()
    network_files = list(network_dir.glob("*.json"))

    for net_file in sorted(network_files)[:4]:
        print(f"\n[Test] {net_file.stem}")
        try:
            network = load_network_from_json(str(net_file))
            solver = HydraulicSolver(network, max_iterations=50, tolerance=1e-3, relax=0.5)
            sol = solver.solve(network.demands, leaks=None)
            print(f"  Nodes: {network.num_nodes}, Edges: {network.num_edges}")
            print(f"  Baseline solve: converged={sol['converged']} iter={sol['iterations']} residual={sol['residual']:.2e}")

            if network.num_nodes >= 3:
                sensitivity = SensitivityAnalyzer(solver, epsilon=1e-5)
                A = sensitivity.compute_A(
                    demands=network.demands,
                    baseline_leaks=np.zeros(network.num_nodes),
                    sensor_nodes=[0, network.num_nodes // 2, network.num_nodes - 1],
                )["A"]
                print(f"  Sensitivity matrix A: shape {A.shape}")

        except Exception as exc:
            print(f"  ERROR: {str(exc)[:60]}")


def test_convergence_behavior():
    print("\n" + "=" * 70)
    print("TEST 3: CONVERGENCE BEHAVIOR")
    print("=" * 70)

    network = load_network_simple(num_nodes=6)
    solver = HydraulicSolver(network, max_iterations=50, tolerance=1e-3, relax=0.5)
    leak_sizes = [0.0, 0.005, 0.01, 0.02, 0.05]

    print(f"{'Leak (m^3/s)':<15} {'Converged':<12} {'Iterations':<12} {'Residual':<15}")
    print("-" * 54)

    for leak_size in leak_sizes:
        leaks = np.zeros(network.num_nodes)
        leaks[3] = leak_size
        sol = solver.solve(network.demands, leaks=leaks)
        conv_str = "YES" if sol["converged"] else "NO"
        print(f"{leak_size:<15.4f} {conv_str:<12} {sol['iterations']:<12} {sol['residual']:<15.2e}")


def main():
    print("\n" + "=" * 70)
    print("FORWARD MODEL TEST SUITE")
    print("=" * 70)

    test_simple_networks()
    test_standard_networks()
    test_convergence_behavior()

    print("\n" + "=" * 70)
    print("TEST SUITE COMPLETE")
    print("=" * 70)


if __name__ == "__main__":
    main()
