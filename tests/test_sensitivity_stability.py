import sys
from pathlib import Path
import unittest

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "forward-model-refined"))

from core.network import WaterNetwork  # noqa: E402
from core.sensitivity import SensitivityAnalyzer  # noqa: E402
from core.solver import HydraulicSolver  # noqa: E402


def make_sensitivity_network():
    nodes = np.array([0, 1, 2, 3], dtype=int)
    edges = np.array([[0, 1], [1, 2], [1, 3]], dtype=int)
    demands = np.array([-0.004, 0.001, 0.0015, 0.0015], dtype=float)
    params = {
        "roughness": np.array([130.0, 130.0, 130.0], dtype=float),
        "diameter": np.array([250.0, 250.0, 250.0], dtype=float),
        "length": np.array([100.0, 120.0, 140.0], dtype=float),
    }
    network = WaterNetwork(nodes, edges, demands, params)
    network.validate()
    return network


class SensitivityAnalyzerStabilityTests(unittest.TestCase):
    def test_compute_A_shape_sensor_nodes_baseline_and_source_column(self):
        network = make_sensitivity_network()
        solver = HydraulicSolver(network, tolerance=1e-8)
        analyzer = SensitivityAnalyzer(solver, epsilon=1e-5)
        sensor_nodes = [1, 3]

        result = analyzer.compute_A(network.demands, sensor_nodes=sensor_nodes)
        A = result["A"]

        self.assertEqual(A.shape, (len(sensor_nodes), network.num_nodes))
        self.assertEqual(result["sensor_nodes"], sensor_nodes)
        self.assertIn("baseline_heads", result)
        self.assertIn("baseline_solution", result)
        self.assertEqual(result["baseline_heads"].shape, (network.num_nodes,))
        self.assertTrue(np.allclose(A[:, 0], 0.0, atol=1e-8))

    def test_recomputing_same_epsilon_gives_nearly_identical_values(self):
        network = make_sensitivity_network()
        solver = HydraulicSolver(network, tolerance=1e-8)
        analyzer = SensitivityAnalyzer(solver, epsilon=1e-5)
        sensor_nodes = [1, 2, 3]

        first = analyzer.compute_A(network.demands, sensor_nodes=sensor_nodes)["A"]
        second = analyzer.compute_A(network.demands, sensor_nodes=sensor_nodes)["A"]

        self.assertTrue(np.allclose(first, second, rtol=1e-8, atol=1e-10))

    def test_nearby_epsilon_values_change_smoothly(self):
        network = make_sensitivity_network()
        sensor_nodes = [1, 2, 3]
        solver_a = HydraulicSolver(network, tolerance=1e-8)
        solver_b = HydraulicSolver(network, tolerance=1e-8)

        A = SensitivityAnalyzer(solver_a, epsilon=1e-5).compute_A(
            network.demands,
            sensor_nodes=sensor_nodes,
        )["A"]
        A_near = SensitivityAnalyzer(solver_b, epsilon=1.1e-5).compute_A(
            network.demands,
            sensor_nodes=sensor_nodes,
        )["A"]
        relative_change = np.linalg.norm(A_near - A) / max(np.linalg.norm(A), 1e-12)

        self.assertLess(relative_change, 0.05)

    def test_column_convergence_metadata_is_reported(self):
        network = make_sensitivity_network()
        solver = HydraulicSolver(network, tolerance=1e-8)
        analyzer = SensitivityAnalyzer(solver, epsilon=1e-5)

        result = analyzer.compute_A(network.demands, sensor_nodes=[1, 2])

        self.assertEqual(len(result["column_converged"]), network.num_nodes)
        self.assertEqual(len(result["column_diagnostics"]), network.num_nodes)
        self.assertEqual(result["failed_columns"], [])
        self.assertTrue(all(result["column_converged"]))
        self.assertTrue(all("residual" in item for item in result["column_diagnostics"]))


if __name__ == "__main__":
    unittest.main()
