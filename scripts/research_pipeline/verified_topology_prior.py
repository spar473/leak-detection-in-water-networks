"""Numerically verified solvers for the topology-prior replication workstream."""

from __future__ import annotations

from dataclasses import asdict, dataclass
from time import perf_counter
from typing import Any

import numpy as np
from scipy.linalg import lstsq as scipy_lstsq
from scipy.optimize import lsq_linear, nnls

FLOAT_EPS = np.finfo(np.float64).eps
FLOAT_TINY = np.finfo(np.float64).tiny


@dataclass(frozen=True)
class AugmentedSystem:
    """Scaled data system and its regularised bounded least-squares form."""

    matrix_original: np.ndarray
    observation_original: np.ndarray
    matrix_scaled: np.ndarray
    observation_scaled: np.ndarray
    augmented_matrix: np.ndarray
    augmented_observation: np.ndarray
    laplacian: np.ndarray
    laplacian_sqrt: np.ndarray
    scale_a: float
    lambda_value: float
    gamma_value: float


@dataclass(frozen=True)
class ObjectiveDiagnostics:
    """Independently recomputed objective components."""

    data_fit: float
    ridge: float
    graph: float
    full: float
    augmented_residual_squared: float
    consistency_relative_error: float


@dataclass(frozen=True)
class KKTDiagnostics:
    """Absolute and scale-aware KKT/projected-gradient diagnostics."""

    gradient: np.ndarray
    x_scale: float
    gradient_scale: float
    active_threshold: float
    primal_abs: float
    primal_normalised: float
    stationarity_abs: float
    stationarity_normalised: float
    dual_abs: float
    dual_normalised: float
    complementarity_abs: float
    complementarity_normalised: float
    projected_gradient_abs: float
    projected_gradient_normalised: float
    projected_gradient_lipschitz_abs: float
    projected_gradient_lipschitz_normalised: float


@dataclass(frozen=True)
class SolverComparison:
    """Production-versus-reference comparisons, including non-unique outputs."""

    objective_gap_protocol: float
    objective_gap_problem_scaled: float
    coefficient_l1_difference: float
    coefficient_l2_difference: float
    coefficient_linf_difference: float
    prediction_l2_difference: float
    prediction_relative_difference: float
    top1_same: bool
    ranking_same: bool
    support_same: bool
    support_symmetric_difference: int


@dataclass(frozen=True)
class VerifiedBoundedResult:
    """Complete production/reference result and numerical validity decision."""

    x: np.ndarray
    reference_x: np.ndarray
    backend_success: bool
    backend_status: int
    backend_message: str
    backend_iterations: int | None
    backend_function_evaluations: int | None
    reference_success: bool
    reference_status: int
    reference_message: str
    reference_iterations: int | None
    runtime_seconds: float
    reference_runtime_seconds: float
    data_residual_norm: float
    data_relative_residual: float
    augmented_residual_norm: float
    augmented_relative_residual: float
    minimum_coefficient: float
    nonnegativity_violation: float
    objective: ObjectiveDiagnostics
    reference_objective: ObjectiveDiagnostics
    kkt: KKTDiagnostics
    reference_kkt: KKTDiagnostics
    comparison: SolverComparison
    validity_pass: bool
    validity_failure_reason: str


@dataclass(frozen=True)
class UnrestrictedStationarity:
    """Stationarity diagnostics for an unconstrained quadratic objective."""

    gradient: np.ndarray
    gradient_scale: float
    stationarity_abs: float
    stationarity_normalised: float


@dataclass(frozen=True)
class VerifiedUnrestrictedResult:
    """Verified unrestricted Ridge result and independent SVD reference."""

    x: np.ndarray
    reference_x: np.ndarray
    backend_success: bool
    backend_status: int
    backend_message: str
    backend_iterations: int | None
    backend_function_evaluations: int | None
    reference_success: bool
    reference_status: int
    reference_message: str
    reference_iterations: int | None
    runtime_seconds: float
    reference_runtime_seconds: float
    data_residual_norm: float
    data_relative_residual: float
    augmented_residual_norm: float
    augmented_relative_residual: float
    minimum_coefficient: float
    nonnegativity_violation: float
    objective: ObjectiveDiagnostics
    reference_objective: ObjectiveDiagnostics
    stationarity: UnrestrictedStationarity
    reference_stationarity: UnrestrictedStationarity
    comparison: SolverComparison
    validity_pass: bool
    validity_failure_reason: str


def scaled_system(
    matrix: np.ndarray, observation: np.ndarray
) -> tuple[np.ndarray, np.ndarray, float]:
    """Apply the frozen RMS/Frobenius scaling."""
    matrix = np.asarray(matrix, dtype=np.float64)
    observation = np.asarray(observation, dtype=np.float64)
    if matrix.ndim != 2 or observation.shape != (matrix.shape[0],):
        raise ValueError("Expected A with shape (m, p) and y with shape (m,).")
    if not np.isfinite(matrix).all() or not np.isfinite(observation).all():
        raise ValueError("A and y must be finite.")
    scale = float(np.linalg.norm(matrix) / np.sqrt(matrix.size))
    if not np.isfinite(scale) or scale <= 0:
        raise ValueError("Sensitivity RMS scale must be finite and positive.")
    divisor = np.sqrt(matrix.shape[0]) * scale
    return matrix / divisor, observation / divisor, scale


def validate_laplacian_factor(
    laplacian: np.ndarray,
    laplacian_sqrt: np.ndarray,
    *,
    tolerance: float = 1e-10,
) -> dict[str, float | bool]:
    """Validate symmetry, positive semidefiniteness, and B.T@B reconstruction."""
    laplacian = np.asarray(laplacian, dtype=np.float64)
    laplacian_sqrt = np.asarray(laplacian_sqrt, dtype=np.float64)
    if laplacian.ndim != 2 or laplacian.shape[0] != laplacian.shape[1]:
        raise ValueError("Laplacian must be square.")
    if laplacian_sqrt.shape != laplacian.shape:
        raise ValueError("Laplacian square root must match the Laplacian shape.")
    symmetry_error = float(np.linalg.norm(laplacian - laplacian.T, ord=np.inf))
    eigenvalues = np.linalg.eigvalsh((laplacian + laplacian.T) / 2.0)
    minimum_eigenvalue = float(np.min(eigenvalues))
    reconstruction = laplacian_sqrt.T @ laplacian_sqrt
    scale = max(float(np.linalg.norm(laplacian, ord="fro")), FLOAT_TINY)
    reconstruction_error = float(np.linalg.norm(reconstruction - laplacian, ord="fro") / scale)
    return {
        "symmetric": symmetry_error <= tolerance,
        "positive_semidefinite": minimum_eigenvalue >= -tolerance,
        "factor_reconstructs": reconstruction_error <= tolerance,
        "symmetry_error": symmetry_error,
        "minimum_eigenvalue": minimum_eigenvalue,
        "factor_reconstruction_relative_error": reconstruction_error,
    }


def build_augmented_system(
    matrix: np.ndarray,
    observation: np.ndarray,
    laplacian: np.ndarray,
    laplacian_sqrt: np.ndarray,
    lambda_value: float,
    gamma_value: float,
) -> AugmentedSystem:
    """Construct the exact scaled augmented system for a bounded method."""
    if lambda_value < 0 or gamma_value < 0:
        raise ValueError("lambda and gamma must be non-negative.")
    matrix = np.asarray(matrix, dtype=np.float64)
    observation = np.asarray(observation, dtype=np.float64)
    laplacian = np.asarray(laplacian, dtype=np.float64)
    laplacian_sqrt = np.asarray(laplacian_sqrt, dtype=np.float64)
    matrix_scaled, observation_scaled, scale_a = scaled_system(matrix, observation)
    p = matrix.shape[1]
    if laplacian.shape != (p, p) or laplacian_sqrt.shape != (p, p):
        raise ValueError("Laplacian and factor must match the inverse space.")
    factor = validate_laplacian_factor(laplacian, laplacian_sqrt)
    if not all(
        bool(factor[key])
        for key in ("symmetric", "positive_semidefinite", "factor_reconstructs")
    ):
        raise ValueError(f"Invalid Laplacian factor: {factor}")

    blocks = [matrix_scaled]
    targets = [observation_scaled]
    if lambda_value > 0:
        blocks.append(np.sqrt(lambda_value) * np.eye(p, dtype=np.float64))
        targets.append(np.zeros(p, dtype=np.float64))
    if gamma_value > 0:
        blocks.append(np.sqrt(gamma_value) * laplacian_sqrt)
        targets.append(np.zeros(p, dtype=np.float64))
    return AugmentedSystem(
        matrix_original=matrix,
        observation_original=observation,
        matrix_scaled=matrix_scaled,
        observation_scaled=observation_scaled,
        augmented_matrix=np.vstack(blocks),
        augmented_observation=np.concatenate(targets),
        laplacian=laplacian,
        laplacian_sqrt=laplacian_sqrt,
        scale_a=scale_a,
        lambda_value=float(lambda_value),
        gamma_value=float(gamma_value),
    )


def objective_diagnostics(system: AugmentedSystem, x: np.ndarray) -> ObjectiveDiagnostics:
    """Recompute every objective component from coefficients."""
    x = np.asarray(x, dtype=np.float64)
    data_fit = float(np.linalg.norm(system.matrix_scaled @ x - system.observation_scaled) ** 2)
    ridge = float(system.lambda_value * np.dot(x, x))
    graph = float(system.gamma_value * (x @ system.laplacian @ x))
    full = data_fit + ridge + graph
    augmented = float(
        np.linalg.norm(system.augmented_matrix @ x - system.augmented_observation) ** 2
    )
    consistency_scale = max(
        float(
            np.dot(
                system.augmented_observation,
                system.augmented_observation,
            )
        ),
        abs(full),
        abs(augmented),
        FLOAT_TINY,
    )
    return ObjectiveDiagnostics(
        data_fit=data_fit,
        ridge=ridge,
        graph=graph,
        full=full,
        augmented_residual_squared=augmented,
        consistency_relative_error=abs(full - augmented) / consistency_scale,
    )


def kkt_diagnostics(
    matrix: np.ndarray, observation: np.ndarray, x: np.ndarray
) -> KKTDiagnostics:
    """Compute absolute and normalised lower-bound KKT diagnostics."""
    matrix = np.asarray(matrix, dtype=np.float64)
    observation = np.asarray(observation, dtype=np.float64)
    x = np.asarray(x, dtype=np.float64)
    residual = matrix @ x - observation
    gradient = 2.0 * matrix.T @ residual
    operator_norm = float(np.linalg.norm(matrix, ord=2))
    x_scale = max(
        float(np.linalg.norm(x, ord=np.inf)),
        float(np.linalg.norm(observation)) / max(operator_norm, FLOAT_EPS),
        FLOAT_TINY,
    )
    gradient_scale = max(
        2.0
        * operator_norm
        * (float(np.linalg.norm(matrix @ x)) + float(np.linalg.norm(observation))),
        FLOAT_TINY,
    )
    active_threshold = float(np.sqrt(FLOAT_EPS) * x_scale)
    free = x > active_threshold
    active = ~free
    primal_abs = max(0.0, -float(np.min(x))) if x.size else 0.0
    stationarity_abs = float(np.max(np.abs(gradient[free]))) if np.any(free) else 0.0
    dual_abs = (
        float(np.max(np.maximum(0.0, -gradient[active]))) if np.any(active) else 0.0
    )
    complementarity_abs = float(np.max(np.abs(x * gradient))) if x.size else 0.0
    projected_gradient_abs = (
        float(np.linalg.norm(x - np.maximum(0.0, x - gradient), ord=np.inf))
        if x.size
        else 0.0
    )
    lipschitz = max(2.0 * operator_norm**2, FLOAT_TINY)
    projected_lipschitz_abs = (
        float(
            np.linalg.norm(
                x - np.maximum(0.0, x - gradient / lipschitz), ord=np.inf
            )
        )
        if x.size
        else 0.0
    )
    return KKTDiagnostics(
        gradient=gradient,
        x_scale=x_scale,
        gradient_scale=gradient_scale,
        active_threshold=active_threshold,
        primal_abs=primal_abs,
        primal_normalised=primal_abs / x_scale,
        stationarity_abs=stationarity_abs,
        stationarity_normalised=stationarity_abs / gradient_scale,
        dual_abs=dual_abs,
        dual_normalised=dual_abs / gradient_scale,
        complementarity_abs=complementarity_abs,
        complementarity_normalised=complementarity_abs
        / max(x_scale * gradient_scale, FLOAT_TINY),
        projected_gradient_abs=projected_gradient_abs,
        projected_gradient_normalised=projected_gradient_abs / x_scale,
        projected_gradient_lipschitz_abs=projected_lipschitz_abs,
        projected_gradient_lipschitz_normalised=projected_lipschitz_abs / x_scale,
    )


def relative_residual(
    matrix: np.ndarray, observation: np.ndarray, x: np.ndarray
) -> tuple[float, float]:
    """Return residual norm and a scale-aware relative residual."""
    residual = float(np.linalg.norm(matrix @ x - observation))
    epsilon = 100.0 * FLOAT_EPS * max(
        1.0, float(np.linalg.norm(matrix, ord="fro") * np.linalg.norm(x))
    )
    denominator = max(float(np.linalg.norm(observation)), epsilon)
    return residual, residual / denominator


def compare_solutions(
    system: AugmentedSystem,
    x: np.ndarray,
    reference_x: np.ndarray,
    objective: ObjectiveDiagnostics,
    reference_objective: ObjectiveDiagnostics,
    *,
    support_threshold: float = 1e-8,
) -> SolverComparison:
    """Compare coefficients, predictions, rankings, supports, and objectives."""
    delta = x - reference_x
    prediction = system.matrix_original @ x
    reference_prediction = system.matrix_original @ reference_x
    prediction_denominator = max(float(np.linalg.norm(reference_prediction)), FLOAT_TINY)
    protocol_gap = abs(objective.full - reference_objective.full) / max(
        1.0, abs(reference_objective.full)
    )
    problem_scale = max(
        float(np.dot(system.augmented_observation, system.augmented_observation)),
        abs(objective.full),
        abs(reference_objective.full),
        FLOAT_TINY,
    )
    order = np.argsort(-x, kind="stable")
    reference_order = np.argsort(-reference_x, kind="stable")
    support = set(np.flatnonzero(x > support_threshold).tolist())
    reference_support = set(np.flatnonzero(reference_x > support_threshold).tolist())
    return SolverComparison(
        objective_gap_protocol=float(protocol_gap),
        objective_gap_problem_scaled=float(
            abs(objective.full - reference_objective.full) / problem_scale
        ),
        coefficient_l1_difference=float(np.linalg.norm(delta, ord=1)),
        coefficient_l2_difference=float(np.linalg.norm(delta)),
        coefficient_linf_difference=float(np.linalg.norm(delta, ord=np.inf)),
        prediction_l2_difference=float(np.linalg.norm(prediction - reference_prediction)),
        prediction_relative_difference=float(
            np.linalg.norm(prediction - reference_prediction) / prediction_denominator
        ),
        top1_same=bool(order[0] == reference_order[0]),
        ranking_same=bool(np.array_equal(order, reference_order)),
        support_same=support == reference_support,
        support_symmetric_difference=len(support ^ reference_support),
    )


def _validity_reasons(
    *,
    x: np.ndarray,
    backend_success: bool,
    reference_x: np.ndarray,
    reference_success: bool,
    objective: ObjectiveDiagnostics,
    reference_objective: ObjectiveDiagnostics,
    kkt: KKTDiagnostics,
    reference_kkt: KKTDiagnostics,
    comparison: SolverComparison,
    data_relative_residual: float,
    exact_fit: bool,
    truth_relative_residual: float | None,
) -> list[str]:
    reasons: list[str] = []
    diagnostics = [
        *asdict(objective).values(),
        *asdict(reference_objective).values(),
        *(
            value
            for key, value in asdict(kkt).items()
            if key != "gradient"
        ),
        *(
            value
            for key, value in asdict(reference_kkt).items()
            if key != "gradient"
        ),
        *asdict(comparison).values(),
        data_relative_residual,
    ]
    numeric_diagnostics = [
        value
        for value in diagnostics
        if isinstance(value, (float, int, np.floating, np.integer))
        and not isinstance(value, (bool, np.bool_))
    ]
    if not backend_success:
        reasons.append("production_backend_unsuccessful")
    finite_diagnostics = np.isfinite(
        np.asarray(numeric_diagnostics, dtype=np.float64)
    ).all()
    if not np.isfinite(x).all() or not finite_diagnostics:
        reasons.append("nonfinite_production_output_or_diagnostic")
    if kkt.primal_normalised > 1e-12:
        reasons.append("primal_feasibility")
    if kkt.stationarity_normalised > 1e-8:
        reasons.append("free_coordinate_stationarity")
    if kkt.dual_normalised > 1e-8:
        reasons.append("active_coordinate_dual_feasibility")
    if kkt.complementarity_normalised > 1e-8:
        reasons.append("complementarity")
    if kkt.projected_gradient_lipschitz_normalised > 1e-8:
        reasons.append("projected_gradient")
    if objective.consistency_relative_error > 1e-12:
        reasons.append("objective_component_inconsistency")
    if not reference_success or not np.isfinite(reference_x).all():
        reasons.append("reference_solver_unsuccessful_or_nonfinite")
    if reference_kkt.primal_normalised > 1e-12:
        reasons.append("reference_primal_feasibility")
    if max(
        reference_kkt.stationarity_normalised,
        reference_kkt.dual_normalised,
        reference_kkt.complementarity_normalised,
        reference_kkt.projected_gradient_lipschitz_normalised,
    ) > 1e-6:
        reasons.append("reference_optimality")
    if comparison.objective_gap_protocol > 1e-10:
        reasons.append("independent_objective_gap")
    if exact_fit and data_relative_residual > 1e-10:
        reasons.append("exact_fit_production_residual")
    if exact_fit and (truth_relative_residual is None or truth_relative_residual > 1e-10):
        reasons.append("exact_fit_truth_residual")
    return reasons


def assess_bounded_solution(
    system: AugmentedSystem,
    x: np.ndarray,
    *,
    backend_success: bool,
    backend_status: int,
    backend_message: str,
    backend_iterations: int | None,
    backend_function_evaluations: int | None,
    runtime_seconds: float,
    reference_x: np.ndarray,
    reference_success: bool,
    reference_status: int,
    reference_message: str,
    reference_iterations: int | None,
    reference_runtime_seconds: float,
    exact_fit: bool = False,
    truth: np.ndarray | None = None,
) -> VerifiedBoundedResult:
    """Apply the frozen numerical-validity contract to supplied solutions."""
    x = np.asarray(x, dtype=np.float64)
    reference_x = np.asarray(reference_x, dtype=np.float64)
    objective = objective_diagnostics(system, x)
    reference_objective = objective_diagnostics(system, reference_x)
    kkt = kkt_diagnostics(system.augmented_matrix, system.augmented_observation, x)
    reference_kkt = kkt_diagnostics(
        system.augmented_matrix, system.augmented_observation, reference_x
    )
    comparison = compare_solutions(system, x, reference_x, objective, reference_objective)
    data_residual, data_relative = relative_residual(
        system.matrix_original, system.observation_original, x
    )
    augmented_residual, augmented_relative = relative_residual(
        system.augmented_matrix, system.augmented_observation, x
    )
    truth_relative = None
    if truth is not None:
        _, truth_relative = relative_residual(
            system.matrix_original, system.observation_original, np.asarray(truth)
        )
    reasons = _validity_reasons(
        x=x,
        backend_success=backend_success,
        reference_x=reference_x,
        reference_success=reference_success,
        objective=objective,
        reference_objective=reference_objective,
        kkt=kkt,
        reference_kkt=reference_kkt,
        comparison=comparison,
        data_relative_residual=data_relative,
        exact_fit=exact_fit,
        truth_relative_residual=truth_relative,
    )
    minimum = float(np.min(x)) if x.size else 0.0
    return VerifiedBoundedResult(
        x=x,
        reference_x=reference_x,
        backend_success=backend_success,
        backend_status=backend_status,
        backend_message=backend_message,
        backend_iterations=backend_iterations,
        backend_function_evaluations=backend_function_evaluations,
        reference_success=reference_success,
        reference_status=reference_status,
        reference_message=reference_message,
        reference_iterations=reference_iterations,
        runtime_seconds=runtime_seconds,
        reference_runtime_seconds=reference_runtime_seconds,
        data_residual_norm=data_residual,
        data_relative_residual=data_relative,
        augmented_residual_norm=augmented_residual,
        augmented_relative_residual=augmented_relative,
        minimum_coefficient=minimum,
        nonnegativity_violation=max(0.0, -minimum),
        objective=objective,
        reference_objective=reference_objective,
        kkt=kkt,
        reference_kkt=reference_kkt,
        comparison=comparison,
        validity_pass=not reasons,
        validity_failure_reason=";".join(reasons),
    )


def solve_verified_bounded(
    system: AugmentedSystem,
    *,
    exact_fit: bool = False,
    truth: np.ndarray | None = None,
) -> VerifiedBoundedResult:
    """Solve with dedicated NNLS, independently reference with BVLS, and gate."""
    p = system.augmented_matrix.shape[1]
    started = perf_counter()
    try:
        x, _ = nnls(
            system.augmented_matrix,
            system.augmented_observation,
            maxiter=max(10_000, 50 * p),
        )
        backend_success = True
        backend_status = 1
        backend_message = "scipy.optimize.nnls completed"
    except (RuntimeError, ValueError) as exc:
        x = np.full(p, np.nan, dtype=np.float64)
        backend_success = False
        backend_status = -1
        backend_message = f"{type(exc).__name__}: {exc}"
    runtime = perf_counter() - started

    reference_started = perf_counter()
    try:
        reference_scale = max(
            float(np.linalg.norm(system.augmented_observation)), FLOAT_TINY
        )
        reference = lsq_linear(
            system.augmented_matrix / reference_scale,
            system.augmented_observation / reference_scale,
            bounds=(0.0, np.inf),
            method="bvls",
            tol=1e-14,
            max_iter=10_000,
        )
        reference_x = np.asarray(reference.x, dtype=np.float64)
        reference_success = bool(reference.success)
        reference_status = int(reference.status)
        reference_message = str(reference.message)
        reference_iterations = None if reference.nit is None else int(reference.nit)
    except (RuntimeError, ValueError) as exc:
        reference_x = np.full(p, np.nan, dtype=np.float64)
        reference_success = False
        reference_status = -1
        reference_message = f"{type(exc).__name__}: {exc}"
        reference_iterations = None
    reference_runtime = perf_counter() - reference_started

    return assess_bounded_solution(
        system,
        x,
        backend_success=backend_success,
        backend_status=backend_status,
        backend_message=backend_message,
        backend_iterations=None,
        backend_function_evaluations=None,
        runtime_seconds=runtime,
        reference_x=reference_x,
        reference_success=reference_success,
        reference_status=reference_status,
        reference_message=reference_message,
        reference_iterations=reference_iterations,
        reference_runtime_seconds=reference_runtime,
        exact_fit=exact_fit,
        truth=truth,
    )


def unrestricted_stationarity(
    matrix: np.ndarray, observation: np.ndarray, x: np.ndarray
) -> UnrestrictedStationarity:
    """Compute scale-aware stationarity for an unconstrained least-squares solve."""
    residual = matrix @ x - observation
    gradient = 2.0 * matrix.T @ residual
    operator_norm = float(np.linalg.norm(matrix, ord=2))
    gradient_scale = max(
        2.0
        * operator_norm
        * (float(np.linalg.norm(matrix @ x)) + float(np.linalg.norm(observation))),
        FLOAT_TINY,
    )
    stationarity_abs = float(np.linalg.norm(gradient, ord=np.inf))
    return UnrestrictedStationarity(
        gradient=gradient,
        gradient_scale=gradient_scale,
        stationarity_abs=stationarity_abs,
        stationarity_normalised=stationarity_abs / gradient_scale,
    )


def solve_verified_unrestricted(system: AugmentedSystem) -> VerifiedUnrestrictedResult:
    """Solve unrestricted Ridge by QR and independently reference it by SVD."""
    if system.gamma_value != 0:
        raise ValueError("Unrestricted Ridge does not include a graph penalty.")
    matrix = system.augmented_matrix
    observation = system.augmented_observation
    started = perf_counter()
    try:
        solve_scale = max(float(np.linalg.norm(observation)), FLOAT_TINY)
        x, _, rank, _ = scipy_lstsq(
            matrix / solve_scale,
            observation / solve_scale,
            cond=1e-10,
            lapack_driver="gelsy",
        )
        backend_success = bool(np.isfinite(x).all())
        backend_status = 1 if backend_success else -1
        backend_message = f"scipy.linalg.lstsq(gelsy, cond=1e-10) completed; rank={rank}"
    except (ValueError, np.linalg.LinAlgError) as exc:
        x = np.full(matrix.shape[1], np.nan, dtype=np.float64)
        backend_success = False
        backend_status = -1
        backend_message = f"{type(exc).__name__}: {exc}"
    runtime = perf_counter() - started

    reference_started = perf_counter()
    try:
        reference_scale = max(float(np.linalg.norm(observation)), FLOAT_TINY)
        reference_x, _, reference_rank, _ = scipy_lstsq(
            matrix / reference_scale,
            observation / reference_scale,
            cond=1e-10,
            lapack_driver="gelsd",
        )
        reference_success = bool(np.isfinite(reference_x).all())
        reference_status = 1 if reference_success else -1
        reference_message = (
            f"scipy.linalg.lstsq(gelsd, cond=1e-10) completed; rank={reference_rank}"
        )
    except (ValueError, np.linalg.LinAlgError) as exc:
        reference_x = np.full(matrix.shape[1], np.nan, dtype=np.float64)
        reference_success = False
        reference_status = -1
        reference_message = f"{type(exc).__name__}: {exc}"
    reference_runtime = perf_counter() - reference_started

    objective = objective_diagnostics(system, x)
    reference_objective = objective_diagnostics(system, reference_x)
    stationarity = unrestricted_stationarity(matrix, observation, x)
    reference_stationarity = unrestricted_stationarity(matrix, observation, reference_x)
    comparison = compare_solutions(system, x, reference_x, objective, reference_objective)
    data_residual, data_relative = relative_residual(
        system.matrix_original, system.observation_original, x
    )
    augmented_residual, augmented_relative = relative_residual(matrix, observation, x)
    reasons = []
    if not backend_success or not np.isfinite(x).all():
        reasons.append("production_backend_unsuccessful_or_nonfinite")
    if objective.consistency_relative_error > 1e-12:
        reasons.append("objective_component_inconsistency")
    if stationarity.stationarity_normalised > 1e-8:
        reasons.append("unrestricted_stationarity")
    if not reference_success or not np.isfinite(reference_x).all():
        reasons.append("reference_solver_unsuccessful_or_nonfinite")
    if reference_stationarity.stationarity_normalised > 1e-6:
        reasons.append("reference_stationarity")
    if comparison.objective_gap_protocol > 1e-10:
        reasons.append("independent_objective_gap")
    minimum = float(np.min(x)) if x.size else 0.0
    return VerifiedUnrestrictedResult(
        x=np.asarray(x, dtype=np.float64),
        reference_x=np.asarray(reference_x, dtype=np.float64),
        backend_success=backend_success,
        backend_status=backend_status,
        backend_message=backend_message,
        backend_iterations=None,
        backend_function_evaluations=None,
        reference_success=reference_success,
        reference_status=reference_status,
        reference_message=reference_message,
        reference_iterations=None,
        runtime_seconds=runtime,
        reference_runtime_seconds=reference_runtime,
        data_residual_norm=data_residual,
        data_relative_residual=data_relative,
        augmented_residual_norm=augmented_residual,
        augmented_relative_residual=augmented_relative,
        minimum_coefficient=minimum,
        nonnegativity_violation=max(0.0, -minimum),
        objective=objective,
        reference_objective=reference_objective,
        stationarity=stationarity,
        reference_stationarity=reference_stationarity,
        comparison=comparison,
        validity_pass=not reasons,
        validity_failure_reason=";".join(reasons),
    )


def result_scalar_record(result: VerifiedBoundedResult) -> dict[str, Any]:
    """Flatten non-vector diagnostics for tabular persistence."""
    record: dict[str, Any] = {
        key: value
        for key, value in asdict(result).items()
        if key not in {"x", "reference_x", "objective", "reference_objective", "kkt", "reference_kkt", "comparison"}
    }
    for prefix, value in (
        ("objective", result.objective),
        ("reference_objective", result.reference_objective),
        ("kkt", result.kkt),
        ("reference_kkt", result.reference_kkt),
        ("comparison", result.comparison),
    ):
        for key, item in asdict(value).items():
            if key != "gradient":
                record[f"{prefix}_{key}"] = item
    return record


def unrestricted_result_scalar_record(
    result: VerifiedUnrestrictedResult,
) -> dict[str, Any]:
    """Flatten unrestricted non-vector diagnostics for tabular persistence."""
    record: dict[str, Any] = {
        key: value
        for key, value in asdict(result).items()
        if key
        not in {
            "x",
            "reference_x",
            "objective",
            "reference_objective",
            "stationarity",
            "reference_stationarity",
            "comparison",
        }
    }
    for prefix, value in (
        ("objective", result.objective),
        ("reference_objective", result.reference_objective),
        ("stationarity", result.stationarity),
        ("reference_stationarity", result.reference_stationarity),
        ("comparison", result.comparison),
    ):
        for key, item in asdict(value).items():
            if key != "gradient":
                record[f"{prefix}_{key}"] = item
    return record
