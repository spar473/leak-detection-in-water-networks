import json
import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "inverse-model"))

from validate_regional_refinement import (  # noqa: E402
    add_case_status_columns,
    load_measurements_for_mode,
    resolve_requested_methods,
    split_case_tables,
    summarise_validation_rows,
)


class RegionalRefinementValidationTests(unittest.TestCase):
    def _rows(self) -> pd.DataFrame:
        base = {
            "dataset": "tiny",
            "model": "nnls",
            "measurement_mode": "clean",
            "refinement_method": "topk",
            "top_k": 3,
            "direct_geographic_error_m": 10.0,
            "refined_geographic_error_m": 8.0,
            "delta_geographic_error_m": -2.0,
            "direct_within_1_hop": 0,
            "refined_within_1_hop": 0,
            "direct_within_2_hop": 0,
            "refined_within_2_hop": 1,
            "direct_within_3_hop": 1,
            "refined_within_3_hop": 1,
            "direct_top3": 0,
            "refined_top3": 1,
            "direct_top5": 0,
            "refined_top5": 1,
            "direct_inspection_count": 4,
            "refined_inspection_count": 2,
            "direct_residual_norm": 0.5,
            "refined_residual_norm": 0.4,
        }
        return pd.DataFrame(
            [
                {**base, "sample_id": 0, "direct_graph_error": 3.0, "refined_graph_error": 2.0},
                {**base, "sample_id": 1, "direct_graph_error": 2.0, "refined_graph_error": 2.0},
                {**base, "sample_id": 2, "direct_graph_error": 1.0, "refined_graph_error": 3.0},
                {**base, "sample_id": 3, "direct_graph_error": 4.0, "refined_graph_error": 3.5},
            ]
        )

    def test_summary_computes_status_percentages(self):
        summary = summarise_validation_rows(self._rows())
        row = summary.iloc[0]

        self.assertEqual(int(row["samples"]), 4)
        self.assertAlmostEqual(float(row["percent_improved"]), 50.0)
        self.assertAlmostEqual(float(row["percent_unchanged"]), 25.0)
        self.assertAlmostEqual(float(row["percent_worsened"]), 25.0)

    def test_delta_graph_error_is_refined_minus_direct(self):
        rows = add_case_status_columns(self._rows())

        self.assertEqual(rows.loc[0, "delta_graph_error"], -1.0)
        self.assertEqual(rows.loc[1, "delta_graph_error"], 0.0)
        self.assertEqual(rows.loc[2, "delta_graph_error"], 2.0)

    def test_ranking_outputs_do_not_hide_worsened_cases(self):
        tables = split_case_tables(self._rows())

        self.assertEqual(len(tables["worsened"]), 1)
        self.assertEqual(int(tables["worsened"].iloc[0]["sample_id"]), 2)
        self.assertEqual(int(tables["worst_degradations"].iloc[0]["sample_id"]), 2)

    def test_missing_optional_method_is_skipped_with_clear_status(self):
        methods, skipped = resolve_requested_methods(["topk", "not_a_method"])

        self.assertEqual(methods, ["topk"])
        self.assertEqual(skipped[0]["status"], "skipped")
        self.assertIn("Unsupported refinement method", skipped[0]["reason"])

    def test_measurement_mode_is_preserved_by_loader(self):
        with tempfile.TemporaryDirectory() as tmp:
            scenario = Path(tmp)
            A = np.eye(2)
            df = pd.DataFrame(
                {
                    "leak_0": [1.0],
                    "leak_1": [0.0],
                    "head_0": [1.0],
                    "head_1": [0.0],
                    "head_noisy_0": [1.5],
                    "head_noisy_1": [0.25],
                }
            )
            df.to_csv(scenario / "test.csv", index=False)
            metadata = {"sensor_nodes": [0, 1]}
            (scenario / "metadata.json").write_text(json.dumps(metadata), encoding="utf-8")

            clean = load_measurements_for_mode(scenario / "test.csv", A, metadata, "clean")
            noisy = load_measurements_for_mode(scenario / "test.csv", A, metadata, "scenario_noisy")

        self.assertEqual(clean["measurement_mode"], "clean")
        self.assertEqual(noisy["measurement_mode"], "scenario_noisy")
        np.testing.assert_allclose(clean["y"], np.array([[1.0, 0.0]]))
        np.testing.assert_allclose(noisy["y"], np.array([[1.5, 0.25]]))


if __name__ == "__main__":
    unittest.main()
