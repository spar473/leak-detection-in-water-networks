#!/usr/bin/env python3
"""Run the defensible core inverse-modelling workflow end to end.

This workflow keeps the project focused on the core brief:

1. Generate a nodal-leak dataset with random sparse sensor availability.
2. Compare OLS, LASSO, and Ridge using validation-selected parameters.
3. Use LASSO/Ridge as candidate generators and refine candidates by residual fit.
4. Plot lambda sweeps/L-curves.
5. Analyse sensitivity-matrix identifiability.
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS_DIR = ROOT / "scripts"


def run_command(command: list[str]) -> None:
    print("\n$ " + " ".join(command))
    subprocess.run(command, check=True)


def choose_lambda_metric(args: argparse.Namespace) -> str:
    if args.lambda_selection_metric:
        return args.lambda_selection_metric
    return "top1" if args.leak_count == 1 else "top3"


def run(args: argparse.Namespace) -> None:
    data_root = Path(args.data_root)
    results_root = Path(args.results_root)
    scenario_dir = data_root / "scenario"
    network_path = data_root / "network" / "network.json"

    data_root.mkdir(parents=True, exist_ok=True)
    results_root.mkdir(parents=True, exist_ok=True)

    lambda_metric = choose_lambda_metric(args)

    run_command(
        [
            sys.executable,
            str(SCRIPTS_DIR / "generate_core_dataset.py"),
            "--nodes",
            str(args.nodes),
            "--sensor-count",
            str(args.sensor_count),
            "--sensor-placement",
            "random",
            "--leak-count",
            str(args.leak_count),
            "--train-samples",
            str(args.train_samples),
            "--test-samples",
            str(args.test_samples),
            "--leak-min",
            str(args.leak_min),
            "--leak-max",
            str(args.leak_max),
            "--noise-scale",
            str(args.noise_scale),
            "--demand-per-node",
            str(args.demand_per_node),
            "--seed",
            str(args.seed),
            "--output-root",
            str(data_root),
        ]
    )

    compare_command = [
        sys.executable,
        str(SCRIPTS_DIR / "compare_lasso_ridge_classification.py"),
        "--network",
        str(network_path),
        "--scenario-dir",
        str(scenario_dir),
        "--output-dir",
        str(results_root),
        "--include-ols",
        "--lambda-selection-metric",
        lambda_metric,
        "--sensor-preprocess",
        args.sensor_preprocess,
        "--candidate-refine-k-values",
        args.candidate_refine_k_values,
        "--candidate-refine-selection-metric",
        args.candidate_refine_selection_metric,
        "--candidate-refine-leaks",
        str(args.leak_count),
        "--n-lambdas",
        str(args.n_lambdas),
        "--n-thresholds",
        str(args.n_thresholds),
    ]
    if not args.include_elastic_net:
        compare_command.append("--skip-elastic-net")
    run_command(compare_command)

    run_command(
        [
            sys.executable,
            str(SCRIPTS_DIR / "visual_reports" / "plot_lambda_sweep.py"),
            "--input",
            str(results_root / "lambda_selection.csv"),
            "--output-dir",
            str(results_root),
        ]
    )

    run_command(
        [
            sys.executable,
            str(SCRIPTS_DIR / "diagnostics" / "analyze_sensitivity_correlation.py"),
            "--scenario-dir",
            str(scenario_dir),
            "--output-dir",
            str(results_root / "sensitivity_diagnostics"),
            "--preprocess",
            args.sensor_preprocess,
        ]
    )

    summary = {
        "data_root": str(data_root),
        "results_root": str(results_root),
        "network": str(network_path),
        "scenario_dir": str(scenario_dir),
        "lambda_selection_metric": lambda_metric,
        "sensor_preprocess": args.sensor_preprocess,
        "candidate_refine_k_values": args.candidate_refine_k_values,
        "candidate_refine_selection_metric": args.candidate_refine_selection_metric,
        "include_ols": True,
        "include_elastic_net": args.include_elastic_net,
    }
    (results_root / "workflow_summary.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")

    print("\nDefensible inverse workflow complete")
    print(f"  data:    {data_root}")
    print(f"  results: {results_root}")
    print(f"  summary: {results_root / 'workflow_summary.json'}")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Run the core defensible inverse-modelling workflow")
    parser.add_argument("--nodes", type=int, default=40)
    parser.add_argument("--sensor-count", type=int, default=10)
    parser.add_argument("--leak-count", type=int, default=1)
    parser.add_argument("--train-samples", type=int, default=150)
    parser.add_argument("--test-samples", type=int, default=25)
    parser.add_argument("--leak-min", type=float, default=0.001)
    parser.add_argument("--leak-max", type=float, default=0.01)
    parser.add_argument("--noise-scale", type=float, default=1e-3)
    parser.add_argument("--demand-per-node", type=float, default=5e-4)
    parser.add_argument("--seed", type=int, default=20260507)
    parser.add_argument(
        "--lambda-selection-metric",
        choices=["f1", "expected_cost", "recall", "precision", "top1", "top3"],
        default="",
    )
    parser.add_argument("--sensor-preprocess", choices=["none", "demean"], default="demean")
    parser.add_argument("--candidate-refine-k-values", type=str, default="3,5,10,20")
    parser.add_argument(
        "--candidate-refine-selection-metric",
        choices=["exact_support", "partial_support", "nrmse"],
        default="exact_support",
    )
    parser.add_argument("--n-lambdas", type=int, default=80)
    parser.add_argument("--n-thresholds", type=int, default=80)
    parser.add_argument("--include-elastic-net", action="store_true")
    parser.add_argument("--data-root", type=str, default=str(ROOT / "data" / "defensible_inverse_workflow"))
    parser.add_argument("--results-root", type=str, default=str(ROOT / "results" / "defensible_inverse_workflow"))
    return parser.parse_args()


if __name__ == "__main__":
    run(parse_args())
