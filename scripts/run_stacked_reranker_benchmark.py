"""Train and evaluate a stacked leak-count classifier and candidate-set ranker."""

from __future__ import annotations

import argparse
import json
import time
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from research_pipeline.benchmark import mean_confidence_interval
from research_pipeline.common import compute_or_load_full_sensitivity, load_network_data
from research_pipeline.stacked_reranker import (
    COUNT_MODEL_NAMES,
    COUNT_MODEL_SELECTION_PRIORITY,
    StackedLeakReranker,
    add_sensitivity_correlation_feature,
    calibrate_count_threshold,
    evaluate_reranker,
    fit_cross_fitted_stacked_reranker,
)
from run_nonlinear_refinement_benchmark import run_benchmark, write_benchmark_outputs

DEFAULT_NETWORK = "data/current/titahi_bay_gloaming_hill_n45_sensors12/network.json"
DEFAULT_OUTPUT = "results/current/titahi_bay_gloaming_hill_n45_sensors12/stacked_reranker_expanded_fresh_holdout"


def load_inference_sensitivity(network_name: str, cache_dir: Path) -> np.ndarray:
    network_path = Path.cwd() / network_name
    network = load_network_data(network_path)
    sensor_nodes = [int(node) for node in network.raw.get("metadata", {}).get("sensor_nodes", [])]
    if not sensor_nodes:
        raise ValueError("The network metadata does not define sensor_nodes")
    sensor_indices = [network.id_to_index[node] for node in sensor_nodes]
    return compute_or_load_full_sensitivity(network_path, cache_dir, epsilon=1e-5)[sensor_indices, :]


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--network", default=DEFAULT_NETWORK)
    parser.add_argument("--output-dir", default=DEFAULT_OUTPUT)
    parser.add_argument("--train-seeds", type=int, nargs="+", default=list(range(10_001, 10_009)))
    parser.add_argument("--calibration-seeds", type=int, nargs="+", default=list(range(11_001, 11_007)))
    parser.add_argument(
        "--test-seeds",
        type=int,
        nargs="+",
        default=list(range(15_001, 15_011)),
    )
    parser.add_argument("--train-trials-per-condition", type=int, default=8)
    parser.add_argument("--calibration-trials-per-condition", type=int, default=10)
    parser.add_argument("--test-trials-per-condition", type=int, default=10)
    parser.add_argument("--noise-levels", type=float, nargs="+", default=[0.0, 0.01, 0.05])
    parser.add_argument(
        "--candidate-k",
        type=int,
        default=10,
        help="Maximum shortlist used to generate reusable candidate fits; select a smaller operating k on calibration data.",
    )
    parser.add_argument("--ridge-alpha", type=float, default=1e-12)
    parser.add_argument("--max-nfev", type=int, default=20)
    parser.add_argument("--fit-pressure-bias", action="store_true")
    parser.add_argument("--demand-cv", type=float, default=0.10)
    parser.add_argument("--roughness-cv", type=float, default=0.05)
    parser.add_argument("--absolute-noise-std", type=float, default=1e-4)
    parser.add_argument("--pressure-bias-std", type=float, default=1e-4)
    parser.add_argument("--truth-max-attempts", type=int, default=5)
    parser.add_argument("--bootstrap-resamples", type=int, default=1_000)
    parser.add_argument("--model-seed", type=int, default=20260701)
    parser.add_argument("--count-models", nargs="+", choices=COUNT_MODEL_NAMES, default=list(COUNT_MODEL_NAMES))
    parser.add_argument(
        "--reuse-development-features-from",
        type=Path,
        help="Reuse train/calibration candidate CSVs from a completed compatible run; test features are always regenerated.",
    )
    parser.add_argument(
        "--cross-fit-folds",
        type=int,
        default=4,
        help="Seed-grouped training folds; fold models are averaged on calibration and test cases.",
    )
    return parser.parse_args()


def benchmark_args(
    args: argparse.Namespace,
    *,
    seeds: list[int],
    trials_per_condition: int,
    work_dir: Path,
) -> argparse.Namespace:
    return argparse.Namespace(
        network=args.network,
        output_dir=str(work_dir),
        seeds=seeds,
        trials_per_condition=trials_per_condition,
        noise_levels=args.noise_levels,
        leak_counts=[1, 2],
        candidate_k=args.candidate_k,
        ridge_alpha=args.ridge_alpha,
        max_nfev=args.max_nfev,
        fit_pressure_bias=args.fit_pressure_bias,
        oracle_leak_count=False,
        max_inferred_leaks=2,
        complexity_penalty=1.0,
        ridge_prior_strength=0.5,
        demand_cv=args.demand_cv,
        roughness_cv=args.roughness_cv,
        absolute_noise_std=args.absolute_noise_std,
        pressure_bias_std=args.pressure_bias_std,
        truth_max_attempts=args.truth_max_attempts,
        bootstrap_resamples=0,
        collect_candidate_features=True,
    )


def generate_split(
    args: argparse.Namespace,
    *,
    seeds: list[int],
    trials_per_condition: int,
    work_dir: Path,
):
    artifacts = run_benchmark(
        benchmark_args(
            args,
            seeds=seeds,
            trials_per_condition=trials_per_condition,
            work_dir=work_dir,
        )
    )
    candidates = artifacts[0].attrs.get("candidate_features")
    if not isinstance(candidates, pd.DataFrame) or candidates.empty:
        raise RuntimeError("Hydraulic benchmark did not produce candidate features")
    return artifacts, candidates


def metric_summary(predictions: pd.DataFrame) -> dict[str, float | int]:
    return {
        "cases": len(predictions),
        "exact_support_rate": float(predictions["exact_support_hit"].mean()),
        "leak_count_accuracy": float(predictions["leak_count_correct"].mean()),
        "mean_graph_distance": float(predictions["graph_distance_error"].mean()),
    }


def paired_comparison(
    stacked: pd.DataFrame,
    benchmark_trials: pd.DataFrame,
    bootstrap_resamples: int,
) -> dict[str, object]:
    bic = benchmark_trials.loc[benchmark_trials["method"] == "Nonlinear refinement", :]
    paired = stacked.merge(bic, on=["case_id", "seed"], suffixes=("_stacked", "_bic"))
    exact_difference = (
        paired["exact_support_hit"].to_numpy(dtype=float)
        - paired["support_exact_leak_set_hit"].to_numpy(dtype=float)
    )
    count_difference = (
        paired["leak_count_correct_stacked"].to_numpy(dtype=float)
        - paired["leak_count_correct_bic"].to_numpy(dtype=float)
    )
    graph_reduction = (
        paired["graph_distance_error_bic"].to_numpy(dtype=float)
        - paired["graph_distance_error_stacked"].to_numpy(dtype=float)
    )
    clusters = paired["seed"].to_numpy()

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
        "exact_support_difference": interval(exact_difference, 14_101),
        "leak_count_accuracy_difference": interval(count_difference, 14_102),
        "graph_error_reduction": interval(graph_reduction, 14_103),
        "exact_wins": int(np.sum(exact_difference > 0.0)),
        "exact_losses": int(np.sum(exact_difference < 0.0)),
    }


def main() -> None:
    args = parse_args()
    split_sets = [set(args.train_seeds), set(args.calibration_seeds), set(args.test_seeds)]
    if any(split_sets[i].intersection(split_sets[j]) for i in range(3) for j in range(i + 1, 3)):
        raise ValueError("Train, calibration, and test seeds must be disjoint")
    if min(args.train_trials_per_condition, args.calibration_trials_per_condition, args.test_trials_per_condition) < 1:
        raise ValueError("Trials per condition must be positive")

    output_dir = Path.cwd() / args.output_dir
    work_dir = output_dir / "hydraulic_cache"
    output_dir.mkdir(parents=True, exist_ok=True)

    if args.reuse_development_features_from is None:
        _, train_candidates = generate_split(
            args,
            seeds=list(args.train_seeds),
            trials_per_condition=args.train_trials_per_condition,
            work_dir=work_dir,
        )
        _, calibration_candidates = generate_split(
            args,
            seeds=list(args.calibration_seeds),
            trials_per_condition=args.calibration_trials_per_condition,
            work_dir=work_dir,
        )
    else:
        reuse_dir = Path.cwd() / args.reuse_development_features_from
        train_candidates = pd.read_csv(reuse_dir / "train_candidate_features.csv")
        calibration_candidates = pd.read_csv(reuse_dir / "calibration_candidate_features.csv")
        reused_seed_sets = [
            set(train_candidates["seed"].to_numpy(dtype=int)),
            set(calibration_candidates["seed"].to_numpy(dtype=int)),
        ]
        expected_seed_sets = [set(args.train_seeds), set(args.calibration_seeds)]
        if reused_seed_sets != expected_seed_sets:
            raise ValueError("Reused development feature seeds do not match --train-seeds/--calibration-seeds")
    test_artifacts, test_candidates = generate_split(
        args,
        seeds=list(args.test_seeds),
        trials_per_condition=args.test_trials_per_condition,
        work_dir=work_dir,
    )
    sensitivity = load_inference_sensitivity(args.network, work_dir / "cache")
    train_candidates = add_sensitivity_correlation_feature(train_candidates, sensitivity)
    calibration_candidates = add_sensitivity_correlation_feature(calibration_candidates, sensitivity)
    test_candidates = add_sensitivity_correlation_feature(test_candidates, sensitivity)

    fitted_models: dict[str, StackedLeakReranker] = {}
    calibration_curves: list[pd.DataFrame] = []
    cross_fit_frames: list[pd.DataFrame] = []
    calibration_rows: list[dict[str, object]] = []
    for offset, count_model_name in enumerate(args.count_models):
        candidate_model, candidate_oof = fit_cross_fitted_stacked_reranker(
            train_candidates,
            count_model_name=count_model_name,
            n_splits=args.cross_fit_folds,
            random_state=args.model_seed + 100 * offset,
        )
        candidate_curve = calibrate_count_threshold(candidate_model, calibration_candidates)
        best = candidate_curve.iloc[0]
        calibration_rows.append(
            {
                "count_model": count_model_name,
                "selected_threshold": float(candidate_model.count_threshold),
                "calibration_score": float(best["calibration_score"]),
                "exact_support_rate": float(best["exact_support_rate"]),
                "leak_count_accuracy": float(best["leak_count_accuracy"]),
                "one_leak_recall": float(best["one_leak_recall"]),
                "two_leak_recall": float(best["two_leak_recall"]),
                "mean_graph_distance": float(best["mean_graph_distance"]),
                "selection_priority": COUNT_MODEL_SELECTION_PRIORITY[count_model_name],
            }
        )
        candidate_curve.insert(0, "count_model", count_model_name)
        candidate_oof.insert(0, "count_model", count_model_name)
        calibration_curves.append(candidate_curve)
        cross_fit_frames.append(candidate_oof)
        fitted_models[count_model_name] = candidate_model

    calibration_comparison = pd.DataFrame(calibration_rows).sort_values(
        ["calibration_score", "exact_support_rate", "selection_priority"],
        ascending=[False, False, True],
    )
    selected_count_model = str(calibration_comparison.iloc[0]["count_model"])
    calibration_comparison["selected"] = calibration_comparison["count_model"] == selected_count_model
    model = fitted_models[selected_count_model]
    calibration_curve = next(
        curve for curve in calibration_curves if str(curve.iloc[0]["count_model"]) == selected_count_model
    )
    cross_fit_predictions = pd.concat(cross_fit_frames, ignore_index=True, sort=False)
    start = time.perf_counter()
    predictions = evaluate_reranker(model, test_candidates)
    reranking_runtime = time.perf_counter() - start

    condition_summary = pd.DataFrame(
        predictions.groupby(["noise_level", "true_leak_count"], as_index=False).agg(
            cases=("case_id", "size"),
            exact_support_rate=("exact_support_hit", "mean"),
            leak_count_accuracy=("leak_count_correct", "mean"),
            mean_graph_distance=("graph_distance_error", "mean"),
        )
    ).sort_values(["noise_level", "true_leak_count"])
    bic_overall = test_artifacts[3]
    bic_nonlinear = bic_overall.loc[bic_overall["method"] == "Nonlinear refinement", :].iloc[0]
    summary = {
        "model": f"seed-grouped cross-fitted {selected_count_model} count classifier plus logistic candidate-set classifier",
        "count_models_compared": args.count_models,
        "selected_count_model": selected_count_model,
        "cross_fit_folds": args.cross_fit_folds,
        "candidate_k": args.candidate_k,
        "train_seeds": args.train_seeds,
        "calibration_seeds": args.calibration_seeds,
        "test_seeds": args.test_seeds,
        "train_cases": int(train_candidates["case_id"].nunique()),
        "calibration_cases": int(calibration_candidates["case_id"].nunique()),
        "test_cases": int(test_candidates["case_id"].nunique()),
        "candidate_training_rows": len(train_candidates),
        "selected_count_threshold": model.count_threshold,
        "stacked_test": metric_summary(predictions),
        "bic_test": {
            "exact_support_rate": float(bic_nonlinear["exact_leak_set_hit_rate"]),
            "leak_count_accuracy": float(bic_nonlinear["leak_count_accuracy"]),
            "mean_graph_distance": float(bic_nonlinear["mean_graph_distance"]),
            "mean_hydraulic_runtime_s": float(bic_nonlinear["mean_runtime_s"]),
        },
        "stacked_reranking_runtime_s": reranking_runtime,
        "stacked_reranking_mean_runtime_s": reranking_runtime / max(len(predictions), 1),
        "paired_stacked_minus_bic": paired_comparison(predictions, test_artifacts[0], args.bootstrap_resamples),
    }

    train_candidates.to_csv(output_dir / "train_candidate_features.csv", index=False)
    calibration_candidates.to_csv(output_dir / "calibration_candidate_features.csv", index=False)
    test_candidates.to_csv(output_dir / "test_candidate_features.csv", index=False)
    cross_fit_predictions.to_csv(output_dir / "cross_fit_predictions.csv", index=False)
    calibration_comparison.to_csv(output_dir / "count_model_calibration_comparison.csv", index=False)
    pd.concat(calibration_curves, ignore_index=True).to_csv(
        output_dir / "all_count_threshold_calibration.csv",
        index=False,
    )
    calibration_curve.to_csv(output_dir / "count_threshold_calibration.csv", index=False)
    predictions.to_csv(output_dir / "stacked_test_predictions.csv", index=False)
    condition_summary.to_csv(output_dir / "stacked_condition_summary.csv", index=False)
    write_benchmark_outputs(output_dir / "bic_test", *test_artifacts)
    joblib.dump(model, output_dir / "stacked_reranker.joblib")
    (output_dir / "stacked_run_summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
