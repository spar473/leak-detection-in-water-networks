import sys
import tempfile
import unittest
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from run_full_experiment import save_summary  # noqa: E402


class FullExperimentSummaryTests(unittest.TestCase):
    def test_summary_contains_localisation_rates_and_confidence_intervals(self):
        frame = pd.DataFrame(
            [
                {
                    "case_id": "a",
                    "method": "Ridge",
                    "true_leak_node": 1,
                    "predicted_top_node": 1,
                    "graph_distance_error": 0.0,
                    "geographic_distance_error_m": 0.0,
                    "top_1_hit": 1,
                    "top_3_hit": 1,
                    "top_5_hit": 1,
                    "exact_leak_set_hit": 1,
                    "magnitude_error": 0.0,
                    "residual_norm": 0.0,
                    "sparsity": 1,
                    "condition_number_A": 10.0,
                    "sensor_count": 2,
                },
                {
                    "case_id": "b",
                    "method": "Ridge",
                    "true_leak_node": 1,
                    "predicted_top_node": 2,
                    "graph_distance_error": 1.0,
                    "geographic_distance_error_m": 100.0,
                    "top_1_hit": 0,
                    "top_3_hit": 1,
                    "top_5_hit": 1,
                    "exact_leak_set_hit": 0,
                    "magnitude_error": 0.1,
                    "residual_norm": 0.2,
                    "sparsity": 2,
                    "condition_number_A": 10.0,
                    "sensor_count": 2,
                },
            ]
        )
        with tempfile.TemporaryDirectory() as directory:
            payload = save_summary(frame, Path(directory) / "summary.json")
        result = payload["by_method"][0]
        self.assertEqual(result["top_1_hit_rate"], 0.5)
        self.assertIn("top_1_hit_rate_ci95_low", result)
        self.assertIn("mean_graph_distance_ci95_high", result)


if __name__ == "__main__":
    unittest.main()
