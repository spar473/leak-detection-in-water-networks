import unittest

import numpy as np

from p4p import titahi_bay
from p4p.baseline import build_demo_network
from p4p.evaluation import (
    calibrate_top_k,
    calibrated_candidate_set,
    linearised_update,
    network_distance,
    point_estimate,
    top_k_candidates,
)
from p4p.forward import HydraulicSolver, SensitivityAnalyzer, WaterNetwork
from p4p.inverse.nonlinear import (
    bootstrap_single_leak_uncertainty,
    solve_single_leak_multistate_nonlinear,
    solve_single_leak_nonlinear,
)
from p4p.titahi_bay import (
    DEMANDS,
    LEAK_NODES,
    RECORDED_EVENT_NODE,
    SENSOR_NODES,
    run_titahi_bay,
    titahi_bay_hourly_demands,
)


class _LeastSquaresSolver:
    def solve(self, A, y):
        return np.linalg.pinv(A) @ y


class LocalisationExtensionTests(unittest.TestCase):
    def setUp(self):
        self.network = build_demo_network()
        self.solver = HydraulicSolver(self.network, tolerance=1e-8)
        self.sensors = [1, 2, 3]
        self.candidates = [1, 2, 3]
        self.true_node = 3
        self.true_magnitude = 1e-4
        self.true_leaks = np.zeros(self.network.num_nodes)
        self.true_leaks[self.true_node] = self.true_magnitude
        self.observed = self.solver.solve(self.network.demands, leaks=self.true_leaks)["heads"][self.sensors]

    def test_autodiff_matches_central_finite_difference(self):
        analyzer = SensitivityAnalyzer(self.solver, epsilon=1e-5)
        comparison = analyzer.compare_autodiff(self.network.demands, sensor_nodes=self.sensors)

        self.assertEqual(comparison["autodiff"]["derivative_method"], "implicit_autodiff")
        self.assertLess(comparison["relative_error"], 1e-5)
        self.assertTrue(np.allclose(comparison["autodiff"]["A"][:, 0], 0.0, atol=1e-12))

    def test_autodiff_supports_a_true_leak_operating_point(self):
        analyzer = SensitivityAnalyzer(self.solver, epsilon=1e-5)
        no_leak = analyzer.compute_A_autodiff(self.network.demands, sensor_nodes=self.sensors)
        oracle = analyzer.compute_A_autodiff(
            self.network.demands,
            baseline_leaks=self.true_leaks,
            sensor_nodes=self.sensors,
        )

        self.assertTrue(np.array_equal(oracle["operating_leaks"], self.true_leaks))
        self.assertGreater(np.linalg.norm(oracle["A"] - no_leak["A"]), 0.0)

    def test_autodiff_rejects_a_zero_flow_operating_point(self):
        network = WaterNetwork(
            nodes=np.array([0, 1]),
            edges=np.array([[0, 1]]),
            demands=np.zeros(2),
            params={
                "roughness": np.array([130.0]),
                "diameter": np.array([250.0]),
                "length": np.array([100.0]),
            },
        )
        analyzer = SensitivityAnalyzer(HydraulicSolver(network, tolerance=1e-8))

        with self.assertRaisesRegex(RuntimeError, "zero-flow"):
            analyzer.compute_A_autodiff(network.demands, sensor_nodes=[1])

    def test_nonlinear_solver_recovers_noiseless_node_and_magnitude(self):
        result = solve_single_leak_nonlinear(
            self.solver,
            self.observed,
            self.sensors,
            candidate_nodes=self.candidates,
            magnitude_bounds=(0.0, 3e-4),
        )

        self.assertEqual(result["node"], self.true_node)
        self.assertAlmostEqual(result["magnitude"], self.true_magnitude, delta=1e-8)
        self.assertLess(result["residual_l2"], 1e-7)
        self.assertEqual(result["assumption"], "exactly_one_unknown_leak")

    def test_multistate_nonlinear_solver_recovers_common_unknown_leak(self):
        changed_demands = self.network.demands.copy()
        changed_demands[2] += 2e-4
        changed_demands[0] = -np.sum(changed_demands[1:])
        changed_observed = self.solver.solve(changed_demands, leaks=self.true_leaks)["heads"][self.sensors]
        result = solve_single_leak_multistate_nonlinear(
            self.solver,
            np.vstack((self.observed, changed_observed)),
            self.sensors,
            np.vstack((self.network.demands, changed_demands)),
            candidate_nodes=self.candidates,
            magnitude_bounds=(0.0, 3e-4),
        )
        self.assertEqual(result["node"], self.true_node)
        self.assertAlmostEqual(result["magnitude"], self.true_magnitude, delta=1e-8)
        self.assertEqual(result["hydraulic_states"], 2)

    def test_point_set_and_network_distance_are_deterministic(self):
        scores = np.array([0.2, 0.2, 0.1])
        self.assertEqual(point_estimate(scores, self.candidates), 1)
        self.assertEqual(top_k_candidates(scores, 2, self.candidates), [1, 2])
        self.assertEqual(network_distance(self.network, 2, 3), 260.0)
        self.assertEqual(network_distance(self.network, 3, 3), 0.0)

    def test_top_k_calibration_uses_truth_rank_and_applies_to_new_scores(self):
        scores = np.array(
            [
                [0.9, 0.2, 0.1],
                [0.8, 0.9, 0.1],
                [0.9, 0.8, 0.1],
                [0.7, 0.6, 0.9],
                [0.9, 0.7, 0.8],
            ]
        )
        truth = np.array([1, 1, 2, 3, 3])
        calibration = calibrate_top_k(scores, truth, self.candidates, coverage=0.8)

        self.assertEqual(calibration["k"], 2)
        self.assertGreaterEqual(calibration["calibration_coverage"], 0.8)
        self.assertEqual(calibrated_candidate_set([0.1, 0.8, 0.9], calibration, self.candidates), [3, 2])

    def test_linearised_update_respects_its_explicit_operating_point(self):
        A = np.eye(2)
        estimate = linearised_update(
            _LeastSquaresSolver(),
            A,
            observed=np.array([1.2, 2.1]),
            operating_measurement=np.array([1.0, 2.0]),
            operating_leaks=np.array([0.5, 0.4]),
        )
        self.assertTrue(np.allclose(estimate, [0.7, 0.5]))

    def test_bootstrap_includes_measurement_and_model_error(self):
        model_errors = np.array(
            [
                [-2e-6, 0.0, 2e-6],
                [2e-6, 0.0, -2e-6],
            ]
        )
        result = bootstrap_single_leak_uncertainty(
            self.solver,
            self.observed,
            self.sensors,
            measurement_std=1e-6,
            model_error_samples=model_errors,
            n_bootstrap=12,
            confidence=0.9,
            seed=7,
            candidate_nodes=self.candidates,
            magnitude_bounds=(0.0, 3e-4),
        )

        self.assertTrue(result["includes_measurement_error"])
        self.assertTrue(result["includes_model_error"])
        self.assertFalse(result["coverage_calibrated"])
        self.assertLessEqual(result["magnitude_interval"][0], result["magnitude_interval"][1])
        self.assertIn(self.true_node, result["candidate_set"])


class TitahiBayEndToEndTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.result = run_titahi_bay(n_bootstrap=30)

    def test_full_network_and_derivatives(self):
        network = self.result["network"]
        self.assertEqual((network["nodes"], network["pipes"]), (45, 61))
        self.assertEqual(network["sensors"], 12)
        self.assertEqual(network["searched_leak_nodes"], 44)
        self.assertLess(network["baseline_residual"], 1e-8)

        errors = self.result["derivatives"]["finite_difference_relative_error"]
        self.assertGreater(errors["1e-05"], errors["1e-06"])
        self.assertGreater(errors["1e-06"], errors["1e-07"])
        self.assertLess(errors["1e-07"], 1e-6)

    def test_recorded_event_point_set_and_nonlinear_estimates(self):
        event = self.result["recorded_single_leak_event"]
        self.assertEqual(event["true_node"], RECORDED_EVENT_NODE)
        for estimate in event["point_and_set"].values():
            self.assertIn(estimate["node"], LEAK_NODES)
            self.assertGreaterEqual(estimate["distance_m"], 0.0)
            self.assertIn(RECORDED_EVENT_NODE, estimate["candidate_set"])
        nonlinear = event["point_and_set"]["nonlinear"]
        self.assertLessEqual(nonlinear["distance_m"], 500.0)
        self.assertAlmostEqual(
            nonlinear["magnitude_lps"],
            event["true_magnitude_lps"],
            delta=1e-5,
        )

    def test_true_state_oracle_is_explicit_and_reproduces_truth(self):
        event = self.result["recorded_single_leak_event"]
        oracle = np.asarray(event["oracle_estimate_lps"])
        true_index = LEAK_NODES.index(RECORDED_EVENT_NODE)
        self.assertTrue(event["oracle_uses_true_operating_point"])
        self.assertAlmostEqual(oracle[true_index], event["true_magnitude_lps"])
        self.assertEqual(np.count_nonzero(oracle), 1)

    def test_clean_sweep_isolates_nonlinearity(self):
        sweep = self.result["clean_nonlinearity_sweep"]
        self.assertEqual(sweep["conditions"], "exact demands and zero measurement noise")
        self.assertEqual(sweep["num_scenarios"], 132)

        by_magnitude = sweep["by_magnitude_lps"]
        linearisation_errors = [
            by_magnitude[magnitude]["linearisation_relative_error_median"]
            for magnitude in ("0.018", "0.070", "0.140")
        ]
        self.assertGreater(linearisation_errors[1], linearisation_errors[0])
        self.assertGreater(linearisation_errors[2], linearisation_errors[1])

        methods = sweep["overall_methods"]
        self.assertGreater(methods["nonlinear"]["point_exact"], methods["lasso"]["point_exact"])
        self.assertGreater(methods["nonlinear"]["point_exact"], methods["ridge"]["point_exact"])
        self.assertGreaterEqual(methods["nonlinear"]["point_exact"], 0.8 * sweep["num_scenarios"])
        self.assertEqual(methods["nonlinear"]["median_distance_m"], 0.0)
        self.assertGreaterEqual(methods["nonlinear"]["small_area_test"]["success_rate"], 0.95)
        self.assertLess(methods["nonlinear"]["median_magnitude_relative_error"], 1e-5)

    def test_demand_error_changes_allocation_but_preserves_dma_total(self):
        nominal = np.asarray(DEMANDS)
        perturbed = titahi_bay._perturb_demands_fixed_total(
            nominal,
            np.random.RandomState(7),
            0.10,
        )

        self.assertFalse(np.allclose(perturbed[1:], nominal[1:]))
        self.assertAlmostEqual(float(np.sum(perturbed[1:])), float(np.sum(nominal[1:])))
        self.assertAlmostEqual(float(np.sum(perturbed)), 0.0)

    def test_hourly_schedule_preserves_the_original_average_demands(self):
        multipliers, hourly_demands = titahi_bay_hourly_demands()
        self.assertEqual(multipliers.shape, (24,))
        self.assertEqual(hourly_demands.shape, (24, 45))
        self.assertTrue(np.all(multipliers > 0.0))
        self.assertAlmostEqual(float(np.mean(multipliers)), 1.0)
        self.assertTrue(np.allclose(np.mean(hourly_demands, axis=0), np.asarray(DEMANDS)))
        self.assertTrue(np.allclose(np.sum(hourly_demands, axis=1), 0.0, atol=1e-15))

    def test_individual_combined_and_comparison_snapshot_outputs(self):
        experiment = self.result["time_varying_day"]
        self.assertEqual(experiment["pattern"]["hours"], 24)
        self.assertTrue(experiment["pattern"]["original_average_demands_preserved"])
        self.assertEqual(len(experiment["snapshots"]), 24)
        self.assertEqual(experiment["event"]["candidate_type"], "node_only")

        for regime in ("clean", "with_error"):
            individual = experiment["individual_summary"][regime]
            combined = experiment["combined"][regime]
            comparison = experiment["comparison"][regime]
            self.assertEqual(individual["num_snapshots"], 24)
            self.assertEqual(combined["observation_count"], 24 * 12)
            self.assertIn(combined["point_node"], LEAK_NODES)
            self.assertEqual(comparison["individual_exact_rate"], individual["point_exact_rate"])
            self.assertEqual(comparison["combined_exact"], combined["exact_node"])

        information = experiment["information_content"]
        self.assertEqual(
            information["stacked_sensitivity_rank"],
            information["maximum_individual_sensitivity_rank"],
        )
        self.assertLess(information["max_block_proportionality_error"], 1e-7)
        self.assertFalse(information["stacking_added_linear_rank"])

    def test_held_out_set_calibration_and_model_error_regime(self):
        regime = self.result["held_out_regime"]
        self.assertTrue(np.allclose(regime["magnitudes_lps"], [0.018, 0.07, 0.14]))
        self.assertEqual(regime["demand_error_std_fraction"], 0.10)
        self.assertTrue(regime["demand_total_preserved"])
        self.assertEqual(regime["measurement_noise_distribution"], "uniform")
        self.assertEqual(regime["measurement_noise_half_width_m"], 0.025)
        self.assertEqual(regime["calibration_scenarios"], 132)
        self.assertEqual(regime["evaluation_scenarios"], 132)
        for method in regime["methods"].values():
            self.assertGreaterEqual(method["calibration_coverage"], 0.9)
            self.assertGreaterEqual(method["set_coverage"], 0.0)
            self.assertLessEqual(method["set_coverage"], 1.0)
            self.assertGreaterEqual(method["k"], 1)
            self.assertLessEqual(method["k"], len(LEAK_NODES))
            self.assertEqual(method["exact_node_test"]["successes"], method["point_exact"])
            self.assertEqual(method["small_area_test"]["radius_m"], 500.0)
            self.assertGreaterEqual(
                method["small_area_test"]["successes"],
                method["exact_node_test"]["successes"],
            )
        by_magnitude = regime["nonlinear_by_magnitude_lps"]
        self.assertEqual(set(by_magnitude), {"0.018", "0.070", "0.140"})
        for magnitude, metrics in by_magnitude.items():
            self.assertEqual(metrics["num_scenarios"], len(LEAK_NODES))
            self.assertAlmostEqual(metrics["true_magnitude_lps"], float(magnitude))
            self.assertAlmostEqual(
                metrics["point_exact_rate"],
                metrics["point_exact"] / metrics["num_scenarios"],
            )
            self.assertGreaterEqual(metrics["median_magnitude_relative_error"], 0.0)
            self.assertEqual(
                metrics["calibrated_candidate_set_size"],
                regime["methods"]["nonlinear"]["k"],
            )
            self.assertEqual(metrics["exact_node_test"]["successes"], metrics["point_exact"])
            self.assertEqual(metrics["small_area_test"]["radius_m"], 500.0)
            self.assertGreaterEqual(
                metrics["small_area_test"]["success_rate"],
                metrics["exact_node_test"]["success_rate"],
            )

    def test_nonlinear_error_ablation_keeps_sensors_fixed(self):
        ablation = self.result["nonlinear_error_ablation"]
        self.assertEqual(ablation["fixed_sensor_nodes"], list(SENSOR_NODES))
        self.assertEqual(ablation["small_area_radius_m"], 500.0)
        self.assertEqual(
            set(ablation["regimes"]),
            {"clean", "measurement_noise_only", "demand_error_only", "combined"},
        )

        expected_errors = {
            "clean": (0.0, 0.0),
            "measurement_noise_only": (0.0, 0.025),
            "demand_error_only": (0.10, 0.0),
            "combined": (0.10, 0.025),
        }
        for regime_name, (demand_error, measurement_half_width) in expected_errors.items():
            regime = ablation["regimes"][regime_name]
            self.assertEqual(regime["demand_error_std_fraction"], demand_error)
            self.assertTrue(regime["demand_total_preserved"])
            self.assertEqual(regime["measurement_noise_distribution"], "uniform")
            self.assertEqual(regime["measurement_noise_half_width_m"], measurement_half_width)
            self.assertEqual(regime["overall"]["num_scenarios"], 3 * len(LEAK_NODES))
            self.assertEqual(set(regime["by_magnitude_lps"]), {"0.018", "0.070", "0.140"})
            for metrics in regime["by_magnitude_lps"].values():
                self.assertEqual(metrics["num_scenarios"], len(LEAK_NODES))
                self.assertGreaterEqual(
                    metrics["small_area_test"]["successes"],
                    metrics["exact_node_test"]["successes"],
                )

        combined = ablation["regimes"]["combined"]["overall"]
        held_out = self.result["held_out_regime"]["methods"]["nonlinear"]
        self.assertEqual(combined["exact_node_test"], held_out["exact_node_test"])
        self.assertEqual(combined["small_area_test"], held_out["small_area_test"])

    def test_bootstrap_uncertainty_contains_recorded_event(self):
        uncertainty = self.result["uncertainty"]
        lower, upper = uncertainty["magnitude_interval_lps"]
        self.assertLessEqual(lower, 0.08)
        self.assertGreaterEqual(upper, 0.08)
        self.assertIn(RECORDED_EVENT_NODE, uncertainty["bootstrap_candidate_set"])
        self.assertTrue(uncertainty["includes_measurement_error"])
        self.assertTrue(uncertainty["includes_model_error"])
        self.assertFalse(uncertainty["coverage_calibrated"])


if __name__ == "__main__":
    unittest.main()
