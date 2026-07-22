#!/usr/bin/env python3
"""Generate and analyse one full scenario per node/sensor-count pair."""

from __future__ import annotations

import argparse
import csv
import json
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
DEFAULT_VERSION = "sensor_density_full_scenario_grid_v1"
SENSOR_SUBDIR = "sensor_density_grid_v1"
DEFAULT_SEED = 20260606


@dataclass(frozen=True)
class GridNodePlan:
    node_count: int
    sensor_counts: tuple[int, ...]
    leak_candidate_count: int
    seed: int = DEFAULT_SEED


@dataclass(frozen=True)
class GridCase:
    node_count: int
    sensor_count: int
    leak_candidate_count: int
    seed: int

    @property
    def dataset_name(self) -> str:
        return f"titahi_bay_gloaming_hill_n{self.node_count}_sensors{self.sensor_count}"


GRID_PLAN: dict[int, GridNodePlan] = {
    45: GridNodePlan(45, (6, 8, 12, 15), 15),
    60: GridNodePlan(60, (8, 12, 16), 16),
    75: GridNodePlan(75, (10, 15, 20), 20),
    100: GridNodePlan(100, (12, 20, 25), 25),
    150: GridNodePlan(150, (18, 30, 36), 36, seed=20260609),
    200: GridNodePlan(200, (24, 40, 50), 50),
    300: GridNodePlan(300, (36, 60, 75), 75),
    770: GridNodePlan(770, (90, 150, 190), 190),
}

PHASE_NODES = {
    "smoke": (45,),
    "main": (45, 60, 75, 100, 150),
    "optional": (45, 60, 75, 100, 150, 200, 300),
    "stress": (45, 60, 75, 100, 150, 200, 300, 770),
}


def parse_ints(text: str) -> tuple[int, ...]:
    return tuple(int(item.strip()) for item in text.split(",") if item.strip())


def parse_node_sensor_pairs(text: str) -> set[tuple[int, int]]:
    pairs: set[tuple[int, int]] = set()
    for item in text.split(","):
        item = item.strip()
        if not item:
            continue
        if ":" not in item:
            raise ValueError(f"Expected node:sensor pair, got {item!r}")
        node_text, sensor_text = item.split(":", 1)
        pairs.add((int(node_text), int(sensor_text)))
    return pairs


def iter_cases(args: argparse.Namespace) -> list[GridCase]:
    node_sizes = parse_ints(args.node_sizes) if args.node_sizes else PHASE_NODES[args.phase]
    selected_pairs = parse_node_sensor_pairs(args.node_sensor_pairs) if args.node_sensor_pairs else None
    cases: list[GridCase] = []
    for node_count in node_sizes:
        if node_count not in GRID_PLAN:
            raise ValueError(f"No full-scenario grid plan is defined for node size {node_count}.")
        plan = GRID_PLAN[node_count]
        for sensor_count in plan.sensor_counts:
            if selected_pairs and (node_count, sensor_count) not in selected_pairs:
                continue
            seed = plan.seed if args.use_case_seed_overrides else args.seed
            cases.append(GridCase(node_count, sensor_count, plan.leak_candidate_count, seed))
    if selected_pairs:
        found = {(case.node_count, case.sensor_count) for case in cases}
        missing = sorted(selected_pairs - found)
        if missing:
            raise ValueError(f"Requested node:sensor pair(s) are not in the selected phase/node plan: {missing}")
    if args.max_cases is not None:
        cases = cases[: max(0, int(args.max_cases))]
    return cases


def command_text(cmd: list[str]) -> str:
    return " ".join(cmd)


def run_or_print(cmd: list[str], dry_run: bool) -> None:
    print(command_text(cmd))
    if not dry_run:
        subprocess.run(cmd, cwd=ROOT, check=True)


def stage_status(marker: Path, force: bool) -> str:
    if force:
        return "forced"
    return "exists" if marker.exists() else "pending"


def build_network_command(case: GridCase, case_data: Path, args: argparse.Namespace) -> list[str]:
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
        str(case.sensor_count),
        "--seed",
        str(case.seed),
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


def build_scenario_command(case: GridCase, case_data: Path, args: argparse.Namespace) -> list[str]:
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
        str(case.sensor_count),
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
        str(case.seed),
    ]


def build_analysis_command(case: GridCase, case_data: Path, case_results: Path, args: argparse.Namespace) -> list[str]:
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
        str(case.sensor_count),
        "--placements",
        args.placements,
        "--random-repeats",
        str(args.random_repeats),
        "--sensor-models",
        args.sensor_models,
        "--sensor-measurement-modes",
        args.measurement_modes,
        "--seed",
        str(case.seed),
    ]


def network_seed(case_data: Path) -> str:
    network_path = case_data / "network.json"
    if not network_path.exists():
        return ""
    try:
        payload = json.loads(network_path.read_text(encoding="utf-8"))
    except Exception:
        return ""
    return str(payload.get("metadata", {}).get("seed", ""))


def write_manifest(results_root: Path, rows: list[dict[str, str]]) -> None:
    results_root.mkdir(parents=True, exist_ok=True)
    csv_path = results_root / "scenario_grid_manifest.csv"
    json_path = results_root / "scenario_grid_manifest.json"
    fieldnames = [
        "dataset",
        "node_count",
        "sensor_count",
        "case_seed",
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
    parser.add_argument("--phase", choices=sorted(PHASE_NODES), default="main")
    parser.add_argument("--node-sizes", default=None, help="Comma-separated node-size override, for example 75,100")
    parser.add_argument("--node-sensor-pairs", default=None, help="Comma-separated node:sensor pairs, for example 45:6,75:10")
    parser.add_argument("--max-cases", type=int, default=None)
    parser.add_argument("--version", default=DEFAULT_VERSION)
    parser.add_argument("--data-root", type=Path, default=ROOT / "data" / "current" / DEFAULT_VERSION)
    parser.add_argument("--results-root", type=Path, default=ROOT / "results" / "current" / DEFAULT_VERSION)
    parser.add_argument(
        "--gis-snapshot-dir",
        type=Path,
        default=ROOT / "data" / "previous_generated" / "map_backed_titahi_bay_20260613" / "raw_gis",
    )
    parser.add_argument("--seed", type=int, default=DEFAULT_SEED)
    parser.add_argument("--use-case-seed-overrides", action=argparse.BooleanOptionalAction, default=True)
    parser.add_argument("--population", type=int, default=270)
    parser.add_argument("--train-samples", type=int, default=150)
    parser.add_argument("--test-samples", type=int, default=25)
    parser.add_argument("--noise-scale", type=float, default=1e-3)
    parser.add_argument("--epsilon", type=float, default=1e-5)
    parser.add_argument("--placements", default="current,random,degree,greedy_condition,greedy_rank,spread,ambiguity_node56,ambiguity_family_cover")
    parser.add_argument("--random-repeats", type=int, default=50)
    parser.add_argument("--sensor-models", default="nnls,ridge,tsvd_k8_clipped,ols_pinv_raw,ols_pinv_clipped")
    parser.add_argument("--measurement-modes", default="clean,synthetic_noise,scenario_noisy")
    parser.add_argument("--skip-generate", action="store_true")
    parser.add_argument("--skip-scenario", action="store_true")
    parser.add_argument("--skip-analysis", action="store_true")
    parser.add_argument("--force", action="store_true")
    parser.add_argument("--dry-run", action="store_true")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    if args.version != DEFAULT_VERSION and args.data_root == ROOT / "data" / "current" / DEFAULT_VERSION:
        args.data_root = ROOT / "data" / "current" / args.version
    if args.version != DEFAULT_VERSION and args.results_root == ROOT / "results" / "current" / DEFAULT_VERSION:
        args.results_root = ROOT / "results" / "current" / args.version

    cases = iter_cases(args)
    if not cases:
        raise ValueError("No full-scenario grid cases selected.")

    args.data_root.mkdir(parents=True, exist_ok=True)
    args.results_root.mkdir(parents=True, exist_ok=True)

    manifest_rows: list[dict[str, str]] = []
    for case in cases:
        case_data = args.data_root / case.dataset_name
        case_results = args.results_root / case.dataset_name
        network_marker = case_data / "network.json"
        scenario_marker = case_data / "scenario_2leaks" / "sensitivity_A.npy"
        analysis_marker = case_results / "inverse_diagnostics" / SENSOR_SUBDIR / "sensor_placement_strategy_summary.csv"

        network_stage = stage_status(network_marker, args.force)
        scenario_stage = stage_status(scenario_marker, args.force)
        analysis_stage = stage_status(analysis_marker, args.force)

        if not args.skip_generate and (args.force or not network_marker.exists()):
            run_or_print(build_network_command(case, case_data, args), args.dry_run)
            network_stage = "run" if not args.dry_run else "dry_run"
        if not args.skip_scenario and (args.force or not scenario_marker.exists()):
            run_or_print(build_scenario_command(case, case_data, args), args.dry_run)
            scenario_stage = "run" if not args.dry_run else "dry_run"
        if not args.skip_analysis and (args.force or not analysis_marker.exists()):
            run_or_print(build_analysis_command(case, case_data, case_results, args), args.dry_run)
            analysis_stage = "run" if not args.dry_run else "dry_run"

        manifest_rows.append(
            {
                "dataset": case.dataset_name,
                "node_count": str(case.node_count),
                "sensor_count": str(case.sensor_count),
                "case_seed": str(case.seed),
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
        print(f"Wrote manifest to {args.results_root / 'scenario_grid_manifest.csv'}")


if __name__ == "__main__":
    main()
