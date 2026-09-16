"""Adapters over the existing estimators, with shared physical-location scoring."""
import json
import time

import numpy as np
from network_design import localisation_validation as lv
from network_design.build_localisation_validation import SCORE_CONFIG, state_seed
from research_pipeline import nonlinear_estimation as nle
from research_pipeline.packed_comparison import noise_condition_id, stable_rng

from representation_study.arms import consumer_total
from representation_study.config import CONFIG
from representation_study.gates import require
from representation_study.noise import array_hash
from representation_study.results import TrialResult

METHODS = ("linear_nearest_signature", "nonlinear_one_sparse")


def linear_priority_key(case, sigma, replicate):
    # Preserve packed/Phase-8 keys for retained fractions. New 0.01 cases get a
    # distinct case key while reusing only their matched 0.05 noise vector.
    if sigma in (0.0, CONFIG.retained_noise_mm):
        label = str(case.state)
        observation_case = 0 if sigma == 0 else replicate + 1
        row_index = observation_case * 27 + case.source_scenario
    else:
        label = f"{case.state}_extra_noise_{sigma:g}mm"
        row_index = replicate * 27 + case.source_scenario
    if case.fraction == 0.01:
        label += "_magnitude_0p01"
    base = state_seed(label, CONFIG.study_seed + 9)
    return np.asarray(
        [np.uint64(base) * np.uint64(100000) + np.uint64(row_index)],
        dtype=np.uint64,
    )


def linear_priorities(case, sigma, replicate, width):
    return lv.tie_priorities(
        linear_priority_key(case, sigma, replicate), width, CONFIG.linear_tie_seed
    )


def linear_nearest_signature_details(
    *, case, sigma, replicate, observation, matrix, raw_matrix, equivalence,
    candidate_ids,
):
    """Run the production E3 linear scoring and tie-breaking path.

    The returned diagnostics are intentionally richer than ``TrialResult`` so
    an E5 re-run can retain the complete score vector and replay alternate tie
    keys without solving again.
    """
    require(SCORE_CONFIG.noise_sd == CONFIG.linear_noise_sd, "linear_score_constant")
    scores, _ = lv.score_estimator(
        "nearest_signature", raw_matrix, np.asarray(observation)[None, :], SCORE_CONFIG, None
    )
    scores = equivalence.aggregate_scores(scores, "nearest_signature")
    key = linear_priority_key(case, sigma, replicate)
    priorities = lv.tie_priorities(key, len(candidate_ids), CONFIG.linear_tie_seed)
    order, _, near_ties = lv.tolerance_rank_order(scores, priorities)
    order_row = order[0].astype(int)
    winner = int(order_row[0])
    q_hat = float(nle.linear_start_magnitudes(matrix, observation)[winner])
    near_tie_count = int(near_ties[0])
    return {
        "winner": winner,
        "order": order_row,
        "q_hat": q_hat,
        "score_vector": np.asarray(scores[0], dtype=float),
        "tie_priority_key": int(key[0]),
        "tie_priorities": np.asarray(priorities[0], dtype=float),
        "near_ties": near_tie_count,
        "near_tie_candidate_ids": [
            candidate_ids[int(i)] for i in order_row[:near_tie_count]
        ],
    }


def estimate_trial(*, method, probe, candidates, candidate_ids, matrix, raw_matrix, equivalence,
                   case, clean, noise_vector, sigma, replicate, magnitude, experiment,
                   truth_arm, inversion_arm, solver_tolerance_profile, precision_ratio,
                   below_numerical_resolution, hop, distance, verify_probe=None):
    started = time.perf_counter()
    calls_before = probe.solver.n_solver_calls_total
    observation = np.asarray(clean) + noise_vector
    true_location = case.location_index
    if method == METHODS[0]:
        details = linear_nearest_signature_details(
            case=case, sigma=sigma, replicate=replicate,
            observation=observation, matrix=matrix, raw_matrix=raw_matrix,
            equivalence=equivalence, candidate_ids=candidate_ids,
        )
        order = details["order"]
        winner = details["winner"]
        q_hat = details["q_hat"]
        residual = observation - matrix[:, winner] * q_hat
        objective = float(residual @ residual)
        tied = details["near_tie_candidate_ids"]
        evaluations, unacceptable, continuity = 0, 0, None
        unacceptable_ids, true_unacceptable, fallbacks = [], False, 0
    else:
        total = consumer_total(probe.demands)
        estimate = nle.exhaustive_nonlinear_estimate(
            probe, candidates, observation, A_S=matrix,
            max_magnitude=CONFIG.max_magnitude_fraction * total,
            continuity_scale=total, tie_tolerance=CONFIG.nonlinear_tie_tolerance,
        )
        keys = (case.state, case.source_scenario, replicate)
        if sigma not in (0.0, CONFIG.retained_noise_mm):
            keys += (noise_condition_id(sigma),)
        if case.fraction == 0.01:
            keys += ("magnitude_0p01",)
        prediction, tied_nodes = nle.seeded_prediction(estimate, stable_rng(*keys))
        winner = candidates.index(prediction)
        order = estimate.order
        q_hat = float(estimate.fits[winner].q_hat)
        objective = float(estimate.fits[winner].objective)
        tied = [candidate_ids[candidates.index(int(n))] for n in tied_nodes]
        evaluations = estimate.total_function_evaluations()
        unacceptable = estimate.n_unacceptable_fits()
        continuity = estimate.max_relative_continuity()
        fallbacks = estimate.total_bounded_fallbacks()
        # Which candidates, not just how many. This pathology is expected to
        # cluster on low-demand candidates, so the identities are the diagnostic.
        unacceptable_ids = [candidate_ids[fit.candidate_index] for fit in estimate.fits
                            if not fit.hydraulically_acceptable]
        true_unacceptable = not estimate.fits[true_location].hydraulically_acceptable
        # The reported number is the winner's. Re-solve it against the strict
        # solver: a losing candidate resting on a bad solve is a diagnostic, but
        # the fit that is actually reported must be hydraulically sound.
        verifier = probe if verify_probe is None else verify_probe
        _, verified = verifier.full_heads(int(candidates[winner]), max(q_hat, 0.0))
        verified_residual = float(verified.get("residual", np.inf))
        require(np.isfinite(verified_residual)
                and verified_residual / total < nle.RELATIVE_CONTINUITY_TOLERANCE,
                "winning_fit_hydraulics", case_id=case.case_id, sigma=sigma, replicate=replicate,
                winner=candidate_ids[winner], residual=verified_residual,
                relative=verified_residual / total)
    correct = winner == true_location
    error = abs(q_hat - magnitude)
    return TrialResult(
        experiment=experiment, truth_arm=truth_arm, inversion_arm=inversion_arm, case_id=case.case_id,
        state_id=case.state, state_position=case.state_position, scenario_index=case.source_scenario,
        noise_condition="clean" if sigma == 0 else noise_condition_id(sigma), noise_replicate=replicate,
        noise_sd_mm=sigma, magnitude_fraction=case.fraction, true_parent_node_id=case.location,
        predicted_parent_node_id=candidate_ids[winner], method=method,
        method_label="Linear nearest signature" if method == METHODS[0] else "Nonlinear one-sparse",
        true_magnitude_m3s=magnitude, estimated_magnitude_m3s=q_hat, absolute_magnitude_error_m3s=error,
        relative_magnitude_error=error / magnitude, exact_location_correct=correct,
        within_1_hop_correct=bool(hop[true_location, winner] <= 1), graph_distance_hops=float(hop[true_location, winner]),
        true_location_rank=int(np.flatnonzero(np.asarray(order) == true_location)[0]) + 1,
        observation_norm_m=float(np.linalg.norm(observation)), runtime_seconds=time.perf_counter() - started,
        tie_set_size=len(tied), n_hydraulic_evaluations=evaluations, n_unacceptable_fits=unacceptable,
        max_relative_continuity=continuity, estimator=method, sigma_mm=sigma, replicate=replicate,
        magnitude_label="exploratory" if case.fraction == 0.01 else "retained",
        noise_label="none" if sigma == 0 else ("retained" if sigma == CONFIG.retained_noise_mm else "exploratory"),
        snr=None if sigma == 0 else float(np.linalg.norm(clean) / ((sigma / 1000.0) * np.sqrt(len(clean)))),
        solver_tolerance_profile=solver_tolerance_profile, precision_ratio=precision_ratio,
        below_numerical_resolution=below_numerical_resolution,
        precision_status="below_numerical_resolution" if below_numerical_resolution else "scorable",
        tie_block_ids=json.dumps(tied, separators=(",", ":")),
        unacceptable_candidate_ids=json.dumps(unacceptable_ids, separators=(",", ":")),
        true_candidate_unacceptable=true_unacceptable, n_bounded_fallbacks=fallbacks,
        n_solver_calls_total=probe.solver.n_solver_calls_total - calls_before,
        objective=objective, graph_distance_m=float(distance[true_location, winner]),
        top3_correct=bool(true_location in order[:3]), noise_sha256=array_hash(noise_vector),
    )
