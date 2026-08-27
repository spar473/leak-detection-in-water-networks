"""Contract tests for the Phase 2B estimator-correctness layer.

Every assertion here was derived by hand from the definition of the quantity
before the code was run, and the toy matrices are small enough that the expected
answers can be checked on paper. A validation layer that is only ever exercised
against the real network proves that it is self-consistent, not that it is right.

The ridge test is the one with a standing obligation attached: it pins the
agreement between the shipped normal-equations route and the SVD reference at the
frozen benchmark alpha, and pins the alpha at which that agreement breaks down.
If a future selection grid reaches into the broken region, this test is what
turns that into a failure rather than a silent inaccuracy.
"""

from __future__ import annotations

import numpy as np
import pytest
from research_pipeline import estimator_validation as ev
from research_pipeline import point_set_estimation as pse

# --- optimal face -------------------------------------------------------------


def test_extreme_ray_column_has_a_unique_nnls_optimum() -> None:
    """Two orthogonal columns: neither is in the cone of the other."""
    A = np.array([[1.0, 0.0], [0.0, 1.0]])
    y = 3.0 * A[:, 0]
    face = ev.optimal_face(A, y, true_index=0)
    assert face["admissible_support_size"] == 1
    assert face["face_dimension"] == 0
    assert face["max_mass"][0] == pytest.approx(3.0)
    assert face["min_mass"][0] == pytest.approx(3.0)
    assert ev.is_extreme_ray(A, 0)["is_extreme_ray"] is True


def test_conically_dependent_column_has_a_non_trivial_optimal_face() -> None:
    """``a_2 = a_0 + a_1`` puts column 2 strictly inside the cone of the others.

    The optimum for ``y = a_2`` is then the segment from ``e_2`` to ``e_0 + e_1``,
    so the true node's admissible mass runs the whole way from 0 to 1 while every
    point on the segment reconstructs ``y`` exactly.
    """
    A = np.array([[1.0, 0.0, 1.0], [0.0, 1.0, 1.0]])
    y = A[:, 2]
    face = ev.optimal_face(A, y, true_index=2)
    assert face["admissible_support_size"] == 3
    assert face["face_dimension"] == 1
    assert face["max_mass"][2] == pytest.approx(1.0)
    assert face["min_mass"][2] == pytest.approx(0.0, abs=1e-12)
    assert ev.is_extreme_ray(A, 2)["is_extreme_ray"] is False
    assert ev.is_extreme_ray(A, 0)["is_extreme_ray"] is True


def test_null_space_direction_leaves_the_reconstruction_unchanged() -> None:
    A = np.array([[1.0, 0.0, 1.0], [0.0, 1.0, 1.0]])
    directions = ev.null_space_directions(A, np.array([0, 1, 2]))
    assert directions.shape[0] == 1
    assert np.linalg.norm(A @ directions[0]) < 1e-12


def test_duplicated_columns_are_rank_one_at_the_declared_tolerance() -> None:
    """A twin pair separated by numerical dust must not be reported as rank 2.

    This is the failure NumPy's default cut-off produces on the real Jacobian: the
    structurally equivalent columns differ at ``1e-13`` relative, which is above
    the machine-precision threshold and below the measured numerical floor.
    """
    base = np.array([1.0, 2.0, 3.0])
    # A *non-parallel* perturbation, as finite differencing produces: rescaling a
    # column keeps it exactly parallel and would not reproduce the situation.
    twin = base + np.array([1e-13, -2e-13, 1e-13])
    A = np.column_stack([base, twin])
    directions = ev.null_space_directions(A, np.array([0, 1]))
    assert directions.shape[0] == 1
    assert np.linalg.matrix_rank(A) == 2  # machine precision disagrees, as expected


# --- NNLS optimality ----------------------------------------------------------


def test_nnls_optimality_accepts_the_exact_solution() -> None:
    A = np.array([[1.0, 0.0], [0.0, 1.0]])
    y = np.array([2.0, 3.0])
    report = ev.nnls_optimality(A, y, np.array([2.0, 3.0]))
    assert report["objective"] == pytest.approx(0.0)
    assert report["feasibility_violation"] == pytest.approx(0.0)
    assert report["kkt_violation"] < 1e-14


def test_nnls_optimality_flags_an_infeasible_point() -> None:
    A = np.array([[1.0, 0.0], [0.0, 1.0]])
    y = np.array([2.0, 3.0])
    report = ev.nnls_optimality(A, y, np.array([2.0, -1.0]))
    assert report["feasibility_violation"] == pytest.approx(1.0)


def test_nnls_optimality_flags_a_dual_infeasible_point() -> None:
    """``x = 0`` when ``A^T y > 0`` violates stationarity, not feasibility."""
    A = np.array([[1.0, 0.0], [0.0, 1.0]])
    y = np.array([2.0, 3.0])
    report = ev.nnls_optimality(A, y, np.zeros(2))
    assert report["feasibility_violation"] == pytest.approx(0.0)
    assert report["dual_violation"] == pytest.approx(1.0)


def test_nnls_and_bvls_agree_on_a_well_posed_problem() -> None:
    rng = np.random.default_rng(20260815)
    A = rng.random((8, 4)) + 0.5
    x = np.array([1.0, 0.0, 2.0, 0.0])
    y = A @ x
    nnls = ev.solve_nnls(A, y)
    bvls = ev.solve_bvls(A, y)
    assert nnls["status"] == "converged"
    assert bvls["status"] == "converged"
    assert np.allclose(nnls["x"], bvls["x"], atol=1e-9)


# --- support and scaling ------------------------------------------------------


def test_support_is_invariant_under_column_rescaling() -> None:
    """The relative support rule must not depend on the parameterisation.

    Raw and unit coefficients differ by four orders of magnitude on the real
    network; an absolute threshold would report different supports for the same
    solution.
    """
    x = np.array([1.0, 1e-12, 0.4, 0.0])
    assert ev.support_of(x).tolist() == [0, 2]
    assert ev.support_of(x * 1e-8).tolist() == [0, 2]


def test_concentration_matches_hand_computed_values() -> None:
    report = ev.concentration(np.array([3.0, 1.0, 0.0, 0.0]))
    assert report["top1_mass_fraction"] == pytest.approx(0.75)
    assert report["top3_mass_fraction"] == pytest.approx(1.0)
    assert report["participation_ratio"] == pytest.approx(1.0 / (0.75**2 + 0.25**2))


# --- ranking agreement --------------------------------------------------------


def test_ranking_agreement_ignores_tie_ordering() -> None:
    """Exactly tied candidates ordered differently are not a disagreement."""
    scores = np.array([1.0, 1.0, 0.5])
    reference = np.array([1.0, 1.0 - 1e-15, 0.5])
    report = ev.ranking_agreement(scores, reference)
    assert report["ranking_equivalent_up_to_ties"] is True
    assert report["n_discordant_pairs"] == 0
    assert report["top1_set_matches"] is True


def test_ranking_agreement_catches_a_genuine_inversion() -> None:
    report = ev.ranking_agreement(np.array([1.0, 0.5]), np.array([0.5, 1.0]))
    assert report["ranking_equivalent_up_to_ties"] is False
    assert report["n_discordant_pairs"] == 1


def test_ranking_agreement_handles_a_lower_is_better_reference() -> None:
    objective = np.array([0.0, 1.0, 2.0])
    score = np.array([2.0, 1.0, 0.0])
    report = ev.ranking_agreement(score, objective, higher_is_better=False)
    assert report["ranking_equivalent_up_to_ties"] is True


# --- nearest signature --------------------------------------------------------


def test_nearest_signature_score_is_cosine_squared_times_observation_energy() -> None:
    """The identity the shipped score is claimed to satisfy, checked directly."""
    rng = np.random.default_rng(20260814)
    A = rng.random((6, 5)) + 0.2
    y = A[:, 2] * 3.0
    sigma = 1e-4
    score = ev.nearest_signature_production(A, y, sigma)
    cosine = ev.positive_part_cosine(A, y)
    identity = cosine**2 * (np.linalg.norm(y / sigma) ** 2)
    assert np.allclose(score, identity, rtol=1e-12)
    assert ev.ranking_agreement(score, cosine)["ranking_equivalent_up_to_ties"] is True


def test_nearest_signature_reimplementation_matches_the_shipped_route() -> None:
    from research_pipeline.pilot_evaluation import localise_nearest_signature

    rng = np.random.default_rng(7)
    A = rng.random((6, 5)) + 0.2
    y = A[:, 1] * 2.0
    shipped = np.asarray(localise_nearest_signature(A, y[None, :], 1e-4))[0]
    assert np.allclose(shipped, ev.nearest_signature_production(A, y, 1e-4), rtol=0, atol=0)


# --- oracle -------------------------------------------------------------------


def test_oracle_objective_is_zero_at_the_true_node_on_exact_data() -> None:
    rng = np.random.default_rng(11)
    A = rng.random((6, 5)) + 0.2
    q = 2.5
    y = q * A[:, 3]
    objective, score = ev.oracle_matched_filter(A, y, q)
    assert objective[3] == pytest.approx(0.0, abs=1e-24)
    assert int(np.argmin(objective)) == 3
    assert int(np.argmax(score)) == 3


def test_oracle_reimplementation_matches_the_shipped_score() -> None:
    rng = np.random.default_rng(13)
    A = rng.random((6, 5)) + 0.2
    q = 1.7
    y = q * A[:, 0]
    shipped = np.asarray(pse._score_oracle_ml(A, y[None, :], np.array([q])))[0]
    _, reference = ev.oracle_matched_filter(A, y, q)
    assert np.allclose(shipped, reference, rtol=0, atol=0)


# --- ridge --------------------------------------------------------------------


def test_ridge_svd_and_normal_equations_agree_on_a_well_conditioned_problem() -> None:
    rng = np.random.default_rng(20260816)
    A = rng.random((10, 4)) + 0.5
    y = rng.random(10)
    alpha = 1e-2
    assert np.allclose(
        ev.ridge_normal_equations(A, y, alpha), ev.ridge_svd(A, y, alpha), rtol=1e-10
    )


def test_ridge_svd_solves_the_tikhonov_normal_equations_exactly() -> None:
    """The SVD filter factors *are* the Tikhonov solution, not an approximation."""
    rng = np.random.default_rng(3)
    A = rng.random((10, 4)) + 0.5
    y = rng.random(10)
    alpha = 0.37
    x = ev.ridge_svd(A, y, alpha)
    residual = (A.T @ A + alpha * np.eye(4)) @ x - A.T @ y
    assert np.max(np.abs(residual)) < 1e-12


def test_ridge_alpha_absolute_matches_the_production_parameterisation() -> None:
    rng = np.random.default_rng(5)
    A = rng.random((10, 4)) + 0.5
    gram = A.T @ A
    assert ev.ridge_alpha_absolute(A, 1e-3) == pytest.approx(
        1e-3 * np.trace(gram) / gram.shape[0]
    )


@pytest.mark.parametrize("scaling", ["raw", "unit"])
def test_ridge_normal_equations_are_trustworthy_at_the_frozen_alpha(scaling: str) -> None:
    """Regression guard on the Phase 2B ridge finding.

    Measured on the validated Jacobian: at the frozen benchmark alpha the two
    routes agree to better than ``1e-9`` relative, and the agreement degrades as
    alpha falls because forming ``A^T A`` squares the condition number. The
    threshold below is loose enough to survive a platform change and tight enough
    to fail if the locked alpha is ever moved into the region where the shipped
    route stops being accurate.
    """
    rng = np.random.default_rng(20260815)
    # A stand-in with this network's defining feature: rank 12 in 44 columns, with
    # column norms spanning four orders of magnitude.
    basis = rng.random((12, 12)) + 0.5
    mixing = rng.random((12, 44)) + 0.1
    A = basis @ mixing
    A = A * np.logspace(-1.0, 3.0, 44)
    A_fit, _ = pse.scale_columns(A, scaling)
    y = A[:, 7] * 7e-5

    frozen = ev.ridge_alpha_absolute(A_fit, ev.FROZEN_RIDGE_ALPHA_RELATIVE[scaling])
    x_normal = ev.ridge_normal_equations(A_fit, y, frozen)
    x_svd = ev.ridge_svd(A_fit, y, frozen)
    relative = np.max(np.abs(x_normal - x_svd)) / np.max(np.abs(x_svd))
    assert relative < 1e-6, (
        f"normal equations and the SVD reference disagree by {relative:.2e} at the frozen "
        f"{scaling} alpha; the shipped route must be replaced by ridge_svd if this fires"
    )


def test_ridge_normal_equations_degrade_at_a_small_alpha() -> None:
    """The finding this phase actually reports, pinned so it cannot be forgotten.

    The shipped route is accurate where the benchmark uses it and inaccurate
    several orders below, which is inside the hyperparameter *search* grid even
    though it is not where the search landed.
    """
    rng = np.random.default_rng(20260815)
    basis = rng.random((12, 12)) + 0.5
    mixing = rng.random((12, 44)) + 0.1
    A = (basis @ mixing) * np.logspace(-1.0, 3.0, 44)
    y = A[:, 7] * 7e-5

    tiny = ev.ridge_alpha_absolute(A, 1e-12)
    relative = np.max(
        np.abs(ev.ridge_normal_equations(A, y, tiny) - ev.ridge_svd(A, y, tiny))
    ) / np.max(np.abs(ev.ridge_svd(A, y, tiny)))
    assert relative > 1e-9


# --- taxonomy -----------------------------------------------------------------


def test_accuracy_views_condition_on_the_right_rows() -> None:
    import pandas as pd

    taxonomy = pd.DataFrame(
        {
            "node": [1, 2, 3, 4],
            "is_structural_singleton": [False, True, True, True],
            "identifiability_tier": [
                "structural_equivalent",
                "noise_equivalent",
                "separable",
                "separable",
            ],
        }
    )
    frame = pd.DataFrame(
        {
            "true_node": [1, 2, 3, 4],
            "exact_correct": [False, False, True, True],
            "degeneracy_aware_correct": [True, False, True, True],
            "true_node_rank": [1, 5, 1, 1],
            "converged": [True, True, True, False],
        }
    )
    views = ev.accuracy_views(frame, taxonomy, converged_column="converged")
    assert views["raw_exact_accuracy"] == pytest.approx(0.5)
    assert views["degeneracy_aware_accuracy"] == pytest.approx(0.75)
    assert views["singleton_conditioned_accuracy"] == pytest.approx(2.0 / 3.0)
    assert views["separable_conditioned_accuracy"] == pytest.approx(1.0)
    assert views["n_converged_cases"] == 3
    assert views["raw_exact_accuracy_converged_only"] == pytest.approx(1.0 / 3.0)
