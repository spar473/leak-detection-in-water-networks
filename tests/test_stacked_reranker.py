import sys
import unittest
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from research_pipeline.stacked_reranker import (  # pyright: ignore[reportMissingImports]  # noqa: E402
    COUNT_MODEL_NAMES,
    RANK_FEATURES,
    calibrate_count_threshold,
    count_feature_frame,
    evaluate_reranker,
    fit_cross_fitted_stacked_reranker,
    fit_stacked_reranker,
)


def synthetic_candidates() -> pd.DataFrame:
    rows = []
    for case_number in range(12):
        true_count = 1 if case_number < 6 else 2
        for candidate_count in (1, 2):
            for option in range(2):
                exact = int(candidate_count == true_count and option == 0)
                residual = 0.2 if exact else (0.8 if candidate_count != true_count else 1.2)
                if candidate_count == 1:
                    candidate_nodes = (0,) if option == 0 else (2,)
                else:
                    candidate_nodes = (0, 1) if option == 0 else (2, 3)
                row = {
                    "case_id": f"case-{case_number}",
                    "seed": case_number // 2,
                    "trial": case_number,
                    "noise_level": 0.01,
                    "true_leak_count": true_count,
                    "candidate_count": candidate_count,
                    "true_indices": "0" if true_count == 1 else "0;1",
                    "candidate_indices": ";".join(map(str, candidate_nodes)),
                    "candidate_rates": "0.1" if candidate_count == 1 else "0.1;0.2",
                    "exact_candidate": exact,
                    "candidate_graph_error": 0.0 if exact else 2.0,
                    "nonlinear_residual": residual,
                    "linear_residual": residual + 0.2,
                    "nonlinear_linear_gain": 0.2,
                    "nonlinear_linear_ratio": residual / (residual + 0.2),
                    "selection_score": residual + candidate_count * 0.1,
                    "ridge_support_mean": 0.9 if exact else 0.3,
                    "ridge_support_min": 0.8 if exact else 0.2,
                    "ridge_support_max": 1.0 if exact else 0.4,
                    "ridge_rank_mean": 1.0 if exact else 4.0,
                    "ridge_rank_max": 1.0 if exact else 5.0,
                    "rate_mean": 0.1,
                    "rate_min": 0.1,
                    "rate_max": 0.2,
                    "rate_span": 0.1 if candidate_count == 2 else 0.0,
                    "rate_boundary_margin": 0.4,
                    "pair_graph_distance": 1.0 if candidate_count == 2 else 0.0,
                    "function_evaluations": 10,
                    "hydraulic_failures": 0,
                    "observation_rms": 0.5,
                    "assumed_sensor_sigma": 0.01,
                }
                rows.append(row)
    return pd.DataFrame(rows)


class StackedRerankerTests(unittest.TestCase):
    def test_count_features_have_one_row_per_case(self):
        candidates = synthetic_candidates()
        counts = count_feature_frame(candidates)
        self.assertEqual(len(counts), candidates["case_id"].nunique())
        self.assertTrue(set(RANK_FEATURES).issubset(candidates.columns))

    def test_stacker_combines_count_and_candidate_evidence(self):
        candidates = synthetic_candidates()
        model = fit_stacked_reranker(candidates, random_state=7)
        curve = calibrate_count_threshold(model, candidates)
        predictions = evaluate_reranker(model, candidates)
        self.assertFalse(curve.empty)
        self.assertGreaterEqual(float(predictions["leak_count_correct"].mean()), 0.9)
        self.assertGreaterEqual(float(predictions["exact_support_hit"].mean()), 0.9)

    def test_cross_fitting_keeps_each_seed_in_one_validation_fold(self):
        candidates = synthetic_candidates()
        model, out_of_fold = fit_cross_fitted_stacked_reranker(candidates, n_splits=3, random_state=7)
        predictions = evaluate_reranker(model, candidates)

        fold_counts = out_of_fold.groupby(["stage", "seed"])["fold"].nunique()
        self.assertTrue((fold_counts == 1).all())
        self.assertFalse(out_of_fold["probability"].isna().any())
        self.assertTrue(out_of_fold["probability"].between(0.0, 1.0).all())
        self.assertGreaterEqual(float(predictions["leak_count_correct"].mean()), 0.8)
        self.assertGreaterEqual(float(predictions["exact_support_hit"].mean()), 0.8)

    def test_cross_fitting_rejects_more_folds_than_training_seeds(self):
        with self.assertRaisesRegex(ValueError, "unique training seeds"):
            fit_cross_fitted_stacked_reranker(synthetic_candidates(), n_splits=7, random_state=7)

    def test_supported_count_models_produce_probabilities(self):
        candidates = synthetic_candidates()
        for model_name in COUNT_MODEL_NAMES:
            with self.subTest(model_name=model_name):
                model = fit_stacked_reranker(candidates, count_model_name=model_name, random_state=7)
                predictions = evaluate_reranker(model, candidates)
                self.assertTrue(predictions["probability_two_leaks"].between(0.0, 1.0).all())


if __name__ == "__main__":
    unittest.main()
