"""
Minimal forward-model example on a small hand-built network.
"""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from project_paths import add_project_paths

add_project_paths()

from core.network import WaterNetwork
from core.sensitivity import SensitivityAnalyzer
from core.solver import HydraulicSolver
from simulation.measurement import MeasurementModel
from utils.plotting import plot_heads, plot_network


def create_simple_network():
    """Create a minimal 4-node network for testing."""
    nodes = np.array([0, 1, 2, 3])
    edges = np.array([[0, 1], [1, 2], [0, 3], [3, 2]])
    demands = np.array([-0.2, 0.0, 0.1, 0.1])
    params = {
        "roughness": np.array([130, 130, 130, 130]),
        "diameter": np.array([250, 250, 250, 250]),
        "length": np.array([1000, 1000, 1000, 1000]),
    }
    return WaterNetwork(nodes, edges, demands, params)


def main():
    print("=" * 60)
    print("MINIMAL FORWARD MODEL TEST")
    print("=" * 60)

    network = create_simple_network()
    solver = HydraulicSolver(network, max_iterations=100, tolerance=1e-4)

    baseline_sol = solver.solve(network.demands, leaks=np.zeros(network.num_nodes))
    print(f"Baseline converged: {baseline_sol['converged']}")
    print(f"Baseline residual: {baseline_sol['residual']:.2e}")

    plot_network(network, heads=baseline_sol["heads"], flows=baseline_sol["flows"], title="Network: No Leaks")

    leak_vector = np.zeros(network.num_nodes)
    leak_vector[2] = 0.05
    leak_sol = solver.solve(network.demands, leaks=leak_vector)
    print(f"Leak solve converged: {leak_sol['converged']}")
    print(f"Leak residual: {leak_sol['residual']:.2e}")

    plot_network(network, heads=leak_sol["heads"], flows=leak_sol["flows"], title="Network: With Leak at Node 2")

    sensitivity = SensitivityAnalyzer(solver, epsilon=1e-5)
    sensor_nodes = [0, 1, 2, 3]
    A = sensitivity.compute_A(
        demands=network.demands,
        baseline_leaks=np.zeros(network.num_nodes),
        sensor_nodes=sensor_nodes,
    )["A"]
    print(f"A shape: {A.shape}")
    print(A)

    measurement_model = MeasurementModel(sensor_nodes=sensor_nodes, noise_std=0.01)
    y_baseline = measurement_model.measure(baseline_sol["heads"], seed=42)
    y_with_leak = measurement_model.measure(leak_sol["heads"], seed=42)
    print(f"Measurement delta: {y_with_leak - y_baseline}")
    print(f"Linear model error: {np.linalg.norm((A @ leak_vector) - (y_with_leak - y_baseline)):.4f}")

    plot_heads(sensor_nodes, y_baseline, y_with_leak, title="Sensor Measurements: Baseline vs With Leak")


if __name__ == "__main__":
    main()
