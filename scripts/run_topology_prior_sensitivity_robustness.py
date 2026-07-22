#!/usr/bin/env python3
"""Run the separate sensitivity-matrix robustness study."""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
import time
from pathlib import Path
from typing import Any, cast

import matplotlib
import numpy as np
import pandas as pd

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
FORWARD = ROOT / "forward-model-refined"
for path in (ROOT, ROOT / "scripts", FORWARD):
    if str(path) not in sys.path:
        sys.path.insert(0, str(path))

from core.solver import HydraulicSolver  # noqa: E402
from research_pipeline.verified_topology_metrics import case_metrics  # noqa: E402
from run_phase3_cross_seed_validation import (  # noqa: E402
    flow_initial_heads,
    load_network_from_json,
    load_partition,
)
from run_phase4_graph_structured_inverse import (  # noqa: E402
    SOURCE,
    distance_context,
    space_context,
)
from run_verified_topology_prior_replication import solve_method  # noqa: E402

WORKSTREAM = (
    ROOT
    / "results"
    / "workstreams"
    / "numerically_verified_topology_prior_replication_v1"
)
REPLICATION = WORKSTREAM / "replication_final_v3"
DEFAULT_OUTPUT = WORKSTREAM / "sensitivity_matrix_robustness_v2"
EPSILONS = np.asarray([1e-6, 3.1622776602e-6, 1e-5, 3.1622776602e-5, 1e-4])
OPERATING_SCALES = (0.8, 1.0, 1.2)
REFERENCE_EPSILON = 1e-5
REPRESENTATIVE_SEED = 20260723
REPRESENTATIVE_CONFIGS = {45: 15, 60: 16, 75: 20}


def refuse_nonempty(path: Path) -> None:
    if path.exists() and any(path.iterdir()):
        raise FileExistsError(f"Refusing to overwrite non-empty robustness output: {path}")


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def hydraulic_context(
    network_path: Path, demand_scale: float
) -> tuple[Any, Any, np.ndarray, dict[str, Any]]:
    network = load_network_from_json(str(network_path))
    solver = HydraulicSolver(
        network,
        max_iterations=200,
        tolerance=1e-6,
        root_tolerance=1e-9,
        source_index=0,
    )
    demands = np.asarray(network.demands, dtype=np.float64) * demand_scale
    zeros = np.zeros(network.num_nodes, dtype=np.float64)
    initial_heads = flow_initial_heads(solver, demands, zeros)
    baseline = solver.solve(demands, leaks=zeros, initial_heads=initial_heads)
    return network, solver, demands, baseline


def compute_matrix(
    network_path: Path,
    epsilon: float,
    demand_scale: float,
) -> tuple[np.ndarray, np.ndarray, list[dict[str, Any]], Any, Any, np.ndarray]:
    network, solver, demands, baseline = hydraulic_context(network_path, demand_scale)
    diagnostics: list[dict[str, Any]] = [
        {
            "attempt": "baseline_flow_derived_start",
            "column_node": -1,
            "converged": bool(baseline["converged"]),
            "iterations": int(baseline["iterations"]),
            "residual": float(baseline["residual"]),
            "message": str(baseline["message"]),
        }
    ]
    matrix = np.full((network.num_nodes, network.num_nodes), np.nan, dtype=np.float64)
    if not baseline["converged"]:
        return matrix, np.full(network.num_nodes, np.nan), diagnostics, network, solver, demands
    baseline_heads = np.asarray(baseline["heads"], dtype=np.float64)
    for node in range(network.num_nodes):
        leaks = np.zeros(network.num_nodes, dtype=np.float64)
        leaks[node] = epsilon
        started = time.perf_counter()
        result = solver.solve(demands, leaks=leaks, initial_heads=baseline_heads)
        diagnostics.append(
            {
                "attempt": "sensitivity_column",
                "column_node": node,
                "converged": bool(result["converged"]),
                "iterations": int(result["iterations"]),
                "residual": float(result["residual"]),
                "elapsed_seconds": time.perf_counter() - started,
                "message": str(result["message"]),
            }
        )
        if result["converged"]:
            matrix[:, node] = (
                np.asarray(result["heads"], dtype=np.float64) - baseline_heads
            ) / epsilon
    return matrix, baseline_heads, diagnostics, network, solver, demands


def vector_correlation(left: np.ndarray, right: np.ndarray) -> float:
    if not np.isfinite(left).all() or not np.isfinite(right).all():
        return np.nan
    if np.std(left) <= np.finfo(float).eps or np.std(right) <= np.finfo(float).eps:
        return 1.0 if np.allclose(left, right) else 0.0
    return float(np.corrcoef(left, right)[0, 1])


def column_correlation_matrix(matrix: np.ndarray) -> np.ndarray:
    centered = matrix - matrix.mean(axis=0, keepdims=True)
    norms = np.linalg.norm(centered, axis=0)
    normalised = np.divide(
        centered,
        norms,
        out=np.zeros_like(centered),
        where=norms > np.finfo(float).eps,
    )
    return normalised.T @ normalised


def load_representatives() -> pd.DataFrame:
    manifest = pd.read_csv(SOURCE / "dataset_manifest.csv")
    rows = []
    for size, sensors in REPRESENTATIVE_CONFIGS.items():
        match = manifest[
            manifest.seed.eq(REPRESENTATIVE_SEED)
            & manifest.network_size.eq(size)
            & manifest.sensor_count.eq(sensors)
        ]
        if len(match) != 1:
            raise RuntimeError(f"Expected one representative n{size}/s{sensors} dataset")
        rows.append(match.iloc[0])
    return pd.DataFrame(rows)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args()
    output = args.output_dir.resolve()
    refuse_nonempty(output)
    output.mkdir(parents=True)
    matrix_dir = output / "matrices"
    matrix_dir.mkdir()

    representatives = load_representatives()
    perturbation_rows: list[dict[str, Any]] = []
    column_rows: list[dict[str, Any]] = []
    generation_rows: list[dict[str, Any]] = []
    linearity_rows: list[dict[str, Any]] = []
    inversion_rows: list[dict[str, Any]] = []

    for raw_dataset in representatives.itertuples(index=False):
        dataset = cast(Any, raw_dataset)
        dataset_dir = SOURCE / str(dataset.dataset_dir)
        network_dir = (
            SOURCE
            / "networks"
            / f"seed_{int(dataset.seed)}"
            / f"n{int(dataset.network_size)}"
        )
        network_path = network_dir / "network.json"
        metadata = json.loads((dataset_dir / "metadata.json").read_text())
        sensor_nodes = [int(value) for value in metadata["sensor_nodes"]]
        candidates = pd.read_csv(network_dir / "leak_candidates.csv")
        nominal = candidates["nominal_leak_rate_m3s"].to_numpy(dtype=float)
        leak_min, leak_median, leak_max = (
            float(np.min(nominal)),
            float(np.median(nominal)),
            float(np.max(nominal)),
        )
        _, test_truth, _ = load_partition(dataset_dir, "test", "clean")
        selections = pd.read_csv(
            REPLICATION / "two_leak" / "calibration" / "calibration_selections.csv"
        )
        selections = selections[
            selections.dataset_id.eq(dataset.dataset_id)
            & selections.measurement_mode.eq("clean")
        ]
        matrices: dict[tuple[float, float], np.ndarray] = {}
        hydraulic: dict[float, tuple[np.ndarray, Any, Any, np.ndarray]] = {}

        for demand_scale in OPERATING_SCALES:
            for epsilon in EPSILONS:
                matrix, baseline_heads, diagnostics, network, solver, demands = compute_matrix(
                    network_path, float(epsilon), demand_scale
                )
                key = (demand_scale, float(epsilon))
                matrices[key] = matrix
                if demand_scale not in hydraulic:
                    hydraulic[demand_scale] = (baseline_heads, network, solver, demands)
                stem = (
                    f"seed_{int(dataset.seed)}_n{int(dataset.network_size)}_"
                    f"demand_{demand_scale:.1f}_epsilon_{epsilon:.10g}"
                ).replace(".", "p")
                matrix_path = matrix_dir / f"{stem}.npz"
                np.savez_compressed(
                    matrix_path,
                    sensitivity_matrix=matrix,
                    baseline_heads=baseline_heads,
                    epsilon_m3s=float(epsilon),
                    demand_scale=demand_scale,
                    sensor_nodes=np.asarray(sensor_nodes, dtype=np.int64),
                )
                for diagnostic in diagnostics:
                    generation_rows.append(
                        {
                            "dataset_id": dataset.dataset_id,
                            "network_size": int(dataset.network_size),
                            "sensor_count": int(dataset.sensor_count),
                            "demand_scale": demand_scale,
                            "epsilon_m3s": float(epsilon),
                            **diagnostic,
                        }
                    )

            reference = matrices[(demand_scale, REFERENCE_EPSILON)]
            reference_sensor = reference[np.asarray(sensor_nodes, dtype=int)]
            reference_corr = column_correlation_matrix(reference_sensor)
            for epsilon in EPSILONS:
                matrix = matrices[(demand_scale, float(epsilon))]
                sensor_matrix = matrix[np.asarray(sensor_nodes, dtype=int)]
                finite = bool(np.isfinite(matrix).all())
                if finite:
                    difference = sensor_matrix - reference_sensor
                    relative_norm = float(
                        np.linalg.norm(difference)
                        / max(np.linalg.norm(reference_sensor), np.finfo(float).tiny)
                    )
                    current_corr = column_correlation_matrix(sensor_matrix)
                    corr_change = np.abs(current_corr - reference_corr)
                    upper = corr_change[np.triu_indices_from(corr_change, k=1)]
                    mean_corr_change = float(np.mean(upper))
                    max_corr_change = float(np.max(upper))
                else:
                    relative_norm = mean_corr_change = max_corr_change = np.nan
                perturbation_rows.append(
                    {
                        "dataset_id": dataset.dataset_id,
                        "network_size": int(dataset.network_size),
                        "sensor_count": int(dataset.sensor_count),
                        "demand_scale": demand_scale,
                        "epsilon_m3s": float(epsilon),
                        "epsilon_lps": float(epsilon * 1000.0),
                        "epsilon_over_minimum_nominal_leak": float(epsilon / leak_min),
                        "epsilon_over_median_nominal_leak": float(epsilon / leak_median),
                        "epsilon_over_maximum_nominal_leak": float(epsilon / leak_max),
                        "matrix_finite": finite,
                        "failed_columns": int(np.sum(~np.isfinite(matrix).all(axis=0))),
                        "relative_sensor_matrix_frobenius_difference": relative_norm,
                        "mean_absolute_column_correlation_change": mean_corr_change,
                        "maximum_absolute_column_correlation_change": max_corr_change,
                    }
                )
                for node in range(matrix.shape[1]):
                    left = sensor_matrix[:, node]
                    right = reference_sensor[:, node]
                    column_rows.append(
                        {
                            "dataset_id": dataset.dataset_id,
                            "network_size": int(dataset.network_size),
                            "sensor_count": int(dataset.sensor_count),
                            "demand_scale": demand_scale,
                            "epsilon_m3s": float(epsilon),
                            "column_node": node,
                            "column_correlation_to_reference": vector_correlation(left, right),
                            "column_relative_l2_difference": float(
                                np.linalg.norm(left - right)
                                / max(np.linalg.norm(right), np.finfo(float).tiny)
                            ),
                        }
                    )

            baseline_heads, network, solver, demands = hydraulic[demand_scale]
            independent_responses: dict[int, np.ndarray] = {}
            response_status: dict[int, bool] = {}
            for scenario, truth in enumerate(test_truth):
                result = solver.solve(demands, leaks=truth, initial_heads=baseline_heads)
                response_status[scenario] = bool(result["converged"])
                if result["converged"]:
                    independent_responses[scenario] = (
                        np.asarray(result["heads"], dtype=float) - baseline_heads
                    )
                else:
                    independent_responses[scenario] = np.full_like(baseline_heads, np.nan)

            for epsilon in EPSILONS:
                matrix = matrices[(demand_scale, float(epsilon))]
                sensor_matrix_full = matrix[np.asarray(sensor_nodes, dtype=int)]
                for scenario, truth in enumerate(test_truth):
                    independent = independent_responses[scenario][sensor_nodes]
                    linear = sensor_matrix_full @ truth
                    if np.isfinite(linear).all() and np.isfinite(independent).all():
                        mismatch = float(
                            np.linalg.norm(linear - independent)
                            / max(np.linalg.norm(independent), np.finfo(float).tiny)
                        )
                    else:
                        mismatch = np.nan
                    positive = truth[truth > 0]
                    linearity_rows.append(
                        {
                            "dataset_id": dataset.dataset_id,
                            "network_size": int(dataset.network_size),
                            "sensor_count": int(dataset.sensor_count),
                            "demand_scale": demand_scale,
                            "epsilon_m3s": float(epsilon),
                            "scenario_index": scenario,
                            "independent_hydraulic_converged": response_status[scenario],
                            "true_total_leak_m3s": float(np.sum(positive)),
                            "true_minimum_leak_m3s": float(np.min(positive)),
                            "true_maximum_leak_m3s": float(np.max(positive)),
                            "local_linearity_relative_mismatch": mismatch,
                        }
                    )

                selection_records = cast(
                    list[dict[str, Any]], cast(Any, selections).to_dict(orient="records")
                )
                for selection in selection_records:
                    space = str(selection["space"])
                    stored_matrix, truth_full, _ = load_partition(
                        dataset_dir, "test", "clean"
                    )
                    _, _, nodes, laplacian, square_root, _ = space_context(
                        stored_matrix, truth_full, network_dir, space
                    )
                    matrix_space = sensor_matrix_full[:, nodes]
                    graph_distances, geographic = distance_context(
                        network_dir / "network.json"
                    )
                    for scenario, truth in enumerate(test_truth):
                        observation = independent_responses[scenario][sensor_nodes]
                        if not np.isfinite(matrix_space).all() or not np.isfinite(
                            observation
                        ).all():
                            inversion_rows.append(
                                {
                                    "dataset_id": dataset.dataset_id,
                                    "network_size": int(dataset.network_size),
                                    "sensor_count": int(dataset.sensor_count),
                                    "demand_scale": demand_scale,
                                    "epsilon_m3s": float(epsilon),
                                    "scenario_index": scenario,
                                    "space": space,
                                    "method": selection["method"],
                                    "lambda": float(selection["lambda"]),
                                    "gamma": float(selection["gamma"]),
                                    "validity_pass": False,
                                    "validity_failure_reason": (
                                        "sensitivity_generation_or_hydraulic_response_failure"
                                    ),
                                }
                            )
                            continue
                        _, scalar, x, _, _, _ = solve_method(
                            str(selection["method"]),
                            matrix_space,
                            observation,
                            laplacian,
                            square_root,
                            float(selection["lambda"]),
                            float(selection["gamma"]),
                        )
                        full_prediction = np.zeros(graph_distances.shape[0], dtype=float)
                        full_prediction[nodes] = x
                        metrics = case_metrics(
                            truth,
                            full_prediction,
                            graph_distances,
                            geographic,
                            laplacian,
                            nodes,
                        )
                        inversion_rows.append(
                            {
                                "dataset_id": dataset.dataset_id,
                                "network_size": int(dataset.network_size),
                                "sensor_count": int(dataset.sensor_count),
                                "demand_scale": demand_scale,
                                "epsilon_m3s": float(epsilon),
                                "scenario_index": scenario,
                                "space": space,
                                "method": selection["method"],
                                "lambda": float(selection["lambda"]),
                                "gamma": float(selection["gamma"]),
                                "validity_pass": scalar["validity_pass"],
                                "validity_failure_reason": scalar[
                                    "validity_failure_reason"
                                ],
                                **metrics,
                            }
                        )
        print(json.dumps({"completed_sensitivity_network": dataset.dataset_id}))

    perturbations = pd.DataFrame(perturbation_rows)
    columns = pd.DataFrame(column_rows)
    generation = pd.DataFrame(generation_rows)
    linearity = pd.DataFrame(linearity_rows)
    inversions = pd.DataFrame(inversion_rows)
    perturbation_path = output / "perturbation_summary.csv"
    column_path = output / "column_stability.csv.gz"
    generation_path = output / "generation_diagnostics.csv.gz"
    linearity_path = output / "local_linearity.csv"
    inversion_path = output / "inversion_robustness.csv.gz"
    perturbations.to_csv(perturbation_path, index=False)
    columns.to_csv(
        column_path,
        index=False,
        compression={"method": "gzip", "mtime": 0},
    )
    generation.to_csv(
        generation_path,
        index=False,
        compression={"method": "gzip", "mtime": 0},
    )
    linearity.to_csv(linearity_path, index=False)
    inversions.to_csv(
        inversion_path,
        index=False,
        compression={"method": "gzip", "mtime": 0},
    )

    fig, axes = plt.subplots(1, 2, figsize=(11, 4.6))
    for raw_keys, group in perturbations.groupby(["network_size", "demand_scale"]):
        size, scale = cast(tuple[int, float], raw_keys)
        label = f"n{size}, demand x{scale:.1f}"
        axes[0].plot(
            group.epsilon_lps,
            group.relative_sensor_matrix_frobenius_difference,
            marker="o",
            label=label,
        )
    axes[0].set_xscale("log")
    axes[0].set_yscale("log")
    axes[0].set_xlabel("finite-difference step (L/s)")
    axes[0].set_ylabel("relative matrix difference vs 0.01 L/s")
    axes[0].set_title("Sensitivity-matrix convergence")
    linearity_summary = (
        linearity.groupby(["network_size", "demand_scale", "epsilon_m3s"])
        .local_linearity_relative_mismatch.mean()
        .reset_index()
    )
    for (size, scale), group in linearity_summary.groupby(
        ["network_size", "demand_scale"]
    ):
        axes[1].plot(
            group.epsilon_m3s * 1000,
            group.local_linearity_relative_mismatch,
            marker="o",
            label=f"n{size}, demand x{scale:.1f}",
        )
    axes[1].set_xscale("log")
    axes[1].set_yscale("log")
    axes[1].set_xlabel("finite-difference step (L/s)")
    axes[1].set_ylabel("mean independent-response mismatch")
    axes[1].set_title("Local-linearity check")
    axes[1].legend(fontsize=7, ncol=2)
    fig.tight_layout()
    figure_path = output / "sensitivity_step_convergence.png"
    fig.savefig(figure_path, dpi=180)
    fig.savefig(output / "sensitivity_step_convergence.svg")
    plt.close(fig)

    failed_generation = int((~generation.converged).sum())
    invalid_inversions = int((~inversions.validity_pass).sum())
    summary = {
        "protocol_id": "numerically_verified_topology_prior_replication_v1",
        "study": "separate_sensitivity_matrix_robustness",
        "primary_frozen_matrices_modified": False,
        "representative_datasets": representatives.dataset_id.tolist(),
        "finite_difference_steps_m3s": EPSILONS.tolist(),
        "finite_difference_steps_lps": (EPSILONS * 1000).tolist(),
        "operating_demand_scales": list(OPERATING_SCALES),
        "matrix_packages": len(list(matrix_dir.glob("*.npz"))),
        "generation_attempts": len(generation),
        "failed_generation_attempts": failed_generation,
        "independent_linearity_checks": len(linearity),
        "maximum_local_linearity_relative_mismatch": float(
            linearity.local_linearity_relative_mismatch.max()
        ),
        "median_local_linearity_relative_mismatch": float(
            linearity.local_linearity_relative_mismatch.median()
        ),
        "inversion_checks": len(inversions),
        "invalid_inversion_checks": invalid_inversions,
        "artifacts": {
            path.name: {"bytes": path.stat().st_size, "sha256": sha256(path)}
            for path in (
                perturbation_path,
                column_path,
                generation_path,
                linearity_path,
                inversion_path,
                figure_path,
            )
        },
    }
    (output / "sensitivity_robustness_summary.json").write_text(
        json.dumps(summary, indent=2, sort_keys=True) + "\n"
    )
    print(json.dumps(summary, sort_keys=True))


if __name__ == "__main__":
    main()
