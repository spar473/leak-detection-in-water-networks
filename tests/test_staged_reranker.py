import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from research_pipeline.staged_reranker import (  # pyright: ignore[reportMissingImports]  # noqa: E402
    incremental_candidate_sets,
)


class StagedRerankerTests(unittest.TestCase):
    def test_incremental_sets_only_add_rank_nine_and_ten_hypotheses(self):
        additions = incremental_candidate_sets(tuple(range(8)), tuple(range(10)))
        self.assertEqual(len(additions), 19)
        self.assertTrue(all(8 in nodes or 9 in nodes for nodes in additions))
        self.assertEqual(len(set(additions)), len(additions))

    def test_base_shortlist_must_be_nested(self):
        with self.assertRaisesRegex(ValueError, "subset"):
            incremental_candidate_sets((0, 2), (0, 1))


if __name__ == "__main__":
    unittest.main()
