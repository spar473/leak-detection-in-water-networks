"""Validate whether regional/effective-network refinement helps localisation.

This script is intentionally a comparison harness. It keeps direct inverse
prediction as the baseline for each dataset/model/measurement-mode/sample and
then records before/after metrics for each requested refinement method.
"""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Iterable

os.environ.setdefault("MPLCONFIGDIR", "/tmp/p4p-matplotlib-cache")
os.environ.setdefault("XDG_CACHE_HOME", "/tmp/p4p-cache")

ROOT = Path(__file__).resolve().parents[1]
INVERSE_MODEL = ROOT / "inverse-model"
for _path in (ROOT, ROOT / "scripts", INVERSE_MODEL):
    if str(_path) not in sys.path:
        sys.path.insert(0, str(_path))

import numpy as np
import pandas as pd

from refinement import refine_candidates
from research_pipeline.common import NetworkData, graph_distance, haversine_m, load_network_data
from research_pipeline.effective_network_deep_analysis import build_reduced_sensitivity_matrix, make_region_groupings
from research_pipeline.ols_instability_analysis import selected_sample_indices
from research_pipeline.research_analysis import (
    column_metrics,
    ensure_output_dir,
    fail_missing,
    numeric_suffix_columns,
    solve_lasso,
    solve_nnls_batch,
    solve_positive_ridge,
    solve_ridge,
    solve_truncated_svd,
    write_json,
)
from scipy.optimize import nnls


SUPPORTED_MODELS = {"ridge", "nnls", "positive_ridge", "lasso", "tsvd", "tsvd_clipped"}
SUPPORTED_METHODS = {"topk", "effective_network", "regional_v2", "ambiguity_family"}
MEASUREMENT_PREFIXES = {
    "clean": ("head_",),
    "scenario_noisy": ("head_noisy_",),
    "demand_perturbed": ("head_demand_perturbed_", "head_demand_", "demand_perturbed_head_"),
}

ROW_COLUMNS = [
    "dataset",
    "sample_id",
    "model",
    "measurement_mode",
    "refinement_method",
    "top_k",
    "true_nodes",
    "direct_pred_nodes",
    "refined_pred_nodes",
    "direct_graph_error",
    "refined_graph_error",
    "delta_graph_error",
    "direct_geographic_error_m",
    "refined_geographic_error_m",
    "delta_geographic_error_m",
    "direct_within_2_hop",
    "refined_within_2_hop",
    "direct_top5",
    "refined_top5",
    "direct_residual_norm",
    "refined_residual_norm",
    "status",
    "notes",
]


class MeasurementModeUnavailable(ValueError):
    """Raised when requested measurement columns are not present."""


def _git_info(root: Path) -> dict[str, str | None]:
    info: dict[str, str | None] = {"branch": None, "commit": None}
    try:
        info["branch"] = subprocess.check_output(
            ["git", "rev-parse", "--abbrev-ref", "HEAD"],
            cwd=root,
            text=True,
            stderr=subprocess.DEVNULL,
        ).strip()
        info["commit"] = subprocess.check_output(
            ["git", "rev-parse", "HEAD"],
            cwd=root,
            text=True,
            stderr=subprocess.DEVNULL,
        ).strip()
    except Exception:
        pass
    return info


def parse_tokens(values: Iterable[str] | None, default: Iterable[str]) -> list[str]:
    if not values:
        return [str(v) for v in default]
    tokens: list[str] = []
    for value in values:
        for item in str(value).split(","):
            item = item.strip()
            if item:
                tokens.append(item)
    return tokens


def parse_int_tokens(values: Iterable[str] | None, default: Iterable[int]) -> list[int]:
    out = []
    for token in parse_tokens(values, [str(v) for v in default]):
        out.append(int(token))
    return sorted({max(1, int(v)) for v in out})


def resolve_requested_models(models: Iterable[str]) -> tuple[list[str], list[dict[str, object]]]:
    requested = [m.strip().lower() for m in models if str(m).strip()]
    if "all" in requested:
        requested = sorted(SUPPORTED_MODELS)
    supported = []
    skipped = []
    for model in requested:
        if model in SUPPORTED_MODELS:
            supported.append(model)
        else:
            skipped.append({"status": "skipped", "model": model, "reason": f"Unsupported model: {model}"})
    return list(dict.fromkeys(supported)), skipped


def resolve_requested_methods(methods: Iterable[str]) -> tuple[list[str], list[dict[str, object]]]:
    requested = [m.strip().lower() for m in methods if str(m).strip()]
    if "all" in requested:
        requested = sorted(SUPPORTED_METHODS)
    supported = []
    skipped = []
    for method in requested:
        if method in SUPPORTED_METHODS:
            supported.append(method)
        else:
            skipped.append(
                {
                    "status": "skipped",
                    "refinement_method": method,
                    "reason": f"Unsupported refinement method: {method}",
                }
            )
    return list(dict.fromkeys(supported)), skipped


def _select_measurement_columns(
    df: pd.DataFrame,
    A: np.ndarray,
    metadata: dict,
    mode: str,
) -> tuple[list[str], list[int]]:
    prefixes = MEASUREMENT_PREFIXES.get(mode)
    if not prefixes:
        raise MeasurementModeUnavailable(f"Unknown measurement_mode: {mode}")

    candidate_cols: list[str] = []
    prefix_used = ""
    for prefix in prefixes:
        cols = numeric_suffix_columns(df.columns, prefix)
        if cols:
            candidate_cols = cols
            prefix_used = prefix
            break
    if not candidate_cols:
        raise MeasurementModeUnavailable(f"No columns found for measurement_mode={mode}")

    sensor_nodes = [int(v) for v in metadata.get("sensor_nodes", [])]
    if sensor_nodes:
        selected = [f"{prefix_used}{node}" for node in sensor_nodes if f"{prefix_used}{node}" in df.columns]
        if len(selected) == A.shape[0]:
            return selected, sensor_nodes

    if len(candidate_cols) < A.shape[0]:
        raise MeasurementModeUnavailable(
            f"measurement_mode={mode} has {len(candidate_cols)} columns but sensitivity matrix has {A.shape[0]} rows"
        )
    selected = candidate_cols[: A.shape[0]]
    return selected, [int(col.rsplit("_", 1)[1]) for col in selected]


def load_measurements_for_mode(
    csv_path: str | Path,
    A: np.ndarray,
    metadata: dict | None,
    measurement_mode: str,
) -> dict[str, object]:
    """Load leak truth and y vectors for one explicit measurement mode."""
    path = fail_missing(csv_path, "test.csv")
    df = pd.read_csv(path)
    leak_cols = numeric_suffix_columns(df.columns, "leak_")
    if not leak_cols:
        raise ValueError(f"No leak_* columns found in {path}")
    node_ids = [int(col.split("_", 1)[1]) for col in leak_cols]
    x_true = np.asarray(df.loc[:, leak_cols], dtype=float)
    metadata = metadata or {}

    mode = str(measurement_mode).strip().lower()
    measurement_cols, sensor_nodes = _select_measurement_columns(df, A, metadata, mode)
    y = np.asarray(df.loc[:, measurement_cols], dtype=float)
    if y.shape[1] != A.shape[0]:
        raise ValueError(
            f"Measurement column count ({y.shape[1]}) for mode={mode} does not match A rows ({A.shape[0]})."
        )
    return {
        "measurement_mode": mode,
        "dataframe": df,
        "x_true": x_true,
        "y": y,
        "node_ids": node_ids,
        "sensor_nodes": sensor_nodes,
        "measurement_columns": measurement_cols,
    }


def solve_model(
    A: np.ndarray,
    y: np.ndarray,
    model: str,
    ridge_alpha: float,
    lasso_alpha: float,
    tsvd_rank: int,
) -> np.ndarray:
    """Run a supported non-negative inverse model."""
    name = str(model).strip().lower()
    if name == "ridge":
        return np.asarray(solve_ridge(A, y, ridge_alpha, non_negative=True), dtype=float)
    if name == "positive_ridge":
        try:
            return np.asarray(solve_positive_ridge(A, y, ridge_alpha, tol=1e-8), dtype=float)
        except RuntimeError:
            return _solve_positive_ridge_with_nnls(A, y, ridge_alpha)
    if name == "nnls":
        return np.asarray(solve_nnls_batch(A, y), dtype=float)
    if name == "lasso":
        return np.asarray(solve_lasso(A, y, lasso_alpha, non_negative=True), dtype=float)
    if name in {"tsvd", "tsvd_clipped"}:
        x = np.asarray(solve_truncated_svd(A, y, tsvd_rank), dtype=float)
        return np.clip(x, 0.0, None) if name == "tsvd_clipped" else x
    raise ValueError(f"Unsupported model: {model}")


def _solve_positive_ridge_with_nnls(A: np.ndarray, y: np.ndarray, alpha: float) -> np.ndarray:
    """Solve non-negative Ridge through the equivalent augmented NNLS system."""
    single = y.ndim == 1
    y2 = y.reshape(1, -1) if single else y
    alpha = max(0.0, float(alpha))
    A_aug = np.vstack([A, np.sqrt(alpha) * np.eye(A.shape[1])])
    zero_tail = np.zeros(A.shape[1], dtype=float)
    rows = []
    for row in y2:
        y_aug = np.concatenate([row, zero_tail])
        rows.append(nnls(A_aug, y_aug, maxiter=max(1000, 20 * A_aug.shape[1]))[0])
    out = np.vstack(rows)
    return out[0] if single else out


def _as_2d(values: np.ndarray) -> np.ndarray:
    arr = np.asarray(values, dtype=float)
    return arr.reshape(1, -1) if arr.ndim == 1 else arr


def true_nodes_from_row(truth: np.ndarray, node_ids: list[int]) -> list[int]:
    return [int(node_ids[i]) for i in np.where(np.asarray(truth) > 1e-8)[0]]


def ranked_node_ids(scores: np.ndarray, node_ids: list[int], candidate_indices: Iterable[int] | None = None) -> list[int]:
    if candidate_indices is None:
        indices = range(len(node_ids))
    else:
        indices = [int(i) for i in candidate_indices]
    ranked = sorted(indices, key=lambda idx: (-abs(float(scores[idx])), int(node_ids[idx])))
    return [int(node_ids[idx]) for idx in ranked]


def _nearest_metric(network: NetworkData, true_nodes: list[int], pred_nodes: list[int], distance_fn) -> float:
    if not true_nodes or not pred_nodes:
        return float("nan")
    values = []
    for true_node in true_nodes:
        distances = [distance_fn(network, int(true_node), int(pred_node)) for pred_node in pred_nodes]
        finite = [d for d in distances if np.isfinite(d)]
        values.append(min(finite) if finite else float("inf"))
    return float(np.mean(values))


def graph_error(network: NetworkData, true_nodes: list[int], pred_nodes: list[int]) -> float:
    return _nearest_metric(network, true_nodes, pred_nodes, graph_distance)


def geographic_error_m(network: NetworkData, true_nodes: list[int], pred_nodes: list[int]) -> float:
    return _nearest_metric(network, true_nodes, pred_nodes, haversine_m)


def within_hop(network: NetworkData, true_nodes: list[int], pred_nodes: list[int], hop_count: int) -> int:
    if not true_nodes or not pred_nodes:
        return 0
    for true_node in true_nodes:
        distances = [graph_distance(network, int(true_node), int(pred_node)) for pred_node in pred_nodes]
        finite = [d for d in distances if np.isfinite(d)]
        if not finite or min(finite) > int(hop_count):
            return 0
    return 1


def topk_all_hit(true_nodes: list[int], ranked_nodes: list[int], k: int) -> int:
    true_set = set(true_nodes)
    if not true_set:
        return 0
    return int(true_set.issubset(set(ranked_nodes[: max(1, int(k))])))


def inspection_count(true_nodes: list[int], ranked_nodes: list[int]) -> int:
    true_set = set(true_nodes)
    if not true_set:
        return 0
    positions = [idx + 1 for idx, node in enumerate(ranked_nodes) if node in true_set]
    if len(positions) != len(true_set):
        return len(ranked_nodes) + 1
    return int(max(positions))


def classify_status(delta_graph_error: float, tolerance: float = 1e-9) -> str:
    if not np.isfinite(delta_graph_error):
        if delta_graph_error == float("-inf"):
            return "improved"
        if delta_graph_error == float("inf"):
            return "worsened"
        return "unchanged"
    if delta_graph_error < -tolerance:
        return "improved"
    if delta_graph_error > tolerance:
        return "worsened"
    return "unchanged"


def _delta(after: float, before: float) -> float:
    if np.isfinite(after) and np.isfinite(before):
        return float(after - before)
    if np.isfinite(after) and not np.isfinite(before):
        return float("-inf")
    if not np.isfinite(after) and np.isfinite(before):
        return float("inf")
    return 0.0


def build_comparison_row(
    *,
    dataset: str,
    sample_id: int,
    model: str,
    measurement_mode: str,
    refinement_method: str,
    top_k: int,
    network: NetworkData,
    A: np.ndarray,
    y_row: np.ndarray,
    truth: np.ndarray,
    node_ids: list[int],
    direct_scores: np.ndarray,
    refined_scores: np.ndarray,
    refined_ranked_nodes: list[int] | None,
    notes: str,
) -> dict[str, object]:
    """Build one before/after row using graph error as the status metric."""
    true_nodes = true_nodes_from_row(truth, node_ids)
    leak_count = max(1, len(true_nodes))
    direct_ranked = ranked_node_ids(direct_scores, node_ids)
    refined_ranked = refined_ranked_nodes or ranked_node_ids(refined_scores, node_ids)
    direct_pred = direct_ranked[:leak_count]
    refined_pred = refined_ranked[:leak_count]

    direct_graph = graph_error(network, true_nodes, direct_pred)
    refined_graph = graph_error(network, true_nodes, refined_pred)
    direct_geo = geographic_error_m(network, true_nodes, direct_pred)
    refined_geo = geographic_error_m(network, true_nodes, refined_pred)
    delta_graph = _delta(refined_graph, direct_graph)
    delta_geo = _delta(refined_geo, direct_geo)

    row = {
        "dataset": dataset,
        "sample_id": int(sample_id),
        "model": str(model),
        "measurement_mode": str(measurement_mode),
        "refinement_method": str(refinement_method),
        "top_k": int(top_k),
        "true_nodes": ";".join(map(str, true_nodes)),
        "direct_pred_nodes": ";".join(map(str, direct_pred)),
        "refined_pred_nodes": ";".join(map(str, refined_pred)),
        "direct_graph_error": direct_graph,
        "refined_graph_error": refined_graph,
        "delta_graph_error": delta_graph,
        "direct_geographic_error_m": direct_geo,
        "refined_geographic_error_m": refined_geo,
        "delta_geographic_error_m": delta_geo,
        "direct_within_1_hop": within_hop(network, true_nodes, direct_pred, 1),
        "refined_within_1_hop": within_hop(network, true_nodes, refined_pred, 1),
        "direct_within_2_hop": within_hop(network, true_nodes, direct_pred, 2),
        "refined_within_2_hop": within_hop(network, true_nodes, refined_pred, 2),
        "direct_within_3_hop": within_hop(network, true_nodes, direct_pred, 3),
        "refined_within_3_hop": within_hop(network, true_nodes, refined_pred, 3),
        "direct_top3": topk_all_hit(true_nodes, direct_ranked, 3),
        "refined_top3": topk_all_hit(true_nodes, refined_ranked, 3),
        "direct_top5": topk_all_hit(true_nodes, direct_ranked, 5),
        "refined_top5": topk_all_hit(true_nodes, refined_ranked, 5),
        "direct_inspection_count": inspection_count(true_nodes, direct_ranked),
        "refined_inspection_count": inspection_count(true_nodes, refined_ranked),
        "delta_inspection_count": inspection_count(true_nodes, refined_ranked) - inspection_count(true_nodes, direct_ranked),
        "direct_residual_norm": float(np.linalg.norm(A @ direct_scores - y_row)),
        "refined_residual_norm": float(np.linalg.norm(A @ refined_scores - y_row)),
        "status": classify_status(delta_graph),
        "notes": notes,
    }
    return row


def _topk_refinement_for_sample(
    A: np.ndarray,
    y_row: np.ndarray,
    direct_scores: np.ndarray,
    top_k: int,
    leak_count: int,
    model: str,
    node_ids: list[int],
) -> tuple[np.ndarray, list[int], str]:
    refined, trials = refine_candidates(
        A=A,
        y=y_row.reshape(1, -1),
        x_pred=direct_scores.reshape(1, -1),
        k=int(top_k),
        leak_count=max(1, int(leak_count)),
        non_negative=True,
        source_model=model,
    )
    refined_scores = refined[0]
    selected = ranked_node_ids(refined_scores, node_ids)
    direct_candidates = ranked_node_ids(direct_scores, node_ids)[: min(int(top_k), len(node_ids))]
    refined_ranked = list(dict.fromkeys([*selected[:leak_count], *direct_candidates, *ranked_node_ids(direct_scores, node_ids)]))
    best_residual = min((trial.residual_norm for trial in trials), default=float("nan"))
    notes = f"topk candidate residual refinement; candidate_nodes={min(int(top_k), len(node_ids))}; best_candidate_residual={best_residual:.12g}"
    return refined_scores, refined_ranked, notes


def _cluster_count_from_arg(value: str, network: NetworkData) -> int:
    text = str(value).strip().lower()
    if text == "sqrt":
        return max(2, min(network.num_nodes, int(round(np.sqrt(network.num_nodes)))))
    return max(2, min(network.num_nodes, int(text)))


def _regional_refinement_for_sample(
    *,
    A: np.ndarray,
    y_row: np.ndarray,
    model: str,
    method: str,
    top_k: int,
    network: NetworkData,
    node_ids: list[int],
    sensor_nodes: list[int],
    seed: int,
    direct_scores: np.ndarray,
    grouping: str,
    cluster_count: int,
    aggregation: str,
    region_solver_for_v2: str,
    ridge_alpha: float,
    lasso_alpha: float,
    tsvd_rank: int,
) -> tuple[np.ndarray, list[int], str]:
    groupings = make_region_groupings(network, A, sensor_nodes, [cluster_count], [grouping], seed)
    mapping = groupings[(grouping, cluster_count)]
    A_region, region_ids, region_members = build_reduced_sensitivity_matrix(A, network, mapping, aggregation)
    region_solver = model if method == "effective_network" else region_solver_for_v2
    region_scores = solve_model(A_region, y_row, region_solver, ridge_alpha, lasso_alpha, tsvd_rank).reshape(-1)
    selected_region_count = max(1, min(int(top_k), len(region_ids)))
    ranked_region_cols = sorted(range(len(region_ids)), key=lambda idx: (-abs(float(region_scores[idx])), int(region_ids[idx])))
    selected_regions = [int(region_ids[idx]) for idx in ranked_region_cols[:selected_region_count]]
    node_to_col = {int(node): idx for idx, node in enumerate(node_ids)}
    candidate_nodes = sorted({int(node) for region in selected_regions for node in region_members.get(region, []) if int(node) in node_to_col})
    candidate_indices = [node_to_col[node] for node in candidate_nodes]

    refined_scores = np.zeros(len(node_ids), dtype=float)
    if candidate_indices:
        local_scores = solve_model(A[:, candidate_indices], y_row, model, ridge_alpha, lasso_alpha, tsvd_rank).reshape(-1)
        for idx, value in zip(candidate_indices, local_scores):
            refined_scores[idx] = float(value)
        refined_ranked = ranked_node_ids(refined_scores, node_ids, candidate_indices)
    else:
        refined_ranked = ranked_node_ids(direct_scores, node_ids)

    notes = (
        f"{method}; grouping={grouping}; cluster_count={cluster_count}; aggregation={aggregation}; "
        f"region_solver={region_solver}; selected_regions={';'.join(map(str, selected_regions))}; "
        f"candidate_node_count={len(candidate_nodes)}"
    )
    return refined_scores, refined_ranked, notes


def _ambiguity_family_for_sample(
    direct_scores: np.ndarray,
    node_ids: list[int],
    corr: np.ndarray,
    top_k: int,
    threshold: float,
) -> tuple[np.ndarray, list[int], str]:
    ranked_cols = sorted(range(len(node_ids)), key=lambda idx: (-abs(float(direct_scores[idx])), int(node_ids[idx])))
    seed_cols = ranked_cols[: max(1, min(int(top_k), len(ranked_cols)))]
    expanded = set(seed_cols)
    for seed_col in seed_cols:
        for idx in range(corr.shape[0]):
            if abs(float(corr[seed_col, idx])) >= float(threshold):
                expanded.add(idx)
    ranked_expanded = sorted(expanded, key=lambda idx: (-abs(float(direct_scores[idx])), int(node_ids[idx])))
    ranked_nodes = [int(node_ids[idx]) for idx in ranked_expanded]
    notes = f"diagnostic ambiguity-family expansion; corr_threshold={threshold:g}; reported_candidate_count={len(ranked_nodes)}"
    return np.asarray(direct_scores, dtype=float), ranked_nodes, notes


def add_case_status_columns(rows: pd.DataFrame) -> pd.DataFrame:
    """Ensure delta and status columns exist and use refined - direct."""
    out = rows.copy()
    if "delta_graph_error" not in out:
        out["delta_graph_error"] = [
            _delta(float(refined), float(direct))
            for refined, direct in zip(out["refined_graph_error"], out["direct_graph_error"])
        ]
    if "status" not in out:
        out["status"] = [classify_status(float(delta)) for delta in out["delta_graph_error"]]
    return out


def summarise_validation_rows(rows: pd.DataFrame, dataset: str | None = None) -> pd.DataFrame:
    """Aggregate before/after rows without hiding worsened samples."""
    if rows.empty:
        return pd.DataFrame(
            columns=[
                "dataset",
                "model",
                "measurement_mode",
                "refinement_method",
                "top_k",
                "samples",
                "mean_direct_graph_error",
                "mean_refined_graph_error",
                "mean_delta_graph_error",
                "median_delta_graph_error",
                "percent_improved",
                "percent_unchanged",
                "percent_worsened",
                "mean_direct_geographic_error_m",
                "mean_refined_geographic_error_m",
                "direct_within_2_hop",
                "refined_within_2_hop",
                "direct_top5",
                "refined_top5",
                "mean_direct_residual_norm",
                "mean_refined_residual_norm",
            ]
        )

    rows = add_case_status_columns(rows)
    group_cols = ["dataset", "model", "measurement_mode", "refinement_method", "top_k"]
    summary_rows = []
    for key, sub in rows.groupby(group_cols, dropna=False):
        total = max(1, len(sub))
        status_counts = sub["status"].value_counts()
        summary_rows.append(
            {
                "dataset": key[0] if dataset is None else key[0],
                "model": key[1],
                "measurement_mode": key[2],
                "refinement_method": key[3],
                "top_k": int(key[4]),
                "samples": int(len(sub)),
                "mean_direct_graph_error": float(sub["direct_graph_error"].replace([np.inf, -np.inf], np.nan).mean()),
                "median_direct_graph_error": float(sub["direct_graph_error"].replace([np.inf, -np.inf], np.nan).median()),
                "mean_refined_graph_error": float(sub["refined_graph_error"].replace([np.inf, -np.inf], np.nan).mean()),
                "median_refined_graph_error": float(sub["refined_graph_error"].replace([np.inf, -np.inf], np.nan).median()),
                "mean_delta_graph_error": float(sub["delta_graph_error"].replace([np.inf, -np.inf], np.nan).mean()),
                "median_delta_graph_error": float(sub["delta_graph_error"].replace([np.inf, -np.inf], np.nan).median()),
                "percent_improved": float(100.0 * status_counts.get("improved", 0) / total),
                "percent_unchanged": float(100.0 * status_counts.get("unchanged", 0) / total),
                "percent_worsened": float(100.0 * status_counts.get("worsened", 0) / total),
                "worst_degradation": float(sub["delta_graph_error"].replace([np.inf, -np.inf], np.nan).max()),
                "best_improvement": float(sub["delta_graph_error"].replace([np.inf, -np.inf], np.nan).min()),
                "mean_direct_geographic_error_m": float(sub["direct_geographic_error_m"].replace([np.inf, -np.inf], np.nan).mean()),
                "mean_refined_geographic_error_m": float(sub["refined_geographic_error_m"].replace([np.inf, -np.inf], np.nan).mean()),
                "mean_delta_geographic_error_m": float(sub["delta_geographic_error_m"].replace([np.inf, -np.inf], np.nan).mean()),
                "direct_within_1_hop": float(sub["direct_within_1_hop"].mean()) if "direct_within_1_hop" in sub else np.nan,
                "refined_within_1_hop": float(sub["refined_within_1_hop"].mean()) if "refined_within_1_hop" in sub else np.nan,
                "direct_within_2_hop": float(sub["direct_within_2_hop"].mean()),
                "refined_within_2_hop": float(sub["refined_within_2_hop"].mean()),
                "direct_within_3_hop": float(sub["direct_within_3_hop"].mean()) if "direct_within_3_hop" in sub else np.nan,
                "refined_within_3_hop": float(sub["refined_within_3_hop"].mean()) if "refined_within_3_hop" in sub else np.nan,
                "direct_top3": float(sub["direct_top3"].mean()) if "direct_top3" in sub else np.nan,
                "refined_top3": float(sub["refined_top3"].mean()) if "refined_top3" in sub else np.nan,
                "direct_top5": float(sub["direct_top5"].mean()),
                "refined_top5": float(sub["refined_top5"].mean()),
                "mean_direct_inspection_count": float(sub["direct_inspection_count"].mean()) if "direct_inspection_count" in sub else np.nan,
                "mean_refined_inspection_count": float(sub["refined_inspection_count"].mean()) if "refined_inspection_count" in sub else np.nan,
                "mean_direct_residual_norm": float(sub["direct_residual_norm"].mean()),
                "mean_refined_residual_norm": float(sub["refined_residual_norm"].mean()),
            }
        )
    return pd.DataFrame(summary_rows).sort_values(
        ["measurement_mode", "model", "refinement_method", "top_k"],
        kind="stable",
    )


def split_case_tables(rows: pd.DataFrame) -> dict[str, pd.DataFrame]:
    rows = add_case_status_columns(rows)
    return {
        "improved": rows[rows["status"] == "improved"].sort_values("delta_graph_error", ascending=True),
        "worsened": rows[rows["status"] == "worsened"].sort_values("delta_graph_error", ascending=False),
        "unchanged": rows[rows["status"] == "unchanged"].sort_values(["model", "measurement_mode", "sample_id"]),
        "worst_degradations": rows.sort_values("delta_graph_error", ascending=False).head(50),
        "best_improvements": rows.sort_values("delta_graph_error", ascending=True).head(50),
    }


def _write_plots(rows: pd.DataFrame, out: Path) -> list[str]:
    if rows.empty:
        return []
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    paths: list[str] = []
    finite = rows.replace([np.inf, -np.inf], np.nan).dropna(subset=["direct_graph_error", "refined_graph_error"])
    if not finite.empty:
        plt.figure(figsize=(7.2, 5.4))
        for method, sub in finite.groupby("refinement_method"):
            plt.scatter(sub["direct_graph_error"], sub["refined_graph_error"], s=28, alpha=0.75, label=method)
        max_val = float(max(finite["direct_graph_error"].max(), finite["refined_graph_error"].max()))
        plt.plot([0, max_val], [0, max_val], color="#111827", linewidth=1.0, linestyle="--")
        plt.xlabel("Direct graph error (hops)")
        plt.ylabel("Refined graph error (hops)")
        plt.title("Before/After Graph Error")
        plt.grid(alpha=0.3)
        plt.legend(fontsize=8)
        plt.tight_layout()
        path = out / "before_after_graph_error.png"
        plt.savefig(path, dpi=220)
        plt.close()
        paths.append(str(path))

    delta = rows["delta_graph_error"].replace([np.inf, -np.inf], np.nan).dropna()
    if not delta.empty:
        plt.figure(figsize=(7.2, 4.8))
        plt.hist(delta, bins=min(30, max(5, int(np.sqrt(len(delta))))), color="#2563eb", edgecolor="white")
        plt.axvline(0.0, color="#111827", linewidth=1.0)
        plt.xlabel("Delta graph error (refined - direct)")
        plt.ylabel("Cases")
        plt.title("Refinement Improvement Distribution")
        plt.grid(axis="y", alpha=0.3)
        plt.tight_layout()
        path = out / "improvement_distribution.png"
        plt.savefig(path, dpi=220)
        plt.close()
        paths.append(str(path))
    return paths


def _write_summary_md(
    out: Path,
    dataset: str,
    rows: pd.DataFrame,
    summary: pd.DataFrame,
    skipped: list[dict[str, object]],
    plots: list[str],
) -> Path:
    lines = [
        "# Regional Refinement Validation",
        "",
        f"Dataset: `{dataset}`.",
        "",
        "This validation compares each requested refinement against the direct inverse prediction for the same sample, model, measurement mode, sensor placement, and leak count.",
        "",
        "## Outputs",
        "",
        "- `regional_refinement_rows.csv`: per-sample before/after rows.",
        "- `regional_refinement_summary.csv`: grouped aggregate metrics.",
        "- `improved_cases.csv`, `worsened_cases.csv`, `unchanged_cases.csv`: explicit status partitions.",
        "- `worst_degradations.csv`, `best_improvements.csv`: sorted case lists.",
        "- `analysis_config.json`: command/configuration and selected samples.",
        "- `skipped_methods.json`: unsupported or unavailable requested items.",
    ]
    if plots:
        lines.extend(["- Plot outputs: " + ", ".join(f"`{Path(p).name}`" for p in plots) + "."])

    lines.extend(["", "## Aggregate Result", ""])
    if summary.empty:
        lines.append("No validation rows were produced. Inspect `skipped_methods.json` for the reason.")
    else:
        report_cols = [
            "model",
            "measurement_mode",
            "refinement_method",
            "top_k",
            "samples",
            "mean_direct_graph_error",
            "mean_refined_graph_error",
            "mean_delta_graph_error",
            "percent_improved",
            "percent_worsened",
        ]
        for _, row in summary.sort_values(["measurement_mode", "model", "mean_delta_graph_error"]).head(20).iterrows():
            lines.append(
                "- "
                + ", ".join(
                    [
                        f"{col}=`{row[col]:.3g}`" if isinstance(row[col], (float, np.floating)) else f"{col}=`{row[col]}`"
                        for col in report_cols
                        if col in row
                    ]
                )
            )

    lines.extend(["", "## Case Status Counts", ""])
    if rows.empty:
        lines.append("No improved/worsened/unchanged case counts are available.")
    else:
        counts = rows["status"].value_counts().to_dict()
        lines.append(
            f"Improved: `{counts.get('improved', 0)}`; unchanged: `{counts.get('unchanged', 0)}`; worsened: `{counts.get('worsened', 0)}`."
        )
        worsened = rows[rows["status"] == "worsened"]
        if not worsened.empty:
            worst = worsened.sort_values("delta_graph_error", ascending=False).iloc[0]
            lines.append(
                f"Worst degradation: sample `{int(worst['sample_id'])}`, model `{worst['model']}`, mode `{worst['measurement_mode']}`, "
                f"method `{worst['refinement_method']}`, top_k `{int(worst['top_k'])}`, delta graph error `{float(worst['delta_graph_error']):.3g}`."
            )

    lines.extend(["", "## Skipped Items", ""])
    if skipped:
        for item in skipped[:30]:
            label = item.get("refinement_method", item.get("model", item.get("measurement_mode", "item")))
            lines.append(f"- `{label}`: {item.get('reason', 'skipped')}")
        if len(skipped) > 30:
            lines.append(f"- Additional skipped records: `{len(skipped) - 30}`.")
    else:
        lines.append("No requested models, methods, or measurement modes were skipped.")

    lines.extend(
        [
            "",
            "## Interpretation rule",
            "",
            "Regional refinement improves localisation when the refined graph/geographic errors decrease on the same measurement mode and the percent_improved plus mean/median deltas support the claim.",
            "",
            "Regional refinement worsens localisation when candidate restriction removes the true area, when cluster aggregation points at the wrong region, or when a lower residual fit moves the reported node farther away.",
            "",
            "This method should not be treated as validated improvement unless percent_improved and mean/median deltas support it.",
            "",
            "Residual improvement alone is not sufficient.",
            "",
            "Clean, scenario-noisy, and demand-perturbed rows must be interpreted separately.",
        ]
    )
    path = out / "regional_refinement_summary.md"
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return path


def run_analysis(args: argparse.Namespace) -> dict[str, object]:
    network_path = fail_missing(args.network, "network.json")
    scenario_dir = fail_missing(args.scenario_dir, "scenario directory")
    sensitivity_path = fail_missing(scenario_dir / "sensitivity_A.npy", "sensitivity matrix")
    test_path = fail_missing(scenario_dir / "test.csv", "test.csv")
    out = ensure_output_dir(args.output_dir)
    if any(out.iterdir()) and not args.overwrite:
        raise FileExistsError(f"Output directory is not empty: {out}. Pass --overwrite to refresh outputs.")

    A = np.asarray(np.load(sensitivity_path), dtype=float)
    metadata_path = scenario_dir / "metadata.json"
    metadata = json.loads(metadata_path.read_text(encoding="utf-8")) if metadata_path.exists() else {}
    network = load_network_data(network_path)
    dataset = network_path.parent.name
    top_k_values = parse_int_tokens(args.top_k_values, [3, 5, 10])
    measurement_modes = [m.lower() for m in parse_tokens(args.measurement_modes, ["clean", "scenario_noisy"])]
    models, skipped = resolve_requested_models(parse_tokens(args.models, ["ridge", "nnls", "positive_ridge"]))
    methods, method_skips = resolve_requested_methods(parse_tokens(args.refinement_methods, ["topk", "effective_network", "regional_v2"]))
    skipped.extend(method_skips)
    effective_cluster_count = _cluster_count_from_arg(args.effective_cluster_count, network)
    regional_cluster_count = _cluster_count_from_arg(args.regional_cluster_count, network)

    rows: list[dict[str, object]] = []
    selected_samples_by_mode: dict[str, list[int]] = {}
    measurement_columns_by_mode: dict[str, list[str]] = {}
    sensor_nodes_by_mode: dict[str, list[int]] = {}

    for measurement_mode in measurement_modes:
        try:
            loaded = load_measurements_for_mode(test_path, A, metadata, measurement_mode)
        except MeasurementModeUnavailable as exc:
            skipped.append({"status": "skipped", "measurement_mode": measurement_mode, "reason": str(exc)})
            continue

        df = loaded["dataframe"]
        x_true_full = np.asarray(loaded["x_true"], dtype=float)
        y_full = np.asarray(loaded["y"], dtype=float)
        node_ids = [int(v) for v in loaded["node_ids"]]
        sensor_nodes = [int(v) for v in loaded["sensor_nodes"]]
        sample_indices = selected_sample_indices(len(df), args.max_samples, args.seed)
        sample_ids = [int(v) for v in df.index.to_numpy()[sample_indices]]
        selected_samples_by_mode[measurement_mode] = sample_ids
        measurement_columns_by_mode[measurement_mode] = [str(v) for v in loaded["measurement_columns"]]
        sensor_nodes_by_mode[measurement_mode] = sensor_nodes
        x_true = x_true_full[sample_indices]
        y = y_full[sample_indices]
        _, corr = column_metrics(A)

        for model in models:
            try:
                direct_pred = _as_2d(solve_model(A, y, model, args.ridge_alpha, args.lasso_alpha, args.tsvd_rank))
            except Exception as exc:
                skipped.append(
                    {
                        "status": "skipped",
                        "model": model,
                        "measurement_mode": measurement_mode,
                        "reason": f"Direct solve failed for model={model}, measurement_mode={measurement_mode}: {exc}",
                    }
                )
                continue

            for method in methods:
                for top_k in top_k_values:
                    for local_idx, sample_id in enumerate(sample_ids):
                        truth = x_true[local_idx]
                        y_row = y[local_idx]
                        direct_scores = direct_pred[local_idx]
                        true_nodes = true_nodes_from_row(truth, node_ids)
                        leak_count = max(1, len(true_nodes))
                        try:
                            if method == "topk":
                                refined_scores, refined_ranked, notes = _topk_refinement_for_sample(
                                    A=A,
                                    y_row=y_row,
                                    direct_scores=direct_scores,
                                    top_k=top_k,
                                    leak_count=leak_count,
                                    model=model,
                                    node_ids=node_ids,
                                )
                            elif method == "effective_network":
                                refined_scores, refined_ranked, notes = _regional_refinement_for_sample(
                                    A=A,
                                    y_row=y_row,
                                    model=model,
                                    method=method,
                                    top_k=top_k,
                                    network=network,
                                    node_ids=node_ids,
                                    sensor_nodes=sensor_nodes,
                                    seed=args.seed,
                                    direct_scores=direct_scores,
                                    grouping=args.effective_grouping,
                                    cluster_count=effective_cluster_count,
                                    aggregation=args.effective_aggregation,
                                    region_solver_for_v2=args.regional_region_solver,
                                    ridge_alpha=args.ridge_alpha,
                                    lasso_alpha=args.lasso_alpha,
                                    tsvd_rank=args.tsvd_rank,
                                )
                            elif method == "regional_v2":
                                refined_scores, refined_ranked, notes = _regional_refinement_for_sample(
                                    A=A,
                                    y_row=y_row,
                                    model=model,
                                    method=method,
                                    top_k=top_k,
                                    network=network,
                                    node_ids=node_ids,
                                    sensor_nodes=sensor_nodes,
                                    seed=args.seed,
                                    direct_scores=direct_scores,
                                    grouping=args.regional_grouping,
                                    cluster_count=regional_cluster_count,
                                    aggregation=args.regional_aggregation,
                                    region_solver_for_v2=args.regional_region_solver,
                                    ridge_alpha=args.ridge_alpha,
                                    lasso_alpha=args.lasso_alpha,
                                    tsvd_rank=args.tsvd_rank,
                                )
                            elif method == "ambiguity_family":
                                refined_scores, refined_ranked, notes = _ambiguity_family_for_sample(
                                    direct_scores=direct_scores,
                                    node_ids=node_ids,
                                    corr=corr,
                                    top_k=top_k,
                                    threshold=args.ambiguity_corr_threshold,
                                )
                            else:
                                raise ValueError(f"Unsupported refinement method: {method}")

                            rows.append(
                                build_comparison_row(
                                    dataset=dataset,
                                    sample_id=sample_id,
                                    model=model,
                                    measurement_mode=measurement_mode,
                                    refinement_method=method,
                                    top_k=top_k,
                                    network=network,
                                    A=A,
                                    y_row=y_row,
                                    truth=truth,
                                    node_ids=node_ids,
                                    direct_scores=direct_scores,
                                    refined_scores=refined_scores,
                                    refined_ranked_nodes=refined_ranked,
                                    notes=notes,
                                )
                            )
                        except Exception as exc:
                            skipped.append(
                                {
                                    "status": "skipped",
                                    "model": model,
                                    "measurement_mode": measurement_mode,
                                    "refinement_method": method,
                                    "top_k": int(top_k),
                                    "sample_id": int(sample_id),
                                    "reason": f"Evaluation failed: {exc}",
                                }
                            )

    rows_df = pd.DataFrame(rows)
    for column in ROW_COLUMNS:
        if column not in rows_df:
            rows_df[column] = pd.Series(dtype=object)
    if not rows_df.empty:
        rows_df = rows_df.loc[:, [*ROW_COLUMNS, *[c for c in rows_df.columns if c not in ROW_COLUMNS]]]
    summary_df = summarise_validation_rows(rows_df, dataset)
    case_tables = split_case_tables(rows_df) if not rows_df.empty else {
        "improved": pd.DataFrame(columns=rows_df.columns),
        "worsened": pd.DataFrame(columns=rows_df.columns),
        "unchanged": pd.DataFrame(columns=rows_df.columns),
        "worst_degradations": pd.DataFrame(columns=rows_df.columns),
        "best_improvements": pd.DataFrame(columns=rows_df.columns),
    }

    rows_df.to_csv(out / "regional_refinement_rows.csv", index=False)
    summary_df.to_csv(out / "regional_refinement_summary.csv", index=False)
    case_tables["improved"].to_csv(out / "improved_cases.csv", index=False)
    case_tables["worsened"].to_csv(out / "worsened_cases.csv", index=False)
    case_tables["unchanged"].to_csv(out / "unchanged_cases.csv", index=False)
    case_tables["worst_degradations"].to_csv(out / "worst_degradations.csv", index=False)
    case_tables["best_improvements"].to_csv(out / "best_improvements.csv", index=False)

    config = {
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "network": str(network_path.resolve()),
        "scenario_dir": str(scenario_dir.resolve()),
        "output_dir": str(out.resolve()),
        "dataset": dataset,
        "seed": int(args.seed),
        "models": models,
        "requested_models": parse_tokens(args.models, ["ridge", "nnls", "positive_ridge"]),
        "measurement_modes": measurement_modes,
        "refinement_methods": methods,
        "requested_refinement_methods": parse_tokens(args.refinement_methods, ["topk", "effective_network", "regional_v2"]),
        "top_k_values": top_k_values,
        "max_samples": args.max_samples,
        "selected_samples_by_mode": selected_samples_by_mode,
        "sensor_nodes_by_mode": sensor_nodes_by_mode,
        "measurement_columns_by_mode": measurement_columns_by_mode,
        "ridge_alpha": float(args.ridge_alpha),
        "lasso_alpha": float(args.lasso_alpha),
        "tsvd_rank": int(args.tsvd_rank),
        "effective_network": {
            "grouping": args.effective_grouping,
            "cluster_count": int(effective_cluster_count),
            "aggregation": args.effective_aggregation,
        },
        "regional_v2": {
            "grouping": args.regional_grouping,
            "cluster_count": int(regional_cluster_count),
            "aggregation": args.regional_aggregation,
            "region_solver": args.regional_region_solver,
        },
        "ambiguity_corr_threshold": float(args.ambiguity_corr_threshold),
        "git": _git_info(ROOT),
    }
    write_json(out / "analysis_config.json", config)
    write_json(out / "skipped_methods.json", {"skipped": skipped})
    plots = _write_plots(rows_df, out) if args.make_plots else []
    summary_md = _write_summary_md(out, dataset, rows_df, summary_df, skipped, plots)

    return {
        "output_dir": str(out),
        "rows": str(out / "regional_refinement_rows.csv"),
        "summary": str(out / "regional_refinement_summary.csv"),
        "summary_md": str(summary_md),
        "skipped": skipped,
        "num_rows": int(len(rows_df)),
    }


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--network", required=True, type=Path)
    parser.add_argument("--scenario-dir", required=True, type=Path)
    parser.add_argument("--models", nargs="+", default=["ridge", "nnls", "positive_ridge"])
    parser.add_argument("--measurement-modes", nargs="+", default=["clean", "scenario_noisy"])
    parser.add_argument("--refinement-methods", nargs="+", default=["topk", "effective_network", "regional_v2"])
    parser.add_argument("--top-k-values", nargs="+", default=["3", "5", "10"])
    parser.add_argument("--seed", type=int, default=20260606)
    parser.add_argument("--output-dir", required=True, type=Path)
    parser.add_argument("--max-samples", type=int, default=None)
    parser.add_argument("--ridge-alpha", type=float, default=1e-3)
    parser.add_argument("--lasso-alpha", type=float, default=1e-5)
    parser.add_argument("--tsvd-rank", type=int, default=8)
    parser.add_argument("--effective-grouping", default="geographic")
    parser.add_argument("--effective-cluster-count", default="sqrt")
    parser.add_argument("--effective-aggregation", default="mean")
    parser.add_argument("--regional-grouping", default="geographic")
    parser.add_argument("--regional-cluster-count", default="sqrt")
    parser.add_argument("--regional-aggregation", default="mean")
    parser.add_argument("--regional-region-solver", default="nnls")
    parser.add_argument("--ambiguity-corr-threshold", type=float, default=0.98)
    parser.add_argument("--make-plots", action="store_true")
    parser.add_argument("--overwrite", action="store_true")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> dict[str, object]:
    return run_analysis(parse_args(argv))


if __name__ == "__main__":
    main()
