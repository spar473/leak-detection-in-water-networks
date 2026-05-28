"""Paper-ready plotting utilities for inverse model experiments."""

from __future__ import annotations

from pathlib import Path
from typing import Dict

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd


def set_research_style() -> None:
    plt.style.use("seaborn-v0_8-whitegrid")
    plt.rcParams.update(
        {
            "font.family": "serif",
            "font.serif": ["Times New Roman", "DejaVu Serif", "STIXGeneral"],
            "font.size": 11,
            "axes.labelsize": 12,
            "axes.titlesize": 13,
            "legend.fontsize": 10,
            "figure.titlesize": 14,
            "axes.linewidth": 1.0,
            "grid.alpha": 0.25,
            "savefig.bbox": "tight",
        }
    )


def plot_lcurve(df: pd.DataFrame, out_file: Path, lambda_opt: float | None = None) -> None:
    set_research_style()
    plt.figure(figsize=(6.8, 5.2))
    plt.plot(df["solution_norm"], df["residual_norm"], marker="o", linewidth=1.5)
    plt.xscale("log")
    plt.yscale("log")
    plt.xlabel("Solution Norm")
    plt.ylabel("Residual Norm")
    plt.title("L-curve")
    if lambda_opt is not None and not df.empty:
        idx = int((df["lambda"] - lambda_opt).abs().argmin())
        row = df.iloc[idx]
        plt.scatter([row["solution_norm"]], [row["residual_norm"]], s=80, c="crimson", label=f"opt lambda={lambda_opt:.2e}")
        plt.legend()
    plt.savefig(out_file, dpi=240)
    plt.close()


def plot_lambda_metrics(df: pd.DataFrame, out_file: Path) -> None:
    set_research_style()
    fig, axes = plt.subplots(1, 3, figsize=(13, 4.2))
    fields = [("nrmse", "NRMSE"), ("topk_accuracy", "Top-k Accuracy"), ("sparsity", "Sparsity")]
    for ax, (field, label) in zip(axes, fields):
        ax.plot(df["lambda"], df[field], marker="o")
        ax.set_xscale("log")
        ax.set_xlabel("lambda")
        ax.set_ylabel(label)
        ax.set_title(f"{label} vs lambda")
    fig.savefig(out_file, dpi=240)
    plt.close(fig)


def plot_model_comparison(metrics_df: pd.DataFrame, out_file: Path) -> None:
    set_research_style()
    key_metrics = ["top_1_accuracy", "top_3_accuracy", "nrmse", "l2_error"]
    labels = ["Top-1", "Top-3", "NRMSE", "L2 Error"]

    x = np.arange(len(key_metrics))
    width = 0.25
    models = metrics_df["model"].tolist()

    fig, ax = plt.subplots(figsize=(9, 5))
    for i, model in enumerate(models):
        row = metrics_df.iloc[i]
        vals = [float(row[k]) for k in key_metrics]
        ax.bar(x + (i - (len(models) - 1) / 2) * width, vals, width=width, label=model.upper())

    ax.set_xticks(x)
    ax.set_xticklabels(labels)
    ax.set_ylabel("Score")
    ax.set_title("Model Comparison")
    ax.legend()
    fig.savefig(out_file, dpi=240)
    plt.close(fig)


def plot_reconstruction_heatmaps(
    x_true: np.ndarray,
    predictions: Dict[str, np.ndarray],
    out_file: Path,
    max_rows: int = 30,
) -> None:
    set_research_style()
    rows = min(max_rows, x_true.shape[0])
    model_names = list(predictions.keys())
    fig, axes = plt.subplots(1, len(model_names) + 1, figsize=(4 * (len(model_names) + 1), 5), sharey=True)

    vmax = max(float(np.max(x_true)), *(float(np.max(v)) for v in predictions.values()))
    vmin = min(float(np.min(x_true)), *(float(np.min(v)) for v in predictions.values()))

    images = []
    images.append(axes[0].imshow(x_true[:rows], aspect="auto", vmin=vmin, vmax=vmax, cmap="magma"))
    axes[0].set_title("True")
    axes[0].set_xlabel("Node")
    axes[0].set_ylabel("Scenario")

    for ax, model in zip(axes[1:], model_names):
        ax.imshow(predictions[model][:rows], aspect="auto", vmin=vmin, vmax=vmax, cmap="magma")
        ax.set_title(model.upper())
        ax.set_xlabel("Node")

    fig.colorbar(images[0], ax=axes, shrink=0.85, label="Leak Rate")
    fig.savefig(out_file, dpi=220)
    plt.close(fig)


def plot_topology_diagnostics(
    singular_values: np.ndarray,
    correlation: np.ndarray,
    rank_df: pd.DataFrame,
    out_file: Path,
) -> None:
    set_research_style()
    fig, axes = plt.subplots(1, 3, figsize=(14, 4.2))

    axes[0].plot(np.arange(1, len(singular_values) + 1), singular_values, marker="o")
    axes[0].set_yscale("log")
    axes[0].set_title("Singular Value Decay")
    axes[0].set_xlabel("Index")
    axes[0].set_ylabel("Singular Value")

    img = axes[1].imshow(correlation, cmap="coolwarm", vmin=-1, vmax=1)
    axes[1].set_title("Column Correlation")
    axes[1].set_xlabel("Node")
    axes[1].set_ylabel("Node")
    fig.colorbar(img, ax=axes[1], fraction=0.046)

    axes[2].plot(rank_df["sensor_count"], rank_df["rank"], marker="o", label="Rank")
    axes[2].set_xlabel("Sensor Count")
    axes[2].set_ylabel("Rank")
    axes[2].set_title("Rank vs Sensors")
    axes[2].grid(alpha=0.3)

    fig.savefig(out_file, dpi=220)
    plt.close(fig)
