"""
Abstract base class for inverse solvers.
"""

from abc import ABC, abstractmethod
import numpy as np
from typing import Any, Dict, Optional, Tuple


class InverseSolver(ABC):
    """
    Abstract base class for leak localization inverse solvers.
    
    Interface:
        fit(A, y_train): Learn solver parameters from training data
        solve(A, y): Predict leak vector x from measurements y
        get_info(): Return solver metadata
    """
    
    def __init__(self, name: str = "InverseSolver"):
        """
        Initialize solver.
        
        Args:
            name: Solver name for logging
        """
        self.name = name
        self.is_fitted = False
        self.fit_info = {}
    
    @abstractmethod
    def fit(self, A: np.ndarray, y_train: np.ndarray, 
            val_data: Optional[Tuple[np.ndarray, np.ndarray]] = None) -> Dict:
        """
        Fit solver parameters to training data (if needed).
        
        Args:
            A: Sensitivity matrix, shape (num_sensors, num_nodes)
            y_train: Training measurements, shape (num_scenarios, num_sensors)
            val_data: Optional (A_val, y_val) for cross-validation
        
        Returns:
            Dictionary with fit information (lambdas tested, CV scores, etc.)
        """
        pass
    
    @abstractmethod
    def solve(self, A: np.ndarray, y: np.ndarray) -> np.ndarray:
        """
        Solve inverse problem: find leaks x from measurements y.
        
        Args:
            A: Sensitivity matrix, shape (num_sensors, num_nodes)
            y: Measurements, shape (num_sensors,) or (num_scenarios, num_sensors)
        
        Returns:
            Leak vector x, shape (num_nodes,) or (num_scenarios, num_nodes)
        """
        pass
    
    def get_info(self) -> Dict:
        """Return solver metadata."""
        return {
            "name": self.name,
            "is_fitted": self.is_fitted,
            "fit_info": self.fit_info,
        }

    @staticmethod
    def _single_or_batch(values: np.ndarray, single: bool) -> np.ndarray | float | int:
        """Return scalar diagnostics for one sample and arrays for batches."""
        if single:
            value = values[0]
            if isinstance(value, np.generic):
                value = value.item()
            return value
        return values

    @staticmethod
    def solution_diagnostics(
        A: np.ndarray,
        y: np.ndarray,
        x: np.ndarray,
        *,
        solver_name: str,
        objective: str,
        regularisation: str,
        nonnegative_mode: str,
        alpha: float | None = None,
        lambda_value: float | None = None,
        active_count: np.ndarray | None = None,
        convergence_status: str | None = None,
        extra: Dict[str, Any] | None = None,
    ) -> Dict[str, Any]:
        """Build common, additive diagnostics for solver outputs."""
        single = y.ndim == 1
        y_batch = y.reshape(1, -1) if single else np.asarray(y, dtype=float)
        x_batch = x.reshape(1, -1) if np.asarray(x).ndim == 1 else np.asarray(x, dtype=float)
        residuals = y_batch - x_batch @ A.T
        residual_norm = np.linalg.norm(residuals, axis=1)
        solution_norm_l1 = np.linalg.norm(x_batch, ord=1, axis=1)
        solution_norm_l2 = np.linalg.norm(x_batch, ord=2, axis=1)
        nonzero_count = np.sum(np.abs(x_batch) > 1e-10, axis=1).astype(int)

        diagnostics: Dict[str, Any] = {
            "solver_name": solver_name,
            "objective": objective,
            "regularisation": regularisation,
            "alpha": alpha,
            "lambda": lambda_value,
            "nonnegative_mode": nonnegative_mode,
            "post_hoc_clipping": nonnegative_mode == "posthoc_clip",
            "true_nonnegative_constraint": nonnegative_mode == "true_constraint",
            "residual_norm": InverseSolver._single_or_batch(residual_norm, single),
            "solution_norm_l1": InverseSolver._single_or_batch(solution_norm_l1, single),
            "solution_norm_l2": InverseSolver._single_or_batch(solution_norm_l2, single),
            "nonzero_count": InverseSolver._single_or_batch(nonzero_count, single),
        }
        if active_count is not None:
            diagnostics["active_count"] = InverseSolver._single_or_batch(np.asarray(active_count), single)
        if convergence_status is not None:
            diagnostics["convergence_status"] = convergence_status
        if extra:
            diagnostics.update(extra)
        return diagnostics
    
    @staticmethod
    def validate_inputs(A: np.ndarray, y: np.ndarray):
        """Validate A and y dimensions."""
        if A.ndim != 2:
            raise ValueError(f"A must be 2D, got shape {A.shape}")
        
        if y.ndim not in [1, 2]:
            raise ValueError(f"y must be 1D or 2D, got shape {y.shape}")
        
        num_sensors_A = A.shape[0]
        num_sensors_y = y.shape[1] if y.ndim == 2 else y.shape[0]
        
        if num_sensors_A != num_sensors_y:
            raise ValueError(
                f"Mismatch: A has {num_sensors_A} sensors, "
                f"y has {num_sensors_y}"
            )
