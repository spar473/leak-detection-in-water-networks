"""Study-only residual enforcement around existing probes and hydraulic solvers."""
from types import SimpleNamespace

import numpy as np
from core.solver import HydraulicSolver
from network_design.build_sensitivity_validation import make_presolve
from research_pipeline.model_validation import HydraulicProbe
from research_pipeline.packed_probes import ExactPackedProbe
from research_pipeline.toy_networks import toy_water_network

from representation_study.config import CONFIG
from representation_study.gates import require, solver_tolerances


class CheckedSolver:
    """Count every solver invocation; retry an unacceptable solve exactly once.

    MINPACK's success flag is retained separately. The declared study acceptance
    rule is residual < tolerance, including when MINPACK reports stagnation.
    """
    def __init__(self, arm, profile="operational"):
        self.raw = arm.solver
        self.presolve = make_presolve(arm)
        self.n_solver_calls_total = 0
        self.n_retries = 0
        self.profile = profile
        solver_tolerances(self.raw, profile)

    def __getattr__(self, name):
        return getattr(self.raw, name)

    def solve(self, demands=None, leaks=None, initial_heads=None):
        solver_tolerances(self.raw, self.profile)
        demands = self.raw.network.demands if demands is None else demands
        result = None
        for attempt in range(2):
            solver_tolerances(self.raw, self.profile)
            self.n_solver_calls_total += 1
            try:
                result = self.raw.solve(demands, leaks=leaks, initial_heads=initial_heads)
            except (ValueError, FloatingPointError, np.linalg.LinAlgError) as error:
                result = {"residual": np.inf, "error": f"{type(error).__name__}: {error}"}
            residual = float(result.get("residual", np.inf))
            if np.isfinite(residual) and residual < self.raw.tolerance and np.all(np.isfinite(result["heads"])):
                return {**result, "backend_converged": bool(result.get("converged", False)), "converged": True}
            if attempt == 0:
                self.n_retries += 1
                initial_heads = self.presolve(demands, leaks, initial_heads)
        require(False, "hydraulic_convergence", residual=str(result.get("residual")),
                tolerance=self.raw.tolerance, attempts=2, error=result.get("error"))


class CountingSolver:
    """Count solver invocations without constraining them.

    Used only for the estimator's inner candidate search. SciPy's trust-region
    step legitimately probes non-finite and non-converged trial flows on its way
    to a boundary optimum; those are the optimiser's scratch work, not results,
    and ``fit_candidate`` already detects a non-finite trial and hands the
    identical bounded problem to the derivative-free fallback. Every solve behind
    a *kept* fit is still judged by ``CandidateFit.hydraulically_acceptable``, and
    the winning fit is re-verified against a strict solver before it is reported.

    Numerically this is the bare solver of the original packed-network runner:
    no retry, no tolerance mutation, no acceptance rule. The wrapper exists so
    the declared ``n_solver_calls_total`` column keeps its meaning.
    """

    def __init__(self, arm, profile="operational"):
        self.raw = arm.solver
        self.n_solver_calls_total = 0
        self.n_retries = 0
        self.profile = profile
        solver_tolerances(self.raw, profile)

    def __getattr__(self, name):
        return getattr(self.raw, name)

    def solve(self, demands=None, leaks=None, initial_heads=None):
        demands = self.raw.network.demands if demands is None else demands
        self.n_solver_calls_total += 1
        return self.raw.solve(demands, leaks=leaks, initial_heads=initial_heads)


def arm_for_profile(arm, profile):
    """Return an isolated raw solver configured for the requested profile."""
    expected = CONFIG.solver_profile(profile)
    if arm.solver.tolerance == expected.tolerance and arm.solver.root_tolerance == expected.root_tolerance:
        solver = arm.solver
    else:
        solver = HydraulicSolver(
            arm.network,
            max_iterations=arm.solver.max_iterations,
            tolerance=expected.tolerance,
            relax=arm.solver.relax,
            root_tolerance=expected.root_tolerance,
            source_index=arm.solver.source_index,
        )
    solver_tolerances(solver, profile)
    return SimpleNamespace(name=arm.name, network=arm.network, edges=arm.edges, r=solver.r, solver=solver)


def checked_arm(arm, profile="operational"):
    profiled = arm_for_profile(arm, profile)
    return SimpleNamespace(name=profiled.name, network=profiled.network, edges=profiled.edges, r=profiled.r,
                           solver=CheckedSolver(profiled, profile))


def counting_arm(arm, profile="operational"):
    profiled = arm_for_profile(arm, profile)
    return SimpleNamespace(name=profiled.name, network=profiled.network, edges=profiled.edges, r=profiled.r,
                           solver=CountingSolver(profiled, profile))


def exact_probe(arm, demands, sensors, profile="operational", role="truth"):
    """Build a packed probe for one role.

    ``truth`` wraps the strict ``CheckedSolver``: observations that become data,
    and the strict re-verification of a reported fit, must converge. ``search``
    counts but does not constrain, because the optimiser owns those evaluations.
    """
    build = {"truth": checked_arm, "search": counting_arm}[role]
    return ExactPackedProbe(build(arm, profile), demands.copy(), list(sensors))


def toy_probe(sensors, profile="operational"):
    network = toy_water_network()
    expected = CONFIG.solver_profile(profile)
    solver = HydraulicSolver(network, tolerance=expected.tolerance, root_tolerance=expected.root_tolerance)
    solver_tolerances(solver, profile)
    arm = SimpleNamespace(name="toy", network=network, solver=solver, edges=network.edges, r=solver.r)
    guarded = CheckedSolver(arm, profile)
    return HydraulicProbe(guarded, network.demands.copy(), list(sensors)), arm
