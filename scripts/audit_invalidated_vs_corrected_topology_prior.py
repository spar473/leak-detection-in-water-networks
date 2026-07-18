#!/usr/bin/env python3
"""Reconstruct and audit invalidated Phase 4 outputs against corrected results."""

from __future__ import annotations

import argparse
import hashlib
import json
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
    assess_bounded_solution,
    build_augmented_system,
    compare_solutions,
    objective_diagnostics,
    result_scalar_record,
    solve_verified_bounded,
    solve_verified_unrestricted,
    unrestricted_stationarity,
)
from run_phase4_graph_structured_inverse import (  # noqa: E402
    dataset_paths,
    distance_context,
    load_view,
    space_context,
)
from run_phase4_graph_structured_inverse import (  # noqa: E402
    solve as invalidated_solve,
)

WORKSTREAM = (
    ROOT
    / "results"
    / "workstreams"
    / "numerically_verified_topology_prior_replication_v1"
)
DEFAULT_INVALIDATED = WORKSTREAM / "invalidated_reconstruction"
DEFAULT_CORRECTED = WORKSTREAM / "replication_final_v3"
DEFAULT_OUTPUT = WORKSTREAM / "invalidated_vs_corrected_audit"
INDEX = [
    "dataset_id",
    "space",
    "leak_view",
    "measurement_mode",
    "scenario_index",
    "method",
]
LOWER_METRICS = (
    "mean_matched_graph_distance",
    "top_1_graph_distance",
    "inspection_nodes_to_all_true",
    "effective_support_size",
)
HIGHER_METRICS = ("top_5_complete_support", "exact_support_recovery")


def refuse_nonempty(path: Path) -> None:
    if path.exists() and any(path.iterdir()):
        raise FileExistsError(f"Refusing to overwrite non-empty audit output: {path}")


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def corrected_vector_map(corrected: Path, view: str) -> dict[str, np.ndarray]:
    result: dict[str, np.ndarray] = {}
    for path in sorted((corrected / view / "test" / "per_solve").glob("*.npz")):
        package = np.load(path)
        for case_id, length, values in zip(
            package["case_ids"],
            package["coefficient_lengths"],
            package["production_coefficients"],
            strict=True,
        ):
            key = str(case_id)
            if key in result:
                raise RuntimeError(f"Duplicate corrected case id: {key}")
            result[key] = np.asarray(values[: int(length)], dtype=np.float64)
    return result


def unrestricted_invalidated_record(
    system: Any,
    x: np.ndarray,
    backend_success: bool,
    reference: Any,
) -> dict[str, Any]:
    objective = objective_diagnostics(system, x)
    stationarity = unrestricted_stationarity(
        system.augmented_matrix, system.augmented_observation, x
    )
    comparison = compare_solutions(
        system,
        x,
        reference.reference_x,
        objective,
        reference.reference_objective,
    )
    reasons = []
    if not backend_success or not np.isfinite(x).all():
        reasons.append("production_backend_unsuccessful_or_nonfinite")
    if objective.consistency_relative_error > 1e-12:
        reasons.append("objective_component_inconsistency")
    if stationarity.stationarity_normalised > 1e-8:
        reasons.append("unrestricted_stationarity")
    if not reference.reference_success:
        reasons.append("reference_solver_unsuccessful_or_nonfinite")
    if reference.reference_stationarity.stationarity_normalised > 1e-6:
        reasons.append("reference_stationarity")
    if comparison.objective_gap_protocol > 1e-10:
        reasons.append("independent_objective_gap")
    return {
        "invalidated_backend_success": backend_success,
        "invalidated_validity_pass": not reasons,
        "invalidated_validity_failure_reason": ";".join(reasons),
        "invalidated_objective_full": objective.full,
        "invalidated_objective_data_fit": objective.data_fit,
        "invalidated_stationarity_normalised": stationarity.stationarity_normalised,
        "invalidated_reference_stationarity_normalised": (
            reference.reference_stationarity.stationarity_normalised
        ),
        "invalidated_objective_gap_protocol": comparison.objective_gap_protocol,
        "invalidated_objective_gap_problem_scaled": (
            comparison.objective_gap_problem_scaled
        ),
        "invalidated_reference_coefficient_l2_difference": (
            comparison.coefficient_l2_difference
        ),
    }


def bounded_invalidated_record(
    system: Any,
    x: np.ndarray,
    backend_success: bool,
    runtime: float,
    iterations: int | None,
) -> dict[str, Any]:
    reference = solve_verified_bounded(system)
    result = assess_bounded_solution(
        system,
        x,
        backend_success=backend_success,
        backend_status=1 if backend_success else -1,
        backend_message="invalidated Phase 4 TRF replay",
        backend_iterations=iterations,
        backend_function_evaluations=None,
        runtime_seconds=runtime,
        reference_x=reference.reference_x,
        reference_success=reference.reference_success,
        reference_status=reference.reference_status,
        reference_message=reference.reference_message,
        reference_iterations=reference.reference_iterations,
        reference_runtime_seconds=reference.reference_runtime_seconds,
    )
    scalar = result_scalar_record(result)
    return {
        "invalidated_backend_success": result.backend_success,
        "invalidated_validity_pass": result.validity_pass,
        "invalidated_validity_failure_reason": result.validity_failure_reason,
        "invalidated_objective_full": result.objective.full,
        "invalidated_objective_data_fit": result.objective.data_fit,
        "invalidated_stationarity_normalised": result.kkt.stationarity_normalised,
        "invalidated_reference_stationarity_normalised": (
            result.reference_kkt.stationarity_normalised
        ),
        "invalidated_objective_gap_protocol": (
            result.comparison.objective_gap_protocol
        ),
        "invalidated_objective_gap_problem_scaled": (
            result.comparison.objective_gap_problem_scaled
        ),
        "invalidated_reference_coefficient_l2_difference": (
            result.comparison.coefficient_l2_difference
        ),
        "invalidated_projected_gradient_normalised": scalar[
            "kkt_projected_gradient_lipschitz_normalised"
        ],
    }


def comparison_record(
    matrix: np.ndarray,
    invalidated_x: np.ndarray,
    corrected_x: np.ndarray,
) -> dict[str, Any]:
    delta = invalidated_x - corrected_x
    denominator = max(float(np.linalg.norm(corrected_x)), np.finfo(float).tiny)
    invalidated_ranking = np.argsort(-invalidated_x, kind="stable")
    corrected_ranking = np.argsort(-corrected_x, kind="stable")
    invalidated_support = set(np.flatnonzero(invalidated_x > 1e-8).tolist())
    corrected_support = set(np.flatnonzero(corrected_x > 1e-8).tolist())
    prediction_denominator = max(
        float(np.linalg.norm(matrix @ corrected_x)), np.finfo(float).tiny
    )
    relative_l2 = float(np.linalg.norm(delta) / denominator)
    return {
        "invalidated_corrected_coefficient_l1_difference": float(
            np.linalg.norm(delta, ord=1)
        ),
        "invalidated_corrected_coefficient_l2_difference": float(np.linalg.norm(delta)),
        "invalidated_corrected_coefficient_relative_l2_difference": relative_l2,
        "invalidated_corrected_coefficient_linf_difference": float(
            np.linalg.norm(delta, ord=np.inf)
        ),
        "invalidated_corrected_prediction_relative_difference": float(
            np.linalg.norm(matrix @ invalidated_x - matrix @ corrected_x)
            / prediction_denominator
        ),
        "invalidated_corrected_top1_same": bool(
            invalidated_ranking[0] == corrected_ranking[0]
        ),
        "invalidated_corrected_ranking_same": bool(
            np.array_equal(invalidated_ranking, corrected_ranking)
        ),
        "invalidated_corrected_support_same": (
            invalidated_support == corrected_support
        ),
        "invalidated_corrected_support_symmetric_difference": len(
            invalidated_support ^ corrected_support
        ),
        "material_coefficient_change": relative_l2 > 1e-6,
    }


def reconstruct_view(
    invalidated: Path,
    corrected: Path,
    view: str,
) -> tuple[pd.DataFrame, list[np.ndarray], list[str]]:
    prefix = "" if view == "two_leak" else "one_leak_"
    selections = pd.read_csv(invalidated / f"{prefix}calibration_selections.csv")
    manifest = pd.read_csv(invalidated / "dataset_manifest.csv").set_index("dataset_id")
    corrected_rows = pd.read_csv(
        corrected / view / "test" / "test_results.csv.gz", low_memory=False
    ).set_index("case_id")
    corrected_vectors = corrected_vector_map(corrected, view)
    rows: list[dict[str, Any]] = []
    vectors: list[np.ndarray] = []
    case_ids: list[str] = []
    for selection in selections.to_dict(orient="records"):
        dataset_id = str(selection["dataset_id"])
        dataset = manifest.loc[dataset_id]
        dataset_dir, network_dir = dataset_paths(dataset)
        matrix, truth_full, measurements = load_view(
            dataset_dir, "test", selection["measurement_mode"], view
        )
        matrix_space, _, nodes, laplacian, square_root, _ = space_context(
            matrix, truth_full, network_dir, selection["space"]
        )
        graph_distances, geographic = distance_context(network_dir / "network.json")
        for scenario, (observation, truth) in enumerate(
            zip(measurements, truth_full, strict=True)
        ):
            method = str(selection["method"])
            lambda_value = float(selection["lambda"])
            gamma_value = float(selection["gamma"])
            x, success, runtime, iterations = invalidated_solve(
                method,
                matrix_space,
                np.asarray(observation, dtype=np.float64),
                square_root,
                lambda_value,
                gamma_value,
            )
            x = np.asarray(x, dtype=np.float64)
            system = build_augmented_system(
                matrix_space,
                np.asarray(observation, dtype=np.float64),
                laplacian,
                square_root,
                lambda_value,
                gamma_value,
            )
            if method == "ridge":
                reference = solve_verified_unrestricted(system)
                diagnostic = unrestricted_invalidated_record(
                    system, x, bool(success), reference
                )
            else:
                diagnostic = bounded_invalidated_record(
                    system, x, bool(success), float(runtime), iterations
                )
            full_prediction = np.zeros(graph_distances.shape[0], dtype=np.float64)
            full_prediction[nodes] = x
            metrics = case_metrics(
                np.asarray(truth, dtype=np.float64),
                full_prediction,
                graph_distances,
                geographic,
                laplacian,
                nodes,
            )
            case_id = (
                f"{dataset_id}:{view}:{selection['space']}:"
                f"{selection['measurement_mode']}:test:{scenario}:{method}"
            )
            corrected_row = corrected_rows.loc[case_id]
            corrected_x = corrected_vectors[case_id]
            rows.append(
                {
                    "case_id": case_id,
                    "dataset_id": dataset_id,
                    "seed": int(dataset.seed),
                    "network_size": int(dataset.network_size),
                    "sensor_count": int(dataset.sensor_count),
                    "space": selection["space"],
                    "leak_view": view,
                    "measurement_mode": selection["measurement_mode"],
                    "scenario_index": scenario,
                    "method": method,
                    "invalidated_lambda": lambda_value,
                    "invalidated_gamma": gamma_value,
                    "corrected_lambda": float(corrected_row["lambda"]),
                    "corrected_gamma": float(corrected_row["gamma"]),
                    "corrected_validity_pass": bool(
                        corrected_row["validity_pass"]
                    ),
                    "corrected_validity_failure_reason": corrected_row[
                        "validity_failure_reason"
                    ],
                    **diagnostic,
                    **{
                        f"invalidated_metric_{key}": value
                        for key, value in metrics.items()
                    },
                    **comparison_record(matrix_space, x, corrected_x),
                }
            )
            vectors.append(x)
            case_ids.append(case_id)
        print(json.dumps({"reconstructed": dataset_id, "view": view, "method": selection["method"]}))
    return pd.DataFrame(rows), vectors, case_ids


def selection_audit(invalidated: Path, corrected: Path) -> pd.DataFrame:
    outputs = []
    keys = ["dataset_id", "space", "measurement_mode", "method"]
    for view in ("two_leak", "one_leak"):
        prefix = "" if view == "two_leak" else "one_leak_"
        old = pd.read_csv(invalidated / f"{prefix}calibration_selections.csv")
        new = pd.read_csv(corrected / view / "calibration" / "calibration_selections.csv")
        merged = old.merge(new, on=keys, suffixes=("_invalidated", "_corrected"))
        merged["leak_view"] = view
        merged["lambda_changed"] = ~np.isclose(
            merged.lambda_invalidated, merged.lambda_corrected, rtol=0, atol=0
        )
        merged["gamma_changed"] = ~np.isclose(
            merged.gamma_invalidated, merged.gamma_corrected, rtol=0, atol=0
        )
        merged["configuration_changed"] = (
            merged.lambda_changed | merged.gamma_changed
        )
        outputs.append(merged)
    return pd.concat(outputs, ignore_index=True)


def claim_effect_audit(
    invalidated_cases: pd.DataFrame,
    corrected: Path,
) -> pd.DataFrame:
    old = invalidated_cases.copy()
    old = old.set_index(INDEX)
    corrected_frames = []
    for view in ("two_leak", "one_leak"):
        corrected_frames.append(
            pd.read_csv(corrected / view / "test" / "test_results.csv.gz", low_memory=False)
        )
    new = pd.concat(corrected_frames, ignore_index=True).set_index(INDEX)
    rows = []
    group_keys = ["leak_view", "space", "measurement_mode"]
    for source, frame in (("invalidated", old), ("corrected", new)):
        graph = frame.xs("graph_positive_ridge", level="method")
        positive = frame.xs("positive_ridge", level="method")
        paired = graph.join(positive, lsuffix="_graph", rsuffix="_positive")
        if source == "corrected":
            paired = paired[
                paired.validity_pass_graph & paired.validity_pass_positive
            ]
        for metric in LOWER_METRICS + HIGHER_METRICS:
            if source == "invalidated":
                name = f"invalidated_metric_{metric}"
            else:
                name = metric
            if metric in LOWER_METRICS:
                effect = paired[f"{name}_positive"] - paired[f"{name}_graph"]
            else:
                effect = paired[f"{name}_graph"] - paired[f"{name}_positive"]
            values = cast(pd.Series, effect).rename("effect").reset_index()
            for identity, group in values.groupby(group_keys):
                identity_values = cast(tuple[Any, ...], identity)
                rows.append(
                    {
                        "source": source,
                        **dict(zip(group_keys, identity_values, strict=True)),
                        "metric": metric,
                        "valid_pairs": len(group),
                        "mean_effect": float(group.effect.mean()),
                        "wins": int((group.effect > 1e-12).sum()),
                        "losses": int((group.effect < -1e-12).sum()),
                        "ties": int((group.effect.abs() <= 1e-12).sum()),
                    }
                )
    effect = pd.DataFrame(rows)
    old_effect = effect[effect.source.eq("invalidated")].drop(columns="source")
    new_effect = effect[effect.source.eq("corrected")].drop(columns="source")
    keys = [*group_keys, "metric"]
    result = old_effect.merge(new_effect, on=keys, suffixes=("_invalidated", "_corrected"))
    result["effect_change"] = result.mean_effect_corrected - result.mean_effect_invalidated
    result["direction_reversed"] = (
        np.sign(result.mean_effect_corrected) != np.sign(result.mean_effect_invalidated)
    )
    return result


def write_vectors(path: Path, rows: pd.DataFrame, vectors: list[np.ndarray]) -> None:
    maximum = max(map(len, vectors))
    padded = np.full((len(vectors), maximum), np.nan, dtype=np.float64)
    lengths = []
    for index, vector in enumerate(vectors):
        padded[index, : len(vector)] = vector
        lengths.append(len(vector))
    np.savez_compressed(
        path,
        case_ids=rows.case_id.to_numpy(dtype=str),
        coefficient_lengths=np.asarray(lengths, dtype=np.int64),
        invalidated_coefficients=padded,
    )


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--invalidated-dir", type=Path, default=DEFAULT_INVALIDATED)
    parser.add_argument("--corrected-dir", type=Path, default=DEFAULT_CORRECTED)
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args()
    invalidated = args.invalidated_dir.resolve()
    corrected = args.corrected_dir.resolve()
    output = args.output_dir.resolve()
    refuse_nonempty(output)
    output.mkdir(parents=True)

    frames = []
    vectors: list[np.ndarray] = []
    for view in ("two_leak", "one_leak"):
        frame, view_vectors, _ = reconstruct_view(invalidated, corrected, view)
        frames.append(frame)
        vectors.extend(view_vectors)
    cases = pd.concat(frames, ignore_index=True)
    cases_path = output / "invalidated_corrected_case_audit.csv.gz"
    cases.to_csv(
        cases_path,
        index=False,
        compression={"method": "gzip", "mtime": 0},
    )
    vectors_path = output / "invalidated_coefficients.npz"
    write_vectors(vectors_path, cases, vectors)
    selections = selection_audit(invalidated, corrected)
    selections_path = output / "selection_audit.csv"
    selections.to_csv(selections_path, index=False)
    effects = claim_effect_audit(cases, corrected)
    effects_path = output / "claim_effect_audit.csv"
    effects.to_csv(effects_path, index=False)

    by_method = (
        cases.groupby(["leak_view", "method"])
        .agg(
            rows=("case_id", "size"),
            invalidated_backend_successes=("invalidated_backend_success", "sum"),
            invalidated_valid_solves=("invalidated_validity_pass", "sum"),
            corrected_valid_solves=("corrected_validity_pass", "sum"),
            material_coefficient_changes=("material_coefficient_change", "sum"),
            top1_changes=("invalidated_corrected_top1_same", lambda value: (~value).sum()),
            ranking_changes=(
                "invalidated_corrected_ranking_same",
                lambda value: (~value).sum(),
            ),
            mean_relative_coefficient_change=(
                "invalidated_corrected_coefficient_relative_l2_difference",
                "mean",
            ),
        )
        .reset_index()
    )
    method_path = output / "method_audit_summary.csv"
    by_method.to_csv(method_path, index=False)
    summary = {
        "protocol_id": "numerically_verified_topology_prior_replication_v1",
        "invalidated_source": "reconstructed Phase 4 source; diagnostic only",
        "rows": len(cases),
        "invalidated_backend_successes": int(cases.invalidated_backend_success.sum()),
        "invalidated_numerically_valid_solves": int(
            cases.invalidated_validity_pass.sum()
        ),
        "invalidated_numerically_invalid_solves": int(
            (~cases.invalidated_validity_pass).sum()
        ),
        "corrected_numerically_invalid_solves": int(
            (~cases.corrected_validity_pass).sum()
        ),
        "material_coefficient_changes": int(cases.material_coefficient_change.sum()),
        "top1_ranking_changes": int(
            (~cases.invalidated_corrected_top1_same).sum()
        ),
        "full_ranking_changes": int(
            (~cases.invalidated_corrected_ranking_same).sum()
        ),
        "selection_rows": len(selections),
        "selection_configuration_changes": int(
            selections.configuration_changed.sum()
        ),
        "claim_effect_direction_reversals": int(effects.direction_reversed.sum()),
        "consequence": (
            "Phase 4 backend success did not establish numerical validity. The "
            "corrected replication also fails the positive-claim contract."
        ),
        "artifacts": {
            path.name: {"bytes": path.stat().st_size, "sha256": sha256(path)}
            for path in (cases_path, vectors_path, selections_path, effects_path, method_path)
        },
    }
    (output / "audit_summary.json").write_text(
        json.dumps(summary, indent=2, sort_keys=True) + "\n"
    )
    print(json.dumps(summary, sort_keys=True))


if __name__ == "__main__":
    main()
