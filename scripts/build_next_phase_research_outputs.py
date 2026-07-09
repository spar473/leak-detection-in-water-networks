#!/usr/bin/env python3
"""Build next-phase research consolidation outputs.

This script consolidates existing current-baseline artifacts into final-report
evidence tables. It does not regenerate hydraulic scenarios or expand the
project scope.
"""

from __future__ import annotations

import argparse
import json
import math
import re
import sys
from pathlib import Path
from typing import Iterable

import numpy as np
import pandas as pd


ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / "results" / "current"
DATA = ROOT / "data" / "current"
INVERSE_MODEL = ROOT / "inverse-model"
for _path in (ROOT, ROOT / "scripts", INVERSE_MODEL):
    if str(_path) not in sys.path:
        sys.path.insert(0, str(_path))

from research_pipeline.common import graph_distance, load_network_data  # noqa: E402
from research_pipeline.fair_sensor_placement import normalize_sensor_placement_rows  # noqa: E402
from validate_regional_refinement import (  # noqa: E402
    graph_error,
    load_measurements_for_mode,
    solve_model,
    true_nodes_from_row,
    within_hop,
)


FIXED_DATASETS = (
    "titahi_bay_gloaming_hill_n45_sensors8",
    "titahi_bay_gloaming_hill_n45_sensors12",
    "titahi_bay_gloaming_hill_n60_sensors12",
)

AMBIGUITY_THRESHOLDS = (0.95, 0.98, 0.995, 0.999)
AMBIGUITY_MODELS = ("nnls", "ridge", "ols_pinv_raw")
PLACEMENT_EVIDENCE_CLASSES = {
    "current_reference",
    "deployable_generated",
    "diagnostic_ambiguity_targeted",
    "diagnostic_oracle",
    "legacy_unclear",
}

SCORECARD_COLUMNS = [
    "dataset",
    "dataset_role",
    "baseline_family",
    "model",
    "method_family",
    "measurement_mode",
    "evidence_class",
    "sensor_count",
    "node_count",
    "sample_count",
    "mean_graph_error",
    "median_graph_error",
    "within_1_hop",
    "within_2_hop",
    "within_3_hop",
    "top1_hit_rate",
    "top3_any_hit",
    "top5_any_hit",
    "mean_geographic_error_m",
    "median_geographic_error_m",
    "mean_residual_norm",
    "median_residual_norm",
    "candidate_count_mean",
    "candidate_count_median",
    "ambiguity_threshold",
    "source_file",
    "notes",
]

REGIONAL_COLUMNS = [
    "dataset",
    "node_count",
    "sensor_count",
    "measurement_mode",
    "direct_model",
    "regional_model",
    "sample_count",
    "mean_graph_error_direct",
    "mean_graph_error_regional",
    "median_graph_error_direct",
    "median_graph_error_regional",
    "within_2_hop_direct",
    "within_2_hop_regional",
    "top3_any_hit_direct",
    "top3_any_hit_regional",
    "top5_any_hit_direct",
    "top5_any_hit_regional",
    "mean_candidate_count_regional",
    "true_node_retained_rate",
    "mean_graph_error_delta",
    "mean_residual_norm_direct",
    "mean_residual_norm_regional",
    "failure_mode_notes",
    "source_file",
]

AMBIGUITY_COLUMNS = [
    "dataset",
    "model",
    "measurement_mode",
    "threshold",
    "sample_count",
    "coverage_rate",
    "any_hit_rate",
    "all_hit_rate",
    "mean_candidate_count",
    "median_candidate_count",
    "p90_candidate_count",
    "mean_graph_error_of_top_candidate",
    "within_2_hop_of_top_candidate",
    "notes",
]

AUDIT_COLUMNS = [
    "dataset",
    "dataset_dir",
    "node_count",
    "sensor_count",
    "measurement_mode",
    "model",
    "placement",
    "evidence_class",
    "sensor_nodes",
    "includes_node0_sensor",
    "uses_clean_measurements",
    "uses_scenario_noisy_measurements",
    "uses_legacy_synthetic_noise",
    "is_diagnostic_oracle",
    "is_diagnostic_ambiguity_targeted",
    "is_deployable_generated",
    "is_current_reference",
    "fair_comparison_group_size",
    "invalid_if_compared_without_measurement_mode",
    "invalid_if_compared_without_evidence_class",
    "comparison_warning",
    "source_file",
]


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.ArgumentDefaultsHelpFormatter)
    parser.add_argument("--results-root", type=Path, default=RESULTS)
    parser.add_argument("--data-root", type=Path, default=DATA)
    parser.add_argument("--output-dir", type=Path, default=RESULTS)
    return parser.parse_args()


def rel(path: Path) -> str:
    try:
        return str(path.resolve().relative_to(ROOT.resolve()))
    except ValueError:
        return str(path)


def parse_dataset_counts(label: str) -> tuple[int | None, int | None]:
    match = re.search(r"_n(?P<nodes>\d+)_sensors(?P<sensors>\d+)$", str(label))
    if not match:
        match = re.search(r"^n(?P<nodes>\d+)_sensors(?P<sensors>\d+)$", str(label))
    if not match:
        return None, None
    return int(match.group("nodes")), int(match.group("sensors"))


def short_dataset(name: str) -> str:
    return str(name).replace("titahi_bay_gloaming_hill_", "")


def sample_count_for_dataset(data_root: Path, dataset_dir: str) -> float:
    candidates = [
        data_root / dataset_dir / "scenario_2leaks" / "test.csv",
        data_root / "sensor_density_full_scenario_grid_v1" / dataset_dir / "scenario_2leaks" / "test.csv",
    ]
    for path in candidates:
        if path.exists():
            return float(len(pd.read_csv(path)))
    return float("nan")


def method_family(model: str) -> str:
    name = str(model).strip().lower()
    if "ols" in name:
        return "unconstrained_linear_residual_fit"
    if "nnls" in name:
        return "positive_constrained"
    if "ridge" in name:
        return "regularised_positive_linear"
    if "lasso" in name:
        return "sparse_regularised_linear"
    if "tsvd" in name:
        return "truncated_svd"
    return "not_available"


def safe_float(value: object) -> float:
    if value is None:
        return float("nan")
    try:
        return float(value)
    except (TypeError, ValueError):
        return float("nan")


def finite_mean(values: Iterable[float]) -> float:
    arr = np.asarray(list(values), dtype=float)
    arr = arr[np.isfinite(arr)]
    return float(np.mean(arr)) if arr.size else float("nan")


def finite_median(values: Iterable[float]) -> float:
    arr = np.asarray(list(values), dtype=float)
    arr = arr[np.isfinite(arr)]
    return float(np.median(arr)) if arr.size else float("nan")


def markdown_table(df: pd.DataFrame, columns: list[str], max_rows: int | None = None) -> str:
    if df.empty:
        return "_No rows._"
    view = df.loc[:, [col for col in columns if col in df.columns]].copy()
    if max_rows is not None:
        view = view.head(max_rows)
    headers = list(view.columns)
    lines = [
        "| " + " | ".join(headers) + " |",
        "| " + " | ".join("---" for _ in headers) + " |",
    ]
    for row in view.itertuples(index=False):
        values = []
        for value in row:
            if isinstance(value, (float, np.floating)):
                if math.isnan(float(value)):
                    values.append("")
                elif abs(float(value)) >= 100:
                    values.append(f"{float(value):.1f}")
                else:
                    values.append(f"{float(value):.3g}")
            else:
                values.append(str(value))
        lines.append("| " + " | ".join(values) + " |")
    return "\n".join(lines)


def write_text(path: Path, lines: list[str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(lines).rstrip() + "\n", encoding="utf-8")


def build_final_benchmark_scorecard(results_root: Path, data_root: Path, output_dir: Path) -> pd.DataFrame:
    rows: list[dict[str, object]] = []

    fixed_bundle_path = results_root / "engineering_metric_visual_summary" / "engineering_metric_bundle.csv"
    fixed_cases_path = results_root / "engineering_metric_visual_summary" / "engineering_metric_per_case.csv"
    if fixed_bundle_path.exists():
        fixed = pd.read_csv(fixed_bundle_path)
        case_counts: dict[tuple[str, str], int] = {}
        case_medians: dict[tuple[str, str], float] = {}
        if fixed_cases_path.exists():
            cases = pd.read_csv(fixed_cases_path)
            for (dataset, method), sub in cases.groupby(["dataset", "method"], dropna=False):
                case_counts[(str(dataset), str(method))] = int(len(sub))
                case_medians[(str(dataset), str(method))] = finite_median(sub["residual_norm"])
        for row in fixed.itertuples(index=False):
            dataset = str(row.dataset)
            node_count, parsed_sensors = parse_dataset_counts(dataset)
            sensor_count = int(getattr(row, "sensor_count", parsed_sensors or 0) or parsed_sensors or 0)
            sample_count = case_counts.get((dataset, str(row.method)), float("nan"))
            rows.append(
                {
                    "dataset": dataset,
                    "dataset_role": "fixed-baseline",
                    "baseline_family": "full_experiment_solver_baseline",
                    "model": str(row.method),
                    "method_family": method_family(str(row.method)),
                    "measurement_mode": "mixed_full_experiment_noise_0_and_0.01",
                    "evidence_class": "current_reference",
                    "sensor_count": sensor_count,
                    "node_count": node_count if node_count is not None else float("nan"),
                    "sample_count": sample_count,
                    "mean_graph_error": safe_float(row.mean_graph_distance),
                    "median_graph_error": safe_float(row.median_graph_distance),
                    "within_1_hop": safe_float(row.within_1_hop_accuracy),
                    "within_2_hop": safe_float(row.within_2_hop_accuracy),
                    "within_3_hop": safe_float(row.within_3_hop_accuracy),
                    "top1_hit_rate": safe_float(row.top_1_accuracy),
                    "top3_any_hit": safe_float(row.top_3_accuracy),
                    "top5_any_hit": safe_float(row.top_5_accuracy),
                    "mean_geographic_error_m": safe_float(row.mean_geographic_error_m),
                    "median_geographic_error_m": safe_float(row.median_geographic_error_m),
                    "mean_residual_norm": safe_float(row.mean_residual_norm),
                    "median_residual_norm": case_medians.get((dataset, str(row.method)), float("nan")),
                    "candidate_count_mean": float("nan"),
                    "candidate_count_median": float("nan"),
                    "ambiguity_threshold": float("nan"),
                    "source_file": rel(fixed_bundle_path),
                    "notes": "Fixed baseline full-experiment summary; clean and synthetic noise-level rows are explicitly mixed.",
                }
            )

    grid_scorecard_path = (
        results_root
        / "sensor_density_full_scenario_grid_v1_engineering_metric_visual_summary"
        / "grid_engineering_scorecard.csv"
    )
    if grid_scorecard_path.exists():
        grid = pd.read_csv(grid_scorecard_path)
        for row in grid.itertuples(index=False):
            rows.append(
                {
                    "dataset": str(row.dataset),
                    "dataset_role": "grid",
                    "baseline_family": "sensor_density_grid_nnls_scorecard",
                    "model": "nnls",
                    "method_family": "positive_constrained_sensor_placement",
                    "measurement_mode": "clean",
                    "evidence_class": str(row.evidence_class),
                    "sensor_count": int(row.sensor_count),
                    "node_count": int(row.node_count),
                    "sample_count": sample_count_for_dataset(data_root, str(row.dataset_dir)),
                    "mean_graph_error": safe_float(row.mean_graph_distance),
                    "median_graph_error": safe_float(row.median_graph_distance),
                    "within_1_hop": float("nan"),
                    "within_2_hop": float("nan"),
                    "within_3_hop": float("nan"),
                    "top1_hit_rate": safe_float(row.top_1_any_hit_rate),
                    "top3_any_hit": safe_float(row.top_3_any_hit_rate),
                    "top5_any_hit": safe_float(row.top_5_any_hit_rate),
                    "mean_geographic_error_m": float("nan"),
                    "median_geographic_error_m": float("nan"),
                    "mean_residual_norm": safe_float(row.mean_residual_norm),
                    "median_residual_norm": float("nan"),
                    "candidate_count_mean": float("nan"),
                    "candidate_count_median": float("nan"),
                    "ambiguity_threshold": float("nan"),
                    "source_file": rel(grid_scorecard_path),
                    "notes": (
                        f"Grid {row.row_type} row for placement={row.placement}; "
                        "do not compare to fixed-baseline rows without dataset_role."
                    ),
                }
            )

    scorecard = pd.DataFrame(rows, columns=SCORECARD_COLUMNS)
    output_dir.mkdir(parents=True, exist_ok=True)
    csv_path = output_dir / "final_benchmark_scorecard.csv"
    md_path = output_dir / "final_benchmark_scorecard.md"
    scorecard.to_csv(csv_path, index=False)

    fixed_summary = scorecard[scorecard["dataset_role"] == "fixed-baseline"].sort_values(
        ["dataset", "mean_graph_error", "top5_any_hit"], ascending=[True, True, False]
    )
    grid_n45 = scorecard[(scorecard["dataset_role"] == "grid") & (scorecard["dataset"] == "n45_sensors12")]
    lines = [
        "# Final Benchmark Scorecard",
        "",
        f"CSV: `{rel(csv_path)}`.",
        "",
        "This scorecard consolidates fixed-baseline solver rows and sensor-density-grid scorecard rows while keeping `dataset_role`, `measurement_mode`, and `evidence_class` explicit.",
        "",
        "Fairness rule: compare rows only when dataset, dataset_role, model, measurement_mode, sensor_count, and evidence_class are compatible. Fixed-baseline rows are explicit mixed-noise full-experiment summaries; grid rows here are clean NNLS scorecard rows.",
        "",
        "## Fixed-Baseline Solver Rows",
        "",
        markdown_table(
            fixed_summary,
            ["dataset", "model", "mean_graph_error", "median_graph_error", "within_2_hop", "top3_any_hit", "top5_any_hit", "mean_residual_norm"],
        ),
        "",
        "## Grid `n45_sensors12` Rows",
        "",
        markdown_table(
            grid_n45.sort_values(["evidence_class", "mean_graph_error"]),
            ["dataset", "dataset_role", "evidence_class", "mean_graph_error", "top3_any_hit", "top5_any_hit", "notes"],
        ),
        "",
        "## Interpretation",
        "",
        "- Residual norm is retained as a diagnostic column, not as the headline localisation criterion.",
        "- `fixed-baseline n45_sensors12` and `grid n45_sensors12` are separate evidence rows via `dataset_role` and source files.",
        "- Empty/NaN cells mean the metric was not available in the source artifact and was not fabricated.",
    ]
    write_text(md_path, lines)
    return scorecard


def measurement_mode_from_config(config_path: Path) -> str:
    if not config_path.exists():
        return "not_available"
    config = json.loads(config_path.read_text(encoding="utf-8"))
    cols = [str(col) for col in config.get("measurement_columns", [])]
    if cols and all(col.startswith("head_noisy_") for col in cols):
        return "scenario_noisy"
    if cols and all(col.startswith("head_") for col in cols):
        return "clean"
    return "not_available"


def build_regional_refinement_validation(results_root: Path, output_dir: Path) -> pd.DataFrame:
    rows: list[dict[str, object]] = []
    for dataset_dir in FIXED_DATASETS:
        base = results_root / dataset_dir / "inverse_diagnostics" / "effective_network"
        summary_path = base / "effective_network_summary.csv"
        per_sample_path = base / "effective_network_per_sample.csv"
        if not summary_path.exists() or not per_sample_path.exists():
            continue
        summary = pd.read_csv(summary_path)
        per_sample = pd.read_csv(per_sample_path)
        node_count, sensor_count = parse_dataset_counts(dataset_dir)
        measurement_mode = measurement_mode_from_config(base / "config.json")
        for row in summary.itertuples(index=False):
            mask = (
                (per_sample["grouping_method"] == row.grouping_method)
                & (per_sample["cluster_count"] == int(row.cluster_count))
                & (per_sample["aggregation"] == row.aggregation)
                & (per_sample["solver"] == row.solver)
            )
            sub = per_sample[mask]
            mean_direct = safe_float(row.mean_direct_graph_error)
            mean_regional = safe_float(row.mean_refined_graph_error)
            delta = mean_regional - mean_direct if np.isfinite(mean_direct) and np.isfinite(mean_regional) else float("nan")
            retained = safe_float(getattr(row, "region_top3_all_hit_rate", np.nan))
            notes = [
                f"grouping={row.grouping_method}",
                f"cluster_count={int(row.cluster_count)}",
                f"aggregation={row.aggregation}",
                f"most_common_failure_mode={row.most_common_failure_mode}",
            ]
            if np.isfinite(retained) and retained < 1.0:
                notes.append("true leak region not always retained")
            if np.isfinite(delta):
                notes.append("mean graph error improved" if delta < 0 else "mean graph error worsened_or_equal")
            rows.append(
                {
                    "dataset": short_dataset(dataset_dir),
                    "node_count": node_count if node_count is not None else float("nan"),
                    "sensor_count": sensor_count if sensor_count is not None else float("nan"),
                    "measurement_mode": measurement_mode,
                    "direct_model": str(row.solver),
                    "regional_model": f"{row.grouping_method}_k{int(row.cluster_count)}_{row.aggregation}_{row.solver}_top_regions3",
                    "sample_count": int(row.num_samples),
                    "mean_graph_error_direct": mean_direct,
                    "mean_graph_error_regional": mean_regional,
                    "median_graph_error_direct": finite_median(sub["direct_graph_error"]) if not sub.empty else float("nan"),
                    "median_graph_error_regional": safe_float(row.median_refined_graph_error),
                    "within_2_hop_direct": float("nan"),
                    "within_2_hop_regional": float("nan"),
                    "top3_any_hit_direct": finite_mean(sub["direct_node_top3_any_hit"]) if "direct_node_top3_any_hit" in sub else float("nan"),
                    "top3_any_hit_regional": safe_float(row.node_top3_any_hit_rate),
                    "top5_any_hit_direct": finite_mean(sub["direct_node_top5_any_hit"]) if "direct_node_top5_any_hit" in sub else float("nan"),
                    "top5_any_hit_regional": safe_float(row.node_top5_any_hit_rate),
                    "mean_candidate_count_regional": safe_float(row.mean_candidate_node_count),
                    "true_node_retained_rate": retained,
                    "mean_graph_error_delta": delta,
                    "mean_residual_norm_direct": safe_float(row.mean_direct_residual_norm),
                    "mean_residual_norm_regional": safe_float(row.mean_refined_residual_norm),
                    "failure_mode_notes": "; ".join(notes),
                    "source_file": rel(summary_path),
                }
            )

    validation = pd.DataFrame(rows, columns=REGIONAL_COLUMNS)
    csv_path = output_dir / "regional_refinement_validation.csv"
    md_path = output_dir / "regional_refinement_validation.md"
    validation.to_csv(csv_path, index=False)

    improved = int((validation["mean_graph_error_delta"] < 0).sum()) if not validation.empty else 0
    total = int(len(validation))
    worsened_or_equal = total - improved
    best = (
        validation.sort_values(["dataset", "direct_model", "mean_graph_error_regional", "mean_candidate_count_regional"])
        .groupby(["dataset", "direct_model"], as_index=False)
        .first()
        if not validation.empty
        else validation
    )
    hidden = int((validation["true_node_retained_rate"] < 1.0).sum()) if not validation.empty else 0
    lines = [
        "# Regional Refinement Validation",
        "",
        f"CSV: `{rel(csv_path)}`.",
        "",
        "This table consolidates the existing effective-network regional-refinement outputs for all three fixed datasets. All rows use the saved `head_noisy_*` measurement columns and are labelled `scenario_noisy`.",
        "",
        f"- Config rows evaluated: `{total}`.",
        f"- Rows with lower mean graph error than direct baseline: `{improved}`.",
        f"- Rows worsened or equal by mean graph error: `{worsened_or_equal}`.",
        f"- Rows where the selected top-3 regions did not always retain all true leak regions: `{hidden}`.",
        "",
        "## Best Regional Row Per Dataset And Direct Model",
        "",
        markdown_table(
            best,
            [
                "dataset",
                "direct_model",
                "regional_model",
                "mean_graph_error_direct",
                "mean_graph_error_regional",
                "top3_any_hit_direct",
                "top3_any_hit_regional",
                "mean_candidate_count_regional",
                "true_node_retained_rate",
            ],
        ),
        "",
        "## Interpretation",
        "",
        "Regional refinement is promising but not universal. Some configurations reduce graph error and candidate count, while others fail because the true region is ranked outside the selected region set or the local solve picks the wrong node inside a plausible region.",
    ]
    write_text(md_path, lines)
    return validation


def solve_direct_model(A: np.ndarray, y: np.ndarray, model: str) -> np.ndarray:
    name = model.strip().lower()
    if name == "ols_pinv_raw":
        return np.asarray(y @ np.linalg.pinv(A).T, dtype=float)
    if name == "ols_pinv_clipped":
        return np.clip(np.asarray(y @ np.linalg.pinv(A).T, dtype=float), 0.0, None)
    return np.asarray(solve_model(A, y, name, ridge_alpha=1e-3, lasso_alpha=1e-5, tsvd_rank=min(A.shape)), dtype=float)


def candidate_set_from_scores(scores: np.ndarray, node_ids: list[int], threshold: float) -> list[int]:
    weights = np.abs(np.asarray(scores, dtype=float))
    order = sorted(range(len(node_ids)), key=lambda idx: (-float(weights[idx]), int(node_ids[idx])))
    if not order:
        return []
    total = float(np.sum(weights))
    if not np.isfinite(total) or total <= 1e-15:
        return [int(node_ids[order[0]])]
    cumulative = np.cumsum([float(weights[idx]) for idx in order]) / total
    count = int(np.searchsorted(cumulative, float(threshold), side="left") + 1)
    count = max(1, min(count, len(order)))
    return [int(node_ids[idx]) for idx in order[:count]]


def ranked_nodes_from_scores(scores: np.ndarray, node_ids: list[int]) -> list[int]:
    weights = np.abs(np.asarray(scores, dtype=float))
    order = sorted(range(len(node_ids)), key=lambda idx: (-float(weights[idx]), int(node_ids[idx])))
    return [int(node_ids[idx]) for idx in order]


def candidate_any_hit(network, true_nodes: list[int], candidate_nodes: list[int], hop_tolerance: int = 2) -> bool:
    if not true_nodes or not candidate_nodes:
        return False
    for candidate in candidate_nodes:
        for true_node in true_nodes:
            distance = graph_distance(network, int(true_node), int(candidate))
            if np.isfinite(distance) and distance <= hop_tolerance:
                return True
    return False


def candidate_all_hit(network, true_nodes: list[int], candidate_nodes: list[int], hop_tolerance: int = 2) -> bool:
    if not true_nodes or not candidate_nodes:
        return False
    for candidate in candidate_nodes:
        distances = [graph_distance(network, int(true_node), int(candidate)) for true_node in true_nodes]
        finite = [distance for distance in distances if np.isfinite(distance)]
        if not finite or min(finite) > hop_tolerance:
            return False
    return True


def build_ambiguity_threshold_sweep(results_root: Path, data_root: Path, output_dir: Path) -> pd.DataFrame:
    rows: list[dict[str, object]] = []
    measurement_mode = "scenario_noisy"
    for dataset_dir in FIXED_DATASETS:
        network_path = data_root / dataset_dir / "network.json"
        scenario_dir = data_root / dataset_dir / "scenario_2leaks"
        sensitivity_path = scenario_dir / "sensitivity_A.npy"
        metadata_path = scenario_dir / "metadata.json"
        if not network_path.exists() or not sensitivity_path.exists():
            continue
        A = np.asarray(np.load(sensitivity_path), dtype=float)
        metadata = json.loads(metadata_path.read_text(encoding="utf-8")) if metadata_path.exists() else {}
        loaded = load_measurements_for_mode(scenario_dir / "test.csv", A, metadata, measurement_mode)
        x_true = np.asarray(loaded["x_true"], dtype=float)
        y = np.asarray(loaded["y"], dtype=float)
        node_ids = [int(v) for v in loaded["node_ids"]]
        network = load_network_data(network_path)
        for model in AMBIGUITY_MODELS:
            predictions = solve_direct_model(A, y, model)
            sample_records: dict[float, list[dict[str, float | int | bool]]] = {threshold: [] for threshold in AMBIGUITY_THRESHOLDS}
            for truth, scores in zip(x_true, predictions):
                true_nodes = true_nodes_from_row(truth, node_ids)
                ranked = ranked_nodes_from_scores(scores, node_ids)
                top = ranked[:1]
                top_graph = graph_error(network, true_nodes, top)
                top_within2 = within_hop(network, true_nodes, top, 2)
                for threshold in AMBIGUITY_THRESHOLDS:
                    candidates = candidate_set_from_scores(scores, node_ids, threshold)
                    sample_records[threshold].append(
                        {
                            "coverage": bool(set(true_nodes).issubset(set(candidates))) if true_nodes else False,
                            "any_hit": candidate_any_hit(network, true_nodes, candidates, 2),
                            "all_hit": candidate_all_hit(network, true_nodes, candidates, 2),
                            "candidate_count": int(len(candidates)),
                            "top_graph_error": float(top_graph),
                            "top_within2": int(top_within2),
                        }
                    )
            for threshold, records in sample_records.items():
                counts = np.asarray([record["candidate_count"] for record in records], dtype=float)
                rows.append(
                    {
                        "dataset": short_dataset(dataset_dir),
                        "model": model,
                        "measurement_mode": measurement_mode,
                        "threshold": float(threshold),
                        "sample_count": int(len(records)),
                        "coverage_rate": float(np.mean([record["coverage"] for record in records])) if records else float("nan"),
                        "any_hit_rate": float(np.mean([record["any_hit"] for record in records])) if records else float("nan"),
                        "all_hit_rate": float(np.mean([record["all_hit"] for record in records])) if records else float("nan"),
                        "mean_candidate_count": float(np.mean(counts)) if counts.size else float("nan"),
                        "median_candidate_count": float(np.median(counts)) if counts.size else float("nan"),
                        "p90_candidate_count": float(np.percentile(counts, 90)) if counts.size else float("nan"),
                        "mean_graph_error_of_top_candidate": finite_mean(record["top_graph_error"] for record in records),
                        "within_2_hop_of_top_candidate": float(np.mean([record["top_within2"] for record in records])) if records else float("nan"),
                        "notes": "Candidate set includes ranked nodes until cumulative absolute model-score mass reaches threshold.",
                    }
                )

    sweep = pd.DataFrame(rows, columns=AMBIGUITY_COLUMNS)
    csv_path = output_dir / "ambiguity_threshold_sweep.csv"
    md_path = output_dir / "ambiguity_threshold_sweep.md"
    sweep.to_csv(csv_path, index=False)

    compact = (
        sweep.sort_values(["dataset", "model", "threshold"])
        if sweep.empty
        else sweep.loc[:, ["dataset", "model", "threshold", "coverage_rate", "mean_candidate_count", "p90_candidate_count", "mean_graph_error_of_top_candidate"]]
    )
    default_candidates = sweep[(sweep["coverage_rate"] >= 0.8) & (sweep["mean_candidate_count"] <= 10.0)] if not sweep.empty else sweep
    if default_candidates.empty:
        recommendation = "No default threshold is recommended from this sweep; threshold selection remains a supervisor/design decision."
    else:
        best_threshold = (
            default_candidates.groupby("threshold", as_index=False)
            .agg(mean_coverage=("coverage_rate", "mean"), mean_candidate_count=("mean_candidate_count", "mean"))
            .sort_values(["mean_coverage", "mean_candidate_count"], ascending=[False, True])
            .iloc[0]
        )
        recommendation = (
            f"A cautious candidate default is `{best_threshold['threshold']}` under the simple "
            "coverage >= 0.8 and mean candidate count <= 10 screen, but this is still a design decision."
        )
    lines = [
        "# Ambiguity Threshold Sweep",
        "",
        f"CSV: `{rel(csv_path)}`.",
        "",
        "Definitions:",
        "",
        "- `coverage_rate` = fraction of cases where all true leak nodes are included in the reported candidate set.",
        "- `any_hit_rate` = fraction of cases where at least one reported candidate is within 2 graph hops of a true leak node.",
        "- `all_hit_rate` = fraction of cases where every reported candidate is within 2 graph hops of at least one true leak node.",
        "- `candidate_count` = inspection burden / shortlist size.",
        "",
        "The controlled threshold is cumulative absolute model-score mass. Higher thresholds can improve coverage but increase inspection burden; lower thresholds can give concise candidates but risk excluding the true leak.",
        "",
        "## Sweep Summary",
        "",
        markdown_table(compact, list(compact.columns), max_rows=36),
        "",
        "## Default Threshold",
        "",
        recommendation,
    ]
    write_text(md_path, lines)
    return sweep


def parse_sensor_nodes(value: object) -> list[int]:
    if value is None or (isinstance(value, float) and math.isnan(value)):
        return []
    text = str(value)
    parts = re.split(r"[;,]", text)
    nodes = []
    for part in parts:
        part = part.strip()
        if not part:
            continue
        try:
            nodes.append(int(float(part)))
        except ValueError:
            continue
    return nodes


def canonical_evidence(value: object) -> str:
    text = str(value).strip()
    if text == "unknown" or text not in PLACEMENT_EVIDENCE_CLASSES:
        return "legacy_unclear"
    return text


def build_sensor_placement_fairness_audit(results_root: Path, output_dir: Path) -> pd.DataFrame:
    source_path = (
        results_root
        / "sensor_density_full_scenario_grid_v1_engineering_metric_visual_summary"
        / "grid_engineering_metric_bundle.csv"
    )
    if not source_path.exists():
        source_path = results_root / "fair_sensor_placement_benchmark" / "source_sensor_placement_rows.csv"
    if not source_path.exists():
        audit = pd.DataFrame(columns=AUDIT_COLUMNS)
        audit.to_csv(output_dir / "sensor_placement_fairness_audit.csv", index=False)
        write_text(output_dir / "sensor_placement_fairness_audit.md", ["# Sensor Placement Fairness Audit", "", "No source rows found."])
        return audit

    raw = pd.read_csv(source_path)
    normalized = normalize_sensor_placement_rows(raw)
    df = raw.copy()
    for col in normalized.columns:
        if col not in df.columns or col in {"dataset", "model", "measurement_mode", "evidence_class"}:
            df[col] = normalized[col]
    if "dataset_dir" not in df.columns:
        df["dataset_dir"] = df["dataset"].astype(str)
    if "node_count" not in df.columns:
        parsed = df["dataset"].map(lambda value: parse_dataset_counts(str(value))[0])
        df["node_count"] = parsed
    df["evidence_class"] = df["evidence_class"].map(canonical_evidence)
    df["sensor_nodes"] = df.get("sensor_nodes", "").astype(str)
    if "includes_fixed_source_reference_node0" in df.columns:
        includes_node0 = pd.to_numeric(df["includes_fixed_source_reference_node0"], errors="coerce").fillna(0).astype(int) > 0
    else:
        includes_node0 = df["sensor_nodes"].map(lambda value: 0 in parse_sensor_nodes(value))
    df["includes_node0_sensor"] = includes_node0

    fair_cols = ["dataset", "node_count", "sensor_count", "measurement_mode", "model", "evidence_class"]
    broad_cols = ["dataset", "node_count", "sensor_count", "model"]
    fair_sizes = df.groupby(fair_cols, dropna=False).size().rename("fair_comparison_group_size").reset_index()
    broad = (
        df.groupby(broad_cols, dropna=False)
        .agg(
            measurement_modes=("measurement_mode", lambda values: sorted(set(map(str, values)))),
            evidence_classes=("evidence_class", lambda values: sorted(set(map(str, values)))),
        )
        .reset_index()
    )
    df = df.merge(fair_sizes, on=fair_cols, how="left").merge(broad, on=broad_cols, how="left")
    df["invalid_if_compared_without_measurement_mode"] = df["measurement_modes"].map(lambda values: len(values) > 1)
    df["invalid_if_compared_without_evidence_class"] = df["evidence_classes"].map(lambda values: len(values) > 1)
    df["comparison_warning"] = [
        "; ".join(
            item
            for item in [
                "clean/scenario-noisy/synthetic rows coexist in broader group" if mode_flag else "",
                "deployment and diagnostic evidence classes coexist in broader group" if evidence_flag else "",
                "diagnostic/oracle row: not deployable evidence" if evidence in {"diagnostic_ambiguity_targeted", "diagnostic_oracle"} else "",
                "legacy unclear evidence class" if evidence == "legacy_unclear" else "",
                "includes node 0/source/reference sensor" if node0 else "",
            ]
            if item
        )
        for mode_flag, evidence_flag, evidence, node0 in zip(
            df["invalid_if_compared_without_measurement_mode"],
            df["invalid_if_compared_without_evidence_class"],
            df["evidence_class"],
            df["includes_node0_sensor"],
        )
    ]
    audit = pd.DataFrame(
        {
            "dataset": df["dataset"].astype(str),
            "dataset_dir": df["dataset_dir"].astype(str),
            "node_count": pd.to_numeric(df["node_count"], errors="coerce"),
            "sensor_count": pd.to_numeric(df["sensor_count"], errors="coerce"),
            "measurement_mode": df["measurement_mode"].astype(str),
            "model": df["model"].astype(str),
            "placement": df["placement"].astype(str),
            "evidence_class": df["evidence_class"].astype(str),
            "sensor_nodes": df["sensor_nodes"].astype(str),
            "includes_node0_sensor": df["includes_node0_sensor"].astype(bool),
            "uses_clean_measurements": df["measurement_mode"].astype(str).eq("clean"),
            "uses_scenario_noisy_measurements": df["measurement_mode"].astype(str).eq("scenario_noisy"),
            "uses_legacy_synthetic_noise": df["measurement_mode"].astype(str).eq("synthetic_noise"),
            "is_diagnostic_oracle": df["evidence_class"].eq("diagnostic_oracle"),
            "is_diagnostic_ambiguity_targeted": df["evidence_class"].eq("diagnostic_ambiguity_targeted"),
            "is_deployable_generated": df["evidence_class"].eq("deployable_generated"),
            "is_current_reference": df["evidence_class"].eq("current_reference"),
            "fair_comparison_group_size": pd.to_numeric(df["fair_comparison_group_size"], errors="coerce"),
            "invalid_if_compared_without_measurement_mode": df["invalid_if_compared_without_measurement_mode"].astype(bool),
            "invalid_if_compared_without_evidence_class": df["invalid_if_compared_without_evidence_class"].astype(bool),
            "comparison_warning": df["comparison_warning"].astype(str),
            "source_file": rel(source_path),
        },
        columns=AUDIT_COLUMNS,
    )
    csv_path = output_dir / "sensor_placement_fairness_audit.csv"
    md_path = output_dir / "sensor_placement_fairness_audit.md"
    audit.to_csv(csv_path, index=False)

    evidence_counts = audit["evidence_class"].value_counts().rename_axis("evidence_class").reset_index(name="rows")
    mode_counts = audit["measurement_mode"].value_counts().rename_axis("measurement_mode").reset_index(name="rows")
    lines = [
        "# Sensor-Placement Fairness Audit",
        "",
        f"CSV: `{rel(csv_path)}`.",
        "",
        "Rows are classified into `current_reference`, `deployable_generated`, `diagnostic_ambiguity_targeted`, `diagnostic_oracle`, or `legacy_unclear`.",
        "",
        "Fair comparisons must group on dataset, node_count, sensor_count, measurement_mode, model, and evidence_class.",
        "",
        "## Evidence Classes",
        "",
        markdown_table(evidence_counts, ["evidence_class", "rows"]),
        "",
        "## Measurement Modes",
        "",
        markdown_table(mode_counts, ["measurement_mode", "rows"]),
        "",
        "## Flags",
        "",
        f"- Rows including node 0/source/reference as a sensor: `{int(audit['includes_node0_sensor'].sum())}`.",
        f"- Clean rows: `{int(audit['uses_clean_measurements'].sum())}`.",
        f"- Scenario-noisy rows: `{int(audit['uses_scenario_noisy_measurements'].sum())}`.",
        f"- Legacy synthetic-noise rows: `{int(audit['uses_legacy_synthetic_noise'].sum())}`.",
        f"- Deployable generated rows: `{int(audit['is_deployable_generated'].sum())}`.",
        f"- Diagnostic/oracle rows: `{int((audit['is_diagnostic_oracle'] | audit['is_diagnostic_ambiguity_targeted']).sum())}`.",
        f"- Rows invalid if measurement mode is ignored: `{int(audit['invalid_if_compared_without_measurement_mode'].sum())}`.",
        f"- Rows invalid if evidence class is ignored: `{int(audit['invalid_if_compared_without_evidence_class'].sum())}`.",
        "",
        "## Conclusion",
        "",
        "Sensor placement materially affects identifiability and localisation. Deployable generated placement gains are currently modest or dataset-dependent. Diagnostic/oracle placements show upper bounds or failure-mode probes, not deployment recommendations.",
    ]
    write_text(md_path, lines)
    return audit


def main() -> int:
    args = parse_args()
    args.output_dir.mkdir(parents=True, exist_ok=True)
    scorecard = build_final_benchmark_scorecard(args.results_root, args.data_root, args.output_dir)
    regional = build_regional_refinement_validation(args.results_root, args.output_dir)
    ambiguity = build_ambiguity_threshold_sweep(args.results_root, args.data_root, args.output_dir)
    audit = build_sensor_placement_fairness_audit(args.results_root, args.output_dir)
    print(f"Wrote {len(scorecard)} scorecard rows to {args.output_dir / 'final_benchmark_scorecard.csv'}")
    print(f"Wrote {len(regional)} regional rows to {args.output_dir / 'regional_refinement_validation.csv'}")
    print(f"Wrote {len(ambiguity)} ambiguity threshold rows to {args.output_dir / 'ambiguity_threshold_sweep.csv'}")
    print(f"Wrote {len(audit)} sensor-placement audit rows to {args.output_dir / 'sensor_placement_fairness_audit.csv'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
