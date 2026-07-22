import csv
import json
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / "results" / "current"


def _csv_columns(path: Path) -> set[str]:
    with path.open(newline="", encoding="utf-8") as handle:
        reader = csv.reader(handle)
        return set(next(reader, []))


def _json_object(path: Path) -> dict:
    with path.open(encoding="utf-8") as handle:
        data = json.load(handle)
    if not isinstance(data, dict):
        raise AssertionError(f"{path} must contain a JSON object")
    return data


class ResultSchemaTests(unittest.TestCase):
    def test_baseline_manifest_parses_if_present(self):
        manifest = RESULTS / "baseline_manifest.json"
        if not manifest.exists():
            self.skipTest("baseline_manifest.json is optional and is not present")

        data = _json_object(manifest)
        required = {
            "baseline_date",
            "created_at",
            "datasets",
            "results",
            "known_assumptions",
            "known_limitations",
            "test_command",
        }

        self.assertFalse(required - set(data), f"Missing keys in {manifest}: {sorted(required - set(data))}")

    def test_analysis_config_json_files_parse_if_present(self):
        configs = sorted(RESULTS.glob("**/analysis_config.json"))
        if not configs:
            self.skipTest("No analysis_config.json files are present")

        for config in configs:
            with self.subTest(path=str(config)):
                data = _json_object(config)
                self.assertTrue(data, f"{config} must not be empty")

    def test_selected_current_csvs_have_required_columns_if_present(self):
        checks: list[tuple[str, set[str]]] = [
            (
                "engineering_metric_visual_summary/engineering_metric_bundle.csv",
                {
                    "dataset",
                    "method",
                    "mean_graph_distance",
                    "median_graph_distance",
                    "mean_geographic_error_m",
                    "within_1_hop_accuracy",
                    "within_2_hop_accuracy",
                    "within_3_hop_accuracy",
                    "top_3_accuracy",
                    "top_5_accuracy",
                    "mean_residual_norm",
                },
            ),
            (
                "sensor_density_full_scenario_grid_v1/scenario_grid_manifest.csv",
                {"dataset", "node_count", "sensor_count", "case_seed", "data_dir", "results_dir"},
            ),
            (
                "sensor_density_full_scenario_grid_v1_visual_summary/scenario_grid_metric_bundle.csv",
                {
                    "dataset",
                    "model",
                    "measurement_mode",
                    "placement",
                    "placement_evidence_class",
                    "mean_graph_localisation_error",
                    "median_graph_localisation_error",
                    "top3_any_hit_rate",
                    "top5_any_hit_rate",
                },
            ),
            (
                "sensor_density_full_scenario_grid_v1_engineering_metric_visual_summary/grid_engineering_metric_bundle.csv",
                {
                    "dataset",
                    "model",
                    "measurement_mode",
                    "placement",
                    "placement_evidence_class",
                    "mean_graph_distance",
                    "median_graph_distance",
                    "top_3_any_hit_rate",
                    "top_5_any_hit_rate",
                },
            ),
            (
                "robustness/*/robustness_summary.csv",
                {
                    "dataset",
                    "model",
                    "measurement_mode",
                    "noise_level",
                    "demand_perturbation_level",
                    "mean_graph_error",
                    "median_graph_error",
                    "within_1_hop_accuracy",
                    "within_2_hop_accuracy",
                    "within_3_hop_accuracy",
                    "top_3_accuracy",
                    "top_5_accuracy",
                    "mean_geographic_error_m",
                    "residual_norm",
                },
            ),
            (
                "regional_refinement_validation/*/regional_refinement_summary.csv",
                {
                    "dataset",
                    "model",
                    "measurement_mode",
                    "refinement_method",
                    "top_k",
                    "samples",
                    "mean_direct_graph_error",
                    "mean_refined_graph_error",
                    "mean_delta_graph_error",
                    "percent_improved",
                    "percent_worsened",
                },
            ),
            (
                "methodology_deep_dive_20260710/noise_robustness_summary.csv",
                {
                    "dataset",
                    "dataset_role",
                    "model",
                    "measurement_mode",
                    "noise_level",
                    "demand_perturbation_level",
                    "planned_repeats",
                    "executed_repeats",
                    "repeat_count",
                    "mean_graph_distance",
                    "mean_graph_distance_q05",
                    "mean_graph_distance_q95",
                    "noise_distribution",
                    "demand_perturbation_implementation",
                },
            ),
            (
                "methodology_deep_dive_20260710/uncertainty_calibrated_operating_points.csv",
                {
                    "dataset",
                    "dataset_role",
                    "model",
                    "measurement_mode",
                    "target_coverage",
                    "target_achieved",
                    "coverage_rate",
                    "coverage_shortfall",
                    "mean_candidate_count",
                    "p90_candidate_count",
                    "calibration_evidence_class",
                },
            ),
            (
                "methodology_deep_dive_20260710/local_linearity_summary.csv",
                {
                    "dataset",
                    "dataset_role",
                    "model",
                    "leak_multiplier",
                    "sample_count",
                    "attempted_sample_count",
                    "failed_sample_count",
                    "hydraulic_success_rate",
                    "mean_relative_residual_mismatch",
                    "top1_change_rate",
                },
            ),
        ]

        checked = 0
        for pattern, required in checks:
            matches = sorted(RESULTS.glob(pattern))
            for path in matches:
                checked += 1
                with self.subTest(path=str(path)):
                    columns = _csv_columns(path)
                    missing = required - columns
                    self.assertFalse(missing, f"Missing columns in {path}: {sorted(missing)}")

        if checked == 0:
            self.skipTest("No selected current CSV outputs are present")

    def test_known_labelled_tables_keep_dataset_mode_and_evidence_labels(self):
        checks: list[tuple[str, set[str], set[str]]] = [
            (
                "sensor_density_full_scenario_grid_v1_visual_summary/scenario_grid_metric_bundle.csv",
                {"dataset", "model", "measurement_mode"},
                {"evidence_class", "placement_evidence_class"},
            ),
            (
                "sensor_density_full_scenario_grid_v1_engineering_metric_visual_summary/grid_engineering_metric_bundle.csv",
                {"dataset", "model", "measurement_mode"},
                {"evidence_class", "placement_evidence_class"},
            ),
            (
                "stabilized_sensor_placement_visual_summary/visual_metric_bundle.csv",
                {"dataset", "model", "measurement_mode"},
                {"evidence_class", "placement_evidence_class"},
            ),
            (
                "stabilized_sensor_placement_visual_summary/deployable_diagnostic_scorecard.csv",
                {"dataset", "evidence_class"},
                {"evidence_class"},
            ),
            (
                "fair_sensor_placement_benchmark/deployable_ranking.csv",
                {"dataset", "model", "measurement_mode", "evidence_class"},
                {"evidence_class"},
            ),
        ]

        checked = 0
        for pattern, required, evidence_aliases in checks:
            matches = sorted(RESULTS.glob(pattern))
            for path in matches:
                checked += 1
                with self.subTest(path=str(path)):
                    columns = _csv_columns(path)
                    missing = required - columns
                    self.assertFalse(missing, f"Missing required label columns in {path}: {sorted(missing)}")
                    self.assertTrue(
                        evidence_aliases & columns,
                        f"{path} must include one of {sorted(evidence_aliases)}",
                    )

        if checked == 0:
            self.skipTest("No labelled current result tables are present")


if __name__ == "__main__":
    unittest.main()
