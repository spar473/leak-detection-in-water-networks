"""Ambiguity-aware metrics derived from sensitivity signatures."""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any

import numpy as np


def sensitivity_column_correlation(A: np.ndarray, zero_tol: float = 1e-15) -> np.ndarray:
    """Return signed column correlations between leak sensitivity signatures."""
    A = np.asarray(A, dtype=float)
    if A.ndim != 2:
        raise ValueError(f"A must be 2D, got shape {A.shape}")
    norms = np.linalg.norm(A, axis=0)
    denom = np.where(norms > zero_tol, norms, 1.0)
    normalized = A / denom
    corr = np.clip(normalized.T @ normalized, -1.0, 1.0)
    zero = norms <= zero_tol
    if np.any(zero):
        corr[zero, :] = 0.0
        corr[:, zero] = 0.0
    np.fill_diagonal(corr, 1.0)
    return corr


def _ids_for_columns(A: np.ndarray, node_ids: Sequence[int] | None) -> list[int]:
    if node_ids is None:
        return list(range(A.shape[1]))
    ids = [int(node) for node in node_ids]
    if len(ids) != A.shape[1]:
        raise ValueError(f"node_ids length ({len(ids)}) must match A columns ({A.shape[1]})")
    return ids


def _index_lookup(A: np.ndarray, node_ids: Sequence[int] | None) -> dict[int, int]:
    ids = _ids_for_columns(A, node_ids)
    return {int(node): idx for idx, node in enumerate(ids)}


def _as_node_list(nodes: int | Sequence[int] | np.ndarray) -> list[int]:
    if isinstance(nodes, (int, np.integer)):
        return [int(nodes)]
    return [int(node) for node in list(nodes)]


def ambiguity_families(
    A: np.ndarray,
    node_ids: Sequence[int] | None = None,
    threshold: float = 0.98,
) -> list[list[int]]:
    """Group nodes connected by sensitivity-column correlation >= threshold."""
    A = np.asarray(A, dtype=float)
    ids = _ids_for_columns(A, node_ids)
    corr = sensitivity_column_correlation(A)
    n = corr.shape[0]
    visited = np.zeros(n, dtype=bool)
    families: list[list[int]] = []

    for start in range(n):
        if visited[start]:
            continue
        stack = [start]
        visited[start] = True
        component = []
        while stack:
            idx = stack.pop()
            component.append(ids[idx])
            neighbours = np.where(corr[idx] >= float(threshold))[0]
            for neighbour in neighbours:
                if not visited[int(neighbour)]:
                    visited[int(neighbour)] = True
                    stack.append(int(neighbour))
        families.append(sorted(component))

    return sorted(families, key=lambda family: (-len(family), family[0] if family else -1))


def ambiguity_family_for_node(
    A: np.ndarray,
    node: int,
    node_ids: Sequence[int] | None = None,
    threshold: float = 0.98,
) -> list[int]:
    """Return the ambiguity family containing one node."""
    target = int(node)
    for family in ambiguity_families(A, node_ids=node_ids, threshold=threshold):
        if target in family:
            return family
    return []


def ambiguity_hit(
    true_nodes: int | Sequence[int] | np.ndarray,
    predicted_ranked_nodes: int | Sequence[int] | np.ndarray,
    A: np.ndarray,
    threshold: float = 0.98,
    node_ids: Sequence[int] | None = None,
) -> dict[str, Any]:
    """Evaluate whether the top predicted node exactly or ambiguously matches truth."""
    A = np.asarray(A, dtype=float)
    true_list = _as_node_list(true_nodes)
    predicted_list = _as_node_list(predicted_ranked_nodes)
    predicted_node = int(predicted_list[0]) if predicted_list else -1
    lookup = _index_lookup(A, node_ids)
    corr = sensitivity_column_correlation(A)

    exact = predicted_node in true_list
    best_corr = float("nan")
    best_true = int(true_list[0]) if true_list else -1
    best_family: list[int] = []
    ambiguity = False

    pred_idx = lookup.get(predicted_node)
    for true_node in true_list:
        true_idx = lookup.get(int(true_node))
        if true_idx is None:
            continue
        family = ambiguity_family_for_node(A, int(true_node), node_ids=node_ids, threshold=threshold)
        if pred_idx is not None:
            value = float(corr[true_idx, pred_idx])
            if not np.isfinite(best_corr) or value > best_corr:
                best_corr = value
                best_true = int(true_node)
                best_family = family
        elif not best_family:
            best_family = family
            best_true = int(true_node)
        if predicted_node in family:
            ambiguity = True

    return {
        "exact_hit": bool(exact),
        "ambiguity_hit": bool(ambiguity),
        "best_signature_correlation": best_corr,
        "predicted_node": predicted_node,
        "true_node": best_true,
        "ambiguity_family_size": int(len(best_family)),
    }


def _coverage_by_family(
    true_nodes: list[int],
    predicted_nodes: list[int],
    A: np.ndarray,
    threshold: float,
    node_ids: Sequence[int] | None,
) -> bool:
    if not true_nodes:
        return False
    predicted = set(predicted_nodes)
    for true_node in true_nodes:
        family = set(ambiguity_family_for_node(A, true_node, node_ids=node_ids, threshold=threshold))
        if not family.intersection(predicted):
            return False
    return True


def ambiguity_metrics_for_sample(
    true_nodes: int | Sequence[int] | np.ndarray,
    predicted_ranked_nodes: Sequence[int] | np.ndarray,
    A: np.ndarray,
    threshold: float = 0.98,
    node_ids: Sequence[int] | None = None,
) -> dict[str, Any]:
    """Return exact and ambiguity-aware top-k metrics for one sample."""
    A = np.asarray(A, dtype=float)
    true_list = _as_node_list(true_nodes)
    predicted = _as_node_list(predicted_ranked_nodes)
    true_set = set(true_list)
    lookup = _index_lookup(A, node_ids)
    corr = sensitivity_column_correlation(A)

    metrics: dict[str, Any] = {}
    for k in (1, 3, 5):
        top = predicted[: min(k, len(predicted))]
        top_set = set(top)
        metrics[f"exact_top{k}"] = bool(true_set.issubset(top_set)) if true_set else False
        metrics[f"ambiguity_top{k}"] = _coverage_by_family(true_list, top, A, threshold, node_ids)

    family_sizes = [
        len(ambiguity_family_for_node(A, true_node, node_ids=node_ids, threshold=threshold))
        for true_node in true_list
    ]
    best_corrs = []
    corr_candidates = predicted[: min(5, len(predicted))]
    for true_node in true_list:
        true_idx = lookup.get(int(true_node))
        if true_idx is None:
            continue
        values = [float(corr[true_idx, lookup[pred]]) for pred in corr_candidates if pred in lookup]
        if values:
            best_corrs.append(float(np.max(values)))

    top1 = ambiguity_hit(true_list, predicted[:1], A, threshold=threshold, node_ids=node_ids)
    metrics.update(
        {
            "mean_best_signature_corr": float(np.mean(best_corrs)) if best_corrs else float("nan"),
            "best_signature_corr": top1["best_signature_correlation"],
            "predicted_same_ambiguity_family": bool(top1["ambiguity_hit"]),
            "true_family_sizes": family_sizes,
            "true_ambiguity_family_size": int(max(family_sizes)) if family_sizes else 0,
        }
    )
    return metrics


def ambiguity_metrics_for_predictions(
    x_true: np.ndarray,
    x_pred: np.ndarray,
    A: np.ndarray,
    threshold: float = 0.98,
    true_threshold: float = 1e-6,
    node_ids: Sequence[int] | None = None,
) -> dict[str, float]:
    """Aggregate ambiguity-aware metrics over predicted leak-score rows."""
    x_true = np.asarray(x_true, dtype=float)
    x_pred = np.asarray(x_pred, dtype=float)
    if x_true.ndim == 1:
        x_true = x_true.reshape(1, -1)
    if x_pred.ndim == 1:
        x_pred = x_pred.reshape(1, -1)
    if x_true.shape != x_pred.shape:
        raise ValueError(f"x_true and x_pred must have matching shapes, got {x_true.shape} and {x_pred.shape}")

    ranked = np.argsort(-np.abs(x_pred), axis=1)
    rows = []
    ids = _ids_for_columns(np.asarray(A, dtype=float), node_ids)
    for truth, ranked_row in zip(x_true, ranked):
        true_idx = np.where(truth > true_threshold)[0].astype(int).tolist()
        if not true_idx:
            continue
        true_nodes = [ids[idx] for idx in true_idx]
        predicted_nodes = [ids[idx] for idx in ranked_row.astype(int)[:5].tolist()]
        rows.append(ambiguity_metrics_for_sample(true_nodes, predicted_nodes, A, threshold=threshold, node_ids=node_ids))

    if not rows:
        return {
            "ambiguity_top1": 0.0,
            "ambiguity_top3": 0.0,
            "ambiguity_top5": 0.0,
            "mean_best_signature_corr": float("nan"),
            "mean_true_ambiguity_family_size": float("nan"),
        }
    return {
        "ambiguity_top1": float(np.mean([row["ambiguity_top1"] for row in rows])),
        "ambiguity_top3": float(np.mean([row["ambiguity_top3"] for row in rows])),
        "ambiguity_top5": float(np.mean([row["ambiguity_top5"] for row in rows])),
        "mean_best_signature_corr": float(np.nanmean([row["mean_best_signature_corr"] for row in rows])),
        "mean_true_ambiguity_family_size": float(np.mean([row["true_ambiguity_family_size"] for row in rows])),
    }
