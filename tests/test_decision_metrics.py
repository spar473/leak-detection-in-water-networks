import sys
from pathlib import Path
import unittest

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "inverse-model"))

from metrics import compute_precision_recall_curve, compute_risk_curve, compute_roc_curve  # noqa: E402


class DecisionMetricsTests(unittest.TestCase):
    def test_curves_with_explicit_thresholds(self):
        x_true = np.array([[0.0, 0.2, 0.0]])
        x_pred = np.array([[0.1, 0.05, 0.0]])
        thresholds = np.array([0.0, 0.08, 0.2])

        roc = compute_roc_curve(x_true, x_pred, thresholds=thresholds)
        pr = compute_precision_recall_curve(x_true, x_pred, thresholds=thresholds)
        risk = compute_risk_curve(x_true, x_pred, thresholds=thresholds, c_fp=1.0, c_fn=2.0)

        self.assertEqual(len(roc["thresholds"]), len(thresholds))
        self.assertEqual(len(pr["precision"]), len(thresholds))
        self.assertEqual(len(risk["risk"]), len(thresholds))
        self.assertIn(risk["optimal_threshold"], thresholds)

    def test_risk_prefers_high_threshold_when_fp_cost_high(self):
        x_true = np.array([[0.0, 0.2, 0.0]])
        x_pred = np.array([[0.15, 0.12, 0.01]])
        thresholds = np.array([0.01, 0.1, 0.2])

        risk = compute_risk_curve(x_true, x_pred, thresholds=thresholds, c_fp=5.0, c_fn=1.0)
        self.assertGreaterEqual(risk["optimal_threshold"], 0.1)


if __name__ == "__main__":
    unittest.main()
