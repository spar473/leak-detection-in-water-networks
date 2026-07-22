#!/usr/bin/env python3
"""Create separate LASSO, Ridge, and single-node least-squares reconstruction plots."""

from __future__ import annotations

import argparse
import re
from pathlib import Path
from typing import cast

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd


def extract_matrix(df: pd.DataFrame, prefix: str) -> tuple[np.ndarray, list[int]]:
    pattern = re.compile(rf"^{re.escape(prefix)}_(\d+)$")
    matched_columns: list[tuple[int, str]] = []
    for column in df.columns:
        column_text = str(column)
        match = pattern.match(column_text)
        if match is not None:
            matched_columns.append((int(match.group(1)), column_text))
    matched_columns.sort()
    node_ids = [node_id for node_id, _column in matched_columns]
    columns = [column for _node_id, column in matched_columns]
    return df[columns].to_numpy(dtype=float), node_ids


def demean_sensor_space(A: np.ndarray, y: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    return A - A.mean(axis=0, keepdims=True), y - y.mean(axis=1, keepdims=True)


def single_node_least_squares(A: np.ndarray, y_row: np.ndarray) -> np.ndarray:
    prediction = np.zeros(A.shape[1], dtype=float)
    best_node = 0
    best_rate = 0.0
    best_residual = float("inf")

    for node in range(A.shape[1]):
        column = A[:, node]
        denom = float(column @ column)
        rate = 0.0 if denom <= 1e-20 else float((column @ y_row) / denom)
        rate = max(0.0, rate)
        residual = float(np.linalg.norm(y_row - column * rate))
        if residual < best_residual:
            best_node = node
            best_rate = rate
            best_residual = residual

    prediction[best_node] = best_rate
    return prediction


def plot_one(
    x_true: np.ndarray,
    x_pred: np.ndarray,
    title: str,
    output_path: Path,
    color: str,
    marker: str,
    sensor_nodes: list[int],
) -> None:
    nodes = np.arange(len(x_true))
    fig, ax = plt.subplots(figsize=(10.5, 4.8))
    ax.plot(nodes, x_true, "-o", linewidth=2.2, markersize=4, color="#111827", label="True leak")
    ax.plot(nodes, x_pred, "--", marker=marker, linewidth=1.8, markersize=4, color=color, label=title)
    if sensor_nodes:
        sensor_y = np.full(len(sensor_nodes), -0.00005)
        ax.scatter(sensor_nodes, sensor_y, marker="v", s=42, color="#475569", label="Sensor node", zorder=4)
        for sensor_node in sensor_nodes:
            ax.axvline(sensor_node, color="#94a3b8", linewidth=0.7, alpha=0.22)
    ax.axhline(0.0, color="#6b7280", linewidth=0.9)
    ax.set_xlabel("Node index")
    ax.set_ylabel("Leak rate estimate")
    ax.set_title(title)
    ax.grid(alpha=0.25)
    ax.legend()
    fig.tight_layout()
    fig.savefig(output_path, dpi=220)
    plt.close(fig)


def run(args: argparse.Namespace) -> None:
    scenario_dir = Path(args.scenario_dir)
    results_dir = Path(args.results_dir)
    output_dir = Path(args.output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    test_df = pd.read_csv(scenario_dir / "test.csv")
    x_true, _ = extract_matrix(test_df, "leak")
    y_test, sensor_nodes = extract_matrix(test_df, "head_noisy")
    A = np.load(scenario_dir / "sensitivity_A.npy")
    if args.sensor_preprocess == "demean":
        A, y_test = demean_sensor_space(A, y_test)

    node_predictions = pd.read_csv(results_dir / "node_predictions.csv")
    sample_df = cast(pd.DataFrame, node_predictions.loc[node_predictions["sample"] == args.sample]).sort_values(by="node")

    lasso = sample_df["lasso_pred"].to_numpy(dtype=float)
    ridge = sample_df["ridge_pred"].to_numpy(dtype=float)
    ls = single_node_least_squares(A, y_test[args.sample])
    truth = x_true[args.sample]

    plot_one(truth, lasso, "LASSO reconstruction", output_dir / "lasso_reconstruction.png", "#2563eb", "s", sensor_nodes)
    plot_one(truth, ridge, "Ridge reconstruction", output_dir / "ridge_reconstruction.png", "#dc2626", "^", sensor_nodes)
    plot_one(
        truth,
        ls,
        "Single-node least-squares reconstruction",
        output_dir / "least_squares_reconstruction.png",
        "#059669",
        "D",
        sensor_nodes,
    )

    print(f"Wrote {output_dir / 'lasso_reconstruction.png'}")
    print(f"Wrote {output_dir / 'ridge_reconstruction.png'}")
    print(f"Wrote {output_dir / 'least_squares_reconstruction.png'}")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Plot LASSO, Ridge, and LS reconstruction PNGs")
    parser.add_argument("--scenario-dir", required=True)
    parser.add_argument("--results-dir", required=True)
    parser.add_argument("--output-dir", required=True)
    parser.add_argument("--sample", type=int, default=0)
    parser.add_argument("--sensor-preprocess", choices=["none", "demean"], default="none")
    return parser.parse_args()


if __name__ == "__main__":
    run(parse_args())
