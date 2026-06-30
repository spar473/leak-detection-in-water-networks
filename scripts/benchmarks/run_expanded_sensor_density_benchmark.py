#!/usr/bin/env python3
"""Run the expanded node/sensor-density benchmark phase.

The runner keeps generated datasets and result artifacts under versioned
directories so the stabilized historical outputs remain untouched.
"""

from __future__ import annotations

import argparse
import csv
import json
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
DEFAULT_VERSION = "expanded_sensor_density_benchmark_v1"
SENSOR_SUBDIR = "sensor_density_sweep_v1"
SEED = 20260606


@dataclass(frozen=True)
class BenchmarkCase:
    node_count: int
    reference_sensors: int
    sensor_counts: tuple[int, ...]
    leak_candidate_count: int
    existing_dataset: str | None = None

    @property
    def dataset_name(self) -> str:
        return f"titahi_bay_gloaming_hill_n{self.node_count}_sensors{self.reference_sensors}"


CASE_PLAN: dict[int, BenchmarkCase] = {
    45: BenchmarkCase(45, 12, (6, 8, 12, 15), 15, "titahi_bay_gloaming_hill_n45_sensors12"),
    60: BenchmarkCase(60, 12, (8, 12, 16), 16, "titahi_bay_gloaming_hill_n60_sensors12"),
    75: BenchmarkCase(75, 15, (10, 15, 20), 20),
    100: BenchmarkCase(100, 20, (12, 20, 25), 25),
    150: BenchmarkCase(150, 30, (18, 30, 36), 36),
    200: BenchmarkCase(200, 40, (24, 40, 50), 50),
    300: BenchmarkCase(300, 60, (36, 60, 75), 75),
    770: BenchmarkCase(770, 150, (90, 150, 190), 190),
}

PHASE_NODES = {
    "smoke": (75,),
    "main": (45, 60, 75, 100, 150),
    "optional": (45, 60, 75, 100, 150, 200, 300),
    "stress": (45, 60, 75, 100, 150, 200, 300, 770),
}


def parse_ints(text: str) -> tuple[int, ...]:
    return tuple(int(item.strip()) for item in text.split(",") if item.strip())


def default_sensor_counts(case: BenchmarkCase, phase: str) -> tuple[int, ...]:
    if phase == "smoke" and case.node_count == 75:
        return (10, 15)
    return case.sensor_counts


def command_text(cmd: list[str]) -> str:
    return " ".join(cmd)


def run_or_print(cmd: list[str], dry_run: bool) -> None:
    print(command_text(cmd))
    if not dry_run:
        subprocess.run(cmd, cwd=ROOT, check=True)


def resolve_case_data_dir(case: BenchmarkCase, data_root: Path, reuse_existing: bool) -> Path:
    if reuse_existing and case.existing_dataset:
        existing = ROOT / "data" / "current" / case.existing_dataset
        if existing.exists():
            return existing
    return data_root / case.dataset_name


def is_reused_baseline_data_dir(case: BenchmarkCase, case_data: Path) -> bool:
    if not case.existing_dataset:
        return False
    return case_data.resolve() == (ROOT / "data" / "current" / case.existing_dataset).resolve()


def validate_reused_baseline_stages(
    case: BenchmarkCase,
    case_data: Path,
    network_marker: Path,
    scenario_marker: Path,
    args: argparse.Namespace,
) -> None:
    """Keep historical baseline datasets read-only when they are reused."""
    if not is_reused_baseline_data_dir(case, case_data):
        return
    wants_generate = not args.skip_generate and (args.force or not network_marker.exists())
    wants_scenario = not args.skip_scenario and (args.force or not scenario_marker.exists())
    if not (wants_generate or wants_scenario):
        return
    blocked = []
    if wants_generate:
        blocked.append("network generation")
    if wants_scenario:
        blocked.append("scenario generation")
    blocked_text = " and ".join(blocked)
    raise RuntimeError(
        f"Refusing {blocked_text} inside reused baseline data directory {case_data}. "
        "Use --skip-generate --skip-scenario when forcing analysis on reused baselines, "
        "or pass --no-reuse-existing-baselines to create versioned copies."
    )


def build_network_command(case: BenchmarkCase, case_data: Path, args: argparse.Namespace) -> list[str]:
    return [
        sys.executable,
        "scripts/generate_realistic_map_network.py",
        "--data-source",
        "local-gis-snapshot",
        "--gis-snapshot-dir",
        str(args.gis_snapshot_dir),
        "--target-nodes",
        str(case.node_count),
        "--sensor-count",
        str(case.reference_sensors),
        "--seed",
        str(args.seed),
        "--population",
        str(args.population),
        "--leak-candidate-count",
        str(case.leak_candidate_count),
        "--true-leak-count",
        "2",
        "--target-leakage-fraction",
        "0.08",
        "--candidate-leak-rate-min-lps",
        "0.002",
        "--candidate-leak-rate-median-lps",
        "0.018",
        "--candidate-leak-rate-max-lps",
        "0.08",
        "--output-dir",
        str(case_data),
    ]


def build_scenario_command(case: BenchmarkCase, case_data: Path, args: argparse.Namespace) -> list[str]:
    return [
        sys.executable,
        "data/real_life_like/generate_scenario_from_real.py",
        "--real-folder",
        str(case_data),
        "--out-dir",
        str(case_data / "scenario_2leaks"),
        "--train-samples",
        str(args.train_samples),
        "--test-samples",
        str(args.test_samples),
        "--leak-count",
        "2",
        "--noise-scale",
        str(args.noise_scale),
        "--sensor-count",
        str(case.reference_sensors),
        "--sensor-placement",
        "network",
        "--leak-source",
        "candidates",
        "--exclude-source",
        "--measurement-type",
        "residual",
        "--epsilon",
        str(args.epsilon),
        "--seed",
        str(args.seed),
    ]


def build_analysis_command(
    case: BenchmarkCase,
    case_data: Path,
    case_results: Path,
    sensor_counts: tuple[int, ...],
    args: argparse.Namespace,
) -> list[str]:
    return [
        sys.executable,
        "scripts/run_research_analysis_suite.py",
        "--network",
        str(case_data / "network.json"),
        "--scenario-dir",
        str(case_data / "scenario_2leaks"),
        "--output-dir",
        str(case_results / "inverse_diagnostics"),
        "--only",
        "sensor",
        "--sensor-output-subdir",
        SENSOR_SUBDIR,
        "--sensor-counts",
        ",".join(str(count) for count in sensor_counts),
        "--placements",
        args.placements,
        "--random-repeats",
        str(args.random_repeats),
        "--sensor-models",
        args.sensor_models,
        "--sensor-measurement-modes",
        args.measurement_modes,
        "--seed",
        str(args.seed),
    ]


def stage_status(marker: Path, force: bool) -> str:
    if force:
        return "forced"
    return "exists" if marker.exists() else "pending"


def network_seed(case_data: Path) -> str:
    network_path = case_data / "network.json"
    if not network_path.exists():
        return ""
    try:
        payload = json.loads(network_path.read_text(encoding="utf-8"))
    except Exception:
        return ""
    seed = payload.get("metadata", {}).get("seed", "")
    return str(seed)


def write_manifest(results_root: Path, rows: list[dict[str, str]]) -> None:
    results_root.mkdir(parents=True, exist_ok=True)
    csv_path = results_root / "benchmark_manifest.csv"
    json_path = results_root / "benchmark_manifest.json"
    fieldnames = [
        "dataset",
        "node_count",
        "reference_sensors",
        "sensor_counts",
        "run_seed",
        "network_seed",
        "data_dir",
        "results_dir",
        "network_stage",
        "scenario_stage",
        "analysis_stage",
    ]
    with open(csv_path, "w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)
    json_path.write_text(json.dumps(rows, indent=2) + "\n", encoding="utf-8")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.ArgumentDefaultsHelpFormatter)
    parser.add_argument("--phase", choices=sorted(PHASE_NODES), default="smoke")
    parser.add_argument("--node-sizes", default=None, help="Comma-separated override, for example 75,100")
    parser.add_argument("--version", default=DEFAULT_VERSION)
    parser.add_argument("--data-root", type=Path, default=ROOT / "data" / "current" / DEFAULT_VERSION)
    parser.add_argument("--results-root", type=Path, default=ROOT / "results" / "current" / DEFAULT_VERSION)
    parser.add_argument(
        "--gis-snapshot-dir",
        type=Path,
        default=ROOT / "data" / "previous_generated" / "map_backed_titahi_bay_20260613" / "raw_gis",
    )
    parser.add_argument("--reuse-existing-baselines", action=argparse.BooleanOptionalAction, default=True)
    parser.add_argument("--skip-generate", action="store_true")
    parser.add_argument("--skip-scenario", action="store_true")
    parser.add_argument("--skip-analysis", action="store_true")
    parser.add_argument("--force", action="store_true")
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--seed", type=int, default=SEED)
    parser.add_argument("--population", type=int, default=270)
    parser.add_argument("--train-samples", type=int, default=150)
    parser.add_argument("--test-samples", type=int, default=25)
    parser.add_argument("--noise-scale", type=float, default=1e-3)
    parser.add_argument("--epsilon", type=float, default=1e-5)
    parser.add_argument("--placements", default="current,random,degree,greedy_condition,spread,ambiguity_family_cover")
    parser.add_argument("--random-repeats", type=int, default=3)
    parser.add_argument("--sensor-models", default="nnls,ridge")
    parser.add_argument("--measurement-modes", default="clean,synthetic_noise,scenario_noisy")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    if args.version != DEFAULT_VERSION and args.data_root == ROOT / "data" / "current" / DEFAULT_VERSION:
        args.data_root = ROOT / "data" / "current" / args.version
    if args.version != DEFAULT_VERSION and args.results_root == ROOT / "results" / "current" / DEFAULT_VERSION:
        args.results_root = ROOT / "results" / "current" / args.version

    node_sizes = parse_ints(args.node_sizes) if args.node_sizes else PHASE_NODES[args.phase]
    unknown = [node for node in node_sizes if node not in CASE_PLAN]
    if unknown:
        raise ValueError(f"No benchmark case is defined for node size(s): {unknown}")

    args.data_root.mkdir(parents=True, exist_ok=True)
    args.results_root.mkdir(parents=True, exist_ok=True)

    manifest_rows: list[dict[str, str]] = []
    for node_count in node_sizes:
        case = CASE_PLAN[node_count]
        sensor_counts = default_sensor_counts(case, args.phase)
        case_data = resolve_case_data_dir(case, args.data_root, args.reuse_existing_baselines)
        case_results = args.results_root / case.dataset_name
        network_marker = case_data / "network.json"
        scenario_marker = case_data / "scenario_2leaks" / "sensitivity_A.npy"
        analysis_marker = case_results / "inverse_diagnostics" / SENSOR_SUBDIR / "sensor_placement_strategy_summary.csv"

        network_stage = stage_status(network_marker, args.force)
        scenario_stage = stage_status(scenario_marker, args.force)
        analysis_stage = stage_status(analysis_marker, args.force)
        validate_reused_baseline_stages(case, case_data, network_marker, scenario_marker, args)

        if not args.skip_generate and (args.force or not network_marker.exists()):
            run_or_print(build_network_command(case, case_data, args), args.dry_run)
            network_stage = "run" if not args.dry_run else "dry_run"
        if not args.skip_scenario and (args.force or not scenario_marker.exists()):
            run_or_print(build_scenario_command(case, case_data, args), args.dry_run)
            scenario_stage = "run" if not args.dry_run else "dry_run"
        if not args.skip_analysis and (args.force or not analysis_marker.exists()):
            run_or_print(build_analysis_command(case, case_data, case_results, sensor_counts, args), args.dry_run)
            analysis_stage = "run" if not args.dry_run else "dry_run"

        manifest_rows.append(
            {
                "dataset": case.dataset_name,
                "node_count": str(case.node_count),
                "reference_sensors": str(case.reference_sensors),
                "sensor_counts": ",".join(str(count) for count in sensor_counts),
                "run_seed": str(args.seed),
                "network_seed": network_seed(case_data),
                "data_dir": str(case_data),
                "results_dir": str(case_results),
                "network_stage": network_stage,
                "scenario_stage": scenario_stage,
                "analysis_stage": analysis_stage,
            }
        )

    if not args.dry_run:
        write_manifest(args.results_root, manifest_rows)
        print(f"Wrote manifest to {args.results_root / 'benchmark_manifest.csv'}")


if __name__ == "__main__":
    main()
