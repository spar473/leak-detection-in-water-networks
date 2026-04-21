"""
Abstract base class for inverse solvers.
"""

from abc import ABC, abstractmethod
import numpy as np
from typing import Dict, Optional, Tuple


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
