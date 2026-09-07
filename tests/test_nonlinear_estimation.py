"""Contract tests for the Phase 3 exhaustive nonlinear estimator.

The estimator's own gate runs against the real hydraulic model, where the right
answer is known but the machinery producing it is not independently checkable
inside a unit test. These tests therefore use a *toy* forward model whose answers
were worked out from its definition before the code was run:

    response_i(q) = C[i, j] * q ** 0.54

which is nonlinear in ``q`` with the Hazen-Williams-like exponent, strictly
increasing, and has an objective ``||y - f(q e_j)||^2`` that is unimodal with a
single interior minimum. That is enough to exercise every part of the estimator
-- the inner fit, the exhaustive sweep, the tie contract, the seeded selection
and the independent scan -- against answers that are known analytically.

The tie-contract tests are the ones worth reading closely. Phase 2A's tolerance
exists so that candidates the solver cannot order are not ordered by floating
point, and the two properties that has to deliver pull in opposite directions:
indistinguishable candidates must be grouped, and distinguishable ones must not
be swept into the same group by a chain of small steps.
"""

from __future__ import annotations

import numpy as np
import pytest
from research_pipeline import nonlinear_estimation as nle


class ToyProbe:
    """A deliberately simple nonlinear forward model with a known answer."""

    def __init__(self, coefficients: np.ndarray, sensor_nodes: list[int], exponent: float = 0.54):
        self.coefficients = np.asarray(coefficients, dtype=float)
        self.sensor_nodes = list(sensor_nodes)
        self.exponent = float(exponent)
        self.solver = type("Solver", (), {"tolerance": 1e-3, "num_nodes": self.coefficients.shape[1]})()
        self.calls = 0

    def full_heads(self, node: int, magnitude: float):
        self.calls += 1
        response = self.coefficients[:, int(node)] * (max(float(magnitude), 0.0) ** self.exponent)
        full = np.zeros(max(self.sensor_nodes) + 1, dtype=float)
        full[self.sensor_nodes] = response
        return full, {"converged": True, "residual": 1e-17}

    def response(self, node: int, magnitude: float) -> np.ndarray:
        full, _ = self.full_heads(node, magnitude)
        return full[self.sensor_nodes]


@pytest.fixture
def toy() -> ToyProbe:
    rng = np.random.default_rng(20260828)
    coefficients = rng.random((4, 6)) + 0.5
    # Columns 2 and 3 are made exactly identical, standing in for a structural
    # twin pair: no estimator can separate them and the tie contract must say so.
    coefficients[:, 3] = coefficients[:, 2]
    return ToyProbe(coefficients, sensor_nodes=[0, 1, 2, 3])


# --- the tie contract ----------------------------------------------------------


def test_tie_blocks_group_indistinguishable_candidates() -> None:
    values = np.array([1e-16, 5e-17, 2e-3, 2e-3 + 1e-12, 0.5])
    _, blocks = nle.rank_with_tie_blocks(values)
    assert blocks.tolist() == [0, 0, 1, 1, 2]


def test_tie_blocks_do_not_chain_across_the_tolerance() -> None:
    """A staircase of sub-tolerance steps must not merge into one block.

    Each step is half the tolerance, so a single-linkage rule would put all
    twenty candidates in one block spanning ten times the tolerance and declare
    plainly distinguishable candidates tied. Anchoring on the block's own minimum
    prevents that.
    """
    staircase = np.arange(20) * (nle.NONLINEAR_TIE_TOLERANCE / 2.0)
    _, blocks = nle.rank_with_tie_blocks(staircase)
    assert blocks.max() >= 5
    for block in range(blocks.max() + 1):
        members = staircase[blocks == block]
        assert members.max() - members.min() <= nle.NONLINEAR_TIE_TOLERANCE


def test_tie_block_zero_is_the_winning_set() -> None:
    values = np.array([0.7, 1e-15, 0.2, 3e-16])
    order, blocks = nle.rank_with_tie_blocks(values)
    assert blocks[1] == 0 and blocks[3] == 0
    assert blocks[order[0]] == 0
    assert set(np.flatnonzero(blocks == 0).tolist()) == {1, 3}


def test_tie_block_respects_classes_detects_a_split_class() -> None:
    candidates = [1, 5, 2]
    fold = {1: 1, 5: 1, 2: 2}
    assert nle.tie_block_respects_classes(np.array([0, 1]), candidates, fold) is True
    assert nle.tie_block_respects_classes(np.array([0]), candidates, fold) is False
    assert nle.tie_block_respects_classes(np.array([2]), candidates, fold) is True


def test_seeded_selection_stays_inside_the_tie_set_and_is_uniform(toy: ToyProbe) -> None:
    observation = toy.response(2, 3.0)
    estimate = nle.exhaustive_nonlinear_estimate(toy, [0, 1, 2, 3, 4, 5], observation)
    tied = {int(estimate.candidates[int(i)]) for i in estimate.tie_set}
    assert tied == {2, 3}

    choices = [
        nle.seeded_prediction(estimate, np.random.default_rng(seed))[0] for seed in range(400)
    ]
    assert set(choices) == {2, 3}
    share = choices.count(2) / len(choices)
    assert 0.4 < share < 0.6
    # Same seed, same answer.
    first = nle.seeded_prediction(estimate, np.random.default_rng(11))[0]
    assert nle.seeded_prediction(estimate, np.random.default_rng(11))[0] == first


# --- the estimator ------------------------------------------------------------


def test_exhaustive_estimate_recovers_node_and_magnitude(toy: ToyProbe) -> None:
    observation = toy.response(4, 2.5)
    estimate = nle.exhaustive_nonlinear_estimate(toy, [0, 1, 2, 3, 4, 5], observation)
    assert len(estimate.fits) == 6, "every candidate must be fitted -- no shortlist"
    best = int(estimate.order[0])
    assert estimate.candidates[best] == 4
    assert estimate.fits[best].q_hat == pytest.approx(2.5, rel=1e-8)
    assert estimate.fits[best].relative_residual < 1e-12


def test_every_candidate_is_fitted_even_when_hopeless(toy: ToyProbe) -> None:
    """A candidate that cannot explain the observation still gets a fit and a row."""
    observation = toy.response(0, 1.0)
    estimate = nle.exhaustive_nonlinear_estimate(toy, [0, 1, 2, 3, 4, 5], observation)
    assert all(fit.n_function_evaluations > 0 for fit in estimate.fits)
    assert np.all(np.isfinite(estimate.relative_residuals))
    assert np.all(np.asarray([fit.q_hat for fit in estimate.fits]) >= 0.0)


def test_margin_is_measured_to_the_next_distinguishable_candidate(toy: ToyProbe) -> None:
    """With an exact twin present, the margin must skip it, not report ~0."""
    observation = toy.response(2, 3.0)
    estimate = nle.exhaustive_nonlinear_estimate(toy, [0, 1, 2, 3, 4, 5], observation)
    second_best = float(np.sort(estimate.relative_residuals)[1])
    assert second_best - estimate.best_relative_residual < nle.NONLINEAR_TIE_TOLERANCE
    assert estimate.margin_to_next_distinguishable() > 1e-3


def test_linear_start_is_only_a_start_not_a_filter(toy: ToyProbe) -> None:
    """Running with no linear start at all must give the same answer."""
    observation = toy.response(4, 2.5)
    linear = np.array([toy.coefficients[:, j] for j in range(6)]).T
    with_start = nle.exhaustive_nonlinear_estimate(
        toy, [0, 1, 2, 3, 4, 5], observation, A_S=linear
    )
    without = nle.exhaustive_nonlinear_estimate(
        toy, [0, 1, 2, 3, 4, 5], observation, A_S=None, default_start=0.0
    )
    assert len(with_start.fits) == len(without.fits) == 6
    assert int(with_start.order[0]) == int(without.order[0])
    assert without.fits[int(without.order[0])].q_hat == pytest.approx(2.5, rel=1e-6)


def test_linear_start_magnitudes_are_non_negative_least_squares_amplitudes() -> None:
    A = np.array([[1.0, 0.0], [0.0, 1.0]])
    starts = nle.linear_start_magnitudes(A, np.array([2.0, -3.0]))
    assert starts[0] == pytest.approx(2.0)
    assert starts[1] == pytest.approx(0.0), "a negative amplitude must clip, not pass through"


def test_hydraulic_convergence_is_judged_on_the_residual() -> None:
    """The flag and the residual are counted separately, and the residual rules.

    At the validated ``root_tolerance`` the solver's flag is pessimistic -- MINPACK
    reports ``xtol is too small`` on solves whose residual is at machine precision
    -- so a fit must not be discarded on the flag alone.
    """

    class FlagPessimisticProbe(ToyProbe):
        def full_heads(self, node: int, magnitude: float):
            full, solution = super().full_heads(node, magnitude)
            return full, {"converged": False, "residual": 5e-17}

    probe = FlagPessimisticProbe(np.eye(2), sensor_nodes=[0, 1])
    fit = nle.fit_candidate(probe, 0, 0, probe.response(0, 1.0), 1.0)
    assert fit.n_hydraulic_flag_failures == fit.n_function_evaluations
    assert fit.n_hydraulic_residual_failures == 0
    assert fit.final_solve_converged_by_residual is True
    assert fit.max_hydraulic_residual == pytest.approx(5e-17)


# --- independent validation of the inner solve ---------------------------------


def test_scan_and_optimiser_find_the_same_minimum(toy: ToyProbe) -> None:
    observation = toy.response(4, 2.5)
    grid = np.linspace(0.0, 6.0, 61)
    values = nle.magnitude_scan(toy, 4, observation, grid)
    q_star, objective = nle.refine_scan_minimum(toy, 4, observation, grid, values)
    fit = nle.fit_candidate(toy, 4, 4, observation, 1.0)
    assert q_star == pytest.approx(2.5, rel=1e-6)
    assert fit.q_hat == pytest.approx(q_star, rel=1e-6)
    assert objective < 1e-20


def test_scan_shares_no_code_with_the_optimiser(toy: ToyProbe) -> None:
    """The scan must be an independent evaluation, not a re-read of a cached fit."""
    before = toy.calls
    nle.magnitude_scan(toy, 1, toy.response(1, 1.0), [0.5, 1.0, 1.5])
    assert toy.calls - before == 4  # one for the observation, three for the grid
