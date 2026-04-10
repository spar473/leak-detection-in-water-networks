#!/usr/bin/env python3
"""
Quick utility to run multiple forward+inverse simulations with different random seeds.

Usage:
  python run_experiments.py --n-seeds 5 --n-nodes 12
  python run_experiments.py --n-seeds 10 --n-nodes 15 --train 2000
"""

import argparse
import sys
from pathlib import Path
from datetime import datetime
import json

sys.path.insert(0, str(Path(__file__).parent / "leak-detection" / "src"))

from trial.to_delete.integrated_example import run_integrated_example


def main():
    parser = argparse.ArgumentParser(
        description="Run multiple forward+inverse experiments with different random seeds"
    )
    parser.add_argument(
        "--n-seeds",
        type=int,
        default=3,
        help="Number of different random seeds to try",
    )
    parser.add_argument(
        "--n-nodes",
        type=int,
        default=12,
        help="Network size (nodes)",
    )
    parser.add_argument(
        "--train",
        type=int,
        default=1000,
        help="Training samples per network",
    )
    parser.add_argument(
        "--test",
        type=int,
        default=200,
        help="Test samples per network",
    )
    parser.add_argument(
        "--base-seed",
        type=int,
        default=1000,
        help="Starting seed (will run base_seed, base_seed+1, ...)",
    )
    args = parser.parse_args()

    print(f"\n{'='*70}")
    print(f"  BATCH EXPERIMENT RUNNER")
    print(f"{'='*70}")
    print(f"  Running {args.n_seeds} experiments")
    print(f"  Network: {args.n_nodes} nodes")
    print(f"  Training: {args.train} samples/network")
    print(f"  Test: {args.test} samples/network")
    print(f"  Seeds: {args.base_seed}...{args.base_seed + args.n_seeds - 1}")
    print(f"{'='*70}\n")

    results_summary = []
    output_dir = Path("experiments") / f"batch_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
    output_dir.mkdir(parents=True, exist_ok=True)

    for i in range(args.n_seeds):
        seed = args.base_seed + i
        print(f"\n[{i+1}/{args.n_seeds}] Running experiment with seed={seed}...\n")

        try:
            result = run_integrated_example(
                seed=seed,
                n_nodes=args.n_nodes,
                n_samples_train=args.train,
                n_samples_test=args.test,
            )

            # Extract summary info
            fwd_obj = result["forward_result"]["obj"]
            n_edges = result["network"].number_of_edges()
            output_path = result["output_dir"]

            summary = {
                "seed": seed,
                "status": "SUCCESS",
                "n_nodes": args.n_nodes,
                "n_edges": n_edges,
                "forward_obj": float(fwd_obj),
                "output_dir": str(output_path),
            }
            results_summary.append(summary)
            print(f"  ✓ Experiment {i+1} completed successfully")

        except Exception as e:
            summary = {
                "seed": seed,
                "status": "FAILED",
                "error": str(e),
            }
            results_summary.append(summary)
            print(f"  ✗ Experiment {i+1} failed: {e}")

    # Save summary
    summary_file = output_dir / "summary.json"
    summary_file.write_text(json.dumps(results_summary, indent=2))

    print(f"\n{'='*70}")
    print(f"  BATCH COMPLETE")
    print(f"{'='*70}")
    print(f"  Successful: {sum(1 for s in results_summary if s['status'] == 'SUCCESS')}/{args.n_seeds}")
    print(f"  Summary saved to: {summary_file}")
    print(f"{'='*70}\n")

    return 0 if all(s["status"] == "SUCCESS" for s in results_summary) else 1


if __name__ == "__main__":
    sys.exit(main())
