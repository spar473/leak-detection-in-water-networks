import unittest

import numpy as np

from p4p.forward.network import WaterNetwork
from p4p.forward.solver import HydraulicSolver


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

    def test_absolute_source_head_translates_fixed_demand_solution(self):
        solver = HydraulicSolver(self.make_network(), tolerance=1e-8)
        relative = solver.solve(np.array([-0.01, 0.01]))
        absolute = solver.solve(
            np.array([-0.01, 0.01]),
            source_head=50.0,
            initial_heads=relative["heads"] + 50.0,
        )
        self.assertTrue(absolute["converged"])
        np.testing.assert_allclose(absolute["heads"] - 50.0, relative["heads"], atol=1e-10)
        np.testing.assert_allclose(absolute["flows"], relative["flows"], atol=1e-10)

    def test_pressure_dependent_emitter_increases_with_source_head(self):
        solver = HydraulicSolver(self.make_network(), tolerance=1e-8)
        coefficients = np.array([0.0, 1e-5])
        base = solver.solve(source_head=40.0, initial_heads=np.array([40.0, 40.001]))
        low = solver.solve(
            source_head=40.0,
            leak_coefficients=coefficients,
            initial_heads=base["heads"],
        )
        high = solver.solve(
            source_head=60.0,
            leak_coefficients=coefficients,
            initial_heads=low["heads"] + 20.0,
        )
        self.assertTrue(low["converged"] and high["converged"])
        self.assertGreater(high["pressure_dependent_leaks"][1], low["pressure_dependent_leaks"][1])
        self.assertAlmostEqual(float(np.sum(high["balanced_demands"])), 0.0, places=12)

    def test_pressure_dependent_inputs_are_validated(self):
        solver = HydraulicSolver(self.make_network())
        with self.assertRaisesRegex(ValueError, "non-negative"):
            solver.solve(leak_coefficients=np.array([0.0, -1.0]))
        with self.assertRaisesRegex(ValueError, "positive"):
            solver.solve(leak_exponent=0.0)


if __name__ == "__main__":
    unittest.main()
