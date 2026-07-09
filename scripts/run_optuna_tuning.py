"""Tune the nonlinear leak-localisation pipeline on mismatched hydraulic validation data."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
import optuna
from run_nonlinear_refinement_benchmark import run_benchmark, write_benchmark_outputs

DEFAULT_NETWORK = "data/current/titahi_bay_gloaming_hill_n45_sensors12/network.json"
DEFAULT_OUTPUT = "results/current/titahi_bay_gloaming_hill_n45_sensors12/optuna_top8_reranker"


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--network", default=DEFAULT_NETWORK)
    parser.add_argument("--output-dir", default=DEFAULT_OUTPUT)
    parser.add_argument("--study-name", default="top8_unknown_count_v1")
    parser.add_argument("--trials", type=int, default=30)
    parser.add_argument("--sampler-seed", type=int, default=20260630)
    parser.add_argument("--validation-seeds", type=int, nargs="+", default=[7001, 7002, 7003, 7004, 7005])
    parser.add_argument("--test-seeds", type=int, nargs="+", default=[101, 202, 303, 404, 505])
    parser.add_argument("--validation-trials-per-condition", type=int, default=8)
    parser.add_argument("--test-trials-per-condition", type=int, default=20)
    parser.add_argument("--candidate-k-min", type=int, default=8)
    parser.add_argument("--candidate-k-max", type=int, default=8)
    parser.add_argument("--noise-levels", type=float, nargs="+", default=[0.0, 0.01, 0.05])
    parser.add_argument("--leak-counts", type=int, nargs="+", default=[1, 2])
    parser.add_argument("--demand-cv", type=float, default=0.10)
    parser.add_argument("--roughness-cv", type=float, default=0.05)
    parser.add_argument("--absolute-noise-std", type=float, default=1e-4)
    parser.add_argument("--pressure-bias-std", type=float, default=1e-4)
    parser.add_argument("--truth-max-attempts", type=int, default=5)
    parser.add_argument("--bootstrap-resamples", type=int, default=2_000)
    parser.add_argument("--skip-held-out-test", action="store_true")
    return parser.parse_args()


def tuning_score(
    exact_set_rate: float,
    leak_count_accuracy: float,
    mean_graph_distance: float,
    mean_runtime_s: float,
) -> float:
    """Balance exact localisation first, then spatial error and runtime."""
    return float(exact_set_rate + 0.15 * leak_count_accuracy - 0.10 * mean_graph_distance - 0.002 * mean_runtime_s)


def benchmark_args(
    args: argparse.Namespace,
    *,
    seeds: list[int],
    trials_per_condition: int,
    output_dir: Path,
    candidate_k: int,
    ridge_alpha: float,
    max_nfev: int,
    fit_pressure_bias: bool,
    complexity_penalty: float,
    ridge_prior_strength: float,
) -> argparse.Namespace:
    return argparse.Namespace(
        network=args.network,
        output_dir=str(output_dir),
        seeds=seeds,
        trials_per_condition=trials_per_condition,
        noise_levels=args.noise_levels,
        leak_counts=args.leak_counts,
        candidate_k=candidate_k,
        ridge_alpha=ridge_alpha,
        max_nfev=max_nfev,
        fit_pressure_bias=fit_pressure_bias,
        oracle_leak_count=False,
        max_inferred_leaks=2,
        complexity_penalty=complexity_penalty,
        ridge_prior_strength=ridge_prior_strength,
        demand_cv=args.demand_cv,
        roughness_cv=args.roughness_cv,
        absolute_noise_std=args.absolute_noise_std,
        pressure_bias_std=args.pressure_bias_std,
        truth_max_attempts=args.truth_max_attempts,
        bootstrap_resamples=args.bootstrap_resamples,
    )


def main() -> None:
    args = parse_args()
    if args.trials < 1 or args.validation_trials_per_condition < 1 or args.test_trials_per_condition < 1:
        raise ValueError("trial counts must be positive")
    if not 2 <= args.candidate_k_min <= args.candidate_k_max:
        raise ValueError("candidate-k bounds must satisfy 2 <= minimum <= maximum")
    overlap = set(args.validation_seeds).intersection(args.test_seeds)
    if overlap:
        raise ValueError(f"Validation and held-out test seeds overlap: {sorted(overlap)}")

    root = Path.cwd()
    output_dir = root / args.output_dir
    validation_dir = output_dir / "validation"
    held_out_dir = output_dir / "held_out_test"
    output_dir.mkdir(parents=True, exist_ok=True)
    storage = f"sqlite:///{(output_dir / 'study.db').as_posix()}"
    sampler = optuna.samplers.TPESampler(seed=args.sampler_seed, n_startup_trials=5)
    study = optuna.create_study(
        study_name=args.study_name,
        direction="maximize",
        sampler=sampler,
        storage=storage,
        load_if_exists=True,
    )

    def objective(trial: optuna.Trial) -> float:
        config = benchmark_args(
            args,
            seeds=list(args.validation_seeds),
            trials_per_condition=args.validation_trials_per_condition,
            output_dir=validation_dir,
            candidate_k=trial.suggest_int("candidate_k", args.candidate_k_min, args.candidate_k_max),
            ridge_alpha=trial.suggest_float("ridge_alpha", 1e-12, 1e-5, log=True),
            max_nfev=trial.suggest_int("max_nfev", 15, 45, step=5),
            fit_pressure_bias=trial.suggest_categorical("fit_pressure_bias", [False, True]),
            complexity_penalty=trial.suggest_float("complexity_penalty", 0.25, 3.0, log=True),
            ridge_prior_strength=trial.suggest_float("ridge_prior_strength", 0.0, 2.0),
        )
        config.bootstrap_resamples = 0
        _, _, _, overall, _ = run_benchmark(config)
        nonlinear = overall.loc[overall["method"] == "Nonlinear refinement", :].iloc[0]
        exact = float(nonlinear["exact_leak_set_hit_rate"])
        count_accuracy = float(nonlinear["leak_count_accuracy"])
        graph = float(nonlinear["mean_graph_distance"])
        runtime = float(nonlinear["mean_runtime_s"])
        trial.set_user_attr("exact_leak_set_hit_rate", exact)
        trial.set_user_attr("leak_count_accuracy", count_accuracy)
        trial.set_user_attr("mean_graph_distance", graph)
        trial.set_user_attr("mean_runtime_s", runtime)
        return tuning_score(exact, count_accuracy, graph, runtime)

    study.optimize(objective, n_trials=args.trials, catch=(RuntimeError, ValueError))
    if not study.best_trials:
        raise RuntimeError("Optuna completed without a successful trial")

    trials_frame = study.trials_dataframe()
    trials_frame.to_csv(output_dir / "optuna_trials.csv", index=False)
    best_params = dict(study.best_trial.params)
    summary: dict[str, object] = {
        "study_name": args.study_name,
        "storage": storage,
        "sampler_seed": args.sampler_seed,
        "sampler_startup_trials": 5,
        "validation_seeds": args.validation_seeds,
        "test_seeds": None if args.skip_held_out_test else args.test_seeds,
        "successful_trials": int(np.sum(trials_frame["state"] == "COMPLETE")),
        "best_trial_number": study.best_trial.number,
        "best_validation_score": study.best_value,
        "best_params": best_params,
        "objective": "exact_set_rate + 0.15 * leak_count_accuracy - 0.10 * graph_distance - 0.002 * runtime_seconds",
        "oracle_leak_count": False,
    }

    if not args.skip_held_out_test:
        test_config = benchmark_args(
            args,
            seeds=list(args.test_seeds),
            trials_per_condition=args.test_trials_per_condition,
            output_dir=held_out_dir,
            candidate_k=int(best_params["candidate_k"]),
            ridge_alpha=float(best_params["ridge_alpha"]),
            max_nfev=int(best_params["max_nfev"]),
            fit_pressure_bias=bool(best_params["fit_pressure_bias"]),
            complexity_penalty=float(best_params["complexity_penalty"]),
            ridge_prior_strength=float(best_params["ridge_prior_strength"]),
        )
        artifacts = run_benchmark(test_config)
        write_benchmark_outputs(held_out_dir, *artifacts)
        held_out_overall = artifacts[3]
        nonlinear = held_out_overall.loc[held_out_overall["method"] == "Nonlinear refinement", :].iloc[0]
        summary["held_out_test"] = {
            "total_cases": artifacts[4]["total_cases"],
            "exact_leak_set_hit_rate": float(nonlinear["exact_leak_set_hit_rate"]),
            "leak_count_accuracy": float(nonlinear["leak_count_accuracy"]),
            "mean_graph_distance": float(nonlinear["mean_graph_distance"]),
            "mean_runtime_s": float(nonlinear["mean_runtime_s"]),
        }

    (output_dir / "optuna_run_summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
