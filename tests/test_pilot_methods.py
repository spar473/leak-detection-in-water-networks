"""Unit tests for the sensor-placement rejection-pilot objectives.

Every assertion here is checked against the hand-computable fixture in
``tests/pilot_fixtures.py`` or against a brute-force reference implementation, so
a failure indicates a real behavioural change rather than a tolerance drift.
"""

from __future__ import annotations

import numpy as np
from research_pipeline.pilot_masks import (  # noqa: E402
    DEFAULT_SOURCE_REFERENCE_NODE,
    CandidateMasks,
    build_default_masks,
)
from research_pipeline.pilot_objectives import (  # noqa: E402
    amplitude_adjusted_distance_matrix,
    averaged_coherence_statistics,
    averaged_logdet_information,
    averaged_soft_min_separation,
    coherence_statistics,
    compute_amplitude_adjusted_distance,
    default_separation_scale,
    logdet_information,
    nearest_competitor_index,
    nearest_competitor_separation,
    soft_min,
    whiten_columns,
)
from research_pipeline.pilot_state_generator import (  # noqa: E402
    PilotStateConfig,
    generate_states,
)
from research_pipeline.sensor_placement import (  # noqa: E402
    choose_d_optimal,
    choose_min_max_coherence,
    choose_min_mean_coherence,
    choose_nearest_competitor,
)

from tests.pilot_fixtures import (  # noqa: E402
    TOY_AMPLITUDE_SCALED_COLUMNS,
    TOY_DUPLICATE_SENSOR_ROWS,
    TOY_IDENTICAL_COLUMNS,
    TOY_NUM_NODES,
    toy_masks,
    toy_multi_state_matrices,
    toy_sensitivity_matrix,
    toy_water_network,
)


def _brute_force_directed_distance(a_j: np.ndarray, a_k: np.ndarray, grid: int = 200001, alpha_max: float = 20.0) -> float:
    """Reference implementation: dense grid search over the non-negative amplitude."""
    alphas = np.linspace(0.0, alpha_max, grid)
    residuals = a_j[None, :] - alphas[:, None] * a_k[None, :]
    return float(np.min(np.sum(residuals**2, axis=1)))


def _brute_force_symmetric_distance(a_j: np.ndarray, a_k: np.ndarray) -> float:
    return min(_brute_force_directed_distance(a_j, a_k), _brute_force_directed_distance(a_k, a_j))


# --- Step 1: candidate masks -------------------------------------------------


def test_default_source_node_matches_sensor_placement_policy() -> None:
    """pilot_masks intentionally does not import sensor_placement; keep them in sync."""
    from research_pipeline.sensor_placement import FIXED_SOURCE_REFERENCE_NODE

    assert DEFAULT_SOURCE_REFERENCE_NODE == FIXED_SOURCE_REFERENCE_NODE


def test_default_masks_exclude_source_node_from_both_masks() -> None:
    masks = build_default_masks(TOY_NUM_NODES)

    assert not masks.leak_candidate_mask[DEFAULT_SOURCE_REFERENCE_NODE]
    assert not masks.sensor_candidate_mask[DEFAULT_SOURCE_REFERENCE_NODE]
    assert masks.n_leak_candidates == TOY_NUM_NODES - 1
    assert masks.n_sensor_candidates == TOY_NUM_NODES - 1


def test_masks_are_independent_not_inferred_from_each_other() -> None:
    """A node may be measurable without being a leak candidate, and vice versa."""
    masks = build_default_masks(
        6,
        leak_candidate_indices=[1, 2, 3],
        sensor_candidate_indices=[3, 4, 5],
    )

    assert masks.leak_candidate_indices() == [1, 2, 3]
    assert masks.sensor_candidate_indices() == [3, 4, 5]
    assert masks.n_leak_candidates == 3
    assert masks.n_sensor_candidates == 3


def test_explicit_indices_still_drop_the_source_node() -> None:
    masks = build_default_masks(
        5,
        leak_candidate_indices=[0, 1, 2],
        sensor_candidate_indices=[0, 4],
    )

    assert masks.leak_candidate_indices() == [1, 2]
    assert masks.sensor_candidate_indices() == [4]


def test_provenance_reports_all_three_required_counts() -> None:
    provenance = toy_masks().provenance()

    assert provenance["n_total_nodes"] == TOY_NUM_NODES
    assert provenance["n_leak_candidates"] == TOY_NUM_NODES - 1
    assert provenance["n_sensor_candidates"] == TOY_NUM_NODES - 1
    assert provenance["source_reference_node"] == DEFAULT_SOURCE_REFERENCE_NODE


def test_mask_length_mismatch_is_rejected() -> None:
    try:
        CandidateMasks(
            leak_candidate_mask=np.ones(5, dtype=bool),
            sensor_candidate_mask=np.ones(4, dtype=bool),
        )
    except ValueError as error:
        assert "sensor_candidate_mask" in str(error)
    else:  # pragma: no cover - guard against a silently accepted mismatch
        raise AssertionError("expected a ValueError for mismatched mask lengths")


def test_toy_fixture_has_its_documented_structure() -> None:
    A = toy_sensitivity_matrix()
    identical_a, identical_b = TOY_IDENTICAL_COLUMNS
    scaled_a, scaled_b = TOY_AMPLITUDE_SCALED_COLUMNS
    duplicate_a, duplicate_b = TOY_DUPLICATE_SENSOR_ROWS

    assert np.allclose(A[0, :], 0.0)
    assert np.allclose(A[:, 0], 0.0)
    assert np.allclose(A[:, identical_a], A[:, identical_b])
    assert np.allclose(A[duplicate_a, :], A[duplicate_b, :])
    # Columns 4 and 5 are scalar multiples for sensor 3 alone but not for {3, 5}.
    assert np.allclose(A[[3], scaled_b], 2.0 * A[[3], scaled_a])
    assert not np.allclose(A[[3, 5], scaled_b], 2.0 * A[[3, 5], scaled_a])


# --- Step 2: amplitude-adjusted nearest-competitor distance ------------------


def test_amplitude_adjusted_distance_matches_brute_force_grid_search() -> None:
    """The closed-form alpha solve must agree with a dense search over alpha >= 0."""
    rng = np.random.default_rng(20260802)
    for _ in range(25):
        a_j = rng.normal(size=5)
        a_k = rng.normal(size=5)

        closed_form = compute_amplitude_adjusted_distance(a_j, a_k)

        assert np.isclose(closed_form, _brute_force_symmetric_distance(a_j, a_k), rtol=1e-6, atol=1e-9)


def test_amplitude_adjusted_distance_handles_the_clipped_alpha_branch() -> None:
    """Anti-correlated signatures drive the unconstrained optimum negative."""
    a_j = np.array([1.0, 0.0])
    a_k = np.array([-1.0, 0.0])

    # alpha* = -1 is infeasible, so the constrained optimum is alpha = 0.
    assert np.isclose(compute_amplitude_adjusted_distance(a_j, a_k), 1.0)
    assert np.isclose(compute_amplitude_adjusted_distance(a_j, a_k), _brute_force_symmetric_distance(a_j, a_k))


def test_amplitude_scaled_columns_are_indistinguishable_but_naive_distance_hides_it() -> None:
    """The exact pathology the amplitude adjustment exists to catch."""
    A = toy_sensitivity_matrix()
    scaled_a, scaled_b = TOY_AMPLITUDE_SCALED_COLUMNS
    single_sensor = whiten_columns(A[[3], :], 1.0)

    amplitude_adjusted = compute_amplitude_adjusted_distance(single_sensor[:, scaled_a], single_sensor[:, scaled_b])
    naive_equal_amplitude = float(np.sum((single_sensor[:, scaled_a] - single_sensor[:, scaled_b]) ** 2))

    assert np.isclose(amplitude_adjusted, 0.0)
    assert np.isclose(naive_equal_amplitude, 1.0)


def test_adding_a_sensor_breaks_the_amplitude_degeneracy() -> None:
    A = toy_sensitivity_matrix()
    scaled_a, scaled_b = TOY_AMPLITUDE_SCALED_COLUMNS
    two_sensors = whiten_columns(A[[3, 5], :], 1.0)

    distance = compute_amplitude_adjusted_distance(two_sensors[:, scaled_a], two_sensors[:, scaled_b])

    assert distance > 0.5


def test_identical_columns_stay_at_zero_distance_under_every_subset() -> None:
    A = toy_sensitivity_matrix()
    identical_a, identical_b = TOY_IDENTICAL_COLUMNS

    for rows in ([1], [1, 2], [1, 2, 3], [1, 2, 3, 4, 5]):
        whitened = whiten_columns(A[rows, :], 1.0)
        assert np.isclose(
            compute_amplitude_adjusted_distance(whitened[:, identical_a], whitened[:, identical_b]),
            0.0,
        )


def test_distance_is_symmetric_and_zero_on_the_diagonal() -> None:
    A = toy_sensitivity_matrix()
    whitened = whiten_columns(A[[1, 2, 3, 5], :], 1.0)

    matrix = amplitude_adjusted_distance_matrix(whitened, candidate_columns=[1, 2, 3, 4, 5])

    assert np.allclose(matrix, matrix.T)
    assert np.allclose(np.diag(matrix), 0.0)
    assert np.all(matrix >= 0.0)


def test_distance_matrix_agrees_with_the_pairwise_helper() -> None:
    """The vectorised matrix path and the scalar helper must not drift apart."""
    rng = np.random.default_rng(7)
    signatures = rng.normal(size=(4, 6))

    matrix = amplitude_adjusted_distance_matrix(signatures)

    for j in range(6):
        for k in range(6):
            if j == k:
                continue
            expected = compute_amplitude_adjusted_distance(signatures[:, j], signatures[:, k])
            assert np.isclose(matrix[j, k], expected, rtol=1e-9, atol=1e-12)


def test_whitening_rescales_distance_by_the_noise_variance() -> None:
    """Doubling every sensor's noise standard deviation quarters the squared distance."""
    rng = np.random.default_rng(11)
    A_S = rng.normal(size=(3, 4))

    unit = compute_amplitude_adjusted_distance(A_S[:, 0], A_S[:, 1], noise_covariance=1.0)
    noisier = compute_amplitude_adjusted_distance(A_S[:, 0], A_S[:, 1], noise_covariance=4.0)

    assert np.isclose(noisier, unit / 4.0)


def test_nearest_competitor_separation_and_index_identify_the_collinear_pair() -> None:
    A = toy_sensitivity_matrix()
    whitened = whiten_columns(A[[1, 2, 3], :], 1.0)
    candidates = [1, 2, 3, 4, 5]

    separation = nearest_competitor_separation(whitened, candidates)
    nearest = nearest_competitor_index(whitened, candidates)

    # Columns 1 and 2 are identical, so each is the other's zero-distance competitor.
    assert np.isclose(separation[candidates.index(1)], 0.0)
    assert np.isclose(separation[candidates.index(2)], 0.0)
    assert nearest[candidates.index(1)] == candidates.index(2)
    assert nearest[candidates.index(2)] == candidates.index(1)


def test_soft_min_approaches_the_hard_minimum_as_tau_shrinks() -> None:
    values = np.array([0.5, 2.0, 7.0, 3.25])

    assert np.isclose(soft_min(values, tau=0.0), values.min())
    assert soft_min(values, tau=1e-4) < values.min() + 1e-3
    assert soft_min(values, tau=1e-4) > values.min() - 1e-3
    # A larger tau credits the whole distribution, so it sits strictly below the hard min.
    assert soft_min(values, tau=5.0) < values.min()


def test_soft_min_is_numerically_stable_for_large_magnitudes() -> None:
    values = np.array([1e6, 1e6 + 1.0, 1e6 + 2.0])

    result = soft_min(values, tau=0.5)

    assert np.isfinite(result)
    assert abs(result - 1e6) < 1.0


# --- Step 3: coherence objectives -------------------------------------------


TOY_LEAK_COLUMNS = [1, 2, 3, 4, 5]
TOY_SENSOR_CANDIDATES = [1, 2, 3, 4, 5]


def test_max_pairwise_coherence_is_never_below_mean_absolute_coherence() -> None:
    rng = np.random.default_rng(31)
    for _ in range(20):
        signatures = rng.normal(size=(4, 7))

        stats = coherence_statistics(signatures)

        assert stats["max_pairwise_coherence"] >= stats["mean_absolute_coherence"] - 1e-12


def test_identical_columns_force_max_coherence_to_one_under_every_placement() -> None:
    """Columns 1 and 2 are identical, so no sensor choice can separate them.

    This is exactly the pathology a mean statistic hides: the mean falls as
    sensors are added while the max stays pinned at 1.
    """
    A = toy_sensitivity_matrix()

    for rows in ([1, 2, 3], [1, 2, 3, 5], [1, 2, 3, 4, 5]):
        stats = coherence_statistics(whiten_columns(A[rows, :], 1.0), TOY_LEAK_COLUMNS)
        assert np.isclose(stats["max_pairwise_coherence"], 1.0)

    broad = coherence_statistics(whiten_columns(A[[1, 2, 3], :], 1.0), TOY_LEAK_COLUMNS)
    narrow = coherence_statistics(whiten_columns(A[[1, 2, 3, 5], :], 1.0), TOY_LEAK_COLUMNS)
    assert narrow["mean_absolute_coherence"] < broad["mean_absolute_coherence"]


def test_unobservable_columns_are_counted_not_silently_averaged_away() -> None:
    """A single sensor leaves three of the five leak candidates invisible."""
    A = toy_sensitivity_matrix()

    stats = coherence_statistics(whiten_columns(A[[1], :], 1.0), TOY_LEAK_COLUMNS)

    assert stats["n_unobservable_columns"] == 3
    assert stats["n_observable_columns"] == 2


def test_coherence_is_undefined_with_fewer_than_two_observable_columns() -> None:
    A = toy_sensitivity_matrix()

    stats = coherence_statistics(whiten_columns(A[[2], :], 1.0), TOY_LEAK_COLUMNS)

    assert stats["n_observable_columns"] == 1
    assert np.isnan(stats["mean_absolute_coherence"])
    assert np.isnan(stats["max_pairwise_coherence"])


def test_coherence_selection_excludes_the_source_node() -> None:
    A = toy_sensitivity_matrix()
    candidates_including_zero = [0, 1, 2, 3, 4, 5]

    for chooser in (choose_min_mean_coherence, choose_min_max_coherence):
        sensors = chooser(A, candidates_including_zero, 3, 1.0, TOY_LEAK_COLUMNS)
        assert 0 not in sensors
        assert len(sensors) == 3


def test_min_mean_coherence_avoids_the_duplicate_sensor_and_blinds_nothing() -> None:
    """Sensor 4 duplicates sensor 1, so a non-redundant alternative must win."""
    A = toy_sensitivity_matrix()

    sensors = choose_min_mean_coherence(A, TOY_SENSOR_CANDIDATES, 3, 1.0, TOY_LEAK_COLUMNS)

    assert 4 not in sensors
    achieved = coherence_statistics(whiten_columns(A[sensors, :], 1.0), TOY_LEAK_COLUMNS)
    assert achieved["n_unobservable_columns"] == 0


def test_coherence_selection_prefers_observability_over_a_lower_coherence_average() -> None:
    """Dropping a candidate from the average must never register as an improvement."""
    A = toy_sensitivity_matrix()

    sensors = choose_min_mean_coherence(A, TOY_SENSOR_CANDIDATES, 3, 1.0, TOY_LEAK_COLUMNS)
    achieved = coherence_statistics(whiten_columns(A[sensors, :], 1.0), TOY_LEAK_COLUMNS)

    # {3, 5} scores a lower mean coherence purely by blinding columns 1, 2 and 3.
    blinding = coherence_statistics(whiten_columns(A[[3, 5], :], 1.0), TOY_LEAK_COLUMNS)
    assert blinding["n_unobservable_columns"] == 3
    assert achieved["n_unobservable_columns"] == 0


def test_averaged_coherence_matches_single_state_when_all_states_are_equal() -> None:
    A = toy_sensitivity_matrix()
    sensors = [1, 2, 3]

    single = coherence_statistics(whiten_columns(A[sensors, :], 1.0), TOY_LEAK_COLUMNS)
    averaged = averaged_coherence_statistics([A, A, A], sensors, 1.0, TOY_LEAK_COLUMNS)

    assert np.isclose(averaged["mean_absolute_coherence"], single["mean_absolute_coherence"])
    assert np.isclose(averaged["max_pairwise_coherence"], single["max_pairwise_coherence"])


# --- Step 4: six-state averaged log-det -------------------------------------


def _direct_logdet(A_S: np.ndarray, noise_variance: float, prior_variance: float) -> float:
    """Reference implementation using the literal n x n form from the spec."""
    n = A_S.shape[1]
    R_inv = np.eye(A_S.shape[0]) / noise_variance
    prior_root = np.eye(n) * np.sqrt(prior_variance)
    inner = np.eye(n) + prior_root @ A_S.T @ R_inv @ A_S @ prior_root
    sign, logabsdet = np.linalg.slogdet(inner)
    assert sign > 0
    return float(logabsdet)


def test_logdet_singular_value_form_equals_the_direct_n_by_n_determinant() -> None:
    """Sylvester's identity: the cheap m x m evaluation must match the n x n form."""
    rng = np.random.default_rng(101)
    A_S = rng.normal(size=(3, 8))

    for noise_variance, prior_variance in ((1.0, 1.0), (0.25, 4.0), (9.0, 0.5)):
        fast = logdet_information(A_S, noise_variance, prior_variance)
        assert np.isclose(fast, _direct_logdet(A_S, noise_variance, prior_variance), rtol=1e-9, atol=1e-10)


def test_logdet_is_finite_where_literal_d_optimality_is_degenerate() -> None:
    """With 3 sensors and 8 candidates, det(A^T A) is exactly zero but f(S) is not."""
    rng = np.random.default_rng(102)
    A_S = rng.normal(size=(3, 8))

    assert np.isclose(float(np.linalg.det(A_S.T @ A_S)), 0.0)
    assert np.isfinite(logdet_information(A_S, 1.0, 1.0))
    assert logdet_information(A_S, 1.0, 1.0) > 0.0


def test_duplicate_sensor_row_is_rank_deficient_but_still_averages_down_noise() -> None:
    """A repeated sensor adds a zero singular value, yet is not worthless.

    Under independent noise the information matrix gains another ``a a^T`` term,
    so a duplicate is a variance-averaging gain rather than a free lunch or a
    no-op. The objective must reflect that, and the redundancy diagnostic must be
    read as "smaller marginal gain", never as "exactly zero".
    """
    A = toy_sensitivity_matrix()
    duplicate_a, duplicate_b = TOY_DUPLICATE_SENSOR_ROWS

    base = logdet_information(A[[duplicate_a, 2, 3], :], 1.0, 1.0, TOY_LEAK_COLUMNS)
    with_duplicate = logdet_information(A[[duplicate_a, 2, 3, duplicate_b], :], 1.0, 1.0, TOY_LEAK_COLUMNS)
    with_independent = logdet_information(A[[duplicate_a, 2, 3, 5], :], 1.0, 1.0, TOY_LEAK_COLUMNS)

    singular_values = np.linalg.svd(A[[duplicate_a, 2, 3, duplicate_b], :][:, TOY_LEAK_COLUMNS], compute_uv=False)
    assert np.isclose(singular_values[-1], 0.0, atol=1e-12)

    assert with_duplicate > base
    assert with_independent > with_duplicate


def test_independent_sensor_row_strictly_increases_the_objective() -> None:
    A = toy_sensitivity_matrix()

    without = logdet_information(A[[1, 2], :], 1.0, 1.0, TOY_LEAK_COLUMNS)
    with_extra = logdet_information(A[[1, 2, 3], :], 1.0, 1.0, TOY_LEAK_COLUMNS)

    assert with_extra > without + 1e-9


def test_averaged_logdet_uses_every_design_state() -> None:
    """Guards the single-state/multi-state inconsistency: states must all count."""
    sensors = [1, 2, 3]
    states = toy_multi_state_matrices(num_states=6)

    averaged = averaged_logdet_information(states, sensors, 1.0, 1.0, TOY_LEAK_COLUMNS)
    per_state = [logdet_information(state[sensors, :], 1.0, 1.0, TOY_LEAK_COLUMNS) for state in states]

    assert np.isclose(averaged, float(np.mean(per_state)))
    # The states genuinely differ, so the average is not just one state repeated.
    assert max(per_state) - min(per_state) > 1e-6
    assert not np.isclose(averaged, per_state[0])


def test_averaged_logdet_matches_single_state_when_states_are_identical() -> None:
    A = toy_sensitivity_matrix()
    sensors = [1, 2, 3]

    averaged = averaged_logdet_information([A] * 6, sensors, 1.0, 1.0, TOY_LEAK_COLUMNS)
    single = logdet_information(A[sensors, :], 1.0, 1.0, TOY_LEAK_COLUMNS)

    assert np.isclose(averaged, single)


def test_d_optimal_excludes_the_source_node_and_avoids_the_duplicate_sensor() -> None:
    states = toy_multi_state_matrices(num_states=6)
    candidates_including_zero = [0, 1, 2, 3, 4, 5]

    sensors = choose_d_optimal(states, candidates_including_zero, 3, 1.0, 1.0, TOY_LEAK_COLUMNS)

    assert 0 not in sensors
    assert len(sensors) == 3
    # Sensor 4 duplicates sensor 1 and therefore adds zero information.
    assert not {1, 4}.issubset(set(sensors))


def test_d_optimal_is_deterministic() -> None:
    states = toy_multi_state_matrices(num_states=6)

    first = choose_d_optimal(states, TOY_SENSOR_CANDIDATES, 3, 1.0, 1.0, TOY_LEAK_COLUMNS)
    second = choose_d_optimal(states, TOY_SENSOR_CANDIDATES, 3, 1.0, 1.0, TOY_LEAK_COLUMNS)

    assert first == second


# --- Step 5: nearest-competitor separation ----------------------------------


def test_soft_min_discriminates_where_the_hard_minimum_is_pinned_at_zero() -> None:
    """The reason the aggregator is a soft-min rather than a plain min.

    Columns 1 and 2 are identical under every placement, so the hard minimum
    separation is 0 for both candidate layouts and carries no gradient at all.
    The soft-min still prefers the layout that separates the remaining
    candidates.
    """
    A = toy_sensitivity_matrix()

    hard_a = float(np.min(nearest_competitor_separation(whiten_columns(A[[1, 2, 3], :], 1.0), TOY_LEAK_COLUMNS)))
    hard_b = float(np.min(nearest_competitor_separation(whiten_columns(A[[1, 2, 5], :], 1.0), TOY_LEAK_COLUMNS)))
    assert np.isclose(hard_a, 0.0)
    assert np.isclose(hard_b, 0.0)

    soft_a = averaged_soft_min_separation([A], [1, 2, 3], 1.0, 0.25, TOY_LEAK_COLUMNS)
    soft_b = averaged_soft_min_separation([A], [1, 2, 5], 1.0, 0.25, TOY_LEAK_COLUMNS)
    assert soft_b > soft_a


def test_soft_min_separation_approaches_the_hard_minimum_as_tau_shrinks() -> None:
    A = toy_sensitivity_matrix()

    tight = averaged_soft_min_separation([A], [1, 2, 5], 1.0, 1e-4, TOY_LEAK_COLUMNS)
    loose = averaged_soft_min_separation([A], [1, 2, 5], 1.0, 2.0, TOY_LEAK_COLUMNS)

    assert np.isclose(tight, 0.0, atol=1e-3)
    assert loose < tight


def test_separation_scale_makes_tau_transfer_across_signal_magnitudes() -> None:
    """Normalising by the separation scale keeps tau meaningful when A is rescaled."""
    A = toy_sensitivity_matrix()
    factor = 7.0

    unscaled = averaged_soft_min_separation([A], [1, 2, 5], 1.0, 0.5, TOY_LEAK_COLUMNS, separation_scale=1.0)
    rescaled = averaged_soft_min_separation(
        [A * factor], [1, 2, 5], 1.0, 0.5, TOY_LEAK_COLUMNS, separation_scale=factor**2
    )

    assert np.isclose(rescaled, unscaled * factor**2, rtol=1e-9)


def test_averaged_separation_uses_every_design_state() -> None:
    states = toy_multi_state_matrices(num_states=6)
    sensors = [1, 2, 5]

    averaged = averaged_soft_min_separation(states, sensors, 1.0, 0.5, TOY_LEAK_COLUMNS)
    per_state = [averaged_soft_min_separation([state], sensors, 1.0, 0.5, TOY_LEAK_COLUMNS) for state in states]

    assert np.isclose(averaged, float(np.mean(per_state)))
    assert max(per_state) - min(per_state) > 1e-9


def test_nearest_competitor_selection_excludes_the_source_node() -> None:
    states = toy_multi_state_matrices(num_states=6)
    candidates_including_zero = [0, 1, 2, 3, 4, 5]

    sensors = choose_nearest_competitor(states, candidates_including_zero, 3, 1.0, 0.5, TOY_LEAK_COLUMNS)

    assert 0 not in sensors
    assert len(sensors) == 3


def test_nearest_competitor_selection_is_deterministic() -> None:
    states = toy_multi_state_matrices(num_states=6)

    first = choose_nearest_competitor(states, TOY_SENSOR_CANDIDATES, 3, 1.0, 0.5, TOY_LEAK_COLUMNS)
    second = choose_nearest_competitor(states, TOY_SENSOR_CANDIDATES, 3, 1.0, 0.5, TOY_LEAK_COLUMNS)

    assert first == second


def test_default_separation_scale_keeps_tau_live_at_realistic_noise_levels() -> None:
    """Regression: an unnormalised soft-min silently collapses to a hard min.

    Whitened separations scale as (signal/noise)^2, so at a realistic 1e-4 m noise
    level they are ~1e14. Any practical tau is then negligible against them and the
    hyperparameter has no effect at all. The auto-derived scale restores it.
    """
    rng = np.random.default_rng(77)
    state = rng.normal(size=(8, 8)) * 1e3
    state[0, :] = 0.0
    state[:, 0] = 0.0
    candidates = [1, 2, 3, 4, 5, 6, 7]
    leak_columns = [1, 2, 3, 4, 5, 6, 7]
    noise_variance = (1e-4) ** 2

    scale = default_separation_scale([state], candidates, noise_variance, leak_columns)
    assert scale > 1e6

    unnormalised = {
        tuple(choose_nearest_competitor([state], candidates, 3, noise_variance, tau, leak_columns, separation_scale=1.0))
        for tau in (0.05, 1.0, 50.0)
    }
    scores = {
        round(averaged_soft_min_separation([state], [1, 2, 3], noise_variance, tau, leak_columns, scale), 6)
        for tau in (0.05, 1.0, 50.0)
    }

    # Without normalisation every tau produces the identical layout ...
    assert len(unnormalised) == 1
    # ... whereas the normalised objective genuinely responds to tau.
    assert len(scores) == 3


def test_logdet_ranking_is_prior_scale_invariant_at_high_signal_to_noise() -> None:
    """Documents why the prior grid is flat rather than broken.

    When every retained singular value sits far above the noise floor,
    log(1 + s^2 * prior / sigma^2) ~ log(s^2 / sigma^2) + log(prior). Layouts of
    equal size contribute the same number of terms, so the prior adds a constant
    offset and cannot change which layout ranks first.
    """
    rng = np.random.default_rng(88)
    state = rng.normal(size=(8, 8)) * 1e3
    state[0, :] = 0.0
    state[:, 0] = 0.0
    candidates = [1, 2, 3, 4, 5, 6, 7]
    leak_columns = [1, 2, 3, 4, 5, 6, 7]
    noise_variance = (1e-4) ** 2

    layouts = {
        tuple(choose_d_optimal([state], candidates, 3, noise_variance, prior, leak_columns))
        for prior in (0.1, 1.0, 10.0)
    }
    offsets = [
        averaged_logdet_information([state], [1, 2, 3], noise_variance, prior, leak_columns) for prior in (1.0, 10.0)
    ]

    assert len(layouts) == 1
    # The score still moves; it moves by a constant 3 * log(10) for three sensors.
    assert np.isclose(offsets[1] - offsets[0], 3.0 * np.log(10.0), rtol=1e-6)


def test_nearest_competitor_selection_beats_a_blind_layout_on_its_own_objective() -> None:
    """Sanity check that the greedy actually optimises what it claims to."""
    states = toy_multi_state_matrices(num_states=6)

    selected = choose_nearest_competitor(states, TOY_SENSOR_CANDIDATES, 3, 1.0, 0.5, TOY_LEAK_COLUMNS)
    selected_score = averaged_soft_min_separation(states, selected, 1.0, 0.5, TOY_LEAK_COLUMNS)
    duplicate_heavy_score = averaged_soft_min_separation(states, [1, 4, 2], 1.0, 0.5, TOY_LEAK_COLUMNS)

    assert selected_score >= duplicate_heavy_score


# --- Step 7: partitioned state generation -----------------------------------


def _toy_partitions():
    network = toy_water_network()
    masks = build_default_masks(network.num_nodes)
    return generate_states(network, masks, PilotStateConfig(seed=4242))


def test_partitions_have_the_declared_six_six_twelve_shape() -> None:
    partitions = _toy_partitions()

    assert len(partitions.design) == 6
    assert len(partitions.validation) == 6
    assert len(partitions.locked_test) == 12


def test_every_partition_spans_low_medium_and_high_demand_periods() -> None:
    partitions = _toy_partitions()

    for name in ("design", "validation", "locked_test"):
        periods = {state.demand_period for state in getattr(partitions, name)}
        assert periods == {"low", "medium", "high"}


def test_states_carry_independent_spatial_demand_patterns() -> None:
    """Distinct states must not be scalar rescales of a single shared pattern."""
    partitions = _toy_partitions()
    shares = []
    for state in partitions.design:
        demands = np.asarray(state.nominal.demands)[1:]
        shares.append(demands / float(np.sum(demands)))

    assert not np.allclose(shares[0], shares[1])
    assert not np.allclose(shares[0], shares[2])


def test_half_the_locked_test_states_are_model_mismatch() -> None:
    partitions = _toy_partitions()
    mismatch = [state for state in partitions.locked_test if state.is_model_mismatch]
    matched = [state for state in partitions.locked_test if not state.is_model_mismatch]

    assert len(mismatch) == 6
    assert len(matched) == 6
    for state in matched:
        assert np.allclose(np.asarray(state.truth.roughness), np.asarray(state.nominal.roughness))
    for state in mismatch:
        assert not np.allclose(np.asarray(state.truth.roughness), np.asarray(state.nominal.roughness))


def test_design_matrices_differ_across_states() -> None:
    partitions = _toy_partitions()
    matrices = partitions.design_matrices()

    assert len(matrices) == 6
    assert all(np.max(np.abs(matrices[0] - other)) > 0.0 for other in matrices[1:])


def test_state_table_retains_failed_states_in_the_denominator() -> None:
    """Failed states must be logged, not silently resampled away."""
    partitions = _toy_partitions()
    table = partitions.state_table()
    provenance = partitions.provenance()

    assert len(table) == 24
    assert provenance["n_states_attempted"] == 24
    assert provenance["n_states_usable"] + provenance["n_states_failed"] == 24
    assert {"usable", "failure_reason", "baseline_converged"}.issubset(table.columns)


def test_state_provenance_carries_the_required_mask_counts() -> None:
    provenance = _toy_partitions().provenance()

    assert provenance["n_total_nodes"] == 5
    assert provenance["n_leak_candidates"] == 4
    assert provenance["n_sensor_candidates"] == 4
