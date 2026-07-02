#!/usr/bin/env python3
"""Analyze finite-difference sensitivity stability across epsilon values."""

from __future__ import annotations

import argparse
import csv
import json
import math
import os
import sys
from collections import deque
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
os.environ.setdefault("MPLCONFIGDIR", "/private/tmp/p4p-matplotlib-cache")
sys.path.insert(0, str(ROOT / "forward-model-refined"))

from core.sensitivity import SensitivityAnalyzer  # noqa: E402
from core.solver import HydraulicSolver  # noqa: E402
from utils.loaders import load_network_from_json  # noqa: E402


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Recompute sensitivity matrices across finite-difference epsilons."
    )
    parser.add_argument(
        "--datasets",
        nargs="+",
        default=[
            "data/current/titahi_bay_gloaming_hill_n45_sensors12",
            "data/current/titahi_bay_gloaming_hill_n60_sensors12",
        ],
        help="Dataset folders containing network.json and a scenario folder.",
    )
    parser.add_argument("--scenario-name", default="scenario_2leaks")
    parser.add_argument(
        "--epsilons",
        nargs="+",
        type=float,
        default=[1e-7, 1e-6, 1e-5, 1e-4, 1e-3],
    )
    parser.add_argument(
        "--output-dir",
        default="results/current/sensitivity_epsilon_stability",
    )
    parser.add_argument(
        "--demand-source",
        choices=["network", "scenario-train"],
        default="network",
        help="Use network.json demands by default to validate current cached A matrices.",
    )
    parser.add_argument("--solver-tolerance", type=float, default=1e-6)
    parser.add_argument("--method", choices=["forward", "central"], default="forward")
    parser.add_argument("--top-k-pairs", type=int, default=20)
    return parser.parse_args()


def relpath(path: Path) -> str:
    try:
        return str(path.resolve().relative_to(ROOT))
    except ValueError:
        return str(path)


def read_json_optional(path: Path) -> dict:
    if not path.exists():
        return {}
    return json.loads(path.read_text(encoding="utf-8"))


def load_scenario_demands(scenario_dir: Path, num_nodes: int) -> np.ndarray | None:
    train_csv = scenario_dir / "train.csv"
    if not train_csv.exists():
        return None
    with train_csv.open("r", newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        try:
            row = next(reader)
        except StopIteration:
            return None

    demand_cols = [f"demand_{idx}" for idx in range(num_nodes)]
    if not all(col in row for col in demand_cols):
        return None
    return np.array([float(row[col]) for col in demand_cols], dtype=float)


def load_sensor_nodes(dataset_dir: Path, scenario_dir: Path, network_path: Path, num_nodes: int) -> list[int]:
    scenario_metadata = read_json_optional(scenario_dir / "metadata.json")
    if scenario_metadata.get("sensor_nodes"):
        return [int(node) for node in scenario_metadata["sensor_nodes"]]

    raw = read_json_optional(network_path)
    metadata_nodes = raw.get("metadata", {}).get("sensor_nodes", [])
    if metadata_nodes:
        return [int(node) for node in metadata_nodes]

    typed_sensor_nodes = []
    for node in raw.get("nodes", []):
        if isinstance(node, dict) and str(node.get("type", "")).lower() == "sensor":
            typed_sensor_nodes.append(int(node["id"]))
    if typed_sensor_nodes:
        return typed_sensor_nodes

    return list(range(num_nodes))


def load_graph_details(network_path: Path) -> tuple[dict[int, set[int]], dict[int, tuple[float, float]]]:
    raw = read_json_optional(network_path)
    nodes = [int(node["id"]) if isinstance(node, dict) else int(node) for node in raw.get("nodes", [])]
    adjacency = {node: set() for node in nodes}
    xy = {}
    for idx, node in enumerate(raw.get("nodes", [])):
        if isinstance(node, dict):
            node_id = int(node["id"])
            if "x" in node and "y" in node:
                xy[node_id] = (float(node["x"]), float(node["y"]))
            elif "lon" in node and "lat" in node:
                xy[node_id] = (float(node["lon"]), float(node["lat"]))
        else:
            xy[int(node)] = (float(idx), 0.0)

    for edge in raw.get("edges", []):
        if isinstance(edge, dict):
            src = int(edge["source"])
            tgt = int(edge["target"])
        else:
            src = int(edge[0])
            tgt = int(edge[1])
        adjacency.setdefault(src, set()).add(tgt)
        adjacency.setdefault(tgt, set()).add(src)
    return adjacency, xy


def graph_distance_hops(adjacency: dict[int, set[int]], start: int, target: int) -> int | None:
    if start not in adjacency or target not in adjacency:
        return None
    if start == target:
        return 0
    visited = {start}
    queue = deque([(start, 0)])
    while queue:
        node, dist = queue.popleft()
        for neighbor in adjacency[node]:
            if neighbor == target:
                return dist + 1
            if neighbor not in visited:
                visited.add(neighbor)
                queue.append((neighbor, dist + 1))
    return None


def geographic_distance_m(xy: dict[int, tuple[float, float]], node_i: int, node_j: int) -> float | None:
    if node_i not in xy or node_j not in xy:
        return None
    a = np.array(xy[node_i], dtype=float)
    b = np.array(xy[node_j], dtype=float)
    return float(np.linalg.norm(a - b))


def effective_rank(singular_values: np.ndarray) -> float:
    values = np.asarray(singular_values, dtype=float)
    total = float(np.sum(values))
    if total <= 0.0 or not np.isfinite(total):
        return 0.0
    p = values / total
    p = p[p > 0.0]
    return float(np.exp(-np.sum(p * np.log(p))))


def condition_number(singular_values: np.ndarray) -> float:
    values = np.asarray(singular_values, dtype=float)
    values = values[np.isfinite(values)]
    if values.size == 0:
        return float("nan")
    max_s = float(np.max(values))
    min_s = float(np.min(values))
    if min_s <= 1e-12:
        return float("inf")
    return max_s / min_s


def top_correlated_pairs(
    A: np.ndarray,
    node_ids: list[int],
    adjacency: dict[int, set[int]],
    xy: dict[int, tuple[float, float]],
    limit: int,
) -> list[dict[str, object]]:
    rows = []
    num_nodes = A.shape[1]
    centered = A - np.mean(A, axis=0, keepdims=True)
    norms = np.linalg.norm(centered, axis=0)
    for i in range(num_nodes):
        if norms[i] <= 1e-12:
            continue
        for j in range(i + 1, num_nodes):
            if norms[j] <= 1e-12:
                continue
            corr = float(np.dot(centered[:, i], centered[:, j]) / (norms[i] * norms[j]))
            if not np.isfinite(corr):
                continue
            node_i = int(node_ids[i])
            node_j = int(node_ids[j])
            rows.append(
                {
                    "node_i": node_i,
                    "node_j": node_j,
                    "correlation": corr,
                    "distance_hops": graph_distance_hops(adjacency, node_i, node_j),
                    "geographic_distance_m": geographic_distance_m(xy, node_i, node_j),
                }
            )
    rows.sort(key=lambda row: abs(float(row["correlation"])), reverse=True)
    return rows[:limit]


def write_csv(path: Path, rows: list[dict[str, object]], fieldnames: list[str]) -> None:
    with path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        for row in rows:
            writer.writerow({key: row.get(key) for key in fieldnames})


def summarize_stability(dataset_results: dict[str, dict[str, object]], epsilons: list[float]) -> str:
    lines = [
        "# Sensitivity Epsilon Stability Summary",
        "",
        f"Generated: {datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace('+00:00', 'Z')}",
        "",
    ]
    for dataset, payload in dataset_results.items():
        rows = payload["summary_rows"]
        A_by_eps = payload["A_by_eps"]
        top_pairs_by_eps = payload["top_pairs_by_eps"]
        lines.extend([f"## {dataset}", ""])
        ref_eps = 1e-5
        if ref_eps not in A_by_eps:
            lines.append("- epsilon = 1e-5 was not evaluated successfully.")
            lines.append("")
            continue

        sorted_available = sorted(A_by_eps)
        ref_A = A_by_eps[ref_eps]
        ref_norm = max(float(np.linalg.norm(ref_A)), 1e-12)
        ref_index = sorted_available.index(ref_eps)
        neighbor_eps = []
        if ref_index > 0:
            neighbor_eps.append(sorted_available[ref_index - 1])
        if ref_index + 1 < len(sorted_available):
            neighbor_eps.append(sorted_available[ref_index + 1])

        rel_diffs = {
            eps: float(np.linalg.norm(A_by_eps[eps] - ref_A) / ref_norm)
            for eps in neighbor_eps
        }
        max_neighbor_diff = max(rel_diffs.values()) if rel_diffs else float("nan")
        failed_columns = sum(int(row["failed_columns"]) for row in rows)

        cond_values = [float(row["condition_number"]) for row in rows if np.isfinite(float(row["condition_number"]))]
        eff_values = [float(row["effective_rank"]) for row in rows]
        material_condition_change = False
        if len(cond_values) >= 2 and min(cond_values) > 0:
            material_condition_change = (math.log10(max(cond_values)) - math.log10(min(cond_values))) > 0.5
        material_eff_rank_change = False
        if len(eff_values) >= 2 and max(eff_values) > 0:
            material_eff_rank_change = (max(eff_values) - min(eff_values)) / max(eff_values) > 0.10

        ref_pairs = {
            tuple(sorted((int(row["node_i"]), int(row["node_j"]))))
            for row in top_pairs_by_eps.get(ref_eps, [])[:10]
        }
        overlaps = []
        for eps, pairs in top_pairs_by_eps.items():
            if eps == ref_eps or not ref_pairs:
                continue
            pair_set = {tuple(sorted((int(row["node_i"]), int(row["node_j"])))) for row in pairs[:10]}
            overlaps.append(len(ref_pairs & pair_set) / len(ref_pairs))
        mean_overlap = float(np.mean(overlaps)) if overlaps else float("nan")

        appears_stable = (
            failed_columns == 0
            and rel_diffs
            and max_neighbor_diff < 0.05
            and not material_eff_rank_change
        )
        condition_text = "materially changed" if material_condition_change else "did not materially change"
        rank_text = "materially changed" if material_eff_rank_change else "did not materially change"
        pair_text = (
            "not enough pairs to assess"
            if not np.isfinite(mean_overlap)
            else f"mean top-10 overlap versus epsilon 1e-5 was {mean_overlap:.2f}"
        )
        defensible_text = (
            "Current finite-difference sensitivity assumptions look defensible for this diagnostic run."
            if appears_stable
            else "Current sensitivity assumptions need caution for this diagnostic run; inspect the CSV diagnostics before using this dataset for claims."
        )

        diff_text = ", ".join(f"{eps:g}: {diff:.3g}" for eps, diff in rel_diffs.items())
        lines.extend(
            [
                f"- epsilon = 1e-5 appears stable: {'yes' if appears_stable else 'no'}",
                f"- Relative A differences versus neighboring epsilons: {diff_text or 'not available'}",
                f"- Condition number {condition_text} across evaluated epsilons.",
                f"- Effective rank {rank_text} across evaluated epsilons.",
                f"- Top correlated node-pair persistence: {pair_text}.",
                f"- Hydraulic finite-difference column failures recorded: {failed_columns}.",
                f"- Assessment: {defensible_text}",
                "",
            ]
        )
    return "\n".join(lines) + "\n"


def analyze_dataset(dataset_dir: Path, args: argparse.Namespace) -> dict[str, object]:
    dataset_dir = dataset_dir.resolve()
    dataset_label = relpath(dataset_dir)
    scenario_dir = dataset_dir / args.scenario_name
    network_path = dataset_dir / "network.json"
    if not network_path.exists():
        raise FileNotFoundError(f"Missing network.json for dataset {dataset_dir}")
    if not scenario_dir.exists():
        raise FileNotFoundError(f"Missing scenario folder {scenario_dir}")

    network = load_network_from_json(str(network_path))
    validation_notes = []
    try:
        network.validate(source_node=0, require_connected=True)
    except ValueError as exc:
        validation_notes.append(str(exc))

    if args.demand_source == "scenario-train":
        demands = load_scenario_demands(scenario_dir, network.num_nodes)
        if demands is None:
            demands = np.asarray(network.demands, dtype=float)
            validation_notes.append("using network.demands; scenario train.csv demands unavailable")
    else:
        demands = np.asarray(network.demands, dtype=float)

    sensor_nodes = load_sensor_nodes(dataset_dir, scenario_dir, network_path, network.num_nodes)
    adjacency, xy = load_graph_details(network_path)
    node_ids = [int(node) for node in network.nodes]

    summary_rows = []
    singular_rows = []
    column_norm_rows = []
    top_pair_rows = []
    solver_failure_rows = []
    A_by_eps = {}
    top_pairs_by_eps = {}

    for epsilon in args.epsilons:
        notes = list(validation_notes)
        try:
            solver = HydraulicSolver(network, tolerance=args.solver_tolerance)
            analyzer = SensitivityAnalyzer(solver, epsilon=float(epsilon), method=args.method)
            result = analyzer.compute_A(demands, sensor_nodes=sensor_nodes)
            A = np.asarray(result["A"], dtype=float)
            A_by_eps[float(epsilon)] = A

            singular_values = np.linalg.svd(A, compute_uv=False)
            col_norms = np.linalg.norm(A, axis=0)
            failed_columns = [int(node) for node in result.get("failed_columns", [])]
            if not result["baseline_solution"].get("converged", False):
                notes.append("baseline solve did not converge")
            if failed_columns:
                notes.append("failed sensitivity columns: " + ",".join(str(node) for node in failed_columns))
            for diagnostic in result.get("column_diagnostics", []):
                if diagnostic.get("converged", False):
                    continue
                solver_failure_rows.append(
                    {
                        "dataset": dataset_label,
                        "epsilon": float(epsilon),
                        "node": int(diagnostic.get("node", -1)),
                        "method": diagnostic.get("method", ""),
                        "residual": float(diagnostic.get("residual", np.nan)),
                        "iterations": int(diagnostic.get("iterations", 0)),
                    }
                )

            row = {
                "dataset": dataset_label,
                "epsilon": float(epsilon),
                "num_nodes": int(network.num_nodes),
                "num_sensors": int(len(sensor_nodes)),
                "rank": int(np.linalg.matrix_rank(A)),
                "effective_rank": effective_rank(singular_values),
                "condition_number": condition_number(singular_values),
                "min_singular_value": float(np.min(singular_values)) if singular_values.size else float("nan"),
                "max_singular_value": float(np.max(singular_values)) if singular_values.size else float("nan"),
                "median_column_norm": float(np.median(col_norms)) if col_norms.size else float("nan"),
                "max_column_norm": float(np.max(col_norms)) if col_norms.size else float("nan"),
                "source_column_norm": float(col_norms[0]) if col_norms.size else float("nan"),
                "converged_columns": int(sum(bool(v) for v in result.get("column_converged", []))),
                "failed_columns": int(len(failed_columns)),
                "notes": "; ".join(notes) if notes else "ok",
            }
            summary_rows.append(row)

            for idx, value in enumerate(singular_values):
                singular_rows.append(
                    {
                        "dataset": dataset_label,
                        "epsilon": float(epsilon),
                        "singular_index": idx,
                        "singular_value": float(value),
                    }
                )
            for idx, value in enumerate(col_norms):
                column_norm_rows.append(
                    {
                        "dataset": dataset_label,
                        "epsilon": float(epsilon),
                        "node": int(node_ids[idx]),
                        "column_norm": float(value),
                        "is_source": int(idx == 0),
                    }
                )

            pairs = top_correlated_pairs(A, node_ids, adjacency, xy, args.top_k_pairs)
            top_pairs_by_eps[float(epsilon)] = pairs
            for pair in pairs:
                top_pair_rows.append({"dataset": dataset_label, "epsilon": float(epsilon), **pair})
        except Exception as exc:
            summary_rows.append(
                {
                    "dataset": dataset_label,
                    "epsilon": float(epsilon),
                    "num_nodes": int(network.num_nodes),
                    "num_sensors": int(len(sensor_nodes)),
                    "rank": 0,
                    "effective_rank": float("nan"),
                    "condition_number": float("nan"),
                    "min_singular_value": float("nan"),
                    "max_singular_value": float("nan"),
                    "median_column_norm": float("nan"),
                    "max_column_norm": float("nan"),
                    "source_column_norm": float("nan"),
                    "converged_columns": 0,
                    "failed_columns": int(network.num_nodes),
                    "notes": "; ".join(notes + [f"error: {exc}"]),
                }
            )

    return {
        "summary_rows": summary_rows,
        "singular_rows": singular_rows,
        "column_norm_rows": column_norm_rows,
        "top_pair_rows": top_pair_rows,
        "solver_failure_rows": solver_failure_rows,
        "A_by_eps": A_by_eps,
        "top_pairs_by_eps": top_pairs_by_eps,
    }


def main() -> None:
    args = parse_args()
    output_dir = Path(args.output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    all_summary_rows = []
    all_singular_rows = []
    all_column_norm_rows = []
    all_top_pair_rows = []
    all_solver_failure_rows = []
    dataset_results = {}

    for dataset in args.datasets:
        result = analyze_dataset(Path(dataset), args)
        dataset_label = result["summary_rows"][0]["dataset"] if result["summary_rows"] else str(dataset)
        dataset_results[dataset_label] = result
        all_summary_rows.extend(result["summary_rows"])
        all_singular_rows.extend(result["singular_rows"])
        all_column_norm_rows.extend(result["column_norm_rows"])
        all_top_pair_rows.extend(result["top_pair_rows"])
        all_solver_failure_rows.extend(result["solver_failure_rows"])

    write_csv(
        output_dir / "summary.csv",
        all_summary_rows,
        [
            "dataset",
            "epsilon",
            "num_nodes",
            "num_sensors",
            "rank",
            "effective_rank",
            "condition_number",
            "min_singular_value",
            "max_singular_value",
            "median_column_norm",
            "max_column_norm",
            "source_column_norm",
            "converged_columns",
            "failed_columns",
            "notes",
        ],
    )
    write_csv(
        output_dir / "singular_values.csv",
        all_singular_rows,
        ["dataset", "epsilon", "singular_index", "singular_value"],
    )
    write_csv(
        output_dir / "column_norms.csv",
        all_column_norm_rows,
        ["dataset", "epsilon", "node", "column_norm", "is_source"],
    )
    write_csv(
        output_dir / "top_correlated_pairs.csv",
        all_top_pair_rows,
        ["dataset", "epsilon", "node_i", "node_j", "correlation", "distance_hops", "geographic_distance_m"],
    )
    write_csv(
        output_dir / "solver_failures.csv",
        all_solver_failure_rows,
        ["dataset", "epsilon", "node", "method", "residual", "iterations"],
    )
    (output_dir / "epsilon_stability_summary.md").write_text(
        summarize_stability(dataset_results, [float(eps) for eps in args.epsilons]),
        encoding="utf-8",
    )

    print(f"Wrote sensitivity epsilon stability diagnostics to {output_dir}")


if __name__ == "__main__":
    main()
