import unittest

import numpy as np
from solvers.lasso import compute_l_curve  # noqa: E402


class LassoLCurveTests(unittest.TestCase):
    def test_l_curve_outputs_rows(self):
        A = np.array([[1.0, 0.0], [0.0, 1.0]])
        y = np.array([[0.5, 0.0], [0.0, 0.5]])
        lambdas = np.array([0.01, 0.1, 1.0])

        rows = compute_l_curve(A, y, lambdas)
        self.assertEqual(len(rows), 3)
        self.assertTrue(all("residual_norm" in row for row in rows))
        self.assertTrue(all("solution_norm" in row for row in rows))


if __name__ == "__main__":
    unittest.main()
