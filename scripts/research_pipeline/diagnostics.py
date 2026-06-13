"""Ill-posedness diagnostics for sensitivity matrices."""

from __future__ import annotations

from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd


def entropy_effective_rank(singular_values: np.ndarray) -> float:
    """Entropy effective rank from normalised singular values."""
    singular_values = np.asarray(singular_values, dtype=float)
    if singular_values.size == 0:
        return 0.0
    weights = singular_values / (np.sum(singular_values) + 1e-30)
    entropy = -float(np.sum(weights * np.log(weights + 1e-30)))
    return float(np.exp(entropy))


def matrix_diagnostics(A: np.ndarray, case_id: str, sensor_count: int, noise_level: float) -> dict[str, object]:
    """Compute rank, singular values, conditioning, and problem type."""
    singular_values = np.linalg.svd(A, compute_uv=False)
    rank = int(np.linalg.matrix_rank(A))
    cond = float(np.linalg.cond(A))
    m, n = A.shape
    effective = int(np.sum(singular_values / (singular_values[0] if singular_values.size else 1.0) > 1e-3))
    entropy_rank = entropy_effective_rank(singular_values)
    if m < n:
        problem_type = "underdetermined"
    elif m > n:
        problem_type = "overdetermined"
    else:
        problem_type = "square"
    if rank < min(m, n):
        problem_type += "_rank_deficient"

    return {
        "case_id": case_id,
        "sensor_count": int(sensor_count),
        "noise_level": float(noise_level),
        "num_measurements": int(m),
        "num_unknowns": int(n),
        "rank": rank,
        "condition_number": cond,
        "effective_identifiable_parameters": effective,
        "effective_rank_entropy": entropy_rank,
        "problem_type": problem_type,
        "singular_values": singular_values,
    }


def plot_singular_values(singular_values: np.ndarray, out_path: Path, title: str) -> None:
    """Plot singular value decay on a log scale."""
    plt.figure(figsize=(7.2, 4.6))
    plt.plot(np.arange(1, len(singular_values) + 1), singular_values, marker="o", linewidth=1.4)
    plt.yscale("log")
    plt.xlabel("Index")
    plt.ylabel("Singular value")
    plt.title(title)
    plt.grid(alpha=0.3, which="both")
    plt.tight_layout()
    plt.savefig(out_path, dpi=220)
    plt.close()


def plot_l_curve(l_curve_df: pd.DataFrame, out_path: Path, title: str) -> None:
    """Plot residual norm versus Ridge solution norm."""
    plt.figure(figsize=(6.2, 5.0))
    plt.plot(l_curve_df["residual_norm"], l_curve_df["solution_norm"], marker="o", linewidth=1.2)
    for _, row in l_curve_df.iloc[:: max(1, len(l_curve_df) // 6)].iterrows():
        plt.annotate(f"{row['lambda']:.0e}", (row["residual_norm"], row["solution_norm"]), fontsize=7)
    plt.xscale("log")
    plt.yscale("log")
    plt.xlabel("Residual norm")
    plt.ylabel("Solution norm")
    plt.title(title)
    plt.grid(alpha=0.3, which="both")
    plt.tight_layout()
    plt.savefig(out_path, dpi=220)
    plt.close()
