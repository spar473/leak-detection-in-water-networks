import sys
import unittest
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "inverse-model"))

from metrics.ambiguity import (  # noqa: E402
    ambiguity_families,
    ambiguity_hit,
    ambiguity_metrics_for_sample,
    sensitivity_column_correlation,
)


class AmbiguityMetricTests(unittest.TestCase):
    def test_identical_columns_are_grouped(self):
        A = np.array([[1.0, 1.0, 0.0], [0.5, 0.5, 1.0]])

        families = ambiguity_families(A, threshold=0.999)

        self.assertIn([0, 1], families)

    def test_nearly_identical_columns_above_threshold_are_grouped(self):
        A = np.array([[1.0, 1.0, 0.0], [0.0, 0.01, 1.0], [0.0, 0.0, 0.0]])

        families = ambiguity_families(A, threshold=0.99)

        self.assertTrue(any(set(family) == {0, 1} for family in families))

    def test_columns_below_threshold_are_not_grouped(self):
        A = np.array([[1.0, 0.0], [0.0, 1.0]])

        families = ambiguity_families(A, threshold=0.98)

        self.assertEqual(sorted(families), [[0], [1]])

    def test_zero_column_does_not_crash(self):
        A = np.array([[0.0, 1.0], [0.0, 0.0]])

        corr = sensitivity_column_correlation(A)
        families = ambiguity_families(A, threshold=0.98)

        self.assertTrue(np.all(np.isfinite(corr)))
        self.assertEqual(corr[0, 0], 1.0)
        self.assertEqual(sorted(families), [[0], [1]])

    def test_exact_miss_but_ambiguity_hit_is_detected(self):
        A = np.array([[1.0, 1.0, 0.0], [0.5, 0.5, 1.0]])

        hit = ambiguity_hit(true_nodes=[0], predicted_ranked_nodes=[1], A=A, threshold=0.999)

        self.assertFalse(hit["exact_hit"])
        self.assertTrue(hit["ambiguity_hit"])
        self.assertEqual(hit["predicted_node"], 1)
        self.assertEqual(hit["true_node"], 0)
        self.assertEqual(hit["ambiguity_family_size"], 2)

    def test_multi_leak_ambiguity_topk_covers_each_true_family(self):
        A = np.array(
            [
                [1.0, 1.0, 0.0, 0.0],
                [0.5, 0.5, 1.0, 1.0],
                [0.0, 0.0, 0.2, 0.2],
            ]
        )

        metrics = ambiguity_metrics_for_sample(
            true_nodes=[0, 2],
            predicted_ranked_nodes=[1, 3, 0, 2],
            A=A,
            threshold=0.999,
        )

        self.assertFalse(metrics["exact_top1"])
        self.assertFalse(metrics["ambiguity_top1"])
        self.assertTrue(metrics["ambiguity_top3"])
        self.assertTrue(metrics["ambiguity_top5"])


if __name__ == "__main__":
    unittest.main()
