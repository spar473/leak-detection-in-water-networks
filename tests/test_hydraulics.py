import sys
from pathlib import Path
import unittest

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "forward-model-refined"))

from core.hydraulics import HeadLossModel  # noqa: E402


class HeadLossModelTests(unittest.TestCase):
    def test_resistance_increases_with_pipe_length(self):
        short = HeadLossModel.compute_resistance_coefficient(130.0, 250.0, 100.0)
        long = HeadLossModel.compute_resistance_coefficient(130.0, 250.0, 200.0)

        self.assertGreater(long, short)

    def test_resistance_increases_when_diameter_decreases(self):
        wide = HeadLossModel.compute_resistance_coefficient(130.0, 300.0, 100.0)
        narrow = HeadLossModel.compute_resistance_coefficient(130.0, 150.0, 100.0)

        self.assertGreater(narrow, wide)

    def test_resistance_decreases_when_roughness_increases(self):
        rougher_pipe = HeadLossModel.compute_resistance_coefficient(110.0, 250.0, 100.0)
        smoother_pipe = HeadLossModel.compute_resistance_coefficient(150.0, 250.0, 100.0)

        self.assertLess(smoother_pipe, rougher_pipe)

    def test_head_loss_is_zero_for_zero_flow(self):
        r = HeadLossModel.compute_resistance_coefficient(130.0, 250.0, 100.0)

        self.assertAlmostEqual(float(HeadLossModel.head_loss(0.0, r)), 0.0, delta=1e-12)

    def test_head_loss_changes_sign_with_flow_direction(self):
        r = HeadLossModel.compute_resistance_coefficient(130.0, 250.0, 100.0)
        q = 0.01

        self.assertGreater(HeadLossModel.head_loss(q, r), 0.0)
        self.assertLess(HeadLossModel.head_loss(-q, r), 0.0)
        self.assertAlmostEqual(
            float(HeadLossModel.head_loss(q, r)),
            -float(HeadLossModel.head_loss(-q, r)),
            delta=1e-12,
        )

    def test_head_loss_magnitude_increases_with_flow_magnitude(self):
        r = HeadLossModel.compute_resistance_coefficient(130.0, 250.0, 100.0)
        flows = np.array([0.0, 0.002, 0.005, 0.01])
        magnitudes = np.abs(HeadLossModel.head_loss(flows, r))

        self.assertTrue(np.all(np.diff(magnitudes) > 0.0))

    def test_head_loss_derivative_is_finite_for_positive_flow(self):
        r = HeadLossModel.compute_resistance_coefficient(130.0, 250.0, 100.0)
        derivative = HeadLossModel.head_loss_derivative(0.01, r)

        self.assertTrue(np.isfinite(derivative))
        self.assertGreater(derivative, 0.0)


if __name__ == "__main__":
    unittest.main()
