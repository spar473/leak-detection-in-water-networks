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
    def _true_sets(x_true: np.ndarray, threshold: float = 1e-6) -> list[set[int]]:
        if x_true.ndim == 1:
            x_true = x_true.reshape(1, -1)
        true_sets = []
        for i in range(x_true.shape[0]):
            true_sets.append(set(np.where(x_true[i] > threshold)[0]))
        return true_sets

    @staticmethod
    def _topk_sets(x_pred: np.ndarray, ks: list[int]) -> list[list[set[int]]]:
        if x_pred.ndim == 1:
            x_pred = x_pred.reshape(1, -1)
        ranked = np.argsort(-np.abs(x_pred), axis=1)
        topk_sets = []
        for k in ks:
            k = max(1, int(k))
            topk_sets.append([set(row[:k]) for row in ranked])
        return topk_sets

    @staticmethod
    def recall_at_k(x_true: np.ndarray, x_pred: np.ndarray, k: int = 3, threshold: float = 1e-6) -> float:
        true_sets = LeakLocalizationMetrics._true_sets(x_true, threshold=threshold)
        pred_sets = LeakLocalizationMetrics._topk_sets(x_pred, [k])[0]
        recalls = []
        for true_set, pred_set in zip(true_sets, pred_sets):
            if not true_set:
                continue
            recalls.append(len(true_set & pred_set) / float(len(true_set)))
        return float(np.mean(recalls)) if recalls else 0.0

    @staticmethod
    def precision_at_k(x_true: np.ndarray, x_pred: np.ndarray, k: int = 3, threshold: float = 1e-6) -> float:
        true_sets = LeakLocalizationMetrics._true_sets(x_true, threshold=threshold)
        pred_sets = LeakLocalizationMetrics._topk_sets(x_pred, [k])[0]
        precisions = []
        for true_set, pred_set in zip(true_sets, pred_sets):
            if not pred_set:
                continue
            precisions.append(len(true_set & pred_set) / float(len(pred_set)))
        return float(np.mean(precisions)) if precisions else 0.0

    @staticmethod
    def f1_at_k(x_true: np.ndarray, x_pred: np.ndarray, k: int = 3, threshold: float = 1e-6) -> float:
        precision = LeakLocalizationMetrics.precision_at_k(x_true, x_pred, k=k, threshold=threshold)
        recall = LeakLocalizationMetrics.recall_at_k(x_true, x_pred, k=k, threshold=threshold)
        if precision + recall == 0:
            return 0.0
        return 2.0 * precision * recall / (precision + recall)

    @staticmethod
    def jaccard_at_k(x_true: np.ndarray, x_pred: np.ndarray, k: int = 3, threshold: float = 1e-6) -> float:
        true_sets = LeakLocalizationMetrics._true_sets(x_true, threshold=threshold)
        pred_sets = LeakLocalizationMetrics._topk_sets(x_pred, [k])[0]
        scores = []
        for true_set, pred_set in zip(true_sets, pred_sets):
            union = true_set | pred_set
            if not union:
                continue
            scores.append(len(true_set & pred_set) / float(len(union)))
        return float(np.mean(scores)) if scores else 0.0

    @staticmethod
    def exact_set_accuracy(x_true: np.ndarray, x_pred: np.ndarray, threshold: float = 1e-6) -> float:
        if x_true.ndim == 1:
            x_true = x_true.reshape(1, -1)
            x_pred = x_pred.reshape(1, -1)

        accuracies = []
        for i in range(x_true.shape[0]):
            true_set = set(np.where(x_true[i] > threshold)[0])
            k = max(1, len(true_set))
            pred_set = set(np.argsort(-np.abs(x_pred[i]))[:k])
            accuracies.append(1.0 if pred_set == true_set else 0.0)
        return float(np.mean(accuracies)) if accuracies else 0.0
    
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


class LeakClassificationMetrics:
    """Node-wise 0/1 leak classification metrics from inverse leak scores."""

    @staticmethod
    def binary_labels(x: np.ndarray, threshold: float = 1e-6) -> np.ndarray:
        """Convert leak rates or leak scores to node-wise binary labels."""
        return np.asarray(np.abs(x) >= threshold, dtype=bool)

    @staticmethod
    def confusion_counts(
        x_true: np.ndarray,
        x_pred: np.ndarray,
        score_threshold: float,
        true_threshold: float = 1e-6,
    ) -> Dict[str, int]:
        """Return flattened node-wise TP/FP/TN/FN counts."""
        y_true = LeakClassificationMetrics.binary_labels(x_true, true_threshold).ravel()
        y_pred = LeakClassificationMetrics.binary_labels(x_pred, score_threshold).ravel()

        tp = int(np.sum(y_true & y_pred))
        fp = int(np.sum(~y_true & y_pred))
        tn = int(np.sum(~y_true & ~y_pred))
        fn = int(np.sum(y_true & ~y_pred))
        return {"tp": tp, "fp": fp, "tn": tn, "fn": fn}

    @staticmethod
    def metrics_from_counts(counts: Dict[str, int]) -> Dict[str, float]:
        """Compute rates and summary scores from TP/FP/TN/FN counts."""
        tp = float(counts["tp"])
        fp = float(counts["fp"])
        tn = float(counts["tn"])
        fn = float(counts["fn"])
        total = max(tp + fp + tn + fn, 1.0)

        precision = tp / max(tp + fp, 1.0)
        recall = tp / max(tp + fn, 1.0)
        specificity = tn / max(tn + fp, 1.0)
        fpr = fp / max(fp + tn, 1.0)
        fnr = fn / max(fn + tp, 1.0)
        f1 = 0.0 if precision + recall == 0 else 2.0 * precision * recall / (precision + recall)

        return {
            "accuracy": (tp + tn) / total,
            "precision": precision,
            "recall": recall,
            "specificity": specificity,
            "f1": f1,
            "false_positive_rate": fpr,
            "false_negative_rate": fnr,
        }

    @staticmethod
    def all_metrics(
        x_true: np.ndarray,
        x_pred: np.ndarray,
        score_threshold: float,
        true_threshold: float = 1e-6,
    ) -> Dict[str, float]:
        """Return node-wise classification counts and rates."""
        counts = LeakClassificationMetrics.confusion_counts(
            x_true=x_true,
            x_pred=x_pred,
            score_threshold=score_threshold,
            true_threshold=true_threshold,
        )
        metrics = LeakClassificationMetrics.metrics_from_counts(counts)
        return {**{key: float(value) for key, value in counts.items()}, **metrics}

    @staticmethod
    def threshold_grid(x_pred: np.ndarray, max_thresholds: int = 120) -> np.ndarray:
        """Build a compact threshold grid from score magnitudes."""
        scores = np.abs(np.asarray(x_pred, dtype=float)).ravel()
        positive_scores = scores[scores > 0]
        if positive_scores.size == 0:
            return np.array([0.0], dtype=float)

        quantiles = np.linspace(0.0, 1.0, min(max_thresholds, positive_scores.size))
        grid = np.unique(np.quantile(positive_scores, quantiles))
        return np.insert(grid, 0, 0.0)

    @staticmethod
    def select_threshold(
        x_true: np.ndarray,
        x_pred: np.ndarray,
        method: str = "f1",
        true_threshold: float = 1e-6,
        false_negative_cost: float = 5.0,
        false_positive_cost: float = 1.0,
    ) -> Tuple[float, Dict[str, float]]:
        """Select a score threshold using F1, Youden, or decision-risk objective."""
        method = method.lower()
        best_threshold = 0.0
        best_metrics: Dict[str, float] = {}
        best_score = -np.inf

        for threshold in LeakClassificationMetrics.threshold_grid(x_pred):
            metrics = LeakClassificationMetrics.all_metrics(
                x_true=x_true,
                x_pred=x_pred,
                score_threshold=float(threshold),
                true_threshold=true_threshold,
            )
            if method == "risk":
                risk = false_negative_cost * metrics["fn"] + false_positive_cost * metrics["fp"]
                score = -risk
                metrics["decision_risk"] = float(risk)
            elif method == "youden":
                score = metrics["recall"] + metrics["specificity"] - 1.0
            else:
                score = metrics["f1"]

            if score > best_score:
                best_score = float(score)
                best_threshold = float(threshold)
                best_metrics = metrics

        best_metrics["threshold"] = best_threshold
        best_metrics["threshold_method"] = method
        return best_threshold, best_metrics


def print_metrics(metrics: Dict[str, float], prefix: str = ""):
    """Pretty-print metrics."""
    print(f"\n{prefix}Leak Localization Metrics:")
    print("-" * 50)
    for key, value in metrics.items():
        if isinstance(value, float):
            print(f"  {key:.<30} {value:.4f}")
        else:
            print(f"  {key:.<30} {value}")


def _prepare_threshold_data(
    x_true: np.ndarray,
    x_pred: np.ndarray,
    true_threshold: float,
) -> Tuple[np.ndarray, np.ndarray]:
    """Prepare boolean truth labels and prediction magnitudes."""
    if x_true.ndim == 1:
        x_true = x_true.reshape(1, -1)
    if x_pred.ndim == 1:
        x_pred = x_pred.reshape(1, -1)
    true_mask = x_true > true_threshold
    pred_mag = np.abs(x_pred)
    return true_mask, pred_mag


def _threshold_grid(
    pred_mag: np.ndarray,
    thresholds: Optional[np.ndarray],
    num_thresholds: int,
) -> np.ndarray:
    """Generate monotonic threshold grid for sweep."""
    if thresholds is not None:
        grid = np.asarray(thresholds, dtype=float)
        if grid.size == 0:
            raise ValueError("thresholds must contain at least one value")
        return np.unique(grid)

    mags = pred_mag.ravel()
    if mags.size == 0:
        return np.array([0.0], dtype=float)

    max_val = float(np.max(mags))
    if max_val <= 0.0:
        return np.array([0.0, 1e-12], dtype=float)

    quantiles = np.linspace(0.0, 1.0, max(2, num_thresholds))
    grid = np.quantile(mags, quantiles)
    grid = np.concatenate(([0.0], grid, [max_val + 1e-12]))
    return np.unique(grid)


def threshold_sweep(
    x_true: np.ndarray,
    x_pred: np.ndarray,
    thresholds: Optional[np.ndarray] = None,
    true_threshold: float = 1e-6,
    num_thresholds: int = 80,
) -> Dict[str, np.ndarray]:
    """
    Sweep prediction thresholds and compute confusion statistics.
    """
    true_mask, pred_mag = _prepare_threshold_data(x_true, x_pred, true_threshold)
    grid = _threshold_grid(pred_mag, thresholds, num_thresholds)

    tp = []
    fp = []
    tn = []
    fn = []
    precision = []
    recall = []
    fpr = []
    fnr = []

    for threshold in grid:
        pred_mask = pred_mag >= threshold
        tp_count = int(np.sum(pred_mask & true_mask))
        fp_count = int(np.sum(pred_mask & ~true_mask))
        tn_count = int(np.sum(~pred_mask & ~true_mask))
        fn_count = int(np.sum(~pred_mask & true_mask))

        tp.append(tp_count)
        fp.append(fp_count)
        tn.append(tn_count)
        fn.append(fn_count)

        precision.append(tp_count / (tp_count + fp_count) if (tp_count + fp_count) > 0 else 0.0)
        recall.append(tp_count / (tp_count + fn_count) if (tp_count + fn_count) > 0 else 0.0)
        fpr.append(fp_count / (fp_count + tn_count) if (fp_count + tn_count) > 0 else 0.0)
        fnr.append(fn_count / (fn_count + tp_count) if (fn_count + tp_count) > 0 else 0.0)

    return {
        "thresholds": grid,
        "tp": np.asarray(tp, dtype=float),
        "fp": np.asarray(fp, dtype=float),
        "tn": np.asarray(tn, dtype=float),
        "fn": np.asarray(fn, dtype=float),
        "precision": np.asarray(precision, dtype=float),
        "recall": np.asarray(recall, dtype=float),
        "fpr": np.asarray(fpr, dtype=float),
        "fnr": np.asarray(fnr, dtype=float),
    }


def compute_roc_curve(
    x_true: np.ndarray,
    x_pred: np.ndarray,
    thresholds: Optional[np.ndarray] = None,
    true_threshold: float = 1e-6,
    num_thresholds: int = 80,
) -> Dict[str, np.ndarray]:
    """Compute ROC curve data from leak predictions."""
    sweep = threshold_sweep(
        x_true,
        x_pred,
        thresholds=thresholds,
        true_threshold=true_threshold,
        num_thresholds=num_thresholds,
    )
    return {
        "thresholds": sweep["thresholds"],
        "tpr": sweep["recall"],
        "fpr": sweep["fpr"],
        "tp": sweep["tp"],
        "fp": sweep["fp"],
        "tn": sweep["tn"],
        "fn": sweep["fn"],
    }


def compute_precision_recall_curve(
    x_true: np.ndarray,
    x_pred: np.ndarray,
    thresholds: Optional[np.ndarray] = None,
    true_threshold: float = 1e-6,
    num_thresholds: int = 80,
) -> Dict[str, np.ndarray]:
    """Compute precision-recall curve data from leak predictions."""
    sweep = threshold_sweep(
        x_true,
        x_pred,
        thresholds=thresholds,
        true_threshold=true_threshold,
        num_thresholds=num_thresholds,
    )
    return {
        "thresholds": sweep["thresholds"],
        "precision": sweep["precision"],
        "recall": sweep["recall"],
        "tp": sweep["tp"],
        "fp": sweep["fp"],
        "fn": sweep["fn"],
    }


def compute_risk_curve(
    x_true: np.ndarray,
    x_pred: np.ndarray,
    c_fp: float = 1.0,
    c_fn: float = 5.0,
    thresholds: Optional[np.ndarray] = None,
    true_threshold: float = 1e-6,
    num_thresholds: int = 80,
) -> Dict[str, np.ndarray | float]:
    """Compute decision risk curve and optimal threshold."""
    sweep = threshold_sweep(
        x_true,
        x_pred,
        thresholds=thresholds,
        true_threshold=true_threshold,
        num_thresholds=num_thresholds,
    )
    risk = c_fp * sweep["fp"] + c_fn * sweep["fn"]
    best_idx = int(np.argmin(risk)) if risk.size else 0
    return {
        "thresholds": sweep["thresholds"],
        "risk": risk,
        "tp": sweep["tp"],
        "fp": sweep["fp"],
        "tn": sweep["tn"],
        "fn": sweep["fn"],
        "precision": sweep["precision"],
        "recall": sweep["recall"],
        "fpr": sweep["fpr"],
        "fnr": sweep["fnr"],
        "optimal_threshold": float(sweep["thresholds"][best_idx]),
        "min_risk": float(risk[best_idx]) if risk.size else float("inf"),
    }
