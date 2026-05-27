"""Sensor preprocessing and candidate refinement for leak localisation."""

from __future__ import annotations

import itertools
from dataclasses import dataclass
from typing import Iterable

import numpy as np


@dataclass(frozen=True)
class CandidateTrial:
    """One tested candidate set during residual refinement."""

    sample: int
    source_model: str
    refined_model: str
    candidate_set_rank: int
    candidate_nodes: tuple[int, ...]
    source_scores: tuple[float, ...]
    candidate_leak_rates: tuple[float, ...]
    residual_norm: float


def preprocess_sensor_space(
    A: np.ndarray,
    *sensor_arrays: np.ndarray,
    method: str = "none",
) -> tuple[np.ndarray, ...]:
    """Apply a shared sensor-space transform to A and scenario measurements."""
    if method == "none":
        return (A, *sensor_arrays)
    if method != "demean":
        raise ValueError(f"Unknown sensor preprocessing method: {method}")

    processed = [A - A.mean(axis=0, keepdims=True)]
    for values in sensor_arrays:
        processed.append(values - values.mean(axis=1, keepdims=True))
    return tuple(processed)


def _active_set_nnls(A_subset: np.ndarray, y: np.ndarray) -> np.ndarray:
    """Solve a tiny non-negative least-squares problem by active-set search."""
    n_columns = A_subset.shape[1]
    best_rates = np.zeros(n_columns, dtype=float)
    best_residual = float(np.linalg.norm(y))

    for active_size in range(1, n_columns + 1):
        for active in itertools.combinations(range(n_columns), active_size):
            active_rates, *_ = np.linalg.lstsq(A_subset[:, active], y, rcond=None)
            if np.any(active_rates < -1e-12):
                continue
            rates = np.zeros(n_columns, dtype=float)
            rates[list(active)] = np.maximum(active_rates, 0.0)
            residual = float(np.linalg.norm(y - A_subset @ rates))
            if residual < best_residual:
                best_rates = rates
                best_residual = residual

    return best_rates


def _candidate_sets(candidate_nodes: Iterable[int], leak_count: int) -> Iterable[tuple[int, ...]]:
    nodes = [int(node) for node in candidate_nodes]
    combo_size = min(max(1, int(leak_count)), len(nodes))
    yield from itertools.combinations(nodes, combo_size)


def refine_candidates(
    A: np.ndarray,
    y: np.ndarray,
    x_pred: np.ndarray,
    k: int,
    leak_count: int = 1,
    non_negative: bool = True,
    source_model: str = "model",
) -> tuple[np.ndarray, list[CandidateTrial]]:
    """Refine top-k model candidates by direct forward-model residual checks.

    The regression model is treated as a candidate generator. For each sample,
    the top-k predicted nodes are tested with a least-squares fit against the
    sensor residual vector, and the lowest-residual node set is returned.
    """
    if k <= 0:
        return np.array(x_pred, copy=True), []
    if y.ndim == 1:
        y = y.reshape(1, -1)
    if x_pred.ndim == 1:
        x_pred = x_pred.reshape(1, -1)
    if y.shape[0] != x_pred.shape[0]:
        raise ValueError("y and x_pred must contain the same number of samples")

    candidate_k = min(int(k), x_pred.shape[1])
    refined_name = f"{source_model}_refined_k{candidate_k}_m{max(1, int(leak_count))}"
    refined = np.zeros_like(x_pred, dtype=float)
    trials: list[CandidateTrial] = []
    column_denoms = np.sum(A * A, axis=0)

    for sample_idx, (prediction_row, y_row) in enumerate(zip(x_pred, y)):
        top_nodes = np.argsort(-np.abs(prediction_row))[:candidate_k]
        best_nodes: tuple[int, ...] = (int(top_nodes[0]),)
        best_rates = np.array([0.0], dtype=float)
        best_residual = float("inf")

        for rank, nodes in enumerate(_candidate_sets(top_nodes, leak_count), start=1):
            A_subset = A[:, nodes]
            if len(nodes) == 1:
                denom = float(column_denoms[nodes[0]])
                rate = 0.0 if denom <= 1e-20 else float((A[:, nodes[0]] @ y_row) / denom)
                rates = np.array([rate], dtype=float)
                if non_negative:
                    rates = np.maximum(rates, 0.0)
            elif non_negative:
                rates = _active_set_nnls(A_subset, y_row)
            else:
                rates, *_ = np.linalg.lstsq(A_subset, y_row, rcond=None)

            residual = float(np.linalg.norm(y_row - A_subset @ rates))
            trials.append(
                CandidateTrial(
                    sample=sample_idx,
                    source_model=source_model,
                    refined_model=refined_name,
                    candidate_set_rank=rank,
                    candidate_nodes=tuple(int(node) for node in nodes),
                    source_scores=tuple(float(abs(prediction_row[node])) for node in nodes),
                    candidate_leak_rates=tuple(float(rate) for rate in rates),
                    residual_norm=residual,
                )
            )
            if residual < best_residual:
                best_nodes = tuple(int(node) for node in nodes)
                best_rates = np.asarray(rates, dtype=float)
                best_residual = residual

        for node, rate in zip(best_nodes, best_rates):
            refined[sample_idx, node] = rate

    return refined, trials


def refine_prediction_dict(
    A: np.ndarray,
    y: np.ndarray,
    predictions: dict[str, np.ndarray],
    k: int,
    leak_count: int = 1,
    non_negative: bool = True,
) -> tuple[dict[str, np.ndarray], list[CandidateTrial]]:
    """Add refined predictions for every model in a prediction dictionary."""
    if k <= 0:
        return dict(predictions), []

    refined_predictions = dict(predictions)
    all_trials: list[CandidateTrial] = []
    for model_name, x_pred in predictions.items():
        refined, trials = refine_candidates(
            A=A,
            y=y,
            x_pred=x_pred,
            k=k,
            leak_count=leak_count,
            non_negative=non_negative,
            source_model=model_name,
        )
        refined_name = f"{model_name}_refined_k{min(int(k), x_pred.shape[1])}_m{max(1, int(leak_count))}"
        refined_predictions[refined_name] = refined
        all_trials.extend(trials)

    return refined_predictions, all_trials


def candidate_trials_to_rows(trials: Iterable[CandidateTrial]) -> list[dict[str, object]]:
    """Convert candidate refinement diagnostics to CSV-ready rows."""
    rows: list[dict[str, object]] = []
    for trial in trials:
        rows.append(
            {
                "sample": trial.sample,
                "source_model": trial.source_model,
                "refined_model": trial.refined_model,
                "candidate_set_rank": trial.candidate_set_rank,
                "candidate_nodes": ",".join(str(node) for node in trial.candidate_nodes),
                "source_scores": ",".join(f"{score:.12g}" for score in trial.source_scores),
                "candidate_leak_rates": ",".join(f"{rate:.12g}" for rate in trial.candidate_leak_rates),
                "residual_norm": trial.residual_norm,
            }
        )
    return rows
