#!/usr/bin/env python3
"""Run the preregistered Phase 4 graph-structured inverse comparison."""

from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import sys
from pathlib import Path
from time import perf_counter

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
for path in (ROOT, ROOT / "scripts"):
    if str(path) not in sys.path:
        sys.path.insert(0, str(path))

from research_pipeline.common import load_network_data  # noqa: E402
from research_pipeline.graph_structured_inverse import (  # noqa: E402
    combinatorial_laplacian,
    scaled_system,
    solution_spread,
    solve_graph_positive_ridge,
)

from scripts.build_evaluation_protocol import (  # noqa: E402
    aggregate_parameter_metrics,
    per_sample_parameter_metrics,
)
from scripts.run_phase3_cross_seed_validation import distance_context, load_partition  # noqa: E402

PROTOCOL_ID = "graph_structured_inverse_v1"
PROTOCOL = (
    ROOT
    / "docs"
    / "archive"
    / "frozen_validation"
    / "GRAPH_STRUCTURED_INVERSE_PROTOCOL.md"
)
SOURCE = ROOT / "results/next_phase/cross_seed_generalisation_v1"
DEFAULT_OUTPUT = ROOT / "results/next_phase/graph_structured_inverse_v1"
GRID = np.array([0.0, 1e-12, 3.1622776602e-11, 1e-9, 3.1622776602e-8, 1e-6, 3.1622776602e-5, 1e-3, 3.1622776602e-2, 1.0])
MODES = ("clean", "scenario_noisy")
SPACES = ("all_node", "candidate")


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    digest.update(path.read_bytes())
    return digest.hexdigest()


def dataset_paths(row: object) -> tuple[Path, Path]:
    dataset = SOURCE / str(row.dataset_dir)
    network = SOURCE / "networks" / f"seed_{int(row.seed)}" / f"n{int(row.network_size)}"
    return dataset, network


def load_view(dataset_dir: Path, role: str, mode: str, leak_view: str):
    matrix, truth, measurements = load_partition(dataset_dir, role, mode)
    if leak_view == "two_leak":
        return matrix, truth, measurements
    _, _, clean = load_partition(dataset_dir, role, "clean")
    noise = measurements - clean
    component_truth = []
    component_measurement = []
    for row_index, row in enumerate(truth):
        for node in np.flatnonzero(row > 0):
            component = np.zeros_like(row)
            component[node] = row[node]
            component_truth.append(component)
            component_measurement.append(matrix @ component + noise[row_index])
    return matrix, np.asarray(component_truth), np.asarray(component_measurement)


def space_context(matrix: np.ndarray, truth: np.ndarray, network_dir: Path, space: str):
    network = load_network_data(network_dir / "network.json")
    all_nodes = [node for node in network.nodes if node != 0]
    full_laplacian, _, radius = combinatorial_laplacian(network.graph, all_nodes)
    if space == "all_node":
        nodes = all_nodes
        indices = nodes
    else:
        candidates = pd.read_csv(network_dir / "leak_candidates.csv")
        nodes = sorted(set(candidates["node_index"].astype(int)) - {0})
        indices = nodes
    positions = [all_nodes.index(node) for node in nodes]
    laplacian = full_laplacian[np.ix_(positions, positions)]
    values, vectors = np.linalg.eigh(laplacian)
    values = np.where(values > 1e-12 * max(float(np.max(values)), 1.0), values, 0.0)
    square_root = np.diag(np.sqrt(values)) @ vectors.T
    return matrix[:, indices], truth[:, indices], nodes, laplacian, square_root, radius


def unconstrained_ridge(matrix: np.ndarray, y: np.ndarray, alpha: float) -> np.ndarray:
    matrix_s, y_s, _ = scaled_system(matrix, y)
    return np.linalg.pinv(matrix_s.T @ matrix_s + alpha * np.eye(matrix.shape[1])) @ matrix_s.T @ y_s


def solve(method: str, matrix: np.ndarray, y: np.ndarray, sqrt_l: np.ndarray, lam: float, gamma: float):
    if method == "ridge":
        started = perf_counter()
        prediction = unconstrained_ridge(matrix, y, lam)
        return prediction, True, perf_counter() - started, None
    result = solve_graph_positive_ridge(matrix, y, sqrt_l, lam, gamma)
    return result.x, result.success, result.elapsed_seconds, result.iterations


def evaluate_predictions(matrix, truth, measurements, predictions, nodes, graph_distances, geographic, laplacian, runtimes):
    full_truth = np.zeros((len(truth), graph_distances.shape[0]))
    full_prediction = np.zeros_like(full_truth)
    full_matrix = np.zeros((matrix.shape[0], graph_distances.shape[0]))
    full_truth[:, nodes] = truth
    full_prediction[:, nodes] = predictions
    full_matrix[:, nodes] = matrix
    metrics = per_sample_parameter_metrics(
        full_truth,
        full_prediction,
        measurements,
        full_matrix,
        graph_distances,
        geographic,
    )
    aggregate = aggregate_parameter_metrics(metrics)
    spreads = [solution_spread(row) for row in predictions]
    aggregate.update(
        {
            "mean_effective_support": float(np.mean([row["effective_support_size"] for row in spreads])),
            "mean_entropy": float(np.mean([row["normalised_entropy"] for row in spreads])),
            "mean_graph_roughness": float(np.mean([row @ laplacian @ row for row in predictions])),
            "mean_runtime_seconds": float(np.mean(runtimes)),
        }
    )
    return aggregate, metrics, spreads


def prepare(output: Path) -> None:
    if output.exists() and any(output.iterdir()):
        raise FileExistsError(f"Refusing to overwrite non-empty Phase 4 output: {output}")
    output.mkdir(parents=True)
    shutil.copy2(SOURCE / "dataset_manifest.csv", output / "dataset_manifest.csv")
    shutil.copy2(SOURCE / "scenario_manifest.csv", output / "scenario_manifest.csv")
    shutil.copy2(SOURCE / "network_manifest.csv", output / "phase3_network_manifest.csv")
    snapshot = {
        "protocol_id": PROTOCOL_ID,
        "status": "frozen_before_phase4_results",
        "parent_commit": "c9320bd6a15d17dca6d21f505f8db74ae90aa6a6",
        "protocol_sha256": sha256_file(PROTOCOL),
        "phase3_dataset_manifest_sha256": sha256_file(SOURCE / "dataset_manifest.csv"),
        "phase3_scenario_manifest_sha256": sha256_file(SOURCE / "scenario_manifest.csv"),
        "lambda_grid": GRID.tolist(),
        "gamma_grid": GRID.tolist(),
        "spaces": list(SPACES),
        "measurement_modes": list(MODES),
        "source_datasets": 40,
        "phase3_failed_networks_retained": 13,
    }
    (output / "protocol_snapshot.json").write_text(json.dumps(snapshot, indent=2, sort_keys=True) + "\n")
    rows = []
    for row in pd.read_csv(output / "dataset_manifest.csv").itertuples(index=False):
        _, network_dir = dataset_paths(row)
        network = load_network_data(network_dir / "network.json")
        nodes = [node for node in network.nodes if node != 0]
        laplacian, _, radius = combinatorial_laplacian(network.graph, nodes)
        rows.append(
            {
                "dataset_id": row.dataset_id,
                "nodes": len(nodes),
                "spectral_radius_raw": radius,
                "rank": int(np.linalg.matrix_rank(laplacian)),
                "finite": bool(np.isfinite(laplacian).all()),
            }
        )
    pd.DataFrame(rows).to_csv(output / "laplacian_manifest.csv", index=False)
    print(json.dumps({"status": "prepared", "datasets": 40, "laplacians": len(rows)}))


def calibrate(output: Path, leak_view: str = "two_leak") -> None:
    rows = []
    for dataset in pd.read_csv(output / "dataset_manifest.csv").itertuples(index=False):
        dataset_dir, network_dir = dataset_paths(dataset)
        graph_distances, geographic = distance_context(network_dir / "network.json")
        for mode in MODES:
            matrix, truth_full, measurements = load_view(dataset_dir, "calibration", mode, leak_view)
            for space in SPACES:
                A, truth, nodes, laplacian, sqrt_l, _ = space_context(matrix, truth_full, network_dir, space)
                configurations = [("nnls", 0.0, 0.0)]
                configurations += [("ridge", float(lam), 0.0) for lam in GRID]
                configurations += [("positive_ridge", float(lam), 0.0) for lam in GRID]
                configurations += [("graph_positive_ridge", float(lam), float(gamma)) for lam in GRID for gamma in GRID[1:]]
                for method, lam, gamma in configurations:
                    predictions, runtimes, successes = [], [], []
                    for y in measurements:
                        x, success, runtime, _ = solve(method, A, y, sqrt_l, lam, gamma)
                        predictions.append(x)
                        runtimes.append(runtime)
                        successes.append(success)
                    aggregate, _, _ = evaluate_predictions(
                        A,
                        truth,
                        measurements,
                        np.asarray(predictions),
                        nodes,
                        graph_distances,
                        geographic,
                        laplacian,
                        runtimes,
                    )
                    rows.append(
                        {
                            "dataset_id": dataset.dataset_id,
                            "seed": int(dataset.seed),
                            "network_size": int(dataset.network_size),
                            "sensor_count": int(dataset.sensor_count),
                            "space": space,
                            "measurement_mode": mode,
                            "method": method,
                            "lambda": lam,
                            "gamma": gamma,
                            "successful_solves": int(sum(successes)),
                            "attempted_solves": len(successes),
                            **aggregate,
                        }
                    )
    grid = pd.DataFrame(rows)
    prefix = "" if leak_view == "two_leak" else "one_leak_"
    grid.to_csv(output / f"{prefix}calibration_grid_summary.csv", index=False)
    selected = []
    for keys, group in grid.groupby(["dataset_id", "space", "measurement_mode", "method"], sort=True):
        valid = group[group.successful_solves.eq(group.attempted_solves)].copy()
        valid = valid.sort_values(
            [
                "mean_graph_distance",
                "within_2_hop_success",
                "top_5_complete_support",
                "residual_norm",
                "mean_effective_support",
                "gamma",
                "lambda",
            ],
            ascending=[True, False, False, True, True, True, True],
        )
        row = valid.iloc[0].to_dict() if len(valid) else group.iloc[0].to_dict() | {"lambda": np.nan, "gamma": np.nan}
        row["status"] = "selected" if len(valid) else "calibration_infeasible"
        selected.append(row)
    selections = pd.DataFrame(selected)
    selection_path = output / f"{prefix}calibration_selections.csv"
    selections.to_csv(selection_path, index=False)
    snapshot = {
        "protocol_id": PROTOCOL_ID,
        "status": "frozen_before_test_read",
        "selection_sha256": sha256_file(selection_path),
        "rows": len(selections),
        "test_files_read": False,
        "leak_view": leak_view,
    }
    (output / f"{prefix}calibration_selection_snapshot.json").write_text(
        json.dumps(snapshot, indent=2, sort_keys=True) + "\n"
    )
    print(json.dumps(snapshot, sort_keys=True))


def test(output: Path, leak_view: str = "two_leak") -> None:
    prefix = "" if leak_view == "two_leak" else "one_leak_"
    selection_path = output / f"{prefix}calibration_selections.csv"
    snapshot_path = output / f"{prefix}calibration_selection_snapshot.json"
    selections = pd.read_csv(selection_path)
    snapshot = json.loads(snapshot_path.read_text())
    if sha256_file(selection_path) != snapshot["selection_sha256"]:
        raise RuntimeError("Calibration selections changed after freezing")
    rows = []
    manifest = pd.read_csv(output / "dataset_manifest.csv").set_index("dataset_id")
    for _, selection in selections.iterrows():
        dataset = manifest.loc[selection["dataset_id"]]
        dataset_dir = SOURCE / dataset.dataset_dir
        network_dir = SOURCE / "networks" / f"seed_{int(dataset.seed)}" / f"n{int(dataset.network_size)}"
        matrix, truth_full, measurements = load_view(
            dataset_dir, "test", selection["measurement_mode"], leak_view
        )
        A, truth, nodes, laplacian, sqrt_l, _ = space_context(
            matrix, truth_full, network_dir, selection["space"]
        )
        graph_distances, geographic = distance_context(network_dir / "network.json")
        for scenario, (y, true) in enumerate(zip(measurements, truth, strict=True)):
            lambda_value = float(selection["lambda"])
            gamma_value = float(selection["gamma"])
            x, success, runtime, iterations = solve(
                selection["method"], A, y, sqrt_l, lambda_value, gamma_value
            )
            aggregate, _, spreads = evaluate_predictions(
                A,
                true[None, :],
                y[None, :],
                x[None, :],
                nodes,
                graph_distances,
                geographic,
                laplacian,
                [runtime],
            )
            rows.append(
                {
                    "dataset_id": selection["dataset_id"],
                    "seed": int(dataset.seed),
                    "network_size": int(dataset.network_size),
                    "sensor_count": int(dataset.sensor_count),
                    "space": selection["space"],
                    "measurement_mode": selection["measurement_mode"],
                    "method": selection["method"],
                    "leak_view": leak_view,
                    "scenario_index": scenario,
                    "parent_scenario_index": scenario if leak_view == "two_leak" else scenario // 2,
                    "component_index": -1 if leak_view == "two_leak" else scenario % 2,
                    "lambda": lambda_value,
                    "gamma": gamma_value,
                    "status": "evaluated" if success else "solver_failed",
                    "iterations": iterations,
                    "runtime_seconds": runtime,
                    **aggregate,
                    **spreads[0],
                }
            )
    pd.DataFrame(rows).to_csv(output / f"{prefix}test_results.csv", index=False)
    print(json.dumps({"test_rows": len(rows), "status": "untouched_test_complete"}))


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--stage",
        required=True,
        choices=("prepare", "calibrate", "test", "one-leak-calibrate", "one-leak-test"),
    )
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args()
    stages = {
        "prepare": prepare,
        "calibrate": calibrate,
        "test": test,
        "one-leak-calibrate": lambda output: calibrate(output, "one_leak"),
        "one-leak-test": lambda output: test(output, "one_leak"),
    }
    stages[args.stage](args.output_dir)


if __name__ == "__main__":
    main()
