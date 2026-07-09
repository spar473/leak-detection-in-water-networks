import csv
import unittest
from pathlib import Path

import pandas as pd


ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / "results" / "current"


def _columns(path: Path) -> set[str]:
    with path.open(newline="", encoding="utf-8") as handle:
        return set(next(csv.reader(handle), []))


class NextPhaseResearchOutputTests(unittest.TestCase):
    def test_final_benchmark_scorecard_schema_and_roles(self):
        path = RESULTS / "final_benchmark_scorecard.csv"
        if not path.exists():
            self.skipTest("final_benchmark_scorecard.csv has not been generated")

        required = {
            "dataset",
            "dataset_role",
            "baseline_family",
            "model",
            "method_family",
            "measurement_mode",
            "evidence_class",
            "sensor_count",
            "node_count",
            "sample_count",
            "mean_graph_error",
            "median_graph_error",
            "top1_hit_rate",
            "top3_any_hit",
            "top5_any_hit",
            "mean_residual_norm",
            "candidate_count_mean",
            "ambiguity_threshold",
            "source_file",
        }
        self.assertFalse(required - _columns(path))

        df = pd.read_csv(path)
        self.assertFalse(df["measurement_mode"].isna().any())
        self.assertFalse(df["evidence_class"].isna().any())

        n45 = df[df["dataset"] == "n45_sensors12"]
        self.assertIn("fixed-baseline", set(n45["dataset_role"]))
        self.assertIn("grid", set(n45["dataset_role"]))

        counts = pd.to_numeric(df["candidate_count_mean"], errors="coerce").dropna()
        self.assertTrue((counts >= 0).all())

    def test_regional_refinement_validation_schema(self):
        path = RESULTS / "regional_refinement_validation.csv"
        if not path.exists():
            self.skipTest("regional_refinement_validation.csv has not been generated")

        required = {
            "dataset",
            "node_count",
            "sensor_count",
            "measurement_mode",
            "direct_model",
            "regional_model",
            "sample_count",
            "mean_graph_error_direct",
            "mean_graph_error_regional",
            "top3_any_hit_direct",
            "top3_any_hit_regional",
            "mean_candidate_count_regional",
            "true_node_retained_rate",
            "source_file",
        }
        self.assertFalse(required - _columns(path))

        df = pd.read_csv(path)
        self.assertEqual(set(df["measurement_mode"]), {"scenario_noisy"})
        self.assertTrue({"n45_sensors8", "n45_sensors12", "n60_sensors12"}.issubset(set(df["dataset"])))
        self.assertTrue((pd.to_numeric(df["mean_candidate_count_regional"], errors="coerce") >= 0).all())

    def test_ambiguity_threshold_sweep_schema_and_counts(self):
        path = RESULTS / "ambiguity_threshold_sweep.csv"
        if not path.exists():
            self.skipTest("ambiguity_threshold_sweep.csv has not been generated")

        required = {
            "dataset",
            "model",
            "measurement_mode",
            "threshold",
            "sample_count",
            "coverage_rate",
            "any_hit_rate",
            "all_hit_rate",
            "mean_candidate_count",
            "median_candidate_count",
            "p90_candidate_count",
            "mean_graph_error_of_top_candidate",
            "within_2_hop_of_top_candidate",
        }
        self.assertFalse(required - _columns(path))

        df = pd.read_csv(path)
        self.assertEqual(set(df["threshold"].round(3)), {0.95, 0.98, 0.995, 0.999})
        for column in ["mean_candidate_count", "median_candidate_count", "p90_candidate_count"]:
            self.assertTrue((pd.to_numeric(df[column], errors="coerce") >= 0).all())

    def test_sensor_placement_fairness_audit_evidence_classes(self):
        path = RESULTS / "sensor_placement_fairness_audit.csv"
        if not path.exists():
            self.skipTest("sensor_placement_fairness_audit.csv has not been generated")

        required = {
            "dataset",
            "node_count",
            "sensor_count",
            "measurement_mode",
            "model",
            "placement",
            "evidence_class",
            "includes_node0_sensor",
            "uses_clean_measurements",
            "uses_scenario_noisy_measurements",
            "uses_legacy_synthetic_noise",
            "invalid_if_compared_without_measurement_mode",
            "invalid_if_compared_without_evidence_class",
        }
        self.assertFalse(required - _columns(path))

        df = pd.read_csv(path)
        allowed = {
            "current_reference",
            "deployable_generated",
            "diagnostic_ambiguity_targeted",
            "diagnostic_oracle",
            "legacy_unclear",
        }
        self.assertTrue(set(df["evidence_class"]).issubset(allowed))
        self.assertFalse(df["measurement_mode"].isna().any())

    def test_controlled_regional_validation_confidence_schema(self):
        path = RESULTS / "controlled_regional_refinement_validation.csv"
        if not path.exists():
            self.skipTest("controlled_regional_refinement_validation.csv has not been generated")

        required = {
            "dataset",
            "measurement_mode",
            "model",
            "refinement_method",
            "top_k",
            "sample_count",
            "mean_delta_graph_error",
            "mean_delta_graph_error_ci_low",
            "mean_delta_graph_error_ci_high",
            "mean_delta_inspection_count",
            "source_file",
        }
        self.assertFalse(required - _columns(path))

        df = pd.read_csv(path)
        self.assertEqual(set(df["measurement_mode"]), {"scenario_noisy"})
        self.assertTrue({"n45_sensors8", "n45_sensors12", "n60_sensors12"}.issubset(set(df["dataset"])))
        self.assertTrue((pd.to_numeric(df["sample_count"], errors="coerce") > 0).all())
        self.assertTrue((df["mean_delta_graph_error_ci_low"] <= df["mean_delta_graph_error"]).all())
        self.assertTrue((df["mean_delta_graph_error"] <= df["mean_delta_graph_error_ci_high"]).all())

    def test_validation_confidence_intervals_are_ordered(self):
        path = RESULTS / "validation_confidence_intervals.csv"
        if not path.exists():
            self.skipTest("validation_confidence_intervals.csv has not been generated")

        required = {
            "evidence_table",
            "dataset",
            "dataset_role",
            "model",
            "measurement_mode",
            "metric",
            "estimate",
            "ci_low",
            "ci_high",
            "sample_count",
            "method",
            "source_file",
        }
        self.assertFalse(required - _columns(path))

        df = pd.read_csv(path)
        self.assertTrue((pd.to_numeric(df["sample_count"], errors="coerce") > 0).all())
        self.assertTrue((df["ci_low"] <= df["estimate"]).all())
        self.assertTrue((df["estimate"] <= df["ci_high"]).all())

    def test_ambiguity_threshold_policy_keeps_no_global_default(self):
        path = RESULTS / "ambiguity_threshold_policy.csv"
        if not path.exists():
            self.skipTest("ambiguity_threshold_policy.csv has not been generated")

        required = {
            "policy_name",
            "coverage_floor",
            "candidate_count_cap",
            "dataset",
            "model",
            "selected_threshold",
            "coverage_rate",
            "mean_candidate_count",
            "status",
            "notes",
        }
        self.assertFalse(required - _columns(path))

        df = pd.read_csv(path)
        global_rows = df[df["dataset"] == "all_fixed"]
        self.assertFalse(global_rows.empty)
        self.assertTrue(set(global_rows["status"]).issubset({"no_global_policy", "global_policy_available"}))
        self.assertIn("no_global_policy", set(global_rows["status"]))


if __name__ == "__main__":
    unittest.main()
