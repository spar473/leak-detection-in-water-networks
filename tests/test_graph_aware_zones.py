import sys
import unittest
from pathlib import Path

import networkx as nx
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from research_pipeline.common import NetworkData  # pyright: ignore[reportMissingImports]  # noqa: E402
from research_pipeline.graph_aware_zones import (  # pyright: ignore[reportMissingImports]  # noqa: E402
    GraphAwareZonePolicy,
    build_graph_zone_context,
    calibrate_graph_zone_policy,
    cluster_shortlist,
    evaluate_graph_zone_policy,
    graph_zone_metric_summary,
)


def synthetic_network() -> NetworkData:
    nodes = [10, 20, 30, 40]
    graph = nx.Graph()
    graph.add_edges_from([(10, 20), (20, 30), (30, 40)])
    return NetworkData(
        path=Path("synthetic.json"),
        raw={},
        nodes=nodes,
        id_to_index={node: index for index, node in enumerate(nodes)},
        edges=[(10, 20), (20, 30), (30, 40)],
        graph=graph,
        xy=np.asarray([[0.0, 0.0], [1.0, 0.0], [2.0, 0.0], [3.0, 0.0]]),
        lonlat=np.asarray([[0.0, 0.0], [1.0, 0.0], [2.0, 0.0], [3.0, 0.0]]),
    )


def synthetic_case(case_id: str = "case-1", seed: int = 11) -> tuple[pd.DataFrame, pd.DataFrame]:
    candidates = pd.DataFrame(
        [
            {
                "case_id": case_id,
                "seed": seed,
                "true_indices": "1",
                "candidate_count": 1,
                "candidate_indices": str(node),
                "ridge_rank_max": rank,
                "ridge_support_mean": support,
            }
            for node, rank, support in [(0, 1, 1.0), (1, 2, 0.9), (2, 3, 0.3), (3, 4, 0.1)]
        ]
    )
    predictions = pd.DataFrame(
        [
            {
                "case_id": case_id,
                "seed": seed,
                "noise_level": 0.01,
                "true_leak_count": 1,
                "predicted_leak_count": 1,
                "candidate_indices": "0",
                "operating_k": 3,
            }
        ]
    )
    return candidates, predictions


class GraphAwareZoneTests(unittest.TestCase):
    def setUp(self) -> None:
        sensitivity = np.asarray(
            [
                [1.0, 0.98, 0.0, 0.0],
                [0.0, 0.08, 1.0, 0.95],
            ]
        )
        self.context = build_graph_zone_context(synthetic_network(), sensitivity)

    def test_hydraulically_similar_neighbours_form_a_zone(self):
        zones = cluster_shortlist(
            [0, 1, 2],
            self.context,
            affinity_threshold=0.8,
            max_graph_hops=1,
        )
        self.assertIn((0, 1), zones)
        self.assertIn((2,), zones)

    def test_zone_can_cover_truth_when_exact_node_prediction_misses(self):
        candidates, predictions = synthetic_case()
        policy = GraphAwareZonePolicy(affinity_threshold=0.8, max_zones=1, max_graph_hops=1)
        evaluated = evaluate_graph_zone_policy(policy, candidates, predictions, self.context)

        self.assertEqual(evaluated.loc[0, "selected_zones_indices"], "0;1")
        self.assertEqual(evaluated.loc[0, "selected_zones_node_ids"], "10;20")
        self.assertEqual(evaluated.loc[0, "true_node_ids"], "20")
        self.assertEqual(int(evaluated.loc[0, "all_true_in_selected_zones"]), 1)
        self.assertEqual(int(evaluated.loc[0, "selected_node_count"]), 2)
        summary = graph_zone_metric_summary(evaluated)
        self.assertEqual(summary["zone_coverage"], 1.0)

    def test_calibration_selects_smallest_qualifying_zone_limit(self):
        candidates, predictions = synthetic_case()
        policy = GraphAwareZonePolicy(max_graph_hops=1)
        curve = calibrate_graph_zone_policy(
            policy,
            candidates,
            predictions,
            self.context,
            coverage_target=1.0,
            bootstrap_resamples=100,
            affinity_thresholds=np.asarray([0.8]),
            max_zone_options=[1, 2],
            random_state=5,
        )

        self.assertEqual(int(curve["selected"].sum()), 1)
        self.assertEqual(policy.max_zones, 1)
        self.assertAlmostEqual(policy.affinity_threshold, 0.8)


if __name__ == "__main__":
    unittest.main()
