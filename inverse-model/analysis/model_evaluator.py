"""Fair model comparison with shared validation protocol."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, Iterable, Optional

import numpy as np

from metrics import LeakLocalizationMetrics
from solvers import LassoSolver, RidgeSolver
from solvers.ols import OlsSolver


@dataclass
class ModelSpec:
    name: str
    lambda_grid: Optional[np.ndarray] = None
    params: Optional[Dict[str, Any]] = None


class ModelEvaluator:
    """Fit, tune, and evaluate OLS/LASSO/Ridge under identical validation rules."""

    def __init__(
        self,
        model_specs: Iterable[ModelSpec],
        selection_metric: str = "nrmse",
        true_threshold: float = 1e-6,
    ):
        self.model_specs = list(model_specs)
        self.selection_metric = selection_metric
        self.true_threshold = true_threshold

    @staticmethod
    def _instantiate_solver(spec: ModelSpec):
        params = spec.params or {}
        lower = spec.name.lower()
        if lower == "lasso":
            return LassoSolver(verbose=0, **params)
        if lower == "ridge":
            ridge_params = {"use_closed_form": True, **params}
            return RidgeSolver(verbose=0, **ridge_params)
        if lower == "ols":
            return OlsSolver(**params)
        raise ValueError(f"Unsupported model: {spec.name}")

    def _score(self, x_true: np.ndarray, x_pred: np.ndarray, A: np.ndarray, y_true: np.ndarray) -> float:
        metrics = LeakLocalizationMetrics.all_metrics(x_true, x_pred, A, y_true=y_true)
        if self.selection_metric == "top_1_accuracy":
            return float(metrics["top_1_accuracy"])
        if self.selection_metric == "top_3_accuracy":
            return float(metrics["top_3_accuracy"])
        return -float(metrics["nrmse"])

    def _fit_select_lambda(
        self,
        spec: ModelSpec,
        A: np.ndarray,
        y_train: np.ndarray,
        x_val: np.ndarray,
        y_val: np.ndarray,
    ) -> Dict[str, Any]:
        solver = self._instantiate_solver(spec)
        model_name = spec.name.lower()

        if model_name == "ols":
            solver.fit(A, y_train)
            x_val_hat = solver.solve(A, y_val)
            best_score = self._score(x_val, x_val_hat, A, y_val)
            return {
                "solver": solver,
                "best_lambda": None,
                "best_score": best_score,
                "validation": [{"lambda": None, "score": best_score}],
            }

        if spec.lambda_grid is None:
            raise ValueError(f"{spec.name} requires lambda_grid")

        scores = []
        best_lambda = None
        best_score = -np.inf

        # Fit once for scaler/metadata and use explicit per-lambda solves.
        solver.fit(A, y_train)

        for lambda_ in spec.lambda_grid:
            lambda_ = float(lambda_)
            x_val_hat = solver.solve_with_lambda(A, y_val, lambda_)
            score = self._score(x_val, x_val_hat, A, y_val)
            scores.append({"lambda": lambda_, "score": float(score)})
            if score > best_score:
                best_score = float(score)
                best_lambda = lambda_

        return {
            "solver": solver,
            "best_lambda": best_lambda,
            "best_score": best_score,
            "validation": scores,
        }

    def evaluate(
        self,
        A: np.ndarray,
        x_train: np.ndarray,
        y_train: np.ndarray,
        x_val: np.ndarray,
        y_val: np.ndarray,
        x_test: np.ndarray,
        y_test: np.ndarray,
        y_test_clean: Optional[np.ndarray] = None,
    ) -> Dict[str, Any]:
        """Run fair per-model lambda selection and test evaluation."""
        output: Dict[str, Any] = {
            "models": {},
            "selection_metric": self.selection_metric,
        }

        y_eval = y_test_clean if y_test_clean is not None else y_test

        for spec in self.model_specs:
            fit_info = self._fit_select_lambda(spec, A, y_train, x_val, y_val)
            solver = fit_info["solver"]
            lambda_sel = fit_info["best_lambda"]

            if spec.name.lower() == "ols":
                x_test_hat = solver.solve(A, y_test)
                residuals = y_test - x_test_hat @ A.T
                diagnostics = {
                    "rank": int(np.linalg.matrix_rank(A)),
                    "condition_number": float(np.linalg.cond(A)),
                    "residual_norm_mean": float(np.mean(np.linalg.norm(residuals, axis=1))),
                }
            else:
                x_test_hat = solver.solve_with_lambda(A, y_test, float(lambda_sel))
                residuals = y_test - x_test_hat @ A.T
                diagnostics = {
                    "rank": int(np.linalg.matrix_rank(A)),
                    "condition_number": float(np.linalg.cond(A)),
                    "residual_norm_mean": float(np.mean(np.linalg.norm(residuals, axis=1))),
                }

            metrics = LeakLocalizationMetrics.all_metrics(x_test, x_test_hat, A, y_true=y_eval)
            metrics["recall_at_1"] = LeakLocalizationMetrics.recall_at_k(
                x_test,
                x_test_hat,
                k=1,
                threshold=self.true_threshold,
            )
            metrics["recall_at_3"] = LeakLocalizationMetrics.recall_at_k(
                x_test,
                x_test_hat,
                k=3,
                threshold=self.true_threshold,
            )

            output["models"][spec.name.lower()] = {
                "lambda_selected": lambda_sel,
                "validation": fit_info["validation"],
                "metrics": metrics,
                "diagnostics": diagnostics,
                "x_test_hat": x_test_hat,
            }

        return output
