"""
Ridge regression solver for leak localization.

Formulation: min ||A @ x - y||^2 + lambda * ||x||_2^2

Provides a baseline comparison to LASSO using smooth L2 regularization.
Includes both iterative (sklearn) and closed-form solutions.
"""

import numpy as np
from typing import Dict, Optional, Tuple
from sklearn.linear_model import Ridge

from .base import InverseSolver


class RidgeSolver(InverseSolver):
    """
    Ridge regression solver with cross-validation for lambda selection.
    
    Attributes:
        ridge_model: Fitted Ridge model
        lambda_: Selected regularization parameter
        cv_folds: Number of cross-validation folds
        lambda_range: Range of lambdas to test [min, max]
        use_closed_form: Use analytical solution instead of sklearn
    """
    
    def __init__(
        self,
        lambda_range: Tuple[float, float] = (1e-8, 1e1),
        cv_folds: int = 5,
        use_closed_form: bool = False,
        n_lambdas: int = 41,
        non_negative: bool = False,
        verbose: int = 1,
        name: str = "Ridge",
    ):
        """
        Initialize Ridge solver.
        
        Args:
            lambda_range: (lambda_min, lambda_max) for CV grid
            cv_folds: Number of CV folds
            use_closed_form: Use (A^T A + lambda I)^-1 A^T y instead of sklearn
            n_lambdas: Number of lambda values to evaluate on a log grid
            non_negative: Clip predicted leaks to be >= 0
            verbose: Verbosity level
            name: Solver name
        """
        super().__init__(name=name)
        self.lambda_range = lambda_range
        self.cv_folds = cv_folds
        self.use_closed_form = use_closed_form
        self.n_lambdas = n_lambdas
        self.non_negative = non_negative
        self.verbose = verbose
        
        self.lambda_ = None
        self.cv_scores = []

    @staticmethod
    def _solve_closed_form_single(A: np.ndarray, y: np.ndarray, lambda_: float) -> np.ndarray:
        """Closed-form ridge solution for one scenario."""
        num_nodes = A.shape[1]
        ATA_reg = A.T @ A + lambda_ * np.eye(num_nodes)
        return np.linalg.pinv(ATA_reg) @ (A.T @ y)

    def _cross_validate_lambda(self, A: np.ndarray, y_train: np.ndarray, lambdas: np.ndarray):
        """Select lambda via row-wise CV over sensor equations."""
        num_sensors = A.shape[0]
        if num_sensors < 2:
            return float(lambdas[0]), []

        fold_count = min(self.cv_folds, num_sensors)
        rng = np.random.RandomState(42)
        perm = rng.permutation(num_sensors)
        folds = np.array_split(perm, fold_count)

        scores = []
        for lambda_ in lambdas:
            fold_errors = []
            for y_scenario in y_train:
                for fold_idx in range(fold_count):
                    val_idx = folds[fold_idx]
                    train_idx = np.concatenate([folds[j] for j in range(fold_count) if j != fold_idx])
                    if len(train_idx) == 0 or len(val_idx) == 0:
                        continue

                    x_hat = self._solve_closed_form_single(A[train_idx], y_scenario[train_idx], float(lambda_))
                    if self.non_negative:
                        x_hat = np.maximum(x_hat, 0.0)

                    y_hat = A[val_idx] @ x_hat
                    fold_errors.append(float(np.mean((y_scenario[val_idx] - y_hat) ** 2)))

            scores.append(float(np.mean(fold_errors)) if fold_errors else float("inf"))

        best_idx = int(np.argmin(scores))
        return float(lambdas[best_idx]), list(zip(lambdas.tolist(), scores))
    
    def fit(
        self,
        A: np.ndarray,
        y_train: np.ndarray,
        val_data: Optional[Tuple[np.ndarray, np.ndarray]] = None,
    ) -> Dict:
        """
        Fit Ridge with cross-validation to find best lambda.
        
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
        
        lambda_min, lambda_max = self.lambda_range
        
        if self.verbose >= 1:
            print(f"[Ridge] Fitting with {num_scenarios} scenarios, {num_nodes} nodes")
            print(f"[Ridge] Lambda range: [{lambda_min:.2e}, {lambda_max:.2e}]")
        
        # Generate lambda sequence (log scale)
        alphas = np.logspace(np.log10(lambda_min), np.log10(lambda_max), self.n_lambdas)
        self.lambda_, self.cv_scores = self._cross_validate_lambda(A, y_train, alphas)
        self.is_fitted = True
        
        self.fit_info = {
            "solver_name": self.name,
            "objective": "ridge",
            "regularisation": "l2",
            "alpha": self.lambda_,
            "lambda": self.lambda_,
            "nonnegative_mode": "posthoc_clip" if self.non_negative else "none",
            "post_hoc_clipping": bool(self.non_negative),
            "true_nonnegative_constraint": False,
            "lambda_selected": self.lambda_,
            "parameter_selection_method": "row_wise_sensor_cv",
            "parameter_selection_metric": "heldout_sensor_mse",
            "parameter_selection_unit": "sensor_equation",
            "parameter_selection_uses_localisation_metrics": False,
            "parameter_selection_noise_model": "not_used",
            "cv_folds": self.cv_folds,
            "lambda_range": self.lambda_range,
            "n_lambdas": self.n_lambdas,
            "num_scenarios_trained": num_scenarios,
            "num_nodes": num_nodes,
            "cv_scores": self.cv_scores,
        }
        
        if self.verbose >= 1:
            print(f"[Ridge] Best lambda: {self.lambda_:.4e}")
            print(f"[Ridge] Fitted with {num_scenarios} scenarios")
        
        return self.fit_info
    
    def solve(self, A: np.ndarray, y: np.ndarray) -> np.ndarray:
        """
        Solve inverse problem using Ridge regression.
        
        Args:
            A: Sensitivity matrix, shape (num_sensors, num_nodes)
            y: Measurements, shape (num_sensors,) or (num_scenarios, num_sensors)
        
        Returns:
            Leak vector x, shape (num_nodes,) or (num_scenarios, num_nodes)
        """
        self.validate_inputs(A, y)
        
        if not self.is_fitted:
            raise RuntimeError("Ridge solver not fitted. Call fit() first.")
        
        single_scenario = y.ndim == 1
        if single_scenario:
            y = y.reshape(1, -1)
        
        num_scenarios = y.shape[0]
        num_nodes = A.shape[1]
        x_solutions = np.zeros((num_scenarios, num_nodes))
        
        if self.use_closed_form:
            # Analytical solution: x = (A^T A + lambda I)^-1 A^T y
            ATA = A.T @ A
            ATA_reg = ATA + self.lambda_ * np.eye(num_nodes)
            ATA_reg_inv = np.linalg.pinv(ATA_reg)
            ATy_pre = A.T  # Pre-compute for all scenarios
            
            for scenario_idx in range(num_scenarios):
                y_scenario = y[scenario_idx]
                x_hat = ATA_reg_inv @ ATy_pre @ y_scenario
                if self.non_negative:
                    x_hat = np.maximum(x_hat, 0.0)
                x_solutions[scenario_idx] = x_hat
        else:
            # Use sklearn's fitted model
            for scenario_idx in range(num_scenarios):
                y_scenario = y[scenario_idx]
                ridge_fixed = Ridge(alpha=self.lambda_, fit_intercept=False, max_iter=10000)
                ridge_fixed.fit(A, y_scenario)
                x_hat = ridge_fixed.coef_
                if self.non_negative:
                    x_hat = np.maximum(x_hat, 0.0)
                x_solutions[scenario_idx] = x_hat
        
        if single_scenario:
            return x_solutions[0]
        else:
            return x_solutions

    def solve_with_diagnostics(self, A: np.ndarray, y: np.ndarray):
        """Return Ridge predictions with additive solver metadata."""
        x_hat = self.solve(A, y)
        return x_hat, self.solution_diagnostics(
            A,
            y,
            x_hat,
            solver_name=self.name,
            objective="ridge",
            regularisation="l2",
            alpha=float(self.lambda_) if self.lambda_ is not None else None,
            lambda_value=float(self.lambda_) if self.lambda_ is not None else None,
            nonnegative_mode="posthoc_clip" if self.non_negative else "none",
            extra={
                "rank": int(np.linalg.matrix_rank(A)),
                "condition_number": float(np.linalg.cond(A)),
                "use_closed_form": bool(self.use_closed_form),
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
        x_solutions = np.zeros((num_scenarios, num_nodes))
        
        if self.use_closed_form:
            # Closed-form solution
            ATA = A.T @ A
            ATA_reg = ATA + lambda_ * np.eye(num_nodes)
            ATA_reg_inv = np.linalg.pinv(ATA_reg)
            
            for scenario_idx in range(num_scenarios):
                y_scenario = y[scenario_idx]
                x_hat = ATA_reg_inv @ A.T @ y_scenario
                if self.non_negative:
                    x_hat = np.maximum(x_hat, 0.0)
                x_solutions[scenario_idx] = x_hat
        else:
            # sklearn
            for scenario_idx in range(num_scenarios):
                y_scenario = y[scenario_idx]
                ridge = Ridge(alpha=lambda_, fit_intercept=False, max_iter=10000)
                ridge.fit(A, y_scenario)
                x_hat = ridge.coef_
                if self.non_negative:
                    x_hat = np.maximum(x_hat, 0.0)
                x_solutions[scenario_idx] = x_hat
        
        if single_scenario:
            return x_solutions[0]
        else:
            return x_solutions
    
    @staticmethod
    def solve_closed_form(A: np.ndarray, y: np.ndarray, lambda_: float) -> np.ndarray:
        """
        Static method for direct closed-form ridge solution.
        
        Formula: x = (A^T A + lambda I)^-1 A^T y
        
        Args:
            A: Sensitivity matrix, shape (num_sensors, num_nodes)
            y: Measurements, shape (num_sensors,) or (num_scenarios, num_sensors)
            lambda_: Regularization parameter
        
        Returns:
            Leak vector x
        """
        single_scenario = y.ndim == 1
        if single_scenario:
            y = y.reshape(-1, 1)
        
        num_nodes = A.shape[1]
        num_scenarios = y.shape[0] if y.ndim > 1 else 1
        
        # Precompute A^T A + lambda I
        ATA = A.T @ A
        ATA_reg = ATA + lambda_ * np.eye(num_nodes)
        ATA_reg_inv = np.linalg.pinv(ATA_reg)
        ATy = A.T @ y.T  # (num_nodes, num_scenarios)
        
        x = ATA_reg_inv @ ATy  # (num_nodes, num_scenarios)
        
        if single_scenario:
            return x.flatten()
        else:
            return x.T  # (num_scenarios, num_nodes)
