"""
LASSO solver for leak localization.

Formulation: min ||A @ x - y||^2 + lambda * ||x||_1

Uses sensor-wise cross-validation for automatic lambda selection.
"""

import numpy as np
from typing import Dict, Optional, Tuple, List
from sklearn.linear_model import Lasso
from sklearn.exceptions import ConvergenceWarning
import warnings

from .base import InverseSolver


class LassoSolver(InverseSolver):
    """
    LASSO solver with cross-validation for lambda selection.
    
    Attributes:
        lasso_model: Fitted LassoCV model (or manual Lasso)
        lambda_: Selected regularization parameter
        cv_folds: Number of cross-validation folds
        lambda_range: Range of lambdas to test [min, max]
        verbose: Verbosity level
    """
    
    def __init__(
        self,
        lambda_range: Tuple[float, float] = (1e-4, 1e-1),
        cv_folds: int = 5,
        n_lambdas: int = 25,
        non_negative: bool = False,
        normalize_columns: bool = True,
        verbose: int = 1,
        name: str = "LASSO"
    ):
        """
        Initialize LASSO solver.
        
        Args:
            lambda_range: (lambda_min, lambda_max) for grid search
            cv_folds: Number of CV folds for lambda selection
            n_lambdas: Number of lambda values to evaluate on a log grid
            non_negative: Clip predicted leaks to be >= 0
            normalize_columns: Scale columns of A before fitting and unscale predictions
            verbose: Verbosity (0=quiet, 1=info, 2=debug)
            name: Solver name
        """
        super().__init__(name=name)
        self.lambda_range = lambda_range
        self.cv_folds = cv_folds
        self.n_lambdas = n_lambdas
        self.non_negative = non_negative
        self.normalize_columns = normalize_columns
        self.verbose = verbose
        
        self.lambda_ = None
        self.lambdas_tested = None
        self.cv_scores = None
        self.column_scales_ = None

    def _scale_A(self, A: np.ndarray, fit: bool = False) -> np.ndarray:
        """
        Optionally normalize sensitivity columns for fair LASSO regularization.

        If A_scaled[:, j] = A[:, j] / s_j, LASSO solves for z where
        y ~= A_scaled @ z. Original leak rates are x_j = z_j / s_j.
        """
        if not self.normalize_columns:
            if fit:
                self.column_scales_ = np.ones(A.shape[1], dtype=float)
            return A

        if fit:
            scales = np.linalg.norm(A, axis=0)
            self.column_scales_ = np.where(scales > 1e-12, scales, 1.0)
        elif self.column_scales_ is None:
            raise RuntimeError("LASSO column scales are missing. Call fit() first.")

        return A / self.column_scales_

    def _unscale_x(self, x_scaled: np.ndarray) -> np.ndarray:
        """Convert coefficients from scaled-A units back to leak-rate units."""
        if self.column_scales_ is None:
            return x_scaled
        return x_scaled / self.column_scales_

    @staticmethod
    def _kfold_indices(n_items: int, n_folds: int, rng: np.random.RandomState):
        """Create deterministic shuffled folds of row indices."""
        n_folds = max(2, min(n_folds, n_items))
        perm = rng.permutation(n_items)
        return np.array_split(perm, n_folds)

    def _cv_score_lambda(self, A: np.ndarray, y_train: np.ndarray, lambda_: float) -> float:
        """
        Row-wise CV over sensor equations.

        For each scenario and fold, fit on a subset of sensor rows and
        evaluate reconstruction MSE on held-out sensor rows.
        """
        num_sensors = A.shape[0]
        rng = np.random.RandomState(0)
        folds = self._kfold_indices(num_sensors, self.cv_folds, rng)

        fold_errors: List[float] = []
        all_idx = np.arange(num_sensors)

        for y_scenario in y_train:
            for val_idx in folds:
                if len(val_idx) == 0:
                    continue

                train_idx = np.setdiff1d(all_idx, val_idx, assume_unique=False)
                if len(train_idx) == 0:
                    continue

                model = Lasso(
                    alpha=lambda_,
                    fit_intercept=False,
                    max_iter=50000,
                )
                with warnings.catch_warnings():
                    warnings.simplefilter("ignore", category=ConvergenceWarning)
                    model.fit(A[train_idx, :], y_scenario[train_idx])
                x_hat = model.coef_

                if self.non_negative:
                    x_hat = np.clip(x_hat, 0.0, None)

                y_val_pred = A[val_idx, :] @ x_hat
                mse = float(np.mean((y_scenario[val_idx] - y_val_pred) ** 2))
                fold_errors.append(mse)

        return float(np.mean(fold_errors)) if fold_errors else float("inf")
    
    def fit(
        self,
        A: np.ndarray,
        y_train: np.ndarray,
        val_data: Optional[Tuple[np.ndarray, np.ndarray]] = None,
    ) -> Dict:
        """
        Fit LASSO with cross-validation to find best lambda.
        
        Args:
            A: Sensitivity matrix, shape (num_sensors, num_nodes)
            y_train: Training measurements, shape (num_scenarios, num_sensors)
                     or (num_sensors,) for single scenario
            val_data: Unused (kept for interface compatibility)
        
        Returns:
            Dictionary with fit information
        """
        self.validate_inputs(A, y_train)
        
        # Handle single scenario
        if y_train.ndim == 1:
            y_train = y_train.reshape(1, -1)
        
        num_nodes = A.shape[1]
        num_scenarios = y_train.shape[0]
        
        A_fit = self._scale_A(A, fit=True)

        # Generate lambda sequence (log scale)
        lambda_min, lambda_max = self.lambda_range
        lambdas = np.logspace(np.log10(lambda_min), np.log10(lambda_max), self.n_lambdas)
        
        if self.verbose >= 1:
            print(f"[LASSO] Fitting with {num_scenarios} scenarios, "
                  f"{num_nodes} nodes")
            print(f"[LASSO] Lambda range: [{lambda_min:.2e}, {lambda_max:.2e}]")

        cv_scores: List[float] = []
        for lam in lambdas:
            score = self._cv_score_lambda(A_fit, y_train, lam)
            cv_scores.append(score)

        best_idx = int(np.argmin(cv_scores))
        self.lambda_ = float(lambdas[best_idx])
        self.lambdas_tested = lambdas
        self.cv_scores = cv_scores
        self.is_fitted = True
        
        self.fit_info = {
            "lambda_selected": self.lambda_,
            "cv_folds": self.cv_folds,
            "lambda_range": self.lambda_range,
            "n_lambdas": self.n_lambdas,
            "normalize_columns": self.normalize_columns,
            "num_scenarios_trained": num_scenarios,
            "num_nodes": num_nodes,
            "cv_scores": cv_scores,
        }
        
        if self.verbose >= 1:
            print(f"[LASSO] Best lambda: {self.lambda_:.4e}")
            print(f"[LASSO] Fitted with {num_scenarios} scenarios")
        
        return self.fit_info
    
    def solve(self, A: np.ndarray, y: np.ndarray) -> np.ndarray:
        """
        Solve inverse problem using fitted LASSO.
        
        Args:
            A: Sensitivity matrix, shape (num_sensors, num_nodes)
            y: Measurements, shape (num_sensors,) or (num_scenarios, num_sensors)
        
        Returns:
            Leak vector x, shape (num_nodes,) or (num_scenarios, num_nodes)
        """
        self.validate_inputs(A, y)
        
        if not self.is_fitted:
            raise RuntimeError("LASSO solver not fitted. Call fit() first.")
        
        # Handle single vs multiple scenarios
        single_scenario = y.ndim == 1
        if single_scenario:
            y = y.reshape(1, -1)
        
        num_scenarios = y.shape[0]
        num_nodes = A.shape[1]
        A_solve = self._scale_A(A, fit=False)
        
        # Solve for each scenario
        x_solutions = np.zeros((num_scenarios, num_nodes))
        
        for scenario_idx in range(num_scenarios):
            y_scenario = y[scenario_idx]

            lasso_fixed = Lasso(
                alpha=self.lambda_,
                fit_intercept=False,
                max_iter=50000,
            )
            with warnings.catch_warnings():
                warnings.simplefilter("ignore", category=ConvergenceWarning)
                lasso_fixed.fit(A_solve, y_scenario)
            x_hat = self._unscale_x(lasso_fixed.coef_)

            if self.non_negative:
                x_hat = np.clip(x_hat, 0.0, None)

            x_solutions[scenario_idx] = x_hat
        
        if single_scenario:
            return x_solutions[0]
        else:
            return x_solutions
    
    def solve_with_lambda(self, A: np.ndarray, y: np.ndarray, lambda_: float) -> np.ndarray:
        """
        Solve with a specific lambda value (useful for sensitivity analysis).
        
        Args:
            A: Sensitivity matrix
            y: Measurements
            lambda_: Regularization parameter
        
        Returns:
            Leak vector x
        """
        single_scenario = y.ndim == 1
        if single_scenario:
            y = y.reshape(1, -1)
        
        num_scenarios = y.shape[0]
        num_nodes = A.shape[1]
        A_solve = self._scale_A(A, fit=False)
        x_solutions = np.zeros((num_scenarios, num_nodes))
        
        for scenario_idx in range(num_scenarios):
            y_scenario = y[scenario_idx]
            lasso = Lasso(alpha=lambda_, fit_intercept=False, max_iter=50000)
            with warnings.catch_warnings():
                warnings.simplefilter("ignore", category=ConvergenceWarning)
                lasso.fit(A_solve, y_scenario)
            x_hat = self._unscale_x(lasso.coef_)
            if self.non_negative:
                x_hat = np.clip(x_hat, 0.0, None)
            x_solutions[scenario_idx] = x_hat
        
        if single_scenario:
            return x_solutions[0]
        else:
            return x_solutions
