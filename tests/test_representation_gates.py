import pickle
from types import SimpleNamespace

import numpy as np
import pytest
from representation_study.gates import GateFailure, e1_method, e2_noiseless, precision_diagnostic, require, solver_tolerances
from representation_study.probes import CheckedSolver


@pytest.mark.parametrize("gate", ["noise_checksum", "candidate_identity", "sensor_identity", "csv_duplicate", "e1_sensors"])
def test_gate_payload_survives_process_boundary(gate):
    with pytest.raises(GateFailure) as caught:
        require(False, gate, actual="bad")
    restored = pickle.loads(pickle.dumps(caught.value))
    assert restored.payload() == {"gate": gate, "passed": False, "diagnostic": {"actual": "bad"}}


def test_method_gates_reject_missing_trials():
    for gate in (e1_method, e2_noiseless):
        with pytest.raises(GateFailure):
            gate([])


def test_precision_diagnostic_never_stops_scoring():
    assert precision_diagnostic("small", 1e-9, 1e-10)["below_numerical_resolution"]
    # Decimal 1e-7 is one ULP below 1000 * 1e-10, so use exactly representable
    # operands to test the non-blocking diagnostic boundary.
    precision = 2.0 ** -40
    boundary = 1000.0 * precision
    assert not precision_diagnostic("boundary", boundary, precision)["below_numerical_resolution"]
    assert precision_diagnostic("just_below", np.nextafter(boundary, 0.0), precision)["below_numerical_resolution"]


def test_library_defaults_are_rejected():
    with pytest.raises(GateFailure, match="solver_tolerances"):
        solver_tolerances(SimpleNamespace(tolerance=1e-3, root_tolerance=1e-9))
    solver_tolerances(SimpleNamespace(tolerance=1e-8, root_tolerance=1e-14), "verification")


def test_solver_exception_is_not_swallowed_by_optimizer(monkeypatch):
    def fail(*args, **kwargs):
        raise ValueError("nonfinite hydraulic iteration")
    raw = SimpleNamespace(tolerance=1e-6, root_tolerance=1e-12, solve=fail)
    monkeypatch.setattr("representation_study.probes.make_presolve", lambda arm: lambda *a: np.zeros(2))
    solver = CheckedSolver(SimpleNamespace(solver=raw))
    with pytest.raises(GateFailure, match="hydraulic_convergence"):
        solver.solve(np.array([0.0, 1.0]))
    assert solver.n_solver_calls_total == 2


@pytest.mark.parametrize("residuals, raises, calls", [([1e-4, 1e-12], False, 2), ([1e-4, 1e-4], True, 2), ([1e-12], False, 1)])
def test_solve_retries_once_then_enforces_residual(monkeypatch, residuals, raises, calls):
    records = iter(residuals)
    raw = SimpleNamespace(tolerance=1e-6, root_tolerance=1e-12,
                          solve=lambda *a, **k: {"residual": next(records), "heads": np.zeros(2), "converged": False})
    monkeypatch.setattr("representation_study.probes.make_presolve", lambda arm: lambda *a: np.zeros(2))
    solver = CheckedSolver(SimpleNamespace(solver=raw))
    if raises:
        with pytest.raises(GateFailure, match="hydraulic_convergence"):
            solver.solve(np.array([0.0, 1.0]))
    else:
        result = solver.solve(np.array([0.0, 1.0]))
        assert result["converged"] and not result["backend_converged"]
    assert solver.n_solver_calls_total == calls
    raw.root_tolerance = 1e-9
    with pytest.raises(GateFailure, match="solver_tolerances"):
        solver.solve(np.array([0.0, 1.0]))
