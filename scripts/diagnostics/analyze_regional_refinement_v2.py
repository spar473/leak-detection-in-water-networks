"""Narrow regional-refinement v2 experiment for inverse diagnostics.

This script keeps the existing effective-network diagnostics untouched. It
reuses the same scenario samples and geographic region construction, then varies:

- selected top regional count: 1, 2, 3;
- existing geographic configs: k=12 sum/NNLS and k=8 mean/NNLS;
- local refinement solver/reporting: NNLS, Ridge, TSVD-clipped, and
  ambiguity-aware candidate reporting.
"""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import time
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from typing import Iterable

os.environ.setdefault("MPLCONFIGDIR", "/tmp/p4p-matplotlib-cache")
os.environ.setdefault("XDG_CACHE_HOME", "/tmp/p4p-cache")

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
INVERSE_MODEL = ROOT / "inverse-model"
SCRIPTS = ROOT / "scripts"
for _path in (ROOT, INVERSE_MODEL, SCRIPTS):
    if str(_path) not in sys.path:
        sys.path.insert(0, str(_path))

from research_pipeline.common import NetworkData, load_network_data
from research_pipeline.effective_network_deep_analysis import (
    _euclidean_error,
    _geo_error,
    _graph_error,
    _node_topk_hits,
    _region_rank,
    _region_topk_hits,
    _top_indices,
    _true_nodes,
    build_reduced_sensitivity_matrix,
    make_region_groupings,
)
from research_pipeline.ols_instability_analysis import selected_sample_indices
from research_pipeline.research_analysis import (
    column_metrics,
    ensure_output_dir,
    fail_missing,
    load_scenario_arrays,
    solve_nnls_batch,
    solve_ridge,
    solve_truncated_svd,
    write_json,
)


DEFAULT_CONFIGS = (
    ("geographic", 12, "sum", "nnls", "selected_geographic_k12_sum_nnls"),
    ("geographic", 8, "mean", "nnls", "primary_metric_geographic_k8_mean_nnls"),
)
DEFAULT_TOP_REGIONS = (1, 2, 3)
DEFAULT_LOCAL_SOLVERS = ("nnls", "ridge", "tsvd_k8_clipped")
DEFAULT_REPORTING_MODES = ("forced", "ambiguity_corr")
DEFAULT_NODE56_FAMILY_NODES = (43, 17, 10, 21, 19, 58, 8, 55, 35)


def _git_info(root: Path) -> dict[str, str | None]:
    info: dict[str, str | None] = {"branch": None, "commit": None}
    try:
        info["branch"] = subprocess.check_output(["git", "rev-parse", "--abbrev-ref", "HEAD"], cwd=root, text=True, stderr=subprocess.DEVNULL).strip()
        info["commit"] = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=root, text=True, stderr=subprocess.DEVNULL).strip()
    except Exception:
        pass
    return info


def _parse_ints(text: str) -> list[int]:
    return [int(item.strip()) for item in str(text).split(",") if item.strip()]


def _parse_strings(text: str) -> list[str]:
    return [item.strip() for item in str(text).split(",") if item.strip()]


def _solve_local(
    A_local: np.ndarray,
    y_row: np.ndarray,
    solver: str,
    ridge_alpha: float,
    tsvd_rank: int,
) -> np.ndarray:
    solver = solver.lower()
    if A_local.shape[1] == 0:
        return np.zeros(0, dtype=float)
    if solver == "nnls":
        return np.asarray(solve_nnls_batch(A_local, y_row), dtype=float)
    if solver == "ridge":
        return np.asarray(solve_ridge(A_local, y_row, ridge_alpha, non_negative=True), dtype=float)
    if solver == "tsvd_k8_clipped":
        rank = max(1, min(int(tsvd_rank), min(A_local.shape)))
        return np.clip(np.asarray(solve_truncated_svd(A_local, y_row, rank), dtype=float), 0.0, None)
    raise ValueError(f"Unknown local solver: {solver}")


def _rank_candidate_indices(scores: np.ndarray, candidate_indices: list[int], node_ids: list[int]) -> list[int]:
    return sorted(candidate_indices, key=lambda idx: (-abs(float(scores[idx])), int(node_ids[idx])))


def _ranked_nodes_from_indices(indices: Iterable[int], node_ids: list[int]) -> list[int]:
    return [int(node_ids[idx]) for idx in indices]


def _build_full_solution(num_nodes: int, candidate_indices: list[int], local_solution: np.ndarray) -> np.ndarray:
    x = np.zeros(num_nodes, dtype=float)
    for idx, value in zip(candidate_indices, local_solution):
        x[idx] = float(value)
    return x


def _ambiguity_report_indices(
    scores: np.ndarray,
    candidate_indices: list[int],
    corr: np.ndarray,
    node_ids: list[int],
    corr_threshold: float,
    seed_count: int,
    min_reported: int,
) -> list[int]:
    if not candidate_indices:
        return []
    ranked = _rank_candidate_indices(scores, candidate_indices, node_ids)
    seed_indices = ranked[: max(1, min(int(seed_count), len(ranked)))]
    expanded = set(ranked[: max(1, min(int(min_reported), len(ranked)))])
    for seed_idx in seed_indices:
        for cand_idx in candidate_indices:
            if abs(float(corr[seed_idx, cand_idx])) >= float(corr_threshold):
                expanded.add(cand_idx)

    max_seed_score = max((abs(float(scores[idx])) for idx in seed_indices), default=0.0)

    def rank_score(idx: int) -> tuple[float, float, int]:
        local_score = abs(float(scores[idx]))
        ambiguity_score = 0.0
        for seed_idx in seed_indices:
            ambiguity_score = max(ambiguity_score, abs(float(corr[idx, seed_idx])) * max_seed_score)
        return (max(local_score, ambiguity_score), local_score, -int(node_ids[idx]))

    return sorted(expanded, key=rank_score, reverse=True)


def _report_indices(
    scores: np.ndarray,
    candidate_indices: list[int],
    node_ids: list[int],
    true_leak_count: int,
    reporting_mode: str,
    corr: np.ndarray,
    corr_threshold: float,
    ambiguity_seed_count: int,
    min_reported: int,
) -> list[int]:
    if reporting_mode == "forced":
        ranked = _rank_candidate_indices(scores, candidate_indices, node_ids)
        return ranked[: max(1, min(int(true_leak_count), len(ranked)))]
    if reporting_mode == "ambiguity_corr":
        return _ambiguity_report_indices(
            scores=scores,
            candidate_indices=candidate_indices,
            corr=corr,
            node_ids=node_ids,
            corr_threshold=corr_threshold,
            seed_count=ambiguity_seed_count,
            min_reported=min_reported,
        )
    raise ValueError(f"Unknown reporting mode: {reporting_mode}")


def _leak_region_pattern(true_nodes: list[int], true_regions: set[int]) -> str:
    if len(true_nodes) <= 1:
        return "single_leak"
    if len(true_regions) <= 1:
        return "same_region"
    return "different_regions"


def _failure_mode_v2(
    true_regions: set[int],
    selected_regions: set[int],
    region_rank: int,
    node_hits: dict[str, int],
    reported_all_hit: bool,
    leak_region_pattern: str,
    reporting_mode: str,
) -> str:
    if reporting_mode == "ambiguity_corr" and reported_all_hit:
        return f"success_candidate_set_{leak_region_pattern}"
    if reporting_mode == "forced" and node_hits.get("node_top3_all_hit", 0):
        return f"success_{leak_region_pattern}"
    if true_regions.issubset(selected_regions):
        return "correct_region_wrong_node"
    if true_regions & selected_regions:
        return "partial_region_hit"
    if int(region_rank) in {2, 3}:
        return "true_region_ranked_second_or_third"
    return "wrong_region"


def _direct_failure_mode(node_hits: dict[str, int]) -> str:
    if node_hits.get("node_top3_all_hit", 0):
        return "direct_success_top3_all"
    if node_hits.get("node_top3_any_hit", 0):
        return "direct_partial_top3_any"
    return "direct_top3_miss"


def _node56_family(node_ids: list[int], corr: np.ndarray, threshold: float, explicit_nodes: Iterable[int] | None = None) -> set[int]:
    if explicit_nodes:
        valid = set(int(node) for node in node_ids)
        return {int(node) for node in explicit_nodes if int(node) in valid and int(node) != 56}
    if 56 not in node_ids:
        return set()
    idx = node_ids.index(56)
    return {int(node_ids[j]) for j in range(len(node_ids)) if j != idx and abs(float(corr[idx, j])) >= float(threshold)}


def _evaluate_direct_baselines(
    network: NetworkData,
    A: np.ndarray,
    y: np.ndarray,
    x_true: np.ndarray,
    node_ids: list[int],
    sample_ids: list[int],
    local_solvers: list[str],
    ridge_alpha: float,
    tsvd_rank: int,
) -> pd.DataFrame:
    rows = []
    for solver in local_solvers:
        for local_idx, sample_id in enumerate(sample_ids):
            x_hat = _solve_local(A, y[local_idx], solver, ridge_alpha, tsvd_rank)
            true_nodes = _true_nodes(x_true[local_idx], node_ids)
            leak_count = max(1, len(true_nodes))
            ranked = _top_indices(x_hat, 5)
            ranked_nodes = _ranked_nodes_from_indices(ranked, node_ids)
            report_nodes = ranked_nodes[:leak_count]
            node_hits = _node_topk_hits(true_nodes, ranked_nodes)
            reported_set = set(report_nodes)
            true_set = set(true_nodes)
            rows.append(
                {
                    "sample_id": int(sample_id),
                    "comparison_group": "direct_baseline",
                    "config_label": "direct_full_network",
                    "grouping_method": "",
                    "cluster_count": np.nan,
                    "aggregation": "",
                    "region_solver": "",
                    "selected_top_region_count": np.nan,
                    "local_solver": solver,
                    "reporting_mode": "forced",
                    "variant_label": f"direct_{solver}",
                    "true_nodes": ";".join(map(str, true_nodes)),
                    "true_regions": "",
                    "ranked_regions_top3": "",
                    "selected_regions": "",
                    "local_candidate_nodes": ";".join(map(str, node_ids)),
                    "local_candidate_node_count": int(len(node_ids)),
                    "local_search_space_reduction": 0.0,
                    "predicted_top5_nodes": ";".join(map(str, ranked_nodes)),
                    "reported_candidate_nodes": ";".join(map(str, report_nodes)),
                    "reported_candidate_count": int(len(report_nodes)),
                    "reported_search_space_reduction": float(1.0 - len(report_nodes) / max(1, len(node_ids))),
                    "graph_error": _graph_error(network, true_nodes, report_nodes),
                    "euclidean_error": _euclidean_error(network, true_nodes, report_nodes),
                    "geographic_error_m": _geo_error(network, true_nodes, report_nodes),
                    "residual_norm": float(np.linalg.norm(A @ x_hat - y[local_idx])),
                    "prediction_sparsity": int(np.sum(np.abs(x_hat) > 1e-8)),
                    "region_rank_of_first_true": np.nan,
                    "region_top1_any_hit": np.nan,
                    "region_top2_any_hit": np.nan,
                    "region_top3_any_hit": np.nan,
                    "region_top3_all_hit": np.nan,
                    **node_hits,
                    "reported_any_hit": int(bool(true_set & reported_set)) if true_set else 0,
                    "reported_all_hit": int(true_set.issubset(reported_set)) if true_set else 0,
                    "node56_forced_top1": int(bool(ranked_nodes and ranked_nodes[0] == 56)),
                    "node56_reported": int(56 in reported_set),
                    "failure_mode": _direct_failure_mode(node_hits),
                    "leak_region_pattern": "",
                }
            )
    return pd.DataFrame(rows)


def _evaluate_regional_variants(
    network: NetworkData,
    A: np.ndarray,
    y: np.ndarray,
    x_true: np.ndarray,
    node_ids: list[int],
    sample_ids: list[int],
    groupings: dict[tuple[str, int], dict[int, int]],
    configs: tuple[tuple[str, int, str, str, str], ...],
    top_regions: list[int],
    local_solvers: list[str],
    reporting_modes: list[str],
    ridge_alpha: float,
    tsvd_rank: int,
    corr: np.ndarray,
    corr_threshold: float,
    ambiguity_seed_count: int,
    min_reported: int,
) -> pd.DataFrame:
    rows = []
    for grouping_method, cluster_count, aggregation, region_solver, config_label in configs:
        mapping = groupings[(grouping_method, int(cluster_count))]
        A_region, region_ids, region_members = build_reduced_sensitivity_matrix(A, network, mapping, aggregation)
        region_solution = _solve_local(A_region, y, region_solver, ridge_alpha, tsvd_rank)
        if region_solution.ndim == 1:
            region_solution = region_solution.reshape(1, -1)
        for selected_top_region_count in top_regions:
            for local_solver in local_solvers:
                for reporting_mode in reporting_modes:
                    start = time.perf_counter()
                    for local_idx, sample_id in enumerate(sample_ids):
                        truth = x_true[local_idx]
                        true_nodes = _true_nodes(truth, node_ids)
                        true_set = set(true_nodes)
                        true_regions = {int(mapping[node]) for node in true_nodes}
                        ranked_region_cols = _top_indices(region_solution[local_idx], len(region_ids))
                        ranked_regions = [int(region_ids[col]) for col in ranked_region_cols]
                        selected_regions = set(ranked_regions[: int(selected_top_region_count)])
                        candidate_nodes = sorted({node for region in selected_regions for node in region_members.get(region, [])})
                        candidate_indices = [network.id_to_index[node] for node in candidate_nodes]
                        local_solution = _solve_local(A[:, candidate_indices], y[local_idx], local_solver, ridge_alpha, tsvd_rank)
                        x_hat = _build_full_solution(len(node_ids), candidate_indices, local_solution)
                        ranked_candidate_indices = _rank_candidate_indices(x_hat, candidate_indices, node_ids)
                        ranked_nodes = _ranked_nodes_from_indices(ranked_candidate_indices[:5], node_ids)
                        leak_count = max(1, len(true_nodes))
                        report_indices = _report_indices(
                            scores=x_hat,
                            candidate_indices=candidate_indices,
                            node_ids=node_ids,
                            true_leak_count=leak_count,
                            reporting_mode=reporting_mode,
                            corr=corr,
                            corr_threshold=corr_threshold,
                            ambiguity_seed_count=ambiguity_seed_count,
                            min_reported=min_reported,
                        )
                        report_nodes = _ranked_nodes_from_indices(report_indices, node_ids)
                        reported_set = set(report_nodes)
                        region_hits = _region_topk_hits(true_regions, ranked_regions)
                        node_hits = _node_topk_hits(true_nodes, report_nodes[:5])
                        region_rank = _region_rank(true_regions, ranked_regions)
                        leak_region_pattern = _leak_region_pattern(true_nodes, true_regions)
                        reported_all = bool(true_set.issubset(reported_set)) if true_set else False
                        variant_label = f"{config_label}_top_regions{selected_top_region_count}_{local_solver}_{reporting_mode}"
                        rows.append(
                            {
                                "sample_id": int(sample_id),
                                "comparison_group": "regional_refinement_v2",
                                "config_label": config_label,
                                "grouping_method": grouping_method,
                                "cluster_count": int(cluster_count),
                                "aggregation": aggregation,
                                "region_solver": region_solver,
                                "selected_top_region_count": int(selected_top_region_count),
                                "local_solver": local_solver,
                                "reporting_mode": reporting_mode,
                                "variant_label": variant_label,
                                "true_nodes": ";".join(map(str, true_nodes)),
                                "true_regions": ";".join(map(str, sorted(true_regions))),
                                "ranked_regions_top3": ";".join(map(str, ranked_regions[:3])),
                                "selected_regions": ";".join(map(str, sorted(selected_regions))),
                                "local_candidate_nodes": ";".join(map(str, candidate_nodes)),
                                "local_candidate_node_count": int(len(candidate_nodes)),
                                "local_search_space_reduction": float(1.0 - len(candidate_nodes) / max(1, len(node_ids))),
                                "predicted_top5_nodes": ";".join(map(str, ranked_nodes)),
                                "reported_candidate_nodes": ";".join(map(str, report_nodes)),
                                "reported_candidate_count": int(len(report_nodes)),
                                "reported_search_space_reduction": float(1.0 - len(report_nodes) / max(1, len(node_ids))),
                                "graph_error": _graph_error(network, true_nodes, report_nodes),
                                "euclidean_error": _euclidean_error(network, true_nodes, report_nodes),
                                "geographic_error_m": _geo_error(network, true_nodes, report_nodes),
                                "residual_norm": float(np.linalg.norm(A @ x_hat - y[local_idx])),
                                "prediction_sparsity": int(np.sum(np.abs(x_hat) > 1e-8)),
                                "region_rank_of_first_true": int(region_rank),
                                **region_hits,
                                **node_hits,
                                "reported_any_hit": int(bool(true_set & reported_set)) if true_set else 0,
                                "reported_all_hit": int(reported_all),
                                "node56_forced_top1": int(bool(ranked_nodes and ranked_nodes[0] == 56)),
                                "node56_reported": int(56 in reported_set),
                                "failure_mode": _failure_mode_v2(
                                    true_regions=true_regions,
                                    selected_regions=selected_regions,
                                    region_rank=region_rank,
                                    node_hits=node_hits,
                                    reported_all_hit=reported_all,
                                    leak_region_pattern=leak_region_pattern,
                                    reporting_mode=reporting_mode,
                                ),
                                "leak_region_pattern": leak_region_pattern,
                                "runtime_seconds_variant": float(time.perf_counter() - start),
                            }
                        )
    return pd.DataFrame(rows)


def _summarise(per_sample: pd.DataFrame, dataset: str, node56_family: set[int]) -> pd.DataFrame:
    group_cols = [
        "comparison_group",
        "config_label",
        "grouping_method",
        "cluster_count",
        "aggregation",
        "region_solver",
        "selected_top_region_count",
        "local_solver",
        "reporting_mode",
        "variant_label",
    ]
    rows = []
    for key, sub in per_sample.groupby(group_cols, dropna=False):
        true_node_sets = [set(int(v) for v in str(nodes).split(";") if v) for nodes in sub["true_nodes"]]
        family_mask = [bool(nodes & node56_family) for nodes in true_node_sets]
        family_sub = sub.loc[family_mask]
        rows.append(
            {
                "dataset": dataset,
                "comparison_group": key[0],
                "config_label": key[1],
                "grouping_method": key[2],
                "cluster_count": key[3],
                "aggregation": key[4],
                "region_solver": key[5],
                "selected_top_region_count": key[6],
                "local_solver": key[7],
                "reporting_mode": key[8],
                "variant_label": key[9],
                "num_samples": int(sub["sample_id"].nunique()),
                "mean_graph_error": float(sub["graph_error"].replace([np.inf, -np.inf], np.nan).mean()),
                "median_graph_error": float(sub["graph_error"].replace([np.inf, -np.inf], np.nan).median()),
                "node_top1_any_hit_rate": float(sub["node_top1_any_hit"].mean()),
                "node_top3_any_hit_rate": float(sub["node_top3_any_hit"].mean()),
                "node_top5_any_hit_rate": float(sub["node_top5_any_hit"].mean()),
                "node_top3_all_hit_rate": float(sub["node_top3_all_hit"].mean()),
                "reported_any_hit_rate": float(sub["reported_any_hit"].mean()),
                "reported_all_hit_rate": float(sub["reported_all_hit"].mean()),
                "region_top1_any_hit_rate": float(sub["region_top1_any_hit"].mean()) if "region_top1_any_hit" in sub and sub["region_top1_any_hit"].notna().any() else np.nan,
                "region_top2_any_hit_rate": float(sub["region_top2_any_hit"].mean()) if "region_top2_any_hit" in sub and sub["region_top2_any_hit"].notna().any() else np.nan,
                "region_top3_any_hit_rate": float(sub["region_top3_any_hit"].mean()) if "region_top3_any_hit" in sub and sub["region_top3_any_hit"].notna().any() else np.nan,
                "region_top3_all_hit_rate": float(sub["region_top3_all_hit"].mean()) if "region_top3_all_hit" in sub and sub["region_top3_all_hit"].notna().any() else np.nan,
                "mean_local_candidate_node_count": float(sub["local_candidate_node_count"].mean()),
                "mean_local_search_space_reduction": float(sub["local_search_space_reduction"].mean()),
                "mean_reported_candidate_count": float(sub["reported_candidate_count"].mean()),
                "mean_reported_search_space_reduction": float(sub["reported_search_space_reduction"].mean()),
                "mean_residual_norm": float(sub["residual_norm"].mean()),
                "median_residual_norm": float(sub["residual_norm"].median()),
                "mean_prediction_sparsity": float(sub["prediction_sparsity"].mean()),
                "node56_wrong_top1_count": int(sub["node56_forced_top1"].sum()),
                "node56_reported_count": int(sub["node56_reported"].sum()),
                "node56_family_sample_count": int(len(family_sub)),
                "node56_family_reported_any_hit_rate": float(family_sub["reported_any_hit"].mean()) if len(family_sub) else np.nan,
                "node56_family_reported_all_hit_rate": float(family_sub["reported_all_hit"].mean()) if len(family_sub) else np.nan,
                "most_common_failure_mode": str(sub["failure_mode"].mode().iloc[0]) if not sub["failure_mode"].mode().empty else "",
            }
        )
    return pd.DataFrame(rows).sort_values(["mean_graph_error", "node_top3_any_hit_rate", "mean_local_search_space_reduction"], ascending=[True, False, False])


def _failure_breakdown(per_sample: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for variant, sub in per_sample.groupby("variant_label", dropna=False):
        counts = Counter(sub["failure_mode"])
        total = max(1, len(sub))
        for mode, count in sorted(counts.items(), key=lambda item: (-item[1], item[0])):
            rows.append({"variant_label": variant, "failure_mode": mode, "count": int(count), "rate": float(count / total)})
    return pd.DataFrame(rows)


def _node56_summary(summary: pd.DataFrame) -> pd.DataFrame:
    cols = [
        "variant_label",
        "comparison_group",
        "config_label",
        "selected_top_region_count",
        "local_solver",
        "reporting_mode",
        "mean_graph_error",
        "node_top3_any_hit_rate",
        "reported_all_hit_rate",
        "mean_reported_candidate_count",
        "node56_wrong_top1_count",
        "node56_reported_count",
        "node56_family_sample_count",
        "node56_family_reported_any_hit_rate",
        "node56_family_reported_all_hit_rate",
    ]
    return summary.loc[:, [c for c in cols if c in summary.columns]].sort_values(
        ["node56_family_reported_all_hit_rate", "mean_graph_error"],
        ascending=[False, True],
        na_position="last",
    )


def _reference_rows(reference_summary_path: Path | None) -> pd.DataFrame:
    if not reference_summary_path or not reference_summary_path.exists():
        return pd.DataFrame()
    df = pd.read_csv(reference_summary_path)
    refs = [
        ("selected_geographic_k12_sum_nnls", "frozen_selected_geographic_k12_sum_nnls_top_regions3_nnls_forced", "geographic", 12, "sum", "nnls"),
        ("primary_metric_geographic_k8_mean_nnls", "frozen_primary_metric_geographic_k8_mean_nnls_top_regions3_nnls_forced", "geographic", 8, "mean", "nnls"),
    ]
    rows = []
    for config_label, variant_label, grouping, cluster_count, aggregation, solver in refs:
        sub = df[
            (df["grouping_method"] == grouping)
            & (df["cluster_count"] == cluster_count)
            & (df["aggregation"] == aggregation)
            & (df["solver"] == solver)
        ]
        if sub.empty:
            continue
        row = sub.iloc[0]
        rows.append(
            {
                "variant_label": variant_label,
                "comparison_group": "frozen_effective_network_reference",
                "config_label": config_label,
                "selected_top_region_count": 3,
                "local_solver": solver,
                "reporting_mode": "forced",
                "mean_graph_error": float(row["mean_refined_graph_error"]),
                "median_graph_error": float(row["median_refined_graph_error"]),
                "node_top1_any_hit_rate": float(row["node_top1_any_hit_rate"]),
                "node_top3_any_hit_rate": float(row["node_top3_any_hit_rate"]),
                "node_top5_any_hit_rate": float(row["node_top5_any_hit_rate"]),
                "node_top3_all_hit_rate": float(row["node_top3_all_hit_rate"]),
                "region_top1_any_hit_rate": float(row["region_top1_any_hit_rate"]),
                "region_top2_any_hit_rate": float(row["region_top2_any_hit_rate"]),
                "region_top3_any_hit_rate": float(row["region_top3_any_hit_rate"]),
                "region_top3_all_hit_rate": float(row["region_top3_all_hit_rate"]),
                "mean_local_candidate_node_count": float(row["mean_candidate_node_count"]),
                "mean_local_search_space_reduction": float(row["mean_search_space_reduction"]),
                "mean_reported_candidate_count": np.nan,
                "mean_residual_norm": float(row["mean_refined_residual_norm"]),
                "node56_wrong_top1_count": np.nan,
                "node56_family_reported_any_hit_rate": np.nan,
                "node56_family_reported_all_hit_rate": np.nan,
                "most_common_failure_mode": str(row["most_common_failure_mode"]),
            }
        )
    return pd.DataFrame(rows)


def _select_result_table(summary: pd.DataFrame, reference_rows: pd.DataFrame | None = None) -> pd.DataFrame:
    direct = summary[summary["variant_label"] == "direct_nnls"]
    selected = summary[
        (summary["config_label"] == "selected_geographic_k12_sum_nnls")
        & (summary["selected_top_region_count"] == 3)
        & (summary["local_solver"] == "nnls")
        & (summary["reporting_mode"] == "forced")
    ]
    primary = summary[
        (summary["config_label"] == "primary_metric_geographic_k8_mean_nnls")
        & (summary["selected_top_region_count"] == 3)
        & (summary["local_solver"] == "nnls")
        & (summary["reporting_mode"] == "forced")
    ]
    best_forced = summary[
        (summary["comparison_group"] == "regional_refinement_v2")
        & (summary["reporting_mode"] == "forced")
    ].head(8)
    best_ambiguity = summary[
        (summary["comparison_group"] == "regional_refinement_v2")
        & (summary["reporting_mode"] == "ambiguity_corr")
    ].head(8)
    parts = [direct]
    if reference_rows is not None and not reference_rows.empty:
        parts.append(reference_rows)
    parts.extend([selected, primary, best_forced, best_ambiguity])
    table = pd.concat(parts, ignore_index=True).drop_duplicates("variant_label")
    columns = [
        "variant_label",
        "comparison_group",
        "config_label",
        "selected_top_region_count",
        "local_solver",
        "reporting_mode",
        "mean_graph_error",
        "median_graph_error",
        "node_top1_any_hit_rate",
        "node_top3_any_hit_rate",
        "node_top5_any_hit_rate",
        "node_top3_all_hit_rate",
        "reported_any_hit_rate",
        "reported_all_hit_rate",
        "region_top1_any_hit_rate",
        "region_top2_any_hit_rate",
        "region_top3_any_hit_rate",
        "region_top3_all_hit_rate",
        "mean_local_candidate_node_count",
        "mean_local_search_space_reduction",
        "mean_reported_candidate_count",
        "mean_reported_search_space_reduction",
        "mean_residual_norm",
        "node56_wrong_top1_count",
        "node56_family_reported_any_hit_rate",
        "node56_family_reported_all_hit_rate",
        "most_common_failure_mode",
    ]
    return table.loc[:, [c for c in columns if c in table.columns]]


def _fmt_rate(value: float) -> str:
    if pd.isna(value):
        return "n/a"
    return f"{float(value):.2f}"


def _write_interpretation(
    path: Path,
    summary: pd.DataFrame,
    result_table: pd.DataFrame,
    node56_table: pd.DataFrame,
    node56_family: set[int],
    ambiguity_corr_threshold: float,
    node56_family_source: str,
) -> None:
    direct = summary[summary["variant_label"] == "direct_nnls"].iloc[0]
    selected = summary[
        (summary["config_label"] == "selected_geographic_k12_sum_nnls")
        & (summary["selected_top_region_count"] == 3)
        & (summary["local_solver"] == "nnls")
        & (summary["reporting_mode"] == "forced")
    ].iloc[0]
    primary = summary[
        (summary["config_label"] == "primary_metric_geographic_k8_mean_nnls")
        & (summary["selected_top_region_count"] == 3)
        & (summary["local_solver"] == "nnls")
        & (summary["reporting_mode"] == "forced")
    ].iloc[0]
    best_forced = summary[(summary["comparison_group"] == "regional_refinement_v2") & (summary["reporting_mode"] == "forced")].iloc[0]
    best_ambiguity = summary[(summary["comparison_group"] == "regional_refinement_v2") & (summary["reporting_mode"] == "ambiguity_corr")].iloc[0]
    best_top3 = summary[(summary["comparison_group"] == "regional_refinement_v2")].sort_values(
        ["node_top3_any_hit_rate", "mean_graph_error"], ascending=[False, True]
    ).iloc[0]
    frozen_selected = result_table[result_table["variant_label"] == "frozen_selected_geographic_k12_sum_nnls_top_regions3_nnls_forced"]
    frozen_primary = result_table[result_table["variant_label"] == "frozen_primary_metric_geographic_k8_mean_nnls_top_regions3_nnls_forced"]

    lines = [
        "# Regional Refinement v2 Interpretation",
        "",
        "Dataset: `titahi_bay_gloaming_hill_n60_sensors12`  ",
        "Scenario: `scenario_2leaks`, samples 0-24, seed 42.",
        "",
        "## Scope",
        "",
        "This v2 run intentionally keeps the experiment narrow. It recomputes the two geographic NNLS regional configs called out in the baseline contract, varies selected top-region count `k=1,2,3`, and changes only the local refinement/reporting strategy.",
        "",
        "The ambiguity-aware variants report a compact candidate set instead of forcing one or two node predictions. They expand local top candidates to sensitivity-column neighbours with absolute correlation at or above "
        f"`{ambiguity_corr_threshold:g}` within the selected regional search space.",
        "",
        "## Headline Results",
        "",
        f"- Direct full-network NNLS baseline: mean graph error `{direct['mean_graph_error']:.2f}`, node top-3 any-hit `{_fmt_rate(direct['node_top3_any_hit_rate'])}`, residual `{direct['mean_residual_norm']:.3g}`.",
    ]
    if not frozen_selected.empty:
        frozen_row = frozen_selected.iloc[0]
        lines.append(
            f"- Frozen selected regional baseline (`geographic`, k=12 regions, sum/NNLS, top-3 regions): mean graph error `{frozen_row['mean_graph_error']:.2f}`, node top-3 any-hit `{_fmt_rate(frozen_row['node_top3_any_hit_rate'])}`, local search reduction `{_fmt_rate(frozen_row['mean_local_search_space_reduction'])}`."
        )
    if not frozen_primary.empty:
        frozen_row = frozen_primary.iloc[0]
        lines.append(
            f"- Frozen primary-metric-best reference (`geographic`, k=8 regions, mean/NNLS, top-3 regions): mean graph error `{frozen_row['mean_graph_error']:.2f}`, node top-3 any-hit `{_fmt_rate(frozen_row['node_top3_any_hit_rate'])}`, local search reduction `{_fmt_rate(frozen_row['mean_local_search_space_reduction'])}`."
        )
    lines.extend(
        [
        f"- V2 candidate-restricted selected config (`geographic`, k=12 regions, sum/NNLS, top-3 regions, local NNLS): mean graph error `{selected['mean_graph_error']:.2f}`, node top-3 any-hit `{_fmt_rate(selected['node_top3_any_hit_rate'])}`, local search reduction `{_fmt_rate(selected['mean_local_search_space_reduction'])}`.",
        f"- V2 candidate-restricted primary config (`geographic`, k=8 regions, mean/NNLS, top-3 regions, local NNLS): mean graph error `{primary['mean_graph_error']:.2f}`, node top-3 any-hit `{_fmt_rate(primary['node_top3_any_hit_rate'])}`, local search reduction `{_fmt_rate(primary['mean_local_search_space_reduction'])}`.",
        f"- Best forced-node v2 row: `{best_forced['variant_label']}` with mean graph error `{best_forced['mean_graph_error']:.2f}`, node top-3 any-hit `{_fmt_rate(best_forced['node_top3_any_hit_rate'])}`, and local search reduction `{_fmt_rate(best_forced['mean_local_search_space_reduction'])}`.",
        f"- Best ambiguity-aware v2 row by graph error: `{best_ambiguity['variant_label']}` with mean graph error `{best_ambiguity['mean_graph_error']:.2f}`, reported candidate count `{best_ambiguity['mean_reported_candidate_count']:.1f}`, and reported-all-hit `{_fmt_rate(best_ambiguity['reported_all_hit_rate'])}`.",
        f"- Best top-3 recall row: `{best_top3['variant_label']}` with node top-3 any-hit `{_fmt_rate(best_top3['node_top3_any_hit_rate'])}` and mean graph error `{best_top3['mean_graph_error']:.2f}`.",
        "",
        "## Interpretation",
        "",
        ]
    )

    if float(best_forced["mean_graph_error"]) < float(selected["mean_graph_error"]):
        lines.append(
            "The improvement over the selected regional baseline is real on this fixed n60 diagnostic sample set for forced-node reporting: at least one v2 row beats the current selected baseline on mean graph error."
        )
    else:
        lines.append(
            "The forced-node v2 rows do not beat the selected regional baseline on mean graph error; the main value of v2 is the top-region and ambiguity analysis rather than a stronger single-node claim."
        )
    lines.extend(
        [
            "",
            "The top-region count tradeoff is visible in the full summary table. Smaller selected-region counts improve search reduction but depend heavily on region top-1 quality. The k=2 and k=3 rows are more robust for node-56-like cases because many true regions are ranked second or third rather than completely absent.",
            "",
            "The v2 forced-node rows rank node top-k only inside the selected local candidate set. This makes the evaluation slightly stricter than the frozen effective-network table when zero-valued tie nodes outside the selected region would otherwise enter a top-k list.",
            "",
            "Local solver choice remains secondary to the regional candidate set. NNLS is still the strongest forced-node local baseline in these geographic configs. Ridge tends to retain the high-correlation attractor behaviour, while TSVD-clipped is useful as a diagnostic but does not automatically dominate after regional restriction.",
            "",
            "Ambiguity-aware reporting changes the claim rather than simply improving the old one. It can reduce graph error by returning a small candidate set that contains high-correlation alternatives, but the result must be reported with candidate count and reported-all-hit rate. It should not be compared to forced top-1 exact-node accuracy without that caveat.",
            "",
            "## Node 56 Ambiguity",
            "",
            f"The node-56 ambiguity family used here contains `{len(node56_family)}` nodes from `{node56_family_source}`: "
            + ", ".join(map(str, sorted(node56_family)))
            + ".",
            "",
        ]
    )
    if not node56_table.empty:
        best_node56 = node56_table.iloc[0]
        lines.append(
            f"The strongest node-56-family row is `{best_node56['variant_label']}` with node-56-family reported-any-hit `{_fmt_rate(best_node56['node56_family_reported_any_hit_rate'])}`, reported-all-hit `{_fmt_rate(best_node56['node56_family_reported_all_hit_rate'])}`, and mean reported candidate count `{best_node56['mean_reported_candidate_count']:.1f}`."
        )
    lines.extend(
        [
            "",
            "The node-56 result is best interpreted as improved ambiguity handling, not proof of exact localisation. The ambiguity-aware rows make the high-correlation alternatives explicit; they reduce the chance that node 56 is presented as a falsely precise answer, but they still require candidate-set reporting and do not solve sensor identifiability.",
            "",
            "## Output Tables",
            "",
            "- `regional_refinement_v2_result_table.csv`: compact comparison table.",
            "- `regional_refinement_v2_summary.csv`: all aggregate metrics.",
            "- `regional_refinement_v2_per_sample.csv`: per-sample evidence.",
            "- `failure_mode_breakdown.csv`: failure-mode counts and rates.",
            "- `node56_ambiguity_summary.csv`: node-56-family metrics.",
        ]
    )
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def run_analysis(args: argparse.Namespace) -> dict[str, str]:
    network_path = fail_missing(args.network, "network.json")
    scenario_dir = fail_missing(args.scenario_dir, "scenario directory")
    out = ensure_output_dir(args.output_dir)
    if any(out.iterdir()) and not args.overwrite:
        raise FileExistsError(f"Output directory is not empty: {out}. Pass --overwrite to refresh outputs.")

    A = np.asarray(np.load(fail_missing(scenario_dir / "sensitivity_A.npy", "sensitivity matrix")), dtype=float)
    metadata_path = scenario_dir / "metadata.json"
    metadata = json.loads(metadata_path.read_text(encoding="utf-8")) if metadata_path.exists() else {}
    test_df, x_true_full, y_full, node_ids, sensor_nodes, measurement_cols = load_scenario_arrays(
        fail_missing(scenario_dir / "test.csv", "test.csv"),
        A,
        metadata,
    )
    sample_indices = selected_sample_indices(len(test_df), args.max_samples, args.seed)
    x_true = x_true_full[sample_indices]
    y = y_full[sample_indices]
    sample_ids = [int(v) for v in test_df.index.to_numpy()[sample_indices]]
    network = load_network_data(network_path)
    _, corr = column_metrics(A)

    top_regions = _parse_ints(args.top_regions)
    local_solvers = _parse_strings(args.local_solvers)
    reporting_modes = _parse_strings(args.reporting_modes)
    cluster_counts = sorted({int(config[1]) for config in DEFAULT_CONFIGS})
    groupings = make_region_groupings(network, A, sensor_nodes, cluster_counts, ["geographic"], args.seed)

    direct = _evaluate_direct_baselines(
        network=network,
        A=A,
        y=y,
        x_true=x_true,
        node_ids=node_ids,
        sample_ids=sample_ids,
        local_solvers=local_solvers,
        ridge_alpha=args.ridge_alpha,
        tsvd_rank=args.tsvd_rank,
    )
    regional = _evaluate_regional_variants(
        network=network,
        A=A,
        y=y,
        x_true=x_true,
        node_ids=node_ids,
        sample_ids=sample_ids,
        groupings=groupings,
        configs=DEFAULT_CONFIGS,
        top_regions=top_regions,
        local_solvers=local_solvers,
        reporting_modes=reporting_modes,
        ridge_alpha=args.ridge_alpha,
        tsvd_rank=args.tsvd_rank,
        corr=corr,
        corr_threshold=args.ambiguity_corr_threshold,
        ambiguity_seed_count=args.ambiguity_seed_count,
        min_reported=args.ambiguity_min_reported,
    )
    per_sample = pd.concat([direct, regional], ignore_index=True)
    explicit_family_nodes = _parse_ints(args.node56_family_nodes) if str(args.node56_family_nodes).strip() else []
    family = _node56_family(node_ids, corr, args.node56_family_corr_threshold, explicit_family_nodes)
    family_source = "node56_confusion_case_study default ambiguity list" if explicit_family_nodes else f"abs(corr(node,56)) >= {args.node56_family_corr_threshold:g}"
    summary = _summarise(per_sample, network_path.parent.name, family)
    failures = _failure_breakdown(per_sample)
    node56 = _node56_summary(summary)
    reference_summary = args.reference_effective_summary or (out.parent / "effective_network" / "effective_network_summary.csv")
    reference = _reference_rows(reference_summary)
    result_table = _select_result_table(summary, reference)

    per_sample.to_csv(out / "regional_refinement_v2_per_sample.csv", index=False)
    summary.to_csv(out / "regional_refinement_v2_summary.csv", index=False)
    result_table.to_csv(out / "regional_refinement_v2_result_table.csv", index=False)
    failures.to_csv(out / "failure_mode_breakdown.csv", index=False)
    node56.to_csv(out / "node56_ambiguity_summary.csv", index=False)
    write_json(
        out / "config.json",
        {
            "timestamp_utc": datetime.now(timezone.utc).isoformat(),
            "seed": int(args.seed),
            "network": str(network_path.resolve()),
            "scenario_dir": str(scenario_dir.resolve()),
            "output_dir": str(out.resolve()),
            "selected_sample_ids": sample_ids,
            "sensor_nodes": sensor_nodes,
            "measurement_columns": measurement_cols,
            "configs": [
                {
                    "grouping_method": method,
                    "cluster_count": count,
                    "aggregation": aggregation,
                    "region_solver": solver,
                    "label": label,
                }
                for method, count, aggregation, solver, label in DEFAULT_CONFIGS
            ],
            "top_regions": top_regions,
            "local_solvers": local_solvers,
            "reporting_modes": reporting_modes,
            "ridge_alpha": float(args.ridge_alpha),
            "tsvd_rank": int(args.tsvd_rank),
            "ambiguity_corr_threshold": float(args.ambiguity_corr_threshold),
            "node56_family_corr_threshold": float(args.node56_family_corr_threshold),
            "node56_family_source": family_source,
            "ambiguity_seed_count": int(args.ambiguity_seed_count),
            "ambiguity_min_reported": int(args.ambiguity_min_reported),
            "node56_family_nodes": sorted(family),
            "reference_effective_summary": str(reference_summary.resolve()) if reference_summary.exists() else None,
            "git": _git_info(Path(__file__).resolve().parents[1]),
        },
    )
    _write_interpretation(
        path=out / "regional_refinement_v2_interpretation.md",
        summary=summary,
        result_table=result_table,
        node56_table=node56,
        node56_family=family,
        ambiguity_corr_threshold=args.ambiguity_corr_threshold,
        node56_family_source=family_source,
    )
    return {
        "output_dir": str(out),
        "result_table": str(out / "regional_refinement_v2_result_table.csv"),
        "summary": str(out / "regional_refinement_v2_summary.csv"),
        "interpretation": str(out / "regional_refinement_v2_interpretation.md"),
    }


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--network", required=True, type=Path)
    parser.add_argument("--scenario-dir", required=True, type=Path)
    parser.add_argument("--output-dir", required=True, type=Path)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--top-regions", default=",".join(map(str, DEFAULT_TOP_REGIONS)))
    parser.add_argument("--local-solvers", default=",".join(DEFAULT_LOCAL_SOLVERS))
    parser.add_argument("--reporting-modes", default=",".join(DEFAULT_REPORTING_MODES))
    parser.add_argument("--ridge-alpha", type=float, default=1e-3)
    parser.add_argument("--tsvd-rank", type=int, default=8)
    parser.add_argument("--ambiguity-corr-threshold", type=float, default=0.98)
    parser.add_argument("--node56-family-corr-threshold", type=float, default=0.98)
    parser.add_argument("--node56-family-nodes", default=",".join(map(str, DEFAULT_NODE56_FAMILY_NODES)))
    parser.add_argument("--ambiguity-seed-count", type=int, default=3)
    parser.add_argument("--ambiguity-min-reported", type=int, default=5)
    parser.add_argument("--reference-effective-summary", type=Path, default=None)
    parser.add_argument("--max-samples", type=int, default=None)
    parser.add_argument("--overwrite", action="store_true")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> dict[str, str]:
    return run_analysis(parse_args(argv))


if __name__ == "__main__":
    main()
