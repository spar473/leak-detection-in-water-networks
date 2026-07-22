from __future__ import annotations

import numpy as np
from research_pipeline.verified_topology_metrics import case_metrics, stable_ranking  # noqa: E402


def test_stable_ranking_uses_absolute_score_and_excludes_source() -> None:
    scores = np.array([100.0, -2.0, 2.0, 1.0])
    assert stable_ranking(scores).tolist() == [1, 2, 3]


def test_two_leak_metrics_include_matching_support_mass_and_burden() -> None:
    truth = np.array([0.0, 2.0, 0.0, 0.0, 3.0])
    prediction = np.array([0.0, 1.5, 0.1, 0.0, 2.5])
    distances = np.abs(np.arange(5)[:, None] - np.arange(5)[None, :]).astype(float)
    laplacian = np.diag([1.0, 2.0, 2.0, 1.0])
    metrics = case_metrics(
        truth,
        prediction,
        distances,
        distances,
        laplacian,
        [1, 2, 3, 4],
    )
    assert metrics["known_count_top_k_complete_support"] == 1.0
    assert metrics["mean_matched_graph_distance"] == 0.0
    assert metrics["top_5_complete_support"] == 1.0
    assert metrics["support_precision"] == 2 / 3
    assert metrics["support_recall"] == 1.0
    assert metrics["inspection_nodes_to_first_true"] == 1
    assert metrics["inspection_nodes_to_all_true"] == 2
    assert metrics["mass_at_true_nodes"] == 4.0
    assert metrics["false_positive_mass"] == 0.1
