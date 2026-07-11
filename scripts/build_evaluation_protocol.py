# ruff: noqa: E402, E501, I001
"""Build the July 2026 grouped calibration/test evaluation protocol outputs.

This workflow reuses the completed sensor-density methodology-deep-dive
scenarios.  It never writes to data/current or results/current.  Selection is
performed on calibration scenarios only; test labels are used only for frozen
test evaluation and explicitly labelled oracle diagnostics.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable, Sequence

import networkx as nx
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
FORWARD = ROOT / "forward-model-refined"
INVERSE = ROOT / "inverse-model"
for path in (ROOT, FORWARD, INVERSE):
    if str(path) not in sys.path:
        sys.path.insert(0, str(path))

from core.hydraulics import HeadLossModel  # noqa: E402
from core.solver import HydraulicSolver  # noqa: E402
from utils.loaders import load_network_from_json  # noqa: E402

from scripts.build_methodology_deep_dive import (  # noqa: E402
    GridCase,
    column_metrics,
    discover_cases,
    graph_context,
    l_curve_corner,
    load_scenario,
    solve_l1_path_by_lambda,
    solve_model,
)


DEFAULT_OUTPUT = ROOT / "results/next_phase/evaluation_protocol_20260711"
DEFAULT_DEEP_DIVE = ROOT / "results/current/methodology_deep_dive_20260710"
GRID_DATA = ROOT / "data/current/sensor_density_full_scenario_grid_v1"
GRID_RESULTS = ROOT / "results/current/sensor_density_full_scenario_grid_v1"
SPLIT_SEED = 20260711
BOOTSTRAP_RESAMPLES = 2000
CALIBRATION_FRACTION = 0.52
PARAMETER_COVERAGE_TARGET = 0.80
MODELS = ("ridge", "lasso", "elastic_net")
MEASUREMENT_MODES = ("clean", "scenario_noisy")
PARAMETER_METHODS = (
    "residual_minimum",
    "l_curve",
    "calibration_graph_primary",
    "calibration_coverage_burden_primary",
)
PARAMETER_SELECTION_COLUMNS = [
    "dataset",
    "dataset_role",
    "model",
    "measurement_mode",
    "parameter_selection_method",
    "selection_policy",
    "selected_parameter",
    "selected_lambda",
    "evaluation_role",
    "calibration_metric",
    "split_seed",
    "grouping_unit",
    "leak_labels_used_for_selection",
    "deployable_or_oracle",
    "is_deployable",
    "sample_count",
    "mean_graph_distance",
    "median_graph_distance",
    "within_1_hop_success",
    "within_2_hop_success",
    "within_3_hop_success",
    "top_1_complete_support",
    "top_3_complete_support",
    "top_5_complete_support",
    "complete_support_coverage",
    "mean_geographic_error_m",
    "median_geographic_error_m",
    "mean_candidate_burden",
    "p90_candidate_burden",
    "residual_norm",
    "mean_graph_distance_ci_low",
    "mean_graph_distance_ci_high",
    "complete_support_coverage_ci_low",
    "complete_support_coverage_ci_high",
    "confidence_interval_method",
    "oracle_gap",
    "calibration_target_status",
    "target_status",
    "source_file",
    "notes",
]
CANDIDATE_COLUMNS = [
    "dataset",
    "dataset_role",
    "model",
    "measurement_mode",
    "selected_parameter",
    "target_coverage",
    "rule_type",
    "rule_parameter",
    "evaluation_role",
    "selection_policy",
    "calibration_metric",
    "split_seed",
    "grouping_unit",
    "leak_labels_used_for_selection",
    "deployable_or_oracle",
    "is_deployable",
    "sample_count",
    "complete_support_coverage",
    "any_hit_coverage",
    "coverage_shortfall",
    "calibration_target_status",
    "target_status",
    "mean_candidate_count",
    "median_candidate_count",
    "p90_candidate_count",
    "top_candidate_graph_error",
    "within_2_hop_top_candidate_success",
    "complete_support_coverage_ci_low",
    "complete_support_coverage_ci_high",
    "mean_candidate_count_ci_low",
    "mean_candidate_count_ci_high",
    "confidence_interval_method",
    "policy_transferred_across_datasets",
    "source_file",
    "notes",
]
HYDRAULIC_COLUMNS = [
    "dataset",
    "dataset_role",
    "network_size",
    "sensor_count",
    "scenario_id",
    "sample_id",
    "seed",
    "leak_nodes",
    "leak_multiplier",
    "original_solver_status",
    "initial_residual",
    "final_residual",
    "scaled_continuity_residual",
    "scaled_head_loss_residual",
    "iteration_count",
    "finite_state_status",
    "source_reachability",
    "connected_component_status",
    "total_source_supply",
    "total_nodal_demand",
    "minimum_head",
    "maximum_head",
    "condition_number",
    "warm_start_status",
    "failure_category",
    "optional_retry_strategy",
    "retry_result",
    "source_file",
    "notes",
]


@dataclass(frozen=True)
class SplitIndex:
    calibration: np.ndarray
    test: np.ndarray


def stable_seed(*parts: object) -> int:
    payload = "|".join(str(part) for part in parts).encode("utf-8")
    return int.from_bytes(hashlib.sha256(payload).digest()[:8], "big") % (2**32 - 1)


def source_pointer(path: Path) -> str:
    resolved = Path(path).resolve()
    try:
        return resolved.relative_to(ROOT).as_posix()
    except ValueError:
        return str(resolved)


def deterministic_group_split(
    group_ids: Sequence[str], split_seed: int, calibration_fraction: float = CALIBRATION_FRACTION
) -> dict[str, str]:
    """Assign whole groups deterministically, with both roles when possible."""

    unique = sorted(set(str(group) for group in group_ids))
    if len(unique) < 2:
        raise ValueError("At least two groups are required for calibration/test splitting")
    ordered = sorted(unique, key=lambda group: (stable_seed(split_seed, group), group))
    calibration_count = int(round(len(ordered) * float(calibration_fraction)))
    calibration_count = min(max(calibration_count, 1), len(ordered) - 1)
    calibration = set(ordered[:calibration_count])
    return {group: ("calibration" if group in calibration else "test") for group in unique}


def validate_split_manifest(frame: pd.DataFrame, expected_samples: int | None = None) -> dict[str, int]:
    required = {"sample_id", "scenario_id", "assigned_role", "grouping_unit", "dataset"}
    missing = required - set(frame.columns)
    if missing:
        raise ValueError(f"Split manifest is missing columns: {sorted(missing)}")
    if frame["sample_id"].duplicated().any():
        raise ValueError("Duplicate sample IDs are present")
    evaluation = frame[frame["assigned_role"].isin(["calibration", "test"])]
    overlap = (
        evaluation.groupby(["dataset", "scenario_id"])["assigned_role"].nunique().gt(1).sum()
        if not evaluation.empty
        else 0
    )
    if overlap:
        raise ValueError(f"{overlap} scenarios overlap calibration and test")
    if expected_samples is not None and len(frame) != int(expected_samples):
        raise ValueError(f"Expected {expected_samples} samples, found {len(frame)}")
    return {
        "total_samples": int(len(frame)),
        "training_samples": int((frame["assigned_role"] == "training").sum()),
        "calibration_samples": int((frame["assigned_role"] == "calibration").sum()),
        "test_samples": int((frame["assigned_role"] == "test").sum()),
        "calibration_test_overlap": int(overlap),
        "duplicate_sample_ids": int(frame["sample_id"].duplicated().sum()),
    }


def bootstrap_ci(values: Iterable[float], seed: int, resamples: int = BOOTSTRAP_RESAMPLES) -> tuple[float, float]:
    array = np.asarray([value for value in values if np.isfinite(float(value))], dtype=float)
    if array.size == 0:
        return float("nan"), float("nan")
    if array.size == 1:
        return float(array[0]), float(array[0])
    rng = np.random.default_rng(int(seed))
    indices = rng.integers(0, array.size, size=(int(resamples), array.size))
    means = array[indices].mean(axis=1)
    return float(np.quantile(means, 0.025)), float(np.quantile(means, 0.975))


def parameter_choice(frame: pd.DataFrame, policy: str, coverage_target: float = PARAMETER_COVERAGE_TARGET) -> pd.Series | None:
    """Select one calibration row using the preregistered deterministic hierarchy."""

    if frame.empty:
        return None
    rows = frame.copy()
    if "evaluation_role" in rows.columns:
        rows = rows[rows["evaluation_role"] == "calibration_selection"].copy()
    if rows.empty:
        return None
    if policy == "graph_primary":
        ordered = rows.sort_values(
            [
                "mean_graph_distance",
                "within_2_hop_success",
                "top_5_complete_support",
                "mean_candidate_burden",
                "parameter_order",
            ],
            ascending=[True, False, False, True, True],
            kind="stable",
        )
        return ordered.iloc[0]
    if policy == "coverage_burden_primary":
        feasible = rows[rows["top_5_complete_support"] >= float(coverage_target)].copy()
        if feasible.empty:
            return None
        ordered = feasible.sort_values(
            ["p90_candidate_burden", "mean_candidate_burden", "mean_graph_distance", "parameter_order"],
            ascending=[True, True, True, True],
            kind="stable",
        )
        return ordered.iloc[0]
    if policy == "residual_minimum":
        return rows.sort_values(["residual_norm", "parameter_order"], kind="stable").iloc[0]
    raise ValueError(f"Unknown parameter-selection policy: {policy}")


def select_candidate_rule(frame: pd.DataFrame, target: float) -> tuple[pd.Series | None, str]:
    rows = frame.copy()
    if "evaluation_role" in rows.columns:
        rows = rows[rows["evaluation_role"] == "calibration_selection"].copy()
    feasible = rows[rows["complete_support_coverage"] >= float(target)].copy()
    if feasible.empty:
        return None, "target_not_achieved"
    ordered = feasible.sort_values(
        ["p90_candidate_count", "mean_candidate_count", "top_candidate_graph_error", "rule_order", "parameter_order"],
        ascending=[True, True, True, True, True],
        kind="stable",
    )
    return ordered.iloc[0], "target_achieved"


def classify_hydraulic_failure(
    status: str,
    message: str,
    final_residual: float,
    scaled_continuity_residual: float,
    connected: bool,
    source_reachable: bool,
    finite: bool,
) -> str:
    if status == "ok":
        return "success"
    if not connected:
        return "topology_disconnected"
    if not source_reachable:
        return "source_unreachable"
    if not finite:
        return "nonfinite_state"
    lower = str(message).lower()
    if "not making good progress" in lower or "stagn" in lower:
        return "optimizer_stagnation"
    if np.isfinite(scaled_continuity_residual) and scaled_continuity_residual > 1e-3:
        return "continuity_residual_failed"
    if np.isfinite(final_residual):
        return "headloss_residual_failed"
    return "unknown_failure"


def true_nodes(truth: np.ndarray) -> list[int]:
    return np.where(np.asarray(truth, dtype=float) > 1e-8)[0].astype(int).tolist()


def ranked_candidate_indices(scores: np.ndarray) -> np.ndarray:
    """Return a stable absolute-score ranking with source/reference node 0 excluded."""

    order = np.argsort(-np.abs(np.asarray(scores, dtype=float)), kind="stable")
    return np.asarray([int(index) for index in order if int(index) != 0], dtype=int)


def evaluation_candidate_set(scores: np.ndarray, rule: str, value: float, corr: np.ndarray) -> set[int]:
    order = ranked_candidate_indices(scores)
    if rule == "topk":
        return set(map(int, order[: max(1, int(value))]))
    if rule == "score_mass":
        magnitudes = np.abs(np.asarray(scores, dtype=float)).copy()
        magnitudes[0] = 0.0
        total = float(np.sum(magnitudes))
        if total <= 1e-30:
            return {int(order[0])}
        selected: set[int] = set()
        cumulative = 0.0
        for node in order:
            selected.add(int(node))
            cumulative += float(magnitudes[int(node)])
            if cumulative / total >= float(value):
                break
        return selected
    if rule == "ambiguity_family":
        seeds = order[: max(1, int(value))]
        selected = set(map(int, seeds))
        for seed in seeds:
            neighbours = np.where(np.abs(corr[int(seed), :]) >= 0.98)[0]
            selected.update(int(node) for node in neighbours if int(node) != 0)
        return selected
    raise ValueError(f"Unknown candidate rule: {rule}")


def per_sample_parameter_metrics(
    x_true: np.ndarray,
    x_pred: np.ndarray,
    y: np.ndarray,
    A: np.ndarray,
    graph_distances: np.ndarray,
    geographic_distances: np.ndarray,
) -> pd.DataFrame:
    rows: list[dict[str, float]] = []
    for truth, scores, measurement in zip(x_true, x_pred, y):
        truth_idx = true_nodes(truth)
        order = ranked_candidate_indices(scores)
        truth_set = set(truth_idx)
        top = int(order[0])
        graph_values = graph_distances[top, truth_idx] if truth_idx else np.asarray([np.nan])
        graph_error = float(np.nanmin(graph_values))
        if geographic_distances.size and truth_idx:
            geo_error = float(np.nanmin(geographic_distances[top, truth_idx]))
        else:
            geo_error = float("nan")
        positions = [int(np.where(order == node)[0][0]) + 1 for node in truth_idx]
        burden = float(max(positions)) if positions else float("nan")
        row = {
            "graph_distance": graph_error,
            "geographic_error_m": geo_error,
            "within_1_hop": float(graph_error <= 1),
            "within_2_hop": float(graph_error <= 2),
            "within_3_hop": float(graph_error <= 3),
            "top_1_complete": float(truth_set.issubset(set(order[:1]))),
            "top_3_complete": float(truth_set.issubset(set(order[:3]))),
            "top_5_complete": float(truth_set.issubset(set(order[:5]))),
            "candidate_burden": burden,
            "residual_norm": float(np.linalg.norm(measurement - A @ scores)),
            "solution_norm": float(np.linalg.norm(scores)),
        }
        rows.append(row)
    return pd.DataFrame(rows)


def aggregate_parameter_metrics(frame: pd.DataFrame) -> dict[str, float | int]:
    if frame.empty:
        return {"sample_count": 0}
    return {
        "sample_count": int(len(frame)),
        "mean_graph_distance": float(frame["graph_distance"].mean()),
        "median_graph_distance": float(frame["graph_distance"].median()),
        "within_1_hop_success": float(frame["within_1_hop"].mean()),
        "within_2_hop_success": float(frame["within_2_hop"].mean()),
        "within_3_hop_success": float(frame["within_3_hop"].mean()),
        "top_1_complete_support": float(frame["top_1_complete"].mean()),
        "top_3_complete_support": float(frame["top_3_complete"].mean()),
        "top_5_complete_support": float(frame["top_5_complete"].mean()),
        "complete_support_coverage": float(frame["top_5_complete"].mean()),
        "mean_geographic_error_m": float(frame["geographic_error_m"].mean()),
        "median_geographic_error_m": float(frame["geographic_error_m"].median()),
        "mean_candidate_burden": float(frame["candidate_burden"].mean()),
        "p90_candidate_burden": float(frame["candidate_burden"].quantile(0.90)),
        "residual_norm": float(frame["residual_norm"].mean()),
        "solution_norm": float(frame["solution_norm"].mean()),
    }


def candidate_rule_specs() -> list[tuple[str, float]]:
    return (
        [("topk", float(value)) for value in (1, 3, 5, 10, 15, 20)]
        + [("score_mass", value) for value in (0.80, 0.90, 0.95, 0.98, 0.995)]
        + [("ambiguity_family", float(value)) for value in (1, 3, 5)]
    )


def per_sample_candidate_metrics(
    x_true: np.ndarray,
    x_pred: np.ndarray,
    graph_distances: np.ndarray,
    corr: np.ndarray,
    rule: str,
    value: float,
) -> pd.DataFrame:
    rows: list[dict[str, float]] = []
    for truth, scores in zip(x_true, x_pred):
        truth_idx = true_nodes(truth)
        truth_set = set(truth_idx)
        candidates = evaluation_candidate_set(scores, rule, value, corr)
        top = int(ranked_candidate_indices(scores)[0])
        graph_error = float(np.min(graph_distances[top, truth_idx])) if truth_idx else float("nan")
        rows.append(
            {
                "complete_support": float(bool(truth_set) and truth_set.issubset(candidates)),
                "any_hit": float(bool(truth_set.intersection(candidates))),
                "candidate_count": float(len(candidates)),
                "top_candidate_graph_error": graph_error,
                "within_2_hop_top_candidate": float(graph_error <= 2),
            }
        )
    return pd.DataFrame(rows)


def aggregate_candidate_metrics(frame: pd.DataFrame) -> dict[str, float | int]:
    if frame.empty:
        return {"sample_count": 0}
    return {
        "sample_count": int(len(frame)),
        "complete_support_coverage": float(frame["complete_support"].mean()),
        "any_hit_coverage": float(frame["any_hit"].mean()),
        "mean_candidate_count": float(frame["candidate_count"].mean()),
        "median_candidate_count": float(frame["candidate_count"].median()),
        "p90_candidate_count": float(frame["candidate_count"].quantile(0.90)),
        "top_candidate_graph_error": float(frame["top_candidate_graph_error"].mean()),
        "within_2_hop_top_candidate_success": float(frame["within_2_hop_top_candidate"].mean()),
    }


def load_source_frame(case: GridCase, partition: str) -> pd.DataFrame:
    return pd.read_csv(case.scenario_dir / f"{partition}.csv")


def build_split_manifest(cases: Sequence[GridCase], output: Path) -> tuple[pd.DataFrame, dict[str, int]]:
    rows: list[dict[str, object]] = []
    for case in cases:
        metadata = json.loads((case.scenario_dir / "metadata.json").read_text(encoding="utf-8"))
        seed = int(metadata.get("seed", 0))
        evaluation_groups = [f"test:{index}" for index in range(len(load_source_frame(case, "test")))]
        assignments = deterministic_group_split(
            [f"{case.dataset}:{group}" for group in evaluation_groups], SPLIT_SEED, CALIBRATION_FRACTION
        )
        for partition in ("train", "test"):
            frame = load_source_frame(case, partition)
            leak_columns = [column for column in frame.columns if str(column).startswith("leak_")]
            for index, source_row in frame.iterrows():
                scenario_id = f"{partition}:{index}"
                grouping_unit = f"{case.dataset}:{scenario_id}"
                assigned = "training" if partition == "train" else assignments[grouping_unit]
                leak_nodes = [
                    int(column.split("_", 1)[1])
                    for column in leak_columns
                    if float(source_row[column]) > 1e-8
                ]
                rows.append(
                    {
                        "dataset": case.dataset,
                        "dataset_role": "sensor_density_grid",
                        "sample_id": f"{case.dataset}:{scenario_id}",
                        "scenario_id": scenario_id,
                        "seed": seed,
                        "measurement_mode": "clean_and_scenario_noisy",
                        "assigned_role": assigned,
                        "leak_count": len(leak_nodes),
                        "true_leak_nodes": ";".join(map(str, leak_nodes)),
                        "grouping_unit": grouping_unit,
                        "split_generation_seed": SPLIT_SEED,
                        "source_partition": partition,
                        "source_file": source_pointer(case.scenario_dir / f"{partition}.csv"),
                    }
                )
    result = pd.DataFrame(rows).sort_values(["dataset", "source_partition", "scenario_id"]).reset_index(drop=True)
    stats = validate_split_manifest(result, expected_samples=sum(len(load_source_frame(case, part)) for case in cases for part in ("train", "test")))
    result.to_csv(output / "split_manifest.csv", index=False)
    return result, stats


def split_indices(manifest: pd.DataFrame, dataset: str) -> SplitIndex:
    subset = manifest[(manifest["dataset"] == dataset) & (manifest["source_partition"] == "test")].copy()
    subset["row_index"] = subset["scenario_id"].str.split(":").str[-1].astype(int)
    return SplitIndex(
        calibration=subset.loc[subset["assigned_role"] == "calibration", "row_index"].to_numpy(dtype=int),
        test=subset.loc[subset["assigned_role"] == "test", "row_index"].to_numpy(dtype=int),
    )


def prediction_path(A: np.ndarray, y: np.ndarray, model: str, lambdas: np.ndarray) -> list[np.ndarray]:
    if model == "ridge":
        return [solve_model(A, y, model, float(alpha)) for alpha in lambdas]
    return solve_l1_path_by_lambda(A, y, lambdas, model, l1_ratio=0.5)


def parameter_row(
    case: GridCase,
    model: str,
    mode: str,
    method: str,
    policy: str,
    alpha: float | None,
    evaluation_role: str,
    per_sample: pd.DataFrame | None,
    labels_used: bool,
    source_file: Path,
    oracle_gap: float | None,
    target_status: str,
    notes: str,
) -> dict[str, object]:
    aggregate = aggregate_parameter_metrics(per_sample) if per_sample is not None else {"sample_count": 0}
    graph_ci = bootstrap_ci(
        [] if per_sample is None else per_sample["graph_distance"],
        stable_seed(SPLIT_SEED, case.dataset, model, mode, method, evaluation_role, "graph"),
    )
    support_ci = bootstrap_ci(
        [] if per_sample is None else per_sample["top_5_complete"],
        stable_seed(SPLIT_SEED, case.dataset, model, mode, method, evaluation_role, "support"),
    )
    selected = float(alpha) if alpha is not None and np.isfinite(float(alpha)) else np.nan
    return {
        "dataset": case.dataset,
        "dataset_role": "sensor_density_grid",
        "model": model,
        "measurement_mode": mode,
        "parameter_selection_method": method,
        "selection_policy": policy,
        "selected_parameter": selected,
        "selected_lambda": selected,
        "evaluation_role": evaluation_role,
        "calibration_metric": {
            "residual_minimum": "mean residual norm",
            "l_curve": "L-curve corner from mean residual and solution norms",
            "calibration_graph_primary": "graph_primary hierarchy",
            "calibration_coverage_burden_primary": "coverage_burden_primary hierarchy",
            "retrospective_test_best_graph": "test graph_primary hierarchy (oracle)",
        }.get(method, policy),
        "split_seed": SPLIT_SEED,
        "grouping_unit": "dataset + original test-row scenario ID",
        "leak_labels_used_for_selection": bool(labels_used),
        "deployable_or_oracle": "oracle" if evaluation_role == "oracle_diagnostic" else "deployable",
        "is_deployable": evaluation_role != "oracle_diagnostic",
        **aggregate,
        "mean_graph_distance_ci_low": graph_ci[0],
        "mean_graph_distance_ci_high": graph_ci[1],
        "complete_support_coverage_ci_low": support_ci[0],
        "complete_support_coverage_ci_high": support_ci[1],
        "confidence_interval_method": "deterministic percentile bootstrap over scenario rows (95%)",
        "oracle_gap": oracle_gap,
        "calibration_target_status": (
            "target_not_achieved"
            if method == "calibration_coverage_burden_primary" and alpha is None
            else "target_achieved"
            if method == "calibration_coverage_burden_primary"
            else "not_applicable"
        ),
        "target_status": target_status,
        "source_file": source_pointer(source_file),
        "notes": notes,
    }


def build_parameter_results(
    cases: Sequence[GridCase], manifest: pd.DataFrame, output: Path, n_lambdas: int
) -> tuple[pd.DataFrame, dict[tuple[str, str, str], float]]:
    lambdas = np.logspace(-10, 3, int(n_lambdas))
    output_rows: list[dict[str, object]] = []
    graph_selected: dict[tuple[str, str, str], float] = {}
    for case in cases:
        indices = split_indices(manifest, case.dataset)
        context = graph_context(case, list(range(case.node_count)))
        graph_distances = np.asarray(context["graph_distances"], dtype=float)
        geographic = np.asarray(context["geographic_distance_matrix"], dtype=float)
        for mode in MEASUREMENT_MODES:
            A, x_true, y, _, _ = load_scenario(case, mode)
            for model in MODELS:
                predictions = prediction_path(A, y, model, lambdas)
                calibration_per_sample: list[pd.DataFrame] = []
                test_per_sample: list[pd.DataFrame] = []
                calibration_rows: list[dict[str, object]] = []
                test_rows: list[dict[str, object]] = []
                for parameter_order, (alpha, prediction) in enumerate(zip(lambdas, predictions)):
                    all_metrics = per_sample_parameter_metrics(
                        x_true, prediction, y, A, graph_distances, geographic
                    )
                    cal_metrics = all_metrics.iloc[indices.calibration].reset_index(drop=True)
                    tst_metrics = all_metrics.iloc[indices.test].reset_index(drop=True)
                    calibration_per_sample.append(cal_metrics)
                    test_per_sample.append(tst_metrics)
                    calibration_rows.append(
                        {
                            "evaluation_role": "calibration_selection",
                            "lambda": float(alpha),
                            "parameter_order": parameter_order,
                            **aggregate_parameter_metrics(cal_metrics),
                        }
                    )
                    test_rows.append(
                        {
                            "evaluation_role": "test_evaluation",
                            "lambda": float(alpha),
                            "parameter_order": parameter_order,
                            **aggregate_parameter_metrics(tst_metrics),
                        }
                    )
                cal_table = pd.DataFrame(calibration_rows)
                test_table = pd.DataFrame(test_rows)
                oracle = parameter_choice(test_table.assign(evaluation_role="calibration_selection"), "graph_primary")
                assert oracle is not None
                oracle_order = int(oracle["parameter_order"])
                oracle_graph = float(oracle["mean_graph_distance"])
                selections: list[tuple[str, str, pd.Series | None, bool]] = [
                    ("residual_minimum", "residual_minimum", parameter_choice(cal_table, "residual_minimum"), False),
                    (
                        "l_curve",
                        "l_curve",
                        cal_table.iloc[
                            int(
                                np.argmin(
                                    np.abs(
                                        cal_table["lambda"].to_numpy()
                                        - l_curve_corner(
                                            cal_table.rename(
                                                columns={"mean_candidate_burden": "unused"}
                                            )[["lambda", "solution_norm", "residual_norm"]]
                                        )
                                    )
                                )
                            )
                        ],
                        False,
                    ),
                    (
                        "calibration_graph_primary",
                        "graph_primary",
                        parameter_choice(cal_table, "graph_primary"),
                        True,
                    ),
                    (
                        "calibration_coverage_burden_primary",
                        "coverage_burden_primary",
                        parameter_choice(cal_table, "coverage_burden_primary", PARAMETER_COVERAGE_TARGET),
                        True,
                    ),
                ]
                source_file = case.scenario_dir / "test.csv"
                for method, policy, selected, labels_used in selections:
                    if selected is None:
                        for role in ("calibration_selection", "test_evaluation"):
                            output_rows.append(
                                parameter_row(
                                    case,
                                    model,
                                    mode,
                                    method,
                                    policy,
                                    None,
                                    role,
                                    None,
                                    labels_used,
                                    source_file,
                                    None,
                                    "target_not_achieved",
                                    f"No calibration lambda reached Top-5 complete-support target {PARAMETER_COVERAGE_TARGET:.2f}; test was not evaluated.",
                                )
                            )
                        continue
                    order = int(selected["parameter_order"])
                    alpha = float(selected["lambda"])
                    if method == "calibration_graph_primary":
                        graph_selected[(case.dataset, model, mode)] = alpha
                    for role, metrics in (
                        ("calibration_selection", calibration_per_sample[order]),
                        ("test_evaluation", test_per_sample[order]),
                    ):
                        gap = (
                            float(metrics["graph_distance"].mean()) - oracle_graph
                            if role == "test_evaluation"
                            else np.nan
                        )
                        output_rows.append(
                            parameter_row(
                                case,
                                model,
                                mode,
                                method,
                                policy,
                                alpha,
                                role,
                                metrics,
                                labels_used,
                                source_file,
                                gap,
                                (
                                    "not_applicable"
                                    if policy != "coverage_burden_primary"
                                    else "target_achieved"
                                    if role == "calibration_selection"
                                    or float(metrics["top_5_complete"].mean()) >= PARAMETER_COVERAGE_TARGET
                                    else "target_not_achieved_on_test"
                                ),
                                "Selected on calibration scenarios only; frozen before test evaluation.",
                            )
                        )
                output_rows.append(
                    parameter_row(
                        case,
                        model,
                        mode,
                        "retrospective_test_best_graph",
                        "graph_primary",
                        float(oracle["lambda"]),
                        "oracle_diagnostic",
                        test_per_sample[oracle_order],
                        True,
                        source_file,
                        0.0,
                        "not_applicable",
                        "Non-deployable retrospective test optimum; test labels selected this lambda.",
                    )
                )
    result = pd.DataFrame(output_rows).reindex(columns=PARAMETER_SELECTION_COLUMNS)
    result.to_csv(output / "parameter_selection_results.csv", index=False)
    return result, graph_selected


def candidate_output_row(
    case: GridCase,
    model: str,
    mode: str,
    selected_lambda: float,
    target: float,
    rule: str | None,
    value: float | None,
    role: str,
    metrics: pd.DataFrame | None,
    target_status: str,
    source_file: Path,
    oracle: bool = False,
) -> dict[str, object]:
    aggregate = aggregate_candidate_metrics(metrics) if metrics is not None else {"sample_count": 0}
    coverage_ci = bootstrap_ci(
        [] if metrics is None else metrics["complete_support"],
        stable_seed(SPLIT_SEED, case.dataset, model, mode, target, rule, value, role, "coverage"),
    )
    burden_ci = bootstrap_ci(
        [] if metrics is None else metrics["candidate_count"],
        stable_seed(SPLIT_SEED, case.dataset, model, mode, target, rule, value, role, "burden"),
    )
    coverage = aggregate.get("complete_support_coverage", np.nan)
    evaluation_status = target_status
    if metrics is not None and role == "test_evaluation" and not oracle:
        evaluation_status = "target_achieved" if float(coverage) >= target else "target_not_achieved_on_test"
    return {
        "dataset": case.dataset,
        "dataset_role": "sensor_density_grid",
        "model": model,
        "measurement_mode": mode,
        "selected_parameter": selected_lambda,
        "target_coverage": target,
        "rule_type": rule,
        "rule_parameter": value,
        "evaluation_role": role,
        "selection_policy": "coverage_burden_primary",
        "calibration_metric": "complete-support target, p90 burden, mean burden, top-candidate graph error",
        "split_seed": SPLIT_SEED,
        "grouping_unit": "dataset + original test-row scenario ID",
        "leak_labels_used_for_selection": True,
        "deployable_or_oracle": "oracle" if oracle else "deployable",
        "is_deployable": not oracle,
        **aggregate,
        "coverage_shortfall": max(0.0, target - float(coverage)) if np.isfinite(float(coverage)) else np.nan,
        "calibration_target_status": "not_applicable" if oracle else target_status,
        "target_status": evaluation_status,
        "complete_support_coverage_ci_low": coverage_ci[0],
        "complete_support_coverage_ci_high": coverage_ci[1],
        "mean_candidate_count_ci_low": burden_ci[0],
        "mean_candidate_count_ci_high": burden_ci[1],
        "confidence_interval_method": "deterministic percentile bootstrap over scenario rows (95%)",
        "policy_transferred_across_datasets": False,
        "source_file": source_pointer(source_file),
        "notes": (
            "Non-deployable retrospective test rule optimum."
            if oracle
            else "Dataset-specific calibration; no cross-dataset policy transfer was attempted."
        ),
    }


def build_candidate_results(
    cases: Sequence[GridCase],
    manifest: pd.DataFrame,
    graph_selected: dict[tuple[str, str, str], float],
    output: Path,
) -> pd.DataFrame:
    rows: list[dict[str, object]] = []
    specs = candidate_rule_specs()
    for case in cases:
        indices = split_indices(manifest, case.dataset)
        context = graph_context(case, list(range(case.node_count)))
        graph_distances = np.asarray(context["graph_distances"], dtype=float)
        A = np.load(case.scenario_dir / "sensitivity_A.npy")
        _, corr = column_metrics(A)
        for mode in MEASUREMENT_MODES:
            A, x_true, y, _, _ = load_scenario(case, mode)
            for model in MODELS:
                alpha = graph_selected[(case.dataset, model, mode)]
                prediction = solve_model(A, y, model, alpha)
                metric_pairs: list[tuple[pd.DataFrame, pd.DataFrame]] = []
                calibration_grid: list[dict[str, object]] = []
                test_grid: list[dict[str, object]] = []
                for rule_order, (rule, value) in enumerate(specs):
                    metrics = per_sample_candidate_metrics(x_true, prediction, graph_distances, corr, rule, value)
                    calibration = metrics.iloc[indices.calibration].reset_index(drop=True)
                    test = metrics.iloc[indices.test].reset_index(drop=True)
                    metric_pairs.append((calibration, test))
                    calibration_grid.append(
                        {
                            "rule_type": rule,
                            "rule_parameter": value,
                            "rule_order": rule_order,
                            "parameter_order": rule_order,
                            **aggregate_candidate_metrics(calibration),
                        }
                    )
                    test_grid.append(
                        {
                            "rule_type": rule,
                            "rule_parameter": value,
                            "rule_order": rule_order,
                            "parameter_order": rule_order,
                            **aggregate_candidate_metrics(test),
                        }
                    )
                calibration_table = pd.DataFrame(calibration_grid)
                test_table = pd.DataFrame(test_grid)
                source_file = case.scenario_dir / "test.csv"
                for target in (0.80, 0.90):
                    selected, status = select_candidate_rule(calibration_table, target)
                    if selected is None:
                        for role in ("calibration_selection", "test_evaluation"):
                            rows.append(
                                candidate_output_row(
                                    case,
                                    model,
                                    mode,
                                    alpha,
                                    target,
                                    None,
                                    None,
                                    role,
                                    None,
                                    status,
                                    source_file,
                                )
                            )
                    else:
                        order = int(selected["parameter_order"])
                        for role, metrics in (
                            ("calibration_selection", metric_pairs[order][0]),
                            ("test_evaluation", metric_pairs[order][1]),
                        ):
                            rows.append(
                                candidate_output_row(
                                    case,
                                    model,
                                    mode,
                                    alpha,
                                    target,
                                    str(selected["rule_type"]),
                                    float(selected["rule_parameter"]),
                                    role,
                                    metrics,
                                    status,
                                    source_file,
                                )
                            )
                    oracle, oracle_status = select_candidate_rule(test_table, target)
                    if oracle is None:
                        rows.append(
                            candidate_output_row(
                                case,
                                model,
                                mode,
                                alpha,
                                target,
                                None,
                                None,
                                "oracle_diagnostic",
                                None,
                                oracle_status,
                                source_file,
                                oracle=True,
                            )
                        )
                    else:
                        oracle_order = int(oracle["parameter_order"])
                        rows.append(
                            candidate_output_row(
                                case,
                                model,
                                mode,
                                alpha,
                                target,
                                str(oracle["rule_type"]),
                                float(oracle["rule_parameter"]),
                                "oracle_diagnostic",
                                metric_pairs[oracle_order][1],
                                oracle_status,
                                source_file,
                                oracle=True,
                            )
                        )
    result = pd.DataFrame(rows).reindex(columns=CANDIDATE_COLUMNS)
    result.to_csv(output / "candidate_uncertainty_results.csv", index=False)
    return result


def hydraulic_initial_diagnostics(
    solver: HydraulicSolver, base_demands: np.ndarray, leaks: np.ndarray, initial_heads: np.ndarray
) -> tuple[float, float, float, np.ndarray]:
    balanced = (np.asarray(base_demands, dtype=float) + np.asarray(leaks, dtype=float)).copy()
    balanced[solver.source_index] -= float(np.sum(balanced))
    flows = solver._flows_from_heads(initial_heads)
    continuity = solver.B @ flows - balanced
    head_diff = initial_heads[solver.edge_src_idx] - initial_heads[solver.edge_tgt_idx]
    energy = head_diff - HeadLossModel.head_loss(flows, solver.r)
    continuity_residual = float(np.max(np.abs(continuity)))
    headloss_residual = float(np.max(np.abs(energy))) if len(energy) else 0.0
    flow_scale = max(float(np.sum(np.abs(balanced[solver.unknown_indices]))), 1e-12)
    head_scale = max(float(np.max(np.abs(head_diff))) if len(head_diff) else 0.0, 1e-12)
    return (
        max(continuity_residual, headloss_residual),
        continuity_residual / flow_scale,
        headloss_residual / head_scale,
        balanced,
    )


def build_hydraulic_audit(cases: Sequence[GridCase], output: Path, deep_dive: Path) -> pd.DataFrame:
    source_file = deep_dive / "local_linearity_representative_cases.csv"
    source = pd.read_csv(source_file)
    attempts = source.sort_values("status").drop_duplicates(["dataset", "sample_id", "leak_multiplier"], keep="first")
    case_map = {case.dataset: case for case in cases}
    rows: list[dict[str, object]] = []
    for dataset, dataset_attempts in attempts.groupby("dataset", sort=True):
        case = case_map[str(dataset)]
        A, x_true, _, metadata, _ = load_scenario(case, "scenario_noisy")
        network = load_network_from_json(str(case.network_path))
        solver = HydraulicSolver(network, tolerance=1e-6)
        baseline = solver.solve(network.demands, leaks=np.zeros(network.num_nodes))
        baseline_heads = (
            np.asarray(baseline["heads"], dtype=float)
            if baseline.get("converged", False)
            else np.zeros(network.num_nodes, dtype=float)
        )
        graph = nx.Graph()
        graph.add_nodes_from(int(node) for node in network.nodes)
        graph.add_edges_from((int(left), int(right)) for left, right in network.edges)
        source_node = int(network.nodes[solver.source_index])
        connected = nx.is_connected(graph) if graph.number_of_nodes() else False
        reachable = set(nx.node_connected_component(graph, source_node)) if source_node in graph else set()
        source_reachable = len(reachable) == graph.number_of_nodes()
        condition_number = float(np.linalg.cond(A))
        for attempt in dataset_attempts.itertuples(index=False):
            sample = int(attempt.sample_id)
            multiplier = float(attempt.leak_multiplier)
            truth = np.asarray(x_true[sample], dtype=float) * multiplier
            initial_residual, _, _, balanced = hydraulic_initial_diagnostics(
                solver, np.asarray(network.demands, dtype=float), truth, baseline_heads
            )
            final_residual = float(attempt.hydraulic_residual) if pd.notna(attempt.hydraulic_residual) else np.nan
            scaled_continuity = (
                float(attempt.hydraulic_relative_solver_residual)
                if pd.notna(attempt.hydraulic_relative_solver_residual)
                else np.nan
            )
            finite = bool(np.isfinite(final_residual))
            category = classify_hydraulic_failure(
                str(attempt.status),
                str(attempt.failure_reason),
                final_residual,
                scaled_continuity,
                connected,
                source_reachable,
                finite,
            )
            reported = bool(attempt.solver_reported_converged) if pd.notna(attempt.solver_reported_converged) else False
            original_status = (
                "success_solver_converged"
                if str(attempt.status) == "ok" and reported
                else "success_scaled_residual_acceptance"
                if str(attempt.status) == "ok"
                else "failed"
            )
            leak_nodes = true_nodes(truth)
            rows.append(
                {
                    "dataset": dataset,
                    "dataset_role": "sensor_density_grid_representative",
                    "network_size": case.node_count,
                    "sensor_count": case.sensor_count,
                    "scenario_id": f"test:{sample}",
                    "sample_id": f"{dataset}:test:{sample}",
                    "seed": int(metadata.get("seed", 0)),
                    "leak_nodes": ";".join(map(str, leak_nodes)),
                    "leak_multiplier": multiplier,
                    "original_solver_status": original_status,
                    "initial_residual": initial_residual,
                    "final_residual": final_residual,
                    "scaled_continuity_residual": scaled_continuity,
                    "scaled_head_loss_residual": 0.0 if finite else np.nan,
                    "iteration_count": int(attempt.hydraulic_iterations) if pd.notna(attempt.hydraulic_iterations) else np.nan,
                    "finite_state_status": "residual_finite_heads_not_persisted" if finite else "nonfinite_or_missing",
                    "source_reachability": source_reachable,
                    "connected_component_status": "single_connected_component" if connected else "disconnected",
                    "total_source_supply": float(-balanced[solver.source_index]),
                    "total_nodal_demand": float(np.sum(balanced[solver.unknown_indices])),
                    "minimum_head": np.nan,
                    "maximum_head": np.nan,
                    "condition_number": condition_number,
                    "warm_start_status": (
                        "baseline_head_warm_start_with_continuation"
                        if str(attempt.status) == "ok"
                        else "baseline_head_warm_start_and_continuation_attempted"
                    ),
                    "failure_category": category,
                    "optional_retry_strategy": "not_run_flag_disabled",
                    "retry_result": "not_run",
                    "source_file": source_pointer(source_file),
                    "notes": (
                        "Head-loss residual is zero by construction in the head-based formulation; final heads/flows were not persisted, so head extrema remain missing. "
                        + (str(attempt.failure_reason).replace("\n", " ") if str(attempt.status) != "ok" else "")
                    ).strip(),
                }
            )
    result = pd.DataFrame(rows).reindex(columns=HYDRAULIC_COLUMNS)
    result.to_csv(output / "hydraulic_failure_audit.csv", index=False)
    return result


def write_config(output: Path, n_lambdas: int) -> None:
    text = f"""protocol_id: evaluation_protocol_20260711
split_generation_seed: {SPLIT_SEED}
bootstrap_seed_basis: split_seed_plus_group_key_sha256
bootstrap_resamples: {BOOTSTRAP_RESAMPLES}
grouping_unit: dataset_plus_original_scenario_row
calibration_fraction: {CALIBRATION_FRACTION}
source_partition_roles:
  train: training
  test: grouped_calibration_or_test
dataset_roles:
  sensor_density_grid: cross_network_methodology_evidence
  fixed_network: controlled_reference_only
  canonical_nonlinear: separate_benchmark_track_not_universally_ranked
measurement_modes:
  - clean
  - scenario_noisy
models:
  - ridge
  - lasso
  - elastic_net
lambda_grid:
  scale: log10
  minimum: 1.0e-10
  maximum: 1.0e3
  count: {int(n_lambdas)}
parameter_coverage_target: {PARAMETER_COVERAGE_TARGET}
candidate_coverage_targets:
  - 0.80
  - 0.90
ambiguity_correlation_threshold: 0.98
parameter_order_tie_break: ascending_lambda_grid_order
candidate_order_tie_break: topk_then_score_mass_then_ambiguity_family
selection_policies:
  graph_primary:
    - minimise_mean_graph_distance
    - maximise_within_2_hop_success
    - maximise_complete_support_top_5
    - minimise_mean_candidate_burden
    - deterministic_parameter_order
  coverage_burden_primary:
    - satisfy_complete_support_coverage_target
    - minimise_p90_candidate_burden
    - minimise_mean_candidate_burden
    - minimise_mean_graph_distance
    - deterministic_parameter_order
test_label_selection_prohibited: true
node_zero_excluded: true
optional_hydraulic_retries_enabled: false
hydraulic_retry_options:
  - warm_start
  - continuation_over_leak_multiplier
  - scaled_convergence_tolerances
  - increased_iteration_budget
"""
    (output / "evaluation_config.yaml").write_text(text, encoding="utf-8")


def git_value(*args: str) -> str:
    result = subprocess.run(["git", *args], cwd=ROOT, text=True, capture_output=True, check=False)
    return result.stdout.strip() or result.stderr.strip()


def write_readout(
    output: Path,
    split_stats: dict[str, int],
    parameter: pd.DataFrame,
    candidate: pd.DataFrame,
    hydraulic: pd.DataFrame,
    command: str,
) -> None:
    readout_path = output / "NEXT_PHASE_READOUT.md"
    if readout_path.exists():
        return
    test_parameter = parameter[parameter["evaluation_role"] == "test_evaluation"].copy()
    evaluated_parameter = test_parameter[test_parameter["selected_lambda"].notna()]
    parameter_summary = (
        evaluated_parameter.groupby("parameter_selection_method")["mean_graph_distance"].mean().sort_values()
        if not evaluated_parameter.empty
        else pd.Series(dtype=float)
    )
    test_candidate = candidate[candidate["evaluation_role"] == "test_evaluation"].copy()
    candidate_status = test_candidate.groupby(["target_coverage", "target_status"]).size()
    failure_summary = hydraulic.groupby(["dataset", "network_size", "leak_multiplier", "failure_category"]).size()
    lines = [
        "# Next-Phase Evaluation Readout",
        "",
        "## 1. Executive conclusion",
        "",
        "The 16-case linear inverse track now has a deterministic scenario-grouped calibration/test protocol. Regularisation and candidate policies are selected on calibration labels only, frozen, and evaluated on untouched test scenarios. Test-selected rows remain non-deployable oracle diagnostics. The canonical nonlinear/learned-reranker results remain a separate historical benchmark track.",
        "",
        "## 2. Repository evidence inspected",
        "",
        "- All ten active methodology, experiment, result, limitation, schema, runbook, status, and supervisor documents requested for this task.",
        "- The completed `methodology_deep_dive_20260710` machine-readable tables and manifest.",
        "- Current benchmark scorecard, controlled regional validation, confidence intervals, ambiguity sweep, and ambiguity policy outputs.",
        "- Canonical nonlinear-refinement, Optuna unknown-count, and stacked-reranker summaries and case-level outputs.",
        "",
        "## 3. Documentation inconsistencies found",
        "",
        "- `CURRENT_STATUS.md` was dated before the completed July methodology deep dive.",
        "- Existing deep-dive parameter and candidate operating points used all 25 labelled test rows for both selection and reporting; they were correctly called descriptive/oracle evidence but were not independent evaluations.",
        "- The local-linearity source table preserves all attempts but not final heads/flows, preventing retrospective head-extrema and independently recomputed residual-component audit fields.",
        "",
        "## 4. Files created and modified",
        "",
        "Generated files are listed in the directory-cleanliness section. Active documentation updates are completed after result verification.",
        "",
        "## 5. Tests run and outcomes",
        "",
        "- Pre-change: `.venv/bin/python -m pytest` -> 134 passed.",
        "- Post-change test results are recorded after the final verification run.",
        "",
        "## 6. Exact commands executed",
        "",
        f"- `{command}`",
        "",
        "## 7. Split sizes and overlap checks",
        "",
        *(f"- {key.replace('_', ' ')}: {value}." for key, value in split_stats.items()),
        "- Grouping is by dataset plus original scenario row because each dataset has only one generator seed; a seed-level split would put the whole dataset on one side.",
        "",
        "## 8. Parameter-selection results",
        "",
        *(f"- {method}: pooled mean of dataset-level test mean graph distance {value:.3f}." for method, value in parameter_summary.items()),
        "",
        "## 9. Calibration-versus-test differences",
        "",
        "Calibration and test metrics are stored in one table with `evaluation_role`; no test row participates in deployable parameter selection.",
        "",
        "## 10. Oracle gaps",
        "",
        f"- Median deployable test-to-oracle graph-distance gap: {evaluated_parameter['oracle_gap'].median():.3f} hops.",
        "- Oracle rows are labelled `oracle_diagnostic`, `is_deployable=false`, and use test labels explicitly.",
        "",
        "## 11. Candidate coverage-versus-burden results",
        "",
        *(
            f"- Target {target:.2f}, {status}: {int(count)} dataset/model/mode test rows."
            for (target, status), count in candidate_status.items()
        ),
        "- Rules are dataset-specific and are not presented as Bayesian probabilities, posterior credible sets, or field confidence regions.",
        "",
        "## 12. Hydraulic failure classifications",
        "",
        *(f"- {dataset}, n={size}, multiplier={multiplier:g}, {category}: {int(count)} attempts." for (dataset, size, multiplier, category), count in failure_summary.items()),
        "- Original failed solves were classified before any retry. Optional retries remained disabled.",
        "",
        "## 13. Interpretation and claim boundaries",
        "",
        "Residual fit is not localisation performance. Results are synthetic scenario-grid evidence. Clean and scenario-noisy modes remain separate. The grid track is not combined into a universal ranking with the fixed-network nonlinear or learned-reranker track. The deep-dive demand axis remains a leak-magnitude proxy.",
        "",
        "## 14. Unresolved issues",
        "",
        "- One seed per generated dataset prevents seed-grouped within-dataset calibration/test evaluation.",
        "- Final hydraulic heads/flows were not persisted in the source evidence; minimum/maximum head remain missing.",
        "- No field data, external hydraulic engine, or field-calibrated uncertainty target is available.",
        "",
        "## 15. Supervisor decisions required",
        "",
        "1. Approve graph-primary or coverage/burden-primary as the final deployable parameter policy.",
        "2. Choose whether 0.80 or 0.90 complete-support coverage is operationally meaningful given test burden.",
        "3. Decide whether the next run should prioritise persisted hydraulic diagnostics and retries or an EPANET/WNTR cross-check.",
        "",
        "## 16. Recommended next command",
        "",
        "`python scripts/build_evaluation_protocol.py --output-dir results/next_phase/evaluation_protocol_20260711`",
        "",
        "## Deferred implementation recommendations",
        "",
        "- Full-hydraulic mismatch: perturb demand, roughness, source head, and common pressure drift under supervisor-approved ranges, keeping truth hydraulics separate from nominal inference.",
        "- Structured inverse method: add one non-negative graph-Laplacian Ridge objective under this same split and metadata harness.",
        "- Stopping rule: calibrate one candidate-budget stopping rule on calibration graph/coverage metrics, then freeze it for test.",
        "- External check: reproduce one small representative case in EPANET or WNTR before broader hydraulic-validity claims.",
        "",
        "## 17. Directory-cleanliness summary",
        "",
        "Permanent files created:",
        "",
        "1. `evaluation_config.yaml`",
        "2. `split_manifest.csv`",
        "3. `parameter_selection_results.csv`",
        "4. `candidate_uncertainty_results.csv`",
        "5. `hydraulic_failure_audit.csv`",
        "6. `NEXT_PHASE_READOUT.md`",
        "",
        "- Temporary files removed: none were created.",
        "- Unavoidable additional files: none.",
        "- Figures: none generated; the consolidated tables are sufficient for the current supervisor decisions.",
        "",
        "## Reproducibility snapshot",
        "",
        f"- Branch: `{git_value('branch', '--show-current')}`.",
        f"- Commit: `{git_value('rev-parse', 'HEAD')}`.",
        f"- Python: `{sys.version.split()[0]}`.",
        "- Working-tree status was non-clean during generation because this task's uncommitted files were present; no commit was created.",
        "",
        "PROTOCOL_COMPLETE_VALIDATION_PARTIAL",
    ]
    readout_path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--deep-dive-dir", type=Path, default=DEFAULT_DEEP_DIVE)
    parser.add_argument("--n-lambdas", type=int, default=80)
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    output = args.output_dir if args.output_dir.is_absolute() else ROOT / args.output_dir
    output.mkdir(parents=True, exist_ok=True)
    cases = discover_cases(GRID_DATA, GRID_RESULTS)
    if len(cases) != 16:
        raise RuntimeError(f"Expected 16 sensor-density cases, found {len(cases)}")
    write_config(output, args.n_lambdas)
    manifest, split_stats = build_split_manifest(cases, output)
    parameter, selected = build_parameter_results(cases, manifest, output, args.n_lambdas)
    candidate = build_candidate_results(cases, manifest, selected, output)
    hydraulic = build_hydraulic_audit(cases, output, args.deep_dive_dir)
    command = (
        "python scripts/build_evaluation_protocol.py "
        "--output-dir results/next_phase/evaluation_protocol_20260711"
    )
    write_readout(output, split_stats, parameter, candidate, hydraulic, command)
    print(f"Wrote {len(manifest)} split rows, {len(parameter)} parameter rows, ")
    print(f"{len(candidate)} candidate rows, and {len(hydraulic)} hydraulic-audit rows to {output}")


if __name__ == "__main__":
    main()
