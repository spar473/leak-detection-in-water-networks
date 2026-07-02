"""True non-negative least-squares solver."""

from __future__ import annotations

import warnings
from typing import Dict, Optional, Tuple

import numpy as np
from scipy.optimize import lsq_linear, nnls

from .base import InverseSolver


class NNLSSolver(InverseSolver):
    """Solve min ||A x - y||_2 subject to x >= 0."""

    def __init__(
        self,
        maxiter: int | None = None,
        fallback_tol: float = 1e-10,
        name: str = "NNLS",
    ):
        super().__init__(name=name)
        self.maxiter = maxiter
        self.fallback_tol = float(fallback_tol)
        self.last_diagnostics: Dict = {}

    def fit(
        self,
        A: np.ndarray,
        y_train: np.ndarray,
        val_data: Optional[Tuple[np.ndarray, np.ndarray]] = None,
    ) -> Dict:
        self.validate_inputs(A, y_train)
        self.is_fitted = True
        self.fit_info = {
            "solver_name": self.name,
            "objective": "least_squares_nonnegative",
            "regularisation": "none",
            "nonnegative_mode": "true_constraint",
            "post_hoc_clipping": False,
            "true_nonnegative_constraint": True,
            "solve_method": "scipy.optimize.nnls",
            "rank": int(np.linalg.matrix_rank(A)),
            "condition_number": float(np.linalg.cond(A)),
        }
        return self.fit_info

    def _solve_single(self, A: np.ndarray, y_row: np.ndarray) -> tuple[np.ndarray, float, str, bool, str]:
        iteration_cap = int(self.maxiter) if self.maxiter is not None else max(1000, 20 * A.shape[1])
        try:
            x_hat, residual_norm = nnls(A, y_row, maxiter=iteration_cap)
            return x_hat, float(residual_norm), "scipy.optimize.nnls", True, "converged"
        except RuntimeError as exc:
            if "Maximum number of iterations reached" not in str(exc):
                raise
            warnings.warn(
                "scipy.optimize.nnls reached its iteration cap; falling back to scipy.optimize.lsq_linear.",
                RuntimeWarning,
                stacklevel=2,
            )
            result = lsq_linear(
                A,
                y_row,
                bounds=(0.0, np.inf),
                method="trf",
                tol=self.fallback_tol,
                lsq_solver="exact",
                max_iter=iteration_cap,
            )
            if not result.success:
                raise RuntimeError(f"NNLS fallback failed: {result.message}") from exc
            x_hat = np.clip(result.x, 0.0, None)
            residual_norm = float(np.linalg.norm(A @ x_hat - y_row))
            return x_hat, residual_norm, "scipy.optimize.lsq_linear", bool(result.success), str(result.message)

    def solve(self, A: np.ndarray, y: np.ndarray) -> np.ndarray:
        self.validate_inputs(A, y)
        single = y.ndim == 1
        y_batch = y.reshape(1, -1) if single else y

        rows = []
        residual_norms = []
        methods = []
        successes = []
        statuses = []
        for y_row in y_batch:
            x_hat, residual_norm, method, success, status = self._solve_single(A, y_row)
            rows.append(x_hat)
            residual_norms.append(residual_norm)
            methods.append(method)
            successes.append(success)
            statuses.append(status)

        x = np.vstack(rows)
        active_count = np.sum(x > 1e-10, axis=1).astype(int)
        diagnostics = self.solution_diagnostics(
            A,
            y,
            x[0] if single else x,
            solver_name=self.name,
            objective="least_squares_nonnegative",
            regularisation="none",
            nonnegative_mode="true_constraint",
            active_count=active_count,
            convergence_status="converged" if all(successes) else "failed",
            extra={
                "residual_norm": float(residual_norms[0]) if single else np.asarray(residual_norms, dtype=float),
                "success": bool(successes[0]) if single else np.asarray(successes, dtype=bool),
                "converged": bool(successes[0]) if single else np.asarray(successes, dtype=bool),
                "solve_method": methods[0] if len(set(methods)) == 1 else methods,
                "solver_messages": statuses[0] if single else statuses,
            },
        )
        self.last_diagnostics = diagnostics
        return x[0] if single else x

    def solve_with_diagnostics(self, A: np.ndarray, y: np.ndarray):
        """Return NNLS predictions with true-constraint diagnostics."""
        x = self.solve(A, y)
        return x, self.last_diagnostics
