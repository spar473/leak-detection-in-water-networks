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
