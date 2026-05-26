#!/usr/bin/env python3
"""Generate scenario datasets from real-life-like synthetic networks only.

This is the project-level scenario generation entry point. It intentionally
does not call the generic `network_generator.py` or the older random scenario
generator. Each dataset is built in two stages:

1. `generate_real_life_like_network.py` creates a rich network folder with
   `network.json`, pipe assets, demand time series, and leak events.
2. `data/real_life_like/generate_scenario_from_real.py` converts that folder
   into inverse-model `train.csv` and `test.csv` scenario files.
"""

from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parent


def run_command(command: list[str]) -> None:
    """Run a child script and stream output directly to the terminal."""
    print("\n$ " + " ".join(command))
    subprocess.run(command, check=True)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Generate real-life-like network scenario datasets"
    )
    parser.add_argument(
        "--nodes",
        type=int,
        default=None,
        help="Generate one network with this many total nodes. Overrides node-start/node-end/node-step.",
    )
    parser.add_argument("--node-start", type=int, default=40)
    parser.add_argument("--node-end", type=int, default=40)
    parser.add_argument("--node-step", type=int, default=5)
    parser.add_argument("--leak-start", type=int, default=2)
    parser.add_argument("--leak-end", type=int, default=2)
    parser.add_argument("--train-samples", type=int, default=150)
    parser.add_argument("--test-samples", type=int, default=25)
    parser.add_argument("--noise-scale", type=float, default=1e-3)
    parser.add_argument("--sensor-count", type=int, default=0, help="0 means use all network nodes as sensors")
    parser.add_argument("--population", type=int, default=180)
    parser.add_argument("--area-size", type=float, default=500.0)
    parser.add_argument("--meshedness", type=float, default=0.28)
    parser.add_argument("--days", type=int, default=14)
    parser.add_argument("--target-leakage-fraction", type=float, default=0.22)
    parser.add_argument("--seed", type=int, default=20260507)
    parser.add_argument(
        "--network-output-root",
        type=str,
        default=str(ROOT / "data" / "real_life_like" / "networks"),
    )
    parser.add_argument(
        "--scenario-output-root",
        type=str,
        default=str(ROOT / "data" / "real_life_like" / "scenarios"),
    )
    return parser


def main() -> None:
    args = build_parser().parse_args()

    if args.nodes is not None:
        node_counts = [args.nodes]
    else:
        node_counts = list(range(args.node_start, args.node_end + 1, args.node_step))
    leak_counts = list(range(args.leak_start, args.leak_end + 1))

    real_network_generator = ROOT / "generate_real_life_like_network.py"
    real_scenario_generator = ROOT / "data" / "real_life_like" / "generate_scenario_from_real.py"

    network_output_root = Path(args.network_output_root)
    scenario_output_root = Path(args.scenario_output_root)
    network_output_root.mkdir(parents=True, exist_ok=True)
    scenario_output_root.mkdir(parents=True, exist_ok=True)

    for node_count in node_counts:
        network_seed = args.seed + node_count
        network_dir = network_output_root / f"n{node_count}"

        run_command(
            [
                sys.executable,
                str(real_network_generator),
                "--nodes",
                str(node_count),
                "--population",
                str(max(args.population, node_count - 1)),
                "--area-size",
                str(args.area_size),
                "--meshedness",
                str(args.meshedness),
                "--days",
                str(args.days),
                "--target-leakage-fraction",
                str(args.target_leakage_fraction),
                "--seed",
                str(network_seed),
                "--output",
                str(network_dir),
            ]
        )

        for leak_count in leak_counts:
            scenario_seed = args.seed + node_count * 100 + leak_count
            scenario_output_dir = scenario_output_root / f"n{node_count}" / f"leaks_{leak_count}"

            run_command(
                [
                    sys.executable,
                    str(real_scenario_generator),
                    "--real-folder",
                    str(network_dir),
                    "--out-dir",
                    str(scenario_output_dir),
                    "--train-samples",
                    str(args.train_samples),
                    "--test-samples",
                    str(args.test_samples),
                    "--leak-count",
                    str(leak_count),
                    "--noise-scale",
                    str(args.noise_scale),
                    "--sensor-count",
                    str(args.sensor_count),
                    "--seed",
                    str(scenario_seed),
                ]
            )


if __name__ == "__main__":
    main()
