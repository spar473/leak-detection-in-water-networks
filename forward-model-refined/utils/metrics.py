"""Small forward-model summary metrics used by exploratory tests."""

from __future__ import annotations

import numpy as np


def compute_metrics(heads: np.ndarray, flows: np.ndarray, demands: np.ndarray | None = None) -> dict:
    """Return a compact set of descriptive solver metrics."""
    metrics = {
        "head_min": float(np.min(heads)),
        "head_max": float(np.max(heads)),
        "head_mean": float(np.mean(heads)),
        "flow_min": float(np.min(flows)),
        "flow_max": float(np.max(flows)),
        "flow_norm": float(np.linalg.norm(flows)),
    }

    if demands is not None:
        metrics["demand_sum"] = float(np.sum(demands))

    return metrics
