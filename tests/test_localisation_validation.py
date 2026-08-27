"""Scientific-contract tests for Phase-8 localisation validation."""

from __future__ import annotations

import numpy as np
import pytest
from network_design import localisation_validation as lv
from research_pipeline import point_set_estimation as pse


@pytest.fixture
def equivalence() -> lv.CandidateEquivalence:
    return lv.CandidateEquivalence.from_records(
        ["C1", "C2", "C3", "C4"],
        ["P1", "P2", "P2", "P3"],
    )


def test_candidate_equivalence_retains_records_and_groups_locations(
    equivalence: lv.CandidateEquivalence,
) -> None:
    assert equivalence.n_records == 4
    assert equivalence.n_locations == 3
    assert equivalence.location_parent_node_ids == ("P1", "P2", "P3")
    assert equivalence.location_to_records == ((0,), (1, 2), (3,))
    np.testing.assert_array_equal(equivalence.record_to_location, [0, 1, 1, 2])


@pytest.mark.parametrize("method", sorted(lv.COEFFICIENT_METHODS))
def test_duplicate_coefficients_are_summed(
    method: str,
    equivalence: lv.CandidateEquivalence,
) -> None:
    scores = np.array([[0.1, 0.2, 0.3, 0.4]])
    np.testing.assert_allclose(equivalence.aggregate_scores(scores, method), [[0.1, 0.5, 0.4]])


@pytest.mark.parametrize("method", sorted(lv.FIT_SCORE_METHODS))
def test_duplicate_fit_scores_take_the_favourable_maximum(
    method: str,
    equivalence: lv.CandidateEquivalence,
) -> None:
    scores = np.array([[0.1, 0.2, 0.3, 0.4]])
    np.testing.assert_allclose(equivalence.aggregate_scores(scores, method), [[0.1, 0.3, 0.4]])


def test_raw_record_credit_analytically_expands_duplicate_truth(
    equivalence: lv.CandidateEquivalence,
) -> None:
    predicted = np.array([1, 2, 0, 3])
    truth_location = np.array([1, 1, 1, 2])
    np.testing.assert_allclose(equivalence.raw_exact_credit(predicted, truth_location), [0.5, 0.5, 0.0, 1.0])

    order = np.array([[1, 0, 2, 3], [0, 2, 3, 1]])
    np.testing.assert_allclose(equivalence.raw_topk_credit(order, np.array([1, 1]), 2), [0.5, 0.5])


def test_tolerance_ranking_is_shared_reproducible_and_not_index_ordered() -> None:
    scores = np.array([[1.0, 1.0 + 5e-10, 0.2], [0.0, 0.0, 0.0]])
    keys = np.array([41, 42], dtype=np.uint64)
    priorities = lv.tie_priorities(keys, width=3, seed=7)
    first, exact, near = lv.tolerance_rank_order(scores, priorities)
    second, _, _ = lv.tolerance_rank_order(scores.copy(), priorities.copy())

    np.testing.assert_array_equal(first, second)
    assert exact.tolist() == [1, 3]
    assert near.tolist() == [2, 3]
    assert set(first[0, :2]) == {0, 1}
    assert sorted(first[1].tolist()) == [0, 1, 2]


def test_parent_graph_distances_and_survey_burden_are_hand_checked() -> None:
    graph = lv.build_parent_graph(
        [
            {"from_parent_node_id": "A", "to_parent_node_id": "B", "length_m": "10"},
            {"from_parent_node_id": "B", "to_parent_node_id": "C", "length_m": "20"},
            {"from_parent_node_id": "B", "to_parent_node_id": "D", "length_m": "30"},
        ]
    )
    locations = ("A", "C", "D")
    hop, length = lv.location_distance_matrices(graph, locations)
    np.testing.assert_array_equal(hop[0], [0.0, 2.0, 2.0])
    np.testing.assert_array_equal(length[0], [0.0, 30.0, 40.0])

    selected = np.array([[True, True, False], [False, False, True]])
    np.testing.assert_array_equal(lv.survey_length_m(graph, locations, selected), [30.0, 30.0])


@pytest.mark.parametrize("method", lv.METHODS)
def test_estimator_adapter_reuses_authoritative_score_contract(method: str) -> None:
    matrix = np.array([[1.0, 0.1], [0.2, 1.0], [0.0, 0.3]])
    observations = np.array([[0.5, 0.1, 0.0], [0.05, 0.5, 0.15]])
    magnitudes = np.array([0.5, 0.5])
    config = pse.ScoreConfig(
        noise_sd=1e-4,
        ridge_alpha_relative=1e-4,
        lasso_alpha=1e-6,
        column_scaling="raw",
        solver_variant="repaired",
    )
    actual, diagnostics = lv.score_estimator(method, matrix, observations, config, magnitudes)
    expected, expected_diagnostics = pse.score_vectors_with_diagnostics(
        method,
        matrix,
        observations,
        config,
        magnitudes=magnitudes if method == "oracle_ml" else None,
    )
    np.testing.assert_array_equal(actual, expected)
    assert diagnostics.keys() == expected_diagnostics.keys()
    for key in diagnostics:
        if isinstance(diagnostics[key], float) and np.isnan(diagnostics[key]):
            assert np.isnan(expected_diagnostics[key])
        else:
            assert diagnostics[key] == expected_diagnostics[key]


def test_fixed_size_shortlist_uses_established_rule() -> None:
    order = np.array([[2, 0, 1]])
    np.testing.assert_array_equal(lv.location_set_mask(order, 2), pse.fixed_size_sets(order, 2))


def test_disconnected_parent_graph_is_rejected() -> None:
    with pytest.raises(ValueError, match="disconnected"):
        # build_parent_graph owns the connectivity assertion; reproduce the
        # disconnected input by supplying two components.
        lv.build_parent_graph(
            [
                {"from_parent_node_id": "A", "to_parent_node_id": "B", "length_m": "1"},
                {"from_parent_node_id": "C", "to_parent_node_id": "D", "length_m": "1"},
            ]
        )
