#!/usr/bin/env python3
"""Run core leak-localisation experiments across sensor counts."""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
SCRIPTS_DIR = ROOT / "scripts"


def parse_counts(text: str) -> list[int]:
    counts = [int(item.strip()) for item in text.split(",") if item.strip()]
    if not counts:
        raise ValueError("--sensor-counts must include at least one value")
    return counts


def run_command(command: list[str]) -> None:
    print("\n$ " + " ".join(command))
    subprocess.run(command, check=True)


def read_metadata(path: Path) -> dict:
    if not path.exists():
        return {}
    return json.loads(path.read_text(encoding="utf-8"))


def run_one_count(args: argparse.Namespace, sensor_count: int) -> list[dict]:
    data_root = Path(args.data_root) / f"sensors_{sensor_count}"
    result_dir = Path(args.results_root) / f"sensors_{sensor_count}"

    run_command(
        [
            sys.executable,
            str(SCRIPTS_DIR / "generate_core_dataset.py"),
            "--nodes",
            str(args.nodes),
            "--sensor-count",
            str(sensor_count),
            "--sensor-placement",
            args.sensor_placement,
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
        str(data_root / "network" / "network.json"),
        "--scenario-dir",
        str(data_root / "scenario"),
        "--output-dir",
        str(result_dir),
        "--lambda-selection-metric",
        args.lambda_selection_metric,
        "--n-lambdas",
        str(args.n_lambdas),
        "--n-thresholds",
        str(args.n_thresholds),
        "--elastic-net-l1-ratios",
        args.elastic_net_l1_ratios,
        "--sensor-preprocess",
        args.sensor_preprocess,
    ]
    if args.candidate_refine_k_values:
        compare_command.extend(
            [
                "--candidate-refine-k-values",
                args.candidate_refine_k_values,
                "--candidate-refine-selection-metric",
                args.candidate_refine_selection_metric,
                "--candidate-refine-leaks",
                str(args.candidate_refine_leaks),
            ]
        )
    elif args.candidate_refine_k > 0:
        compare_command.extend(
            [
                "--candidate-refine-k",
                str(args.candidate_refine_k),
                "--candidate-refine-leaks",
                str(args.candidate_refine_leaks),
            ]
        )
    if args.skip_elastic_net:
        compare_command.append("--skip-elastic-net")
    if args.include_ols:
        compare_command.append("--include-ols")

    run_command(compare_command)

    summary_path = result_dir / "reconstruction_summary.csv"
    metadata = read_metadata(result_dir / "classification_metadata.json")
    scenario_metadata = read_metadata(data_root / "scenario" / "metadata.json")
    summary = pd.read_csv(summary_path)

    rows = []
    for row in summary.to_dict(orient="records"):
        model = row["model"]
        fit_info = metadata.get("fit_info", {}).get(model, {})
        rows.append(
            {
                "sensor_count": sensor_count,
                "sensor_placement": args.sensor_placement,
                "sensor_nodes": ",".join(str(node) for node in scenario_metadata.get("sensor_nodes", [])),
                "nodes": args.nodes,
                "leak_count": args.leak_count,
                "noise_scale": args.noise_scale,
                "sensor_preprocess": args.sensor_preprocess,
                "model": model,
                "lambda_selected": row.get("lambda_selected"),
                "l1_ratio_selected": row.get("l1_ratio_selected"),
                "threshold_selected": fit_info.get("threshold_selected"),
                "top_1_accuracy": row.get("top_1_accuracy"),
                "top_3_accuracy": row.get("top_3_accuracy"),
                "exact_support_accuracy": row.get("exact_support_accuracy"),
                "partial_support_accuracy": row.get("partial_support_accuracy"),
                "l2_error": row.get("l2_error"),
                "nrmse": row.get("nrmse"),
                "sparsity_true": row.get("sparsity_true"),
                "sparsity_pred": row.get("sparsity_pred"),
                "result_dir": str(result_dir),
                "data_root": str(data_root),
            }
        )
    return rows


def run_sweep(args: argparse.Namespace) -> None:
    counts = parse_counts(args.sensor_counts)
    all_rows: list[dict] = []
    for sensor_count in counts:
        print("\n" + "=" * 80)
        print(f"SENSOR COUNT {sensor_count}")
        print("=" * 80)
        all_rows.extend(run_one_count(args, sensor_count))

    results_root = Path(args.results_root)
    results_root.mkdir(parents=True, exist_ok=True)
    combined = pd.DataFrame(all_rows)
    combined_path = results_root / "sensor_count_sweep_summary.csv"
    combined.to_csv(combined_path, index=False)

    print("\nSensor-count sweep complete")
    print(f"Combined summary: {combined_path}")
    print()
    print(
        combined[
            [
                "sensor_count",
                "model",
                "top_1_accuracy",
                "top_3_accuracy",
                "exact_support_accuracy",
                "partial_support_accuracy",
                "nrmse",
                "lambda_selected",
                "l1_ratio_selected",
            ]
        ].to_string(index=False)
    )


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Sweep sensor counts for the core nodal inverse model")
    parser.add_argument("--sensor-counts", type=str, default="5,10,15,20,39")
    parser.add_argument("--nodes", type=int, default=40)
    parser.add_argument("--sensor-placement", choices=["random", "even"], default="random")
    parser.add_argument("--leak-count", type=int, default=1)
    parser.add_argument("--train-samples", type=int, default=150)
    parser.add_argument("--test-samples", type=int, default=25)
    parser.add_argument("--leak-min", type=float, default=0.001)
    parser.add_argument("--leak-max", type=float, default=0.01)
    parser.add_argument("--noise-scale", type=float, default=0.0)
    parser.add_argument("--seed", type=int, default=20260507)
    parser.add_argument(
        "--lambda-selection-metric",
        choices=["f1", "expected_cost", "recall", "precision", "top1", "top3"],
        default="f1",
    )
    parser.add_argument("--n-lambdas", type=int, default=30)
    parser.add_argument("--n-thresholds", type=int, default=80)
    parser.add_argument("--elastic-net-l1-ratios", type=str, default="0.1,0.3,0.5,0.7,0.9")
    parser.add_argument("--sensor-preprocess", choices=["none", "demean"], default="none")
    parser.add_argument("--candidate-refine-k", type=int, default=0)
    parser.add_argument("--candidate-refine-k-values", type=str, default="")
    parser.add_argument(
        "--candidate-refine-selection-metric",
        choices=["exact_support", "partial_support", "nrmse"],
        default="exact_support",
    )
    parser.add_argument("--candidate-refine-leaks", type=int, default=1)
    parser.add_argument("--skip-elastic-net", action="store_true")
    parser.add_argument("--include-ols", action="store_true")
    parser.add_argument("--data-root", type=str, default=str(ROOT / "data" / "sensor_count_sweep"))
    parser.add_argument("--results-root", type=str, default=str(ROOT / "results" / "sensor_count_sweep"))
    return parser.parse_args()


if __name__ == "__main__":
    run_sweep(parse_args())
