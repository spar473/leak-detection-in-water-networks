#!/usr/bin/env python3
"""Evaluate localisation robustness under measurement noise and demand perturbation."""

from __future__ import annotations

import argparse
import os
import re
import sys
from pathlib import Path

os.environ.setdefault("MPLCONFIGDIR", "/tmp/p4p-matplotlib-cache")
os.environ.setdefault("XDG_CACHE_HOME", "/tmp/p4p-cache")

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd


ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "scripts") not in sys.path:
    sys.path.insert(0, str(ROOT / "scripts"))

from research_pipeline.research_analysis import (  # noqa: E402
    coordinate_arrays_from_network,
    load_network_graph,
    load_scenario_arrays,
    prediction_metrics,
    read_json_optional,
)
from research_pipeline.sensor_placement import solve_sensor_model  # noqa: E402


DEFAULT_OUTPUT_DIR = ROOT / "results" / "current" / "robustness" / "n45_sensors12"
SUPPORTED_MODELS = {"nnls", "positive_ridge", "ridge_positive", "ridge", "lasso", "ols_pinv_raw", "ols_pinv_clipped"}


def parse_tokens(values: list[str] | None, default: list[str]) -> list[str]:
    if not values:
        return default
    out: list[str] = []
    for value in values:
        out.extend(item.strip() for item in str(value).split(",") if item.strip())
    return out


def parse_float_tokens(values: list[str] | None, default: list[float]) -> list[float]:
    return [float(value) for value in parse_tokens(values, [str(item) for item in default])]


def supported_model(model: str) -> bool:
    name = str(model).strip().lower()
    return name in SUPPORTED_MODELS or bool(re.fullmatch(r"tsvd_k\d+_clipped", name))


def filter_models(models: list[str]) -> tuple[list[str], list[str]]:
    available = [model for model in models if supported_model(model)]
    missing = [model for model in models if not supported_model(model)]
    return available, missing


def measurement_mode(noise_level: float, demand_level: float) -> str:
    if noise_level == 0.0 and demand_level == 0.0:
        return "clean"
    if demand_level > 0.0 and noise_level > 0.0:
        return "demand_perturbed_plus_noise"
    if demand_level > 0.0:
        return "demand_perturbed"
    return "scenario_noisy"


def perturbed_measurements(
    x_true: np.ndarray,
    A: np.ndarray,
    noise_level: float,
    demand_level: float,
    rng: np.random.Generator,
) -> np.ndarray:
    x_measurement = np.asarray(x_true, dtype=float).copy()
    if demand_level > 0.0:
        multipliers = rng.normal(loc=1.0, scale=float(demand_level), size=x_measurement.shape)
        multipliers = np.clip(multipliers, 0.0, None)
        x_measurement = np.where(x_measurement > 1e-12, x_measurement * multipliers, 0.0)
    y = x_measurement @ A.T
    if noise_level > 0.0:
        scale = np.maximum(np.std(y, axis=1, keepdims=True), 1e-12)
        y = y + rng.normal(loc=0.0, scale=float(noise_level) * scale, size=y.shape)
    return y


def metric_row(
    dataset: str,
    model: str,
    mode: str,
    noise_level: float,
    demand_level: float,
    repeat: int,
    seed: int,
    metrics: dict[str, float],
    solver_status: str = "ok",
    solver_error: str = "",
) -> dict[str, object]:
    return {
        "dataset": dataset,
        "model": model,
        "solver_status": solver_status,
        "solver_error": solver_error,
        "measurement_mode": mode,
        "noise_level": float(noise_level),
        "demand_perturbation_level": float(demand_level),
        "repeat": int(repeat),
        "seed": int(seed),
        "mean_graph_error": float(metrics.get("mean_graph_distance", np.nan)),
        "median_graph_error": float(metrics.get("median_graph_distance", np.nan)),
        "within_1_hop_accuracy": float(metrics.get("within_1_hop_accuracy", np.nan)),
        "within_2_hop_accuracy": float(metrics.get("within_2_hop_accuracy", np.nan)),
        "within_3_hop_accuracy": float(metrics.get("within_3_hop_accuracy", np.nan)),
        "top_1_accuracy": float(metrics.get("top_1_accuracy", np.nan)),
        "top_3_accuracy": float(metrics.get("top_3_accuracy", np.nan)),
        "top_5_accuracy": float(metrics.get("top_5_accuracy", np.nan)),
        "mean_geographic_error_m": float(metrics.get("mean_geographic_error_m", np.nan)),
        "residual_norm": float(metrics.get("residual_norm", np.nan)),
        "sparsity": float(metrics.get("sparsity_pred", np.nan)),
        "ambiguity_top1": float(metrics.get("ambiguity_top1", np.nan)),
        "ambiguity_top3": float(metrics.get("ambiguity_top3", np.nan)),
        "ambiguity_top5": float(metrics.get("ambiguity_top5", np.nan)),
    }


def summarize(rows: pd.DataFrame) -> pd.DataFrame:
    group_cols = ["dataset", "model", "measurement_mode", "noise_level", "demand_perturbation_level"]
    metric_cols = [
        "mean_graph_error",
        "median_graph_error",
        "within_1_hop_accuracy",
        "within_2_hop_accuracy",
        "within_3_hop_accuracy",
        "top_1_accuracy",
        "top_3_accuracy",
        "top_5_accuracy",
        "mean_geographic_error_m",
        "residual_norm",
        "sparsity",
        "ambiguity_top1",
        "ambiguity_top3",
        "ambiguity_top5",
    ]
    return rows.groupby(group_cols, as_index=False)[metric_cols].mean(numeric_only=True)


def save_line_plot(data: pd.DataFrame, x_col: str, y_col: str, path: Path, title: str, xlabel: str, ylabel: str) -> Path | None:
    if data.empty:
        return None
    plt.figure(figsize=(7.8, 4.8))
    for model, sub in data.groupby("model"):
        sub = sub.sort_values(x_col)
        plt.plot(sub[x_col], sub[y_col], marker="o", linewidth=1.7, label=model)
    plt.title(title)
    plt.xlabel(xlabel)
    plt.ylabel(ylabel)
    plt.grid(alpha=0.3)
    plt.legend(frameon=False, fontsize=8)
    plt.tight_layout()
    plt.savefig(path, dpi=220)
    plt.close()
    return path


def write_plots(summary: pd.DataFrame, output_dir: Path) -> list[Path]:
    paths: list[Path] = []
    noise_only = summary[summary["demand_perturbation_level"] == 0.0].copy()
    demand_only = summary[summary["noise_level"] == 0.0].copy()
    for result in [
        save_line_plot(
            noise_only,
            "noise_level",
            "mean_graph_error",
            output_dir / "noise_vs_graph_error.png",
            "Measurement Noise vs Graph Error",
            "Noise level",
            "Mean graph error (hops)",
        ),
        save_line_plot(
            demand_only,
            "demand_perturbation_level",
            "mean_graph_error",
            output_dir / "demand_perturbation_vs_graph_error.png",
            "Demand Perturbation vs Graph Error",
            "Demand perturbation level",
            "Mean graph error (hops)",
        ),
        save_line_plot(
            noise_only,
            "noise_level",
            "within_2_hop_accuracy",
            output_dir / "noise_vs_within_2_hop.png",
            "Measurement Noise vs Within-2-Hop Success",
            "Noise level",
            "Within-2-hop accuracy",
        ),
    ]:
        if result is not None:
            paths.append(result)
    return paths


def write_report(
    output_dir: Path,
    args: argparse.Namespace,
    rows: pd.DataFrame,
    summary: pd.DataFrame,
    plots: list[Path],
    missing_models: list[str],
) -> Path:
    path = output_dir / "robustness_summary.md"
    best = summary.sort_values(["mean_graph_error", "within_2_hop_accuracy"], ascending=[True, False]).head(1)
    failed_rows = rows[rows.get("solver_status", "ok") != "ok"] if "solver_status" in rows.columns else rows.iloc[0:0]
    lines = [
        "# Robustness Experiment",
        "",
        "This experiment evaluates the current scenario sensitivity matrix under synthetic measurement noise and a reduced demand-perturbation mode.",
        "",
        f"- Network: `{args.network}`.",
        f"- Scenario directory: `{args.scenario_dir}`.",
        f"- Rows: `{len(rows)}`.",
        f"- Summary rows: `{len(summary)}`.",
        f"- Seed: `{args.seed}`.",
        f"- Repeats per setting: `{args.repeats}`.",
        f"- Solver failure rows: `{len(failed_rows)}`.",
    ]
    if missing_models:
        lines.append(f"- Skipped unsupported models: `{', '.join(missing_models)}`.")
    if not best.empty:
        row = best.iloc[0]
        if np.isfinite(float(row["mean_graph_error"])):
            lines.append(
                f"- Best mean graph error row: `{row['model']}` `{row['measurement_mode']}` noise `{row['noise_level']}` demand `{row['demand_perturbation_level']}` at `{row['mean_graph_error']:.3f}` hops."
            )
    if not failed_rows.empty:
        failed_models = ", ".join(sorted(set(failed_rows["model"].astype(str))))
        lines.append(f"- Models with at least one failed setting: `{failed_models}`.")
    lines.extend(
        [
            "",
            "## Outputs",
            "",
            "- `robustness_rows.csv`: one row per model, perturbation setting, and repeat.",
            "- `robustness_summary.csv`: mean metrics by model and perturbation setting.",
        ]
    )
    for plot in plots:
        lines.append(f"- `{plot.name}`.")
    lines.extend(
        [
            "",
            "## Limitations",
            "",
            "Demand perturbation is implemented as a reduced leak-magnitude perturbation in the measurement generator. It does not recompute the hydraulic baseline or sensitivity matrix `A`; use it as a model-mismatch stress test, not as a full demand-uncertainty hydraulic rerun.",
            "Rows with both nonzero noise and demand perturbation use `measurement_mode=demand_perturbed_plus_noise`.",
        ]
    )
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return path


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.ArgumentDefaultsHelpFormatter)
    parser.add_argument("--network", type=Path, required=True)
    parser.add_argument("--scenario-dir", type=Path, required=True)
    parser.add_argument("--models", nargs="+", default=["nnls", "positive_ridge", "ridge", "lasso"])
    parser.add_argument("--noise-levels", nargs="+", default=["0", "0.001", "0.005", "0.01", "0.02"])
    parser.add_argument("--demand-perturbation-levels", nargs="+", default=["0", "0.05", "0.10", "0.20"])
    parser.add_argument("--repeats", type=int, default=1)
    parser.add_argument("--seed", type=int, default=20260606)
    parser.add_argument("--ridge-alpha", type=float, default=1e-3)
    parser.add_argument("--lasso-alpha", type=float, default=1e-5)
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT_DIR)
    parser.add_argument("--no-plots", action="store_true")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    args.output_dir.mkdir(parents=True, exist_ok=True)
    requested_models = parse_tokens(args.models, [])
    models, missing_models = filter_models(requested_models)
    if not models:
        raise ValueError("No supported models were requested.")
    noise_levels = parse_float_tokens(args.noise_levels, [0.0, 0.001, 0.005, 0.01, 0.02])
    demand_levels = parse_float_tokens(args.demand_perturbation_levels, [0.0, 0.05, 0.10, 0.20])

    network_raw, graph, _, _ = load_network_graph(args.network)
    A = np.load(args.scenario_dir / "sensitivity_A.npy")
    metadata = read_json_optional(args.scenario_dir / "metadata.json")
    _, x_true, _, node_ids, _, _ = load_scenario_arrays(args.scenario_dir / "test.csv", A, metadata)
    coordinates, geographic_coordinates = coordinate_arrays_from_network(network_raw, node_ids)
    dataset = args.network.parent.name

    rows: list[dict[str, object]] = []
    for repeat in range(max(1, int(args.repeats))):
        for noise_level in noise_levels:
            for demand_level in demand_levels:
                mode = measurement_mode(noise_level, demand_level)
                rng = np.random.default_rng(args.seed + repeat * 1000003 + int(noise_level * 1e9) + int(demand_level * 1e6))
                y = perturbed_measurements(x_true, A, noise_level, demand_level, rng)
                for model in models:
                    try:
                        pred = solve_sensor_model(A, y, model, args.ridge_alpha, args.lasso_alpha)
                        metrics = prediction_metrics(
                            x_true,
                            pred,
                            A,
                            y,
                            top_ks=(1, 3, 5),
                            graph=graph,
                            coordinates=coordinates,
                            geographic_coordinates=geographic_coordinates,
                            node_ids=node_ids,
                        )
                        rows.append(metric_row(dataset, model, mode, noise_level, demand_level, repeat, args.seed, metrics))
                    except Exception as exc:
                        rows.append(
                            metric_row(
                                dataset,
                                model,
                                mode,
                                noise_level,
                                demand_level,
                                repeat,
                                args.seed,
                                {},
                                solver_status="failed",
                                solver_error=str(exc),
                            )
                        )

    row_df = pd.DataFrame(rows)
    summary = summarize(row_df)
    row_df.to_csv(args.output_dir / "robustness_rows.csv", index=False)
    summary.to_csv(args.output_dir / "robustness_summary.csv", index=False)
    plots = [] if args.no_plots else write_plots(summary, args.output_dir)
    report = write_report(args.output_dir, args, row_df, summary, plots, missing_models)
    print(f"Wrote robustness outputs to {args.output_dir}")
    print(f"Report: {report}")


if __name__ == "__main__":
    main()
