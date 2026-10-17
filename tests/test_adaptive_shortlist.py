import sys
import unittest
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from research_pipeline.adaptive_shortlist import (  # pyright: ignore[reportMissingImports]  # noqa: E402
    ADAPTIVE_FEATURES,
    AdaptiveShortlistPolicy,
    adaptive_feature_frame,
    calibrate_expansion_threshold,
    evaluate_adaptive_policy,
    filter_candidates_by_k,
    fit_expansion_model,
    shortlist_miss_labels,
)
from research_pipeline.stacked_reranker import (  # pyright: ignore[reportMissingImports]  # noqa: E402
    fit_stacked_reranker,
)

from tests.test_stacked_reranker import synthetic_candidates  # noqa: E402


class AdaptiveShortlistTests(unittest.TestCase):
    def test_filter_candidates_uses_maximum_member_rank(self):
        candidates = synthetic_candidates()
        filtered = filter_candidates_by_k(candidates, 4)
        self.assertTrue((filtered["ridge_rank_max"] <= 4).all())
        self.assertLess(len(filtered), len(candidates))

    def test_adaptive_features_have_one_row_per_case(self):
        candidates = synthetic_candidates()
        features = adaptive_feature_frame(candidates, k=8)
        self.assertEqual(len(features), candidates["case_id"].nunique())
        self.assertTrue(set(ADAPTIVE_FEATURES).issubset(features.columns))
        self.assertTrue(features["candidate_fit_fraction"].between(0.0, 1.0).all())

    def test_shortlist_miss_label_tracks_truth_union(self):
        candidates = pd.DataFrame(
            [
                {
                    "case_id": "hit",
                    "seed": 1,
                    "true_indices": "0;1",
                    "true_leak_count": 2,
                    "noise_level": 0.01,
                    "candidate_indices": "0;1",
                    "ridge_rank_max": 2,
                },
                {
                    "case_id": "miss",
                    "seed": 2,
                    "true_indices": "0;2",
                    "true_leak_count": 2,
                    "noise_level": 0.01,
                    "candidate_indices": "0;1",
                    "ridge_rank_max": 2,
                },
            ]
        )
        labels = shortlist_miss_labels(candidates, k=2).set_index("case_id")
        self.assertEqual(int(labels.loc["hit", "shortlist_miss"]), 0)
        self.assertEqual(int(labels.loc["miss", "shortlist_miss"]), 1)

    def test_policy_calibration_can_expand_known_base_misses(self):
        candidates = synthetic_candidates()
        miss_cases = set(candidates["case_id"].drop_duplicates().iloc[:4])
        for index, row in candidates.iterrows():
            if row["case_id"] not in miss_cases:
                continue
            truth = set(map(int, str(row["true_indices"]).split(";")))
            option = set(map(int, str(row["candidate_indices"]).split(";")))
            if truth.intersection(option):
                candidates.loc[index, "ridge_rank_max"] = 9.0

        base = filter_candidates_by_k(candidates, 8)
        expanded = filter_candidates_by_k(candidates, 10)
        policy = AdaptiveShortlistPolicy(
            base_model=fit_stacked_reranker(base, random_state=3),
            expanded_model=fit_stacked_reranker(expanded, random_state=4),
            expansion_model=fit_expansion_model(candidates, base_k=8, random_state=5),
        )
        curve = calibrate_expansion_threshold(policy, candidates, recall_target=1.0)
        predictions = evaluate_adaptive_policy(policy, candidates)
        self.assertEqual(int(curve["selected"].sum()), 1)
        self.assertEqual(float(predictions["all_true_shortlisted"].mean()), 1.0)


if __name__ == "__main__":
    unittest.main()
