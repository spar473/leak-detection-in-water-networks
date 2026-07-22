import importlib.util
from pathlib import Path
import sys
import tempfile
import unittest

import numpy as np
import pandas as pd


ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "build_methodology_deep_dive.py"


def load_module():
    spec = importlib.util.spec_from_file_location("build_methodology_deep_dive_test", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


class MethodologyDeepDiveTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.module = load_module()

    def test_parse_dataset_label(self):
        label, nodes, sensors = self.module.parse_dataset_label("titahi_bay_gloaming_hill_n150_sensors36")

        self.assertEqual(label, "n150_sensors36")
        self.assertEqual(nodes, 150)
        self.assertEqual(sensors, 36)

    def test_score_mass_candidate_set_reaches_threshold(self):
        scores = np.array([0.6, 0.3, 0.1])

        selected = self.module.candidate_set_for_rule(scores, "score_mass", 0.8)

        self.assertEqual(selected, {0, 1})

    def test_ambiguity_candidate_set_expands_by_correlation(self):
        scores = np.array([0.9, 0.1, 0.05])
        corr = np.array(
            [
                [1.0, 0.99, 0.2],
                [0.99, 1.0, 0.1],
                [0.2, 0.1, 1.0],
            ]
        )

        selected = self.module.candidate_set_for_rule(scores, "ambiguity_family", 1, corr)

        self.assertEqual(selected, {0, 1})

    def test_coverage_rows_have_expected_schema(self):
        x_true = np.array([[1.0, 0.0, 0.0], [0.0, 0.0, 1.0]])
        x_pred = np.array([[0.8, 0.1, 0.0], [0.2, 0.1, 0.9]])
        corr = np.eye(3)

        rows = self.module.coverage_rows_for_predictions(
            x_true,
            x_pred,
            corr,
            dataset="n3_sensors2",
            model="nnls",
            measurement_mode="clean",
            node_count=3,
            sensor_count=2,
        )

        first = rows[0]
        self.assertIn("coverage_rate", first)
        self.assertIn("mean_candidate_count", first)
        self.assertIn("p90_candidate_count", first)
        self.assertEqual(first["dataset_role"], "grid")

    def test_l1_path_helper_returns_one_prediction_per_lambda(self):
        A = np.array([[1.0, 0.0], [0.0, 1.0], [1.0, 1.0]])
        y = np.array([[1.0, 0.5, 1.5], [0.2, 0.9, 1.1]])
        lambdas = np.array([1e-3, 1e-2, 1e-1])

        predictions = self.module.solve_l1_path_by_lambda(A, y, lambdas, "lasso", max_iter=1000)

        self.assertEqual(len(predictions), len(lambdas))
        self.assertEqual(predictions[0].shape, (2, 2))
        self.assertTrue(np.all(predictions[0] >= -1e-12))

    def test_robustness_completion_respects_per_dataset_repeat_plans(self):
        rows = []
        for dataset, planned in (("n45_sensors12", 2), ("n75_sensors15", 1)):
            for repeat in range(planned):
                for noise in self.module.ROBUSTNESS_NOISE_LEVELS:
                    for demand in self.module.ROBUSTNESS_DEMAND_LEVELS:
                        for model in self.module.ROBUSTNESS_MODELS:
                            rows.append(
                                {
                                    "dataset": dataset,
                                    "repeat": repeat,
                                    "planned_repeats": planned,
                                    "noise_level": noise,
                                    "demand_perturbation_level": demand,
                                    "model": model,
                                }
                            )

        completion = self.module.robustness_completion_by_dataset(pd.DataFrame(rows))

        self.assertTrue(completion["n45_sensors12"]["complete"])
        self.assertTrue(completion["n75_sensors15"]["complete"])
        self.assertEqual(completion["n45_sensors12"]["executed_repeats"], 2)
        self.assertEqual(completion["n75_sensors15"]["executed_repeats"], 1)

    def test_robustness_aggregation_keeps_repeat_interval_metadata(self):
        rows = []
        for repeat, graph_error in ((0, 1.0), (1, 3.0)):
            row = {
                "dataset": "n45_sensors12",
                "dataset_role": "grid_representative",
                "node_count": 45,
                "sensor_count": 12,
                "model": "nnls",
                "measurement_mode": "scenario_noisy",
                "noise_level": 0.01,
                "demand_perturbation_level": 0.0,
                "repeat": repeat,
                "planned_repeats": 2,
                "solver_status": "ok",
                "noise_distribution": "gaussian_zero_mean",
                "noise_scale_basis": "per_scenario_std_of_clean_linear_measurements",
                "demand_perturbation_implementation": "leak_magnitude_proxy",
                "model_mismatch_scope": "reduced_linear_stress_test",
            }
            row.update({metric: graph_error for metric in self.module.ROBUSTNESS_METRICS})
            rows.append(row)

        summary = self.module.aggregate_robustness(pd.DataFrame(rows))

        self.assertEqual(int(summary.iloc[0]["repeat_count"]), 2)
        self.assertEqual(float(summary.iloc[0]["mean_graph_distance"]), 2.0)
        self.assertLess(float(summary.iloc[0]["mean_graph_distance_q05"]), 2.0)
        self.assertGreater(float(summary.iloc[0]["mean_graph_distance_q95"]), 2.0)

    def test_uncertainty_operating_point_uses_smallest_feasible_candidate_set(self):
        frame = pd.DataFrame(
            [
                {
                    "dataset": "n45_sensors12",
                    "dataset_role": "grid",
                    "node_count": 45,
                    "sensor_count": 12,
                    "model": "nnls",
                    "measurement_mode": "scenario_noisy",
                    "solver_status": "ok",
                    "candidate_rule": "topk",
                    "candidate_rule_value": 3,
                    "coverage_rate": 0.92,
                    "mean_candidate_count": 3.0,
                    "p90_candidate_count": 3.0,
                    "sample_count": 25,
                },
                {
                    "dataset": "n45_sensors12",
                    "dataset_role": "grid",
                    "node_count": 45,
                    "sensor_count": 12,
                    "model": "nnls",
                    "measurement_mode": "scenario_noisy",
                    "solver_status": "ok",
                    "candidate_rule": "score_mass",
                    "candidate_rule_value": 0.95,
                    "coverage_rate": 0.94,
                    "mean_candidate_count": 5.0,
                    "p90_candidate_count": 7.0,
                    "sample_count": 25,
                },
            ]
        )
        with tempfile.TemporaryDirectory() as folder:
            result = self.module.build_uncertainty_operating_points(frame, Path(folder))

        selected = result[result["target_coverage"] == 0.90].iloc[0]
        self.assertTrue(bool(selected["target_achieved"]))
        self.assertEqual(selected["candidate_rule"], "topk")
        self.assertEqual(float(selected["mean_candidate_count"]), 3.0)

    def test_hydraulic_continuation_recovers_from_large_direct_step(self):
        class StepLimitedSolver:
            def solve(self, demands, leaks, initial_heads):
                target = float(np.sum(leaks))
                current = float(initial_heads[0])
                converged = target - current <= 0.3 + 1e-12
                return {
                    "converged": converged,
                    "heads": np.full(2, target),
                    "residual": 0.0 if converged else 1.0,
                    "iterations": 1,
                    "message": "ok" if converged else "step too large",
                }

        result, steps = self.module.solve_with_leak_continuation(
            StepLimitedSolver(),
            np.zeros(2),
            np.array([1.0, 0.0]),
            np.zeros(2),
            step_options=(1, 2, 4),
        )

        self.assertTrue(result["converged"])
        self.assertEqual(steps, 4)


if __name__ == "__main__":
    unittest.main()
