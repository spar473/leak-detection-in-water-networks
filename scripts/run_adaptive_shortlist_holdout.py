"""Evaluate a frozen adaptive shortlist policy on a new maximum-k holdout."""

from __future__ import annotations

import argparse
import json
import time
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from research_pipeline.adaptive_shortlist import (
    AdaptiveShortlistPolicy,
    adaptive_metric_summary,
    evaluate_adaptive_policy,
)
from research_pipeline.benchmark import mean_confidence_interval
from research_pipeline.stacked_reranker import add_sensitivity_correlation_feature
from run_adaptive_shortlist_benchmark import fixed_policy_predictions
from run_stacked_reranker_benchmark import load_inference_sensitivity, paired_comparison

DEFAULT_ROOT = Path("results/current/titahi_bay_gloaming_hill_n45_sensors12")
DEFAULT_DEVELOPMENT = DEFAULT_ROOT / "stacked_reranker_expanded_fresh_holdout/adaptive_shortlist_development_v2"
DEFAULT_HOLDOUT = DEFAULT_ROOT / "adaptive_shortlist_confirmation_170xx"
DEFAULT_NETWORK = "data/current/titahi_bay_gloaming_hill_n45_sensors12/network.json"


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--policy", type=Path, default=DEFAULT_DEVELOPMENT / "adaptive_shortlist_policy.joblib")
    parser.add_argument("--network", default=DEFAULT_NETWORK)
    parser.add_argument("--test-features", type=Path, default=DEFAULT_HOLDOUT / "test_candidate_features.csv")
    parser.add_argument(
        "--bic-trials",
        type=Path,
        default=DEFAULT_HOLDOUT / "bic_test/nonlinear_refinement_trials.csv",
    )
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_HOLDOUT / "adaptive_policy_evaluation")
    parser.add_argument("--bootstrap-resamples", type=int, default=1_000)
    return parser.parse_args()


def paired_policy_comparison(
    adaptive: pd.DataFrame,
    fixed_expanded: pd.DataFrame,
    bootstrap_resamples: int,
) -> dict[str, object]:
    paired = adaptive.merge(
        fixed_expanded,
        on=["case_id", "seed"],
        suffixes=("_adaptive", "_fixed"),
        validate="one_to_one",
    )
    clusters = paired["seed"].to_numpy(dtype=int)

    def interval(values: np.ndarray, seed: int) -> dict[str, float]:
        mean, low, high = mean_confidence_interval(
            values,
            clusters=clusters,
            n_resamples=bootstrap_resamples,
            seed=seed,
        )
        return {"mean": mean, "ci95_low": low, "ci95_high": high}

    return {
        "cases": len(paired),
        "exact_support_difference": interval(
            paired["exact_support_hit_adaptive"].to_numpy(dtype=float)
            - paired["exact_support_hit_fixed"].to_numpy(dtype=float),
            16_101,
        ),
        "leak_count_accuracy_difference": interval(
            paired["leak_count_correct_adaptive"].to_numpy(dtype=float)
            - paired["leak_count_correct_fixed"].to_numpy(dtype=float),
            16_102,
        ),
        "graph_error_reduction": interval(
            paired["graph_distance_error_fixed"].to_numpy(dtype=float)
            - paired["graph_distance_error_adaptive"].to_numpy(dtype=float),
            16_103,
        ),
        "candidate_fit_reduction": interval(
            paired["candidate_fits_fixed"].to_numpy(dtype=float)
            - paired["candidate_fits_adaptive"].to_numpy(dtype=float),
            16_104,
        ),
    }


def main() -> None:
    args = parse_args()
    policy = joblib.load(args.policy)
    if not isinstance(policy, AdaptiveShortlistPolicy):
        raise TypeError("--policy does not contain an AdaptiveShortlistPolicy")
    candidates = pd.read_csv(args.test_features)
    sensitivity = load_inference_sensitivity(args.network, Path.cwd() / args.output_dir / "cache")
    candidates = add_sensitivity_correlation_feature(candidates, sensitivity)
    seeds = set(candidates["seed"].to_numpy(dtype=int))
    development_or_inspected = {
        *range(10_001, 10_009),
        *range(11_001, 11_007),
        *range(15_001, 15_011),
        *range(16_001, 16_011),
    }
    if seeds.intersection(development_or_inspected):
        raise ValueError("Holdout includes a training, calibration, or previously inspected seed")

    start = time.perf_counter()
    predictions = evaluate_adaptive_policy(policy, candidates)
    reranking_runtime = time.perf_counter() - start
    fixed_base_predictions = fixed_policy_predictions(
        policy.base_model,
        candidates,
        policy.base_k,
        expanded=False,
    )
    fixed_expanded_predictions = fixed_policy_predictions(
        policy.expanded_model,
        candidates,
        policy.expanded_k,
        expanded=True,
    )
    condition_summary = pd.DataFrame(
        predictions.groupby(["noise_level", "true_leak_count"], as_index=False).agg(
            cases=("case_id", "size"),
            expansion_rate=("expanded", "mean"),
            review_rate=("requires_review", "mean"),
            shortlist_recall=("all_true_shortlisted", "mean"),
            mean_candidate_fits=("candidate_fits", "mean"),
            exact_support_rate=("exact_support_hit", "mean"),
            leak_count_accuracy=("leak_count_correct", "mean"),
            mean_graph_distance=("graph_distance_error", "mean"),
        )
    ).sort_values(["noise_level", "true_leak_count"])
    bic_trials = pd.read_csv(args.bic_trials)
    summary = {
        "status": "fresh_holdout_confirmation",
        "policy_selection_data": "10001-10008 train and 11001-11006 calibration seeds only",
        "holdout_seeds": sorted(map(int, seeds)),
        "base_k": policy.base_k,
        "expanded_k": policy.expanded_k,
        "expansion_threshold": policy.expansion_threshold,
        "review_threshold": policy.review_threshold,
        "shortlist_recall_target": 0.95,
        "shortlist_recall_target_met": bool(predictions["all_true_shortlisted"].mean() >= 0.95),
        "adaptive_test": adaptive_metric_summary(predictions),
        "fixed_base_test": adaptive_metric_summary(fixed_base_predictions),
        "fixed_expanded_test": adaptive_metric_summary(fixed_expanded_predictions),
        "paired_adaptive_minus_fixed_expanded": paired_policy_comparison(
            predictions,
            fixed_expanded_predictions,
            args.bootstrap_resamples,
        ),
        "paired_adaptive_minus_bic": paired_comparison(
            predictions,
            bic_trials,
            args.bootstrap_resamples,
        ),
        "adaptive_reranking_runtime_s": reranking_runtime,
        "adaptive_reranking_mean_runtime_s": reranking_runtime / max(len(predictions), 1),
        "candidate_fit_cost_note": (
            "Candidate-fit counts simulate staged inference. The confirmation generator fits k=10 for every case "
            "so that missed expansions remain auditable. True incremental fitting is implemented separately in "
            "research_pipeline.staged_reranker but has not yet received a full runtime benchmark."
        ),
    }
    output_dir = Path.cwd() / args.output_dir
    output_dir.mkdir(parents=True, exist_ok=True)
    predictions.to_csv(output_dir / "adaptive_test_predictions.csv", index=False)
    fixed_base_predictions.to_csv(output_dir / "fixed_base_test_predictions.csv", index=False)
    fixed_expanded_predictions.to_csv(output_dir / "fixed_expanded_test_predictions.csv", index=False)
    condition_summary.to_csv(output_dir / "adaptive_condition_summary.csv", index=False)
    summary_json = json.dumps(summary, indent=2)
    (output_dir / "adaptive_holdout_summary.json").write_text(summary_json, encoding="utf-8")
    print(summary_json)


if __name__ == "__main__":
    main()
