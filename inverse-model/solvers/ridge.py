"""
Ridge regression solver for leak localization.

Formulation: min ||A @ x - y||^2 + lambda * ||x||_2^2

Provides a baseline comparison to LASSO using smooth L2 regularization.
Includes both iterative (sklearn) and closed-form solutions.
"""

import numpy as np
from typing import Dict, Optional, Tuple
from sklearn.linear_model import RidgeCV, Ridge
import warnings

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
        lambda_range: Tuple[float, float] = (1e-4, 1e-1),
        cv_folds: int = 5,
        use_closed_form: bool = False,
        verbose: int = 1,
        name: str = "Ridge",
    ):
        """
        Initialize Ridge solver.
        
        Args:
            lambda_range: (lambda_min, lambda_max) for CV grid
            cv_folds: Number of CV folds
            use_closed_form: Use (A^T A + lambda I)^-1 A^T y instead of sklearn
            verbose: Verbosity level
            name: Solver name
        """
        super().__init__(name=name)
        self.lambda_range = lambda_range
        self.cv_folds = cv_folds
        self.use_closed_form = use_closed_form
        self.verbose = verbose
        
        self.ridge_model = None
        self.lambda_ = None
    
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
            y_train = y_train.reshape(-1, 1)
        
        num_nodes = A.shape[1]
        num_scenarios = y_train.shape[0]
        num_sensors = A.shape[0]
        
        lambda_min, lambda_max = self.lambda_range
        
        if self.verbose >= 1:
            print(f"[Ridge] Fitting with {num_scenarios} scenarios, {num_nodes} nodes")
            print(f"[Ridge] Lambda range: [{lambda_min:.2e}, {lambda_max:.2e}]")
        
        # Generate lambda sequence (log scale)
        n_lambdas = 20
        alphas = np.logspace(np.log10(lambda_min), np.log10(lambda_max), n_lambdas)
        
        # Fit RidgeCV on stacked data
        A_stack = np.tile(A, (num_scenarios, 1))  # (num_scenarios * num_sensors, num_nodes)
        y_stack = y_train.T.flatten()  # (num_scenarios * num_sensors,)
        
        ridge_cv = RidgeCV(
            alphas=alphas,
            cv=self.cv_folds,
            fit_intercept=False,
        )
        ridge_cv.fit(A_stack, y_stack)
        
        self.ridge_model = ridge_cv
        self.lambda_ = ridge_cv.alpha_
        self.is_fitted = True
        
        self.fit_info = {
            "lambda_selected": self.lambda_,
            "cv_folds": self.cv_folds,
            "lambda_range": self.lambda_range,
            "num_scenarios_trained": num_scenarios,
            "num_nodes": num_nodes,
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
            ATA_reg_inv = np.linalg.inv(ATA_reg)
            ATy_pre = A.T  # Pre-compute for all scenarios
            
            for scenario_idx in range(num_scenarios):
                y_scenario = y[scenario_idx]
                x_solutions[scenario_idx] = ATA_reg_inv @ ATy_pre @ y_scenario
        else:
            # Use sklearn's fitted model
            for scenario_idx in range(num_scenarios):
                y_scenario = y[scenario_idx]
                ridge_fixed = Ridge(alpha=self.lambda_, fit_intercept=False, max_iter=10000)
                ridge_fixed.fit(A.T, y_scenario)
                x_solutions[scenario_idx] = ridge_fixed.coef_
        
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
        x_solutions = np.zeros((num_scenarios, num_nodes))
        
        if self.use_closed_form:
            # Closed-form solution
            ATA = A.T @ A
            ATA_reg = ATA + lambda_ * np.eye(num_nodes)
            ATA_reg_inv = np.linalg.inv(ATA_reg)
            
            for scenario_idx in range(num_scenarios):
                y_scenario = y[scenario_idx]
                x_solutions[scenario_idx] = ATA_reg_inv @ A.T @ y_scenario
        else:
            # sklearn
            for scenario_idx in range(num_scenarios):
                y_scenario = y[scenario_idx]
                ridge = Ridge(alpha=lambda_, fit_intercept=False, max_iter=10000)
                ridge.fit(A.T, y_scenario)
                x_solutions[scenario_idx] = ridge.coef_
        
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
        ATA_reg_inv = np.linalg.inv(ATA_reg)
        ATy = A.T @ y.T  # (num_nodes, num_scenarios)
        
        x = ATA_reg_inv @ ATy  # (num_nodes, num_scenarios)
        
        if single_scenario:
            return x.flatten()
        else:
            return x.T  # (num_scenarios, num_nodes)
