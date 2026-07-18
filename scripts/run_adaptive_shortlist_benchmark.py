"""Select an adaptive k=8 to k=10 shortlist policy on development seeds only."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import joblib
import pandas as pd
from research_pipeline.adaptive_shortlist import (
    AdaptiveShortlistPolicy,
    adaptive_metric_summary,
    calibrate_expansion_threshold,
    evaluate_adaptive_policy,
    filter_candidates_by_k,
    fit_expansion_model,
)
from research_pipeline.shortlist_recall import shortlist_recall_trials
from research_pipeline.stacked_reranker import (
    COUNT_MODEL_NAMES,
    COUNT_MODEL_SELECTION_PRIORITY,
    StackedLeakReranker,
    add_sensitivity_correlation_feature,
    calibrate_count_threshold,
    evaluate_reranker,
    fit_cross_fitted_stacked_reranker,
)
from run_stacked_reranker_benchmark import load_inference_sensitivity

DEFAULT_BASE = Path("results/current/titahi_bay_gloaming_hill_n45_sensors12/stacked_reranker_expanded_fresh_holdout")
DEFAULT_NETWORK = "data/current/titahi_bay_gloaming_hill_n45_sensors12/network.json"
DEFAULT_OUTPUT = DEFAULT_BASE / "adaptive_shortlist_development_v2"


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--train-features", type=Path, default=DEFAULT_BASE / "train_candidate_features.csv")
    parser.add_argument("--network", default=DEFAULT_NETWORK)
    parser.add_argument(
        "--calibration-features",
        type=Path,
        default=DEFAULT_BASE / "calibration_candidate_features.csv",
    )
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--base-k", type=int, default=8)
    parser.add_argument("--expanded-k", type=int, default=10)
    parser.add_argument("--recall-target", type=float, default=0.95)
    parser.add_argument("--cross-fit-folds", type=int, default=4)
    parser.add_argument("--model-seed", type=int, default=20260718)
    return parser.parse_args()


def select_count_model(
    train: pd.DataFrame,
    calibration: pd.DataFrame,
    *,
    shortlist_k: int,
    cross_fit_folds: int,
    random_state: int,
) -> tuple[StackedLeakReranker, pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    models: dict[str, StackedLeakReranker] = {}
    curves: list[pd.DataFrame] = []
    out_of_fold: list[pd.DataFrame] = []
    rows: list[dict[str, object]] = []
    for offset, model_name in enumerate(COUNT_MODEL_NAMES):
        model, model_oof = fit_cross_fitted_stacked_reranker(
            train,
            count_model_name=model_name,
            n_splits=cross_fit_folds,
            random_state=random_state + 100 * offset,
        )
        curve = calibrate_count_threshold(model, calibration)
        best = curve.iloc[0]
        rows.append(
            {
                "shortlist_k": shortlist_k,
                "count_model": model_name,
                "selected_threshold": model.count_threshold,
                "calibration_score": float(best["calibration_score"]),
                "exact_support_rate": float(best["exact_support_rate"]),
                "leak_count_accuracy": float(best["leak_count_accuracy"]),
                "one_leak_recall": float(best["one_leak_recall"]),
                "two_leak_recall": float(best["two_leak_recall"]),
                "mean_graph_distance": float(best["mean_graph_distance"]),
                "selection_priority": COUNT_MODEL_SELECTION_PRIORITY[model_name],
            }
        )
        curve.insert(0, "count_model", model_name)
        curve.insert(0, "shortlist_k", shortlist_k)
        model_oof.insert(0, "count_model", model_name)
        model_oof.insert(0, "shortlist_k", shortlist_k)
        curves.append(curve)
        out_of_fold.append(model_oof)
        models[model_name] = model

    comparison = pd.DataFrame(rows).sort_values(
        ["calibration_score", "exact_support_rate", "selection_priority"],
        ascending=[False, False, True],
    )
    selected_name = str(comparison.iloc[0]["count_model"])
    comparison["selected"] = comparison["count_model"] == selected_name
    return (
        models[selected_name],
        comparison,
        pd.concat(curves, ignore_index=True),
        pd.concat(out_of_fold, ignore_index=True),
    )


def fixed_policy_predictions(
    model,
    candidates: pd.DataFrame,
    k: int,
    *,
    expanded: bool,
) -> pd.DataFrame:
    eligible = filter_candidates_by_k(candidates, k)
    predictions = evaluate_reranker(model, eligible)
    shortlist = shortlist_recall_trials(candidates, [k]).loc[
        :, ["case_id", "all_true_shortlisted", "candidate_fits"]
    ]
    predictions = predictions.merge(
        shortlist,
        on="case_id",
        validate="one_to_one",
    )
    predictions["expanded"] = int(expanded)
    return predictions


def fixed_policy_summary(
    model,
    candidates: pd.DataFrame,
    k: int,
    *,
    expanded: bool,
) -> dict[str, float | int]:
    return adaptive_metric_summary(
        fixed_policy_predictions(model, candidates, k, expanded=expanded)
    )


def main() -> None:
    args = parse_args()
    if args.base_k >= args.expanded_k:
        raise ValueError("--base-k must be smaller than --expanded-k")
    train = pd.read_csv(args.train_features)
    calibration = pd.read_csv(args.calibration_features)
    sensitivity = load_inference_sensitivity(args.network, Path.cwd() / args.output_dir / "cache")
    train = add_sensitivity_correlation_feature(train, sensitivity)
    calibration = add_sensitivity_correlation_feature(calibration, sensitivity)
    train_seeds = set(train["seed"].to_numpy(dtype=int))
    calibration_seeds = set(calibration["seed"].to_numpy(dtype=int))
    if train_seeds.intersection(calibration_seeds):
        raise ValueError("Training and calibration seeds must be disjoint")

    base_train = filter_candidates_by_k(train, args.base_k)
    expanded_train = filter_candidates_by_k(train, args.expanded_k)
    base_calibration = filter_candidates_by_k(calibration, args.base_k)
    expanded_calibration = filter_candidates_by_k(calibration, args.expanded_k)
    base_model, base_comparison, base_count_curves, base_oof = select_count_model(
        base_train,
        base_calibration,
        shortlist_k=args.base_k,
        cross_fit_folds=args.cross_fit_folds,
        random_state=args.model_seed,
    )
    expanded_model, expanded_comparison, expanded_count_curves, expanded_oof = select_count_model(
        expanded_train,
        expanded_calibration,
        shortlist_k=args.expanded_k,
        cross_fit_folds=args.cross_fit_folds,
        random_state=args.model_seed + 100,
    )
    expansion_model = fit_expansion_model(train, base_k=args.base_k, random_state=args.model_seed + 200)
    policy = AdaptiveShortlistPolicy(
        base_model=base_model,
        expanded_model=expanded_model,
        expansion_model=expansion_model,
        base_k=args.base_k,
        expanded_k=args.expanded_k,
    )
    expansion_curve = calibrate_expansion_threshold(
        policy,
        calibration,
        recall_target=args.recall_target,
        bootstrap_resamples=2_000,
        random_state=args.model_seed + 300,
    )
    predictions = evaluate_adaptive_policy(policy, calibration)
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

    output_dir = Path.cwd() / args.output_dir
    output_dir.mkdir(parents=True, exist_ok=True)
    summary = {
        "status": "development_selection_only",
        "warning": "The 15001-15010 and 16001-16010 holdouts were not used because they have been inspected.",
        "next_confirmation_seeds": list(range(17_001, 17_011)),
        "train_seeds": sorted(map(int, train_seeds)),
        "calibration_seeds": sorted(map(int, calibration_seeds)),
        "base_k": args.base_k,
        "expanded_k": args.expanded_k,
        "recall_target": args.recall_target,
        "selection_rule": "seed-bootstrap 95% lower recall bound must meet target",
        "selected_expansion_threshold": policy.expansion_threshold,
        "selected_review_threshold": policy.review_threshold,
        "selected_recall_ci_low": float(expansion_curve.loc[expansion_curve["selected"], "shortlist_recall_ci_low"].iloc[0]),
        "base_count_model": base_model.count_model_name,
        "expanded_count_model": expanded_model.count_model_name,
        "base_count_threshold": base_model.count_threshold,
        "expanded_count_threshold": expanded_model.count_threshold,
        "fixed_base_calibration": fixed_policy_summary(
            base_model,
            calibration,
            args.base_k,
            expanded=False,
        ),
        "adaptive_calibration": adaptive_metric_summary(predictions),
        "fixed_expanded_calibration": fixed_policy_summary(
            expanded_model,
            calibration,
            args.expanded_k,
            expanded=True,
        ),
    }
    pd.concat([base_comparison, expanded_comparison], ignore_index=True).to_csv(
        output_dir / "count_model_calibration_comparison.csv",
        index=False,
    )
    pd.concat([base_count_curves, expanded_count_curves], ignore_index=True).to_csv(
        output_dir / "count_threshold_curves.csv",
        index=False,
    )
    expansion_curve.to_csv(output_dir / "expansion_threshold_curve.csv", index=False)
    predictions.to_csv(output_dir / "adaptive_calibration_predictions.csv", index=False)
    condition_summary.to_csv(output_dir / "adaptive_calibration_condition_summary.csv", index=False)
    expansion_classifier = expansion_model.named_steps["model"]
    pd.DataFrame(
        {
            "feature": expansion_model.feature_names_in_,
            "standardized_log_odds_coefficient": expansion_classifier.coef_[0],
        }
    ).sort_values("standardized_log_odds_coefficient", key=abs, ascending=False).to_csv(
        output_dir / "expansion_model_coefficients.csv",
        index=False,
    )
    pd.concat(
        [base_oof, expanded_oof],
        ignore_index=True,
    ).to_csv(output_dir / "cross_fit_predictions.csv", index=False)
    joblib.dump(policy, output_dir / "adaptive_shortlist_policy.joblib")
    summary_json = json.dumps(summary, indent=2)
    (output_dir / "adaptive_shortlist_summary.json").write_text(summary_json, encoding="utf-8")
    print(summary_json)


if __name__ == "__main__":
    main()
