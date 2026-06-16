"""OLS instability and identifiability analysis for inverse diagnostics.

This module consumes an existing scenario directory containing `sensitivity_A.npy`
and test/train CSV files. It does not regenerate hydraulics or replace the
existing research pipeline.
"""

from __future__ import annotations

import argparse
import json
import os
import subprocess
from datetime import datetime, timezone
from pathlib import Path
from typing import Iterable

os.environ.setdefault("MPLCONFIGDIR", "/tmp/p4p-matplotlib-cache")

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from .common import NetworkData, euclidean_distance, graph_distance, haversine_m, load_network_data
from .diagnostics import entropy_effective_rank
from .research_analysis import (
    column_metrics,
    ensure_output_dir,
    fail_missing,
    load_scenario_arrays,
    parse_int_list,
    solve_lasso,
    solve_pinv,
    solve_ridge,
    solve_truncated_svd,
    top_correlated_pairs,
    write_json,
)


DEFAULT_DATASETS = (
    "titahi_bay_gloaming_hill_n45_sensors8",
    "titahi_bay_gloaming_hill_n45_sensors12",
    "titahi_bay_gloaming_hill_n60_sensors12",
)

DEFAULT_MODELS = ("ols_pinv_raw", "ols_pinv_clipped", "tsvd", "ridge", "lasso")
NUMERICAL_RANK_TOLS = (1e-12, 1e-10, 1e-8, 1e-6, 1e-4, 1e-2)
TOP_KS = (1, 3, 5)


def _git_info(root: Path) -> dict[str, str | None]:
    """Return git branch and commit if available."""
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


def _jsonable(value):
    if isinstance(value, dict):
        return {str(k): _jsonable(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [_jsonable(v) for v in value]
    if isinstance(value, np.ndarray):
        return value.tolist()
    if isinstance(value, (np.integer,)):
        return int(value)
    if isinstance(value, (np.floating,)):
        return float(value)
    if isinstance(value, (np.bool_,)):
        return bool(value)
    return value


def cumulative_singular_energy(singular_values: np.ndarray) -> np.ndarray:
    """Cumulative energy fraction carried by singular values."""
    s = np.asarray(singular_values, dtype=float)
    return np.cumsum(s**2) / (np.sum(s**2) + 1e-30)


def matrix_diagnostic_tables(A: np.ndarray, node_ids: list[int]) -> tuple[pd.DataFrame, pd.DataFrame, dict]:
    """Compute matrix diagnostics and node-pair similarity tables."""
    singular_values = np.linalg.svd(A, compute_uv=False)
    rank = int(np.linalg.matrix_rank(A))
    nullity = int(A.shape[1] - rank)
    cond = float(singular_values[0] / singular_values[-1]) if singular_values.size and singular_values[-1] > 1e-15 else float("inf")
    energy = cumulative_singular_energy(singular_values)
    numerical_ranks = {
        f"rank_tol_{tol:g}": int(np.sum(singular_values > tol * singular_values[0])) if singular_values.size else 0
        for tol in NUMERICAL_RANK_TOLS
    }
    norms, corr = column_metrics(A)

    singular_df = pd.DataFrame(
        {
            "index": np.arange(1, len(singular_values) + 1, dtype=int),
            "singular_value": singular_values,
            "relative_singular_value": singular_values / (singular_values[0] + 1e-30) if singular_values.size else [],
            "cumulative_energy": energy,
        }
    )
    correlated_df = pd.DataFrame(top_correlated_pairs(corr, node_ids, n=min(250, max(1, A.shape[1] * (A.shape[1] - 1) // 2))))
    if not correlated_df.empty:
        correlated_df["graph_distance_hops"] = np.nan
        correlated_df["euclidean_distance"] = np.nan

    max_corr = np.max(np.where(np.eye(corr.shape[0], dtype=bool), 0.0, np.abs(corr)), axis=1)
    mean_corr = (np.sum(np.abs(corr), axis=1) - 1.0) / max(corr.shape[0] - 1, 1)
    node_observability = pd.DataFrame(
        {
            "node_id": node_ids,
            "column_norm": norms,
            "max_abs_column_correlation": max_corr,
            "mean_abs_column_correlation": mean_corr,
        }
    )

    summary = {
        "num_measurements": int(A.shape[0]),
        "num_unknowns": int(A.shape[1]),
        "shape": [int(A.shape[0]), int(A.shape[1])],
        "rank": rank,
        "nullity": nullity,
        "condition_number": cond,
        "effective_rank_entropy": float(entropy_effective_rank(singular_values)),
        "numerical_ranks": numerical_ranks,
        "singular_value_max": float(singular_values[0]) if singular_values.size else 0.0,
        "singular_value_min": float(singular_values[-1]) if singular_values.size else 0.0,
        "energy_rank_90": int(np.searchsorted(energy, 0.90) + 1) if energy.size else 0,
        "energy_rank_95": int(np.searchsorted(energy, 0.95) + 1) if energy.size else 0,
        "energy_rank_99": int(np.searchsorted(energy, 0.99) + 1) if energy.size else 0,
        "column_norm_min": float(np.min(norms)) if norms.size else 0.0,
        "column_norm_median": float(np.median(norms)) if norms.size else 0.0,
        "column_norm_max": float(np.max(norms)) if norms.size else 0.0,
        "max_abs_column_correlation": float(np.max(max_corr)) if max_corr.size else 0.0,
        "mean_abs_column_correlation": float(np.mean(np.abs(corr[np.triu_indices_from(corr, k=1)]))) if corr.shape[0] > 1 else 0.0,
        "node_observability": node_observability.sort_values("column_norm").to_dict(orient="records"),
    }
    return singular_df, correlated_df, summary


def add_pair_distances(pair_df: pd.DataFrame, network: NetworkData) -> pd.DataFrame:
    """Add network and coordinate distances to correlated node pairs."""
    if pair_df.empty:
        return pair_df
    out = pair_df.copy()
    out["graph_distance_hops"] = [graph_distance(network, int(a), int(b)) for a, b in zip(out["node_i"], out["node_j"])]
    out["euclidean_distance"] = [euclidean_distance(network, int(a), int(b)) for a, b in zip(out["node_i"], out["node_j"])]
    return out


def selected_sample_indices(n_samples: int, max_samples: int | None, seed: int) -> np.ndarray:
    """Deterministically select scenario rows for optional smoke or fast runs."""
    indices = np.arange(n_samples)
    if max_samples is None or max_samples >= n_samples:
        return indices
    rng = np.random.default_rng(seed)
    return np.sort(rng.choice(indices, size=max(1, int(max_samples)), replace=False))


def build_predictions(
    A: np.ndarray,
    y: np.ndarray,
    models: Iterable[str],
    tsvd_ranks: Iterable[int],
    ridge_alpha: float,
    lasso_alpha: float,
) -> dict[str, np.ndarray]:
    """Compute all requested inverse estimates."""
    requested = {m.strip().lower() for m in models if m.strip()}
    if "all" in requested:
        requested = set(DEFAULT_MODELS)
    predictions: dict[str, np.ndarray] = {}

    raw_needed = bool({"ols", "ols_pinv_raw", "ols_pinv_clipped"} & requested)
    if raw_needed:
        raw = solve_pinv(A, y)
        if "ols" in requested or "ols_pinv_raw" in requested:
            predictions["ols_pinv_raw"] = raw
        if "ols" in requested or "ols_pinv_clipped" in requested:
            predictions["ols_pinv_clipped"] = np.clip(raw, 0.0, None)

    if "tsvd" in requested or "truncated_svd" in requested:
        for rank in tsvd_ranks:
            rank = max(1, min(int(rank), min(A.shape)))
            x = solve_truncated_svd(A, y, rank)
            predictions[f"tsvd_k{rank}_raw"] = x
            predictions[f"tsvd_k{rank}_clipped"] = np.clip(x, 0.0, None)

    if "ridge" in requested:
        predictions[f"ridge_alpha_{ridge_alpha:g}"] = solve_ridge(A, y, ridge_alpha, non_negative=True)
    if "lasso" in requested:
        predictions[f"lasso_alpha_{lasso_alpha:g}"] = solve_lasso(A, y, lasso_alpha, non_negative=True)
    return predictions


def _top_nodes(pred: np.ndarray, node_ids: list[int], k: int) -> list[int]:
    ranked = np.argsort(-np.abs(pred))[: max(1, int(k))]
    return [int(node_ids[i]) for i in ranked]


def _true_nodes(truth: np.ndarray, node_ids: list[int], threshold: float) -> list[int]:
    return [int(node_ids[i]) for i in np.where(truth > threshold)[0]]


def _mean_nearest_distance(
    true_nodes: list[int],
    pred_nodes: list[int],
    distance_fn,
) -> float:
    if not true_nodes or not pred_nodes:
        return float("nan")
    distances = []
    for true_node in true_nodes:
        values = [distance_fn(true_node, pred_node) for pred_node in pred_nodes]
        finite = [v for v in values if np.isfinite(v)]
        distances.append(min(finite) if finite else float("inf"))
    return float(np.mean(distances))


def per_sample_metrics(
    network: NetworkData,
    A: np.ndarray,
    x_true: np.ndarray,
    y: np.ndarray,
    predictions: dict[str, np.ndarray],
    node_ids: list[int],
    sample_ids: Iterable[int],
    threshold: float = 1e-8,
) -> pd.DataFrame:
    """Build the requested per-method, per-sample evidence table."""
    rows = []
    for method, x_pred in predictions.items():
        y_pred = x_pred @ A.T
        for row_idx, sample_id in enumerate(sample_ids):
            truth = x_true[row_idx]
            pred = x_pred[row_idx]
            true_nodes = _true_nodes(truth, node_ids, threshold)
            leak_count = max(1, len(true_nodes))
            pred_top1 = _top_nodes(pred, node_ids, 1)
            pred_topm = _top_nodes(pred, node_ids, leak_count)
            pred_top5 = _top_nodes(pred, node_ids, 5)
            pred_positive = {int(node_ids[i]) for i in np.where(np.abs(pred) > threshold)[0]}
            true_set = set(true_nodes)
            support_overlap = len(true_set & set(pred_topm))
            residual = y_pred[row_idx] - y[row_idx]
            graph_err = _mean_nearest_distance(true_nodes, pred_topm, lambda a, b: graph_distance(network, a, b))
            euclid_err = _mean_nearest_distance(true_nodes, pred_topm, lambda a, b: euclidean_distance(network, a, b))
            haversine_err = _mean_nearest_distance(true_nodes, pred_topm, lambda a, b: haversine_m(network, a, b))
            row = {
                "sample_id": int(sample_id),
                "method": method,
                "true_leak_nodes": ";".join(map(str, true_nodes)),
                "true_leak_count": int(len(true_nodes)),
                "predicted_top1_nodes": ";".join(map(str, pred_top1)),
                "predicted_top3_nodes": ";".join(map(str, _top_nodes(pred, node_ids, 3))),
                "predicted_top5_nodes": ";".join(map(str, pred_top5)),
                "predicted_top_leak_count_nodes": ";".join(map(str, pred_topm)),
                "graph_localisation_error": graph_err,
                "euclidean_localisation_error": euclid_err,
                "geographic_localisation_error_m": haversine_err,
                "top1_graph_error": _mean_nearest_distance(true_nodes, pred_top1, lambda a, b: graph_distance(network, a, b)),
                "leak_magnitude_l2_error": float(np.linalg.norm(pred - truth)),
                "sensor_residual_norm": float(np.linalg.norm(residual)),
                "sensor_residual_rmse": float(np.sqrt(np.mean(residual**2))),
                "prediction_sparsity": int(np.sum(np.abs(pred) > threshold)),
                "prediction_l1_norm": float(np.sum(np.abs(pred))),
                "prediction_l2_norm": float(np.linalg.norm(pred)),
                "support_overlap_top_leak_count": int(support_overlap),
                "support_overlap_positive": int(len(true_set & pred_positive)),
            }
            for k in TOP_KS:
                pred_topk = set(_top_nodes(pred, node_ids, k))
                row[f"top{k}_any_hit"] = int(bool(true_set & pred_topk)) if true_set else 0
                row[f"top{k}_all_hit"] = int(true_set.issubset(pred_topk)) if true_set else 0
            rows.append(row)
    return pd.DataFrame(rows)


def summary_from_metrics(metrics: pd.DataFrame, matrix_summary: dict, dataset_name: str) -> pd.DataFrame:
    """Aggregate sample metrics by method and attach matrix diagnostics."""
    grouped = []
    for method, sub in metrics.groupby("method", sort=True):
        grouped.append(
            {
                "dataset": dataset_name,
                "method": method,
                "num_samples": int(sub["sample_id"].nunique()),
                "median_sensor_residual_norm": float(sub["sensor_residual_norm"].median()),
                "mean_sensor_residual_norm": float(sub["sensor_residual_norm"].mean()),
                "median_graph_localisation_error": float(sub["graph_localisation_error"].median()),
                "mean_graph_localisation_error": float(sub["graph_localisation_error"].mean()),
                "median_euclidean_localisation_error": float(sub["euclidean_localisation_error"].median()),
                "mean_leak_magnitude_l2_error": float(sub["leak_magnitude_l2_error"].mean()),
                "median_prediction_sparsity": float(sub["prediction_sparsity"].median()),
                "mean_prediction_sparsity": float(sub["prediction_sparsity"].mean()),
                "top1_any_hit_rate": float(sub["top1_any_hit"].mean()),
                "top3_any_hit_rate": float(sub["top3_any_hit"].mean()),
                "top5_any_hit_rate": float(sub["top5_any_hit"].mean()),
                "top3_all_hit_rate": float(sub["top3_all_hit"].mean()),
                "num_measurements": int(matrix_summary["num_measurements"]),
                "num_unknowns": int(matrix_summary["num_unknowns"]),
                "rank": int(matrix_summary["rank"]),
                "nullity": int(matrix_summary["nullity"]),
                "condition_number": float(matrix_summary["condition_number"]),
                "effective_rank_entropy": float(matrix_summary["effective_rank_entropy"]),
                "energy_rank_95": int(matrix_summary["energy_rank_95"]),
            }
        )
    return pd.DataFrame(grouped)


def find_failure_cases(metrics: pd.DataFrame) -> pd.DataFrame:
    """Extract discussion-ready cases where residual and localisation disagree."""
    rows = []
    if metrics.empty or "ols_pinv_raw" not in set(metrics["method"]):
        return pd.DataFrame(rows)

    ols = metrics[metrics["method"] == "ols_pinv_raw"].copy()
    low_resid = ols["sensor_residual_norm"] <= ols["sensor_residual_norm"].quantile(0.25)
    bad_loc = (ols["graph_localisation_error"] >= ols["graph_localisation_error"].median()) | (ols["top3_any_hit"] == 0)
    for _, row in ols[low_resid & bad_loc].sort_values(["sensor_residual_norm", "graph_localisation_error"], ascending=[True, False]).head(10).iterrows():
        rows.append({"case_type": "ols_low_residual_bad_localisation", **row.to_dict()})

    method_names = sorted(set(metrics["method"]))
    ridge_methods = [m for m in method_names if m.startswith("ridge_alpha")]
    lasso_methods = [m for m in method_names if m.startswith("lasso_alpha")]
    tsvd_methods = [m for m in method_names if m.startswith("tsvd_")]
    clipped_methods = [m for m in method_names if m == "ols_pinv_clipped"]

    def add_comparison(case_type: str, other_method: str, condition) -> None:
        for sample_id in metrics["sample_id"].unique():
            ols_row = metrics[(metrics["sample_id"] == sample_id) & (metrics["method"] == "ols_pinv_raw")]
            other_row = metrics[(metrics["sample_id"] == sample_id) & (metrics["method"] == other_method)]
            if ols_row.empty or other_row.empty:
                continue
            o = ols_row.iloc[0]
            r = other_row.iloc[0]
            if condition(o, r):
                payload = r.to_dict()
                payload.update(
                    {
                        "case_type": case_type,
                        "comparison_method": other_method,
                        "ols_sensor_residual_norm": float(o["sensor_residual_norm"]),
                        "ols_graph_localisation_error": float(o["graph_localisation_error"]),
                        "ols_prediction_sparsity": int(o["prediction_sparsity"]),
                    }
                )
                rows.append(payload)

    for method in ridge_methods + lasso_methods:
        add_comparison(
            "regularised_worse_residual_better_localisation",
            method,
            lambda o, r: float(r["sensor_residual_norm"]) > float(o["sensor_residual_norm"])
            and float(r["graph_localisation_error"]) < float(o["graph_localisation_error"]),
        )
    for method in tsvd_methods:
        add_comparison(
            "truncated_svd_improves_localisation",
            method,
            lambda o, r: float(r["graph_localisation_error"]) < float(o["graph_localisation_error"])
            and int(r["prediction_sparsity"]) <= int(o["prediction_sparsity"]),
        )
    for method in clipped_methods:
        add_comparison(
            "clipping_helps",
            method,
            lambda o, r: float(r["graph_localisation_error"]) < float(o["graph_localisation_error"]),
        )
        add_comparison(
            "clipping_hurts",
            method,
            lambda o, r: float(r["graph_localisation_error"]) > float(o["graph_localisation_error"]),
        )

    out = pd.DataFrame(rows)
    if out.empty:
        return out
    sort_cols = [c for c in ["case_type", "sample_id", "sensor_residual_norm"] if c in out.columns]
    return out.sort_values(sort_cols).drop_duplicates(subset=["case_type", "sample_id", "method"], keep="first").head(80)


def _save_line(path: Path, x, y, title: str, xlabel: str, ylabel: str, yscale: str | None = None) -> None:
    plt.figure(figsize=(7.4, 4.8))
    plt.plot(x, y, marker="o", linewidth=1.5)
    if yscale:
        plt.yscale(yscale)
    plt.title(title)
    plt.xlabel(xlabel)
    plt.ylabel(ylabel)
    plt.grid(alpha=0.3, which="both")
    plt.tight_layout()
    plt.savefig(path, dpi=220)
    plt.close()


def make_plots(
    out: Path,
    singular_df: pd.DataFrame,
    summary_df: pd.DataFrame,
    metrics: pd.DataFrame,
    failure_cases: pd.DataFrame,
    x_true: np.ndarray,
    predictions: dict[str, np.ndarray],
    node_ids: list[int],
) -> None:
    """Create all requested visual evidence plots."""
    _save_line(
        out / "singular_values.png",
        singular_df["index"],
        singular_df["singular_value"],
        "Sensitivity Matrix Singular Values",
        "Singular value index",
        "Singular value",
        "log",
    )
    _save_line(
        out / "cumulative_singular_energy.png",
        singular_df["index"],
        singular_df["cumulative_energy"],
        "Cumulative Singular-Value Energy",
        "Singular value index",
        "Cumulative energy fraction",
    )

    plt.figure(figsize=(8.2, 5.4))
    for method, sub in metrics.groupby("method"):
        plt.scatter(sub["sensor_residual_norm"], sub["graph_localisation_error"], s=36, alpha=0.75, label=method)
    plt.xscale("log")
    plt.xlabel("Sensor residual norm ||A x_hat - y||")
    plt.ylabel("Graph localisation error (hops)")
    plt.title("Low Residual Does Not Guarantee Localisation")
    plt.grid(alpha=0.3, which="both")
    plt.legend(fontsize=7, ncol=2)
    plt.tight_layout()
    plt.savefig(out / "residual_vs_localisation_error.png", dpi=220)
    plt.close()

    plt.figure(figsize=(7.2, 4.6))
    values = summary_df.drop_duplicates("method").set_index("method")
    cond = float(values["condition_number"].iloc[0]) if "condition_number" in values else np.nan
    bars = {
        "measurements": float(values["num_measurements"].iloc[0]),
        "unknowns": float(values["num_unknowns"].iloc[0]),
        "rank": float(values["rank"].iloc[0]),
        "nullity": float(values["nullity"].iloc[0]),
        "effective rank": float(values["effective_rank_entropy"].iloc[0]),
        "log10 cond": float(np.log10(cond)) if np.isfinite(cond) and cond > 0 else np.nan,
    }
    plt.bar(list(bars), list(bars.values()), color=["#4c78a8", "#59a14f", "#e15759", "#f28e2b", "#b07aa1"])
    plt.title("Ill-Posedness Summary")
    plt.ylabel("Value")
    plt.xticks(rotation=20, ha="right")
    plt.grid(axis="y", alpha=0.3)
    plt.tight_layout()
    plt.savefig(out / "condition_number_summary.png", dpi=220)
    plt.close()

    fig, axes = plt.subplots(1, 3, figsize=(13.0, 4.6))
    metrics.boxplot(column="sensor_residual_norm", by="method", ax=axes[0], rot=75)
    axes[0].set_yscale("log")
    axes[0].set_title("Residual")
    axes[0].set_xlabel("")
    metrics.boxplot(column="graph_localisation_error", by="method", ax=axes[1], rot=75)
    axes[1].set_title("Graph Error")
    axes[1].set_xlabel("")
    metrics.boxplot(column="leak_magnitude_l2_error", by="method", ax=axes[2], rot=75)
    axes[2].set_title("Magnitude Error")
    axes[2].set_xlabel("")
    fig.suptitle("Method Comparison")
    plt.tight_layout()
    plt.savefig(out / "method_comparison_boxplots.png", dpi=220)
    plt.close()

    plt.figure(figsize=(8.0, 4.8))
    metrics.boxplot(column="prediction_sparsity", by="method", rot=75)
    plt.suptitle("")
    plt.title("Predicted Support Size")
    plt.ylabel("Count of nonzero coefficients")
    plt.tight_layout()
    plt.savefig(out / "ols_prediction_sparsity.png", dpi=220)
    plt.close()

    examples = []
    if not failure_cases.empty:
        examples = failure_cases[failure_cases["case_type"] == "ols_low_residual_bad_localisation"]["sample_id"].astype(int).drop_duplicates().head(3).tolist()
    if not examples:
        examples = metrics[metrics["method"] == "ols_pinv_raw"].sort_values(["sensor_residual_norm", "graph_localisation_error"], ascending=[True, False])["sample_id"].astype(int).head(3).tolist()
    if examples:
        fig, axes = plt.subplots(len(examples), 1, figsize=(10.5, 3.5 * len(examples)), squeeze=False)
        sample_to_row = {int(sid): i for i, sid in enumerate(sorted(metrics["sample_id"].unique()))}
        x_axis = np.arange(len(node_ids))
        for ax, sample_id in zip(axes[:, 0], examples):
            row_idx = sample_to_row[int(sample_id)]
            ax.plot(x_axis, x_true[row_idx], color="black", marker="o", label="true")
            for method in ["ols_pinv_raw", "ols_pinv_clipped"]:
                if method in predictions:
                    ax.plot(x_axis, predictions[method][row_idx], marker="x", linewidth=1.1, label=method)
            ridge = next((m for m in predictions if m.startswith("ridge_alpha")), None)
            if ridge:
                ax.plot(x_axis, predictions[ridge][row_idx], marker="s", linewidth=1.1, label=ridge)
            tsvd = next((m for m in predictions if m.startswith("tsvd_") and m.endswith("_clipped")), None)
            if tsvd:
                ax.plot(x_axis, predictions[tsvd][row_idx], marker="^", linewidth=1.1, label=tsvd)
            ax.set_title(f"Low-residual/bad-localisation example, sample {sample_id}")
            ax.set_xlabel("Sensitivity matrix column index")
            ax.set_ylabel("Leak magnitude")
            ax.grid(alpha=0.3)
            ax.legend(fontsize=7, ncol=2)
        plt.tight_layout()
        plt.savefig(out / "low_residual_bad_localisation_examples.png", dpi=220)
        plt.close()


def run_analysis(args: argparse.Namespace) -> dict:
    """Run OLS instability analysis and save CSV, JSON, and plot outputs."""
    network_path = fail_missing(args.network, "network.json")
    scenario_dir = fail_missing(args.scenario_dir, "scenario directory")
    out = ensure_output_dir(args.output_dir)
    if any(out.iterdir()) and not args.overwrite:
        raise FileExistsError(f"Output directory is not empty: {out}. Pass --overwrite to refresh outputs.")

    A_path = fail_missing(scenario_dir / "sensitivity_A.npy", "sensitivity matrix")
    test_csv = fail_missing(scenario_dir / "test.csv", "test.csv")
    metadata_path = scenario_dir / "metadata.json"
    metadata = json.loads(metadata_path.read_text(encoding="utf-8")) if metadata_path.exists() else {}
    A = np.asarray(np.load(A_path), dtype=float)
    network = load_network_data(network_path)
    df, x_true_full, y_full, node_ids, sensor_nodes, measurement_cols = load_scenario_arrays(test_csv, A, metadata)
    indices = selected_sample_indices(len(df), args.max_samples, args.seed)
    x_true = x_true_full[indices]
    y = y_full[indices]
    sample_ids = df.index.to_numpy()[indices]

    tsvd_ranks = [int(v) for v in parse_int_list(args.tsvd_ranks)]
    predictions = build_predictions(
        A=A,
        y=y,
        models=[m.strip() for m in args.models.split(",")],
        tsvd_ranks=tsvd_ranks,
        ridge_alpha=args.ridge_alpha,
        lasso_alpha=args.lasso_alpha,
    )
    singular_df, correlated_df, matrix_summary = matrix_diagnostic_tables(A, node_ids)
    correlated_df = add_pair_distances(correlated_df, network)
    metrics_df = per_sample_metrics(network, A, x_true, y, predictions, node_ids, sample_ids)
    summary_df = summary_from_metrics(metrics_df, matrix_summary, dataset_name=network_path.parent.name)
    failure_df = find_failure_cases(metrics_df)

    singular_df.to_csv(out / "singular_values.csv", index=False)
    correlated_df.to_csv(out / "most_correlated_nodes.csv", index=False)
    metrics_df.to_csv(out / "ols_per_sample_metrics.csv", index=False)
    summary_df.to_csv(out / "ols_instability_summary.csv", index=False)
    failure_df.to_csv(out / "ols_failure_cases.csv", index=False)
    write_json(
        out / "ols_instability_summary.json",
        {
            "dataset": network_path.parent.name,
            "matrix_diagnostics": matrix_summary,
            "method_summary": summary_df.to_dict(orient="records"),
            "failure_case_counts": failure_df["case_type"].value_counts().to_dict() if not failure_df.empty else {},
            "interpretation": {
                "low_residual_warning": "OLS can fit sensor residuals in the low-rank measured subspace while placing leak mass on indistinguishable or physically wrong columns.",
                "observable_directions": "The effective rank and cumulative singular energy estimate how many independent leak-pattern directions the sensors observe.",
                "similar_nodes": "Highly correlated sensitivity columns are candidate nodes with near-identical sensor signatures.",
            },
        },
    )
    write_json(
        out / "config.json",
        {
            "timestamp_utc": datetime.now(timezone.utc).isoformat(),
            "seed": int(args.seed),
            "network": str(network_path.resolve()),
            "scenario_dir": str(scenario_dir.resolve()),
            "output_dir": str(out.resolve()),
            "sensitivity_A": str(A_path.resolve()),
            "test_csv": str(test_csv.resolve()),
            "metadata": str(metadata_path.resolve()) if metadata_path.exists() else None,
            "models": args.models,
            "tsvd_ranks": tsvd_ranks,
            "ridge_alpha": float(args.ridge_alpha),
            "lasso_alpha": float(args.lasso_alpha),
            "max_samples": args.max_samples,
            "selected_sample_ids": [int(v) for v in sample_ids],
            "sensor_nodes": sensor_nodes,
            "measurement_columns": measurement_cols,
            "git": _git_info(Path(__file__).resolve().parents[2]),
        },
    )

    if args.make_plots:
        make_plots(out, singular_df, summary_df, metrics_df, failure_df, x_true, predictions, node_ids)

    return {
        "output_dir": str(out),
        "summary_csv": str(out / "ols_instability_summary.csv"),
        "summary_json": str(out / "ols_instability_summary.json"),
        "per_sample_csv": str(out / "ols_per_sample_metrics.csv"),
        "failure_cases_csv": str(out / "ols_failure_cases.csv"),
    }


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--network", required=True, type=Path)
    parser.add_argument("--scenario-dir", required=True, type=Path)
    parser.add_argument("--output-dir", required=True, type=Path)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--models", default=",".join(DEFAULT_MODELS), help="Comma-separated: all, ols, ols_pinv_raw, ols_pinv_clipped, tsvd, ridge, lasso")
    parser.add_argument("--max-samples", type=int, default=None)
    parser.add_argument("--make-plots", action="store_true")
    parser.add_argument("--overwrite", action="store_true")
    parser.add_argument("--tsvd-ranks", default="1,2,3,5,8,10,12")
    parser.add_argument("--ridge-alpha", type=float, default=1e-3)
    parser.add_argument("--lasso-alpha", type=float, default=1e-5)
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> dict:
    args = parse_args(argv)
    return run_analysis(args)


if __name__ == "__main__":
    main()
