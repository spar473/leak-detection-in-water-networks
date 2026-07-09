import sys
from pathlib import Path
import unittest

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "forward-model-refined"))

from core.sensitivity import (  # noqa: E402
    build_sensitivity_cache_metadata,
    validate_sensitivity_cache_metadata,
)


class SensitivityCacheMetadataTests(unittest.TestCase):
    def setUp(self):
        self.demands = np.array([-0.003, 0.001, 0.002], dtype=float)
        self.metadata = build_sensitivity_cache_metadata(
            network_hash="network-a",
            sensor_nodes=[1, 2],
            epsilon=1e-5,
            demands=self.demands,
            source_node=0,
            num_nodes=3,
            num_sensors=2,
            matrix_shape=(2, 3),
            created_at="2026-07-02T00:00:00Z",
            code_version="test",
        )

    def assert_invalid_for(self, **kwargs):
        valid, errors = validate_sensitivity_cache_metadata(self.metadata, **kwargs)
        self.assertFalse(valid)
        self.assertTrue(errors)
        return errors

    def test_matching_metadata_validates(self):
        valid, errors = validate_sensitivity_cache_metadata(
            self.metadata,
            expected_network_hash="network-a",
            expected_sensor_nodes=[1, 2],
            expected_epsilon=1e-5,
            expected_demands=self.demands,
            expected_source_node=0,
            expected_num_nodes=3,
            expected_num_sensors=2,
            expected_matrix_shape=(2, 3),
        )

        self.assertTrue(valid)
        self.assertEqual(errors, [])

    def test_different_epsilon_invalidates_cache(self):
        errors = self.assert_invalid_for(expected_epsilon=1e-4)

        self.assertIn("epsilon mismatch", errors)

    def test_different_sensor_nodes_invalidates_cache(self):
        errors = self.assert_invalid_for(expected_sensor_nodes=[2, 1])

        self.assertIn("sensor_nodes mismatch", errors)

    def test_different_demand_vector_invalidates_cache(self):
        changed_demands = np.array([-0.004, 0.001, 0.003], dtype=float)

        errors = self.assert_invalid_for(expected_demands=changed_demands)

        self.assertIn("demand_vector_hash mismatch", errors)

    def test_wrong_matrix_shape_invalidates_cache(self):
        errors = self.assert_invalid_for(expected_matrix_shape=(3, 3))

        self.assertIn("matrix_shape mismatch", errors)


if __name__ == "__main__":
    unittest.main()
