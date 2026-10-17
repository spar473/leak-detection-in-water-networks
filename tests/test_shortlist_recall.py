import sys
import unittest
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from research_pipeline.shortlist_recall import (  # pyright: ignore[reportMissingImports]  # noqa: E402
    select_shortlist_k,
    shortlist_recall_summary,
    shortlist_recall_trials,
)


class ShortlistRecallTests(unittest.TestCase):
    def test_recall_curve_and_selection(self):
        candidates = pd.DataFrame(
            [
                {
                    "case_id": "a",
                    "seed": 1,
                    "true_indices": "0;2",
                    "true_leak_count": 2,
                    "noise_level": 0.01,
                    "candidate_indices": "0",
                    "ridge_rank_max": 1,
                },
                {
                    "case_id": "a",
                    "seed": 1,
                    "true_indices": "0;2",
                    "true_leak_count": 2,
                    "noise_level": 0.01,
                    "candidate_indices": "0;2",
                    "ridge_rank_max": 3,
                },
                {
                    "case_id": "b",
                    "seed": 2,
                    "true_indices": "1",
                    "true_leak_count": 1,
                    "noise_level": 0.05,
                    "candidate_indices": "1",
                    "ridge_rank_max": 2,
                },
            ]
        )
        trials = shortlist_recall_trials(candidates, [1, 2, 3])
        summary = shortlist_recall_summary(trials)
        self.assertEqual(select_shortlist_k(summary, recall_target=1.0), 3)
        self.assertEqual(float(summary.loc[summary["k"] == 1, "all_true_shortlisted_rate"].iloc[0]), 0.0)
        self.assertEqual(float(summary.loc[summary["k"] == 3, "all_true_shortlisted_rate"].iloc[0]), 1.0)


if __name__ == "__main__":
    unittest.main()
