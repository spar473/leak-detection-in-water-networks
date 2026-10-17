"""Compare prespecified leak-count classifiers on seed-disjoint candidate features."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from research_pipeline.stacked_reranker import (
    COUNT_MODEL_NAMES,
    COUNT_MODEL_SELECTION_PRIORITY,
    calibrate_count_threshold,
    evaluate_reranker,
    fit_cross_fitted_stacked_reranker,
)

DEFAULT_BASE = Path("results/current/titahi_bay_gloaming_hill_n45_sensors12/stacked_reranker")
DEFAULT_OUTPUT = Path("results/current/titahi_bay_gloaming_hill_n45_sensors12/leak_count_method_comparison_exploratory")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--train-features", type=Path, default=DEFAULT_BASE / "train_candidate_features.csv")
    parser.add_argument("--calibration-features", type=Path, default=DEFAULT_BASE / "calibration_candidate_features.csv")
    parser.add_argument("--test-features", type=Path, default=DEFAULT_BASE / "test_candidate_features.csv")
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--models", nargs="+", choices=COUNT_MODEL_NAMES, default=list(COUNT_MODEL_NAMES))
    parser.add_argument("--cross-fit-folds", type=int, default=3)
    parser.add_argument("--model-seed", type=int, default=20260701)
    return parser.parse_args()


def _split_seeds(frame: pd.DataFrame) -> set[int]:
    return set(frame["seed"].to_numpy(dtype=int))


def _count_metrics(predictions: pd.DataFrame) -> dict[str, float | int]:
    truth = (predictions["true_leak_count"].to_numpy(dtype=int) == 2).astype(float)
    probability = predictions["probability_two_leaks"].to_numpy(dtype=float)
    two_leak = predictions.loc[predictions["true_leak_count"] == 2, "leak_count_correct"]
    one_leak = predictions.loc[predictions["true_leak_count"] == 1, "leak_count_correct"]
    return {
        "test_cases": len(predictions),
        "exact_support_rate": float(predictions["exact_support_hit"].mean()),
        "leak_count_accuracy": float(predictions["leak_count_correct"].mean()),
        "balanced_count_accuracy": float((one_leak.mean() + two_leak.mean()) / 2.0),
        "one_leak_recall": float(one_leak.mean()),
        "two_leak_recall": float(two_leak.mean()),
        "count_brier_score": float(np.mean((probability - truth) ** 2)),
        "mean_graph_distance": float(predictions["graph_distance_error"].mean()),
    }


def _json_default(value: object) -> object:
    if isinstance(value, np.generic):
        return value.item()
    raise TypeError(f"Object of type {type(value).__name__} is not JSON serializable")


def main() -> None:
    args = parse_args()
    train = pd.read_csv(args.train_features)
    calibration = pd.read_csv(args.calibration_features)
    test = pd.read_csv(args.test_features)
    seed_sets = [_split_seeds(frame) for frame in (train, calibration, test)]
    if any(seed_sets[i].intersection(seed_sets[j]) for i in range(3) for j in range(i + 1, 3)):
        raise ValueError("Train, calibration, and test feature seeds must be disjoint")

    output_dir = Path.cwd() / args.output_dir
    output_dir.mkdir(parents=True, exist_ok=True)
    summaries: list[dict[str, object]] = []
    curves: list[pd.DataFrame] = []
    predictions: list[pd.DataFrame] = []
    out_of_fold: list[pd.DataFrame] = []
    fitted_models: dict[str, object] = {}

    for offset, model_name in enumerate(args.models):
        model, model_oof = fit_cross_fitted_stacked_reranker(
            train,
            count_model_name=model_name,
            n_splits=args.cross_fit_folds,
            random_state=args.model_seed + 100 * offset,
        )
        curve = calibrate_count_threshold(model, calibration)
        model_predictions = evaluate_reranker(model, test)
        best = curve.iloc[0]
        summaries.append(
            {
                "count_model": model_name,
                "selected_threshold": float(model.count_threshold),
                "calibration_score": float(best["calibration_score"]),
                "calibration_exact_support_rate": float(best["exact_support_rate"]),
                "calibration_count_accuracy": float(best["leak_count_accuracy"]),
                "calibration_one_leak_recall": float(best["one_leak_recall"]),
                "calibration_two_leak_recall": float(best["two_leak_recall"]),
                **_count_metrics(model_predictions),
            }
        )
        curve.insert(0, "count_model", model_name)
        model_predictions.insert(0, "count_model", model_name)
        model_oof.insert(0, "count_model", model_name)
        curves.append(curve)
        predictions.append(model_predictions)
        out_of_fold.append(model_oof)
        fitted_models[model_name] = model

    comparison = pd.DataFrame(summaries)
    comparison["selection_priority"] = [
        COUNT_MODEL_SELECTION_PRIORITY[str(model_name)] for model_name in comparison["count_model"].to_list()
    ]
    comparison = comparison.sort_values(
        ["calibration_score", "calibration_exact_support_rate", "selection_priority"],
        ascending=[False, False, True],
    )
    selected_model = str(comparison.iloc[0]["count_model"])
    comparison["selected_on_calibration"] = comparison["count_model"] == selected_model
    comparison.to_csv(output_dir / "count_model_comparison.csv", index=False)
    pd.concat(curves, ignore_index=True).to_csv(output_dir / "count_model_calibration_curves.csv", index=False)
    pd.concat(predictions, ignore_index=True).to_csv(output_dir / "count_model_test_predictions.csv", index=False)
    pd.concat(out_of_fold, ignore_index=True).to_csv(output_dir / "count_model_cross_fit_predictions.csv", index=False)
    joblib.dump(fitted_models[selected_model], output_dir / "selected_stacked_reranker.joblib")

    summary = {
        "status": "exploratory; the existing test split has already been inspected and is not a fresh final holdout",
        "models": list(args.models),
        "selected_on_calibration": selected_model,
        "train_seeds": sorted(seed_sets[0]),
        "calibration_seeds": sorted(seed_sets[1]),
        "test_seeds": sorted(seed_sets[2]),
        "comparison": comparison.to_dict(orient="records"),
    }
    summary_json = json.dumps(summary, indent=2, default=_json_default)
    (output_dir / "count_model_comparison_summary.json").write_text(summary_json, encoding="utf-8")
    print(summary_json)


if __name__ == "__main__":
    main()
