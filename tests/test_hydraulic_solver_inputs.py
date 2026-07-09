import sys
import unittest
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "forward-model-refined"))

from core.network import WaterNetwork  # noqa: E402
from core.solver import HydraulicSolver  # noqa: E402


class HydraulicSolverInputTests(unittest.TestCase):
    def make_network(self):
        return WaterNetwork(
            nodes=np.array([0, 1]),
            edges=np.array([[0, 1]]),
            demands=np.zeros(2),
            params={
                "roughness": np.array([130.0]),
                "diameter": np.array([250.0]),
                "length": np.array([100.0]),
            },
        )

    def test_solve_uses_supplied_demands(self):
        solver = HydraulicSolver(self.make_network(), tolerance=1e-8)
        result = solver.solve(np.array([-0.01, 0.01]))

        self.assertTrue(result["converged"])
        self.assertAlmostEqual(abs(float(result["flows"][0])), 0.01, places=7)

    def test_warm_start_preserves_solution(self):
        solver = HydraulicSolver(self.make_network(), tolerance=1e-8)
        cold = solver.solve(np.array([-0.01, 0.01]))
        warm = solver.solve(np.array([-0.011, 0.011]), initial_heads=cold["heads"])

        self.assertTrue(warm["converged"])
        self.assertAlmostEqual(abs(float(warm["flows"][0])), 0.011, places=7)


if __name__ == "__main__":
    unittest.main()
