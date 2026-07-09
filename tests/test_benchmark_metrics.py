import sys
import unittest
from pathlib import Path

import networkx as nx
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from research_pipeline.benchmark import evaluate_localisation, mean_confidence_interval  # noqa: E402
from research_pipeline.benchmark_realism import (  # noqa: E402
    perturb_demands,
    perturb_positive_parameters,
    simulate_sensor_observation,
)
from research_pipeline.common import NetworkData, simulate_leaks  # noqa: E402


class BenchmarkMetricTests(unittest.TestCase):
    def make_network(self) -> NetworkData:
        graph = nx.path_graph(4)
        xy = np.column_stack([np.arange(4, dtype=float), np.zeros(4)])
        lonlat = np.column_stack([174.0 + np.arange(4) * 0.001, np.full(4, -41.0)])
        return NetworkData(
            path=Path("test.json"),
            raw={},
            nodes=[0, 1, 2, 3],
            id_to_index={i: i for i in range(4)},
            edges=[(0, 1), (1, 2), (2, 3)],
            graph=graph,
            xy=xy,
            lonlat=lonlat,
        )

    def test_multi_leak_distance_uses_nearest_true_leak(self):
        result = evaluate_localisation(
            self.make_network(),
            np.array([0.8, 0.0, 0.4, 0.0]),
            np.array([0.0, 0.0, 0.0, 1.0]),
        )
        self.assertEqual(result["nearest_true_node"], 2)
        self.assertEqual(result["graph_distance_error"], 1.0)

    def test_multi_leak_top_k_and_exact_set(self):
        result = evaluate_localisation(
            self.make_network(),
            np.array([0.5, 0.0, 0.7, 0.0]),
            np.array([0.9, 0.1, 0.8, 0.0]),
        )
        self.assertEqual(result["top_1_hit"], 1)
        self.assertEqual(result["top_3_hit"], 1)
        self.assertEqual(result["exact_leak_set_hit"], 1)
        self.assertEqual(result["support_exact_leak_set_hit"], 0)
        self.assertEqual(result["predicted_leak_count"], 3)
        self.assertEqual(result["leak_count_correct"], 0)

    def test_support_exact_does_not_use_true_leak_count(self):
        result = evaluate_localisation(
            self.make_network(),
            np.array([0.5, 0.0, 0.0, 0.0]),
            np.array([0.9, 0.2, 0.0, 0.0]),
        )
        self.assertEqual(result["exact_leak_set_hit"], 1)
        self.assertEqual(result["support_exact_leak_set_hit"], 0)
        self.assertEqual(result["predicted_leak_count"], 2)
        self.assertEqual(result["leak_count_correct"], 0)

    def test_candidate_constrained_ranking_ignores_ineligible_nodes(self):
        result = evaluate_localisation(
            self.make_network(),
            np.array([0.0, 0.5, 0.0, 0.0]),
            np.array([0.0, 0.8, 10.0, 0.2]),
            eligible_indices=[1, 3],
        )
        self.assertEqual(result["predicted_top_node"], 1)
        self.assertEqual(result["top_1_hit"], 1)

    def test_bootstrap_interval_is_deterministic_and_contains_mean(self):
        first = mean_confidence_interval(np.array([0.0, 1.0, 1.0, 0.0]), n_resamples=200, seed=7)
        second = mean_confidence_interval(np.array([0.0, 1.0, 1.0, 0.0]), n_resamples=200, seed=7)
        self.assertEqual(first, second)
        self.assertLessEqual(first[1], first[0])
        self.assertGreaterEqual(first[2], first[0])

    def test_cluster_bootstrap_resamples_whole_seeds(self):
        values = np.array([0.0, 0.0, 1.0, 1.0])
        clusters = np.array([10, 10, 20, 20])
        result = mean_confidence_interval(values, clusters=clusters, n_resamples=500, seed=3)
        self.assertEqual(result[0], 0.5)
        self.assertEqual(result[1], 0.0)
        self.assertEqual(result[2], 1.0)

    def test_realism_perturbations_are_reproducible_and_positive(self):
        demands = np.array([-0.6, 0.2, 0.4])
        first = perturb_demands(demands, 0.1, np.random.default_rng(9))
        second = perturb_demands(demands, 0.1, np.random.default_rng(9))
        np.testing.assert_allclose(first, second)
        self.assertTrue(np.all(first[1:] > 0.0))
        self.assertAlmostEqual(float(np.sum(first)), 0.0)

        roughness = perturb_positive_parameters(np.array([100.0, 120.0]), 0.05, np.random.default_rng(2))
        self.assertTrue(np.all(roughness > 0.0))

    def test_sensor_noise_uses_non_oracle_uniform_inference_weights(self):
        observation = simulate_sensor_observation(
            np.array([-0.1, -0.5]),
            relative_noise=0.05,
            absolute_noise_std=0.01,
            common_bias_std=0.0,
            rng=np.random.default_rng(4),
        )
        self.assertGreater(observation.actual_sigma[1], observation.actual_sigma[0])
        self.assertEqual(observation.assumed_sigma[0], observation.assumed_sigma[1])
        self.assertTrue(np.all(observation.assumed_sigma > 0.0))

    def test_simulation_excludes_source_and_respects_candidates(self):
        generated = simulate_leaks(
            20,
            4,
            1,
            np.random.default_rng(4),
            min_magnitude=0.1,
            max_magnitude=0.1,
            candidate_indices=[2, 3],
        )
        self.assertTrue(np.all(generated[:, :2] == 0.0))
        self.assertTrue(np.all(np.count_nonzero(generated, axis=1) == 1))


if __name__ == "__main__":
    unittest.main()
