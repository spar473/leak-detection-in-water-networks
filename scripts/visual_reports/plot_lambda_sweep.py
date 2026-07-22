#!/usr/bin/env python3
"""Plot validation performance across lambda values."""

from __future__ import annotations

import argparse
from pathlib import Path

import matplotlib
import numpy as np
import pandas as pd

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402


def summarize_lambda_selection(lambda_selection: pd.DataFrame) -> pd.DataFrame:
    group_cols = ["model", "lambda"]
    if "l1_ratio" in lambda_selection.columns and np.any(lambda_selection["l1_ratio"].notna().to_numpy()):
        group_cols.append("l1_ratio")

    rows = []
    for keys, group in lambda_selection.groupby(group_cols, dropna=False):
        if not isinstance(keys, tuple):
            keys = (keys,)
        row = dict(zip(group_cols, keys))
        best_f1 = group.sort_values(["f1", "recall", "precision"], ascending=[False, False, False]).iloc[0]
        row.update(
            {
                "top_1_accuracy": float(group["top_1_accuracy"].iloc[0]),
                "top_3_accuracy": float(group["top_3_accuracy"].iloc[0]),
                "best_f1": float(best_f1["f1"]),
                "best_f1_threshold": float(best_f1["threshold"]),
                "best_f1_recall": float(best_f1["recall"]),
                "best_f1_precision": float(best_f1["precision"]),
            }
        )
        for column in (
            "residual_norm_mean",
            "relative_residual_norm_mean",
            "solution_l1_norm_mean",
            "solution_l2_norm_mean",
            "nonzero_nodes_mean",
        ):
            if column in group.columns:
                row[column] = float(group[column].iloc[0])
        rows.append(row)
    return pd.DataFrame(rows).sort_values(group_cols)


def plot_metric(summary: pd.DataFrame, metric: str, output_path: Path) -> None:
    fig, ax = plt.subplots(figsize=(9.5, 5.0))
    plotted = False
    for model, group in summary.groupby("model"):
        group = group[group["lambda"] > 0]
        if group.empty:
            continue
        ax.plot(group["lambda"], group[metric], marker="o", linewidth=1.7, markersize=3.5, label=model)
        plotted = True
    if not plotted:
        plt.close(fig)
        return
    ax.set_xscale("log")
    ax.set_xlabel("lambda")
    ax.set_ylabel(metric.replace("_", " "))
    if metric in {"top_1_accuracy", "top_3_accuracy", "best_f1"}:
        ax.set_ylim(-0.02, 1.02)
    ax.grid(True, alpha=0.28)
    ax.legend()
    fig.tight_layout()
    fig.savefig(output_path, dpi=220)
    plt.close(fig)


def plot_l_curve(summary: pd.DataFrame, norm_col: str, output_path: Path, label: str) -> None:
    required = {"residual_norm_mean", norm_col}
    if not required.issubset(summary.columns):
        return

    fig, ax = plt.subplots(figsize=(7.2, 5.4))
    for model, group in summary.groupby("model"):
        group = group.sort_values("lambda")
        regularized = group[group["lambda"] > 0]
        if not regularized.empty:
            ax.plot(
                regularized[norm_col],
                regularized["residual_norm_mean"],
                marker="o",
                linewidth=1.7,
                markersize=3.5,
                label=model,
            )
        baseline = group[group["lambda"] == 0]
        if not baseline.empty:
            ax.scatter(
                baseline[norm_col],
                baseline["residual_norm_mean"],
                marker="x",
                s=70,
                linewidths=2.0,
                label=f"{model} baseline",
            )
    ax.set_xlabel(label)
    ax.set_ylabel("mean validation residual norm")
    ax.set_xscale("log")
    ax.set_yscale("log")
    ax.grid(True, alpha=0.28)
    ax.legend()
    fig.tight_layout()
    fig.savefig(output_path, dpi=220)
    plt.close(fig)


def run(args: argparse.Namespace) -> None:
    input_path = Path(args.input)
    output_dir = Path(args.output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    lambda_selection = pd.read_csv(input_path)
    summary = summarize_lambda_selection(lambda_selection)
    summary.to_csv(output_dir / "lambda_sweep_summary.csv", index=False)

    plot_metric(summary, "top_1_accuracy", output_dir / "lambda_sweep_top1.png")
    plot_metric(summary, "top_3_accuracy", output_dir / "lambda_sweep_top3.png")
    plot_metric(summary, "best_f1", output_dir / "lambda_sweep_best_f1.png")
    if "residual_norm_mean" in summary.columns:
        plot_metric(summary, "residual_norm_mean", output_dir / "lambda_sweep_residual_norm.png")
    if "nonzero_nodes_mean" in summary.columns:
        plot_metric(summary, "nonzero_nodes_mean", output_dir / "lambda_sweep_nonzero_nodes.png")
    plot_l_curve(
        summary,
        "solution_l2_norm_mean",
        output_dir / "l_curve_l2_solution_norm.png",
        "mean validation solution L2 norm",
    )
    plot_l_curve(
        summary,
        "solution_l1_norm_mean",
        output_dir / "l_curve_l1_solution_norm.png",
        "mean validation solution L1 norm",
    )

    best = summary.sort_values(["model", "top_1_accuracy", "top_3_accuracy"], ascending=[True, False, False])
    print(best.groupby("model").head(5).to_string(index=False))


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Plot lambda sweep performance")
    parser.add_argument("--input", required=True, help="Path to lambda_selection.csv")
    parser.add_argument("--output-dir", required=True)
    return parser.parse_args()


if __name__ == "__main__":
    run(parse_args())
