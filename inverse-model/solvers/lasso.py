"""
LASSO solver for leak localization.

Formulation: min ||A @ x - y||^2 + lambda * ||x||_1

Uses scenario-level validation for automatic lambda selection.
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
        lambda_range: Tuple[float, float] = (1e-8, 1e1),
        cv_folds: int = 5,
        n_lambdas: int = 41,
        non_negative: bool = False,
        normalize_columns: bool = True,
        max_iter: int = 50000,
        max_iter_grid: Optional[List[int]] = None,
        normalize_grid: Optional[List[bool]] = None,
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
            max_iter: Max iterations for each LASSO solve
            max_iter_grid: Optional grid of max_iter values to tune
            normalize_grid: Optional grid of normalization settings to tune
            verbose: Verbosity (0=quiet, 1=info, 2=debug)
            name: Solver name
        """
        super().__init__(name=name)
        self.lambda_range = lambda_range
        self.cv_folds = cv_folds
        self.n_lambdas = n_lambdas
        self.non_negative = non_negative
        self.normalize_columns = normalize_columns
        self.max_iter = max_iter
        self.max_iter_grid = max_iter_grid
        self.normalize_grid = normalize_grid
        self.verbose = verbose
        
        self.lambda_ = None
        self.lambdas_tested = None
        self.cv_scores = None
        self.column_scales_ = None
        self.max_iter_selected = None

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

    def _cv_score_lambda(
        self,
        A: np.ndarray,
        y_train: np.ndarray,
        lambda_: float,
        x_true: Optional[np.ndarray] = None,
        max_iter: Optional[int] = None,
    ) -> float:
        """
        Scenario-level validation over full measurement vectors.
        """
        num_scenarios = y_train.shape[0]
        rng = np.random.RandomState(0)
        folds = self._kfold_indices(num_scenarios, self.cv_folds, rng)
        max_iter = max_iter or self.max_iter

        fold_errors: List[float] = []
        for val_idx in folds:
            if len(val_idx) == 0:
                continue
            for idx in val_idx:
                y_scenario = y_train[idx]
                model = Lasso(
                    alpha=lambda_,
                    fit_intercept=False,
                    max_iter=max_iter,
                )
                with warnings.catch_warnings():
                    warnings.simplefilter("ignore", category=ConvergenceWarning)
                    model.fit(A, y_scenario)
                x_hat_scaled = model.coef_
                x_hat = self._unscale_x(x_hat_scaled)

                if self.non_negative:
                    x_hat = np.clip(x_hat, 0.0, None)

                if x_true is not None:
                    x_target = x_true[idx]
                    mse = float(np.mean((x_target - x_hat) ** 2))
                else:
                    y_pred = A @ x_hat_scaled
                    mse = float(np.mean((y_scenario - y_pred) ** 2))

                fold_errors.append(mse)

        return float(np.mean(fold_errors)) if fold_errors else float("inf")
    
    def fit(
        self,
        A: np.ndarray,
        y_train: np.ndarray,
        val_data: Optional[Tuple[np.ndarray, np.ndarray]] = None,
        x_train: Optional[np.ndarray] = None,
    ) -> Dict:
        """
        Fit LASSO with cross-validation to find best lambda.
        
        Args:
            A: Sensitivity matrix, shape (num_sensors, num_nodes)
            y_train: Training measurements, shape (num_scenarios, num_sensors)
                     or (num_sensors,) for single scenario
            val_data: Optional (x_val, y_val) for validation
            x_train: Optional true leak vectors aligned with y_train
        
        Returns:
            Dictionary with fit information
        """
        self.validate_inputs(A, y_train)
        
        # Handle single scenario
        if y_train.ndim == 1:
            y_train = y_train.reshape(1, -1)
        
        if x_train is not None:
            if x_train.ndim == 1:
                x_train = x_train.reshape(1, -1)
            if x_train.shape[0] != y_train.shape[0]:
                raise ValueError("x_train must align with y_train scenarios")

        if val_data is not None and x_train is None:
            x_val, y_val = val_data
            if y_val.ndim == 1:
                y_val = y_val.reshape(1, -1)
            if x_val.ndim == 1:
                x_val = x_val.reshape(1, -1)
        else:
            x_val, y_val = None, None

        cv_y = y_val if y_val is not None else y_train
        cv_x = x_val if x_val is not None else x_train
        selection_metric = "leak_vector_mse" if cv_x is not None else "measurement_mse"
        selection_source = "explicit_validation_data" if y_val is not None else "training_scenario_kfold"

        num_nodes = A.shape[1]
        num_scenarios = y_train.shape[0]

        lambda_min, lambda_max = self.lambda_range
        lambdas = np.logspace(np.log10(lambda_min), np.log10(lambda_max), self.n_lambdas)

        normalize_grid = self.normalize_grid if self.normalize_grid is not None else [self.normalize_columns]
        max_iter_grid = self.max_iter_grid if self.max_iter_grid is not None else [self.max_iter]

        if self.verbose >= 1:
            print(f"[LASSO] Fitting with {num_scenarios} scenarios, {num_nodes} nodes")
            print(f"[LASSO] Lambda range: [{lambda_min:.2e}, {lambda_max:.2e}]")

        best_score = float("inf")
        best_lambda = None
        best_cv_scores = None
        best_normalize = None
        best_max_iter = None
        cv_results = []

        for normalize in normalize_grid:
            self.normalize_columns = normalize
            A_fit = self._scale_A(A, fit=True)

            for max_iter in max_iter_grid:
                cv_scores: List[float] = []
                for lam in lambdas:
                    score = self._cv_score_lambda(
                        A_fit,
                        cv_y,
                        lam,
                        x_true=cv_x,
                        max_iter=max_iter,
                    )
                    cv_scores.append(score)

                best_idx = int(np.argmin(cv_scores))
                combo_score = float(cv_scores[best_idx])
                cv_results.append(
                    {
                        "normalize_columns": bool(normalize),
                        "max_iter": int(max_iter),
                        "lambda_selected": float(lambdas[best_idx]),
                        "cv_score": combo_score,
                    }
                )

                if combo_score < best_score:
                    best_score = combo_score
                    best_lambda = float(lambdas[best_idx])
                    best_cv_scores = cv_scores
                    best_normalize = normalize
                    best_max_iter = max_iter

        self.normalize_columns = bool(best_normalize) if best_normalize is not None else self.normalize_columns
        self.max_iter = int(best_max_iter) if best_max_iter is not None else self.max_iter
        A_fit = self._scale_A(A, fit=True)
        self.lambda_ = float(best_lambda) if best_lambda is not None else float(lambdas[0])
        self.lambdas_tested = lambdas
        self.cv_scores = best_cv_scores or []
        self.is_fitted = True
        self.max_iter_selected = self.max_iter

        self.fit_info = {
            "solver_name": self.name,
            "objective": "lasso",
            "regularisation": "l1",
            "alpha": self.lambda_,
            "lambda": self.lambda_,
            "nonnegative_mode": "posthoc_clip" if self.non_negative else "none",
            "post_hoc_clipping": bool(self.non_negative),
            "true_nonnegative_constraint": False,
            "lambda_selected": self.lambda_,
            "parameter_selection_method": "scenario_level_cv",
            "parameter_selection_metric": selection_metric,
            "parameter_selection_unit": "scenario",
            "parameter_selection_source": selection_source,
            "parameter_selection_uses_localisation_metrics": False,
            "parameter_selection_noise_model": "not_used",
            "cv_folds": self.cv_folds,
            "lambda_range": self.lambda_range,
            "n_lambdas": self.n_lambdas,
            "normalize_columns": self.normalize_columns,
            "max_iter": self.max_iter,
            "num_scenarios_trained": num_scenarios,
            "num_nodes": num_nodes,
            "cv_scores": self.cv_scores,
            "cv_grid": cv_results,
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
                max_iter=self.max_iter,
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

    def solve_with_diagnostics(self, A: np.ndarray, y: np.ndarray):
        """Return LASSO predictions with additive solver metadata."""
        x_hat = self.solve(A, y)
        return x_hat, self.solution_diagnostics(
            A,
            y,
            x_hat,
            solver_name=self.name,
            objective="lasso",
            regularisation="l1",
            alpha=float(self.lambda_) if self.lambda_ is not None else None,
            lambda_value=float(self.lambda_) if self.lambda_ is not None else None,
            nonnegative_mode="posthoc_clip" if self.non_negative else "none",
            extra={
                "normalize_columns": bool(self.normalize_columns),
                "max_iter": int(self.max_iter),
                "parameter_selection_method": self.fit_info.get("parameter_selection_method"),
                "parameter_selection_metric": self.fit_info.get("parameter_selection_metric"),
                "parameter_selection_uses_localisation_metrics": self.fit_info.get(
                    "parameter_selection_uses_localisation_metrics"
                ),
            },
        )
    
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
            lasso = Lasso(alpha=lambda_, fit_intercept=False, max_iter=self.max_iter)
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


def compute_l_curve(
    A: np.ndarray,
    y: np.ndarray,
    lambdas: np.ndarray,
    normalize_columns: bool = True,
    max_iter: int = 50000,
    non_negative: bool = False,
) -> List[Dict[str, float]]:
    """
    Compute L-curve diagnostics for LASSO.

    Returns a list of dicts with residual ||Ax - y||_2 and solution ||x||_1.
    """
    solver = LassoSolver(
        lambda_range=(float(np.min(lambdas)), float(np.max(lambdas))),
        n_lambdas=len(lambdas),
        normalize_columns=normalize_columns,
        max_iter=max_iter,
        non_negative=non_negative,
        verbose=0,
    )
    if y.ndim == 1:
        y = y.reshape(1, -1)

    A_scaled = solver._scale_A(A, fit=True)
    rows: List[Dict[str, float]] = []

    for lambda_ in lambdas:
        residual_norms = []
        solution_norms = []

        for y_scenario in y:
            model = Lasso(alpha=float(lambda_), fit_intercept=False, max_iter=solver.max_iter)
            with warnings.catch_warnings():
                warnings.simplefilter("ignore", category=ConvergenceWarning)
                model.fit(A_scaled, y_scenario)
            x_scaled = model.coef_
            x_hat = solver._unscale_x(x_scaled)
            if solver.non_negative:
                x_hat = np.clip(x_hat, 0.0, None)

            residual = A_scaled @ x_scaled - y_scenario
            residual_norms.append(float(np.linalg.norm(residual, ord=2)))
            solution_norms.append(float(np.linalg.norm(x_hat, ord=1)))

        rows.append(
            {
                "lambda": float(lambda_),
                "residual_norm": float(np.mean(residual_norms)) if residual_norms else 0.0,
                "solution_norm": float(np.mean(solution_norms)) if solution_norms else 0.0,
            }
        )

    return rows
