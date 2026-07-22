"""Positive Elastic Net solver."""

from __future__ import annotations

import warnings
from typing import Dict, Optional, Tuple

import numpy as np
from sklearn.exceptions import ConvergenceWarning
from sklearn.linear_model import ElasticNet

from .base import InverseSolver


class PositiveElasticNetSolver(InverseSolver):
    """Elastic Net with scikit-learn's native positive coefficient constraint."""

    def __init__(
        self,
        alpha: float = 1e-4,
        l1_ratio: float = 0.5,
        normalize_columns: bool = True,
        max_iter: int = 50000,
        tol: float = 1e-6,
        name: str = "PositiveElasticNet",
    ):
        if alpha < 0:
            raise ValueError("alpha must be non-negative")
        if not 0.0 <= l1_ratio <= 1.0:
            raise ValueError("l1_ratio must be in [0, 1]")
        super().__init__(name=name)
        self.alpha = float(alpha)
        self.l1_ratio = float(l1_ratio)
        self.normalize_columns = bool(normalize_columns)
        self.max_iter = int(max_iter)
        self.tol = float(tol)
        self.column_scales_: np.ndarray | None = None
        self.last_diagnostics: Dict = {}

    def _scale_A(self, A: np.ndarray, fit: bool = False) -> np.ndarray:
        if not self.normalize_columns:
            if fit:
                self.column_scales_ = np.ones(A.shape[1], dtype=float)
            return A
        if fit:
            scales = np.linalg.norm(A, axis=0)
            self.column_scales_ = np.where(scales > 1e-12, scales, 1.0)
        elif self.column_scales_ is None:
            self.column_scales_ = np.where(np.linalg.norm(A, axis=0) > 1e-12, np.linalg.norm(A, axis=0), 1.0)
        return A / self.column_scales_

    def _unscale_x(self, x_scaled: np.ndarray) -> np.ndarray:
        if self.column_scales_ is None:
            return x_scaled
        return x_scaled / self.column_scales_

    def fit(
        self,
        A: np.ndarray,
        y_train: np.ndarray,
        val_data: Optional[Tuple[np.ndarray, np.ndarray]] = None,
    ) -> Dict:
        self.validate_inputs(A, y_train)
        self._scale_A(A, fit=True)
        self.is_fitted = True
        self.fit_info = {
            "solver_name": self.name,
            "objective": "elastic_net_positive",
            "regularisation": "elastic_net",
            "alpha": self.alpha,
            "l1_ratio": self.l1_ratio,
            "positive": True,
            "nonnegative_mode": "true_constraint",
            "post_hoc_clipping": False,
            "true_nonnegative_constraint": True,
            "max_iter": self.max_iter,
            "normalize_columns": self.normalize_columns,
        }
        return self.fit_info

    def solve(self, A: np.ndarray, y: np.ndarray) -> np.ndarray:
        self.validate_inputs(A, y)
        if not self.is_fitted:
            self.fit(A, y.reshape(1, -1) if y.ndim == 1 else y)

        single = y.ndim == 1
        y_batch = y.reshape(1, -1) if single else y
        A_solve = self._scale_A(A, fit=False)
        rows = []
        n_iters = []
        converged = []
        for y_row in y_batch:
            model = ElasticNet(
                alpha=self.alpha,
                l1_ratio=self.l1_ratio,
                fit_intercept=False,
                positive=True,
                max_iter=self.max_iter,
                tol=self.tol,
            )
            with warnings.catch_warnings(record=True) as caught:
                warnings.simplefilter("always", category=ConvergenceWarning)
                model.fit(A_solve, y_row)
            x_hat = self._unscale_x(model.coef_)
            rows.append(np.clip(x_hat, 0.0, None))
            n_iters.append(int(model.n_iter_))
            converged.append(not any(issubclass(w.category, ConvergenceWarning) for w in caught))

        x = np.vstack(rows)
        active_count = np.sum(x > 1e-10, axis=1).astype(int)
        diagnostics = self.solution_diagnostics(
            A,
            y,
            x[0] if single else x,
            solver_name=self.name,
            objective="elastic_net_positive",
            regularisation="elastic_net",
            alpha=self.alpha,
            nonnegative_mode="true_constraint",
            active_count=active_count,
            convergence_status="converged" if all(converged) else "warning",
            extra={
                "l1_ratio": self.l1_ratio,
                "positive": True,
                "max_iter": self.max_iter,
                "n_iter": int(n_iters[0]) if single else np.asarray(n_iters, dtype=int),
                "converged": bool(converged[0]) if single else np.asarray(converged, dtype=bool),
            },
        )
        self.last_diagnostics = diagnostics
        return x[0] if single else x

    def solve_with_diagnostics(self, A: np.ndarray, y: np.ndarray):
        """Return positive Elastic Net predictions with convergence metadata."""
        x = self.solve(A, y)
        return x, self.last_diagnostics
