#!/usr/bin/env python3
"""Generate a sweep of networks and leak-detection datasets.

This script creates one network for each node count, then generates a separate
scenario dataset for each exact leak-count setting.
"""

from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
ROOT = SCRIPT_DIR.parent if SCRIPT_DIR.name == "scripts" else SCRIPT_DIR
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from project_paths import add_project_paths  # noqa: E402

add_project_paths(include_root=False)


def run_command(command: list[str]) -> None:
    """Run a command and stream output directly to the terminal."""
    print("\n$ " + " ".join(command))
    subprocess.run(command, check=True)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Generate node/leak sweep datasets")
    parser.add_argument("--node-start", type=int, default=15)
    parser.add_argument("--node-end", type=int, default=50)
    parser.add_argument("--node-step", type=int, default=5)
    parser.add_argument("--leak-start", type=int, default=1)
    parser.add_argument("--leak-end", type=int, default=8)
    parser.add_argument("--n-scenarios", type=int, default=200)
    parser.add_argument("--n-train", type=int, default=150)
    parser.add_argument("--n-val", type=int, default=25)
    parser.add_argument("--n-test", type=int, default=25)
    parser.add_argument("--edge-density", type=float, default=0.30)
    parser.add_argument("--demand-per-node", type=float, default=0.05)
    parser.add_argument("--noise-std", type=float, default=0.02)
    parser.add_argument("--max-leak", type=float, default=0.05)
    parser.add_argument("--seed", type=int, default=1000)
    parser.add_argument(
        "--network-output-dir",
        type=str,
        default=str(ROOT / "data" / "networks_generated_sweep"),
    )
    parser.add_argument(
        "--scenario-output-root",
        type=str,
        default=str(ROOT / "data" / "synthetic" / "sweep"),
    )
    return parser


def main() -> None:
    args = build_parser().parse_args()

    node_counts = list(range(args.node_start, args.node_end + 1, args.node_step))
    leak_counts = list(range(args.leak_start, args.leak_end + 1))

    network_generator = ROOT / "network_generator.py"
    scenario_generator = ROOT / "forward-model-refined" / "generate_scenarios.py"

    network_output_dir = Path(args.network_output_dir)
    scenario_output_root = Path(args.scenario_output_root)
    network_output_dir.mkdir(parents=True, exist_ok=True)
    scenario_output_root.mkdir(parents=True, exist_ok=True)

    for node_count in node_counts:
        network_seed = args.seed + node_count
        network_name = f"network_n{node_count}"

        run_command(
            [
                sys.executable,
                str(network_generator),
                "--type",
                "random",
                "--nodes",
                str(node_count),
                "--edges",
                str(args.edge_density),
                "--seed",
                str(network_seed),
                "--output",
                str(network_output_dir),
                "--name",
                f"{network_name}.json",
                "--demand-type",
                "uniform",
                "--demand-per-node",
                str(args.demand_per_node),
            ]
        )

        network_files = sorted(network_output_dir.glob(f"{network_name}*.json"))
        if not network_files:
            raise RuntimeError(f"No generated network file found for {network_name}")

        network_path = network_files[0]

        for leak_count in leak_counts:
            scenario_output_dir = scenario_output_root / f"n{node_count}" / f"leaks_{leak_count}"
            scenario_seed = args.seed + node_count * 100 + leak_count

            run_command(
                [
                    sys.executable,
                    str(scenario_generator),
                    "--network",
                    str(network_path),
                    "--output",
                    str(scenario_output_dir),
                    "--n-scenarios",
                    str(args.n_scenarios),
                    "--n-train",
                    str(args.n_train),
                    "--n-val",
                    str(args.n_val),
                    "--n-test",
                    str(args.n_test),
                    "--leak-count",
                    str(leak_count),
                    "--max-leak",
                    str(args.max_leak),
                    "--noise-std",
                    str(args.noise_std),
                    "--seed",
                    str(scenario_seed),
                ]
            )


if __name__ == "__main__":
    main()
