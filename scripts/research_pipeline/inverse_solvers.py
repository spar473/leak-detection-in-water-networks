"""OLS, Ridge, LASSO, and Elastic Net solvers for the linear leak inverse problem."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from sklearn.exceptions import ConvergenceWarning
from sklearn.linear_model import ElasticNet, Lasso
import warnings


@dataclass
class SolverResult:
    """Container for one inverse solve."""

    method: str
    x_hat: np.ndarray
    residual_norm: float
    sparsity: int
    lambda_value: float | None


def solve_ols(A: np.ndarray, y: np.ndarray) -> np.ndarray:
    """Solve min ||Ax - y||_2^2 with NumPy least squares."""
    return np.linalg.lstsq(A, y, rcond=None)[0]


def solve_ridge(A: np.ndarray, y: np.ndarray, alpha: float = 1e-3, non_negative: bool = False) -> np.ndarray:
    """Closed-form Ridge solve: min ||Ax - y||_2^2 + alpha ||x||_2^2."""
    n = A.shape[1]
    x = np.linalg.pinv(A.T @ A + float(alpha) * np.eye(n)) @ A.T @ y
    return np.maximum(x, 0.0) if non_negative else x


def solve_lasso(A: np.ndarray, y: np.ndarray, alpha: float = 1e-4, non_negative: bool = True) -> np.ndarray:
    """LASSO solve with column normalisation and coefficient unscaling."""
    scales = np.linalg.norm(A, axis=0)
    scales = np.where(scales > 1e-12, scales, 1.0)
    A_scaled = A / scales
    model = Lasso(alpha=float(alpha), fit_intercept=False, max_iter=50000, positive=bool(non_negative))
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", category=ConvergenceWarning)
        model.fit(A_scaled, y)
    return model.coef_ / scales


def solve_elastic_net(
    A: np.ndarray,
    y: np.ndarray,
    alpha: float = 1e-4,
    l1_ratio: float = 0.5,
    non_negative: bool = True,
) -> np.ndarray:
    """Elastic Net solve with column normalisation and coefficient unscaling."""
    scales = np.linalg.norm(A, axis=0)
    scales = np.where(scales > 1e-12, scales, 1.0)
    A_scaled = A / scales
    model = ElasticNet(
        alpha=float(alpha),
        l1_ratio=float(l1_ratio),
        fit_intercept=False,
        max_iter=50000,
        positive=bool(non_negative),
    )
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", category=ConvergenceWarning)
        model.fit(A_scaled, y)
    return model.coef_ / scales


def solve_all_methods(
    A: np.ndarray,
    y: np.ndarray,
    ridge_alpha: float = 1e-3,
    lasso_alpha: float = 1e-4,
    elastic_net_alpha: float = 1e-4,
    elastic_net_l1_ratio: float = 0.5,
) -> dict[str, SolverResult]:
    """Run all inverse solvers on one measurement vector."""
    raw = {
        "OLS": (solve_ols(A, y), None),
        "Ridge": (solve_ridge(A, y, ridge_alpha, non_negative=True), ridge_alpha),
        "LASSO": (solve_lasso(A, y, lasso_alpha, non_negative=True), lasso_alpha),
        "ElasticNet": (solve_elastic_net(A, y, elastic_net_alpha, elastic_net_l1_ratio, non_negative=True), elastic_net_alpha),
    }
    results: dict[str, SolverResult] = {}
    for method, (x_hat, lam) in raw.items():
        residual = A @ x_hat - y
        results[method] = SolverResult(
            method=method,
            x_hat=x_hat,
            residual_norm=float(np.linalg.norm(residual)),
            sparsity=int(np.sum(np.abs(x_hat) > 1e-8)),
            lambda_value=lam,
        )
    return results


def ridge_l_curve(A: np.ndarray, y: np.ndarray, lambdas: np.ndarray) -> list[dict[str, float]]:
    """Compute Ridge residual and solution norms for L-curve plots."""
    rows = []
    for lam in lambdas:
        x = solve_ridge(A, y, float(lam), non_negative=True)
        rows.append(
            {
                "lambda": float(lam),
                "residual_norm": float(np.linalg.norm(A @ x - y)),
                "solution_norm": float(np.linalg.norm(x)),
            }
        )
    return rows

