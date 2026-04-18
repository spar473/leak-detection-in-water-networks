"""
Evaluation metrics for inverse modeling.

Measures:
- Localization accuracy (did we find the right leaks?)
- L2 error (how close are the rates?)
- Sparsity (how many false positives?)
"""

import numpy as np
from typing import Dict, Tuple, Optional


class LeakLocalizationMetrics:
    """
    Compute metrics for leak localization accuracy.
    """
    
    @staticmethod
    def top_k_accuracy(x_true: np.ndarray, x_pred: np.ndarray, k: int = 3) -> float:
        """
        Fraction of scenarios where true leak locations appear in top-k predictions.
        
        Args:
            x_true: True leak vector, shape (num_nodes,) or (num_scenarios, num_nodes)
            x_pred: Predicted leak vector, same shape
            k: Top-k threshold
        
        Returns:
            Accuracy in [0, 1]
        """
        if x_true.ndim == 1:
            x_true = x_true.reshape(1, -1)
            x_pred = x_pred.reshape(1, -1)
        
        num_scenarios = x_true.shape[0]
        num_correct = 0
        
        for i in range(num_scenarios):
            true_leaks = np.where(x_true[i] > 1e-6)[0]  # Nodes with significant leaks
            if len(true_leaks) == 0:
                continue
            
            pred_top_k = np.argsort(-np.abs(x_pred[i]))[:k]  # Top-k by magnitude
            true_in_pred = np.isin(true_leaks, pred_top_k)
            
            # Accuracy: fraction of true leaks in top-k
            if np.all(true_in_pred):
                num_correct += 1
        
        return num_correct / max(num_scenarios, 1)
    
    @staticmethod
    def localization_error(x_true: np.ndarray, x_pred: np.ndarray) -> float:
        """
        Average number of incorrectly identified leak locations.
        
        Args:
            x_true: True leak vector, shape (num_scenarios, num_nodes) or (num_nodes,)
            x_pred: Predicted leak vector, same shape
        
        Returns:
            Average number of false positives/negatives
        """
        if x_true.ndim == 1:
            x_true = x_true.reshape(1, -1)
            x_pred = x_pred.reshape(1, -1)
        
        num_scenarios = x_true.shape[0]
        errors = []
        
        for i in range(num_scenarios):
            true_nodes = set(np.where(x_true[i] > 1e-6)[0])
            pred_nodes = set(np.where(np.abs(x_pred[i]) > 1e-6)[0])
            
            # Symmetric difference (false positives + false negatives)
            error = len(true_nodes ^ pred_nodes)
            errors.append(error)
        
        return np.mean(errors) if errors else 0.0
    
    @staticmethod
    def l2_error(x_true: np.ndarray, x_pred: np.ndarray) -> float:
        """
        Root mean squared error in leak rates.
        
        Args:
            x_true: True leak vector
            x_pred: Predicted leak vector
        
        Returns:
            RMSE
        """
        return np.sqrt(np.mean((x_true - x_pred) ** 2))
    
    @staticmethod
    def normalized_rmse(y_true: np.ndarray, y_pred: np.ndarray) -> float:
        """
        Normalized RMSE for measurements.
        
        Args:
            y_true: True measurements
            y_pred: Predicted measurements
        
        Returns:
            NRMSE = RMSE / mean(|y_true|)
        """
        rmse = np.sqrt(np.mean((y_true - y_pred) ** 2))
        normalizer = np.mean(np.abs(y_true))
        return rmse / (normalizer + 1e-12)
    
    @staticmethod
    def sparsity(x: np.ndarray, threshold: float = 1e-6) -> float:
        """
        Fraction of nodes with significant leaks.
        
        Args:
            x: Leak vector(s), shape (num_nodes,) or (num_scenarios, num_nodes)
            threshold: Consider leak significant if > threshold
        
        Returns:
            Fraction of nodes with leaks
        """
        if x.ndim == 1:
            x = x.reshape(1, -1)
        
        num_significant = np.sum(np.abs(x) > threshold, axis=1)
        return np.mean(num_significant / x.shape[1])
    
    @staticmethod
    def all_metrics(
        x_true: np.ndarray,
        x_pred: np.ndarray,
        A: np.ndarray,
        y_true: Optional[np.ndarray] = None,
    ) -> Dict[str, float]:
        """
        Compute all metrics at once.
        
        Args:
            x_true: True leak vector(s)
            x_pred: Predicted leak vector(s)
            A: Sensitivity matrix (for computing y if needed)
            y_true: Optional pre-computed measurements
        
        Returns:
            Dictionary with all metrics
        """
        metrics = {
            'l2_error': LeakLocalizationMetrics.l2_error(x_true, x_pred),
            'localization_error': LeakLocalizationMetrics.localization_error(x_true, x_pred),
            'top_1_accuracy': LeakLocalizationMetrics.top_k_accuracy(x_true, x_pred, k=1),
            'top_3_accuracy': LeakLocalizationMetrics.top_k_accuracy(x_true, x_pred, k=3),
            'top_5_accuracy': LeakLocalizationMetrics.top_k_accuracy(x_true, x_pred, k=5),
            'sparsity_true': LeakLocalizationMetrics.sparsity(x_true),
            'sparsity_pred': LeakLocalizationMetrics.sparsity(x_pred),
        }
        
        # Compute measurement error if possible
        if y_true is not None:
            y_pred = x_pred @ A.T if x_pred.ndim > 1 else (x_pred @ A.T).reshape(1, -1)
            metrics['nrmse'] = LeakLocalizationMetrics.normalized_rmse(y_true, y_pred)
        else:
            # Compute from x
            if x_true.ndim == 1:
                y_true_computed = x_true @ A.T
                y_pred_computed = x_pred @ A.T
            else:
                y_true_computed = x_true @ A.T
                y_pred_computed = x_pred @ A.T
            metrics['nrmse'] = LeakLocalizationMetrics.normalized_rmse(y_true_computed, y_pred_computed)
        
        return metrics


def print_metrics(metrics: Dict[str, float], prefix: str = ""):
    """Pretty-print metrics."""
    print(f"\n{prefix}Leak Localization Metrics:")
    print("-" * 50)
    for key, value in metrics.items():
        if isinstance(value, float):
            print(f"  {key:.<30} {value:.4f}")
        else:
            print(f"  {key:.<30} {value}")
