"""
LASSO solver for leak localization.

Formulation: min ||A @ x - y||^2 + lambda * ||x||_1

Uses sklearn.linear_model.LassoCV for automatic lambda selection.
"""

import numpy as np
from typing import Dict, Optional, Tuple, List
from sklearn.linear_model import LassoCV, lasso_path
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
        verbose: int = 1,
        name: str = "LASSO"
    ):
        """
        Initialize LASSO solver.
        
        Args:
            lambda_range: (lambda_min, lambda_max) for grid search
            cv_folds: Number of CV folds for lambda selection
            verbose: Verbosity (0=quiet, 1=info, 2=debug)
            name: Solver name
        """
        super().__init__(name=name)
        self.lambda_range = lambda_range
        self.cv_folds = cv_folds
        self.verbose = verbose
        
        self.lasso_model = None
        self.lambda_ = None
        self.lambda_range_tested = None
        self.cv_scores = None
    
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
            y_train = y_train.reshape(-1, 1)
        
        # Transpose to (n_samples, n_features)
        num_nodes = A.shape[1]
        num_scenarios = y_train.shape[0]
        
        # Generate lambda sequence (log scale)
        n_lambdas = 30
        lambda_min, lambda_max = self.lambda_range
        lambdas = np.logspace(np.log10(lambda_min), np.log10(lambda_max), n_lambdas)
        
        if self.verbose >= 1:
            print(f"[LASSO] Fitting with {num_scenarios} scenarios, "
                  f"{num_nodes} nodes")
            print(f"[LASSO] Lambda range: [{lambda_min:.2e}, {lambda_max:.2e}]")
        
        # Fit LASSO with cross-validation
        # Note: sklearn's Lasso expects (n_samples, n_features) = (scenarios, nodes)
        # But we have A: (sensors, nodes), y_train: (scenarios, sensors)
        # We need to solve: A^T @ A @ x ≈ A^T @ y per scenario
        # Or equivalently: minimize ||y - A @ x||^2 + lambda ||x||_1 for each scenario
        
        # Use LassoCV to find best lambda on training set
        lasso_cv = LassoCV(
            Cs=1.0 / lambdas,  # sklearn uses 1/(2*lambda)
            cv=self.cv_folds,
            fit_intercept=False,
            tol=1e-4,
            max_iter=10000,
            verbose=self.verbose - 1 if self.verbose > 1 else 0,
            n_jobs=-1  # Parallel CV
        )
        
        # Transpose data for sklearn: (n_samples, n_features)
        # We have num_scenarios scenarios, each with sensors x nodes problem
        # Stack all scenarios: (num_scenarios * num_nodes, ?) doesn't make sense
        
        # Better approach: For each scenario independently, or use warm start
        # Actually, we can solve: min ||A^T(y - Ax)||^2 + lambda||x||_1
        # Or iteratively for multiple scenarios
        
        # Simplified: Fit on concatenated data (all scenarios as separate samples)
        # Concatenate y_train measurements as pseudo-samples
        # y_train shape: (num_scenarios, num_sensors)
        # We want to solve for each: min ||y_scenario - A @ x||^2 + lambda ||x||_1
        
        # Create pseudo-samples: repeat A for each scenario
        # A_stack: (num_scenarios * num_sensors, num_nodes)
        # y_stack: (num_scenarios * num_sensors,)
        A_stack = np.tile(A, (num_scenarios, 1))  # (num_scenarios * num_sensors, num_nodes)
        y_stack = y_train.T.flatten()  # (num_scenarios * num_sensors,)
        
        lasso_cv.fit(A_stack, y_stack)
        
        self.lasso_model = lasso_cv
        self.lambda_ = 1.0 / (2 * lasso_cv.alpha_)  # Convert back to our lambda convention
        self.is_fitted = True
        
        self.fit_info = {
            "lambda_selected": self.lambda_,
            "cv_folds": self.cv_folds,
            "lambda_range": self.lambda_range,
            "num_scenarios_trained": num_scenarios,
            "num_nodes": num_nodes,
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
        
        # Solve for each scenario
        x_solutions = np.zeros((num_scenarios, num_nodes))
        
        for scenario_idx in range(num_scenarios):
            y_scenario = y[scenario_idx]
            
            # Use fitted model to predict
            # Create pseudo-sample of shape (num_sensors, num_nodes) -> interpret as features
            # Actually, we need to solve: min ||A @ x - y||^2 + lambda ||x||_1
            
            # Use sklearn's Lasso.coef_ directly
            # The fitted model has learned coefficients, but we need to apply it correctly
            
            # Simpler approach: use LassoCV's predict doesn't work here
            # Instead, manually use the fitted coefficients as initialization
            # or re-fit a fresh Lasso with selected lambda
            
            from sklearn.linear_model import Lasso
            lasso_fixed = Lasso(alpha=1.0 / (2 * self.lasso_model.alpha_), 
                               fit_intercept=False, max_iter=10000)
            # Treat y as target, A as design matrix
            lasso_fixed.fit(A.T, y_scenario)  # A^T: (num_nodes, num_sensors), y: (num_sensors,)
            
            x_solutions[scenario_idx] = lasso_fixed.coef_
        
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
        from sklearn.linear_model import Lasso
        
        single_scenario = y.ndim == 1
        if single_scenario:
            y = y.reshape(1, -1)
        
        num_scenarios = y.shape[0]
        num_nodes = A.shape[1]
        x_solutions = np.zeros((num_scenarios, num_nodes))
        
        for scenario_idx in range(num_scenarios):
            y_scenario = y[scenario_idx]
            lasso = Lasso(alpha=1.0 / (2 * lambda_), fit_intercept=False, max_iter=10000)
            lasso.fit(A.T, y_scenario)
            x_solutions[scenario_idx] = lasso.coef_
        
        if single_scenario:
            return x_solutions[0]
        else:
            return x_solutions
