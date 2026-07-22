#!/usr/bin/env python3
"""Create visuals for the full node/sensor-count scenario grid."""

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


ROOT = Path(__file__).resolve().parents[2]
RESULTS = ROOT / "results" / "current"
DEFAULT_VERSION = "sensor_density_full_scenario_grid_v1"
DEFAULT_SENSOR_SUBDIR = "sensor_density_grid_v1"

CLASS_COLORS = {
    "current_reference": "#4b5563",
    "deployable_generated": "#2563eb",
    "diagnostic_ambiguity_targeted": "#d97706",
    "diagnostic_oracle": "#7c3aed",
    "unknown": "#9ca3af",
}

MODEL_MARKERS = {
    "nnls": "o",
    "ridge": "s",
    "tsvd_k8_clipped": "^",
    "ols_pinv_clipped": "D",
    "ols_pinv_raw": "X",
}


def parse_dataset_label(dataset_name: str) -> tuple[str, int, int]:
    match = re.search(r"_n(?P<nodes>\d+)_sensors(?P<sensors>\d+)$", str(dataset_name))
    if not match:
        match = re.search(r"^n(?P<nodes>\d+)_sensors(?P<sensors>\d+)$", str(dataset_name))
    if not match:
        raise ValueError(f"Cannot parse dataset node/sensor counts from: {dataset_name}")
    nodes = int(match.group("nodes"))
    sensors = int(match.group("sensors"))
    return f"n{nodes}_sensors{sensors}", nodes, sensors


def dataset_sort_key(label: str) -> tuple[int, int, str]:
    _, nodes, sensors = parse_dataset_label(label)
    return nodes, sensors, label


def load_strategy(path: Path, dataset_name: str, source_run: str) -> pd.DataFrame:
    label, nodes, sensors = parse_dataset_label(dataset_name)
    df = pd.read_csv(path)
    df["dataset"] = label
    df["dataset_dir"] = dataset_name
    df["node_count"] = nodes
    df["scenario_sensor_count"] = sensors
    df["source_run"] = source_run
    df["placement_sensor_label"] = df["placement"].astype(str) + " s=" + df["sensor_count"].astype(int).astype(str)
    return df


def raw_node0_count(path: Path, dataset_name: str, source_run: str) -> dict[str, object]:
    label, nodes, sensors = parse_dataset_label(dataset_name)
    raw = pd.read_csv(path)
    if "includes_fixed_source_reference_node0" in raw.columns:
        mask = raw["includes_fixed_source_reference_node0"].astype(float) > 0
    else:
        mask = raw["sensor_nodes"].map(lambda value: 0 in [int(item) for item in str(value).split(";") if item.strip()])
    return {
        "dataset": label,
        "dataset_dir": dataset_name,
        "node_count": nodes,
        "scenario_sensor_count": sensors,
        "source_run": source_run,
        "raw_rows": int(len(raw)),
        "node0_raw_rows": int(mask.sum()),
        "node0_placements": ";".join(sorted(raw.loc[mask, "placement"].astype(str).unique())),
    }


def discover_inputs(results_root: Path, sensor_subdir: str) -> tuple[pd.DataFrame, pd.DataFrame]:
    source_run = results_root.name
    strategy_frames: list[pd.DataFrame] = []
    node0_rows: list[dict[str, object]] = []
    for strategy_path in sorted(results_root.glob(f"*/inverse_diagnostics/{sensor_subdir}/sensor_placement_strategy_summary.csv")):
        dataset_name = strategy_path.parents[2].name
        strategy_frames.append(load_strategy(strategy_path, dataset_name, source_run))
        raw_path = strategy_path.with_name("sensor_sweep_summary.csv")
        if raw_path.exists():
            node0_rows.append(raw_node0_count(raw_path, dataset_name, source_run))
    strategies = pd.concat(strategy_frames, ignore_index=True) if strategy_frames else pd.DataFrame()
    node0 = pd.DataFrame(node0_rows)
    return strategies, node0


def clean_nnls(strategies: pd.DataFrame) -> pd.DataFrame:
    return strategies[(strategies["measurement_mode"] == "clean") & (strategies["model"] == "nnls")].copy()


def scorecard_rows(strategies: pd.DataFrame) -> pd.DataFrame:
    rows = []
    clean = clean_nnls(strategies)
    for dataset, sub in clean.groupby("dataset"):
        current = sub[sub["placement"] == "current"].head(1)
        if current.empty:
            continue
        current_row = current.iloc[0]
        current_error = float(current_row["mean_graph_localisation_error"])
        current_top3 = float(current_row["top3_any_hit_rate"])
        deployable = sub[sub["placement_evidence_class"] == "deployable_generated"].sort_values(
            ["mean_graph_localisation_error", "top3_any_hit_rate", "condition_number"],
            ascending=[True, False, True],
        )
        diagnostic = sub[sub["placement_evidence_class"].astype(str).str.startswith("diagnostic_")].sort_values(
            ["mean_graph_localisation_error", "top3_any_hit_rate", "condition_number"],
            ascending=[True, False, True],
        )
        noisy = strategies[
            (strategies["dataset"] == dataset)
            & (strategies["placement"] == "current")
            & (strategies["model"] == "nnls")
            & (strategies["measurement_mode"] == "scenario_noisy")
        ].head(1)
        synthetic = strategies[
            (strategies["dataset"] == dataset)
            & (strategies["placement"] == "current")
            & (strategies["model"] == "nnls")
            & (strategies["measurement_mode"] == "synthetic_noise")
        ].head(1)
        candidates = [("current_reference", current_row)]
        if not deployable.empty:
            candidates.append(("best_deployable_generated", deployable.iloc[0]))
        if not diagnostic.empty:
            candidates.append(("best_diagnostic_or_probe", diagnostic.iloc[0]))

        noisy_error = float(noisy.iloc[0]["mean_graph_localisation_error"]) if not noisy.empty else np.nan
        noisy_top3 = float(noisy.iloc[0]["top3_any_hit_rate"]) if not noisy.empty else np.nan
        synthetic_error = float(synthetic.iloc[0]["mean_graph_localisation_error"]) if not synthetic.empty else np.nan
        synthetic_top3 = float(synthetic.iloc[0]["top3_any_hit_rate"]) if not synthetic.empty else np.nan

        for row_type, row in candidates:
            rows.append(
                {
                    "dataset": dataset,
                    "dataset_dir": row["dataset_dir"],
                    "node_count": int(row["node_count"]),
                    "scenario_sensor_count": int(row["scenario_sensor_count"]),
                    "source_run": row["source_run"],
                    "row_type": row_type,
                    "placement": row["placement"],
                    "sensor_count": int(row["sensor_count"]),
                    "evidence_class": row.get("placement_evidence_class", ""),
                    "mean_graph_localisation_error": float(row["mean_graph_localisation_error"]),
                    "median_graph_localisation_error": float(row["median_graph_localisation_error"]),
                    "top1_any_hit_rate": float(row["top1_any_hit_rate"]),
                    "top3_any_hit_rate": float(row["top3_any_hit_rate"]),
                    "top5_any_hit_rate": float(row["top5_any_hit_rate"]),
                    "top3_all_hit_rate": float(row["top3_all_hit_rate"]),
                    "mean_residual_norm": float(row["mean_residual_norm"]),
                    "mean_prediction_sparsity": float(row["mean_prediction_sparsity"]),
                    "eligible_sensor_candidate_count": int(row.get("eligible_sensor_candidate_count", np.nan)),
                    "graph_error_delta_vs_current": float(row["mean_graph_localisation_error"]) - current_error,
                    "top3_any_hit_delta_vs_current": float(row["top3_any_hit_rate"]) - current_top3,
                    "current_synthetic_noise_mean_graph_error": synthetic_error,
                    "current_synthetic_noise_top3_any_hit_rate": synthetic_top3,
                    "current_scenario_noisy_mean_graph_error": noisy_error,
                    "current_scenario_noisy_top3_any_hit_rate": noisy_top3,
                    "includes_fixed_source_reference_node0": int(float(row.get("includes_fixed_source_reference_node0", 0.0)) > 0),
                }
            )
    return pd.DataFrame(rows).sort_values(["node_count", "scenario_sensor_count", "row_type"])


def pivot_scorecard(scorecard: pd.DataFrame, row_type: str, metric: str) -> pd.DataFrame:
    data = scorecard[scorecard["row_type"] == row_type].copy()
    pivot = data.pivot_table(index="node_count", columns="scenario_sensor_count", values=metric, aggfunc="mean")
    return pivot.sort_index().reindex(sorted(pivot.columns), axis=1)


def save_heatmap(pivot: pd.DataFrame, path: Path, title: str, cbar_label: str, cmap: str = "YlGnBu_r", center_zero: bool = False) -> Path:
    fig, ax = plt.subplots(figsize=(max(7.8, 0.9 * len(pivot.columns) + 4.0), max(4.8, 0.45 * len(pivot.index) + 2.0)))
    matrix = pivot.to_numpy(dtype=float)
    if center_zero:
        vmax = np.nanmax(np.abs(matrix)) if np.any(np.isfinite(matrix)) else 1.0
        image = ax.imshow(matrix, cmap=cmap, aspect="auto", vmin=-vmax, vmax=vmax)
    else:
        image = ax.imshow(matrix, cmap=cmap, aspect="auto")
    ax.set_xticks(np.arange(len(pivot.columns)))
    ax.set_xticklabels([str(int(col)) for col in pivot.columns])
    ax.set_yticks(np.arange(len(pivot.index)))
    ax.set_yticklabels([str(int(idx)) for idx in pivot.index])
    ax.set_xlabel("Scenario sensor count")
    ax.set_ylabel("Node count")
    ax.set_title(title)
    for i in range(matrix.shape[0]):
        for j in range(matrix.shape[1]):
            value = matrix[i, j]
            if np.isfinite(value):
                ax.text(j, i, f"{value:.2f}", ha="center", va="center", fontsize=8, color="#111827")
    cbar = fig.colorbar(image, ax=ax)
    cbar.set_label(cbar_label)
    fig.tight_layout()
    fig.savefig(path, dpi=220)
    plt.close(fig)
    return path


def plot_node0_audit(node0: pd.DataFrame, output: Path) -> Path:
    path = output / "node0_audit_by_scenario.png"
    data = node0.sort_values(["node_count", "scenario_sensor_count"]).copy()
    labels = data["node_count"].astype(int).astype(str) + "/" + data["scenario_sensor_count"].astype(int).astype(str)
    fig, ax = plt.subplots(figsize=(max(9.0, 0.5 * len(data) + 3.5), 4.8))
    ax.bar(labels, data["node0_raw_rows"].astype(int), color="#16a34a")
    ax.set_ylabel("Rows including node 0")
    ax.set_xlabel("Node count / scenario sensors")
    ax.set_title("Fixed Source/Reference Node Audit by Scenario")
    ax.tick_params(axis="x", rotation=35)
    ax.grid(axis="y", alpha=0.25)
    fig.tight_layout()
    fig.savefig(path, dpi=220)
    plt.close(fig)
    return path


def plot_sensor_density_lines(scorecard: pd.DataFrame, output: Path) -> Path:
    path = output / "sensor_density_error_lines_by_node.png"
    current = scorecard[scorecard["row_type"] == "current_reference"].copy()
    deployable = scorecard[scorecard["row_type"] == "best_deployable_generated"].copy()
    fig, ax = plt.subplots(figsize=(10.5, 6.2))
    colors = plt.cm.tab10(np.linspace(0, 1, len(sorted(current["node_count"].unique()))))
    for color, node_count in zip(colors, sorted(current["node_count"].unique())):
        cur = current[current["node_count"] == node_count].sort_values("scenario_sensor_count")
        dep = deployable[deployable["node_count"] == node_count].sort_values("scenario_sensor_count")
        ax.plot(
            cur["scenario_sensor_count"],
            cur["mean_graph_localisation_error"],
            marker="o",
            color=color,
            linewidth=1.7,
            label=f"n{int(node_count)} current clean",
        )
        if not dep.empty:
            ax.plot(
                dep["scenario_sensor_count"],
                dep["mean_graph_localisation_error"],
                marker="s",
                linestyle="--",
                color=color,
                linewidth=1.5,
                label=f"n{int(node_count)} best deployable",
            )
        ax.plot(
            cur["scenario_sensor_count"],
            cur["current_scenario_noisy_mean_graph_error"],
            marker="x",
            linestyle=":",
            color=color,
            linewidth=1.5,
            label=f"n{int(node_count)} current noisy",
        )
    ax.set_xlabel("Scenario sensor count")
    ax.set_ylabel("Mean graph localisation error (hops)")
    ax.set_title("Sensor Density Response by Node Count")
    ax.grid(alpha=0.25)
    ax.legend(frameon=False, fontsize=7, ncol=2)
    fig.tight_layout()
    fig.savefig(path, dpi=220)
    plt.close(fig)
    return path


def plot_residual_vs_error(strategies: pd.DataFrame, output: Path) -> Path:
    path = output / "residual_vs_graph_error_all_scenarios.png"
    data = strategies[strategies["measurement_mode"] == "clean"].copy()
    fig, ax = plt.subplots(figsize=(9.4, 6.2))
    for model, sub in data.groupby("model"):
        ax.scatter(
            np.maximum(sub["mean_residual_norm"].astype(float), 1e-18),
            sub["mean_graph_localisation_error"].astype(float),
            label=model,
            marker=MODEL_MARKERS.get(model, "o"),
            s=45,
            alpha=0.74,
            edgecolor="#111827",
            linewidth=0.25,
        )
    ax.set_xscale("log")
    ax.set_xlabel("Mean residual norm (log scale; diagnostic only)")
    ax.set_ylabel("Mean graph localisation error (hops)")
    ax.set_title("Residual Fit vs Localisation Across Full Scenario Grid")
    ax.grid(alpha=0.25, which="both")
    ax.legend(frameon=False, fontsize=8)
    fig.tight_layout()
    fig.savefig(path, dpi=220)
    plt.close(fig)
    return path


def write_report(output: Path, paths: list[Path], strategies: pd.DataFrame, node0: pd.DataFrame, scorecard: pd.DataFrame) -> Path:
    path = output / "visual_summary_report.md"
    current = scorecard[scorecard["row_type"] == "current_reference"].copy()
    deployable = scorecard[scorecard["row_type"] == "best_deployable_generated"].copy()
    diagnostic = scorecard[scorecard["row_type"] == "best_diagnostic_or_probe"].copy()
    node0_total = int(node0["node0_raw_rows"].sum()) if not node0.empty else 0
    best_deployable = deployable.sort_values(["mean_graph_localisation_error", "top3_any_hit_rate"], ascending=[True, False]).head(1)
    worst_noisy = current.sort_values("current_scenario_noisy_mean_graph_error", ascending=False).head(1)
    lines = [
        "# Sensor-Density Full Scenario Grid Visual Summary",
        "",
        "This folder summarizes a full scenario grid where each node/sensor-count pair has its own generated network, scenario, current/reference sensor set, and sensor-placement analysis outputs.",
        "",
        "## Headline Metrics",
        "",
        f"- Source run: `{strategies['source_run'].iloc[0] if not strategies.empty else 'none'}`.",
        f"- Scenario datasets included: `{len(current)}`.",
        f"- Node counts included: `{', '.join(map(str, sorted(current['node_count'].astype(int).unique()))) if not current.empty else 'none'}`.",
        f"- Raw rows containing node 0: `{node0_total}`.",
    ]
    if not best_deployable.empty:
        row = best_deployable.iloc[0]
        lines.append(
            f"- Best deployable clean NNLS row: `{row['dataset']}` `{row['placement']}` with mean graph error `{row['mean_graph_localisation_error']:.2f}` and top-3 any-hit `{row['top3_any_hit_rate']:.2f}`."
        )
    if not worst_noisy.empty:
        row = worst_noisy.iloc[0]
        lines.append(
            f"- Largest current scenario-noisy NNLS error: `{row['dataset']}` with mean graph error `{row['current_scenario_noisy_mean_graph_error']:.2f}` and top-3 any-hit `{row['current_scenario_noisy_top3_any_hit_rate']:.2f}`."
        )
    if not diagnostic.empty:
        lines.append("- Diagnostic/oracle rows are included in tables but are not deployable evidence.")
    lines.extend(
        [
            "",
            "Residual norm is retained as a fit diagnostic only; it is not used as the localisation success metric.",
            "",
            "## Figures",
            "",
        ]
    )
    for figure in paths:
        lines.append(f"- [{figure.name}]({figure.name})")
    lines.extend(
        [
            "",
            "## Figure Guide",
            "",
            "### `node0_audit_by_scenario.png`",
            "",
            "Audits whether node 0, the fixed source/reference node, appears in raw placement rows for each generated scenario.",
            "",
            "### `current_clean_nnls_graph_error_heatmap.png`",
            "",
            "Shows current/reference clean NNLS mean graph localisation error by node count and scenario sensor count.",
            "",
            "### `current_scenario_noisy_nnls_graph_error_heatmap.png`",
            "",
            "Shows current/reference NNLS mean graph localisation error under the scenario's noisy measurements. This is available for every generated scenario because every sensor count has its own scenario folder.",
            "",
            "### `best_deployable_clean_nnls_graph_error_heatmap.png`",
            "",
            "Shows the best deployable-generated clean NNLS row per scenario. Diagnostic/oracle rows are excluded.",
            "",
            "### `deployable_gain_vs_current_heatmap.png`",
            "",
            "Shows current clean NNLS error minus best deployable clean NNLS error. Positive values mean the deployable placement improved mean graph error.",
            "",
            "### `current_scenario_noisy_top3_any_hit_heatmap.png`",
            "",
            "Shows top-3 any-hit rates for the current/reference row under each scenario's noisy measurements.",
            "",
            "### `sensor_density_error_lines_by_node.png`",
            "",
            "Plots how current clean, current noisy, and best deployable clean mean graph error change as sensor count increases within each node-count family.",
            "",
            "### `residual_vs_graph_error_all_scenarios.png`",
            "",
            "Checks whether residual fit and graph localisation agree across all clean rows and solver families. This is diagnostic only.",
            "",
            "## Tables",
            "",
            "- `scenario_grid_metric_bundle.csv`: all strategy-summary rows with scenario labels.",
            "- `scenario_grid_scorecard.csv`: current, best deployable, and best diagnostic/oracle rows per scenario.",
            "- `node0_audit.csv`: raw node-0 row counts by scenario.",
        ]
    )
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return path


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.ArgumentDefaultsHelpFormatter)
    parser.add_argument("--results-root", type=Path, default=RESULTS / DEFAULT_VERSION)
    parser.add_argument("--sensor-subdir", default=DEFAULT_SENSOR_SUBDIR)
    parser.add_argument("--output-dir", type=Path, default=RESULTS / f"{DEFAULT_VERSION}_visual_summary")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    args.output_dir.mkdir(parents=True, exist_ok=True)
    strategies, node0 = discover_inputs(args.results_root, args.sensor_subdir)
    if strategies.empty:
        raise RuntimeError("No scenario-grid strategy summary inputs were found.")
    scorecard = scorecard_rows(strategies)
    strategies.to_csv(args.output_dir / "scenario_grid_metric_bundle.csv", index=False)
    scorecard.to_csv(args.output_dir / "scenario_grid_scorecard.csv", index=False)
    node0.to_csv(args.output_dir / "node0_audit.csv", index=False)

    current_clean = pivot_scorecard(scorecard, "current_reference", "mean_graph_localisation_error")
    current_noisy = pivot_scorecard(scorecard, "current_reference", "current_scenario_noisy_mean_graph_error")
    deployable_clean = pivot_scorecard(scorecard, "best_deployable_generated", "mean_graph_localisation_error")
    current_top3_noisy = pivot_scorecard(scorecard, "current_reference", "current_scenario_noisy_top3_any_hit_rate")
    gain = current_clean - deployable_clean

    paths = [
        plot_node0_audit(node0, args.output_dir),
        save_heatmap(current_clean, args.output_dir / "current_clean_nnls_graph_error_heatmap.png", "Current Clean NNLS Mean Graph Error", "Mean graph error (hops)"),
        save_heatmap(current_noisy, args.output_dir / "current_scenario_noisy_nnls_graph_error_heatmap.png", "Current Scenario-Noisy NNLS Mean Graph Error", "Mean graph error (hops)"),
        save_heatmap(deployable_clean, args.output_dir / "best_deployable_clean_nnls_graph_error_heatmap.png", "Best Deployable Clean NNLS Mean Graph Error", "Mean graph error (hops)"),
        save_heatmap(gain, args.output_dir / "deployable_gain_vs_current_heatmap.png", "Deployable Gain vs Current Clean NNLS", "Current error - deployable error (hops)", cmap="RdBu", center_zero=True),
        save_heatmap(current_top3_noisy, args.output_dir / "current_scenario_noisy_top3_any_hit_heatmap.png", "Current Scenario-Noisy Top-3 Any-Hit", "Top-3 any-hit rate", cmap="YlGn"),
        plot_sensor_density_lines(scorecard, args.output_dir),
        plot_residual_vs_error(strategies, args.output_dir),
    ]
    report = write_report(args.output_dir, paths, strategies, node0, scorecard)
    print(f"Wrote {len(paths)} figures and summary tables to {args.output_dir}")
    print(f"Report: {report}")


if __name__ == "__main__":
    main()
