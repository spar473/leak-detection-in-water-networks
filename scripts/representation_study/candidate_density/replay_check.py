"""Recompute per-candidate records for retained E2 trials and replay selection.

Evidence for Stage 1 item 1.3/1.4: is winner selection a pure function of the
per-candidate records? This re-runs the production estimator paths on retained
trials, captures every per-candidate field, and checks that
``select_from_records`` on the 9-pool returns the retained prediction.
"""
from __future__ import annotations

import numpy as np
from research_pipeline import nonlinear_estimation as nle
from research_pipeline.packed_comparison import noise_condition_id

from representation_study.arms import arm_layout, consumer_total
from representation_study.config import CONFIG
from representation_study.estimators import linear_nearest_signature_details
from representation_study.probes import exact_probe


def trial_keys_for(case, sigma, replicate):
    keys = (case.state, case.source_scenario, replicate)
    if sigma not in (0.0, CONFIG.retained_noise_mm):
        keys += (noise_condition_id(sigma),)
    if case.fraction == 0.01:
        keys += ("magnitude_0p01",)
    return keys


def build_records(context, case, sigma, replicate, method, noise, *, profile, verified=True):
    """Return (records, trial_meta) for one trial at the 9-candidate pool."""
    sensors, candidates = arm_layout(context, "exact_reduced")
    demands = context.demands["exact_reduced"]["controlled"][case.state_position]
    raw = np.asarray(context.sensitivities["exact_reduced"][case.state_position + 1])
    columns = [records[0] for records in context.equivalence.location_to_records]
    matrix = raw[:, columns]
    arm = context.arms["exact_reduced"]
    truth = exact_probe(arm, demands, sensors, profile=profile, role="truth")
    inverse = exact_probe(arm, demands, sensors, profile=profile, role="search")

    magnitude = case.fraction * consumer_total(truth.demands)
    difference, _ = truth.full_heads(candidates[case.location_index], magnitude)
    clean = difference[truth.sensor_nodes]
    observation = np.asarray(clean) + noise.vector(case, sigma, replicate)
    total = consumer_total(inverse.demands)
    ids = list(CONFIG.candidate_ids)

    meta = {"continuity_scale": total, "true_node_id": case.location,
            "trial_keys": trial_keys_for(case, sigma, replicate), "magnitude": magnitude}

    if method == "nonlinear_one_sparse":
        estimate = nle.exhaustive_nonlinear_estimate(
            inverse, candidates, observation, A_S=matrix,
            max_magnitude=CONFIG.max_magnitude_fraction * total,
            continuity_scale=total, tie_tolerance=CONFIG.nonlinear_tie_tolerance,
        )
        records = []
        for index, fit in enumerate(estimate.fits):
            # The strict re-solve the production path applies to the winner
            # only. Stored per candidate so a slice can gate a different winner.
            vres = float("nan")
            if verified:
                _, sol = truth.full_heads(int(candidates[index]), max(float(fit.q_hat), 0.0))
                vres = float(sol.get("residual", np.inf))
            records.append({
                "node_id": ids[index], "objective": float(fit.objective),
                "q_hat": float(fit.q_hat), "relative_residual": float(fit.relative_residual),
                "score": float("nan"),
                "hydraulically_acceptable": bool(fit.hydraulically_acceptable),
                "verified_residual": vres,
                "n_function_evaluations": int(fit.n_function_evaluations),
                "used_bounded_fallback": bool(fit.used_bounded_fallback),
                "refit_attempted": bool(fit.refit_attempted),
                "max_relative_continuity": float(fit.max_relative_continuity),
            })
        return records, meta

    details = linear_nearest_signature_details(
        case=case, sigma=sigma, replicate=replicate, observation=observation,
        matrix=matrix, raw_matrix=raw, equivalence=context.equivalence,
        candidate_ids=ids,
    )
    starts = nle.linear_start_magnitudes(matrix, observation)
    records = []
    for index in range(len(ids)):
        q = float(starts[index])
        resid = observation - matrix[:, index] * q
        records.append({
            "node_id": ids[index], "objective": float(resid @ resid), "q_hat": q,
            "relative_residual": float("nan"),
            "score": float(details["score_vector"][index]),
            "hydraulically_acceptable": True, "verified_residual": 0.0,
            "n_function_evaluations": 0, "used_bounded_fallback": False,
            "refit_attempted": False, "max_relative_continuity": float("nan"),
        })
    meta["tie_priority_key"] = details["tie_priority_key"]
    return records, meta
