#!/usr/bin/env python3
"""Create engineering-aware metric visuals for the sensor-density scenario grid.

This is a clean companion to the per-scenario inverse diagnostics. It reads the
existing grid result tables and writes all visual summaries to one folder.
"""

from __future__ import annotations

import argparse
import os
import re
from pathlib import Path

os.environ.setdefault("MPLCONFIGDIR", "/tmp/p4p-matplotlib-cache")
os.environ.setdefault("XDG_CACHE_HOME", "/tmp/p4p-cache")

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd


ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / "results" / "current"
DEFAULT_VERSION = "sensor_density_full_scenario_grid_v1"
DEFAULT_SENSOR_SUBDIR = "sensor_density_grid_v1"

MODEL_COLORS = {
    "nnls": "#2563eb",
    "ridge": "#dc2626",
    "tsvd_k8_clipped": "#059669",
    "ols_pinv_clipped": "#7c3aed",
    "ols_pinv_raw": "#111827",
}

ROW_TYPE_COLORS = {
    "current_reference": "#374151",
    "best_deployable_generated": "#2563eb",
    "best_diagnostic_or_probe": "#7c3aed",
}


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.ArgumentDefaultsHelpFormatter)
    parser.add_argument("--results-root", type=Path, default=RESULTS / DEFAULT_VERSION)
    parser.add_argument("--sensor-subdir", default=DEFAULT_SENSOR_SUBDIR)
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=RESULTS / f"{DEFAULT_VERSION}_engineering_metric_visual_summary",
    )
    return parser.parse_args()


def parse_dataset_label(dataset_name: str) -> tuple[str, int, int]:
    match = re.search(r"_n(?P<nodes>\d+)_sensors(?P<sensors>\d+)$", str(dataset_name))
    if not match:
        match = re.search(r"^n(?P<nodes>\d+)_sensors(?P<sensors>\d+)$", str(dataset_name))
    if not match:
        raise ValueError(f"Cannot parse dataset node/sensor counts from: {dataset_name}")
    nodes = int(match.group("nodes"))
    sensors = int(match.group("sensors"))
    return f"n{nodes}_sensors{sensors}", nodes, sensors


def load_inputs(results_root: Path, sensor_subdir: str) -> pd.DataFrame:
    frames: list[pd.DataFrame] = []
    for path in sorted(results_root.glob(f"*/inverse_diagnostics/{sensor_subdir}/sensor_placement_strategy_summary.csv")):
        dataset_dir = path.parents[2].name
        label, nodes, sensors = parse_dataset_label(dataset_dir)
        df = pd.read_csv(path)
        df["dataset"] = label
        df["dataset_dir"] = dataset_dir
        df["node_count"] = nodes
        df["scenario_sensor_count"] = sensors
        df["sensor_density"] = sensors / float(nodes)
        frames.append(df)
    if not frames:
        raise RuntimeError(f"No strategy-summary CSVs found under {results_root}")
    data = pd.concat(frames, ignore_index=True)
    data["mean_graph_distance"] = data["mean_graph_localisation_error"]
    data["median_graph_distance"] = data["median_graph_localisation_error"]
    data["top_1_any_hit_rate"] = data["top1_any_hit_rate"]
    data["top_3_any_hit_rate"] = data["top3_any_hit_rate"]
    data["top_5_any_hit_rate"] = data["top5_any_hit_rate"]
    return data


def scorecard_rows(data: pd.DataFrame) -> pd.DataFrame:
    rows: list[dict[str, object]] = []
    clean_nnls = data[(data["measurement_mode"] == "clean") & (data["model"] == "nnls")].copy()
    for dataset, sub in clean_nnls.groupby("dataset", sort=False):
        current = sub[sub["placement"] == "current"].head(1)
        if current.empty:
            continue
        current_row = current.iloc[0]
        deployable = sub[sub["placement_evidence_class"] == "deployable_generated"].sort_values(
            ["mean_graph_distance", "top_3_any_hit_rate", "top_5_any_hit_rate", "condition_number"],
            ascending=[True, False, False, True],
        )
        diagnostic = sub[sub["placement_evidence_class"].astype(str).str.startswith("diagnostic_")].sort_values(
            ["mean_graph_distance", "top_3_any_hit_rate", "top_5_any_hit_rate", "condition_number"],
            ascending=[True, False, False, True],
        )
        noisy = data[
            (data["dataset"] == dataset)
            & (data["placement"] == "current")
            & (data["model"] == "nnls")
            & (data["measurement_mode"] == "scenario_noisy")
        ].head(1)

        candidates = [("current_reference", current_row)]
        if not deployable.empty:
            candidates.append(("best_deployable_generated", deployable.iloc[0]))
        if not diagnostic.empty:
            candidates.append(("best_diagnostic_or_probe", diagnostic.iloc[0]))

        noisy_error = float(noisy.iloc[0]["mean_graph_distance"]) if not noisy.empty else np.nan
        noisy_top3 = float(noisy.iloc[0]["top_3_any_hit_rate"]) if not noisy.empty else np.nan
        for row_type, row in candidates:
            item = {
                "dataset": dataset,
                "dataset_dir": row["dataset_dir"],
                "node_count": int(row["node_count"]),
                "scenario_sensor_count": int(row["scenario_sensor_count"]),
                "sensor_density": float(row["sensor_density"]),
                "row_type": row_type,
                "placement": row["placement"],
                "sensor_count": int(row["sensor_count"]),
                "evidence_class": row.get("placement_evidence_class", ""),
                "mean_graph_distance": float(row["mean_graph_distance"]),
                "median_graph_distance": float(row["median_graph_distance"]),
                "top_1_any_hit_rate": float(row["top_1_any_hit_rate"]),
                "top_3_any_hit_rate": float(row["top_3_any_hit_rate"]),
                "top_5_any_hit_rate": float(row["top_5_any_hit_rate"]),
                "top3_all_hit_rate": float(row["top3_all_hit_rate"]),
                "mean_residual_norm": float(row["mean_residual_norm"]),
                "mean_prediction_sparsity": float(row["mean_prediction_sparsity"]),
                "condition_number": float(row["condition_number"]),
                "current_noisy_mean_graph_distance": noisy_error,
                "current_noisy_top_3_any_hit_rate": noisy_top3,
                "graph_error_delta_vs_current": float(row["mean_graph_distance"]) - float(current_row["mean_graph_distance"]),
                "top3_delta_vs_current": float(row["top_3_any_hit_rate"]) - float(current_row["top_3_any_hit_rate"]),
            }
            rows.append(item)
    out = pd.DataFrame(rows)
    return out.sort_values(["node_count", "scenario_sensor_count", "row_type"]).reset_index(drop=True)


def pivot(df: pd.DataFrame, row_type: str, metric: str) -> pd.DataFrame:
    sub = df[df["row_type"] == row_type]
    table = sub.pivot_table(index="node_count", columns="scenario_sensor_count", values=metric, aggfunc="mean")
    return table.sort_index().reindex(sorted(table.columns), axis=1)


def savefig(path: Path) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    plt.tight_layout()
    plt.savefig(path, dpi=240)
    plt.close()
    return path


def heatmap(table: pd.DataFrame, path: Path, title: str, cbar_label: str, cmap: str, fmt: str = ".2f", center_zero: bool = False) -> Path:
    fig, ax = plt.subplots(figsize=(max(8.0, len(table.columns) * 0.9 + 4.0), max(4.8, len(table.index) * 0.55 + 2.2)))
    values = table.to_numpy(dtype=float)
    if center_zero:
        vmax = np.nanmax(np.abs(values)) if np.any(np.isfinite(values)) else 1.0
        image = ax.imshow(values, aspect="auto", cmap=cmap, vmin=-vmax, vmax=vmax)
    else:
        image = ax.imshow(values, aspect="auto", cmap=cmap)
    ax.set_xticks(np.arange(len(table.columns)))
    ax.set_xticklabels([str(int(v)) for v in table.columns])
    ax.set_yticks(np.arange(len(table.index)))
    ax.set_yticklabels([str(int(v)) for v in table.index])
    ax.set_xlabel("Scenario sensor count")
    ax.set_ylabel("Network node count")
    ax.set_title(title)
    for i in range(values.shape[0]):
        for j in range(values.shape[1]):
            value = values[i, j]
            if np.isfinite(value):
                ax.text(j, i, format(value, fmt), ha="center", va="center", fontsize=8, color="#111827")
    cbar = fig.colorbar(image, ax=ax)
    cbar.set_label(cbar_label)
    return savefig(path)


def plot_grid_metric_scorecard(scorecard: pd.DataFrame, output: Path) -> Path:
    current = scorecard[scorecard["row_type"] == "current_reference"]
    metrics = [
        ("mean_graph_distance", "Mean Graph Distance", "YlOrRd_r", ".2f"),
        ("top_3_any_hit_rate", "Top-3 Any-Hit", "YlGn", ".2f"),
        ("top_5_any_hit_rate", "Top-5 Any-Hit", "YlGn", ".2f"),
        ("current_noisy_mean_graph_distance", "Noisy Mean Graph Distance", "YlOrRd_r", ".2f"),
    ]
    fig, axes = plt.subplots(2, 2, figsize=(14.0, 9.5))
    for ax, (metric, title, cmap, fmt) in zip(axes.ravel(), metrics):
        table = current.pivot_table(index="node_count", columns="scenario_sensor_count", values=metric, aggfunc="mean")
        table = table.sort_index().reindex(sorted(table.columns), axis=1)
        values = table.to_numpy(dtype=float)
        image = ax.imshow(values, aspect="auto", cmap=cmap)
        ax.set_title(title)
        ax.set_xticks(np.arange(len(table.columns)))
        ax.set_xticklabels([str(int(v)) for v in table.columns])
        ax.set_yticks(np.arange(len(table.index)))
        ax.set_yticklabels([str(int(v)) for v in table.index])
        ax.set_xlabel("Sensors")
        ax.set_ylabel("Nodes")
        for i in range(values.shape[0]):
            for j in range(values.shape[1]):
                if np.isfinite(values[i, j]):
                    ax.text(j, i, format(values[i, j], fmt), ha="center", va="center", fontsize=8)
        fig.colorbar(image, ax=ax, fraction=0.046, pad=0.04)
    fig.suptitle("Current Sensor Set: Engineering Metric Scorecard Across All Grid Scenarios", fontsize=15, fontweight="bold")
    return savefig(output / "grid_current_engineering_metric_scorecard.png")


def plot_topk_curves_by_node(scorecard: pd.DataFrame, output: Path) -> Path:
    current = scorecard[scorecard["row_type"] == "current_reference"].copy()
    node_counts = sorted(current["node_count"].unique())
    fig, axes = plt.subplots(1, len(node_counts), figsize=(4.2 * len(node_counts), 4.2), sharey=True)
    if len(node_counts) == 1:
        axes = [axes]
    for ax, node_count in zip(axes, node_counts):
        sub = current[current["node_count"] == node_count].sort_values("scenario_sensor_count")
        for metric, label, marker in [
            ("top_1_any_hit_rate", "Top-1", "o"),
            ("top_3_any_hit_rate", "Top-3", "s"),
            ("top_5_any_hit_rate", "Top-5", "^"),
        ]:
            ax.plot(sub["scenario_sensor_count"], sub[metric], marker=marker, linewidth=1.8, label=label)
        ax.set_title(f"{int(node_count)} nodes")
        ax.set_xlabel("Sensors")
        ax.set_ylim(0, 1.02)
        ax.grid(alpha=0.3)
    axes[0].set_ylabel("Any-hit rate")
    axes[-1].legend(loc="lower right")
    fig.suptitle("Top-k Any-Hit Curves For Current Sensor Sets", fontsize=15, fontweight="bold")
    return savefig(output / "topk_any_hit_curves_by_node_count.png")


def plot_sensor_density_tradeoff(scorecard: pd.DataFrame, output: Path) -> Path:
    current = scorecard[scorecard["row_type"] == "current_reference"].copy()
    fig, ax = plt.subplots(figsize=(9.2, 6.2))
    for node_count, sub in current.groupby("node_count"):
        sub = sub.sort_values("sensor_density")
        sizes = 120 + 600 * sub["top_5_any_hit_rate"].astype(float)
        ax.scatter(
            sub["sensor_density"],
            sub["mean_graph_distance"],
            s=sizes,
            c=sub["top_3_any_hit_rate"],
            cmap="viridis",
            vmin=0,
            vmax=1,
            edgecolors="#111827",
            linewidths=0.6,
            label=f"n={int(node_count)}",
        )
        ax.plot(sub["sensor_density"], sub["mean_graph_distance"], alpha=0.4, linewidth=1.2)
    ax.set_xlabel("Sensor density (sensors / nodes)")
    ax.set_ylabel("Mean graph distance (hops)")
    ax.set_title("Sensor Density vs Localisation Error")
    ax.grid(alpha=0.3)
    ax.legend(title="Node count")
    cbar = fig.colorbar(ax.collections[-1], ax=ax)
    cbar.set_label("Top-3 any-hit rate")
    return savefig(output / "sensor_density_tradeoff_scatter.png")


def plot_current_vs_noisy_delta(scorecard: pd.DataFrame, output: Path) -> Path:
    current = scorecard[scorecard["row_type"] == "current_reference"].copy()
    current["noisy_error_delta"] = current["current_noisy_mean_graph_distance"] - current["mean_graph_distance"]
    table = current.pivot_table(index="node_count", columns="scenario_sensor_count", values="noisy_error_delta", aggfunc="mean")
    table = table.sort_index().reindex(sorted(table.columns), axis=1)
    return heatmap(
        table,
        output / "noise_delta_graph_error_heatmap.png",
        "Scenario Noise Effect: Noisy Error Minus Clean Error",
        "Noisy - clean mean graph error (hops)",
        cmap="RdBu_r",
        center_zero=True,
    )


def plot_deployable_delta(scorecard: pd.DataFrame, output: Path) -> Path:
    deployable = scorecard[scorecard["row_type"] == "best_deployable_generated"].copy()
    table = deployable.pivot_table(index="node_count", columns="scenario_sensor_count", values="graph_error_delta_vs_current", aggfunc="mean")
    table = table.sort_index().reindex(sorted(table.columns), axis=1)
    return heatmap(
        table,
        output / "deployable_delta_graph_error_heatmap.png",
        "Best Deployable Placement Delta vs Current",
        "Deployable - current mean graph error (hops)",
        cmap="RdBu_r",
        center_zero=True,
    )


def plot_best_row_type_map(scorecard: pd.DataFrame, output: Path) -> Path:
    ranked = scorecard.sort_values(
        ["dataset", "mean_graph_distance", "top_3_any_hit_rate", "top_5_any_hit_rate"],
        ascending=[True, True, False, False],
    )
    best = ranked.groupby("dataset", as_index=False).first()
    code_map = {"current_reference": 0, "best_deployable_generated": 1, "best_diagnostic_or_probe": 2}
    label_map = {0: "current", 1: "deployable", 2: "diagnostic"}
    best["code"] = best["row_type"].map(code_map).fillna(-1)
    table = best.pivot_table(index="node_count", columns="scenario_sensor_count", values="code", aggfunc="first")
    table = table.sort_index().reindex(sorted(table.columns), axis=1)
    fig, ax = plt.subplots(figsize=(max(8.0, len(table.columns) * 0.9 + 4.0), max(4.8, len(table.index) * 0.55 + 2.2)))
    image = ax.imshow(table.to_numpy(dtype=float), aspect="auto", cmap=matplotlib.colormaps["Set2"].resampled(3), vmin=0, vmax=2)
    ax.set_xticks(np.arange(len(table.columns)))
    ax.set_xticklabels([str(int(v)) for v in table.columns])
    ax.set_yticks(np.arange(len(table.index)))
    ax.set_yticklabels([str(int(v)) for v in table.index])
    ax.set_xlabel("Scenario sensor count")
    ax.set_ylabel("Network node count")
    ax.set_title("Which Row Type Has Lowest Graph Error?")
    for i in range(table.shape[0]):
        for j in range(table.shape[1]):
            value = table.iloc[i, j]
            if np.isfinite(value):
                ax.text(j, i, label_map.get(int(value), ""), ha="center", va="center", fontsize=8)
    cbar = fig.colorbar(image, ax=ax, ticks=[0, 1, 2])
    cbar.ax.set_yticklabels(["current", "deployable", "diagnostic"])
    return savefig(output / "best_row_type_by_scenario.png")


def plot_model_comparison_clean(data: pd.DataFrame, output: Path) -> Path:
    clean = data[(data["measurement_mode"] == "clean") & (data["placement"] == "current")].copy()
    agg = (
        clean.groupby(["node_count", "model"], as_index=False)
        .agg(
            mean_graph_distance=("mean_graph_distance", "mean"),
            top_3_any_hit_rate=("top_3_any_hit_rate", "mean"),
            mean_residual_norm=("mean_residual_norm", "mean"),
        )
        .sort_values(["node_count", "mean_graph_distance"])
    )
    fig, axes = plt.subplots(1, 2, figsize=(12.5, 5.2))
    for model, sub in agg.groupby("model"):
        color = MODEL_COLORS.get(model, "#111827")
        axes[0].plot(sub["node_count"], sub["mean_graph_distance"], marker="o", linewidth=1.6, label=model, color=color)
        axes[1].plot(sub["node_count"], sub["top_3_any_hit_rate"], marker="s", linewidth=1.6, label=model, color=color)
    axes[0].set_ylabel("Mean graph distance (hops)")
    axes[0].set_title("Current Clean: Graph Error by Model")
    axes[1].set_ylabel("Top-3 any-hit rate")
    axes[1].set_ylim(0, 1)
    axes[1].set_title("Current Clean: Top-3 by Model")
    for ax in axes:
        ax.set_xlabel("Node count")
        ax.grid(alpha=0.3)
        ax.legend(fontsize=8)
    fig.suptitle("Model Comparison Across Grid Node Counts", fontsize=15, fontweight="bold")
    return savefig(output / "current_clean_model_comparison_by_node_count.png")


def plot_residual_warning(data: pd.DataFrame, output: Path) -> Path:
    clean = data[data["measurement_mode"] == "clean"].copy()
    fig, ax = plt.subplots(figsize=(9.0, 6.0))
    for model, sub in clean.groupby("model"):
        ax.scatter(
            np.maximum(sub["mean_residual_norm"].astype(float), 1e-18),
            sub["mean_graph_distance"].astype(float),
            s=38,
            alpha=0.58,
            color=MODEL_COLORS.get(model, "#111827"),
            label=model,
        )
    ax.set_xscale("log")
    ax.set_xlabel("Mean residual norm (log scale)")
    ax.set_ylabel("Mean graph distance (hops)")
    ax.set_title("Residual Fit vs Localisation Across All Grid Rows")
    ax.grid(alpha=0.3, which="both")
    ax.legend(fontsize=8)
    return savefig(output / "grid_residual_vs_graph_error_warning.png")


def plot_sparsity_vs_error(data: pd.DataFrame, output: Path) -> Path:
    clean = data[data["measurement_mode"] == "clean"].copy()
    fig, ax = plt.subplots(figsize=(8.8, 6.0))
    for model, sub in clean.groupby("model"):
        ax.scatter(
            sub["mean_prediction_sparsity"],
            sub["mean_graph_distance"],
            s=42,
            alpha=0.62,
            color=MODEL_COLORS.get(model, "#111827"),
            label=model,
        )
    ax.set_xlabel("Mean prediction sparsity (non-zero nodes)")
    ax.set_ylabel("Mean graph distance (hops)")
    ax.set_title("Prediction Spread vs Localisation Error")
    ax.grid(alpha=0.3)
    ax.legend(fontsize=8)
    return savefig(output / "prediction_sparsity_vs_graph_error.png")


def write_report(output: Path, paths: list[Path], scorecard: pd.DataFrame) -> Path:
    current = scorecard[scorecard["row_type"] == "current_reference"]
    best_current = current.sort_values(["mean_graph_distance", "top_3_any_hit_rate"], ascending=[True, False]).head(1)
    worst_current = current.sort_values("mean_graph_distance", ascending=False).head(1)
    lines = [
        "# Sensor-Density Grid Engineering Metric Visual Summary",
        "",
        "This folder gives the new engineering-metric visual treatment to every generated scenario in `sensor_density_full_scenario_grid_v1`.",
        "",
        "The grid diagnostics do not currently contain geographic-distance or inspection-count metrics, so these figures focus on graph localisation error, Top-k any-hit success, sensor density, residual diagnostics, and prediction sparsity.",
        "",
        "## Quick Read",
        "",
        f"- Scenarios included: `{len(current)}`.",
        f"- Node counts: `{', '.join(map(str, sorted(current['node_count'].astype(int).unique())))}`.",
        f"- Sensor counts: `{', '.join(map(str, sorted(current['scenario_sensor_count'].astype(int).unique())))}`.",
    ]
    if not best_current.empty:
        row = best_current.iloc[0]
        lines.append(f"- Best current/reference scenario by graph error: `{row['dataset']}` at `{row['mean_graph_distance']:.2f}` hops.")
    if not worst_current.empty:
        row = worst_current.iloc[0]
        lines.append(f"- Hardest current/reference scenario by graph error: `{row['dataset']}` at `{row['mean_graph_distance']:.2f}` hops.")
    lines.extend(["", "## Figures", ""])
    descriptions = {
        "grid_current_engineering_metric_scorecard.png": "Primary all-scenario heatmap for graph error, Top-3, Top-5, and noisy graph error.",
        "topk_any_hit_curves_by_node_count.png": "Top-1/Top-3/Top-5 success curves as sensor count increases.",
        "sensor_density_tradeoff_scatter.png": "Sensor-density tradeoff; bubble size is Top-5 and color is Top-3.",
        "noise_delta_graph_error_heatmap.png": "How scenario noise changes graph error relative to clean measurements.",
        "deployable_delta_graph_error_heatmap.png": "Best deployable placement delta versus current placement.",
        "best_row_type_by_scenario.png": "Whether current, deployable, or diagnostic/oracle rows have lowest graph error.",
        "current_clean_model_comparison_by_node_count.png": "Current clean model comparison across node counts.",
        "grid_residual_vs_graph_error_warning.png": "Residual fit versus localisation error across all grid rows.",
        "prediction_sparsity_vs_graph_error.png": "Prediction spread versus localisation error.",
    }
    for path in paths:
        lines.append(f"- `{path.name}`: {descriptions.get(path.name, 'Generated figure.')}")
    lines.extend(
        [
            "",
            "## Tables",
            "",
            "- `grid_engineering_metric_bundle.csv`: all loaded strategy rows with normalized metric names.",
            "- `grid_engineering_scorecard.csv`: current, best deployable, and best diagnostic/oracle row per scenario.",
        ]
    )
    report = output / "visual_summary_report.md"
    report.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return report


def main() -> None:
    args = parse_args()
    args.output_dir.mkdir(parents=True, exist_ok=True)
    data = load_inputs(args.results_root, args.sensor_subdir)
    scorecard = scorecard_rows(data)

    data.to_csv(args.output_dir / "grid_engineering_metric_bundle.csv", index=False)
    scorecard.to_csv(args.output_dir / "grid_engineering_scorecard.csv", index=False)

    paths = [
        plot_grid_metric_scorecard(scorecard, args.output_dir),
        plot_topk_curves_by_node(scorecard, args.output_dir),
        plot_sensor_density_tradeoff(scorecard, args.output_dir),
        plot_current_vs_noisy_delta(scorecard, args.output_dir),
        plot_deployable_delta(scorecard, args.output_dir),
        plot_best_row_type_map(scorecard, args.output_dir),
        plot_model_comparison_clean(data, args.output_dir),
        plot_residual_warning(data, args.output_dir),
        plot_sparsity_vs_error(data, args.output_dir),
    ]
    report = write_report(args.output_dir, paths, scorecard)
    print(f"Wrote {len(paths)} figures and 2 CSVs to {args.output_dir}")
    print(f"Report: {report}")


if __name__ == "__main__":
    main()
