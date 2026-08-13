import unittest

import numpy as np

from p4p.baseline import run_baseline


class BaselinePipelineTests(unittest.TestCase):
    def test_end_to_end_pipeline_is_deterministic_and_informative(self):
        first = run_baseline()
        second = run_baseline()

        self.assertEqual(first, second)
        self.assertTrue(first["forward"]["converged"])
        self.assertEqual(first["forward"]["sensitivity_shape"], [3, 4])
        self.assertLess(first["forward"]["source_column_max_abs"], 1e-7)

        zero_residual = first["synthetic_case"]["zero_estimate_residual_l2"]
        self.assertGreater(zero_residual, 0.0)
        for result in first["inverse"].values():
            self.assertEqual(result["top_candidate_node"], first["synthetic_case"]["true_node"])
            self.assertLess(result["measurement_residual_l2"], zero_residual)
            self.assertTrue(np.all(np.isfinite(result["estimate_m3_s"])))
            self.assertFalse(result["post_hoc_clipping"])


if __name__ == "__main__":
    unittest.main()
