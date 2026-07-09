import sys
import unittest
from pathlib import Path

import networkx as nx
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "inverse-model"))

from metrics import LeakLocalizationMetrics  # noqa: E402


class EngineeringLocalisationMetricsTests(unittest.TestCase):
    def setUp(self):
        self.graph = nx.path_graph(4)
        self.coords = np.array(
            [
                [0.0, 0.0],
                [10.0, 0.0],
                [20.0, 0.0],
                [30.0, 0.0],
            ]
        )

    def metrics(self, truth, pred):
        return LeakLocalizationMetrics.engineering_metrics(
            np.asarray(truth, dtype=float),
            np.asarray(pred, dtype=float),
            graph=self.graph,
            coordinates=self.coords,
        )

    def test_exact_single_leak_prediction(self):
        metrics = self.metrics([0, 0, 1, 0], [0.1, 0.2, 5.0, 0.0])

        self.assertEqual(metrics["top_1_accuracy"], 1.0)
        self.assertEqual(metrics["mean_graph_distance"], 0.0)
        self.assertEqual(metrics["mean_geographic_error_m"], 0.0)
        self.assertEqual(metrics["within_1_hop_accuracy"], 1.0)
        self.assertEqual(metrics["average_inspection_nodes_until_hit"], 1.0)

    def test_adjacent_prediction_gets_within_hop_credit_not_top1(self):
        metrics = self.metrics([0, 0, 1, 0], [0.0, 4.0, 1.0, 0.0])

        self.assertEqual(metrics["top_1_accuracy"], 0.0)
        self.assertEqual(metrics["graph_distance_top1"], 1.0)
        self.assertEqual(metrics["within_1_hop_accuracy"], 1.0)
        self.assertEqual(metrics["within_25m_accuracy"], 1.0)

    def test_true_leak_in_top3_but_not_top1(self):
        metrics = self.metrics([0, 0, 1, 0], [9.0, 0.0, 4.0, 1.0])

        self.assertEqual(metrics["top_1_accuracy"], 0.0)
        self.assertEqual(metrics["top_3_accuracy"], 1.0)
        self.assertEqual(metrics["top_5_accuracy"], 1.0)
        self.assertEqual(metrics["average_inspection_nodes_until_hit"], 2.0)
        self.assertEqual(metrics["min_graph_distance_to_top3"], 0.0)

    def test_two_leak_best_matching_metrics(self):
        metrics = self.metrics([0, 1, 0, 1], [0.1, 9.0, 8.0, 0.0])

        self.assertEqual(metrics["top_1_accuracy"], 0.0)
        self.assertEqual(metrics["top_3_accuracy"], 0.0)
        self.assertAlmostEqual(metrics["mean_matched_graph_distance_top3"], 0.5)
        self.assertAlmostEqual(metrics["mean_matched_geographic_distance_top3_m"], 5.0)
        self.assertAlmostEqual(metrics["leak_level_recall_at_3"], 0.5)
        self.assertEqual(metrics["scenario_level_success_at_3"], 0.0)
        self.assertEqual(metrics["scenario_level_success_at_3_within_2_hops"], 1.0)

    def test_disconnected_and_missing_coordinate_cases_are_graceful(self):
        graph = nx.Graph()
        graph.add_nodes_from([0, 1, 2])
        graph.add_edge(0, 1)
        coords = np.array([[0.0, 0.0], [10.0, 0.0], [np.nan, np.nan]])

        metrics = LeakLocalizationMetrics.engineering_metrics(
            np.array([0.0, 0.0, 1.0]),
            np.array([3.0, 2.0, 0.0]),
            graph=graph,
            coordinates=coords,
        )

        self.assertTrue(np.isinf(metrics["mean_graph_distance"]))
        self.assertTrue(np.isnan(metrics["mean_geographic_error_m"]))
        self.assertEqual(metrics["within_1_hop_accuracy"], 0.0)


if __name__ == "__main__":
    unittest.main()
