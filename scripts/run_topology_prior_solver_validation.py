#!/usr/bin/env python3
"""Run Gate 1 validation without opening corrected test partitions."""

from __future__ import annotations

import argparse
import hashlib
import json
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

DEFAULT_OUTPUT = (
    ROOT
    / "results"
    / "workstreams"
    / "numerically_verified_topology_prior_replication_v1"
    / "solver_validity_final_v4"
)
PROTOCOL = (
    ROOT
    / "docs"
    / "archive"
    / "frozen_validation"
    / "NUMERICALLY_VERIFIED_TOPOLOGY_PRIOR_REPLICATION_PROTOCOL.md"
)
SOLVER_SOURCE = ROOT / "scripts" / "research_pipeline" / "verified_topology_prior.py"


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def path_laplacian(size: int) -> tuple[np.ndarray, np.ndarray]:
    adjacency = np.zeros((size, size), dtype=np.float64)
    for index in range(size - 1):
        adjacency[index, index + 1] = 1.0
        adjacency[index + 1, index] = 1.0
    raw = np.diag(adjacency.sum(axis=1)) - adjacency
    radius = float(np.max(np.linalg.eigvalsh(raw)))
    laplacian = raw / radius
    values, vectors = np.linalg.eigh(laplacian)
    values = np.where(values > 1e-12 * float(np.max(values)), values, 0.0)
    return laplacian, np.diag(np.sqrt(values)) @ vectors.T


def adversarial_cases() -> list[dict[str, Any]]:
    """Return deterministic systems covering the frozen numerical hazards."""
    cases: list[dict[str, Any]] = []

    def add(
        case_id: str,
        matrix: np.ndarray,
        observation: np.ndarray,
        lambda_value: float,
        gamma_value: float,
        truth: np.ndarray | None = None,
    ) -> None:
        laplacian, square_root = path_laplacian(matrix.shape[1])
        cases.append(
            {
                "case_id": case_id,
                "matrix": np.asarray(matrix, dtype=np.float64),
                "observation": np.asarray(observation, dtype=np.float64),
                "laplacian": laplacian,
                "laplacian_sqrt": square_root,
                "lambda": lambda_value,
                "gamma": gamma_value,
                "truth": None if truth is None else np.asarray(truth, dtype=np.float64),
            }
        )

    realistic = np.array(
        [
            [410.0, 409.999999, 20.0, 0.0, 12.0],
            [380.0, 379.999999, 18.0, 0.0, 11.0],
            [250.0, 249.999999, 30.0, 0.0, 8.0],
        ]
    )
    truth = np.array([2.4e-5, 0.0, 0.0, 0.0, 1.7e-5])
    add("realistic_scale_exact", realistic, realistic @ truth, 0.0, 0.0, truth)

    underdetermined = np.array(
        [
            [1.0, 1.0 + 1e-12, 0.0, 0.5, 0.5000000001, 0.2],
            [0.7, 0.7 + 2e-12, 0.0, 0.1, 0.1000000001, 0.3],
            [0.2, 0.2 - 1e-12, 0.0, 0.4, 0.4000000001, 0.8],
        ]
    )
    truth = np.array([0.0, 2e-5, 0.0, 0.0, 0.0, 3e-5])
    add("underdetermined_correlated_exact", underdetermined, underdetermined @ truth, 0.0, 0.0, truth)

    zero_column = np.array([[1.0, 0.0, 0.2], [0.0, 0.0, 1.0]])
    truth = np.array([2e-5, 0.0, 1e-5])
    add("zero_column_exact", zero_column, zero_column @ truth, 0.0, 0.0, truth)

    ill_conditioned = np.diag([1.0, 1e-4, 1e-8])
    add(
        "ill_conditioned_positive_ridge",
        ill_conditioned,
        np.array([1e-5, 2e-9, -1e-12]),
        1e-6,
        0.0,
    )
    add(
        "ill_conditioned_graph_ridge",
        ill_conditioned,
        np.array([1e-5, 2e-9, -1e-12]),
        1e-6,
        1e-6,
    )

    near_duplicate = np.array(
        [[1.0, 1.0 + 1e-14, 0.1], [0.4, 0.4 - 1e-14, 1.0]]
    )
    add(
        "near_duplicate_graph_columns",
        near_duplicate,
        np.array([2e-5, 1e-5]),
        1e-12,
        1e-3,
    )
    add(
        "active_nonnegative_bounds",
        np.eye(3),
        np.array([1.0, -1.0, 0.5]),
        0.0,
        0.0,
    )
    add("zero_observation", np.eye(3), np.zeros(3), 0.0, 0.0, np.zeros(3))
    add(
        "near_zero_regularisation",
        near_duplicate,
        np.array([2e-5, 1e-5]),
        1e-12,
        1e-12,
    )
    add(
        "strong_graph_regularisation",
        near_duplicate,
        np.array([2e-5, 1e-5]),
        1.0,
        1.0,
    )
    return cases


def refuse_existing(output: Path) -> None:
    if output.exists() and any(output.iterdir()):
        raise FileExistsError(f"Refusing to overwrite solver-validity package: {output}")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args()
    output = args.output_dir.resolve()
    refuse_existing(output)
    output.mkdir(parents=True, exist_ok=True)

    rows: list[dict[str, Any]] = []
    arrays: list[dict[str, np.ndarray]] = []

    def retain(
        identity: dict[str, Any],
        matrix: np.ndarray,
        observation: np.ndarray,
        laplacian: np.ndarray,
        laplacian_sqrt: np.ndarray,
        lambda_value: float,
        gamma_value: float,
        *,
        exact_fit: bool = False,
        truth: np.ndarray | None = None,
    ) -> None:
        system = build_augmented_system(
            matrix,
            observation,
            laplacian,
            laplacian_sqrt,
            lambda_value,
            gamma_value,
        )
        if identity["method"] == "ridge":
            result = solve_verified_unrestricted(system)
            scalar = unrestricted_result_scalar_record(result)
            gradient = result.stationarity.gradient
            reference_gradient = result.reference_stationarity.gradient
        else:
            result = solve_verified_bounded(system, exact_fit=exact_fit, truth=truth)
            scalar = result_scalar_record(result)
            gradient = result.kkt.gradient
            reference_gradient = result.reference_kkt.gradient
        coefficient_index = len(arrays)
        case_id = str(identity["case_id"])
        rows.append(
            {
                **identity,
                "lambda": lambda_value,
                "gamma": gamma_value,
                "coefficient_index": coefficient_index,
                "coefficient_length": len(result.x),
                "exact_fit_required": exact_fit,
                "scale_a": system.scale_a,
                **scalar,
            }
        )
        arrays.append(
            {
                "case_id": np.asarray(case_id),
                "x": result.x,
                "reference_x": result.reference_x,
                "gradient": gradient,
                "reference_gradient": reference_gradient,
                "truth": (
                    np.full(len(result.x), np.nan)
                    if truth is None
                    else np.asarray(truth, dtype=np.float64)
                ),
            }
        )

    manifest = pd.read_csv(SOURCE / "dataset_manifest.csv")
    for raw_dataset in manifest.itertuples(index=False):
        dataset = cast(Any, raw_dataset)
        dataset_dir, network_dir = dataset_paths(dataset)
        matrix, truth_full, measurements = load_view(
            dataset_dir, "calibration", "clean", "two_leak"
        )
        for space in ("all_node", "candidate"):
            matrix_space, truth, _, laplacian, square_root, _ = space_context(
                matrix, truth_full, network_dir, space
            )
            for scenario, (observation, true_x) in enumerate(
                zip(measurements, truth, strict=True)
            ):
                retain(
                    {
                        "validation_class": "retained_clean_exact_fit",
                        "case_id": f"{dataset.dataset_id}:{space}:clean:{scenario}",
                        "dataset_id": dataset.dataset_id,
                        "seed": int(dataset.seed),
                        "network_size": int(dataset.network_size),
                        "sensor_count": int(dataset.sensor_count),
                        "space": space,
                        "leak_view": "two_leak",
                        "measurement_mode": "clean",
                        "scenario_index": scenario,
                        "method": "nnls",
                    },
                    matrix_space,
                    np.asarray(observation, dtype=np.float64),
                    laplacian,
                    square_root,
                    0.0,
                    0.0,
                    exact_fit=True,
                    truth=np.asarray(true_x, dtype=np.float64),
                )

    for raw_dataset in manifest.itertuples(index=False):
        dataset = cast(Any, raw_dataset)
        dataset_dir, network_dir = dataset_paths(dataset)
        for mode in ("clean", "scenario_noisy"):
            matrix, truth_full, measurements = load_view(
                dataset_dir, "calibration", mode, "two_leak"
            )
            for space in ("all_node", "candidate"):
                matrix_space, _, _, laplacian, square_root, _ = space_context(
                    matrix, truth_full, network_dir, space
                )
                observation = measurements[0]
                configurations = [
                    ("positive_ridge", float(lambda_value), 0.0)
                    for lambda_value in GRID
                ]
                configurations += [
                    ("graph_positive_ridge", float(lambda_value), float(gamma_value))
                    for lambda_value in GRID
                    for gamma_value in GRID[1:]
                ]
                for method, lambda_value, gamma_value in configurations:
                    retain(
                        {
                            "validation_class": "retained_regularised_grid",
                            "case_id": (
                                f"{dataset.dataset_id}:{space}:{mode}:0:"
                                f"{method}:{lambda_value:.17g}:{gamma_value:.17g}"
                            ),
                            "dataset_id": dataset.dataset_id,
                            "seed": int(dataset.seed),
                            "network_size": int(dataset.network_size),
                            "sensor_count": int(dataset.sensor_count),
                            "space": space,
                            "leak_view": "two_leak",
                            "measurement_mode": mode,
                            "scenario_index": 0,
                            "method": method,
                        },
                        matrix_space,
                        np.asarray(observation, dtype=np.float64),
                        laplacian,
                        square_root,
                        lambda_value,
                        gamma_value,
                    )

    for leak_view in ("two_leak", "one_leak"):
        for raw_dataset in manifest.itertuples(index=False):
            dataset = cast(Any, raw_dataset)
            dataset_dir, network_dir = dataset_paths(dataset)
            for mode in ("clean", "scenario_noisy"):
                matrix, truth_full, measurements = load_view(
                    dataset_dir, "calibration", mode, leak_view
                )
                for space in ("all_node", "candidate"):
                    matrix_space, _, _, laplacian, square_root, _ = space_context(
                        matrix, truth_full, network_dir, space
                    )
                    for scenario, observation in enumerate(measurements):
                        for lambda_value in GRID:
                            retain(
                                {
                                    "validation_class": "retained_unrestricted_grid",
                                    "case_id": (
                                        f"{dataset.dataset_id}:{leak_view}:{space}:{mode}:"
                                        f"{scenario}:ridge:{float(lambda_value):.17g}:0"
                                    ),
                                    "dataset_id": dataset.dataset_id,
                                    "seed": int(dataset.seed),
                                    "network_size": int(dataset.network_size),
                                    "sensor_count": int(dataset.sensor_count),
                                    "space": space,
                                    "leak_view": leak_view,
                                    "measurement_mode": mode,
                                    "scenario_index": scenario,
                                    "method": "ridge",
                                },
                                matrix_space,
                                np.asarray(observation, dtype=np.float64),
                                laplacian,
                                square_root,
                                float(lambda_value),
                                0.0,
                            )

    for case in adversarial_cases():
        exact_fit = case["truth"] is not None and np.allclose(
            case["matrix"] @ case["truth"], case["observation"], rtol=0, atol=0
        )
        retain(
            {
                "validation_class": "adversarial_synthetic",
                "case_id": case["case_id"],
                "dataset_id": case["case_id"],
                "seed": 20260718,
                "network_size": case["matrix"].shape[1],
                "sensor_count": case["matrix"].shape[0],
                "space": "synthetic",
                "leak_view": "validation",
                "measurement_mode": "synthetic",
                "scenario_index": 0,
                "method": (
                    "nnls"
                    if case["lambda"] == 0 and case["gamma"] == 0
                    else (
                        "positive_ridge"
                        if case["gamma"] == 0
                        else "graph_positive_ridge"
                    )
                ),
            },
            case["matrix"],
            case["observation"],
            case["laplacian"],
            case["laplacian_sqrt"],
            case["lambda"],
            case["gamma"],
            exact_fit=exact_fit,
            truth=case["truth"] if exact_fit else None,
        )

    frame = pd.DataFrame(rows)
    diagnostics_path = output / "solver_validation_cases.csv"
    frame.to_csv(diagnostics_path, index=False)

    maximum = max(int(row["coefficient_length"]) for row in rows)

    def padded(key: str) -> np.ndarray:
        result = np.full((len(arrays), maximum), np.nan, dtype=np.float64)
        for index, item in enumerate(arrays):
            values = item[key]
            result[index, : len(values)] = values
        return result

    arrays_path = output / "solver_validation_vectors.npz"
    np.savez_compressed(
        arrays_path,
        case_ids=np.asarray([str(item["case_id"]) for item in arrays]),
        coefficient_lengths=frame["coefficient_length"].to_numpy(dtype=np.int64),
        production_coefficients=padded("x"),
        reference_coefficients=padded("reference_x"),
        production_gradients=padded("gradient"),
        reference_gradients=padded("reference_gradient"),
        truth_coefficients=padded("truth"),
    )

    failures = frame[~frame["validity_pass"]]
    counts = frame.groupby("validation_class").size().to_dict()
    gate_pass = (
        len(failures) == 0
        and counts.get("retained_clean_exact_fit") == 1040
        and counts.get("retained_regularised_grid") == 16000
        and counts.get("retained_unrestricted_grid") == 62400
        and counts.get("adversarial_synthetic") == 10
    )
    summary = {
        "protocol_id": "numerically_verified_topology_prior_replication_v1",
        "gate": "gate_1_numerical_validity",
        "status": "passed" if gate_pass else "failed",
        "corrected_test_files_read": False,
        "case_counts": counts,
        "total_cases": len(frame),
        "failed_cases": len(failures),
        "failure_reasons": cast(
            pd.Series, failures["validity_failure_reason"]
        ).value_counts().to_dict(),
        "max_production_relative_data_residual": float(
            cast(Any, frame["data_relative_residual"].max())
        ),
        "max_exact_fit_relative_data_residual": float(
            frame.loc[frame["exact_fit_required"], "data_relative_residual"].max()
        ),
        "max_production_normalised_kkt": float(
            frame[
                [
                    "kkt_stationarity_normalised",
                    "kkt_dual_normalised",
                    "kkt_complementarity_normalised",
                    "kkt_projected_gradient_lipschitz_normalised",
                ]
            ].max(axis=1).max()
        ),
        "max_reference_normalised_kkt": float(
            frame[
                [
                    "reference_kkt_stationarity_normalised",
                    "reference_kkt_dual_normalised",
                    "reference_kkt_complementarity_normalised",
                    "reference_kkt_projected_gradient_lipschitz_normalised",
                ]
            ].max(axis=1).max()
        ),
        "max_unrestricted_stationarity": float(
            cast(Any, frame["stationarity_stationarity_normalised"].max())
        ),
        "max_unrestricted_reference_stationarity": float(
            cast(Any, frame["reference_stationarity_stationarity_normalised"].max())
        ),
        "max_protocol_objective_gap": float(
            cast(Any, frame["comparison_objective_gap_protocol"].max())
        ),
        "max_problem_scaled_objective_gap": float(
            cast(Any, frame["comparison_objective_gap_problem_scaled"].max())
        ),
        "production_backend": "scipy.optimize.nnls",
        "independent_reference": "scipy.optimize.lsq_linear(method='bvls')",
    }
    summary_path = output / "solver_validity_summary.json"
    summary_path.write_text(json.dumps(summary, indent=2, sort_keys=True) + "\n")

    decision_text = (
        "All frozen Gate 1 requirements pass. Corrected calibration may proceed, "
        "but corrected test access remains blocked until selections and their "
        "hashes are frozen."
        if gate_pass
        else "Gate 1 fails. Scientific performance comparison is blocked and the "
        "workstream must remain numerically invalid."
    )
    report = f"""# Solver Validity Report

**Decision Gate 1:** {summary['status'].upper()}  
**Corrected test files read:** no

The production bounded solver is SciPy's dedicated NNLS implementation on the
augmented system. The independent reference is SciPy BVLS. Every objective
component, residual, scale-aware KKT diagnostic, projected-gradient diagnostic,
coefficient vector, reference vector, and gradient is recomputed and retained.

## Coverage

- retained clean exact-fit NNLS cases: {counts.get('retained_clean_exact_fit', 0)};
- retained regularised matrix/grid cases: {counts.get('retained_regularised_grid', 0)};
- retained unrestricted Ridge grid cases: {counts.get('retained_unrestricted_grid', 0)};
- adversarial synthetic cases: {counts.get('adversarial_synthetic', 0)};
- failed validity gates: {len(failures)}.

## Maximum diagnostics

- exact-fit relative data residual: `{summary['max_exact_fit_relative_data_residual']:.6e}`;
- production normalised KKT diagnostic: `{summary['max_production_normalised_kkt']:.6e}`;
- reference normalised KKT diagnostic: `{summary['max_reference_normalised_kkt']:.6e}`;
- unrestricted production stationarity: `{summary['max_unrestricted_stationarity']:.6e}`;
- unrestricted reference stationarity: `{summary['max_unrestricted_reference_stationarity']:.6e}`;
- protocol objective gap: `{summary['max_protocol_objective_gap']:.6e}`;
- stronger problem-scaled objective gap: `{summary['max_problem_scaled_objective_gap']:.6e}`.

## Decision

{decision_text}
"""
    report_path = output / "SOLVER_VALIDITY_REPORT.md"
    report_path.write_text(report, encoding="utf-8")

    manifest_payload = {
        "protocol_id": summary["protocol_id"],
        "source_commit": subprocess.check_output(
            ["git", "rev-parse", "HEAD"], cwd=ROOT, text=True
        ).strip(),
        "protocol_sha256": sha256(PROTOCOL),
        "solver_source_sha256": sha256(SOLVER_SOURCE),
        "artifacts": {
            path.name: {"bytes": path.stat().st_size, "sha256": sha256(path)}
            for path in (diagnostics_path, arrays_path, summary_path, report_path)
        },
    }
    manifest_path = output / "solver_validity_manifest.json"
    manifest_path.write_text(json.dumps(manifest_payload, indent=2, sort_keys=True) + "\n")
    print(json.dumps({"gate_1": summary["status"], "cases": len(frame)}, sort_keys=True))
    if not gate_pass:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
