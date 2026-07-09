import importlib.util
import os
import sys
import unittest
import warnings
from pathlib import Path
from types import SimpleNamespace

os.environ.setdefault("MPLCONFIGDIR", "/tmp/p4p-matplotlib-cache")
os.environ.setdefault("XDG_CACHE_HOME", "/tmp/p4p-cache")

import networkx as nx
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "inverse-model"))

from diagnostics.analyze_regional_refinement_v2 import _node56_family, _summarise  # noqa: E402
from benchmarks.create_expanded_sensor_density_visuals import parse_dataset_label, scorecard_rows  # noqa: E402
from benchmarks.run_sensor_density_full_scenario_grid import iter_cases as iter_full_grid_cases  # noqa: E402
from research_pipeline import research_analysis  # noqa: E402
from benchmarks.run_expanded_sensor_density_benchmark import BenchmarkCase, validate_reused_baseline_stages  # noqa: E402
from research_pipeline.sensor_placement import (  # noqa: E402
    FIXED_SOURCE_REFERENCE_NODE,
    choose_ambiguity_reduction,
    choose_ambiguity_family_cover,
    choose_greedy,
    choose_spread,
    node56_family_from_text,
    placement_evidence_class,
    parse_sensor_counts_for_sweep,
    sensor_placement_candidates,
)


class SensorPlacementHelperTests(unittest.TestCase):
    def test_sensor_count_parser_supports_all_current_and_clamping(self):
        counts = parse_sensor_counts_for_sweep("all,current,0,3,99", full_count=10, current_count=4)

        self.assertEqual(counts, [1, 3, 4, 10])

    def test_sensor_count_parser_skips_missing_current(self):
        counts = parse_sensor_counts_for_sweep("current,2", full_count=5, current_count=None)

        self.assertEqual(counts, [2])

    def test_node56_family_parser_filters_duplicates_target_and_unavailable_nodes(self):
        family = node56_family_from_text("43,56,43,0,17", available_nodes=[17, 43, 56])

        self.assertEqual(family, [43, 17])

    def test_placement_candidates_exclude_fixed_source_reference_node(self):
        candidates = sensor_placement_candidates(5)

        self.assertEqual(candidates, [1, 2, 3, 4])
        self.assertNotIn(FIXED_SOURCE_REFERENCE_NODE, candidates)

    def test_ambiguity_family_cover_does_not_reintroduce_node_zero(self):
        graph = nx.path_graph(6)
        candidates = sensor_placement_candidates(6)

        sensors = choose_ambiguity_family_cover(graph, candidates, count=4, node56_family=[0, 1, 2], target=5)

        self.assertEqual(len(sensors), 4)
        self.assertIn(5, sensors)
        self.assertNotIn(FIXED_SOURCE_REFERENCE_NODE, sensors)

    def test_generated_placement_helpers_exclude_node_zero(self):
        graph = nx.path_graph(6)
        candidates = sensor_placement_candidates(6)
        A_all = np.array(
            [
                [0.0, 0.0, 0.0, 0.0, 0.0, 0.0],
                [1.0, 0.2, 0.1, 0.0, 0.3, 0.4],
                [0.3, 1.0, 0.2, 0.5, 0.0, 0.1],
                [0.4, 0.1, 1.0, 0.2, 0.5, 0.0],
                [0.0, 0.4, 0.2, 1.0, 0.1, 0.3],
                [0.2, 0.0, 0.4, 0.3, 1.0, 0.1],
            ],
            dtype=float,
        )

        placements = [
            choose_greedy(A_all, candidates, count=3, mode="greedy_condition"),
            choose_greedy(A_all, candidates, count=3, mode="greedy_rank"),
            choose_spread(graph, candidates, count=3, seed=42),
            choose_ambiguity_reduction(A_all, candidates, count=3, node56_family=[1, 2], target=5),
            choose_ambiguity_family_cover(graph, candidates, count=3, node56_family=[0, 1, 2], target=5),
        ]

        for sensors in placements:
            self.assertNotIn(FIXED_SOURCE_REFERENCE_NODE, sensors)

    def test_placement_evidence_class_separates_oracle_rows(self):
        self.assertEqual(placement_evidence_class("current"), "current_reference")
        self.assertEqual(placement_evidence_class("degree"), "deployable_generated")
        self.assertEqual(placement_evidence_class("ambiguity_node56"), "diagnostic_ambiguity_targeted")
        self.assertEqual(placement_evidence_class("ambiguity_family_cover"), "diagnostic_oracle")


class PackageImportStabilizationTests(unittest.TestCase):
    def test_experiment_exports_are_real_objects(self):
        from experiments import ExperimentConfig, run_full_experiment  # noqa: E402

        self.assertIsNotNone(ExperimentConfig)
        self.assertTrue(callable(run_full_experiment))
        self.assertEqual(ExperimentConfig.__name__, "ExperimentConfig")

    def test_inverse_package_does_not_export_missing_data_loader_placeholders(self):
        spec = importlib.util.spec_from_file_location(
            "inverse_model_import_test",
            ROOT / "inverse-model" / "__init__.py",
            submodule_search_locations=[str(ROOT / "inverse-model")],
        )
        module = importlib.util.module_from_spec(spec)
        sys.modules[spec.name] = module
        try:
            self.assertIsNotNone(spec.loader)
            spec.loader.exec_module(module)
        finally:
            sys.modules.pop(spec.name, None)

        self.assertTrue(callable(module.OlsSolver))
        self.assertNotIn("DataManager", module.__all__)
        self.assertFalse(hasattr(module, "DataManager"))


class ExpandedVisualSummaryTests(unittest.TestCase):
    def test_parse_dataset_label_accepts_full_or_short_names(self):
        self.assertEqual(
            parse_dataset_label("titahi_bay_gloaming_hill_n75_sensors15"),
            ("n75_sensors15", 75, 15),
        )
        self.assertEqual(parse_dataset_label("n100_sensors20"), ("n100_sensors20", 100, 20))

    def test_scorecard_keeps_deployable_and_diagnostic_rows_separate(self):
        base = {
            "dataset": "n75_sensors15",
            "node_count": 75,
            "reference_sensor_count": 15,
            "source_run": "expanded_v1",
            "measurement_mode": "clean",
            "model": "nnls",
            "median_graph_localisation_error": 1.0,
            "top1_any_hit_rate": 0.2,
            "top3_any_hit_rate": 0.4,
            "top5_any_hit_rate": 0.5,
            "top3_all_hit_rate": 0.1,
            "mean_residual_norm": 1e-6,
            "mean_prediction_sparsity": 4.0,
            "eligible_sensor_candidate_count": 74,
            "includes_fixed_source_reference_node0": 0,
            "placement_sensor_label": "current s=15",
            "condition_number": 10.0,
        }
        rows = [
            {
                **base,
                "placement": "current",
                "sensor_count": 15,
                "placement_evidence_class": "current_reference",
                "mean_graph_localisation_error": 2.0,
            },
            {
                **base,
                "placement": "degree",
                "sensor_count": 15,
                "placement_sensor_label": "degree s=15",
                "placement_evidence_class": "deployable_generated",
                "mean_graph_localisation_error": 1.5,
            },
            {
                **base,
                "placement": "ambiguity_family_cover",
                "sensor_count": 15,
                "placement_sensor_label": "ambiguity_family_cover s=15",
                "placement_evidence_class": "diagnostic_oracle",
                "mean_graph_localisation_error": 0.2,
            },
            {
                **base,
                "placement": "current",
                "sensor_count": 15,
                "measurement_mode": "synthetic_noise",
                "placement_evidence_class": "current_reference",
                "mean_graph_localisation_error": 2.4,
            },
        ]

        scorecard = scorecard_rows(pd.DataFrame(rows))
        deployable = scorecard[scorecard["row_type"] == "best_deployable_generated"].iloc[0]
        diagnostic = scorecard[scorecard["row_type"] == "best_diagnostic_or_probe"].iloc[0]

        self.assertEqual(deployable["placement"], "degree")
        self.assertEqual(diagnostic["placement"], "ambiguity_family_cover")
        self.assertEqual(diagnostic["evidence_class"], "diagnostic_oracle")
        self.assertAlmostEqual(float(deployable["graph_error_delta_vs_current"]), -0.5)
        self.assertAlmostEqual(float(deployable["current_synthetic_noise_mean_graph_error"]), 2.4)


class ExpandedBenchmarkRunnerSafetyTests(unittest.TestCase):
    def test_force_cannot_regenerate_reused_baseline_data(self):
        case = BenchmarkCase(45, 12, (6, 8, 12, 15), 15, "titahi_bay_gloaming_hill_n45_sensors12")
        case_data = ROOT / "data" / "current" / case.existing_dataset
        args = SimpleNamespace(skip_generate=False, skip_scenario=True, force=True)

        with self.assertRaisesRegex(RuntimeError, "Refusing network generation"):
            validate_reused_baseline_stages(
                case,
                case_data,
                case_data / "network.json",
                case_data / "scenario_2leaks" / "sensitivity_A.npy",
                args,
            )

    def test_force_analysis_only_is_allowed_for_reused_baseline_data(self):
        case = BenchmarkCase(60, 12, (8, 12, 16), 16, "titahi_bay_gloaming_hill_n60_sensors12")
        case_data = ROOT / "data" / "current" / case.existing_dataset
        args = SimpleNamespace(skip_generate=True, skip_scenario=True, force=True)

        validate_reused_baseline_stages(
            case,
            case_data,
            case_data / "network.json",
            case_data / "scenario_2leaks" / "sensitivity_A.npy",
            args,
        )


class FullScenarioGridRunnerTests(unittest.TestCase):
    def test_main_grid_expands_to_one_case_per_node_sensor_pair(self):
        args = SimpleNamespace(
            phase="main",
            node_sizes=None,
            node_sensor_pairs=None,
            max_cases=None,
            use_case_seed_overrides=True,
            seed=20260606,
        )

        cases = iter_full_grid_cases(args)
        pairs = {(case.node_count, case.sensor_count) for case in cases}

        self.assertEqual(len(cases), 16)
        self.assertIn((45, 6), pairs)
        self.assertIn((150, 36), pairs)
        self.assertEqual({case.seed for case in cases if case.node_count == 150}, {20260609})

    def test_grid_can_select_explicit_node_sensor_pair(self):
        args = SimpleNamespace(
            phase="main",
            node_sizes=None,
            node_sensor_pairs="75:10",
            max_cases=None,
            use_case_seed_overrides=True,
            seed=20260606,
        )

        cases = iter_full_grid_cases(args)

        self.assertEqual([(case.node_count, case.sensor_count) for case in cases], [(75, 10)])


class NnlsRobustnessTests(unittest.TestCase):
    def test_nnls_batch_falls_back_when_active_set_hits_iteration_cap(self):
        original_nnls = research_analysis.nnls

        def failing_nnls(*_args, **_kwargs):
            raise RuntimeError("Maximum number of iterations reached.")

        research_analysis.nnls = failing_nnls
        try:
            with warnings.catch_warnings():
                warnings.simplefilter("ignore", RuntimeWarning)
                x = research_analysis.solve_nnls_batch(np.eye(2), np.array([1.0, 2.0]), maxiter=10)
        finally:
            research_analysis.nnls = original_nnls

        np.testing.assert_allclose(x, np.array([1.0, 2.0]), atol=1e-10)


class RegionalRefinementHelperTests(unittest.TestCase):
    def test_node56_family_can_use_explicit_or_correlation_source(self):
        node_ids = [0, 17, 43, 56]
        corr = np.eye(4)
        corr[3, 1] = corr[1, 3] = 0.99
        corr[3, 2] = corr[2, 3] = 0.50

        explicit = _node56_family(node_ids, corr, threshold=0.98, explicit_nodes=[43, 56, 99])
        inferred = _node56_family(node_ids, corr, threshold=0.98)

        self.assertEqual(explicit, {43})
        self.assertEqual(inferred, {17})

    def test_regional_summary_counts_node56_family_subset(self):
        per_sample = pd.DataFrame(
            [
                {
                    "sample_id": 1,
                    "comparison_group": "regional_refinement_v2",
                    "config_label": "cfg",
                    "grouping_method": "geographic",
                    "cluster_count": 8,
                    "aggregation": "mean",
                    "region_solver": "nnls",
                    "selected_top_region_count": 3,
                    "local_solver": "nnls",
                    "reporting_mode": "forced",
                    "variant_label": "cfg_variant",
                    "true_nodes": "19;5",
                    "graph_error": 1.0,
                    "node_top1_any_hit": 0,
                    "node_top3_any_hit": 1,
                    "node_top5_any_hit": 1,
                    "node_top3_all_hit": 0,
                    "reported_any_hit": 1,
                    "reported_all_hit": 0,
                    "region_top1_any_hit": 1,
                    "region_top2_any_hit": 1,
                    "region_top3_any_hit": 1,
                    "region_top3_all_hit": 0,
                    "local_candidate_node_count": 10,
                    "local_search_space_reduction": 0.8,
                    "reported_candidate_count": 2,
                    "reported_search_space_reduction": 0.96,
                    "residual_norm": 0.1,
                    "prediction_sparsity": 2,
                    "node56_forced_top1": 0,
                    "node56_reported": 0,
                    "failure_mode": "correct_region_wrong_node",
                },
                {
                    "sample_id": 2,
                    "comparison_group": "regional_refinement_v2",
                    "config_label": "cfg",
                    "grouping_method": "geographic",
                    "cluster_count": 8,
                    "aggregation": "mean",
                    "region_solver": "nnls",
                    "selected_top_region_count": 3,
                    "local_solver": "nnls",
                    "reporting_mode": "forced",
                    "variant_label": "cfg_variant",
                    "true_nodes": "8;9",
                    "graph_error": 3.0,
                    "node_top1_any_hit": 0,
                    "node_top3_any_hit": 0,
                    "node_top5_any_hit": 1,
                    "node_top3_all_hit": 0,
                    "reported_any_hit": 0,
                    "reported_all_hit": 0,
                    "region_top1_any_hit": 0,
                    "region_top2_any_hit": 1,
                    "region_top3_any_hit": 1,
                    "region_top3_all_hit": 0,
                    "local_candidate_node_count": 12,
                    "local_search_space_reduction": 0.76,
                    "reported_candidate_count": 2,
                    "reported_search_space_reduction": 0.96,
                    "residual_norm": 0.3,
                    "prediction_sparsity": 3,
                    "node56_forced_top1": 1,
                    "node56_reported": 1,
                    "failure_mode": "correct_region_wrong_node",
                },
            ]
        )

        summary = _summarise(per_sample, dataset="tiny", node56_family={19, 43})
        row = summary.iloc[0]

        self.assertEqual(int(row["num_samples"]), 2)
        self.assertAlmostEqual(float(row["mean_graph_error"]), 2.0)
        self.assertEqual(int(row["node56_family_sample_count"]), 1)
        self.assertAlmostEqual(float(row["node56_family_reported_any_hit_rate"]), 1.0)
        self.assertEqual(row["most_common_failure_mode"], "correct_region_wrong_node")


if __name__ == "__main__":
    unittest.main()
