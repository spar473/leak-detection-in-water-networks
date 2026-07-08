"""Learned combination of Ridge, linear, and nonlinear candidate evidence."""

from __future__ import annotations

from dataclasses import dataclass

import networkx as nx
import numpy as np
import pandas as pd
from scipy.optimize import nnls
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

RANK_FEATURES = [
    "candidate_count",
    "nonlinear_residual",
    "linear_residual",
    "nonlinear_linear_gain",
    "nonlinear_linear_ratio",
    "selection_score",
    "ridge_support_mean",
    "ridge_support_min",
    "ridge_support_max",
    "ridge_rank_mean",
    "ridge_rank_max",
    "rate_mean",
    "rate_min",
    "rate_max",
    "rate_span",
    "rate_boundary_margin",
    "pair_graph_distance",
    "function_evaluations",
    "hydraulic_failures",
    "observation_rms",
    "assumed_sensor_sigma",
]

COUNT_FEATURES = [
    "best_single_nonlinear_residual",
    "best_pair_nonlinear_residual",
    "nonlinear_pair_gain",
    "nonlinear_pair_ratio",
    "best_single_linear_residual",
    "best_pair_linear_residual",
    "linear_pair_gain",
    "linear_pair_ratio",
    "best_single_selection_score",
    "best_pair_selection_score",
    "selection_score_gain",
    "best_single_ridge_support",
    "best_pair_ridge_support",
    "observation_rms",
    "assumed_sensor_sigma",
]


def _safe_ratio(numerator: float, denominator: float) -> float:
    return float(numerator / max(abs(denominator), 1e-12))


def candidate_feature_rows(
    *,
    case_id: str,
    seed: int,
    trial: int,
    noise_level: float,
    true_indices: tuple[int, ...],
    nonlinear_result,
    A: np.ndarray,
    observed: np.ndarray,
    sigma: np.ndarray,
    ridge: np.ndarray,
    network,
    leak_bounds: tuple[float, float],
) -> list[dict[str, object]]:
    """Convert every hydraulic candidate fit for one case into model features."""
    shortlist = tuple(map(int, nonlinear_result.shortlisted_nodes))
    ridge_values = np.abs(np.asarray(ridge, dtype=float))
    ridge_max = max(float(np.max(ridge_values[list(shortlist)])), np.finfo(float).eps)
    ordered = sorted(shortlist, key=lambda node: (-ridge_values[node], node))
    rank = {node: position + 1 for position, node in enumerate(ordered)}
    weighted_A = np.asarray(A, dtype=float) / np.asarray(sigma, dtype=float)[:, None]
    weighted_y = np.asarray(observed, dtype=float) / np.asarray(sigma, dtype=float)
    leak_min, leak_max = map(float, leak_bounds)
    leak_span = leak_max - leak_min
    true_set = set(map(int, true_indices))
    rows: list[dict[str, object]] = []

    for fit in nonlinear_result.candidate_fits:
        if not fit.converged:
            continue
        nodes = tuple(map(int, fit.nodes))
        linear_rates = nnls(weighted_A[:, nodes], weighted_y)[0]
        linear_residual = float(np.linalg.norm(weighted_A[:, nodes] @ linear_rates - weighted_y))
        rates = np.asarray(fit.rates, dtype=float)
        support = ridge_values[list(nodes)] / ridge_max
        ranks = np.asarray([rank[node] for node in nodes], dtype=float)
        boundary_margin = np.minimum(rates - leak_min, leak_max - rates) / max(leak_span, 1e-12)
        top_node = nodes[int(np.argmax(rates))]
        graph_error = min(
            float(nx.shortest_path_length(network.graph, network.nodes[true_index], network.nodes[top_node]))
            for true_index in true_indices
        )
        pair_distance = 0.0
        if len(nodes) == 2:
            pair_distance = float(nx.shortest_path_length(network.graph, network.nodes[nodes[0]], network.nodes[nodes[1]]))
        nonlinear_residual = float(fit.residual_norm)
        rows.append(
            {
                "case_id": case_id,
                "seed": seed,
                "trial": trial,
                "noise_level": noise_level,
                "true_leak_count": len(true_indices),
                "true_indices": ";".join(map(str, true_indices)),
                "candidate_count": len(nodes),
                "candidate_indices": ";".join(map(str, nodes)),
                "candidate_rates": ";".join(f"{rate:.17g}" for rate in rates),
                "exact_candidate": int(set(nodes) == true_set),
                "candidate_graph_error": graph_error,
                "nonlinear_residual": nonlinear_residual,
                "linear_residual": linear_residual,
                "nonlinear_linear_gain": linear_residual - nonlinear_residual,
                "nonlinear_linear_ratio": _safe_ratio(nonlinear_residual, linear_residual),
                "selection_score": float(fit.selection_score),
                "ridge_support_mean": float(np.mean(support)),
                "ridge_support_min": float(np.min(support)),
                "ridge_support_max": float(np.max(support)),
                "ridge_rank_mean": float(np.mean(ranks)),
                "ridge_rank_max": float(np.max(ranks)),
                "rate_mean": float(np.mean(rates)),
                "rate_min": float(np.min(rates)),
                "rate_max": float(np.max(rates)),
                "rate_span": float(np.ptp(rates)),
                "rate_boundary_margin": float(np.min(boundary_margin)),
                "pair_graph_distance": pair_distance,
                "function_evaluations": int(fit.function_evaluations),
                "hydraulic_failures": int(fit.hydraulic_failures),
                "observation_rms": float(np.linalg.norm(observed) / np.sqrt(observed.size)),
                "assumed_sensor_sigma": float(np.mean(sigma)),
            }
        )
    return rows


def count_feature_frame(candidates: pd.DataFrame) -> pd.DataFrame:
    """Build one one-vs-two feature row per simulated case."""
    rows: list[dict[str, object]] = []
    for case_id, frame in candidates.groupby("case_id", sort=False):
        singles = frame.loc[frame["candidate_count"] == 1].sort_values("nonlinear_residual")
        pairs = frame.loc[frame["candidate_count"] == 2].sort_values("nonlinear_residual")
        if singles.empty or pairs.empty:
            continue
        single = singles.iloc[0]
        pair = pairs.iloc[0]
        rows.append(
            {
                "case_id": case_id,
                "seed": int(single["seed"]),
                "true_leak_count": int(single["true_leak_count"]),
                "best_single_nonlinear_residual": float(single["nonlinear_residual"]),
                "best_pair_nonlinear_residual": float(pair["nonlinear_residual"]),
                "nonlinear_pair_gain": float(single["nonlinear_residual"] - pair["nonlinear_residual"]),
                "nonlinear_pair_ratio": _safe_ratio(float(pair["nonlinear_residual"]), float(single["nonlinear_residual"])),
                "best_single_linear_residual": float(single["linear_residual"]),
                "best_pair_linear_residual": float(pair["linear_residual"]),
                "linear_pair_gain": float(single["linear_residual"] - pair["linear_residual"]),
                "linear_pair_ratio": _safe_ratio(float(pair["linear_residual"]), float(single["linear_residual"])),
                "best_single_selection_score": float(single["selection_score"]),
                "best_pair_selection_score": float(pair["selection_score"]),
                "selection_score_gain": float(single["selection_score"] - pair["selection_score"]),
                "best_single_ridge_support": float(single["ridge_support_mean"]),
                "best_pair_ridge_support": float(pair["ridge_support_mean"]),
                "observation_rms": float(single["observation_rms"]),
                "assumed_sensor_sigma": float(single["assumed_sensor_sigma"]),
            }
        )
    return pd.DataFrame(rows)


def _logistic_pipeline(random_state: int) -> Pipeline:
    return Pipeline(
        [
            ("scale", StandardScaler()),
            (
                "model",
                LogisticRegression(
                    C=1.0,
                    class_weight="balanced",
                    max_iter=2_000,
                    random_state=random_state,
                    solver="liblinear",
                ),
            ),
        ]
    )


@dataclass
class StackedLeakReranker:
    count_model: Pipeline
    rank_model: Pipeline
    count_threshold: float = 0.5

    def select(self, case_candidates: pd.DataFrame) -> tuple[pd.Series, float]:
        count_frame = count_feature_frame(case_candidates)
        if len(count_frame) != 1:
            raise ValueError("case_candidates must describe one case with single and pair fits")
        probability_two = float(self.count_model.predict_proba(count_frame[COUNT_FEATURES])[:, 1][0])
        predicted_count = 2 if probability_two >= self.count_threshold else 1
        options = case_candidates.loc[case_candidates["candidate_count"] == predicted_count, :].copy()
        if options.empty:
            raise ValueError("No candidate fits exist for predicted leak count")
        options["stack_probability"] = self.rank_model.predict_proba(options[RANK_FEATURES])[:, 1]
        selected = options.sort_values(
            ["stack_probability", "nonlinear_residual", "candidate_indices"],
            ascending=[False, True, True],
        ).iloc[0]
        return selected, probability_two


def fit_stacked_reranker(candidates: pd.DataFrame, *, random_state: int = 42) -> StackedLeakReranker:
    counts = count_feature_frame(candidates)
    count_target = (counts["true_leak_count"].to_numpy(dtype=int) == 2).astype(int)
    rank_target = candidates["exact_candidate"].to_numpy(dtype=int)
    if len(np.unique(count_target)) != 2 or len(np.unique(rank_target)) != 2:
        raise ValueError("Training data must contain both count classes and at least one exact candidate")
    count_model = _logistic_pipeline(random_state)
    rank_model = _logistic_pipeline(random_state + 1)
    count_model.fit(counts[COUNT_FEATURES], count_target)
    rank_model.fit(candidates[RANK_FEATURES], rank_target)
    return StackedLeakReranker(count_model=count_model, rank_model=rank_model)


def evaluate_reranker(model: StackedLeakReranker, candidates: pd.DataFrame) -> pd.DataFrame:
    rows: list[dict[str, object]] = []
    for case_id, frame in candidates.groupby("case_id", sort=False):
        selected, probability_two = model.select(frame)
        rows.append(
            {
                "case_id": case_id,
                "seed": int(selected["seed"]),
                "noise_level": float(selected["noise_level"]),
                "true_leak_count": int(selected["true_leak_count"]),
                "predicted_leak_count": int(selected["candidate_count"]),
                "candidate_indices": str(selected["candidate_indices"]),
                "candidate_rates": str(selected["candidate_rates"]),
                "probability_two_leaks": probability_two,
                "exact_support_hit": int(selected["exact_candidate"]),
                "leak_count_correct": int(selected["candidate_count"] == selected["true_leak_count"]),
                "graph_distance_error": float(selected["candidate_graph_error"]),
            }
        )
    return pd.DataFrame(rows)


def calibrate_count_threshold(model: StackedLeakReranker, candidates: pd.DataFrame) -> pd.DataFrame:
    """Select the threshold on calibration cases only."""
    rows: list[dict[str, float]] = []
    for threshold in np.linspace(0.1, 0.9, 17):
        model.count_threshold = float(threshold)
        predictions = evaluate_reranker(model, candidates)
        exact = float(predictions["exact_support_hit"].mean())
        count_accuracy = float(predictions["leak_count_correct"].mean())
        graph = float(predictions["graph_distance_error"].mean())
        rows.append(
            {
                "threshold": float(threshold),
                "exact_support_rate": exact,
                "leak_count_accuracy": count_accuracy,
                "mean_graph_distance": graph,
                "calibration_score": exact + 0.15 * count_accuracy - 0.10 * graph,
            }
        )
    result = pd.DataFrame(rows).sort_values(
        ["calibration_score", "exact_support_rate", "leak_count_accuracy", "threshold"],
        ascending=[False, False, False, True],
    )
    model.count_threshold = float(result.iloc[0]["threshold"])
    return result.reset_index(drop=True)
