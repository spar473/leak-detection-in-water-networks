#!/usr/bin/env python3
"""CLI wrapper for the research-grade inverse modeling experiment pipeline."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
FORWARD_MODEL_DIR = ROOT / "forward-model-refined"
INVERSE_MODEL_DIR = ROOT / "inverse-model"

for path in (FORWARD_MODEL_DIR, INVERSE_MODEL_DIR, ROOT):
    path_str = str(path)
    if path_str not in sys.path:
        sys.path.insert(0, path_str)

from experiments.full_experiment import ExperimentConfig, run_full_experiment  # noqa: E402


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Run full research-grade inverse experiment")
    parser.add_argument("--experiment-name", type=str, required=True)
    parser.add_argument("--network-path", type=str, required=True)
    parser.add_argument("--output-root", type=str, default=str(ROOT / "results"))
    parser.add_argument("--sensor-count", type=int, default=0)
    parser.add_argument("--sensor-strategy", type=str, choices=["random", "high-degree", "centrality", "clustered"], default="random")
    parser.add_argument("--train-samples", type=int, default=256)
    parser.add_argument("--val-samples", type=int, default=128)
    parser.add_argument("--test-samples", type=int, default=128)
    parser.add_argument("--noise-sigma-abs", type=float, default=0.0)
    parser.add_argument("--noise-sigma-rel", type=float, default=0.02)
    parser.add_argument("--sensor-noise-std", type=float, default=0.0)
    parser.add_argument("--leak-sampling", type=str, choices=["random", "clustered"], default="random")
    parser.add_argument("--min-leaks", type=int, default=1)
    parser.add_argument("--max-leaks", type=int, default=5)
    parser.add_argument("--min-leak-rate", type=float, default=0.001)
    parser.add_argument("--max-leak-rate", type=float, default=0.05)
    parser.add_argument("--models", type=str, default="lasso,ridge,ols")
    parser.add_argument("--lambda-min", type=float, default=1e-6)
    parser.add_argument("--lambda-max", type=float, default=1e2)
    parser.add_argument("--n-lambdas", type=int, default=41)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--lasso-non-negative", action="store_true")
    parser.add_argument("--ridge-non-negative", action="store_true")
    parser.add_argument("--ols-method", type=str, choices=["lstsq", "pinv"], default="lstsq")
    parser.add_argument("--config-json", type=str, default="", help="Optional path to a config json file")
    return parser.parse_args()


def main() -> None:
    args = parse_args()

    if args.config_json:
        payload = json.loads(Path(args.config_json).read_text(encoding="utf-8"))
        config = ExperimentConfig(**payload)
    else:
        config = ExperimentConfig(
            experiment_name=args.experiment_name,
            network_path=args.network_path,
            output_root=args.output_root,
            sensor_count=args.sensor_count,
            sensor_strategy=args.sensor_strategy,
            train_samples=args.train_samples,
            val_samples=args.val_samples,
            test_samples=args.test_samples,
            noise_sigma_abs=args.noise_sigma_abs,
            noise_sigma_rel=args.noise_sigma_rel,
            sensor_noise_std=args.sensor_noise_std,
            leak_sampling=args.leak_sampling,
            min_leaks=args.min_leaks,
            max_leaks=args.max_leaks,
            min_leak_rate=args.min_leak_rate,
            max_leak_rate=args.max_leak_rate,
            models=[m.strip().lower() for m in args.models.split(",") if m.strip()],
            lambda_grid=np.logspace(np.log10(args.lambda_min), np.log10(args.lambda_max), args.n_lambdas).tolist(),
            seed=args.seed,
            lasso_non_negative=args.lasso_non_negative,
            ridge_non_negative=args.ridge_non_negative,
            ols_method=args.ols_method,
        )

    result = run_full_experiment(config)
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
