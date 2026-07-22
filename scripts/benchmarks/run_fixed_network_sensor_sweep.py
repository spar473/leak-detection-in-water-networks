#!/usr/bin/env python3
"""Run a sensor-placement sweep on one fixed network and scenario."""

from __future__ import annotations

import argparse
import re
import shutil
import sys
from pathlib import Path

import pandas as pd


ROOT = Path(__file__).resolve().parents[2]
if str(ROOT / "scripts") not in sys.path:
    sys.path.insert(0, str(ROOT / "scripts"))

from research_pipeline.fair_sensor_placement import write_deployable_ranking  # noqa: E402
from research_pipeline.sensor_placement import run_sensor  # noqa: E402


DEFAULT_OUTPUT_DIR = ROOT / "results" / "current" / "fair_sensor_placement_benchmark" / "n60_fixed_network_sweep"
SUPPORTED_MODELS = {
    "nnls",
    "positive_ridge",
    "ridge_positive",
    "ridge",
    "lasso",
    "ols_pinv_raw",
    "ols_pinv_clipped",
}


def parse_tokens(values: list[str] | None, default: list[str]) -> list[str]:
    if not values:
        return default
    out: list[str] = []
    for value in values:
        out.extend(item.strip() for item in str(value).split(",") if item.strip())
    return out


def supported_model(model: str) -> bool:
    name = str(model).strip().lower()
    return name in SUPPORTED_MODELS or bool(re.fullmatch(r"tsvd_k\d+_clipped", name))


def filter_models(models: list[str]) -> tuple[list[str], list[str]]:
    available = [model for model in models if supported_model(model)]
    missing = [model for model in models if not supported_model(model)]
    return available, missing


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.ArgumentDefaultsHelpFormatter)
    parser.add_argument("--network", type=Path, required=True)
    parser.add_argument("--scenario-dir", type=Path, required=True)
    parser.add_argument("--sensor-counts", nargs="+", default=["4", "6", "8", "10", "12", "16", "20"])
    parser.add_argument("--placements", nargs="+", default=["current", "random", "degree", "spread", "greedy_condition", "greedy_rank"])
    parser.add_argument("--models", nargs="+", default=["nnls", "positive_ridge", "ridge", "lasso", "tsvd_k8_clipped"])
    parser.add_argument("--measurement-modes", nargs="+", default=["clean", "scenario_noisy"])
    parser.add_argument("--random-repeats", type=int, default=50)
    parser.add_argument("--seed", type=int, default=20260606)
    parser.add_argument("--ridge-alpha", type=float, default=1e-3)
    parser.add_argument("--lasso-alpha", type=float, default=1e-5)
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT_DIR)
    parser.add_argument("--dry-run", action="store_true")
    return parser.parse_args()


def write_summary(
    output_dir: Path,
    args: argparse.Namespace,
    rows: pd.DataFrame | None,
    summary: pd.DataFrame | None,
    ranking: pd.DataFrame | None,
    missing_models: list[str],
) -> Path:
    path = output_dir / "fixed_network_sensor_sweep_summary.md"
    lines = [
        "# Fixed-Network Sensor Sweep",
        "",
        "This sweep holds the network graph and scenario fixed while varying sensor count, placement strategy, model, and measurement mode.",
        "",
        f"- Network: `{args.network}`.",
        f"- Scenario directory: `{args.scenario_dir}`.",
        f"- Sensor counts: `{', '.join(parse_tokens(args.sensor_counts, []))}`.",
        f"- Placements: `{', '.join(parse_tokens(args.placements, []))}`.",
        f"- Measurement modes: `{', '.join(parse_tokens(args.measurement_modes, []))}`.",
        f"- Seed: `{args.seed}`.",
        f"- Random repeats: `{args.random_repeats}`.",
    ]
    if missing_models:
        lines.append(f"- Skipped unsupported models: `{', '.join(missing_models)}`.")
    if rows is not None and summary is not None and ranking is not None:
        lines.extend(
            [
                f"- Raw rows: `{len(rows)}`.",
                f"- Summary rows: `{len(summary)}`.",
                f"- Deployable ranking rows: `{len(ranking)}`.",
                "",
                "Outputs:",
                "",
                "- `sensor_sweep_rows.csv`: one row per placement/repeat/model/measurement-mode result.",
                "- `sensor_sweep_summary.csv`: repeat-aggregated strategy summary.",
                "- `deployable_ranking.csv`: deployable-generated rows ranked only within fair comparison groups.",
            ]
        )
    else:
        lines.append("- Dry run only; no benchmark CSVs were generated.")
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return path


def main() -> None:
    args = parse_args()
    sensor_counts = parse_tokens(args.sensor_counts, [])
    placements = parse_tokens(args.placements, [])
    measurement_modes = parse_tokens(args.measurement_modes, [])
    requested_models = parse_tokens(args.models, [])
    models, missing_models = filter_models(requested_models)
    if not models:
        raise ValueError("No supported models were requested.")

    args.output_dir.mkdir(parents=True, exist_ok=True)
    run_dir = args.output_dir / "_sensor_run"
    if args.dry_run:
        report = write_summary(args.output_dir, args, None, None, None, missing_models)
        print(f"Dry run. Report: {report}")
        return

    run_sensor(
        network=args.network,
        scenario=args.scenario_dir,
        out=run_dir,
        seed=args.seed,
        ridge_alpha=args.ridge_alpha,
        lasso_alpha=args.lasso_alpha,
        sensor_counts=",".join(sensor_counts),
        placements_text=",".join(placements),
        random_repeats=args.random_repeats,
        sensor_models_text=",".join(models),
        measurement_modes_text=",".join(measurement_modes),
    )

    raw_path = run_dir / "sensor_sweep_summary.csv"
    summary_path = run_dir / "sensor_placement_strategy_summary.csv"
    if not raw_path.exists() or not summary_path.exists():
        raise RuntimeError("Sensor sweep did not produce the expected CSV outputs.")
    shutil.copyfile(raw_path, args.output_dir / "sensor_sweep_rows.csv")
    shutil.copyfile(summary_path, args.output_dir / "sensor_sweep_summary.csv")
    rows = pd.read_csv(raw_path)
    summary = pd.read_csv(summary_path)
    ranking = write_deployable_ranking(summary, args.output_dir / "deployable_ranking.csv")
    report = write_summary(args.output_dir, args, rows, summary, ranking, missing_models)
    print(f"Wrote fixed-network sweep outputs to {args.output_dir}")
    print(f"Report: {report}")


if __name__ == "__main__":
    main()
