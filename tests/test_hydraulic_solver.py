import sys
from pathlib import Path
import unittest

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "forward-model-refined"))

from core.network import WaterNetwork  # noqa: E402
from core.solver import HydraulicSolver  # noqa: E402


def make_solver_network():
    nodes = np.array([0, 1, 2], dtype=int)
    edges = np.array([[0, 1], [0, 2]], dtype=int)
    demands = np.array([-0.003, 0.001, 0.002], dtype=float)
    params = {
        "roughness": np.array([130.0, 130.0], dtype=float),
        "diameter": np.array([250.0, 250.0], dtype=float),
        "length": np.array([100.0, 100.0], dtype=float),
    }
    network = WaterNetwork(nodes, edges, demands, params)
    network.validate()
    return network


class HydraulicSolverTests(unittest.TestCase):
    def test_solver_returns_expected_shapes_and_converges(self):
        network = make_solver_network()
        solver = HydraulicSolver(network, tolerance=1e-8)

        result = solver.solve(network.demands)

        self.assertEqual(result["heads"].shape, (network.num_nodes,))
        self.assertEqual(result["flows"].shape, (network.num_edges,))
        self.assertTrue(result["converged"])
        self.assertLess(result["residual"], 1e-8)

    def test_solver_outputs_have_no_nan_values(self):
        network = make_solver_network()
        solver = HydraulicSolver(network, tolerance=1e-8)

        result = solver.solve(network.demands)

        self.assertFalse(np.isnan(result["heads"]).any())
        self.assertFalse(np.isnan(result["flows"]).any())

    def test_source_reference_compensation_keeps_total_demand_balanced(self):
        network = make_solver_network()
        solver = HydraulicSolver(network, tolerance=1e-8)
        unbalanced_demands = np.array([0.0, 0.001, 0.002], dtype=float)
        leaks = np.array([0.0, 0.0005, 0.0], dtype=float)

        result = solver.solve(unbalanced_demands, leaks=leaks)
        balanced_demands = result["balanced_demands"]

        self.assertAlmostEqual(float(np.sum(balanced_demands)), 0.0, delta=1e-12)
        self.assertAlmostEqual(float(balanced_demands[0]), -0.0035, delta=1e-12)
        self.assertTrue(np.allclose(network.B @ result["flows"], balanced_demands, atol=1e-8))

    def test_adding_small_leak_changes_non_source_heads(self):
        network = make_solver_network()
        solver = HydraulicSolver(network, tolerance=1e-8)

        baseline = solver.solve(network.demands)
        leaked = solver.solve(network.demands, leaks=np.array([0.0, 0.0, 1e-4], dtype=float))

        self.assertGreater(float(np.max(np.abs(leaked["heads"][1:] - baseline["heads"][1:]))), 1e-8)

    def test_repeated_solve_with_same_input_is_stable(self):
        network = make_solver_network()
        solver = HydraulicSolver(network, tolerance=1e-8)

        first = solver.solve(network.demands)
        second = solver.solve(network.demands)

        self.assertTrue(np.allclose(first["heads"], second["heads"], atol=1e-12))
        self.assertTrue(np.allclose(first["flows"], second["flows"], atol=1e-12))


if __name__ == "__main__":
    unittest.main()
