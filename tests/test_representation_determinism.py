"""Standing bound on the nonlinear estimator's sensitivity to last-bit input noise.

``estimated_magnitude_m3s`` is *not* bit-deterministic for nonlinear noisy
trials. A one-ULP difference in a single sensor reading moves
``scipy.optimize.least_squares`` onto a different trust-region path -- the inner
solve runs at ``INNER_XTOL = INNER_FTOL = 1e-15`` -- so it terminates at a
different point inside the same tolerance band, and the hydraulic-evaluation
count shifts by a few.

This test therefore asserts the effect is **bounded**, not absent. Asserting
bit-equality here would be asserting something the estimator has never
satisfied, and would fail for a correct implementation. The bound is the claim
worth protecting: the drift must stay far below any reported precision, and it
must never change the decision the study actually reports -- the predicted
candidate.

Measured when this bound was set (2026-09-12, replicate-0 pilot): a single ULP
moved ``q_hat`` by 3.95e-09 relative and changed evaluations 115 -> 114. Across
all 516 rows diffed between the pre-fix and post-fix runs the drift never
exceeded 5.5e-08 of the true magnitude, and no prediction, rank or tie block
differed anywhere. ``DRIFT_TOLERANCE`` sits ~2 orders above the observed figure
so ordinary solver-path variation does not make this test flaky; a regression
that pushes drift to 1e-6 is a real change in the estimator's conditioning and
should fail here.
"""

import numpy as np
from representation_study.arms import arm_layout, cases, consumer_total, study_context
from representation_study.config import CONFIG
from representation_study.noise import NoiseBank
from representation_study.probes import exact_probe
from research_pipeline import nonlinear_estimation as nle

from tests.public_snapshot import requires_packed_noise_package

#: Relative drift in ``q_hat`` allowed from a one-ULP input perturbation.
DRIFT_TOLERANCE = 1e-6

CASE_ID = "s195_PN0520_f0.20"
SIGMA_MM = 0.5
REPLICATE = 0


def _estimate(probe_factory, candidates, matrix, observation, total):
    estimate = nle.exhaustive_nonlinear_estimate(
        probe_factory(), candidates, observation, A_S=matrix,
        max_magnitude=CONFIG.max_magnitude_fraction * total,
        continuity_scale=total, tie_tolerance=CONFIG.nonlinear_tie_tolerance,
    )
    winner = int(estimate.order[0])
    return float(estimate.fits[winner].q_hat), winner, estimate.total_function_evaluations()


@requires_packed_noise_package()
def test_one_ulp_observation_change_stays_bounded_and_decision_preserving():
    context, noise = study_context(), NoiseBank()
    case = next(c for c in cases(context) if c.case_id == CASE_ID)
    sensors, candidates = arm_layout(context, "exact_reduced")
    demands = context.demands["exact_reduced"]["controlled"][case.state_position]
    raw = np.asarray(context.sensitivities["exact_reduced"][case.state_position + 1])
    matrix = raw[:, [records[0] for records in context.equivalence.location_to_records]]

    truth = exact_probe(context.arms["exact_reduced"], demands, sensors,
                        profile="operational", role="truth")
    total = consumer_total(truth.demands)
    magnitude = case.fraction * total
    difference, _ = truth.full_heads(candidates[case.location_index], magnitude)
    observation = difference[truth.sensor_nodes] + noise.vector(case, SIGMA_MM, REPLICATE)

    def search_probe():
        return exact_probe(context.arms["exact_reduced"], demands, sensors,
                           profile="operational", role="search")

    base_q, base_winner, base_evaluations = _estimate(
        search_probe, candidates, matrix, observation, total)

    bumped = observation.copy()
    bumped[0] = np.nextafter(bumped[0], np.inf)
    bumped_q, bumped_winner, _ = _estimate(search_probe, candidates, matrix, bumped, total)

    assert base_evaluations > 0
    assert base_winner == bumped_winner, "a one-ULP input change must not move the prediction"

    drift = abs(bumped_q - base_q) / abs(base_q)
    assert drift < DRIFT_TOLERANCE, f"one-ULP drift {drift:.3e} exceeds {DRIFT_TOLERANCE:.0e}"
    assert abs(bumped_q - base_q) / magnitude < DRIFT_TOLERANCE


@requires_packed_noise_package()
def test_repeated_estimation_of_one_cell_is_reproducible_in_process():
    """The estimator is deterministic for *identical* inputs; only last-bit
    input differences perturb it. This separates genuine nondeterminism (which
    would be a defect) from the input-sensitivity documented above."""
    context, noise = study_context(), NoiseBank()
    case = next(c for c in cases(context) if c.case_id == CASE_ID)
    sensors, candidates = arm_layout(context, "exact_reduced")
    demands = context.demands["exact_reduced"]["controlled"][case.state_position]
    raw = np.asarray(context.sensitivities["exact_reduced"][case.state_position + 1])
    matrix = raw[:, [records[0] for records in context.equivalence.location_to_records]]

    truth = exact_probe(context.arms["exact_reduced"], demands, sensors,
                        profile="operational", role="truth")
    total = consumer_total(truth.demands)
    difference, _ = truth.full_heads(candidates[case.location_index], case.fraction * total)
    observation = difference[truth.sensor_nodes] + noise.vector(case, SIGMA_MM, REPLICATE)

    def search_probe():
        return exact_probe(context.arms["exact_reduced"], demands, sensors,
                           profile="operational", role="search")

    first = _estimate(search_probe, candidates, matrix, observation, total)
    second = _estimate(search_probe, candidates, matrix, observation, total)
    assert first == second
