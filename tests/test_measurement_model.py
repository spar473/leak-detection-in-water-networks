import sys
from pathlib import Path
import unittest

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "forward-model-refined"))

from simulation.measurement import MeasurementModel  # noqa: E402


class MeasurementModelTests(unittest.TestCase):
    def test_noise_matches_expected_seed(self):
        heads = np.array([10.0, -5.0, 2.0])
        model = MeasurementModel(sensor_nodes=[0, 2], sigma_abs=0.1, sigma_rel=0.02, sensor_noise_std=0.0)
        measured = model.measure(heads, seed=123)

        rng = np.random.RandomState(123)
        readings = heads[[0, 2]]
        sigma = 0.1 + 0.02 * np.abs(readings)
        expected = readings + rng.normal(0.0, sigma, size=readings.shape)
        self.assertTrue(np.allclose(measured, expected))

    def test_sensor_variability_is_deterministic(self):
        heads = np.array([1.0, 2.0])
        model_a = MeasurementModel(sensor_nodes=[0, 1], sigma_abs=0.0, sigma_rel=0.1, sensor_noise_std=0.2, seed=7)
        model_b = MeasurementModel(sensor_nodes=[0, 1], sigma_abs=0.0, sigma_rel=0.1, sensor_noise_std=0.2, seed=7)
        self.assertTrue(np.allclose(model_a.sensor_scales, model_b.sensor_scales))


if __name__ == "__main__":
    unittest.main()
