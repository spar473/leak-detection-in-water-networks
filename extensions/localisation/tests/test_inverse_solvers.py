import unittest

import numpy as np

from p4p import inverse
from p4p.inverse import LassoSolver, RidgeSolver


class BaselineInverseSolverTests(unittest.TestCase):
    def setUp(self):
        self.A = np.eye(2, dtype=float)
        self.y = np.array([2.0, -1.0], dtype=float)

    def test_public_inverse_surface_is_minimal(self):
        self.assertEqual(
            inverse.__all__,
            ["InverseSolver", "LassoSolver", "RidgeSolver"],
        )

    def test_fixed_ridge_solution_and_posthoc_clipping(self):
        signed = RidgeSolver(
            lambda_range=(1.0, 1.0),
            n_lambdas=1,
            use_closed_form=True,
            verbose=0,
        )
        signed.fit(self.A, self.y)
        self.assertTrue(np.allclose(signed.solve(self.A, self.y), [1.0, -0.5]))

        clipped = RidgeSolver(
            lambda_range=(1.0, 1.0),
            n_lambdas=1,
            use_closed_form=True,
            non_negative=True,
            verbose=0,
        )
        clipped.fit(self.A, self.y)
        estimate, diagnostics = clipped.solve_with_diagnostics(self.A, self.y)
        self.assertTrue(np.allclose(estimate, [1.0, 0.0]))
        self.assertTrue(diagnostics["post_hoc_clipping"])
        self.assertFalse(diagnostics["true_nonnegative_constraint"])

    def test_fixed_lasso_solution_and_posthoc_clipping(self):
        signed = LassoSolver(
            lambda_range=(0.25, 0.25),
            n_lambdas=1,
            normalize_columns=False,
            verbose=0,
        )
        signed.fit(self.A, self.y)
        self.assertTrue(np.allclose(signed.solve(self.A, self.y), [1.5, -0.5]))

        clipped = LassoSolver(
            lambda_range=(0.25, 0.25),
            n_lambdas=1,
            normalize_columns=False,
            non_negative=True,
            verbose=0,
        )
        clipped.fit(self.A, self.y)
        estimate, diagnostics = clipped.solve_with_diagnostics(self.A, self.y)
        self.assertTrue(np.allclose(estimate, [1.5, 0.0]))
        self.assertTrue(diagnostics["post_hoc_clipping"])
        self.assertFalse(diagnostics["true_nonnegative_constraint"])

    def test_single_and_batch_shapes(self):
        solver = RidgeSolver(
            lambda_range=(1e-3, 1e-3),
            n_lambdas=1,
            use_closed_form=True,
            verbose=0,
        )
        solver.fit(self.A, self.y)
        self.assertEqual(solver.solve(self.A, self.y).shape, (2,))
        self.assertEqual(solver.solve(self.A, np.vstack([self.y, self.y])).shape, (2, 2))

    def test_solve_before_fit_is_rejected(self):
        with self.assertRaises(RuntimeError):
            LassoSolver(verbose=0).solve(self.A, self.y)
        with self.assertRaises(RuntimeError):
            RidgeSolver(verbose=0).solve(self.A, self.y)


if __name__ == "__main__":
    unittest.main()
