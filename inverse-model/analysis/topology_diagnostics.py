"""Topology-aware identifiability diagnostics for inverse leak reconstruction."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, Iterable, cast

import matplotlib.pyplot as plt
from matplotlib.axes import Axes
import numpy as np
import pandas as pd


@dataclass
class TopologyDiagnostics:
    rank_tol: float = 1e-10

    def compute(self, A: np.ndarray, ridge_lambda: float = 0.0) -> Dict[str, np.ndarray | float | int]:
        u, s, vt = np.linalg.svd(A, full_matrices=False)
        rank = int(np.sum(s > self.rank_tol * (s[0] if s.size else 1.0)))
        cond = float(np.linalg.cond(A))

        num_nodes = A.shape[1]
        ata_reg_inv = np.linalg.pinv(A.T @ A + ridge_lambda * np.eye(num_nodes))
        hat = A @ ata_reg_inv @ A.T
        edf = float(np.trace(hat))

        norms = np.linalg.norm(A, axis=0, keepdims=True) + 1e-12
        A_norm = A / norms
        corr = A_norm.T @ A_norm

        return {
            "rank": rank,
            "condition_number": cond,
            "effective_degrees_of_freedom": edf,
            "column_correlation": corr,
            "singular_values": s,
            "u": u,
            "vt": vt,
        }

    def indistinguishable_pairs(
        self,
        corr: np.ndarray,
        threshold: float = 0.98,
    ) -> pd.DataFrame:
        rows = []
        n = corr.shape[0]
        for i in range(n):
            for j in range(i + 1, n):
                value = float(corr[i, j])
                if abs(value) >= threshold:
                    rows.append({"node_i": i, "node_j": j, "correlation": value})
        return pd.DataFrame(rows)

    def rank_vs_sensors(self, A_by_sensor_count: Dict[int, np.ndarray]) -> pd.DataFrame:
        rows = []
        for sensor_count, A_sub in sorted(A_by_sensor_count.items()):
            s = np.linalg.svd(A_sub, compute_uv=False)
            rank = int(np.sum(s > self.rank_tol * (s[0] if s.size else 1.0)))
            rows.append(
                {
                    "sensor_count": int(sensor_count),
                    "rank": rank,
                    "condition_number": float(np.linalg.cond(A_sub)),
                }
            )
        return pd.DataFrame(rows)

    @staticmethod
    def plot_singular_decay(singular_values: np.ndarray, out_file: str) -> None:
        plt.figure(figsize=(7.5, 4.5))
        plt.plot(np.arange(1, len(singular_values) + 1), singular_values, marker="o", linewidth=1.5)
        plt.yscale("log")
        plt.xlabel("Index")
        plt.ylabel("Singular Value")
        plt.title("Singular Value Decay")
        plt.grid(alpha=0.3, which="both")
        plt.tight_layout()
        plt.savefig(out_file, dpi=220)
        plt.close()

    @staticmethod
    def plot_column_correlation(corr: np.ndarray, out_file: str) -> None:
        plt.figure(figsize=(6.5, 5.5))
        image = plt.imshow(corr, cmap="coolwarm", vmin=-1.0, vmax=1.0)
        plt.colorbar(image, label="Correlation")
        plt.xlabel("Node")
        plt.ylabel("Node")
        plt.title("Column Correlation of Sensitivity Matrix")
        plt.tight_layout()
        plt.savefig(out_file, dpi=220)
        plt.close()

    @staticmethod
    def plot_rank_vs_sensors(rank_df: pd.DataFrame, out_file: str) -> None:
        fig, axes = plt.subplots(1, 2, figsize=(10, 4.5))
        if isinstance(axes, np.ndarray):
            ax_rank = cast(Axes, axes.flat[0])
            ax_cond = cast(Axes, axes.flat[1])
        else:
            # Defensive fallback for static typing; plt.subplots(1,2) should return ndarray.
            ax_rank = cast(Axes, axes)
            ax_cond = cast(Axes, axes)

        ax_rank.plot(rank_df["sensor_count"], rank_df["rank"], marker="o")
        ax_rank.set_xlabel("Sensor Count")
        ax_rank.set_ylabel("Rank")
        ax_rank.set_title("Rank vs Sensors")
        ax_rank.grid(alpha=0.3)

        ax_cond.plot(rank_df["sensor_count"], rank_df["condition_number"], marker="s")
        ax_cond.set_xlabel("Sensor Count")
        ax_cond.set_ylabel("Condition Number")
        ax_cond.set_yscale("log")
        ax_cond.set_title("Conditioning vs Sensors")
        ax_cond.grid(alpha=0.3, which="both")

        plt.tight_layout()
        plt.savefig(out_file, dpi=220)
        plt.close()
