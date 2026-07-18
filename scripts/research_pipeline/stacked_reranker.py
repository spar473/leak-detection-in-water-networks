"""Learned combination of Ridge, linear, and nonlinear candidate evidence."""

from __future__ import annotations

from dataclasses import dataclass

import networkx as nx
import numpy as np
import pandas as pd
from scipy.optimize import nnls
from sklearn.discriminant_analysis import LinearDiscriminantAnalysis
from sklearn.ensemble import RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import StratifiedGroupKFold
from sklearn.neighbors import KNeighborsClassifier
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

COUNT_MODEL_NAMES = ("logistic", "shrinkage_lda", "knn", "random_forest")
COUNT_MODEL_SELECTION_PRIORITY = {"logistic": 0, "shrinkage_lda": 1, "knn": 2, "random_forest": 3}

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
    "best_pair_ridge_support_min",
    "best_pair_rate_ratio",
    "best_pair_rate_boundary_margin",
    "best_pair_signature_correlation",
    "best_pair_graph_distance",
    "single_residual_margin",
    "pair_residual_margin",
    "pair_selection_margin",
    "observation_rms",
    "assumed_sensor_sigma",
]


def _select_columns(frame: pd.DataFrame, columns: list[str]) -> pd.DataFrame:
    """Select model columns while keeping a concrete DataFrame type for checkers."""
    return pd.DataFrame(frame.loc[:, columns], copy=False)


def _safe_ratio(numerator: float, denominator: float) -> float:
    return float(numerator / max(abs(denominator), 1e-12))


def add_sensitivity_correlation_feature(candidates: pd.DataFrame, sensitivity: np.ndarray) -> pd.DataFrame:
    """Add absolute cosine similarity for each fitted node pair."""
    result = candidates.copy()
    matrix = np.asarray(sensitivity, dtype=float)
    correlations: list[float] = []
    for candidate in result["candidate_indices"]:
        nodes = tuple(int(value) for value in str(candidate).split(";") if value != "")
        if len(nodes) != 2:
            correlations.append(0.0)
            continue
        first = matrix[:, nodes[0]]
        second = matrix[:, nodes[1]]
        denominator = float(np.linalg.norm(first) * np.linalg.norm(second))
        correlation = 0.0 if denominator <= np.finfo(float).eps else abs(float(first @ second) / denominator)
        correlations.append(correlation)
    result["pair_sensitivity_correlation"] = correlations
    return result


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
    ridge_candidate_indices: list[int] | None = None,
) -> list[dict[str, object]]:
    """Convert every hydraulic candidate fit for one case into model features."""
    shortlist = tuple(map(int, nonlinear_result.shortlisted_nodes))
    ridge_values = np.abs(np.asarray(ridge, dtype=float))
    ridge_max = max(float(np.max(ridge_values[list(shortlist)])), np.finfo(float).eps)
    ordered = sorted(shortlist, key=lambda node: (-ridge_values[node], node))
    rank = {node: position + 1 for position, node in enumerate(ordered)}
    full_candidates = shortlist if ridge_candidate_indices is None else tuple(map(int, ridge_candidate_indices))
    full_order = sorted(full_candidates, key=lambda node: (-ridge_values[node], node))
    full_max = max(float(ridge_values[full_order[0]]), np.finfo(float).eps)
    full_support_by_rank = {
        position + 1: float(ridge_values[node] / full_max) for position, node in enumerate(full_order)
    }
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
        pair_sensitivity_correlation = 0.0
        if len(nodes) == 2:
            pair_distance = float(nx.shortest_path_length(network.graph, network.nodes[nodes[0]], network.nodes[nodes[1]]))
            first = weighted_A[:, nodes[0]]
            second = weighted_A[:, nodes[1]]
            denominator = float(np.linalg.norm(first) * np.linalg.norm(second))
            if denominator > np.finfo(float).eps:
                pair_sensitivity_correlation = abs(float(first @ second) / denominator)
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
                "pair_sensitivity_correlation": pair_sensitivity_correlation,
                "function_evaluations": int(fit.function_evaluations),
                "hydraulic_failures": int(fit.hydraulic_failures),
                "observation_rms": float(np.linalg.norm(observed) / np.sqrt(observed.size)),
                "assumed_sensor_sigma": float(np.mean(sigma)),
                "ridge_rank_9_support_case": full_support_by_rank.get(9, 0.0),
                "ridge_rank_10_support_case": full_support_by_rank.get(10, 0.0),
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
        second_single = singles.iloc[min(1, len(singles) - 1)]
        second_pair = pairs.iloc[min(1, len(pairs) - 1)]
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
                "best_pair_ridge_support_min": float(pair["ridge_support_min"]),
                "best_pair_rate_ratio": _safe_ratio(float(pair["rate_min"]), float(pair["rate_max"])),
                "best_pair_rate_boundary_margin": float(pair["rate_boundary_margin"]),
                "best_pair_signature_correlation": float(pair.get("pair_sensitivity_correlation", 0.0)),
                "best_pair_graph_distance": float(pair["pair_graph_distance"]),
                "single_residual_margin": float(
                    second_single["nonlinear_residual"] - single["nonlinear_residual"]
                ),
                "pair_residual_margin": float(second_pair["nonlinear_residual"] - pair["nonlinear_residual"]),
                "pair_selection_margin": float(second_pair["selection_score"] - pair["selection_score"]),
                "observation_rms": float(single["observation_rms"]),
                "assumed_sensor_sigma": float(single["assumed_sensor_sigma"]),
            }
        )
    return pd.DataFrame(rows)


def _classifier_pipeline(model_name: str, random_state: int) -> Pipeline:
    if model_name == "logistic":
        classifier = LogisticRegression(
            C=1.0,
            class_weight="balanced",
            max_iter=2_000,
            random_state=random_state,
            solver="liblinear",
        )
    elif model_name == "shrinkage_lda":
        classifier = LinearDiscriminantAnalysis(solver="lsqr", shrinkage="auto")
    elif model_name == "knn":
        classifier = KNeighborsClassifier(n_neighbors=7, weights="distance")
    elif model_name == "random_forest":
        classifier = RandomForestClassifier(
            n_estimators=100,
            min_samples_leaf=2,
            class_weight="balanced_subsample",
            max_features="sqrt",
            n_jobs=1,
            random_state=random_state,
        )
    else:
        raise ValueError(f"Unknown classifier {model_name!r}; choose one of {COUNT_MODEL_NAMES}")
    return Pipeline([("scale", StandardScaler()), ("model", classifier)])


@dataclass
class AveragedProbabilityClassifier:
    """Average probabilities from models trained on seed-disjoint folds."""

    estimators: list[Pipeline]

    def predict_proba(self, features: pd.DataFrame) -> np.ndarray:
        if not self.estimators:
            raise ValueError("At least one fitted estimator is required")
        probabilities = np.stack([estimator.predict_proba(features) for estimator in self.estimators])
        return np.mean(probabilities, axis=0)


ProbabilityClassifier = Pipeline | AveragedProbabilityClassifier


@dataclass
class StackedLeakReranker:
    count_model: ProbabilityClassifier
    rank_model: ProbabilityClassifier
    count_threshold: float = 0.5
    count_model_name: str = "logistic"

    def select(self, case_candidates: pd.DataFrame) -> tuple[pd.Series, float]:
        count_frame = count_feature_frame(case_candidates)
        if len(count_frame) != 1:
            raise ValueError("case_candidates must describe one case with single and pair fits")
        probability_two = float(self.count_model.predict_proba(_select_columns(count_frame, COUNT_FEATURES))[:, 1][0])
        predicted_count = 2 if probability_two >= self.count_threshold else 1
        options = case_candidates.loc[case_candidates["candidate_count"] == predicted_count, :].copy()
        if options.empty:
            raise ValueError("No candidate fits exist for predicted leak count")
        options["stack_probability"] = self.rank_model.predict_proba(_select_columns(options, RANK_FEATURES))[:, 1]
        selected = options.sort_values(
            ["stack_probability", "nonlinear_residual", "candidate_indices"],
            ascending=[False, True, True],
        ).iloc[0]
        return selected, probability_two


def fit_stacked_reranker(
    candidates: pd.DataFrame,
    *,
    count_model_name: str = "logistic",
    random_state: int = 42,
) -> StackedLeakReranker:
    counts = count_feature_frame(candidates)
    count_target = (counts["true_leak_count"].to_numpy(dtype=int) == 2).astype(int)
    rank_target = candidates["exact_candidate"].to_numpy(dtype=int)
    if len(np.unique(count_target)) != 2 or len(np.unique(rank_target)) != 2:
        raise ValueError("Training data must contain both count classes and at least one exact candidate")
    count_model = _classifier_pipeline(count_model_name, random_state)
    rank_model = _classifier_pipeline("logistic", random_state + 1)
    count_model.fit(_select_columns(counts, COUNT_FEATURES), count_target)
    rank_model.fit(_select_columns(candidates, RANK_FEATURES), rank_target)
    return StackedLeakReranker(
        count_model=count_model,
        rank_model=rank_model,
        count_model_name=count_model_name,
    )


def _fit_grouped_classifier(
    *,
    features: pd.DataFrame,
    target: np.ndarray,
    groups: np.ndarray,
    sample_metadata: pd.DataFrame,
    stage: str,
    model_name: str,
    n_splits: int,
    random_state: int,
) -> tuple[AveragedProbabilityClassifier, pd.DataFrame]:
    unique_groups = np.unique(groups)
    if n_splits < 2:
        raise ValueError("cross-fit folds must be at least 2")
    if n_splits > len(unique_groups):
        raise ValueError(f"cross-fit folds ({n_splits}) exceed the {len(unique_groups)} unique training seeds")

    splitter = StratifiedGroupKFold(n_splits=n_splits, shuffle=True, random_state=random_state)
    estimators: list[Pipeline] = []
    out_of_fold = sample_metadata.reset_index(drop=True).copy()
    out_of_fold.insert(0, "stage", stage)
    out_of_fold["fold"] = -1
    out_of_fold["target"] = target
    out_of_fold["probability"] = np.nan

    for fold, (train_indices, validation_indices) in enumerate(splitter.split(features, target, groups)):
        train_groups = set(groups[train_indices])
        validation_groups = set(groups[validation_indices])
        if train_groups.intersection(validation_groups):
            raise RuntimeError("A simulation seed was assigned to both sides of a cross-fit fold")
        if len(np.unique(target[train_indices])) != 2:
            raise ValueError(
                f"{stage} fold {fold} training data has only one class; add more class-balanced training seeds"
            )
        estimator = _classifier_pipeline(model_name, random_state + fold)
        estimator.fit(features.iloc[train_indices], target[train_indices])
        probabilities = estimator.predict_proba(features.iloc[validation_indices])[:, 1]
        out_of_fold.loc[validation_indices, "fold"] = fold
        out_of_fold.loc[validation_indices, "probability"] = probabilities
        estimators.append(estimator)

    folds = out_of_fold["fold"].to_numpy(dtype=int)
    probabilities = out_of_fold["probability"].to_numpy(dtype=float)
    if np.any(folds < 0) or np.any(~np.isfinite(probabilities)):
        raise RuntimeError(f"{stage} cross-fitting did not produce one prediction for every training row")
    return AveragedProbabilityClassifier(estimators), out_of_fold


def fit_cross_fitted_stacked_reranker(
    candidates: pd.DataFrame,
    *,
    count_model_name: str = "logistic",
    n_splits: int = 3,
    random_state: int = 42,
) -> tuple[StackedLeakReranker, pd.DataFrame]:
    """Fit seed-grouped fold ensembles and return auditable out-of-fold predictions."""
    counts = count_feature_frame(candidates)
    if len(counts) != candidates["case_id"].nunique():
        raise ValueError("Every training case must contain at least one converged single and pair candidate")

    count_target = (counts["true_leak_count"].to_numpy(dtype=int) == 2).astype(int)
    rank_target = candidates["exact_candidate"].to_numpy(dtype=int)
    if len(np.unique(count_target)) != 2 or len(np.unique(rank_target)) != 2:
        raise ValueError("Training data must contain both count classes and at least one exact candidate")

    count_model, count_oof = _fit_grouped_classifier(
        features=_select_columns(counts, COUNT_FEATURES),
        target=count_target,
        groups=counts["seed"].to_numpy(dtype=int),
        sample_metadata=_select_columns(counts, ["case_id", "seed"]),
        stage="count",
        model_name=count_model_name,
        n_splits=n_splits,
        random_state=random_state,
    )
    rank_model, rank_oof = _fit_grouped_classifier(
        features=_select_columns(candidates, RANK_FEATURES),
        target=rank_target,
        groups=candidates["seed"].to_numpy(dtype=int),
        sample_metadata=_select_columns(candidates, ["case_id", "seed", "candidate_indices"]),
        stage="rank",
        model_name="logistic",
        n_splits=n_splits,
        random_state=random_state + n_splits,
    )
    model = StackedLeakReranker(
        count_model=count_model,
        rank_model=rank_model,
        count_model_name=count_model_name,
    )
    return model, pd.concat([count_oof, rank_oof], ignore_index=True, sort=False)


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
    """Select the threshold on calibration cases, prioritising two-leak recall."""
    model.count_threshold = 2.0
    single_predictions = evaluate_reranker(model, candidates).sort_values("case_id").reset_index(drop=True)
    model.count_threshold = -1.0
    pair_predictions = evaluate_reranker(model, candidates).sort_values("case_id").reset_index(drop=True)
    if not single_predictions["case_id"].equals(pair_predictions["case_id"]):
        raise RuntimeError("Single and pair calibration predictions do not describe the same cases")

    probability_two = single_predictions["probability_two_leaks"].to_numpy(dtype=float)
    true_count = single_predictions["true_leak_count"].to_numpy(dtype=int)
    rows: list[dict[str, float]] = []
    for threshold in np.linspace(0.1, 0.9, 17):
        predict_two = probability_two >= threshold

        def choose(column: str) -> np.ndarray:
            return np.where(
                predict_two,
                pair_predictions[column].to_numpy(dtype=float),
                single_predictions[column].to_numpy(dtype=float),
            )

        exact_values = choose("exact_support_hit")
        count_values = choose("leak_count_correct")
        graph_values = choose("graph_distance_error")
        exact = float(np.mean(exact_values))
        count_accuracy = float(np.mean(count_values))
        graph = float(np.mean(graph_values))
        one_leak_recall = float(np.mean(count_values[true_count == 1]))
        two_leak_recall = float(np.mean(count_values[true_count == 2]))
        rows.append(
            {
                "threshold": float(threshold),
                "exact_support_rate": exact,
                "leak_count_accuracy": count_accuracy,
                "one_leak_recall": one_leak_recall,
                "two_leak_recall": two_leak_recall,
                "mean_graph_distance": graph,
                "calibration_score": exact + 0.10 * one_leak_recall + 0.25 * two_leak_recall - 0.10 * graph,
            }
        )
    result = pd.DataFrame(rows).sort_values(
        ["calibration_score", "exact_support_rate", "two_leak_recall", "one_leak_recall", "threshold"],
        ascending=[False, False, False, False, True],
    )
    model.count_threshold = float(result.iloc[0]["threshold"])
    return result.reset_index(drop=True)
