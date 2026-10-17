"""Methods and diagnostics for stress-testing linear leak localisation."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from scipy.optimize import least_squares, lsq_linear
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import brier_score_loss, roc_auc_score


def incidence_difference_matrix(num_nodes: int, edges: list[tuple[int, int]]) -> np.ndarray:
    """Return an edge-by-node first-difference matrix for graph total variation."""
    matrix = np.zeros((len(edges), int(num_nodes)), dtype=float)
    for row, (source, target) in enumerate(edges):
        matrix[row, int(source)] = 1.0
        matrix[row, int(target)] = -1.0
    return matrix


def soft_threshold(values: np.ndarray, threshold: float) -> np.ndarray:
    """Elementwise soft thresholding."""
    raw = np.asarray(values, dtype=float)
    return np.sign(raw) * np.maximum(np.abs(raw) - float(threshold), 0.0)


def solve_graph_fused_lasso(
    A: np.ndarray,
    y: np.ndarray,
    graph_difference: np.ndarray,
    *,
    alpha: float,
    gamma: float,
    rho: float = 1.0,
    max_iter: int = 2_000,
    tolerance: float = 1e-7,
) -> np.ndarray:
    """Solve non-negative graph-fused LASSO with consensus ADMM.

    The objective is ``0.5 ||Ax-y||² + alpha ||x||₁ + gamma ||Dx||₁``
    subject to ``x >= 0``. ``D`` is the graph first-difference matrix.
    """
    design = np.asarray(A, dtype=float)
    observed = np.asarray(y, dtype=float)
    difference = np.asarray(graph_difference, dtype=float)
    if design.ndim != 2 or observed.shape != (design.shape[0],):
        raise ValueError("A and y have incompatible shapes")
    if difference.ndim != 2 or difference.shape[1] != design.shape[1]:
        raise ValueError("graph_difference must have one column per coefficient")
    if min(alpha, gamma, rho) < 0.0 or rho == 0.0:
        raise ValueError("penalties must be non-negative and rho must be positive")

    coefficient_count = design.shape[1]
    system = design.T @ design + rho * (np.eye(coefficient_count) + difference.T @ difference)
    inverse = np.linalg.pinv(system)
    rhs_data = design.T @ observed
    x = np.zeros(coefficient_count, dtype=float)
    z = np.zeros_like(x)
    dual_z = np.zeros_like(x)
    w = np.zeros(difference.shape[0], dtype=float)
    dual_w = np.zeros_like(w)

    for _ in range(int(max_iter)):
        previous_z = z.copy()
        previous_w = w.copy()
        x = inverse @ (rhs_data + rho * (z - dual_z) + rho * difference.T @ (w - dual_w))
        z = np.maximum(soft_threshold(x + dual_z, alpha / rho), 0.0)
        dx = difference @ x
        w = soft_threshold(dx + dual_w, gamma / rho)
        dual_z += x - z
        dual_w += dx - w

        primal = np.sqrt(np.linalg.norm(x - z) ** 2 + np.linalg.norm(dx - w) ** 2)
        dual = rho * np.sqrt(np.linalg.norm(z - previous_z) ** 2 + np.linalg.norm(difference.T @ (w - previous_w)) ** 2)
        scale = max(1.0, np.linalg.norm(x), np.linalg.norm(z), np.linalg.norm(w))
        if max(primal, dual) <= tolerance * scale:
            break
    return np.maximum(z, 0.0)


def solve_huber_ridge(
    A: np.ndarray,
    y: np.ndarray,
    *,
    alpha: float,
    delta: float = 1.5,
    max_iter: int = 100,
    tolerance: float = 1e-7,
) -> np.ndarray:
    """Non-negative Huber regression using iteratively reweighted Ridge."""
    design = np.asarray(A, dtype=float)
    observed = np.asarray(y, dtype=float)
    if design.ndim != 2 or observed.shape != (design.shape[0],):
        raise ValueError("A and y have incompatible shapes")
    if alpha < 0.0 or delta <= 0.0:
        raise ValueError("alpha must be non-negative and delta must be positive")
    coefficient_count = design.shape[1]
    x = np.zeros(coefficient_count, dtype=float)
    identity = np.eye(coefficient_count)
    for _ in range(int(max_iter)):
        residual = design @ x - observed
        centre = float(np.median(residual))
        scale = max(1.4826 * float(np.median(np.abs(residual - centre))), 1e-10)
        cutoff = delta * scale
        weights = np.minimum(1.0, cutoff / np.maximum(np.abs(residual), 1e-15))
        augmented_A = np.vstack([design * np.sqrt(weights)[:, None], np.sqrt(alpha) * identity])
        augmented_y = np.concatenate([observed * np.sqrt(weights), np.zeros(coefficient_count)])
        updated = lsq_linear(augmented_A, augmented_y, bounds=(0.0, np.inf), lsmr_tol="auto").x
        if np.linalg.norm(updated - x) <= tolerance * max(1.0, np.linalg.norm(x)):
            x = updated
            break
        x = updated
    return np.maximum(x, 0.0)


@dataclass(frozen=True)
class OracleFit:
    rates: np.ndarray
    residual_norm: float
    converged: bool
    function_evaluations: int


def oracle_linear_fit(A: np.ndarray, observed: np.ndarray, support: tuple[int, ...]) -> OracleFit:
    """Fit non-negative rates on the known true support."""
    subset = np.asarray(A[:, support], dtype=float)
    result = lsq_linear(subset, np.asarray(observed, dtype=float), bounds=(0.0, np.inf), lsmr_tol="auto")
    residual = subset @ result.x - observed
    return OracleFit(np.asarray(result.x), float(np.linalg.norm(residual)), bool(result.success), 0)


def oracle_nonlinear_fit(
    refiner,
    observed: np.ndarray,
    support: tuple[int, ...],
    initial_rates: np.ndarray,
) -> OracleFit:
    """Fit full hydraulic responses while holding the true support fixed."""
    leak_min, leak_max = float(refiner.leak_min), float(refiner.leak_max)
    span = leak_max - leak_min
    initial = np.clip((np.asarray(initial_rates, dtype=float) - leak_min) / span, 0.0, 1.0)
    last_heads = refiner.baseline_heads
    last_converged = True

    def residual(parameters: np.ndarray) -> np.ndarray:
        nonlocal last_heads, last_converged
        rates = leak_min + parameters * span
        predicted, hydraulic = refiner.simulate(support, rates, initial_heads=last_heads)
        last_converged = bool(hydraulic.get("converged", False))
        if not last_converged:
            return np.full_like(observed, 1e6)
        last_heads = np.asarray(hydraulic["heads"], dtype=float)
        return predicted - observed

    result = least_squares(
        residual,
        x0=initial,
        bounds=(0.0, 1.0),
        max_nfev=60,
        ftol=1e-11,
        xtol=1e-11,
        gtol=1e-14,
    )
    rates = leak_min + np.asarray(result.x, dtype=float) * span
    return OracleFit(
        rates=rates,
        residual_norm=float(np.linalg.norm(residual(result.x))),
        converged=bool(result.success and last_converged),
        function_evaluations=int(result.nfev),
    )


def ranking_confidence(x_hat: np.ndarray, eligible: list[int]) -> tuple[float, float, float]:
    """Return top score, runner-up score, and scale-free ranking margin."""
    scores = np.sort(np.abs(np.asarray(x_hat, dtype=float)[eligible]))[::-1]
    first = float(scores[0]) if scores.size else 0.0
    second = float(scores[1]) if scores.size > 1 else 0.0
    margin = (first - second) / max(first, np.finfo(float).eps)
    return first, second, float(np.clip(margin, 0.0, 1.0))


def expected_calibration_error(
    probabilities: np.ndarray,
    outcomes: np.ndarray,
    *,
    bins: int = 10,
) -> float:
    """Compute equal-width expected calibration error."""
    probability = np.asarray(probabilities, dtype=float)
    outcome = np.asarray(outcomes, dtype=float)
    edges = np.linspace(0.0, 1.0, int(bins) + 1)
    total = max(len(probability), 1)
    error = 0.0
    for index in range(len(edges) - 1):
        if index == len(edges) - 2:
            selected = (probability >= edges[index]) & (probability <= edges[index + 1])
        else:
            selected = (probability >= edges[index]) & (probability < edges[index + 1])
        if np.any(selected):
            error += float(np.sum(selected)) / total * abs(float(np.mean(probability[selected])) - float(np.mean(outcome[selected])))
    return error


def fit_error_calibrator(
    calibration_features: np.ndarray,
    calibration_hits: np.ndarray,
    test_features: np.ndarray,
) -> tuple[np.ndarray, LogisticRegression | None]:
    """Fit a Platt-style correctness model, with a constant safe fallback."""
    features = np.asarray(calibration_features, dtype=float)
    hits = np.asarray(calibration_hits, dtype=int)
    if np.unique(hits).size < 2:
        return np.full(len(test_features), float(np.mean(hits))), None
    model = LogisticRegression(C=1.0, max_iter=5_000, class_weight="balanced")
    model.fit(features, hits)
    return model.predict_proba(np.asarray(test_features, dtype=float))[:, 1], model


def calibration_metrics(probabilities: np.ndarray, outcomes: np.ndarray) -> dict[str, float]:
    """Summarise probabilistic correctness calibration."""
    probability = np.asarray(probabilities, dtype=float)
    outcome = np.asarray(outcomes, dtype=int)
    auc = float("nan") if np.unique(outcome).size < 2 else float(roc_auc_score(outcome, probability))
    return {
        "brier_score": float(brier_score_loss(outcome, probability)),
        "expected_calibration_error": expected_calibration_error(probability, outcome),
        "roc_auc": auc,
        "mean_predicted_confidence": float(np.mean(probability)),
        "observed_accuracy": float(np.mean(outcome)),
    }
