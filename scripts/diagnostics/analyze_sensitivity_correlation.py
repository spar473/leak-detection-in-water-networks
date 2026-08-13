#!/usr/bin/env python3
"""Analyse sensitivity-column correlations for leak identifiability."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import matplotlib
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

matplotlib.use("Agg")


ROOT = Path(__file__).resolve().parents[2]


def safe_column_correlation(A: np.ndarray) -> np.ndarray:
    """Return absolute cosine similarity between sensitivity columns."""
    norms = np.linalg.norm(A, axis=0)
    safe_norms = np.where(norms > 1e-20, norms, 1.0)
    normalized = A / safe_norms
    corr = np.abs(normalized.T @ normalized)
    np.fill_diagonal(corr, 1.0)
    return corr


def preprocess_sensitivity(A: np.ndarray, method: str) -> np.ndarray:
    """Apply the same sensor-space transform used before inverse fitting."""
    if method == "none":
        return A
    if method == "demean":
        return A - A.mean(axis=0, keepdims=True)
    raise ValueError(f"Unknown preprocessing method: {method}")


def summarize_correlation(corr: np.ndarray, top_k: int = 5) -> dict[str, float]:
    off_diag = corr[~np.eye(corr.shape[0], dtype=bool)]
    per_node_max = np.max(corr - np.eye(corr.shape[0]), axis=1)
    return {
        "num_nodes": int(corr.shape[0]),
        "mean_abs_corr_offdiag": float(np.mean(off_diag)),
        "median_abs_corr_offdiag": float(np.median(off_diag)),
        "p90_abs_corr_offdiag": float(np.quantile(off_diag, 0.90)),
        "p95_abs_corr_offdiag": float(np.quantile(off_diag, 0.95)),
        "p99_abs_corr_offdiag": float(np.quantile(off_diag, 0.99)),
        "max_abs_corr_offdiag": float(np.max(off_diag)),
        "mean_nearest_neighbor_corr": float(np.mean(per_node_max)),
        "nodes_with_neighbor_corr_ge_0_99": int(np.sum(per_node_max >= 0.99)),
        "nodes_with_neighbor_corr_ge_0_999": int(np.sum(per_node_max >= 0.999)),
        "top_k": int(top_k),
    }


def summarize_matrix_rank(A: np.ndarray) -> tuple[dict[str, float], np.ndarray]:
    """Return rank/conditioning diagnostics and singular values for A."""
    singular_values = np.linalg.svd(A, compute_uv=False)
    positive = singular_values[singular_values > 1e-12]
    rank = int(np.linalg.matrix_rank(A, tol=1e-12))
    if positive.size == 0:
        condition_number = float("inf")
        effective_rank = 0.0
    else:
        condition_number = float(singular_values[0] / positive[-1])
        weights = positive / positive.sum()
        effective_rank = float(np.exp(-np.sum(weights * np.log(weights))))

    summary = {
        "matrix_rows_sensors": int(A.shape[0]),
        "matrix_cols_candidate_nodes": int(A.shape[1]),
        "matrix_rank": rank,
        "nullity_candidate_space": int(A.shape[1] - rank),
        "condition_number_nonzero_singulars": condition_number,
        "largest_singular_value": float(singular_values[0]) if singular_values.size else 0.0,
        "smallest_singular_value": float(singular_values[-1]) if singular_values.size else 0.0,
        "effective_rank_entropy": effective_rank,
    }
    return summary, singular_values


def top_correlated_pairs(corr: np.ndarray, top_k: int) -> pd.DataFrame:
    rows = []
    for i in range(corr.shape[0]):
        for j in range(i + 1, corr.shape[1]):
            rows.append({"node_i": i, "node_j": j, "abs_corr": float(corr[i, j])})
    return pd.DataFrame(rows).sort_values("abs_corr", ascending=False).head(top_k)


def plot_heatmap(corr: np.ndarray, output_path: Path, title: str) -> None:
    fig_size = max(7.0, min(12.0, corr.shape[0] * 0.28))
    fig, ax = plt.subplots(figsize=(fig_size, fig_size * 0.86))
    image = ax.imshow(corr, cmap="magma", vmin=0.0, vmax=1.0, interpolation="nearest")
    cbar = fig.colorbar(image, ax=ax, fraction=0.046, pad=0.04)
    cbar.set_label("|cosine similarity| between A columns")
    ax.set_title(title)
    ax.set_xlabel("Leak node")
    ax.set_ylabel("Leak node")

    tick_step = max(1, corr.shape[0] // 12)
    ticks = np.arange(0, corr.shape[0], tick_step)
    ax.set_xticks(ticks)
    ax.set_yticks(ticks)
    ax.set_xticklabels(ticks)
    ax.set_yticklabels(ticks)
    fig.tight_layout()
    fig.savefig(output_path, dpi=220)
    plt.close(fig)


def plot_singular_values(singular_values: np.ndarray, output_path: Path, title: str) -> None:
    fig, ax = plt.subplots(figsize=(8.0, 4.8))
    indices = np.arange(1, len(singular_values) + 1)
    ax.plot(indices, singular_values, marker="o", linewidth=1.8, markersize=4.0)
    ax.set_yscale("log")
    ax.set_xlabel("Singular value index")
    ax.set_ylabel("Singular value")
    ax.set_title(title)
    ax.grid(True, alpha=0.28)
    fig.tight_layout()
    fig.savefig(output_path, dpi=220)
    plt.close(fig)


def analyze_one(scenario_dir: Path, output_dir: Path, top_k: int, preprocess: str) -> dict:
    a_path = scenario_dir / "sensitivity_A.npy"
    if not a_path.exists():
        raise FileNotFoundError(f"Missing sensitivity matrix: {a_path}")

    A = preprocess_sensitivity(np.load(a_path), preprocess)
    corr = safe_column_correlation(A)
    output_dir.mkdir(parents=True, exist_ok=True)

    summary: dict[str, object] = {}
    summary.update(summarize_correlation(corr, top_k=top_k))
    rank_summary, singular_values = summarize_matrix_rank(A)
    summary.update(rank_summary)
    summary.update(
        {
            "scenario_dir": str(scenario_dir),
            "output_dir": str(output_dir),
            "num_sensors": int(A.shape[0]),
            "preprocess": preprocess,
        }
    )
    pairs = top_correlated_pairs(corr, top_k=top_k)

    pd.DataFrame([summary]).to_csv(output_dir / "sensitivity_correlation_summary.csv", index=False)
    pairs.to_csv(output_dir / "top_correlated_node_pairs.csv", index=False)
    pd.DataFrame(
        {
            "index": np.arange(1, len(singular_values) + 1),
            "singular_value": singular_values,
        }
    ).to_csv(output_dir / "sensitivity_singular_values.csv", index=False)
    np.save(output_dir / "sensitivity_column_correlation.npy", corr)
    pd.DataFrame(corr).to_csv(output_dir / "sensitivity_column_correlation.csv", index=False)
    plot_heatmap(
        corr,
        output_dir / "sensitivity_column_correlation_heatmap.png",
        f"Sensitivity column correlation ({A.shape[0]} sensors, {preprocess})",
    )
    plot_singular_values(
        singular_values,
        output_dir / "sensitivity_singular_values.png",
        f"Sensitivity singular values ({A.shape[0]} sensors, {preprocess})",
    )
    (output_dir / "sensitivity_correlation_summary.json").write_text(
        json.dumps(summary, indent=2) + "\n",
        encoding="utf-8",
    )
    return summary


def find_scenario_dirs(root: Path) -> list[Path]:
    if (root / "sensitivity_A.npy").exists():
        return [root]
    return sorted(path.parent for path in root.rglob("sensitivity_A.npy"))


def run(args: argparse.Namespace) -> None:
    scenario_root = Path(args.scenario_dir)
    output_root = Path(args.output_dir)
    scenario_dirs = find_scenario_dirs(scenario_root)
    if not scenario_dirs:
        raise FileNotFoundError(f"No sensitivity_A.npy files found under {scenario_root}")

    summaries = []
    for scenario_dir in scenario_dirs:
        if len(scenario_dirs) == 1:
            out_dir = output_root
        else:
            label = scenario_dir.parent.name if scenario_dir.name == "scenario" else scenario_dir.name
            out_dir = output_root / label
        print(f"Analysing {scenario_dir}")
        summaries.append(analyze_one(scenario_dir, out_dir, args.top_pairs, args.preprocess))

    output_root.mkdir(parents=True, exist_ok=True)
    combined = pd.DataFrame(summaries).sort_values(["num_sensors", "scenario_dir"])
    combined.to_csv(output_root / "sensitivity_correlation_combined.csv", index=False)
    print(f"Combined summary: {output_root / 'sensitivity_correlation_combined.csv'}")
    print(
        combined[
            [
                "num_sensors",
                "mean_abs_corr_offdiag",
                "p95_abs_corr_offdiag",
                "max_abs_corr_offdiag",
                "nodes_with_neighbor_corr_ge_0_99",
                "nodes_with_neighbor_corr_ge_0_999",
                "matrix_rank",
                "nullity_candidate_space",
                "effective_rank_entropy",
            ]
        ].to_string(index=False)
    )


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Analyse sensitivity-column correlations")
    parser.add_argument(
        "--scenario-dir",
        type=str,
        default=str(ROOT / "data" / "core_nodal" / "scenario"),
        help="Scenario directory, or root containing many scenario directories",
    )
    parser.add_argument(
        "--output-dir",
        type=str,
        default=str(ROOT / "results" / "sensitivity_correlation"),
    )
    parser.add_argument("--top-pairs", type=int, default=20)
    parser.add_argument(
        "--preprocess",
        choices=["none", "demean"],
        default="none",
        help="Optional transform to apply to A columns before computing correlation",
    )
    return parser.parse_args()


if __name__ == "__main__":
    run(parse_args())
