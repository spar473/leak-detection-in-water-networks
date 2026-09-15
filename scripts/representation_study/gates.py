"""Fail-closed gates with machine-readable diagnostics, never adjusted to results."""
import json
import math

from representation_study.config import CONFIG


class GateFailure(RuntimeError):
    def __init__(self, gate, diagnostic):
        self.gate = gate
        self.diagnostic = diagnostic
        super().__init__(json.dumps(self.payload(), default=str))

    def payload(self):
        return {"gate": self.gate, "passed": False, "diagnostic": self.diagnostic}

    def __reduce__(self):
        return type(self), (self.gate, self.diagnostic)


def require(condition, gate, **diagnostic):
    if not condition:
        raise GateFailure(gate, diagnostic)
    return {"gate": gate, "passed": True, **diagnostic}


def solver_tolerances(solver, profile="operational"):
    expected = CONFIG.solver_profile(profile)
    return require(
        solver.tolerance == expected.tolerance and solver.root_tolerance == expected.root_tolerance,
        "solver_tolerances", profile=profile, tolerance=solver.tolerance, root_tolerance=solver.root_tolerance,
        expected_tolerance=expected.tolerance, expected_root_tolerance=expected.root_tolerance,
    )


def precision_diagnostic(case_id, signal, precision):
    require(math.isfinite(signal) and math.isfinite(precision) and precision >= 0, "precision", case_id=case_id)
    ratio = signal / precision if precision else float("inf")
    return {"precision_ratio": ratio, "below_numerical_resolution": ratio < CONFIG.precision_factor}


def e1_method(rows):
    diagnostics = {}
    for method in ("linear_nearest_signature", "nonlinear_one_sparse"):
        group = [r for r in rows if r["estimator"] == method]
        wrong = [r for r in group if not r["exact_location_correct"]]
        inaccurate = [r for r in group if method == "nonlinear_one_sparse"
                      and not r["relative_magnitude_error"] <= CONFIG.e1_magnitude_error]
        diagnostics[method] = {"trials": len(group), "correct": len(group) - len(wrong),
                               "wrong": wrong, "magnitude_failures": inaccurate}
    return require(all(d["trials"] == 12 and d["correct"] == 12 and not d["magnitude_failures"]
                       for d in diagnostics.values()), "e1_method", results=diagnostics)


def e2_noiseless(rows):
    diagnostics = {}
    for method in ("linear_nearest_signature", "nonlinear_one_sparse"):
        group = [r for r in rows if r["estimator"] == method and float(r["sigma_mm"]) == 0
                 and r["solver_tolerance_profile"] == "verification"
                 and float(r["magnitude_fraction"]) in CONFIG.retained_magnitudes]
        wrong = [r["case_id"] for r in group if str(r["exact_location_correct"]).lower() != "true"]
        diagnostics[method] = {"trials": len(group), "correct": len(group) - len(wrong), "wrong": wrong}
    return require(all(d["trials"] == 81 and d["correct"] == 81 for d in diagnostics.values()),
                   "e2_noiseless", results=diagnostics)


def e3_equivalence(e2_rows, e3_rows, e2_clean, e3_clean, expected_keys):
    """Enforce the existing Stage 1 section 3 E3/E2 contract.

    Clean arrays are ordered by the same 108 case IDs and 12 sensor IDs,
    generated at CONFIG.verification. Rows contain the paired reported grid.
    expected_keys is the frozen full grid, without the experiment label:
    (case_id, sigma_mm, replicate, estimator), 3456 keys per arm.
    """
    import numpy as np

    def keyed(rows):
        keys = [(r['case_id'], float(r['sigma_mm']), int(r['replicate']),
                 r['estimator']) for r in rows]
        require(len(keys) == len(set(keys)), 'e3_equivalence_duplicates')
        require(set(keys) == set(expected_keys), 'e3_equivalence_inventory')
        return dict(zip(keys, rows))

    left, right = keyed(e2_rows), keyed(e3_rows)
    clean_left, clean_right = np.asarray(e2_clean), np.asarray(e3_clean)
    require(clean_left.shape == clean_right.shape == (108, 12),
            'e3_clean_inventory')
    require(np.isfinite(clean_left).all() and np.isfinite(clean_right).all(),
            'e3_clean_finite')
    maximum = float(np.max(np.abs(clean_left - clean_right)))
    require(maximum <= CONFIG.equivalence_head_atol,
            'e3_clean_equivalence', maximum_error_m=maximum,
            threshold_m=CONFIG.equivalence_head_atol)
    mismatches = []
    for key in sorted(left):
        a, b = left[key], right[key]
        pa, pb = a['predicted_parent_node_id'], b['predicted_parent_node_id']
        mutual_tie = (pa in json.loads(b['tie_block_ids'])
                      and pb in json.loads(a['tie_block_ids']))
        if pa != pb and not mutual_tie:
            mismatches.append({'key': key, 'e2_prediction': pa,
                               'e3_prediction': pb})
    return require(not mismatches, 'e3_prediction_equivalence',
                   comparisons=len(left), mismatches=mismatches,
                   maximum_clean_error_m=maximum)
