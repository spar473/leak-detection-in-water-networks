"""
Evaluation metrics for leak localization.
"""

import numpy as np


def compute_metrics(x_true, x_pred):
    """
    Compute standard leak localization metrics.
    
    Args:
        x_true (np.ndarray): True leak vector
        x_pred (np.ndarray): Predicted leak vector
    
    Returns:
        dict: Metrics including:
            - 'l2_error': L2 norm of error
            - 'l1_error': L1 norm of error
            - 'localization_accuracy': Fraction of leak locations correctly identified
            - 'top_k_accuracy': Accuracy of top-k predicted leaks
    """
    l2_error = np.linalg.norm(x_pred - x_true)
    l1_error = np.linalg.norm(x_pred - x_true, ord=1)
    
    # Localization accuracy: did we identify the right leak nodes?
    true_leak_nodes = np.where(x_true > 1e-6)[0]
    pred_leak_nodes = np.where(x_pred > 1e-6)[0]
    
    if len(true_leak_nodes) > 0:
        correctly_identified = len(np.intersect1d(true_leak_nodes, pred_leak_nodes))
        total_true = len(true_leak_nodes)
        localization_accuracy = correctly_identified / total_true
    else:
        localization_accuracy = 1.0 if len(pred_leak_nodes) == 0 else 0.0
    
    # Top-k accuracy: is the true leak in the top-k predictions?
    k = min(3, len(x_true))
    if k > 0 and len(true_leak_nodes) > 0:
        top_k_pred = np.argsort(x_pred)[-k:]
        top_k_accuracy = float(true_leak_nodes[0] in top_k_pred)
    else:
        top_k_accuracy = localization_accuracy
    
    return {
        'l2_error': l2_error,
        'l1_error': l1_error,
        'localization_accuracy': localization_accuracy,
        'top_k_accuracy': top_k_accuracy
    }
