import sys
import unittest
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from research_pipeline.pca_signature_analysis import (  # pyright: ignore[reportMissingImports]  # noqa: E402
    build_equal_rate_configurations,
    pairwise_ambiguity_table,
    pca_projection,
    unit_norm_rows,
)


class PcaSignatureAnalysisTests(unittest.TestCase):
    def test_unit_norm_rows_preserves_zero_rows(self):
        normalised, norms = unit_norm_rows(np.array([[3.0, 4.0], [0.0, 0.0]]))
        np.testing.assert_allclose(norms, [5.0, 0.0])
        np.testing.assert_allclose(normalised, [[0.6, 0.8], [0.0, 0.0]])

    def test_pca_projection_returns_explained_variance(self):
        scores, explained, axes = pca_projection(np.array([[0.0, 0.0], [1.0, 0.0], [2.0, 0.0]]))
        self.assertEqual(scores.shape, (3, 2))
        self.assertEqual(axes.shape, (2, 2))
        np.testing.assert_allclose(explained, [1.0, 0.0])

    def test_configuration_table_finds_identical_signatures(self):
        sensitivity = np.array([[1.0, 1.0], [2.0, 2.0]])
        signatures, configurations = build_equal_rate_configurations(sensitivity, [0, 1], 1.0)
        table = pairwise_ambiguity_table(signatures, configurations, noise_sigma=0.1)
        identical = table.iloc[0]
        self.assertEqual({identical["configuration_a"], identical["configuration_b"]}, {"N0", "N1"})
        self.assertAlmostEqual(float(identical["response_separation_sigma"]), 0.0)
        self.assertAlmostEqual(float(identical["cosine_similarity"]), 1.0)


if __name__ == "__main__":
    unittest.main()
