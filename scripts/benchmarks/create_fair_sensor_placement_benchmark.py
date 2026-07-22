#!/usr/bin/env python3
"""Create a fair deployable-only sensor-placement ranking from existing outputs."""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

import pandas as pd


ROOT = Path(__file__).resolve().parents[2]
if str(ROOT / "scripts") not in sys.path:
    sys.path.insert(0, str(ROOT / "scripts"))

from research_pipeline.fair_sensor_placement import write_deployable_ranking  # noqa: E402


DEFAULT_RESULTS_ROOT = ROOT / "results" / "current" / "sensor_density_full_scenario_grid_v1"
DEFAULT_SENSOR_SUBDIR = "sensor_density_grid_v1"
DEFAULT_OUTPUT_DIR = ROOT / "results" / "current" / "fair_sensor_placement_benchmark"


def parse_dataset_label(dataset_name: str) -> str:
    match = re.search(r"_n(?P<nodes>\d+)_sensors(?P<sensors>\d+)$", str(dataset_name))
    if match:
        return f"n{int(match.group('nodes'))}_sensors{int(match.group('sensors'))}"
    match = re.search(r"^n(?P<nodes>\d+)_sensors(?P<sensors>\d+)$", str(dataset_name))
    if match:
        return f"n{int(match.group('nodes'))}_sensors{int(match.group('sensors'))}"
    return str(dataset_name)


def manifest_seed_map(results_root: Path) -> dict[str, str]:
    path = results_root / "scenario_grid_manifest.csv"
    if not path.exists():
        return {}
    manifest = pd.read_csv(path)
    if "dataset" not in manifest.columns or "case_seed" not in manifest.columns:
        return {}
    return {str(row.dataset): str(row.case_seed) for row in manifest.itertuples(index=False)}


def load_strategy_csv(path: Path, seed_by_dataset: dict[str, str]) -> pd.DataFrame:
    dataset_dir = path.parents[2].name
    dataset_label = parse_dataset_label(dataset_dir)
    df = pd.read_csv(path)
    if "dataset" not in df.columns:
        df["dataset"] = dataset_label
    if "dataset_dir" not in df.columns:
        df["dataset_dir"] = dataset_dir
    if "seed" not in df.columns:
        df["seed"] = seed_by_dataset.get(dataset_dir, pd.NA)
    df["source_csv"] = str(path)
    return df


def discover_strategy_summaries(results_root: Path, sensor_subdir: str) -> list[Path]:
    pattern = f"*/inverse_diagnostics/{sensor_subdir}/sensor_placement_strategy_summary.csv"
    return sorted(results_root.glob(pattern))


def load_inputs(args: argparse.Namespace) -> pd.DataFrame:
    seed_by_dataset = manifest_seed_map(args.results_root)
    paths = [Path(path) for path in args.input_csv] if args.input_csv else discover_strategy_summaries(args.results_root, args.sensor_subdir)
    if not paths:
        raise RuntimeError(f"No strategy-summary CSVs found under {args.results_root}")
    frames = [load_strategy_csv(path, seed_by_dataset) for path in paths]
    return pd.concat(frames, ignore_index=True)


def write_summary(output_dir: Path, ranking: pd.DataFrame, source_rows: pd.DataFrame) -> Path:
    path = output_dir / "fair_sensor_placement_benchmark_summary.md"
    groups = ranking[["dataset", "sensor_count", "measurement_mode", "model"]].drop_duplicates()
    lines = [
        "# Fair Sensor-Placement Benchmark",
        "",
        "This ranking is deployable-only by default: `diagnostic_ambiguity_targeted` and `diagnostic_oracle` rows are excluded.",
        "",
        "Rows are ranked only within the same dataset, sensor count, measurement mode, and model. Clean rows are not compared against scenario-noisy rows.",
        "",
        f"- Source rows loaded: `{len(source_rows)}`.",
        f"- Deployable ranking rows written: `{len(ranking)}`.",
        f"- Fair comparison groups: `{len(groups)}`.",
        "",
        "Ranking order: mean graph error ascending, within-2-hop accuracy descending when available, Top-3 and Top-5 shortlist success descending, geographic error ascending when available, and residual norm only as a diagnostic tiebreaker.",
    ]
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return path


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.ArgumentDefaultsHelpFormatter)
    parser.add_argument("--results-root", type=Path, default=DEFAULT_RESULTS_ROOT)
    parser.add_argument("--sensor-subdir", default=DEFAULT_SENSOR_SUBDIR)
    parser.add_argument("--input-csv", nargs="*", default=None, help="Explicit strategy-summary CSV(s); overrides discovery.")
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT_DIR)
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    args.output_dir.mkdir(parents=True, exist_ok=True)
    rows = load_inputs(args)
    rows.to_csv(args.output_dir / "source_sensor_placement_rows.csv", index=False)
    ranking = write_deployable_ranking(rows, args.output_dir / "deployable_ranking.csv")
    report = write_summary(args.output_dir, ranking, rows)
    print(f"Wrote fair deployable ranking to {args.output_dir / 'deployable_ranking.csv'}")
    print(f"Report: {report}")


if __name__ == "__main__":
    main()
