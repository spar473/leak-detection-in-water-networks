import sys
import unittest
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "inverse-model"))

from solvers import NNLSSolver, PositiveRidgeSolver  # noqa: E402


class ConstrainedSolverTests(unittest.TestCase):
    def test_nnls_recovers_simple_nonnegative_sparse_solution(self):
        A = np.array([[1.0, 0.2, 0.0], [0.0, 1.0, 1.0], [1.0, 0.0, 0.5]])
        x_true = np.array([0.8, 0.0, 0.4])
        y = A @ x_true

        solver = NNLSSolver()
        solver.fit(A, y)
        x_pred, diagnostics = solver.solve_with_diagnostics(A, y)

        np.testing.assert_allclose(x_pred, x_true, atol=1e-8)
        self.assertTrue(np.all(x_pred >= -1e-12))
        self.assertTrue(np.isfinite(diagnostics["residual_norm"]))
        self.assertTrue(diagnostics["true_nonnegative_constraint"])

    def test_nnls_handles_batched_measurements(self):
        A = np.array([[1.0, 0.0, 0.5], [0.0, 1.0, 0.25], [0.2, 0.1, 1.0]])
        x_true = np.array([[1.0, 0.0, 0.3], [0.0, 0.7, 0.2]])
        y = x_true @ A.T

        solver = NNLSSolver()
        x_pred, diagnostics = solver.solve_with_diagnostics(A, y)

        self.assertEqual(x_pred.shape, x_true.shape)
        np.testing.assert_allclose(x_pred, x_true, atol=1e-8)
        self.assertTrue(np.all(x_pred >= -1e-12))
        self.assertEqual(np.asarray(diagnostics["residual_norm"]).shape, (2,))

    def test_positive_ridge_returns_nonnegative_values(self):
        A = np.array([[1.0, -0.4], [0.2, 1.0], [1.0, 0.5]])
        y = np.array([1.0, 0.1, 0.8])

        solver = PositiveRidgeSolver(alpha=1e-2)
        x_pred, diagnostics = solver.solve_with_diagnostics(A, y)

        self.assertTrue(np.all(x_pred >= -1e-12))
        self.assertEqual(diagnostics["alpha"], 1e-2)
        self.assertTrue(diagnostics["true_nonnegative_constraint"])
        self.assertFalse(diagnostics["post_hoc_clipping"])

    def test_positive_ridge_alpha_zero_matches_nnls(self):
        A = np.array([[1.0, 0.2, 0.0], [0.0, 1.0, 1.0], [1.0, 0.0, 0.5]])
        y = A @ np.array([0.4, 0.0, 0.9])

        nnls_x = NNLSSolver().solve(A, y)
        ridge_x = PositiveRidgeSolver(alpha=0.0).solve(A, y)

        np.testing.assert_allclose(ridge_x, nnls_x, atol=1e-7)

    def test_positive_ridge_larger_alpha_reduces_solution_norm(self):
        A = np.array([[1.0, 0.2], [0.4, 1.0], [1.0, 1.0]])
        y = np.array([1.0, 0.9, 1.6])

        small = PositiveRidgeSolver(alpha=1e-6).solve(A, y)
        large = PositiveRidgeSolver(alpha=10.0).solve(A, y)

        self.assertLess(np.linalg.norm(large), np.linalg.norm(small))


if __name__ == "__main__":
    unittest.main()
