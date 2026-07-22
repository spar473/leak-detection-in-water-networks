"""True non-negative Ridge solver."""

from __future__ import annotations

from types import SimpleNamespace
from typing import Dict, Optional, Tuple

import numpy as np
from scipy.optimize import lsq_linear, nnls

from .base import InverseSolver


class PositiveRidgeSolver(InverseSolver):
    """Solve min ||A x - y||_2^2 + alpha ||x||_2^2 subject to x >= 0."""

    def __init__(
        self,
        alpha: float = 1e-3,
        tol: float = 1e-10,
        max_iter: int | None = None,
        name: str = "PositiveRidge",
    ):
        if alpha < 0:
            raise ValueError("alpha must be non-negative")
        super().__init__(name=name)
        self.alpha = float(alpha)
        self.tol = float(tol)
        self.max_iter = max_iter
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
            "objective": "ridge_nonnegative",
            "regularisation": "l2",
            "alpha": self.alpha,
            "lambda": self.alpha,
            "nonnegative_mode": "true_constraint",
            "post_hoc_clipping": False,
            "true_nonnegative_constraint": True,
            "solve_method": "scipy.optimize.lsq_linear_augmented",
            "rank": int(np.linalg.matrix_rank(A)),
            "condition_number": float(np.linalg.cond(A)),
        }
        return self.fit_info

    def _augmented_system(self, A: np.ndarray, y_row: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        if self.alpha == 0.0:
            return A, y_row
        n = A.shape[1]
        A_aug = np.vstack([A, np.sqrt(self.alpha) * np.eye(n)])
        y_aug = np.concatenate([y_row, np.zeros(n, dtype=float)])
        return A_aug, y_aug

    def _solve_single(self, A: np.ndarray, y_row: np.ndarray):
        if self.alpha == 0.0:
            x_hat, residual = nnls(A, y_row)
            return x_hat, SimpleNamespace(
                success=True,
                message="solved by scipy.optimize.nnls because alpha=0",
                optimality=0.0,
                cost=0.5 * float(residual) ** 2,
            )
        A_aug, y_aug = self._augmented_system(A, y_row)
        result = lsq_linear(
            A_aug,
            y_aug,
            bounds=(0.0, np.inf),
            method="trf",
            tol=self.tol,
            lsq_solver="exact",
            max_iter=self.max_iter,
        )
        x_hat = np.clip(result.x, 0.0, None)
        return x_hat, result

    def solve(self, A: np.ndarray, y: np.ndarray) -> np.ndarray:
        self.validate_inputs(A, y)
        single = y.ndim == 1
        y_batch = y.reshape(1, -1) if single else y

        rows = []
        successes = []
        statuses = []
        optimalities = []
        costs = []
        for y_row in y_batch:
            x_hat, result = self._solve_single(A, y_row)
            rows.append(x_hat)
            successes.append(bool(result.success))
            statuses.append(str(result.message))
            optimalities.append(float(result.optimality))
            costs.append(float(result.cost))

        x = np.vstack(rows)
        active_count = np.sum(x > 1e-10, axis=1).astype(int)
        regularisation_norm = np.linalg.norm(x, ord=2, axis=1)
        diagnostics = self.solution_diagnostics(
            A,
            y,
            x[0] if single else x,
            solver_name=self.name,
            objective="ridge_nonnegative",
            regularisation="l2",
            alpha=self.alpha,
            lambda_value=self.alpha,
            nonnegative_mode="true_constraint",
            active_count=active_count,
            convergence_status="converged" if all(successes) else "failed",
            extra={
                "regularisation_norm": float(regularisation_norm[0]) if single else regularisation_norm,
                "success": bool(successes[0]) if single else np.asarray(successes, dtype=bool),
                "converged": bool(successes[0]) if single else np.asarray(successes, dtype=bool),
                "solve_method": "scipy.optimize.lsq_linear_augmented",
                "solver_messages": statuses[0] if single else statuses,
                "optimality": float(optimalities[0]) if single else np.asarray(optimalities, dtype=float),
                "cost": float(costs[0]) if single else np.asarray(costs, dtype=float),
            },
        )
        self.last_diagnostics = diagnostics
        return x[0] if single else x

    def solve_with_diagnostics(self, A: np.ndarray, y: np.ndarray):
        """Return positive Ridge predictions with true-constraint diagnostics."""
        x = self.solve(A, y)
        return x, self.last_diagnostics
