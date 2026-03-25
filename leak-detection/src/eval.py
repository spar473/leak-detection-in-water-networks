from __future__ import annotations

"""Evaluation helpers for leak classification experiments."""

from dataclasses import dataclass
from typing import Any, Optional

import numpy as np
import networkx as nx


def accuracy(y_true: np.ndarray, y_pred: np.ndarray) -> float:
    """Simple proportion of correct predictions."""
    return float(np.mean(y_true == y_pred))


def topk_accuracy(y_true: np.ndarray, proba: np.ndarray, classes: np.ndarray, k: int = 3) -> float:
    """Top-k accuracy given probability-like scores.

    Args:
        y_true: Ground truth integer labels.
        proba: Score matrix of shape (n_samples, n_classes_model).
        classes: Class labels aligned to columns in ``proba``.
        k: Number of highest-scoring classes to consider a hit.
    """
    # indices of top-k probs per row
    topk_idx = np.argsort(-proba, axis=1)[:, :k]
    topk_labels = classes[topk_idx]
    hits = [yt in topk_labels[i] for i, yt in enumerate(y_true)]
    return float(np.mean(hits))


def mean_graph_distance_error(G: nx.Graph, y_true: np.ndarray, y_pred: np.ndarray) -> float:
    """Average shortest-path error between predicted and true leak nodes.

    Considers only leak labels (y>0). Predicting y=0 for a leak incurs
    distance from leak node to the source as a penalty baseline.
    """
    leak_mask = y_true > 0
    if not np.any(leak_mask):
        return float("nan")

    # precompute all-pairs shortest path lengths (small graphs only)
    sp = dict(nx.all_pairs_shortest_path_length(G))

    dists = []
    for yt, yp in zip(y_true[leak_mask], y_pred[leak_mask]):
        true_node = int(yt - 1)
        if yp == 0:
            pred_node = 0  # penalize as predicting source-ish (simple)
        else:
            pred_node = int(yp - 1)

        d = sp[true_node].get(pred_node, None)
        if d is None:
            # disconnected shouldn't happen
            continue
        dists.append(d)

    return float(np.mean(dists)) if dists else float("nan")