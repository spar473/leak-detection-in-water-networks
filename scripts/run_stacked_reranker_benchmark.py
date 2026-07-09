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
from research_pipeline.stacked_reranker import (
    calibrate_count_threshold,
    evaluate_reranker,
    fit_stacked_reranker,
)
from run_nonlinear_refinement_benchmark import run_benchmark, write_benchmark_outputs

DEFAULT_NETWORK = "data/current/titahi_bay_gloaming_hill_n45_sensors12/network.json"
DEFAULT_OUTPUT = "results/current/titahi_bay_gloaming_hill_n45_sensors12/stacked_reranker"


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--network", default=DEFAULT_NETWORK)
    parser.add_argument("--output-dir", default=DEFAULT_OUTPUT)
    parser.add_argument("--train-seeds", type=int, nargs="+", default=[10_001, 10_002, 10_003])
    parser.add_argument("--calibration-seeds", type=int, nargs="+", default=[11_001, 11_002])
    parser.add_argument("--test-seeds", type=int, nargs="+", default=[101, 202, 303, 404, 505])
    parser.add_argument("--train-trials-per-condition", type=int, default=4)
    parser.add_argument("--calibration-trials-per-condition", type=int, default=3)
    parser.add_argument("--test-trials-per-condition", type=int, default=5)
    parser.add_argument("--noise-levels", type=float, nargs="+", default=[0.0, 0.01, 0.05])
    parser.add_argument("--candidate-k", type=int, default=8)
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
    test_artifacts, test_candidates = generate_split(
        args,
        seeds=list(args.test_seeds),
        trials_per_condition=args.test_trials_per_condition,
        work_dir=work_dir,
    )

    model = fit_stacked_reranker(train_candidates, random_state=args.model_seed)
    calibration_curve = calibrate_count_threshold(model, calibration_candidates)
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
        "model": "standardised logistic count classifier plus candidate-set classifier",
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
    calibration_curve.to_csv(output_dir / "count_threshold_calibration.csv", index=False)
    predictions.to_csv(output_dir / "stacked_test_predictions.csv", index=False)
    condition_summary.to_csv(output_dir / "stacked_condition_summary.csv", index=False)
    write_benchmark_outputs(output_dir / "bic_test", *test_artifacts)
    joblib.dump(model, output_dir / "stacked_reranker.joblib")
    (output_dir / "stacked_run_summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
