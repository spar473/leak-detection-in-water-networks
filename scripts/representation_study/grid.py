"""One probe-parameterised grid shared by the representation experiments."""

from representation_study.arms import consumer_total
from representation_study.estimators import METHODS, estimate_trial


def run_grid(truth_probe, inversion_probe, cases, noise, *, truth_candidates, candidates,
             candidate_ids, matrix, raw_matrix, equivalence, conditions, experiment,
             truth_arm, inversion_arm, hop, distance, solver_tolerance_profile,
             precision=None, completed=frozenset(), verify_probe=None):
    """Yield only missing estimator trials; each observation is shared by both.

    Probes describe one state. Callers partition cases by state or independently
    construct probes per case for process scheduling; no solver state is shared.
    """
    for case in cases:
        diagnostic = {} if precision is None else precision[case.case_id]
        ratio = diagnostic.get("precision_ratio")
        below = bool(diagnostic.get("below_numerical_resolution", False))
        missing = [(sigma, replicate, method) for sigma, replicate in conditions for method in METHODS
                   if (experiment, case.case_id, float(sigma), int(replicate), method) not in completed]
        if not missing:
            continue
        magnitude = case.fraction * consumer_total(truth_probe.demands)
        difference, _ = truth_probe.full_heads(truth_candidates[case.location_index], magnitude)
        clean = difference[truth_probe.sensor_nodes]
        for sigma, replicate in conditions:
            methods = [m for s, r, m in missing if s == sigma and r == replicate]
            if not methods:
                continue
            vector = noise.vector(case, sigma, replicate)
            for method in methods:
                yield estimate_trial(
                    method=method, probe=inversion_probe, candidates=candidates, candidate_ids=candidate_ids,
                    matrix=matrix, raw_matrix=raw_matrix, equivalence=equivalence, case=case, clean=clean,
                    noise_vector=vector, sigma=sigma, replicate=replicate, magnitude=magnitude,
                    experiment=experiment, truth_arm=truth_arm, inversion_arm=inversion_arm,
                    solver_tolerance_profile=solver_tolerance_profile, precision_ratio=ratio,
                    below_numerical_resolution=below, hop=hop, distance=distance,
                    verify_probe=truth_probe if verify_probe is None else verify_probe,
                )
