"""
Final forward-model validation against bundled simple and generated networks.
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


def validate_all_networks():
    """Comprehensive validation on all bundled networks."""
    print("\n" + "=" * 80)
    print("FORWARD MODEL - FINAL VALIDATION")
    print("=" * 80)

    print("\n[TEST 1] Simple Synthetic Networks")
    print("-" * 80)
    print(f"{'Network':<20} {'Nodes':<8} {'Edges':<8} {'Conv':<8} {'Iter':<8} {'Residual':<12}")
    print("-" * 80)

    for num_nodes in [4, 6, 8]:
        network = load_network_simple(num_nodes=num_nodes)
        demands = network.demands.copy()
        solver = HydraulicSolver(network, max_iterations=200, tolerance=1e-3, relax=0.4)
        sol = solver.solve(demands, leaks=None)

        conv_str = "yes" if sol["converged"] else "no"
        print(
            f"{'Ring (n=' + str(num_nodes) + ')':<20} "
            f"{network.num_nodes:<8} {network.num_edges:<8} {conv_str:<8} "
            f"{sol['iterations']:<8} {sol['residual']:<12.2e}"
        )

    print("\n[TEST 2] Bundled JSON Networks")
    print("-" * 80)

    network_dir = default_network_dir()
    network_files = sorted(network_dir.glob("*.json"))
    results = []

    for net_file in network_files:
        try:
            network = load_network_from_json(str(net_file))
            solver = HydraulicSolver(network, max_iterations=200, tolerance=1e-3, relax=0.4)
            sol = solver.solve(network.demands, leaks=None)

            continuity_error = float(np.max(np.abs(network.B @ sol["flows"] - network.demands)))
            conv_str = "yes" if sol["converged"] else "no"

            print(
                f"{net_file.stem:<24} {network.num_nodes:<8} {network.num_edges:<8} "
                f"{conv_str:<8} {sol['iterations']:<8} "
                f"res={sol['residual']:.2e} cont={continuity_error:.2e}"
            )

            results.append(
                {
                    "name": net_file.stem,
                    "network_path": net_file,
                    "nodes": network.num_nodes,
                    "edges": network.num_edges,
                    "converged": sol["converged"],
                    "iterations": sol["iterations"],
                    "residual": sol["residual"],
                    "continuity_error": continuity_error,
                }
            )
        except Exception as exc:
            print(f"{net_file.stem:<24} ERROR: {str(exc)[:50]}")

    print("\n[TEST 3] Sensitivity Matrix Validation")
    print("-" * 80)

    if results:
        mid_result = results[len(results) // 2]
        network = load_network_from_json(str(mid_result["network_path"]))
        solver = HydraulicSolver(network, max_iterations=200, tolerance=1e-3, relax=0.4)
        baseline = solver.solve(network.demands, leaks=None)

        if baseline["converged"]:
            analyzer = SensitivityAnalyzer(solver, epsilon=1e-4)
            sensor_nodes = list(range(network.num_nodes))
            sens_result = analyzer.compute_A(demands=network.demands, sensor_nodes=sensor_nodes)
            A = sens_result["A"]

            leak_node = network.num_nodes // 2
            leak_size = 0.005
            leaks = np.zeros(network.num_nodes)
            leaks[leak_node] = leak_size

            leak_sol = solver.solve(network.demands, leaks=leaks)
            y_true = leak_sol["heads"] - baseline["heads"]
            y_pred = A @ leaks
            rel_error = np.linalg.norm(y_true - y_pred) / max(np.linalg.norm(y_true), 1e-12)

            print(f"Network: {mid_result['name']}")
            print(f"  A matrix shape: {A.shape}")
            print(f"  Frobenius norm: {np.linalg.norm(A):.2e}")
            print(f"  Condition number: {np.linalg.cond(A):.2e}")
            print(f"  Relative linearization error: {rel_error:.2%}")

    print("\n[SUMMARY]")
    print("-" * 80)

    if results:
        conv_count = sum(1 for r in results if r["converged"])
        avg_iter = np.mean([r["iterations"] for r in results])
        max_cont_err = max(r["continuity_error"] for r in results)

        print(f"Networks tested: {len(results)}")
        print(f"Converged: {conv_count}/{len(results)}")
        print(f"Avg iterations: {avg_iter:.1f}")
        print(f"Max continuity error: {max_cont_err:.2e}")
        print("\nForward model validation complete.")

    print("\n" + "=" * 80)


if __name__ == "__main__":
    validate_all_networks()
