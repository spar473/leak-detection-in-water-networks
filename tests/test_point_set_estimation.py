"""Contract and metric tests for the point-versus-set evaluation layer.

The metric tests use a hand-built five-node toy network whose answers were worked
out by hand before the code was run. That ordering matters: a metric suite
validated against its own implementation on real data proves only that the code
is self-consistent.

Toy network (node -- pipe length in metres)::

    0 --100-- 1 --100-- 2
              |
             200
              |
              3 --50-- 4

Hop distances from node 0: 0->1 = 1, 0->2 = 2, 0->3 = 2, 0->4 = 3.
Length distances from node 0: 0->1 = 100, 0->2 = 200, 0->3 = 300, 0->4 = 350.
"""

from __future__ import annotations

import networkx as nx
import numpy as np
import pytest
from research_pipeline import point_set_estimation as pse


@pytest.fixture
def toy_graph() -> nx.Graph:
    graph = nx.Graph()
    graph.add_edge(0, 1, weight=100.0)
    graph.add_edge(1, 2, weight=100.0)
    graph.add_edge(1, 3, weight=200.0)
    graph.add_edge(3, 4, weight=50.0)
    return graph


@pytest.fixture
def toy_geometry(toy_graph: nx.Graph) -> pse.NetworkGeometry:
    node_ids = [0, 1, 2, 3, 4]
    hop, length = pse.build_distance_matrices(toy_graph, node_ids)
    ends, lengths, _ = pse.incident_length_lookup(toy_graph, node_ids)
    return pse.NetworkGeometry(
        node_ids=node_ids,
        candidate_positions=np.array([0, 1, 2, 3, 4]),
        hop_all=hop,
        length_all=length,
        edge_ends=ends,
        edge_lengths=lengths,
    )


# --- Phase 1: precompute contract -------------------------------------------


def test_hop_distances_match_hand_computation(toy_geometry: pse.NetworkGeometry) -> None:
    hop = toy_geometry.hop_all
    assert list(hop[0]) == [0.0, 1.0, 2.0, 2.0, 3.0]
    # 2 -> 1 -> 3 -> 4 is three pipes.
    assert hop[2, 4] == 3.0


def test_length_distances_match_hand_computation(toy_geometry: pse.NetworkGeometry) -> None:
    length = toy_geometry.length_all
    assert list(length[0]) == [0.0, 100.0, 200.0, 300.0, 350.0]
    assert length[2, 4] == 350.0


def test_distance_contract_accepts_connected_graph(toy_geometry: pse.NetworkGeometry) -> None:
    pse.assert_distance_contract(toy_geometry.hop_all, "D_hop")
    pse.assert_distance_contract(toy_geometry.length_all, "D_len")


def test_distance_contract_rejects_disconnected_graph() -> None:
    graph = nx.Graph()
    graph.add_edge(0, 1, weight=10.0)
    graph.add_node(2)
    hop, _ = pse.build_distance_matrices(graph, [0, 1, 2])
    with pytest.raises(ValueError, match="disconnected"):
        pse.assert_distance_contract(hop, "D_hop")


# --- Phase 0: score contract and tie-breaking --------------------------------


@pytest.fixture
def toy_sensitivity() -> np.ndarray:
    """Two near-duplicate columns and two distinct ones, over three sensors."""
    return np.array(
        [
            [1.0, 0.99, 0.10, 0.00],
            [0.5, 0.50, 0.80, 0.10],
            [0.2, 0.21, 0.30, 0.90],
        ]
    )


@pytest.mark.parametrize("method", pse.SCORE_METHODS)
def test_every_method_satisfies_the_score_contract(method: str, toy_sensitivity: np.ndarray) -> None:
    rng = np.random.default_rng(0)
    observations = rng.normal(0.0, 1.0, size=(6, toy_sensitivity.shape[0]))
    config = pse.ScoreConfig(noise_sd=1.0, lasso_alpha=1e-6)
    magnitudes = np.full(observations.shape[0], 0.5)
    scores, _ = pse.score_vectors(method, toy_sensitivity, observations, config, magnitudes=magnitudes)

    assert scores.shape == (6, toy_sensitivity.shape[1])
    assert np.all(np.isfinite(scores))
    assert np.all(scores >= 0.0)


@pytest.mark.parametrize("method", pse.SCORE_METHODS)
def test_scores_are_reproducible_under_a_fixed_seed(method: str, toy_sensitivity: np.ndarray) -> None:
    config = pse.ScoreConfig(noise_sd=1.0, lasso_alpha=1e-6)
    observations = np.random.default_rng(7).normal(0.0, 1.0, size=(4, toy_sensitivity.shape[0]))
    magnitudes = np.full(observations.shape[0], 0.5)
    first, _ = pse.score_vectors(method, toy_sensitivity, observations, config, magnitudes=magnitudes)
    second, _ = pse.score_vectors(method, toy_sensitivity, observations, config, magnitudes=magnitudes)
    np.testing.assert_array_equal(first, second)


def test_oracle_refuses_to_run_without_privileged_information(toy_sensitivity: np.ndarray) -> None:
    """The oracle must fail loudly rather than silently degrade to a non-oracle rule."""
    config = pse.ScoreConfig(noise_sd=1.0)
    observations = np.zeros((2, toy_sensitivity.shape[0]))
    with pytest.raises(ValueError, match="oracle"):
        pse.score_vectors("oracle_ml", toy_sensitivity, observations, config)


def test_oracle_recovers_the_truth_in_the_noiseless_limit(toy_sensitivity: np.ndarray) -> None:
    """With no noise the matched filter must return the generating column exactly."""
    config = pse.ScoreConfig(noise_sd=1.0)
    magnitude = 2.0
    observations = np.stack([magnitude * toy_sensitivity[:, j] for j in range(toy_sensitivity.shape[1])])
    magnitudes = np.full(observations.shape[0], magnitude)
    scores, _ = pse.score_vectors("oracle_ml", toy_sensitivity, observations, config, magnitudes=magnitudes)
    order, _, _ = pse.ranked_order_with_tiebreak(scores, np.random.default_rng(0))
    np.testing.assert_array_equal(order[:, 0], np.arange(toy_sensitivity.shape[1]))


def test_tiebreak_is_uniform_not_lowest_index() -> None:
    """An all-tied row must not systematically select column zero."""
    scores = np.zeros((4000, 5))
    order, exact, _ = pse.ranked_order_with_tiebreak(scores, np.random.default_rng(3))
    assert np.all(exact == 5)
    chosen = np.bincount(order[:, 0], minlength=5) / order.shape[0]
    assert np.all(np.abs(chosen - 0.2) < 0.03), f"tie-break is biased: {chosen}"


def test_tiebreak_respects_genuine_ordering() -> None:
    scores = np.array([[0.1, 0.9, 0.5, 0.3]])
    order, exact, _ = pse.ranked_order_with_tiebreak(scores, np.random.default_rng(0))
    assert list(order[0]) == [1, 2, 3, 0]
    assert exact[0] == 1


def test_tiebreak_is_reproducible_under_a_fixed_seed() -> None:
    scores = np.zeros((50, 6))
    first, _, _ = pse.ranked_order_with_tiebreak(scores, np.random.default_rng(11))
    second, _, _ = pse.ranked_order_with_tiebreak(scores, np.random.default_rng(11))
    np.testing.assert_array_equal(first, second)


# --- Phase 3: metric layer, hand-checked -------------------------------------


def test_true_node_rank_hand_case() -> None:
    order = np.array([[2, 0, 1, 3], [1, 3, 0, 2]])
    truth = np.array([1, 1])
    np.testing.assert_array_equal(pse.true_node_rank(order, truth), [3, 1])


def test_distance_tolerant_rank_hand_case(toy_geometry: pse.NetworkGeometry) -> None:
    """Truth is node 0; node 1 is one hop away and ranks first.

    At tolerance 0 the true node itself must be found, at rank 3. At tolerance 1
    node 1 is acceptable, so the tolerant rank collapses to 1.
    """
    hop = toy_geometry.hop_all
    order = np.array([[1, 2, 0, 3, 4]])
    truth = np.array([0])
    assert pse.distance_tolerant_rank(order, truth, hop, 0)[0] == 3
    assert pse.distance_tolerant_rank(order, truth, hop, 1)[0] == 1
    assert pse.distance_tolerant_rank(order, truth, hop, 2)[0] == 1


def test_miss_distance_is_zero_when_covered(toy_geometry: pse.NetworkGeometry) -> None:
    mask = np.array([[True, True, False, False, False]])
    truth = np.array([1])
    assert pse.miss_distance(mask, truth, toy_geometry.hop_all)[0] == 0.0


def test_miss_distance_hand_case(toy_geometry: pse.NetworkGeometry) -> None:
    """Truth is node 4; the set is {0, 2}. Nearest member is node 2 at 3 hops."""
    mask = np.array([[True, False, True, False, False]])
    truth = np.array([4])
    assert pse.miss_distance(mask, truth, toy_geometry.hop_all)[0] == 3.0
    assert pse.miss_distance(mask, truth, toy_geometry.length_all)[0] == 350.0


def test_set_geometry_hand_case(toy_geometry: pse.NetworkGeometry) -> None:
    """Set {0, 1, 2} is one connected chain; set {0, 4} is two islands.

    Survey burden counts every pipe with at least one endpoint in the set. For
    {0, 1, 2} that is 0-1, 1-2, and 1-3 = 100 + 100 + 200 = 400 m. For {0, 4} it
    is 0-1 and 3-4 = 100 + 50 = 150 m.
    """
    mask = np.array(
        [
            [True, True, True, False, False],
            [True, False, False, False, True],
        ]
    )
    metrics = pse.set_geometry_metrics(mask, toy_geometry)
    np.testing.assert_array_equal(metrics["set_size"], [3.0, 2.0])
    np.testing.assert_array_equal(metrics["set_components"], [1.0, 2.0])
    np.testing.assert_array_equal(metrics["set_diameter_hop"], [2.0, 3.0])
    np.testing.assert_array_equal(metrics["survey_length_m"], [400.0, 150.0])


def test_jaccard_hand_case() -> None:
    mask = np.array([[True, True, False, False]])
    reference = np.array([[True, False, True, False]])
    assert pse.jaccard_with_reference(mask, reference)[0] == pytest.approx(1.0 / 3.0)


# --- set construction rules --------------------------------------------------


def test_fixed_size_sets_take_the_top_k() -> None:
    order = np.array([[2, 0, 1, 3]])
    mask = pse.fixed_size_sets(order, 2)
    np.testing.assert_array_equal(mask, [[True, False, True, False]])


def test_relative_threshold_grows_when_scores_are_flat() -> None:
    confident = pse.relative_threshold_sets(np.array([[1.0, 0.1, 0.05, 0.01]]), 0.5)
    unsure = pse.relative_threshold_sets(np.array([[1.0, 0.9, 0.8, 0.7]]), 0.5)
    assert confident.sum() == 1
    assert unsure.sum() == 4


def test_degenerate_all_zero_row_admits_every_candidate() -> None:
    """A LASSO solve that returns all zeros carries no localising information."""
    mask = pse.relative_threshold_sets(np.zeros((1, 5)), 0.5)
    assert mask.all()


def test_cumulative_mass_hand_case() -> None:
    scores = np.array([[0.5, 0.3, 0.15, 0.05]])
    order = np.array([[0, 1, 2, 3]])
    assert pse.cumulative_mass_sets(scores, order, 0.5).sum() == 1
    assert pse.cumulative_mass_sets(scores, order, 0.75).sum() == 2
    assert pse.cumulative_mass_sets(scores, order, 0.95).sum() == 3


# --- ambiguity structure -----------------------------------------------------


def test_single_linkage_chains_where_complete_linkage_does_not() -> None:
    """Three columns in a chain: A~B and B~C above threshold, but A~C below it.

    Single linkage merges all three into one family even though A and C are not
    similar. This is the failure mode that makes a single-linkage family-collapsed
    accuracy uninformative on the real network, so it is pinned by a test.
    """
    columns = np.array(
        [
            [1.0, 0.9, 0.6],
            [0.0, np.sqrt(1 - 0.81), np.sqrt(1 - 0.36)],
        ]
    )
    similarity = (columns / np.linalg.norm(columns, axis=0)).T @ (columns / np.linalg.norm(columns, axis=0))
    assert similarity[0, 1] > 0.85
    assert similarity[1, 2] > 0.85
    assert similarity[0, 2] < 0.85

    single = pse.single_linkage_families(columns, threshold=0.85)
    clique = pse.complete_linkage_families(columns, threshold=0.85)
    assert len(np.unique(single)) == 1, "single linkage should chain all three"
    assert len(np.unique(clique)) == 2, "complete linkage must not chain"


def test_family_sizes_and_diameters(toy_geometry: pse.NetworkGeometry) -> None:
    labels = np.array([0, 0, 0, 1, 1])
    np.testing.assert_array_equal(pse.family_sizes(labels), [3, 3, 3, 2, 2])
    diameters = pse.family_diameters(labels, toy_geometry.hop_all)
    assert diameters[0] == 2.0
    assert diameters[1] == 1.0


def test_separability_critical_distance_matches_normal_quantile() -> None:
    assert pse.separability_critical_distance(0.05) == pytest.approx(3.2897, abs=1e-3)


def test_separability_shrinks_as_leak_magnitude_grows() -> None:
    """The same two columns are confusable at a small leak and separable at a large one."""
    distances = np.array([[0.0, 1.0], [1.0, 0.0]])
    assert pse.separability_sets(distances, magnitude=1.0).all()
    large = pse.separability_sets(distances, magnitude=10.0)
    assert large[0, 0] and large[1, 1]
    assert not large[0, 1]


# --- aggregate metric functions ----------------------------------------------


def test_point_metrics_hand_case() -> None:
    import pandas as pd

    frame = pd.DataFrame(
        {
            "point_error_hop": [0.0, 0.0, 1.0, 3.0, 8.0],
            "point_error_len_m": [0.0, 0.0, 100.0, 300.0, 900.0],
            "tie_multiplicity_exact": [1, 1, 1, 1, 1],
            "abstained": [0.0, 0.0, 0.0, 0.0, 1.0],
        }
    )
    metrics = pse.point_metrics(frame, d_cat=5)
    assert metrics["exact_accuracy"] == pytest.approx(0.4)
    assert metrics["within_1_hop"] == pytest.approx(0.6)
    assert metrics["within_3_hop"] == pytest.approx(0.8)
    assert metrics["median_hop_error"] == pytest.approx(1.0)
    assert metrics["catastrophic_rate"] == pytest.approx(0.2)
    assert metrics["abstention_rate"] == pytest.approx(0.2)


def test_rank_metrics_mrr_hand_case() -> None:
    import pandas as pd

    frame = pd.DataFrame({"true_rank": [1.0, 2.0, 4.0]})
    metrics = pse.rank_metrics(frame)
    assert metrics["mrr"] == pytest.approx((1.0 + 0.5 + 0.25) / 3.0)
    assert metrics["median_true_rank"] == pytest.approx(2.0)


def test_error_decomposition_buckets_are_exclusive_and_exhaustive() -> None:
    import pandas as pd

    frame = pd.DataFrame(
        {
            "point_error_hop": [0.0, 2.0, 5.0, 0.0],
            "sep_same_group": [True, True, False, True],
            "sep_group_size": [1.0, 3.0, 2.0, 1.0],
        }
    )
    decomposition = pse.error_decomposition(frame, "sep")
    total = decomposition["exact"] + decomposition["right_group_wrong_member"] + decomposition["wrong_group"]
    assert total == pytest.approx(1.0)
    assert decomposition["exact"] == pytest.approx(0.5)
    assert decomposition["right_group_wrong_member"] == pytest.approx(0.25)
    assert decomposition["collapsed_accuracy"] == pytest.approx(0.75)


def test_cmc_curve_is_monotone() -> None:
    import pandas as pd

    frame = pd.DataFrame({"true_rank": [1, 3, 2, 5, 4]})
    curve = pse.cmc_curve(frame, "true_rank", 5)
    assert list(curve["k"]) == [1, 2, 3, 4, 5]
    assert np.all(np.diff(curve["match_rate"].to_numpy()) >= 0)
    assert curve["match_rate"].iloc[-1] == pytest.approx(1.0)


# --- solver variants: the repaired routes ------------------------------------
#
# The repaired routes exist because the shipped ones answer a question they have
# not finished. These tests pin the two properties that make them a *repair*
# rather than a substitution: they solve the same problem, and they solve it.


@pytest.fixture
def collinear_sensitivity() -> np.ndarray:
    """Twelve sensors, twenty candidates, deliberately rank-deficient and badly scaled.

    Mirrors the failure mode of the real matrix -- near-duplicate columns spanning
    orders of magnitude in norm -- at a size a test can reason about.
    """
    rng = np.random.default_rng(20260919)
    basis = rng.normal(size=(12, 6))
    mixing = rng.random((6, 20)) + 0.05
    return (basis @ mixing) * np.logspace(-4, 0, 20)[None, :]


def test_lasso_kkt_violation_is_zero_at_a_known_optimum() -> None:
    """A well-conditioned solve sklearn agrees on must score ~0 on the KKT test."""
    from sklearn.linear_model import Lasso

    rng = np.random.default_rng(0)
    A = rng.normal(size=(40, 6))
    truth = np.array([1.5, 0.0, 0.8, 0.0, 0.0, 2.0])
    y = (A @ truth)[None, :] + 0.01 * rng.normal(size=(1, 40))

    model = Lasso(alpha=0.05, fit_intercept=False, positive=True, max_iter=200000, tol=1e-14)
    model.fit(A, y[0])
    assert pse.lasso_kkt_violation(A, y, np.atleast_2d(model.coef_), 0.05)[0] < pse.KKT_TOLERANCE


def test_lasso_kkt_violation_detects_a_non_optimal_point() -> None:
    """A check that never fires is not a check; perturbing the optimum must be caught."""
    rng = np.random.default_rng(1)
    A = rng.normal(size=(30, 5))
    y = rng.normal(size=(1, 30))
    assert pse.lasso_kkt_violation(A, y, np.full((1, 5), 3.0), 0.01)[0] > pse.KKT_TOLERANCE


def test_repaired_lasso_satisfies_the_kkt_conditions(collinear_sensitivity: np.ndarray) -> None:
    """The point of the repair: every row reaches the optimum rather than the cap."""
    rng = np.random.default_rng(5)
    Y = rng.normal(0.0, 1e-3, size=(24, collinear_sensitivity.shape[0]))
    config = pse.ScoreConfig(lasso_alpha=1e-8, solver_variant="repaired")
    coefficients, n_unconverged = pse._score_lasso_repaired(collinear_sensitivity, Y, config)

    assert n_unconverged == 0
    assert np.all(coefficients >= 0.0)
    violation = pse.lasso_kkt_violation(collinear_sensitivity, Y, coefficients, config.lasso_alpha)
    assert np.max(violation) < pse.KKT_TOLERANCE


def test_repaired_lasso_beats_coordinate_descent_on_stationarity(collinear_sensitivity: np.ndarray) -> None:
    """Pinned as a comparison, because the claim made in the report is comparative."""
    rng = np.random.default_rng(6)
    Y = rng.normal(0.0, 1e-3, size=(12, collinear_sensitivity.shape[0]))
    config = pse.ScoreConfig(lasso_alpha=1e-8, lasso_max_iter=5000)

    repaired, _ = pse._score_lasso_repaired(collinear_sensitivity, Y, config)
    descent, _ = pse._score_lasso(collinear_sensitivity, Y, config)
    repaired_violation = pse.lasso_kkt_violation(collinear_sensitivity, Y, repaired, config.lasso_alpha)
    descent_violation = pse.lasso_kkt_violation(collinear_sensitivity, Y, descent, config.lasso_alpha)
    assert np.median(repaired_violation) < np.median(descent_violation)


def test_repaired_nnls_never_falls_back_and_matches_scipy_where_scipy_works() -> None:
    """Same feasible set, same optimum: BVLS differs in route, not in answer."""
    from scipy.optimize import nnls

    rng = np.random.default_rng(7)
    A = rng.normal(size=(15, 8))
    Y = rng.normal(size=(10, 15))

    scores, n_fallback = pse._score_nnls_bvls_exact(A, Y)
    assert n_fallback == 0
    for index, row in enumerate(Y):
        np.testing.assert_allclose(scores[index], np.abs(nnls(A, row)[0]), atol=1e-8)


def test_repaired_nnls_reports_zero_fallback_on_the_collinear_case(collinear_sensitivity: np.ndarray) -> None:
    """The shipped route falls back here; the repaired route has nowhere to fall."""
    rng = np.random.default_rng(8)
    Y = rng.normal(0.0, 1e-3, size=(40, collinear_sensitivity.shape[0]))
    assert pse._score_nnls_bvls_exact(collinear_sensitivity, Y)[1] == 0


def test_nnls_is_scale_equivariant_under_the_repaired_route(collinear_sensitivity: np.ndarray) -> None:
    """NNLS on ``A D^-1`` returns ``D x``, so after unscaling the scores must agree.

    This is the property the BVLS audit leans on to argue that the whole A0-to-C2a
    difference for NNLS is numerical rather than methodological, so it is pinned
    by a test rather than left as an assertion inside a document.
    """
    rng = np.random.default_rng(9)
    Y = rng.normal(0.0, 1e-3, size=(16, collinear_sensitivity.shape[0]))
    raw, _ = pse.score_vectors(
        "nnls_bvls", collinear_sensitivity, Y, pse.ScoreConfig(column_scaling="raw", solver_variant="repaired")
    )
    unit, _ = pse.score_vectors(
        "nnls_bvls", collinear_sensitivity, Y, pse.ScoreConfig(column_scaling="unit", solver_variant="repaired")
    )
    scale = np.maximum(raw.max(axis=1), 1e-30)
    assert np.median(np.max(np.abs(raw - unit), axis=1) / scale) < 1e-6


@pytest.mark.parametrize("method", pse.SCORE_METHODS)
def test_repaired_variant_satisfies_the_score_contract(method: str, toy_sensitivity: np.ndarray) -> None:
    rng = np.random.default_rng(10)
    observations = rng.normal(0.0, 1.0, size=(6, toy_sensitivity.shape[0]))
    config = pse.ScoreConfig(noise_sd=1.0, lasso_alpha=1e-6, solver_variant="repaired")
    magnitudes = np.full(observations.shape[0], 0.5)
    scores, _ = pse.score_vectors(method, toy_sensitivity, observations, config, magnitudes=magnitudes)

    assert scores.shape == (6, toy_sensitivity.shape[1])
    assert np.all(np.isfinite(scores))
    assert np.all(scores >= 0.0)


def test_unknown_solver_variant_is_rejected(toy_sensitivity: np.ndarray) -> None:
    config = pse.ScoreConfig(noise_sd=1.0, solver_variant="nonsense")
    with pytest.raises(ValueError, match="solver_variant"):
        pse.score_vectors("ridge", toy_sensitivity, np.zeros((1, 3)), config)


# --- the diagnostics channel --------------------------------------------------


def test_diagnostics_separate_fallback_from_nonconvergence(collinear_sensitivity: np.ndarray) -> None:
    """The defect this channel exists to prevent: two failure modes, one counter.

    v1 reported an NNLS fallback and a LASSO non-convergence through the same
    field, which is what turned a 15% fallback rate into a published 82% one. The
    two counters must stay distinct.
    """
    rng = np.random.default_rng(11)
    Y = rng.normal(0.0, 1e-3, size=(30, collinear_sensitivity.shape[0]))
    # One coordinate-descent sweep cannot reach stationarity on these columns, which
    # makes the non-convergence counter fire deterministically rather than by luck.
    starved = pse.ScoreConfig(lasso_alpha=1e-9, lasso_max_iter=1)

    _, nnls_diagnostics = pse.score_vectors_with_diagnostics("nnls_bvls", collinear_sensitivity, Y, starved)
    _, lasso_diagnostics = pse.score_vectors_with_diagnostics("lasso", collinear_sensitivity, Y, starved)

    assert nnls_diagnostics["n_unconverged"] == 0, "NNLS has no convergence tolerance to miss"
    assert lasso_diagnostics["n_fallback"] == 0, "LASSO has no fallback branch"
    assert lasso_diagnostics["n_unconverged"] > 0, "a single descent sweep cannot converge here"
    assert np.isfinite(lasso_diagnostics["max_kkt_violation"])

    # And the repaired route empties the counter the shipped one filled.
    _, repaired_diagnostics = pse.score_vectors_with_diagnostics(
        "lasso", collinear_sensitivity, Y, pse.ScoreConfig(lasso_alpha=1e-9, solver_variant="repaired")
    )
    assert repaired_diagnostics["n_unconverged"] == 0
    assert repaired_diagnostics["n_fallback"] == 0


def test_score_vectors_stays_a_drop_in_for_the_v1_signature(toy_sensitivity: np.ndarray) -> None:
    """The compatibility wrapper must return exactly what the shipped runner expects."""
    rng = np.random.default_rng(12)
    observations = rng.normal(0.0, 1.0, size=(5, toy_sensitivity.shape[0]))
    config = pse.ScoreConfig(noise_sd=1.0, lasso_alpha=1e-6)

    scores, count = pse.score_vectors("lasso", toy_sensitivity, observations, config)
    with_diagnostics, diagnostics = pse.score_vectors_with_diagnostics("lasso", toy_sensitivity, observations, config)

    np.testing.assert_array_equal(scores, with_diagnostics)
    assert count == diagnostics["n_fallback_or_unconverged"]
    assert isinstance(count, int)


def test_score_config_records_the_solver_route() -> None:
    """A package must be able to say which route produced it, from its own config."""
    for variant in pse.SOLVER_VARIANTS:
        record = pse.ScoreConfig(solver_variant=variant).as_dict()
        assert record["solver_variant"] == variant
        assert record["solver_variant_note"]
        assert record["kkt_tolerance"] == pse.KKT_TOLERANCE
