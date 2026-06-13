"""Unified lambda sweep analysis for LASSO and Ridge models."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Dict, Iterable

import matplotlib.pyplot as plt
from matplotlib.animation import FuncAnimation, PillowWriter
import numpy as np
import pandas as pd

from metrics import LeakLocalizationMetrics
from solvers import LassoSolver, RidgeSolver


@dataclass
class LambdaSweepRunner:
    lambda_grid: np.ndarray
    top_k: int = 3
    threshold: float = 1e-6

    def _build_solver(self, model_name: str):
        lower = model_name.lower()
        if lower == "lasso":
            return LassoSolver(verbose=0)
        if lower == "ridge":
            return RidgeSolver(verbose=0, use_closed_form=True)
        raise ValueError(f"Unsupported model for sweep: {model_name}")

    def run(
        self,
        model_name: str,
        A: np.ndarray,
        y_train: np.ndarray,
        x_eval: np.ndarray,
        y_eval: np.ndarray,
        true_measurements: np.ndarray | None = None,
    ) -> tuple[pd.DataFrame, dict[float, np.ndarray]]:
        """Compute lambda-wise diagnostics and predictions."""
        solver = self._build_solver(model_name)
        solver.fit(A, y_train)

        rows = []
        predictions: dict[float, np.ndarray] = {}

        y_true = true_measurements if true_measurements is not None else y_eval

        for lambda_ in self.lambda_grid:
            lam = float(lambda_)
            x_hat = solver.solve_with_lambda(A, y_eval, lam)
            predictions[lam] = x_hat

            residual = y_eval - x_hat @ A.T
            residual_norm = float(np.mean(np.linalg.norm(residual, axis=1)))

            if model_name.lower() == "lasso":
                solution_norm = float(np.mean(np.sum(np.abs(x_hat), axis=1)))
            else:
                solution_norm = float(np.mean(np.linalg.norm(x_hat, axis=1)))

            metrics = LeakLocalizationMetrics.all_metrics(x_eval, x_hat, A, y_true=y_true)
            sparsity = float(np.mean(np.sum(np.abs(x_hat) > self.threshold, axis=1) / x_hat.shape[1]))
            topk = float(LeakLocalizationMetrics.top_k_accuracy(x_eval, x_hat, k=self.top_k))

            rows.append(
                {
                    "model": model_name.lower(),
                    "lambda": lam,
                    "residual_norm": residual_norm,
                    "solution_norm": solution_norm,
                    "sparsity": sparsity,
                    "nrmse": float(metrics["nrmse"]),
                    "topk_accuracy": topk,
                    "l2_error": float(metrics["l2_error"]),
                }
            )

        return pd.DataFrame(rows), predictions

    @staticmethod
    def select_lcurve_corner(df: pd.DataFrame) -> float:
        """Heuristic corner detection using max distance from chord in log-log space."""
        x = np.log10(np.maximum(np.asarray(df["solution_norm"], dtype=float), 1e-20))
        y = np.log10(np.maximum(np.asarray(df["residual_norm"], dtype=float), 1e-20))
        p0 = np.array([x[0], y[0]])
        p1 = np.array([x[-1], y[-1]])
        line = p1 - p0
        denom = np.linalg.norm(line) + 1e-12

        distances = []
        for px, py in zip(x, y):
            point = np.array([px, py])
            area = abs(np.cross(line, point - p0))
            distances.append(float(area / denom))
        idx = int(np.argmax(distances))
        return float(df.iloc[idx]["lambda"])

    @staticmethod
    def plot_lcurve(df: pd.DataFrame, out_file: Path, lambda_opt: float | None = None) -> None:
        plt.figure(figsize=(6.8, 5.2))
        plt.plot(df["solution_norm"], df["residual_norm"], marker="o", linewidth=1.5)
        plt.xscale("log")
        plt.yscale("log")
        plt.xlabel("Solution Norm")
        plt.ylabel("Residual Norm")
        plt.title("L-curve")
        plt.grid(alpha=0.3, which="both")
        if lambda_opt is not None:
            row = df.iloc[(df["lambda"] - lambda_opt).abs().argsort().iloc[0]]
            plt.scatter([row["solution_norm"]], [row["residual_norm"]], c="red", s=70, label=f"opt lambda={lambda_opt:.2e}")
            plt.legend()
        plt.tight_layout()
        plt.savefig(out_file, dpi=220)
        plt.close()

    @staticmethod
    def plot_metrics_vs_lambda(df: pd.DataFrame, out_file: Path) -> None:
        fig, axes = plt.subplots(1, 3, figsize=(13, 4.2))

        axes[0].plot(df["lambda"], df["nrmse"], marker="o")
        axes[0].set_xscale("log")
        axes[0].set_title("NRMSE vs lambda")
        axes[0].set_xlabel("lambda")
        axes[0].set_ylabel("NRMSE")
        axes[0].grid(alpha=0.3)

        axes[1].plot(df["lambda"], df["topk_accuracy"], marker="s")
        axes[1].set_xscale("log")
        axes[1].set_title("Top-k Accuracy vs lambda")
        axes[1].set_xlabel("lambda")
        axes[1].set_ylabel("Top-k Accuracy")
        axes[1].grid(alpha=0.3)

        axes[2].plot(df["lambda"], df["sparsity"], marker="^")
        axes[2].set_xscale("log")
        axes[2].set_title("Sparsity vs lambda")
        axes[2].set_xlabel("lambda")
        axes[2].set_ylabel("Fraction Non-zero")
        axes[2].grid(alpha=0.3)

        plt.tight_layout()
        plt.savefig(out_file, dpi=220)
        plt.close()

    @staticmethod
    def save_animation(
        predictions: dict[float, np.ndarray],
        out_file: Path,
        fps: int = 2,
        cmap: str = "viridis",
    ) -> None:
        if not predictions:
            return

        lambdas = sorted(predictions.keys())
        stack = np.stack([predictions[lam] for lam in lambdas], axis=0)
        vmin = float(np.min(stack))
        vmax = float(np.max(stack))

        fig, ax = plt.subplots(figsize=(9, 4.2))
        image = ax.imshow(stack[0], aspect="auto", cmap=cmap, vmin=vmin, vmax=vmax)
        title = ax.set_title(f"lambda={lambdas[0]:.2e}")
        ax.set_xlabel("Node")
        ax.set_ylabel("Scenario")
        fig.colorbar(image, ax=ax, label="Predicted Leak")

        def update(frame_idx: int):
            image.set_data(stack[frame_idx])
            title.set_text(f"lambda={lambdas[frame_idx]:.2e}")
            return (image, title)

        animation = FuncAnimation(fig, update, frames=len(lambdas), interval=600, blit=False)
        writer = PillowWriter(fps=fps)
        animation.save(str(out_file), writer=writer)
        plt.close(fig)
