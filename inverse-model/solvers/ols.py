"""Ordinary least squares solvers for multi-leak inverse reconstruction."""

from __future__ import annotations

from typing import Dict, Optional, Tuple

import numpy as np
from scipy.optimize import nnls

from .base import InverseSolver


class OlsSolver(InverseSolver):
    """
    OLS baseline supporting underdetermined systems and batched scenarios.

    Methods:
    - lstsq: uses np.linalg.lstsq per scenario
    - pinv: uses Moore-Penrose pseudoinverse
    """

    def __init__(
        self,
        method: str = "lstsq",
        non_negative: bool = False,
        name: str = "OLS",
    ):
        super().__init__(name=name)
        if method not in {"lstsq", "pinv"}:
            raise ValueError("method must be one of {'lstsq', 'pinv'}")
        self.method = method
        self.non_negative = non_negative
        self.pinv_: Optional[np.ndarray] = None

    def fit(
        self,
        A: np.ndarray,
        y_train: np.ndarray,
        val_data: Optional[Tuple[np.ndarray, np.ndarray]] = None,
    ) -> Dict:
        self.validate_inputs(A, y_train)
        self.pinv_ = np.linalg.pinv(A)
        self.is_fitted = True
        self.fit_info = {
            "solver_name": self.name,
            "objective": "least_squares",
            "regularisation": "none",
            "nonnegative_mode": "posthoc_clip" if self.non_negative else "none",
            "post_hoc_clipping": bool(self.non_negative),
            "true_nonnegative_constraint": False,
            "method": self.method,
            "rank": int(np.linalg.matrix_rank(A)),
            "condition_number": float(np.linalg.cond(A)),
        }
        return self.fit_info

    def _solve_single(self, A: np.ndarray, y_row: np.ndarray) -> np.ndarray:
        if self.non_negative:
            return nnls(A, y_row)[0]

        if self.method == "pinv":
            pinv = self.pinv_ if self.pinv_ is not None else np.linalg.pinv(A)
            x_hat = pinv @ y_row
        else:
            x_hat = np.linalg.lstsq(A, y_row, rcond=None)[0]

        return x_hat

    def solve(self, A: np.ndarray, y: np.ndarray) -> np.ndarray:
        self.validate_inputs(A, y)
        single = y.ndim == 1
        y_batch = y.reshape(1, -1) if single else y

        x_hat = np.vstack([self._solve_single(A, y_row) for y_row in y_batch])
        return x_hat[0] if single else x_hat

    def solve_with_diagnostics(self, A: np.ndarray, y: np.ndarray) -> Tuple[np.ndarray, Dict[str, np.ndarray | float | int]]:
        """Return OLS predictions with residual/rank/conditioning diagnostics."""
        x_hat = self.solve(A, y)
        details = self.solution_diagnostics(
            A,
            y,
            x_hat,
            solver_name=self.name,
            objective="least_squares",
            regularisation="none",
            nonnegative_mode="posthoc_clip" if self.non_negative else "none",
            extra={
                "rank": int(np.linalg.matrix_rank(A)),
                "condition_number": float(np.linalg.cond(A)),
                "method": self.method,
            },
        )
        return x_hat, details
