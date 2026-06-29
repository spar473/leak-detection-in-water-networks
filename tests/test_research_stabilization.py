import os
import sys
import unittest
from pathlib import Path

os.environ.setdefault("MPLCONFIGDIR", "/tmp/p4p-matplotlib-cache")
os.environ.setdefault("XDG_CACHE_HOME", "/tmp/p4p-cache")

import networkx as nx
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "inverse-model"))

from analyze_regional_refinement_v2 import _node56_family, _summarise  # noqa: E402
from research_pipeline.sensor_placement import (  # noqa: E402
    FIXED_SOURCE_REFERENCE_NODE,
    choose_ambiguity_family_cover,
    node56_family_from_text,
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
