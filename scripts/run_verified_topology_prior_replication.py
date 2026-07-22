#!/usr/bin/env python3
"""Run the frozen numerically verified topology-prior replication."""

from __future__ import annotations

import argparse
import hashlib
import json
import platform
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any, cast

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
for path in (ROOT, ROOT / "scripts"):
    if str(path) not in sys.path:
        sys.path.insert(0, str(path))

from research_pipeline.verified_topology_metrics import case_metrics  # noqa: E402
from research_pipeline.verified_topology_prior import (  # noqa: E402
    build_augmented_system,
    result_scalar_record,
    solve_verified_bounded,
    solve_verified_unrestricted,
    unrestricted_result_scalar_record,
)
from run_phase4_graph_structured_inverse import (  # noqa: E402
    GRID,
    SOURCE,
    dataset_paths,
    load_view,
    space_context,
)

from scripts.build_evaluation_protocol import (  # noqa: E402
    aggregate_parameter_metrics,
    per_sample_parameter_metrics,
)
from scripts.run_phase3_cross_seed_validation import distance_context  # noqa: E402

PROTOCOL_ID = "numerically_verified_topology_prior_replication_v1"
WORKSTREAM = (
    ROOT
    / "results"
    / "workstreams"
    / "numerically_verified_topology_prior_replication_v1"
)
DEFAULT_OUTPUT = WORKSTREAM / "replication_final_v3"
PROTOCOL = (
    ROOT
    / "docs"
    / "archive"
    / "frozen_validation"
    / "NUMERICALLY_VERIFIED_TOPOLOGY_PRIOR_REPLICATION_PROTOCOL.md"
)
GATE1 = WORKSTREAM / "solver_validity_final_v4" / "solver_validity_summary.json"
FREEZE_AUDIT = WORKSTREAM / "freeze_audit.json"
MODES = ("clean", "scenario_noisy")
SPACES = ("all_node", "candidate")
METHODS = ("ridge", "nnls", "positive_ridge", "graph_positive_ridge")


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def refuse_nonempty(path: Path, label: str) -> None:
    if path.exists() and any(path.iterdir()):
        raise FileExistsError(f"Refusing to overwrite {label}: {path}")


def safe_name(dataset_id: str) -> str:
    return dataset_id.replace(":", "__")


def configurations() -> list[tuple[str, float, float]]:
    rows: list[tuple[str, float, float]] = [("nnls", 0.0, 0.0)]
    rows += [("ridge", float(value), 0.0) for value in GRID]
    rows += [("positive_ridge", float(value), 0.0) for value in GRID]
    rows += [
        ("graph_positive_ridge", float(lambda_value), float(gamma_value))
        for lambda_value in GRID
        for gamma_value in GRID[1:]
    ]
    return rows


def verify_gate1() -> dict[str, Any]:
    payload = json.loads(GATE1.read_text(encoding="utf-8"))
    if payload.get("status") != "passed" or payload.get("failed_cases") != 0:
        raise RuntimeError("Gate 1 has not passed; replication is blocked.")
    return payload


def prepare(output: Path) -> None:
    refuse_nonempty(output, "replication package")
    output.mkdir(parents=True, exist_ok=True)
    gate = verify_gate1()
    copies = {
        "dataset_manifest.csv": SOURCE / "dataset_manifest.csv",
        "scenario_manifest.csv": SOURCE / "scenario_manifest.csv",
        "phase3_network_manifest.csv": SOURCE / "network_manifest.csv",
        "phase3_failure_manifest.csv": SOURCE / "failure_manifest.csv",
    }
    for name, source in copies.items():
        shutil.copy2(source, output / name)
    manifest = {
        "protocol_id": PROTOCOL_ID,
        "status": "prepared_after_gate_1_before_corrected_calibration",
        "branch": subprocess.check_output(
            ["git", "branch", "--show-current"], cwd=ROOT, text=True
        ).strip(),
        "source_commit": subprocess.check_output(
            ["git", "rev-parse", "HEAD"], cwd=ROOT, text=True
        ).strip(),
        "invalidated_implementation_commit": "27ce09c028bbace14d2264b4b4467f042617e5ea",
        "phase4_frozen_parent": "c9320bd6a15d17dca6d21f505f8db74ae90aa6a6",
        "protocol_sha256": sha256(PROTOCOL),
        "freeze_audit_sha256": sha256(FREEZE_AUDIT),
        "gate_1_summary_sha256": sha256(GATE1),
        "gate_1_status": gate["status"],
        "python": sys.version,
        "platform": platform.platform(),
        "seeds": [20260721, 20260722, 20260723, 20260724, 20260725],
        "successful_networks": 12,
        "successful_sensor_configurations": 40,
        "failed_phase3_networks_retained": 13,
        "roles": {"calibration_rows": 520, "untouched_test_rows": 480},
        "spaces": list(SPACES),
        "measurement_modes": list(MODES),
        "leak_views": ["two_leak", "one_leak_derived"],
        "lambda_grid": GRID.tolist(),
        "gamma_grid": GRID.tolist(),
        "production_bounded_solver": {
            "backend": "scipy.optimize.nnls",
            "maxiter": "max(10000, 50*p)",
        },
        "independent_bounded_reference": {
            "backend": "scipy.optimize.lsq_linear",
            "method": "bvls",
            "tol": 1e-14,
            "max_iter": 10000,
            "common_scale": "max(||b||_2, float64 tiny)",
        },
        "unrestricted_ridge": {
            "production": (
                "scipy.linalg.lstsq(lapack_driver='gelsy', cond=1e-10)"
            ),
            "reference": (
                "scipy.linalg.lstsq(lapack_driver='gelsd', cond=1e-10)"
            ),
            "common_scale": "max(||b||_2, float64 tiny)",
        },
        "selection_order": [
            "minimise mean Top-1 graph distance",
            "maximise within-two-hop Top-1 success",
            "maximise complete-support Top-5 recovery",
            "minimise original-system residual norm",
            "minimise effective support size",
            "smaller gamma then smaller lambda",
        ],
        "practical_significance_contract": {
            "minimum_equal_seed_graph_distance_improvement_hops": 0.25,
            "minimum_complete_support_top5_improvement": 0.05,
            "maximum_inspection_burden_increase_nodes": 1,
            "maximum_inspection_burden_increase_fraction": 0.05,
            "maximum_effective_support_increase_fraction": 0.10,
            "maximum_outside_two_hop_mass_increase_fraction": 0.10,
            "maximum_oversmoothing_rate": 0.05,
            "minimum_consistent_seeds": 4,
            "benefit_required_clean_and_noisy": True,
            "one_leak_only_cannot_support_headline": True,
        },
        "corrected_test_files_read": False,
        "declared_deviations": [
            "bounded TRF replaced by dedicated NNLS on the unchanged objective",
            "full coefficients and numerical diagnostics retained",
            "missing invalidated Phase 4 machine outputs reconstructed separately",
            "actual committed Phase 3 manifest hashes retained beside legacy expected hashes",
            "maintained CPython 3.12 external-validation lock is authoritative",
        ],
        "input_hashes": {
            name: sha256(output / name) for name in copies
        },
    }
    (output / "replication_manifest.json").write_text(
        json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    print(json.dumps({"status": manifest["status"], "gate_1": gate["status"]}, sort_keys=True))


def solve_method(
    method: str,
    matrix: np.ndarray,
    observation: np.ndarray,
    laplacian: np.ndarray,
    laplacian_sqrt: np.ndarray,
    lambda_value: float,
    gamma_value: float,
) -> tuple[Any, dict[str, Any], np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    system = build_augmented_system(
        matrix,
        observation,
        laplacian,
        laplacian_sqrt,
        lambda_value,
        gamma_value,
    )
    if method == "ridge":
        result = solve_verified_unrestricted(system)
        scalar = unrestricted_result_scalar_record(result)
        gradient = result.stationarity.gradient
        reference_gradient = result.reference_stationarity.gradient
    else:
        result = solve_verified_bounded(system)
        scalar = result_scalar_record(result)
        gradient = result.kkt.gradient
        reference_gradient = result.reference_kkt.gradient
    return (
        result,
        scalar,
        result.x,
        result.reference_x,
        gradient,
        reference_gradient,
    )


def write_vector_package(
    path: Path,
    case_ids: list[str],
    lengths: list[int],
    production: list[np.ndarray],
    reference: list[np.ndarray],
    gradients: list[np.ndarray],
    reference_gradients: list[np.ndarray],
    truths: list[np.ndarray],
) -> None:
    """Persist variable-length solve vectors in one deterministic padded package."""
    maximum = max(lengths)

    def padded(values: list[np.ndarray]) -> np.ndarray:
        result = np.full((len(values), maximum), np.nan, dtype=np.float64)
        for index, value in enumerate(values):
            result[index, : len(value)] = value
        return result

    np.savez_compressed(
        path,
        case_ids=np.asarray(case_ids),
        coefficient_lengths=np.asarray(lengths, dtype=np.int64),
        production_coefficients=padded(production),
        reference_coefficients=padded(reference),
        production_gradients=padded(gradients),
        reference_gradients=padded(reference_gradients),
        truth_coefficients=padded(truths),
    )


def calibration(output: Path, leak_view: str) -> None:
    verify_gate1()
    replication_manifest = output / "replication_manifest.json"
    if not replication_manifest.exists():
        raise RuntimeError("Run the prepare stage before calibration.")
    view_dir = output / leak_view / "calibration"
    refuse_nonempty(view_dir, f"{leak_view} calibration")
    per_solve_dir = view_dir / "per_solve"
    per_solve_dir.mkdir(parents=True, exist_ok=True)
    summary_rows: list[dict[str, Any]] = []
    artifact_rows: list[dict[str, Any]] = []
    manifest = pd.read_csv(output / "dataset_manifest.csv")

    for raw_dataset in manifest.itertuples(index=False):
        dataset = cast(Any, raw_dataset)
        dataset_rows: list[dict[str, Any]] = []
        case_ids: list[str] = []
        lengths: list[int] = []
        production: list[np.ndarray] = []
        reference: list[np.ndarray] = []
        gradients: list[np.ndarray] = []
        reference_gradients: list[np.ndarray] = []
        truths: list[np.ndarray] = []
        dataset_dir, network_dir = dataset_paths(dataset)
        graph_distances, geographic = distance_context(network_dir / "network.json")
        for mode in MODES:
            matrix, truth_full, measurements = load_view(
                dataset_dir, "calibration", mode, leak_view
            )
            for space in SPACES:
                matrix_space, truth_space, nodes, laplacian, square_root, _ = space_context(
                    matrix, truth_full, network_dir, space
                )
                full_matrix = np.zeros((matrix_space.shape[0], graph_distances.shape[0]))
                full_matrix[:, nodes] = matrix_space
                for method, lambda_value, gamma_value in configurations():
                    predictions_full = []
                    metrics_rows = []
                    validity = []
                    runtimes = []
                    for scenario, (observation, true_active, true_full) in enumerate(
                        zip(measurements, truth_space, truth_full, strict=True)
                    ):
                        result, scalar, x, reference_x, gradient, reference_gradient = solve_method(
                            method,
                            matrix_space,
                            np.asarray(observation, dtype=np.float64),
                            laplacian,
                            square_root,
                            lambda_value,
                            gamma_value,
                        )
                        full_prediction = np.zeros(graph_distances.shape[0], dtype=np.float64)
                        full_prediction[nodes] = x
                        metrics = case_metrics(
                            np.asarray(true_full, dtype=np.float64),
                            full_prediction,
                            graph_distances,
                            geographic,
                            laplacian,
                            nodes,
                        )
                        case_id = (
                            f"{dataset.dataset_id}:{leak_view}:{space}:{mode}:calibration:"
                            f"{scenario}:{method}:{lambda_value:.17g}:{gamma_value:.17g}"
                        )
                        coefficient_index = len(case_ids)
                        parent_index = scenario if leak_view == "two_leak" else scenario // 2
                        component_index = -1 if leak_view == "two_leak" else scenario % 2
                        dataset_rows.append(
                            {
                                "case_id": case_id,
                                "dataset_id": dataset.dataset_id,
                                "seed": int(dataset.seed),
                                "network_size": int(dataset.network_size),
                                "sensor_count": int(dataset.sensor_count),
                                "space": space,
                                "leak_view": leak_view,
                                "measurement_mode": mode,
                                "role": "calibration",
                                "scenario_index": scenario,
                                "parent_scenario_index": parent_index,
                                "component_index": component_index,
                                "method": method,
                                "lambda": lambda_value,
                                "gamma": gamma_value,
                                "coefficient_index": coefficient_index,
                                "coefficient_length": len(x),
                                **scalar,
                                **metrics,
                            }
                        )
                        case_ids.append(case_id)
                        lengths.append(len(x))
                        production.append(x)
                        reference.append(reference_x)
                        gradients.append(gradient)
                        reference_gradients.append(reference_gradient)
                        truths.append(true_active)
                        predictions_full.append(full_prediction)
                        metrics_rows.append(metrics)
                        validity.append(bool(result.validity_pass))
                        runtimes.append(float(result.runtime_seconds))
                    predictions_array = np.asarray(predictions_full)
                    old_metrics = per_sample_parameter_metrics(
                        truth_full,
                        predictions_array,
                        measurements,
                        full_matrix,
                        graph_distances,
                        geographic,
                    )
                    aggregate = aggregate_parameter_metrics(old_metrics)
                    rich = pd.DataFrame(metrics_rows)
                    summary_rows.append(
                        {
                            "dataset_id": dataset.dataset_id,
                            "seed": int(dataset.seed),
                            "network_size": int(dataset.network_size),
                            "sensor_count": int(dataset.sensor_count),
                            "space": space,
                            "leak_view": leak_view,
                            "measurement_mode": mode,
                            "method": method,
                            "lambda": lambda_value,
                            "gamma": gamma_value,
                            "successful_solves": int(sum(validity)),
                            "attempted_solves": len(validity),
                            "mean_effective_support": float(
                                cast(Any, rich["effective_support_size"].mean())
                            ),
                            "mean_entropy": float(
                                cast(Any, rich["normalised_positive_mass_entropy"].mean())
                            ),
                            "mean_graph_roughness": float(
                                cast(Any, rich["graph_roughness"].mean())
                            ),
                            "mean_runtime_seconds": float(np.mean(runtimes)),
                            "mean_inspection_nodes_to_all_true": float(
                                cast(Any, rich["inspection_nodes_to_all_true"].mean())
                            ),
                            "mean_complete_support_top5": float(
                                cast(Any, rich["top_5_complete_support"].mean())
                            ),
                            "mean_matched_graph_distance": float(
                                cast(Any, rich["mean_matched_graph_distance"].mean())
                            ),
                            **aggregate,
                        }
                    )
        stem = safe_name(dataset.dataset_id)
        diagnostics_path = per_solve_dir / f"{stem}.csv.gz"
        vectors_path = per_solve_dir / f"{stem}.npz"
        pd.DataFrame(dataset_rows).to_csv(
            diagnostics_path, index=False, compression={"method": "gzip", "mtime": 0}
        )
        write_vector_package(
            vectors_path,
            case_ids,
            lengths,
            production,
            reference,
            gradients,
            reference_gradients,
            truths,
        )
        artifact_rows += [
            {"path": path.relative_to(output).as_posix(), "bytes": path.stat().st_size, "sha256": sha256(path)}
            for path in (diagnostics_path, vectors_path)
        ]
        print(json.dumps({"calibrated_dataset": dataset.dataset_id, "solves": len(dataset_rows)}))

    grid = pd.DataFrame(summary_rows)
    grid_path = view_dir / "calibration_grid_summary.csv"
    grid.to_csv(grid_path, index=False)
    failed_solves = int(
        cast(Any, (grid["attempted_solves"] - grid["successful_solves"]).sum())
    )
    validity = {
        "protocol_id": PROTOCOL_ID,
        "leak_view": leak_view,
        "attempted_solves": int(cast(Any, grid["attempted_solves"].sum())),
        "valid_solves": int(cast(Any, grid["successful_solves"].sum())),
        "failed_solves": failed_solves,
        "status": "passed" if failed_solves == 0 else "failed",
        "test_files_read": False,
    }
    validity_path = view_dir / "calibration_validity.json"
    validity_path.write_text(json.dumps(validity, indent=2, sort_keys=True) + "\n")
    if failed_solves:
        raise RuntimeError(
            f"Calibration has {failed_solves} invalid solves; selection freezing is blocked."
        )
    selected_rows = []
    for _, group in grid.groupby(
        ["dataset_id", "space", "measurement_mode", "method"], sort=True
    ):
        valid = group[group["successful_solves"].eq(group["attempted_solves"])].copy()
        valid = cast(pd.DataFrame, cast(Any, valid).sort_values(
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
        ))
        row = (
            valid.iloc[0].to_dict()
            if len(valid)
            else group.iloc[0].to_dict() | {"lambda": np.nan, "gamma": np.nan}
        )
        row["status"] = "selected" if len(valid) else "calibration_infeasible"
        selected_rows.append(row)
    selections = pd.DataFrame(selected_rows)
    selection_path = view_dir / "calibration_selections.csv"
    selections.to_csv(selection_path, index=False)
    snapshot = {
        "protocol_id": PROTOCOL_ID,
        "status": "frozen_before_corrected_test_read",
        "leak_view": leak_view,
        "selection_sha256": sha256(selection_path),
        "selection_rows": len(selections),
        "grid_sha256": sha256(grid_path),
        "grid_rows": len(grid),
        "calibration_validity_sha256": sha256(validity_path),
        "per_solve_artifacts": artifact_rows,
        "test_files_read": False,
    }
    snapshot_path = view_dir / "calibration_selection_snapshot.json"
    snapshot_path.write_text(json.dumps(snapshot, indent=2, sort_keys=True) + "\n")
    print(
        json.dumps(
            {
                "status": snapshot["status"],
                "leak_view": leak_view,
                "grid_rows": len(grid),
                "selection_rows": len(selections),
            },
            sort_keys=True,
        )
    )


def test_evaluation(output: Path, leak_view: str) -> None:
    verify_gate1()
    calibration_dir = output / leak_view / "calibration"
    selection_path = calibration_dir / "calibration_selections.csv"
    snapshot_path = calibration_dir / "calibration_selection_snapshot.json"
    snapshot = json.loads(snapshot_path.read_text(encoding="utf-8"))
    if sha256(selection_path) != snapshot["selection_sha256"]:
        raise RuntimeError("Calibration selections changed after freezing.")
    test_dir = output / leak_view / "test"
    refuse_nonempty(test_dir, f"{leak_view} corrected test")
    per_solve_dir = test_dir / "per_solve"
    per_solve_dir.mkdir(parents=True, exist_ok=True)
    authorization = {
        "protocol_id": PROTOCOL_ID,
        "status": "corrected_test_access_authorized",
        "leak_view": leak_view,
        "gate_1_summary_sha256": sha256(GATE1),
        "selection_sha256": snapshot["selection_sha256"],
        "selection_hash_verified": True,
        "practical_significance_contract_frozen": True,
    }
    (test_dir / "test_access_authorization.json").write_text(
        json.dumps(authorization, indent=2, sort_keys=True) + "\n"
    )

    selections = pd.read_csv(selection_path)
    dataset_manifest = pd.read_csv(output / "dataset_manifest.csv").set_index("dataset_id")
    all_rows: list[pd.DataFrame] = []
    artifacts = []
    for dataset_id, dataset_selections in selections.groupby("dataset_id", sort=True):
        dataset = dataset_manifest.loc[dataset_id]
        dataset_dir = SOURCE / dataset.dataset_dir
        network_dir = SOURCE / "networks" / f"seed_{int(dataset.seed)}" / f"n{int(dataset.network_size)}"
        graph_distances, geographic = distance_context(network_dir / "network.json")
        dataset_rows: list[dict[str, Any]] = []
        case_ids: list[str] = []
        lengths: list[int] = []
        production: list[np.ndarray] = []
        reference: list[np.ndarray] = []
        gradients: list[np.ndarray] = []
        reference_gradients: list[np.ndarray] = []
        truths: list[np.ndarray] = []
        cache: dict[tuple[str, str], tuple[Any, ...]] = {}
        for selection in dataset_selections.to_dict(orient="records"):
            key = (selection["measurement_mode"], selection["space"])
            if key not in cache:
                matrix, truth_full, measurements = load_view(
                    dataset_dir, "test", selection["measurement_mode"], leak_view
                )
                space_values = space_context(
                    matrix, truth_full, network_dir, selection["space"]
                )
                cache[key] = (truth_full, measurements, *space_values)
            (
                truth_full,
                measurements,
                matrix_space,
                truth_space,
                nodes,
                laplacian,
                square_root,
                _,
            ) = cache[key]
            for scenario, (observation, true_active, true_full) in enumerate(
                zip(measurements, truth_space, truth_full, strict=True)
            ):
                result, scalar, x, reference_x, gradient, reference_gradient = solve_method(
                    selection["method"],
                    matrix_space,
                    observation,
                    laplacian,
                    square_root,
                    float(selection["lambda"]),
                    float(selection["gamma"]),
                )
                full_prediction = np.zeros(graph_distances.shape[0], dtype=np.float64)
                full_prediction[nodes] = x
                metrics = case_metrics(
                    true_full,
                    full_prediction,
                    graph_distances,
                    geographic,
                    laplacian,
                    nodes,
                )
                case_id = (
                    f"{dataset_id}:{leak_view}:{selection['space']}:"
                    f"{selection['measurement_mode']}:test:{scenario}:{selection['method']}"
                )
                coefficient_index = len(case_ids)
                dataset_rows.append(
                    {
                        "case_id": case_id,
                        "dataset_id": dataset_id,
                        "seed": int(dataset.seed),
                        "network_size": int(dataset.network_size),
                        "sensor_count": int(dataset.sensor_count),
                        "space": selection["space"],
                        "leak_view": leak_view,
                        "measurement_mode": selection["measurement_mode"],
                        "role": "test",
                        "scenario_index": scenario,
                        "parent_scenario_index": scenario if leak_view == "two_leak" else scenario // 2,
                        "component_index": -1 if leak_view == "two_leak" else scenario % 2,
                        "method": selection["method"],
                        "lambda": float(selection["lambda"]),
                        "gamma": float(selection["gamma"]),
                        "coefficient_index": coefficient_index,
                        "coefficient_length": len(x),
                        **scalar,
                        **metrics,
                    }
                )
                case_ids.append(case_id)
                lengths.append(len(x))
                production.append(x)
                reference.append(reference_x)
                gradients.append(gradient)
                reference_gradients.append(reference_gradient)
                truths.append(true_active)
        frame = pd.DataFrame(dataset_rows)
        stem = safe_name(str(dataset_id))
        diagnostics_path = per_solve_dir / f"{stem}.csv.gz"
        vectors_path = per_solve_dir / f"{stem}.npz"
        frame.to_csv(diagnostics_path, index=False, compression={"method": "gzip", "mtime": 0})
        write_vector_package(
            vectors_path,
            case_ids,
            lengths,
            production,
            reference,
            gradients,
            reference_gradients,
            truths,
        )
        all_rows.append(frame)
        artifacts += [
            {"path": path.relative_to(output).as_posix(), "bytes": path.stat().st_size, "sha256": sha256(path)}
            for path in (diagnostics_path, vectors_path)
        ]
        print(json.dumps({"tested_dataset": dataset_id, "solves": len(frame)}))

    combined = pd.concat(all_rows, ignore_index=True)
    results_path = test_dir / "test_results.csv.gz"
    combined.to_csv(results_path, index=False, compression={"method": "gzip", "mtime": 0})
    completion = {
        "protocol_id": PROTOCOL_ID,
        "status": "corrected_test_complete",
        "leak_view": leak_view,
        "rows": len(combined),
        "valid_solves": int(cast(Any, combined["validity_pass"].sum())),
        "failed_solves": int(cast(Any, (~combined["validity_pass"]).sum())),
        "selection_sha256": snapshot["selection_sha256"],
        "test_results_sha256": sha256(results_path),
        "per_solve_artifacts": artifacts,
    }
    (test_dir / "test_completion.json").write_text(
        json.dumps(completion, indent=2, sort_keys=True) + "\n"
    )
    print(json.dumps(completion, sort_keys=True))
    if completion["failed_solves"]:
        raise SystemExit(1)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--stage",
        required=True,
        choices=("prepare", "calibrate-two", "calibrate-one", "test-two", "test-one"),
    )
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args()
    stages = {
        "prepare": prepare,
        "calibrate-two": lambda output: calibration(output, "two_leak"),
        "calibrate-one": lambda output: calibration(output, "one_leak"),
        "test-two": lambda output: test_evaluation(output, "two_leak"),
        "test-one": lambda output: test_evaluation(output, "one_leak"),
    }
    stages[args.stage](args.output_dir.resolve())


if __name__ == "__main__":
    main()
