#!/usr/bin/env python3
"""Test whether Ridge is more reliable because it preserves correlated candidates.

The hypothesis is:

    LASSO is sparse, so when A columns are highly correlated it may choose an
    arbitrary representative from a correlated group. Ridge is smoother, so it
    keeps more score mass across the correlated group and is better as a
    candidate generator.

This script analyses saved `node_predictions.csv` files against the saved
scenario sensitivity matrix `A`.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import cast

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd


def parse_float_list(text: str) -> list[float]:
    values = [float(item.strip()) for item in text.split(",") if item.strip()]
    if not values:
        raise ValueError("Expected at least one comma-separated value")
    return values


def preprocess_sensitivity(A: np.ndarray, method: str) -> np.ndarray:
    if method == "none":
        return A
    if method == "demean":
        return A - A.mean(axis=0, keepdims=True)
    raise ValueError(f"Unknown preprocessing method: {method}")


def safe_column_correlation(A: np.ndarray) -> np.ndarray:
    norms = np.linalg.norm(A, axis=0)
    normalized = A / np.where(norms > 1e-20, norms, 1.0)
    corr = np.abs(normalized.T @ normalized)
    np.fill_diagonal(corr, 1.0)
    return corr


def prediction_models(node_predictions: pd.DataFrame) -> list[str]:
    models = []
    for column in node_predictions.columns:
        if column.endswith("_pred") and column != "true_leak":
            models.append(column[: -len("_pred")])
    return models


def correlation_neighbourhood(
    corr: np.ndarray,
    true_nodes: np.ndarray,
    threshold: float,
    nearest_count: int,
) -> set[int]:
    neighbours: set[int] = set()
    for true_node in true_nodes:
        threshold_nodes = np.where(corr[int(true_node)] >= threshold)[0]
        nearest_nodes = np.argsort(-corr[int(true_node)])[:nearest_count]
        neighbours.update(int(node) for node in threshold_nodes)
        neighbours.update(int(node) for node in nearest_nodes)
    return neighbours


def prediction_effective_support(scores: np.ndarray) -> float:
    total = float(np.sum(scores))
    if total <= 1e-20:
        return 0.0
    weights = scores / total
    active = weights[weights > 1e-20]
    return float(np.exp(-np.sum(active * np.log(active))))


def analyze_predictions(
    node_predictions: pd.DataFrame,
    corr: np.ndarray,
    model_names: list[str],
    threshold: float,
    nearest_count: int,
    true_threshold: float,
    topk_values: list[int],
) -> pd.DataFrame:
    rows = []

    for _sample, sample_df in node_predictions.groupby("sample"):
        sample_df = sample_df.sort_values("node")
        sample_id = int(sample_df["sample"].iloc[0])
        nodes = sample_df["node"].to_numpy(dtype=int)
        true_leaks = sample_df["true_leak"].to_numpy(dtype=float)
        true_nodes = nodes[true_leaks > true_threshold]
        if len(true_nodes) == 0:
            continue

        neighbourhood = correlation_neighbourhood(corr, true_nodes, threshold, nearest_count)
        true_set = set(int(node) for node in true_nodes)

        for model in model_names:
            scores = np.abs(sample_df[f"{model}_pred"].to_numpy(dtype=float))
            total_score = float(np.sum(scores))
            ranked_positions = np.argsort(-scores)
            ranked_nodes = nodes[ranked_positions]
            top1 = int(ranked_nodes[0])
            top1_corr_to_true = max(float(corr[top1, int(true_node)]) for true_node in true_nodes)

            row = {
                "sample": sample_id,
                "model": model,
                "true_nodes": ",".join(str(int(node)) for node in true_nodes),
                "top1_node": top1,
                "top1_exact": top1 in true_set,
                "top1_in_corr_neighbourhood": top1 in neighbourhood,
                "top1_wrong_but_corr": (top1 not in true_set) and (top1 in neighbourhood),
                "top1_corr_to_true_max": top1_corr_to_true,
                "corr_neighbourhood_size": len(neighbourhood),
                "score_mass_true_nodes": float(np.sum(scores[list(true_set)]) / max(total_score, 1e-20)),
                "score_mass_corr_neighbourhood": float(
                    np.sum(scores[list(neighbourhood)]) / max(total_score, 1e-20)
                ),
                "nonzero_count": int(np.sum(scores > true_threshold)),
                "effective_prediction_support": prediction_effective_support(scores),
            }

            for k in topk_values:
                topk = set(int(node) for node in ranked_nodes[:k])
                row[f"top{k}_contains_all_true"] = true_set.issubset(topk)
                row[f"top{k}_contains_any_true"] = bool(true_set & topk)
                row[f"top{k}_intersects_corr_neighbourhood"] = bool(topk & neighbourhood)

            rows.append(row)

    return pd.DataFrame(rows)


def summarize(per_sample: pd.DataFrame, topk_values: list[int]) -> pd.DataFrame:
    def mean_column(frame: pd.DataFrame, column: str) -> float:
        return float(np.mean(frame[column].to_numpy(dtype=float)))

    bool_cols = [
        "top1_exact",
        "top1_in_corr_neighbourhood",
        "top1_wrong_but_corr",
    ]
    for k in topk_values:
        bool_cols.extend(
            [
                f"top{k}_contains_all_true",
                f"top{k}_contains_any_true",
                f"top{k}_intersects_corr_neighbourhood",
            ]
        )

    rows = []
    for model, group in per_sample.groupby("model"):
        row = {
            "model": model,
            "samples": int(len(group)),
            "mean_top1_corr_to_true": mean_column(group, "top1_corr_to_true_max"),
            "mean_corr_neighbourhood_size": mean_column(group, "corr_neighbourhood_size"),
            "mean_score_mass_true_nodes": mean_column(group, "score_mass_true_nodes"),
            "mean_score_mass_corr_neighbourhood": mean_column(group, "score_mass_corr_neighbourhood"),
            "mean_nonzero_count": mean_column(group, "nonzero_count"),
            "mean_effective_prediction_support": mean_column(group, "effective_prediction_support"),
        }
        for column in bool_cols:
            row[column + "_rate"] = mean_column(group, column)
        rows.append(row)

    return pd.DataFrame(rows).sort_values("model")


def plot_summary(summary: pd.DataFrame, output_dir: Path) -> None:
    metrics = [
        "top1_exact_rate",
        "top1_in_corr_neighbourhood_rate",
        "top1_wrong_but_corr_rate",
        "mean_score_mass_corr_neighbourhood",
        "mean_effective_prediction_support",
    ]
    available = [metric for metric in metrics if metric in summary.columns]
    if not available:
        return

    fig, axes = plt.subplots(1, len(available), figsize=(4.2 * len(available), 4.6))
    if len(available) == 1:
        axes = [axes]

    for ax, metric in zip(axes, available):
        ax.bar(summary["model"], summary[metric], color="#2563eb")
        ax.set_title(metric.replace("_", " "))
        ax.tick_params(axis="x", rotation=35)
        ax.grid(axis="y", alpha=0.25)
    fig.tight_layout()
    fig.savefig(output_dir / "correlation_hypothesis_summary.png", dpi=220)
    plt.close(fig)


def run(args: argparse.Namespace) -> None:
    scenario_dir = Path(args.scenario_dir)
    results_dir = Path(args.results_dir)
    output_dir = Path(args.output_dir or results_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    A = preprocess_sensitivity(np.load(scenario_dir / "sensitivity_A.npy"), args.sensor_preprocess)
    corr = safe_column_correlation(A)
    node_predictions = pd.read_csv(results_dir / "node_predictions.csv")
    models = prediction_models(node_predictions)
    if args.models:
        requested = {model.strip() for model in args.models.split(",") if model.strip()}
        models = [model for model in models if model in requested]
    if not models:
        raise ValueError("No prediction models found to analyse")

    thresholds = parse_float_list(args.corr_thresholds)
    topk_values = [int(item.strip()) for item in args.topk_values.split(",") if item.strip()]
    all_summaries: list[pd.DataFrame] = []

    for threshold in thresholds:
        per_sample = analyze_predictions(
            node_predictions,
            corr,
            models,
            threshold=threshold,
            nearest_count=args.nearest_count,
            true_threshold=args.true_threshold,
            topk_values=topk_values,
        )
        threshold_label = str(threshold).replace(".", "p")
        per_sample.to_csv(output_dir / f"correlation_hypothesis_per_sample_corr_{threshold_label}.csv", index=False)

        summary = summarize(per_sample, topk_values)
        summary.insert(0, "corr_threshold", threshold)
        summary.insert(1, "nearest_count", args.nearest_count)
        summary.to_csv(output_dir / f"correlation_hypothesis_summary_corr_{threshold_label}.csv", index=False)
        all_summaries.append(summary)

    combined = pd.concat(all_summaries, ignore_index=True)
    combined.to_csv(output_dir / "correlation_hypothesis_summary.csv", index=False)
    selected_summary = cast(pd.DataFrame, combined.loc[combined["corr_threshold"] == thresholds[-1]])
    plot_summary(selected_summary, output_dir)

    metadata = {
        "scenario_dir": str(scenario_dir),
        "results_dir": str(results_dir),
        "sensor_preprocess": args.sensor_preprocess,
        "models": models,
        "corr_thresholds": thresholds,
        "nearest_count": args.nearest_count,
        "topk_values": topk_values,
        "true_threshold": args.true_threshold,
    }
    (output_dir / "correlation_hypothesis_metadata.json").write_text(
        json.dumps(metadata, indent=2) + "\n",
        encoding="utf-8",
    )

    print("\nCorrelation hypothesis analysis complete")
    print(f"  output_dir: {output_dir}")
    print(
        combined[
            [
                "corr_threshold",
                "model",
                "top1_exact_rate",
                "top1_in_corr_neighbourhood_rate",
                "top1_wrong_but_corr_rate",
                "mean_score_mass_corr_neighbourhood",
                "mean_nonzero_count",
                "mean_effective_prediction_support",
            ]
        ].to_string(index=False)
    )


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Test Ridge/LASSO correlated-column behaviour")
    parser.add_argument("--scenario-dir", required=True)
    parser.add_argument("--results-dir", required=True)
    parser.add_argument("--output-dir", default="")
    parser.add_argument("--sensor-preprocess", choices=["none", "demean"], default="demean")
    parser.add_argument("--corr-thresholds", default="0.99,0.999,0.9999")
    parser.add_argument("--nearest-count", type=int, default=5)
    parser.add_argument("--topk-values", default="3,5,10")
    parser.add_argument("--true-threshold", type=float, default=1e-12)
    parser.add_argument("--models", default="lasso,ridge")
    return parser.parse_args()


if __name__ == "__main__":
    run(parse_args())
