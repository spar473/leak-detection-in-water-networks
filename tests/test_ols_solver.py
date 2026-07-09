import sys
from pathlib import Path
import unittest

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "inverse-model"))

from solvers import OlsSolver  # noqa: E402


class OlsSolverTests(unittest.TestCase):
    def test_batched_lstsq_recovers_full_rank_solution(self):
        A = np.array([[1.0, 0.0], [0.0, 2.0]])
        x_true = np.array([[0.2, 0.4], [0.0, 0.7]])
        y = x_true @ A.T

        solver = OlsSolver(method="lstsq")
        fit_info = solver.fit(A, y)
        x_pred = solver.solve(A, y)

        self.assertEqual(fit_info["rank"], 2)
        self.assertTrue(np.allclose(x_pred, x_true))

    def test_pinv_matches_numpy_pseudoinverse_for_underdetermined_system(self):
        A = np.array([[1.0, 2.0, 0.0], [0.0, 1.0, 1.0]])
        y = np.array([[1.0, 0.5], [0.25, 0.75]])

        solver = OlsSolver(method="pinv")
        solver.fit(A, y)
        x_pred = solver.solve(A, y)

        expected = y @ np.linalg.pinv(A).T
        self.assertTrue(np.allclose(x_pred, expected))


if __name__ == "__main__":
    unittest.main()
