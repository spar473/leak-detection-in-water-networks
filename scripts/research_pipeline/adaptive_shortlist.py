"""Adaptive Ridge shortlist expansion using development-only evidence."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

from research_pipeline.shortlist_recall import shortlist_recall_trials
from research_pipeline.stacked_reranker import (
    COUNT_FEATURES,
    StackedLeakReranker,
    count_feature_frame,
    evaluate_reranker,
)

ADAPTIVE_EXTRA_FEATURES = [
    "candidate_fit_fraction",
    "single_fit_fraction",
    "pair_fit_fraction",
    "ridge_tail_support",
    "ridge_tail_gap",
    "best_single_ridge_rank",
    "best_pair_ridge_rank_max",
    "best_single_boundary_margin",
    "best_pair_boundary_margin",
    "ridge_rank_9_support",
    "ridge_rank_10_support",
    "ridge_boundary_gap_8_9",
    "ridge_boundary_ratio_9_8",
    "excluded_ridge_support_mass",
]
ADAPTIVE_FEATURES = [*COUNT_FEATURES, *ADAPTIVE_EXTRA_FEATURES]


def filter_candidates_by_k(candidates: pd.DataFrame, k: int) -> pd.DataFrame:
    """Return converged candidate fits whose member nodes all rank at most ``k``."""
    if k < 2:
        raise ValueError("k must be at least 2 so single and pair fits can coexist")
    if "ridge_rank_max" not in candidates.columns:
        raise ValueError("Candidate features are missing ridge_rank_max")
    return candidates.loc[candidates["ridge_rank_max"].to_numpy(dtype=float) <= k, :].copy()


def adaptive_feature_frame(candidates: pd.DataFrame, *, k: int = 8) -> pd.DataFrame:
    """Build one expansion-decision feature row per case from information available at ``k``."""
    eligible = filter_candidates_by_k(candidates, k)
    counts = count_feature_frame(eligible).set_index("case_id", drop=False)
    rows: list[dict[str, object]] = []
    expected_pairs = k * (k - 1) / 2

    eligible_groups = {case_id: frame for case_id, frame in eligible.groupby("case_id", sort=False)}
    for case_id, full_frame in candidates.groupby("case_id", sort=False):
        frame = eligible_groups.get(case_id, pd.DataFrame())
        if frame.empty:
            continue
        if case_id not in counts.index:
            continue
        count_row = counts.loc[case_id]
        if isinstance(count_row, pd.DataFrame):
            raise ValueError(f"Duplicate count feature rows for case {case_id}")
        singles = frame.loc[frame["candidate_count"] == 1, :].sort_values("ridge_rank_max")
        pairs = frame.loc[frame["candidate_count"] == 2, :]
        all_singles = full_frame.loc[full_frame["candidate_count"] == 1, :].sort_values("ridge_rank_max")
        if singles.empty or pairs.empty:
            continue

        tail_supports = singles["ridge_support_mean"].to_numpy(dtype=float)
        tail_support = float(tail_supports[-1])
        penultimate_support = float(tail_supports[-2]) if len(tail_supports) > 1 else tail_support
        best_single = singles.sort_values("nonlinear_residual").iloc[0]
        best_pair = pairs.sort_values("nonlinear_residual").iloc[0]
        support_by_rank = {
            int(row.ridge_rank_max): float(row.ridge_support_mean)
            for row in all_singles.itertuples(index=False)
        }
        rank_k_support = support_by_rank.get(k, tail_support)
        rank_9_support = float(
            full_frame.iloc[0].get("ridge_rank_9_support_case", support_by_rank.get(k + 1, 0.0))
        )
        rank_10_support = float(
            full_frame.iloc[0].get("ridge_rank_10_support_case", support_by_rank.get(k + 2, 0.0))
        )
        row: dict[str, object] = {
            "case_id": case_id,
            "seed": int(frame.iloc[0]["seed"]),
            "candidate_fit_fraction": float(len(frame) / (k + expected_pairs)),
            "single_fit_fraction": float(len(singles) / k),
            "pair_fit_fraction": float(len(pairs) / expected_pairs),
            "ridge_tail_support": tail_support,
            "ridge_tail_gap": penultimate_support - tail_support,
            "best_single_ridge_rank": float(best_single["ridge_rank_max"]),
            "best_pair_ridge_rank_max": float(best_pair["ridge_rank_max"]),
            "best_single_boundary_margin": float(best_single["rate_boundary_margin"]),
            "best_pair_boundary_margin": float(best_pair["rate_boundary_margin"]),
            "ridge_rank_9_support": rank_9_support,
            "ridge_rank_10_support": rank_10_support,
            "ridge_boundary_gap_8_9": rank_k_support - rank_9_support,
            "ridge_boundary_ratio_9_8": float(rank_9_support / max(rank_k_support, 1e-12)),
            "excluded_ridge_support_mass": rank_9_support + rank_10_support,
        }
        row.update({feature: float(count_row[feature]) for feature in COUNT_FEATURES})
        rows.append(row)

    result = pd.DataFrame(rows)
    expected_cases = candidates["case_id"].nunique()
    if len(result) != expected_cases:
        raise ValueError(
            f"Adaptive features require converged single and pair fits for every case; "
            f"built {len(result)} of {expected_cases} rows"
        )
    return result


def shortlist_miss_labels(candidates: pd.DataFrame, *, k: int = 8) -> pd.DataFrame:
    """Return one row per case, with one indicating that the truth is absent at ``k``."""
    trials = shortlist_recall_trials(candidates, [k]).copy()
    trials["shortlist_miss"] = 1 - trials["all_true_shortlisted"].to_numpy(dtype=int)
    return trials.loc[:, ["case_id", "seed", "shortlist_miss"]]


def fit_expansion_model(
    candidates: pd.DataFrame,
    *,
    base_k: int = 8,
    random_state: int = 42,
) -> Pipeline:
    """Fit a transparent classifier for whether the base shortlist misses the truth."""
    features = adaptive_feature_frame(candidates, k=base_k)
    labels = shortlist_miss_labels(candidates, k=base_k)
    training = features.merge(labels, on=["case_id", "seed"], validate="one_to_one")
    target = training["shortlist_miss"].to_numpy(dtype=int)
    if len(np.unique(target)) != 2:
        raise ValueError("Expansion training data must contain both shortlist hits and misses")
    model = Pipeline(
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
    model.fit(training.loc[:, ADAPTIVE_FEATURES], target)
    return model


@dataclass
class AdaptiveShortlistPolicy:
    """Use the base reranker unless the learned expansion score crosses a threshold."""

    base_model: StackedLeakReranker
    expanded_model: StackedLeakReranker
    expansion_model: Pipeline
    base_k: int = 8
    expanded_k: int = 10
    expansion_threshold: float = 0.5
    review_threshold: float = 0.75


def evaluate_adaptive_policy(policy: AdaptiveShortlistPolicy, candidates: pd.DataFrame) -> pd.DataFrame:
    """Simulate adaptive inference from reusable maximum-k candidate fits."""
    if policy.base_k >= policy.expanded_k:
        raise ValueError("base_k must be smaller than expanded_k")
    base_candidates = filter_candidates_by_k(candidates, policy.base_k)
    expanded_candidates = filter_candidates_by_k(candidates, policy.expanded_k)
    base_predictions = evaluate_reranker(policy.base_model, base_candidates).set_index("case_id")
    expanded_predictions = evaluate_reranker(policy.expanded_model, expanded_candidates).set_index("case_id")
    features = adaptive_feature_frame(candidates, k=policy.base_k)
    expansion_probability = policy.expansion_model.predict_proba(features.loc[:, ADAPTIVE_FEATURES])[:, 1]
    decisions = features.loc[:, ["case_id", "seed"]].copy()
    decisions["expansion_probability"] = expansion_probability
    decisions["expanded"] = expansion_probability >= policy.expansion_threshold
    decisions["requires_review"] = expansion_probability >= policy.review_threshold

    recall = shortlist_recall_trials(candidates, [policy.base_k, policy.expanded_k]).pivot(
        index="case_id", columns="k", values=["all_true_shortlisted", "candidate_fits"]
    )
    rows: list[dict[str, object]] = []
    for decision in decisions.itertuples(index=False):
        case_id = str(decision.case_id)
        expanded = bool(decision.expanded)
        requires_review = bool(decision.requires_review)
        operating_k = policy.expanded_k if expanded else policy.base_k
        prediction = expanded_predictions.loc[case_id] if expanded else base_predictions.loc[case_id]
        row = prediction.to_dict()
        row.update(
            {
                "case_id": case_id,
                "expansion_probability": float(decision.expansion_probability),
                "expanded": int(expanded),
                "uncertainty_state": (
                    "highly_uncertain" if requires_review else ("uncertain" if expanded else "confident")
                ),
                "requires_review": int(requires_review),
                "operating_k": operating_k,
                "all_true_shortlisted": int(recall.loc[case_id, ("all_true_shortlisted", operating_k)]),
                "candidate_fits": int(recall.loc[case_id, ("candidate_fits", operating_k)]),
            }
        )
        rows.append(row)
    return pd.DataFrame(rows)


def adaptive_metric_summary(predictions: pd.DataFrame) -> dict[str, float | int]:
    one = predictions.loc[predictions["true_leak_count"] == 1, "leak_count_correct"]
    two = predictions.loc[predictions["true_leak_count"] == 2, "leak_count_correct"]
    return {
        "cases": len(predictions),
        "shortlist_recall": float(predictions["all_true_shortlisted"].mean()),
        "expansion_rate": float(predictions["expanded"].mean()),
        "review_rate": float(predictions["requires_review"].mean()) if "requires_review" in predictions else 0.0,
        "mean_candidate_fits": float(predictions["candidate_fits"].mean()),
        "exact_support_rate": float(predictions["exact_support_hit"].mean()),
        "leak_count_accuracy": float(predictions["leak_count_correct"].mean()),
        "one_leak_recall": float(one.mean()),
        "two_leak_recall": float(two.mean()),
        "mean_graph_distance": float(predictions["graph_distance_error"].mean()),
    }


def calibrate_expansion_threshold(
    policy: AdaptiveShortlistPolicy,
    candidates: pd.DataFrame,
    *,
    recall_target: float = 0.95,
    confidence_level: float = 0.95,
    bootstrap_resamples: int = 2_000,
    random_state: int = 42,
) -> pd.DataFrame:
    """Choose the least expensive policy whose seed-bootstrap recall bound meets target."""
    if not 0.0 < recall_target <= 1.0:
        raise ValueError("recall_target must be in (0, 1]")
    if not 0.0 < confidence_level < 1.0 or bootstrap_resamples < 100:
        raise ValueError("confidence_level must be in (0, 1) and bootstrap_resamples at least 100")
    policy.expansion_threshold = 2.0
    base = evaluate_adaptive_policy(policy, candidates).sort_values("case_id").reset_index(drop=True)
    policy.expansion_threshold = -1.0
    expanded = evaluate_adaptive_policy(policy, candidates).sort_values("case_id").reset_index(drop=True)
    if not base["case_id"].equals(expanded["case_id"]):
        raise RuntimeError("Base and expanded predictions do not describe the same cases")

    probability = base["expansion_probability"].to_numpy(dtype=float)
    true_count = base["true_leak_count"].to_numpy(dtype=int)
    seeds = base["seed"].to_numpy(dtype=int)
    unique_seeds = np.unique(seeds)
    rng = np.random.default_rng(random_state)
    bootstrap_indices = rng.integers(0, len(unique_seeds), size=(bootstrap_resamples, len(unique_seeds)))
    rows: list[dict[str, float | int]] = []
    for threshold in np.linspace(0.0, 1.0, 101):
        use_expanded = probability >= threshold

        def choose(column: str, dtype: type = float) -> np.ndarray:
            return np.where(
                use_expanded,
                expanded[column].to_numpy(dtype=dtype),
                base[column].to_numpy(dtype=dtype),
            )

        exact = choose("exact_support_hit")
        count_correct = choose("leak_count_correct")
        graph = choose("graph_distance_error")
        shortlist = choose("all_true_shortlisted")
        fits = choose("candidate_fits")
        seed_recall = np.asarray([np.mean(shortlist[seeds == seed]) for seed in unique_seeds], dtype=float)
        bootstrap_recall = np.mean(seed_recall[bootstrap_indices], axis=1)
        alpha = (1.0 - confidence_level) / 2.0
        rows.append(
            {
                "threshold": float(threshold),
                "cases": len(base),
                "shortlist_recall": float(np.mean(shortlist)),
                "shortlist_recall_ci_low": float(np.quantile(bootstrap_recall, alpha)),
                "shortlist_recall_ci_high": float(np.quantile(bootstrap_recall, 1.0 - alpha)),
                "expansion_rate": float(np.mean(use_expanded)),
                "mean_candidate_fits": float(np.mean(fits)),
                "exact_support_rate": float(np.mean(exact)),
                "leak_count_accuracy": float(np.mean(count_correct)),
                "one_leak_recall": float(np.mean(count_correct[true_count == 1])),
                "two_leak_recall": float(np.mean(count_correct[true_count == 2])),
                "mean_graph_distance": float(np.mean(graph)),
            }
        )

    curve = pd.DataFrame(rows)
    qualifying = curve.loc[curve["shortlist_recall_ci_low"] >= recall_target, :]
    if qualifying.empty:
        selected = curve.sort_values(
            ["shortlist_recall", "mean_candidate_fits", "exact_support_rate"],
            ascending=[False, True, False],
        ).iloc[0]
    else:
        selected = qualifying.sort_values(
            ["mean_candidate_fits", "exact_support_rate", "mean_graph_distance", "threshold"],
            ascending=[True, False, True, False],
        ).iloc[0]
    policy.expansion_threshold = float(selected["threshold"])
    curve["selected"] = np.isclose(curve["threshold"], policy.expansion_threshold)
    return curve.sort_values("threshold").reset_index(drop=True)
