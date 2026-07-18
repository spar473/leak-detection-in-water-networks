"""Nonlinear hydraulic refinement of a short leak-candidate list."""

from __future__ import annotations

import itertools
from dataclasses import dataclass

import numpy as np
from scipy.optimize import least_squares, nnls


@dataclass(frozen=True)
class NonlinearCandidateFit:
    nodes: tuple[int, ...]
    rates: tuple[float, ...]
    residual_norm: float
    converged: bool
    hydraulic_failures: int
    function_evaluations: int
    selection_score: float
    parameter_count: int


@dataclass(frozen=True)
class NonlinearRefinementResult:
    prediction: np.ndarray
    shortlisted_nodes: tuple[int, ...]
    best_fit: NonlinearCandidateFit
    candidate_fits: tuple[NonlinearCandidateFit, ...]


class NonlinearHydraulicRefiner:
    """Re-test ranked candidates with full nonlinear hydraulic solves."""

    def __init__(
        self,
        solver,
        demands: np.ndarray,
        sensor_indices: list[int],
        leak_bounds: tuple[float, float],
        *,
        max_nfev: int = 30,
        fit_pressure_bias: bool = False,
        baseline_initial_heads: np.ndarray | None = None,
    ) -> None:
        self.solver = solver
        self.demands = np.asarray(demands, dtype=float)
        self.sensor_indices = np.asarray(sensor_indices, dtype=int)
        self.leak_min, self.leak_max = map(float, leak_bounds)
        self.max_nfev = int(max_nfev)
        self.fit_pressure_bias = bool(fit_pressure_bias)
        if not 0.0 <= self.leak_min < self.leak_max:
            raise ValueError("leak_bounds must satisfy 0 <= minimum < maximum")
        if self.max_nfev < 2:
            raise ValueError("max_nfev must be at least 2")

        baseline_leaks = np.zeros(self.solver.num_nodes, dtype=float)
        baseline = self.solver.solve(
            self.demands,
            leaks=baseline_leaks,
            initial_heads=baseline_initial_heads,
        )
        if not baseline.get("converged", False):
            raise RuntimeError("Nonlinear-refinement baseline solve did not converge")
        self.baseline_heads = np.asarray(baseline["heads"], dtype=float)

    def simulate(self, nodes: tuple[int, ...], rates: np.ndarray, initial_heads=None) -> tuple[np.ndarray, dict]:
        leaks = np.zeros(self.solver.num_nodes, dtype=float)
        leaks[list(nodes)] = np.asarray(rates, dtype=float)
        result = self.solver.solve(
            self.demands,
            leaks=leaks,
            initial_heads=self.baseline_heads if initial_heads is None else initial_heads,
        )
        heads = np.asarray(result["heads"], dtype=float)
        response = heads[self.sensor_indices] - self.baseline_heads[self.sensor_indices]
        return response, result

    def refine(
        self,
        observed_residual: np.ndarray,
        source_prediction: np.ndarray,
        eligible_indices: list[int],
        *,
        k: int = 5,
        leak_count: int | None = 1,
        max_leak_count: int = 2,
        complexity_penalty: float = 1.0,
        ridge_prior_strength: float = 0.0,
        sensitivity_A: np.ndarray | None = None,
        sensor_sigma: np.ndarray | None = None,
    ) -> NonlinearRefinementResult:
        observed = np.asarray(observed_residual, dtype=float)
        source = np.asarray(source_prediction, dtype=float)
        eligible = np.asarray(sorted(set(map(int, eligible_indices))), dtype=int)
        if observed.shape != (len(self.sensor_indices),):
            raise ValueError("observed_residual must contain one value per sensor")
        if source.shape != (self.solver.num_nodes,):
            raise ValueError("source_prediction must contain one value per node")
        if max_leak_count < 1:
            raise ValueError("max_leak_count must be positive")
        if complexity_penalty < 0.0 or ridge_prior_strength < 0.0:
            raise ValueError("selection penalties must be non-negative")
        if leak_count is None:
            leak_counts = tuple(range(1, min(int(max_leak_count), int(eligible.size)) + 1))
        else:
            if leak_count < 1 or eligible.size < leak_count:
                raise ValueError("leak_count must be positive and supported by eligible_indices")
            leak_counts = (int(leak_count),)
        shortlist_size = min(max(int(k), max(leak_counts)), eligible.size)
        order = np.argsort(-np.abs(source[eligible]), kind="stable")
        shortlist = tuple(map(int, eligible[order[:shortlist_size]]))
        if sensor_sigma is None:
            residual_scale = max(float(np.linalg.norm(observed)) / np.sqrt(observed.size), 1e-8)
            sigma = np.full_like(observed, residual_scale)
        else:
            sigma = np.asarray(sensor_sigma, dtype=float)
        if sigma.shape != observed.shape or np.any(sigma <= 0.0):
            raise ValueError("sensor_sigma must be positive with one value per sensor")

        candidate_sets: list[tuple[int, ...]] = []
        for candidate_leak_count in leak_counts:
            candidate_sets.extend(itertools.combinations(shortlist, candidate_leak_count))
        return self.refine_candidate_sets(
            observed,
            source,
            shortlist=shortlist,
            candidate_sets=candidate_sets,
            complexity_penalty=complexity_penalty,
            ridge_prior_strength=ridge_prior_strength,
            sensitivity_A=sensitivity_A,
            sensor_sigma=sigma,
        )

    def refine_candidate_sets(
        self,
        observed_residual: np.ndarray,
        source_prediction: np.ndarray,
        *,
        shortlist: tuple[int, ...],
        candidate_sets: list[tuple[int, ...]],
        complexity_penalty: float = 1.0,
        ridge_prior_strength: float = 0.0,
        sensitivity_A: np.ndarray | None = None,
        sensor_sigma: np.ndarray | None = None,
    ) -> NonlinearRefinementResult:
        """Fit an explicit candidate subset, enabling incremental shortlist expansion."""
        observed = np.asarray(observed_residual, dtype=float)
        source = np.asarray(source_prediction, dtype=float)
        if observed.shape != (len(self.sensor_indices),):
            raise ValueError("observed_residual must contain one value per sensor")
        if source.shape != (self.solver.num_nodes,):
            raise ValueError("source_prediction must contain one value per node")
        if not shortlist or not candidate_sets:
            raise ValueError("shortlist and candidate_sets must not be empty")
        shortlist_set = set(shortlist)
        if any(not nodes or not set(nodes).issubset(shortlist_set) for nodes in candidate_sets):
            raise ValueError("Every explicit candidate set must be a non-empty subset of shortlist")
        if sensor_sigma is None:
            residual_scale = max(float(np.linalg.norm(observed)) / np.sqrt(observed.size), 1e-8)
            sigma = np.full_like(observed, residual_scale)
        else:
            sigma = np.asarray(sensor_sigma, dtype=float)
        if sigma.shape != observed.shape or np.any(sigma <= 0.0):
            raise ValueError("sensor_sigma must be positive with one value per sensor")

        candidate_fits = [
            self._fit_candidate(
                nodes,
                observed,
                source,
                shortlist,
                sigma,
                sensitivity_A,
                complexity_penalty,
                ridge_prior_strength,
            )
            for nodes in candidate_sets
        ]

        viable = [fit for fit in candidate_fits if fit.converged]
        if not viable:
            raise RuntimeError("No nonlinear candidate fit converged")
        best = min(
            viable,
            key=lambda fit: (
                fit.selection_score,
                fit.residual_norm,
                -sum(abs(float(source[node])) for node in fit.nodes),
                fit.nodes,
            ),
        )
        prediction = np.zeros(self.solver.num_nodes, dtype=float)
        prediction[list(best.nodes)] = np.asarray(best.rates, dtype=float)
        return NonlinearRefinementResult(
            prediction=prediction,
            shortlisted_nodes=shortlist,
            best_fit=best,
            candidate_fits=tuple(candidate_fits),
        )

    def _fit_candidate(
        self,
        nodes: tuple[int, ...],
        observed: np.ndarray,
        source: np.ndarray,
        shortlist: tuple[int, ...],
        sigma: np.ndarray,
        sensitivity_A: np.ndarray | None,
        complexity_penalty: float,
        ridge_prior_strength: float,
    ) -> NonlinearCandidateFit:
        if sensitivity_A is None:
            initial_rates = np.full(len(nodes), 0.5 * (self.leak_min + self.leak_max))
        else:
            initial_rates = nnls(np.asarray(sensitivity_A[:, nodes], dtype=float), observed)[0]
            initial_rates = np.clip(initial_rates, self.leak_min, self.leak_max)

        leak_span = self.leak_max - self.leak_min
        initial = (initial_rates - self.leak_min) / leak_span
        lower = np.zeros(len(nodes), dtype=float)
        upper = np.ones(len(nodes), dtype=float)
        bias_bound = 1.0
        if self.fit_pressure_bias:
            initial = np.concatenate([initial, [0.0]])
            bias_bound = max(float(np.max(np.abs(observed))), 1e-6)
            lower = np.concatenate([lower, [-1.0]])
            upper = np.concatenate([upper, [1.0]])

        last_heads = self.baseline_heads
        hydraulic_failures = 0
        last_hydraulic_converged = True

        def residual(parameters: np.ndarray) -> np.ndarray:
            nonlocal last_heads, hydraulic_failures, last_hydraulic_converged
            rates = self.leak_min + parameters[: len(nodes)] * leak_span
            predicted, hydraulic = self.simulate(nodes, rates, initial_heads=last_heads)
            if not hydraulic.get("converged", False):
                hydraulic_failures += 1
                last_hydraulic_converged = False
                return np.full_like(observed, 1e6)
            last_hydraulic_converged = True
            last_heads = np.asarray(hydraulic["heads"], dtype=float)
            bias = float(parameters[-1]) * bias_bound if self.fit_pressure_bias else 0.0
            return (predicted + bias - observed) / sigma

        optimum = least_squares(
            residual,
            x0=initial,
            bounds=(lower, upper),
            max_nfev=self.max_nfev,
            ftol=1e-10,
            xtol=1e-10,
            gtol=1e-14,
            x_scale="jac",  # pyright: ignore[reportArgumentType] -- accepted by SciPy, missing from its inferred type
            diff_step=1e-3,
        )
        rates = self.leak_min + np.asarray(optimum.x[: len(nodes)], dtype=float) * leak_span
        final_residual = residual(optimum.x)
        residual_norm = float(np.linalg.norm(final_residual))
        parameter_count = len(nodes) + int(self.fit_pressure_bias)
        return NonlinearCandidateFit(
            nodes=tuple(map(int, nodes)),
            rates=tuple(map(float, rates)),
            residual_norm=residual_norm,
            converged=bool(optimum.success and last_hydraulic_converged),
            hydraulic_failures=hydraulic_failures,
            function_evaluations=int(optimum.nfev),
            selection_score=candidate_model_score(
                residual_norm,
                observation_count=observed.size,
                parameter_count=parameter_count,
                nodes=nodes,
                source_prediction=source,
                shortlist=shortlist,
                complexity_penalty=complexity_penalty,
                ridge_prior_strength=ridge_prior_strength,
            ),
            parameter_count=parameter_count,
        )


def candidate_model_score(
    residual_norm: float,
    *,
    observation_count: int,
    parameter_count: int,
    nodes: tuple[int, ...],
    source_prediction: np.ndarray,
    shortlist: tuple[int, ...],
    complexity_penalty: float = 1.0,
    ridge_prior_strength: float = 0.0,
) -> float:
    """BIC-style hydraulic score with a count-neutral Ridge ranking prior."""
    if observation_count < 1 or parameter_count < 1:
        raise ValueError("observation_count and parameter_count must be positive")
    if complexity_penalty < 0.0 or ridge_prior_strength < 0.0:
        raise ValueError("selection penalties must be non-negative")
    rss = max(float(residual_norm) ** 2, observation_count * np.finfo(float).eps)
    score = observation_count * np.log(rss / observation_count)
    score += complexity_penalty * parameter_count * np.log(observation_count)
    if ridge_prior_strength > 0.0:
        source = np.abs(np.asarray(source_prediction, dtype=float))
        maximum = max(float(np.max(source[list(shortlist)])), np.finfo(float).eps)
        relative_support = np.clip(source[list(nodes)] / maximum, 1e-12, 1.0)
        score -= 2.0 * ridge_prior_strength * float(np.mean(np.log(relative_support)))
    return float(score)
