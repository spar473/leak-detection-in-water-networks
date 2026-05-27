#!/usr/bin/env python3
"""
Generate CSV scenario files for inverse-model training and evaluation.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from project_paths import GENERATED_NETWORK_DIR, SYNTHETIC_DATA_DIR, add_project_paths

add_project_paths()

from core.network import WaterNetwork
from core.solver import HydraulicSolver
from simulation.measurement import MeasurementModel


def generate_scenarios(
    network_path,
    output_dir,
    n_scenarios=200,
    n_train=150,
    n_val=25,
    n_test=25,
    n_test_leaks=3,
    leak_count=None,
    max_attempts=None,
    min_leak_rate=0.001,
    max_leak_rate=0.05,
    num_leaks_range=None,
    scenario_mode="multi_leak_sparse",
    noise_std=0.02,
    sigma_abs=0.0,
    sigma_rel=None,
    sensor_noise_std=0.0,
    seed=42,
):
    """
    Generate leak scenarios for one network and save train/val/test CSV files.
    """
    rng = np.random.RandomState(seed)
    split_rng = np.random.RandomState(seed + 131)
    if sigma_rel is None:
        sigma_rel = noise_std

    print(f"\n{'=' * 70}")
    print(f"Generating scenarios for: {Path(network_path).name}")
    print(f"{'=' * 70}")

    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    print("\n[1] Loading network...")
    network = WaterNetwork.from_json(network_path)
    print(f"  Network: {network.num_nodes} nodes, {network.num_edges} edges")

    solver = HydraulicSolver(network, max_iterations=200, tolerance=1e-3)
    measurement_model = MeasurementModel(
        sensor_nodes=list(range(network.num_nodes)),
        sigma_abs=sigma_abs,
        sigma_rel=sigma_rel,
        sensor_noise_std=sensor_noise_std,
        seed=seed,
    )

    print(f"\n[2] Generating {n_scenarios} scenarios (filling to target)...")
    all_data = []
    stats = {
        "total": n_scenarios,
        "train": n_train,
        "val": n_val,
        "test": n_test,
        "converged": 0,
        "failed": 0,
        "attempts": 0,
    }

    attempts = 0
    while len(all_data) < n_scenarios:
        attempts += 1
        stats["attempts"] = attempts
        if attempts % 50 == 0:
            print(f"  Progress attempts: {attempts}, collected: {len(all_data)}/{n_scenarios}")

        if max_attempts is not None and attempts > max_attempts:
            print(f"  Reached max_attempts={max_attempts}; stopping early")
            break

        try:
            demands = network.demands.copy()
            leaks = np.zeros(network.num_nodes)

            if leak_count is not None:
                num_leaks = int(max(0, min(int(leak_count), network.num_nodes)))
            elif scenario_mode == "no_leak":
                num_leaks = 0
            elif scenario_mode == "single_leak":
                num_leaks = 1
            elif scenario_mode == "dense_leak":
                if num_leaks_range is None:
                    min_dense = max(1, int(0.5 * network.num_nodes))
                    max_dense = network.num_nodes
                    num_leaks_range = (min_dense, max_dense)
                min_leaks, max_leaks = num_leaks_range
                num_leaks = int(rng.randint(min_leaks, max_leaks + 1))
            else:
                if num_leaks_range is None:
                    max_leaks = max(1, int(n_test_leaks))
                    num_leaks_range = (1, max_leaks)
                min_leaks, max_leaks = num_leaks_range
                num_leaks = int(rng.randint(min_leaks, max_leaks + 1))

            if num_leaks > 0:
                leak_locs = rng.choice(
                    network.num_nodes,
                    size=min(num_leaks, network.num_nodes),
                    replace=False,
                )
                leaks[leak_locs] = rng.uniform(min_leak_rate, max_leak_rate, size=len(leak_locs))

            result = solver.solve(demands, leaks)
            stats["attempts"] = attempts
            if not result["converged"]:
                stats["failed"] += 1
                continue

            stats["converged"] += 1
            heads = result["heads"]
            heads_noisy = measurement_model.measure(heads, seed=seed + attempts)

            all_data.append(
                {
                    "demands": demands,
                    "leaks": leaks,
                    "heads": heads,
                    "heads_noisy": heads_noisy,
                    "flows": result["flows"],
                }
            )
        except Exception as exc:
            stats["failed"] += 1
            print(f"  Warning: scenario attempt {attempts} failed: {exc}")

    if not all_data:
        raise RuntimeError("No scenarios converged; no CSV files were created.")

    print(f"\n  Generated {stats['converged']} scenarios ({stats['failed']} failed)")

    print("\n[3] Splitting into train/val/test...")
    indices = np.arange(len(all_data))
    split_rng.shuffle(indices)

    train_idx = indices[:n_train]
    val_idx = indices[n_train : n_train + n_val]
    test_idx = indices[n_train + n_val : n_train + n_val + n_test]

    splits = {
        "train": (train_idx, "train.csv"),
        "val": (val_idx, "val.csv"),
        "test": (test_idx, "test.csv"),
    }

    for split_name, (split_indices, filename) in splits.items():
        print(f"\n  [{split_name.upper()}] {len(split_indices)} scenarios")
        rows = []

        for idx in split_indices:
            scenario = all_data[idx]
            rows.append(
                {
                    **{f"demand_{j}": scenario["demands"][j] for j in range(network.num_nodes)},
                    **{f"leak_{j}": scenario["leaks"][j] for j in range(network.num_nodes)},
                    **{f"head_{j}": scenario["heads"][j] for j in range(network.num_nodes)},
                    **{
                        f"head_noisy_{j}": scenario["heads_noisy"][j]
                        for j in range(network.num_nodes)
                    },
                }
            )

        df = pd.DataFrame(rows)
        output_file = output_dir / filename
        df.to_csv(output_file, index=False)
        print(f"    Saved: {output_file.name} ({len(df)} rows)")
        print(f"    Columns: {len(df.columns)}")

        if not df.empty:
            print(f"    First row (demands): {df.iloc[0, :network.num_nodes].values}")
            print(
                f"    First row (leaks): "
                f"{df.iloc[0, network.num_nodes:2 * network.num_nodes].values}"
            )

    print("\n[4] Summary")
    print(f"  Network: {network.num_nodes} nodes, {network.num_edges} edges")
    print(f"  Total scenarios: {len(all_data)}")
    print(f"  Train: {len(train_idx)}, Val: {len(val_idx)}, Test: {len(test_idx)}")
    print(f"  Output directory: {output_dir}")
    print("  Files created: train.csv, val.csv, test.csv")

    print(f"\n{'=' * 70}")
    print("GENERATION COMPLETE")
    print(f"{'=' * 70}\n")

    return stats


def main():
    parser = argparse.ArgumentParser(
        description="Generate random scenarios for inverse model training"
    )
    parser.add_argument(
        "--network",
        type=str,
        default=str(GENERATED_NETWORK_DIR / "network_n10_e13_4408.json"),
        help="Path to network JSON file",
    )
    parser.add_argument(
        "--output",
        type=str,
        default=str(SYNTHETIC_DATA_DIR / "generated_scenarios"),
        help="Output directory for CSV files",
    )
    parser.add_argument("--n-scenarios", type=int, default=200, help="Total scenarios to generate")
    parser.add_argument("--n-train", type=int, default=150, help="Training scenarios")
    parser.add_argument("--n-val", type=int, default=25, help="Validation scenarios")
    parser.add_argument("--n-test", type=int, default=25, help="Test scenarios")
    parser.add_argument(
        "--scenario-mode",
        type=str,
        choices=["single_leak", "multi_leak_sparse", "dense_leak", "no_leak"],
        default="multi_leak_sparse",
        help="Leak scenario mode",
    )
    parser.add_argument("--min-leak-rate", type=float, default=0.001, help="Minimum leak rate [m^3/s]")
    parser.add_argument(
        "--max-leak",
        "--max-leak-rate",
        dest="max_leak_rate",
        type=float,
        default=0.05,
        help="Maximum leak rate [m^3/s]",
    )
    parser.add_argument(
        "--num-leaks-range",
        type=str,
        default=None,
        help="Leak count range as min,max (used for multi_leak_sparse/dense)",
    )
    parser.add_argument(
        "--noise-std",
        type=float,
        default=0.02,
        help="Legacy relative noise scale (alias for sigma_rel)",
    )
    parser.add_argument("--sigma-abs", type=float, default=0.0, help="Absolute sensor noise")
    parser.add_argument("--sigma-rel", type=float, default=None, help="Relative sensor noise")
    parser.add_argument(
        "--sensor-noise-std",
        type=float,
        default=0.0,
        help="Per-sensor noise scale std dev",
    )
    parser.add_argument("--seed", type=int, default=42, help="Random seed")
    parser.add_argument("--leak-count", type=int, default=None, help="Force exactly N leak nodes per scenario")
    parser.add_argument("--max-attempts", type=int, default=None, help="Max attempts to try for converged scenarios (None=infinite)")

    args = parser.parse_args()

    network_path = Path(args.network)
    if not network_path.is_absolute():
        network_path = ROOT / args.network

    output_dir = Path(args.output)
    if not output_dir.is_absolute():
        output_dir = ROOT / args.output

    num_leaks_range = None
    if args.num_leaks_range:
        parts = [int(part.strip()) for part in args.num_leaks_range.split(",") if part.strip()]
        if len(parts) == 2:
            num_leaks_range = (min(parts), max(parts))
        else:
            raise ValueError("--num-leaks-range must be formatted as min,max")

    generate_scenarios(
        network_path=str(network_path),
        output_dir=str(output_dir),
        n_scenarios=args.n_scenarios,
        n_train=args.n_train,
        n_val=args.n_val,
        n_test=args.n_test,
        n_test_leaks=3,
        leak_count=args.leak_count,
        max_attempts=args.max_attempts,
        min_leak_rate=args.min_leak_rate,
        max_leak_rate=args.max_leak_rate,
        num_leaks_range=num_leaks_range,
        scenario_mode=args.scenario_mode,
        noise_std=args.noise_std,
        sigma_abs=args.sigma_abs,
        sigma_rel=args.sigma_rel,
        sensor_noise_std=args.sensor_noise_std,
        seed=args.seed,
    )


if __name__ == "__main__":
    main()
