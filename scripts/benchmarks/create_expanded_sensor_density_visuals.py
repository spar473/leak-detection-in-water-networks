#!/usr/bin/env python3
"""Create visuals for the expanded node/sensor-density benchmark phase."""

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
DEFAULT_VERSION = "expanded_sensor_density_benchmark_v1"
DEFAULT_SENSOR_SUBDIR = "sensor_density_sweep_v1"

BASELINE_DATASETS = [
    ("n45_sensors8", "titahi_bay_gloaming_hill_n45_sensors8"),
    ("n45_sensors12", "titahi_bay_gloaming_hill_n45_sensors12"),
    ("n60_sensors12", "titahi_bay_gloaming_hill_n60_sensors12"),
]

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
    """Return a compact label plus node/sensor counts from a dataset directory name."""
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
    df["reference_sensor_count"] = sensors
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
        "reference_sensor_count": sensors,
        "source_run": source_run,
        "raw_rows": int(len(raw)),
        "node0_raw_rows": int(mask.sum()),
        "node0_placements": ";".join(sorted(raw.loc[mask, "placement"].astype(str).unique())),
    }


def discover_inputs(expanded_results_root: Path, sensor_subdir: str, include_baselines: bool) -> tuple[pd.DataFrame, pd.DataFrame]:
    strategy_frames: list[pd.DataFrame] = []
    node0_rows: list[dict[str, object]] = []
    expanded_source_run = expanded_results_root.name

    if include_baselines:
        for label, dataset_dir in BASELINE_DATASETS:
            base = RESULTS / dataset_dir / "inverse_diagnostics"
            stabilized = base / "stabilized_sensor_placement_sweep"
            historical = base / "sensor_placement_sweep"
            if (stabilized / "sensor_placement_strategy_summary.csv").exists():
                strategy_frames.append(load_strategy(stabilized / "sensor_placement_strategy_summary.csv", dataset_dir, "stabilized_baseline"))
            if (historical / "sensor_sweep_summary.csv").exists():
                node0_rows.append(raw_node0_count(historical / "sensor_sweep_summary.csv", dataset_dir, "historical"))
            if (stabilized / "sensor_sweep_summary.csv").exists():
                node0_rows.append(raw_node0_count(stabilized / "sensor_sweep_summary.csv", dataset_dir, "stabilized_baseline"))

    for strategy_path in sorted(expanded_results_root.glob(f"*/inverse_diagnostics/{sensor_subdir}/sensor_placement_strategy_summary.csv")):
        dataset_name = strategy_path.parents[2].name
        strategy_frames.append(load_strategy(strategy_path, dataset_name, expanded_source_run))
        raw_path = strategy_path.with_name("sensor_sweep_summary.csv")
        if raw_path.exists():
            node0_rows.append(raw_node0_count(raw_path, dataset_name, expanded_source_run))

    strategies = pd.concat(strategy_frames, ignore_index=True) if strategy_frames else pd.DataFrame()
    node0 = pd.DataFrame(node0_rows)
    return strategies, node0


def clean_nnls(strategies: pd.DataFrame) -> pd.DataFrame:
    return strategies[(strategies["measurement_mode"] == "clean") & (strategies["model"] == "nnls")].copy()


def scorecard_rows(strategies: pd.DataFrame) -> pd.DataFrame:
    rows = []
    clean = clean_nnls(strategies)
    for dataset, sub in clean.groupby("dataset"):
        current = sub[sub["placement"] == "current"].sort_values("sensor_count").head(1)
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
        candidates = [("current_reference", current_row)]
        if not deployable.empty:
            candidates.append(("best_deployable_generated", deployable.iloc[0]))
        if not diagnostic.empty:
            candidates.append(("best_diagnostic_or_probe", diagnostic.iloc[0]))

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
        noisy_error = float(noisy.iloc[0]["mean_graph_localisation_error"]) if not noisy.empty else np.nan
        synthetic_error = float(synthetic.iloc[0]["mean_graph_localisation_error"]) if not synthetic.empty else np.nan

        for row_type, row in candidates:
            rows.append(
                {
                    "dataset": dataset,
                    "node_count": int(row["node_count"]),
                    "reference_sensor_count": int(row["reference_sensor_count"]),
                    "source_run": row["source_run"],
                    "row_type": row_type,
                    "placement": row["placement"],
                    "sensor_count": int(row["sensor_count"]),
                    "placement_sensor_label": row["placement_sensor_label"],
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
                    "current_scenario_noisy_mean_graph_error": noisy_error,
                    "includes_fixed_source_reference_node0": int(float(row.get("includes_fixed_source_reference_node0", 0.0)) > 0),
                }
            )
    return pd.DataFrame(rows)


def stress_dataset_label(strategies: pd.DataFrame) -> str:
    clean = clean_nnls(strategies)
    if clean.empty:
        raise RuntimeError("No clean NNLS rows available for stress dataset selection.")
    labels = sorted(clean["dataset"].unique(), key=dataset_sort_key)
    return labels[-1]


def plot_node0_audit(node0: pd.DataFrame, output: Path) -> Path:
    path = output / "node0_audit_historical_vs_expanded.png"
    data = node0.copy()
    data["dataset"] = pd.Categorical(data["dataset"], categories=sorted(data["dataset"].unique(), key=dataset_sort_key), ordered=True)
    pivot = data.pivot_table(index="dataset", columns="source_run", values="node0_raw_rows", aggfunc="sum", observed=False)
    fig, ax = plt.subplots(figsize=(10.5, 5.2))
    x = np.arange(len(pivot.index))
    runs = list(pivot.columns)
    width = min(0.24, 0.72 / max(1, len(runs)))
    colors = {"historical": "#b91c1c", "stabilized_baseline": "#16a34a"}
    for i, run in enumerate(runs):
        ax.bar(x + (i - (len(runs) - 1) / 2) * width, pivot[run], width, label=run.replace("_", " "), color=colors.get(run, "#2563eb"))
    ax.set_xticks(x)
    ax.set_xticklabels(pivot.index.astype(str), rotation=25, ha="right")
    ax.set_ylabel("Rows including node 0")
    ax.set_title("Fixed Source/Reference Node Audit")
    ax.legend(frameon=False)
    ax.grid(axis="y", alpha=0.25)
    fig.tight_layout()
    fig.savefig(path, dpi=220)
    plt.close(fig)
    return path


def plot_stress_clean_nnls(strategies: pd.DataFrame, stress_label: str, output: Path) -> Path:
    path = output / "expanded_clean_nnls_placement_comparison.png"
    data = clean_nnls(strategies)
    data = data[data["dataset"] == stress_label].sort_values("mean_graph_localisation_error", ascending=False).copy()
    colors = [CLASS_COLORS.get(cls, CLASS_COLORS["unknown"]) for cls in data["placement_evidence_class"]]
    fig, ax = plt.subplots(figsize=(11.8, max(5.8, 0.34 * len(data) + 2.2)))
    ylabels = data["placement_sensor_label"].astype(str)
    ax.barh(ylabels, data["mean_graph_localisation_error"], color=colors)
    xmax = max(float(data["mean_graph_localisation_error"].max()) * 1.20, 0.5)
    for _, row in data.iterrows():
        ax.text(
            min(float(row["mean_graph_localisation_error"]) + 0.04, xmax - 0.12),
            row["placement_sensor_label"],
            f"top3 {float(row['top3_any_hit_rate']):.2f}",
            va="center",
            fontsize=8.5,
        )
    ax.set_xlim(0, xmax)
    ax.set_xlabel("Mean graph localisation error (hops)")
    ax.set_title(f"{stress_label}: Clean NNLS by Placement and Sensor Count")
    ax.grid(axis="x", alpha=0.25)
    handles = [
        plt.Line2D([0], [0], marker="s", linestyle="", color=color, label=label.replace("_", " "))
        for label, color in CLASS_COLORS.items()
        if label in set(data["placement_evidence_class"])
    ]
    ax.legend(handles=handles, frameon=False, loc="lower center", bbox_to_anchor=(0.5, -0.20), ncol=2)
    fig.tight_layout(rect=(0, 0.05, 1, 1))
    fig.savefig(path, dpi=220)
    plt.close(fig)
    return path


def plot_cross_dataset_heatmap(strategies: pd.DataFrame, output: Path) -> Path:
    path = output / "cross_dataset_clean_nnls_graph_error_heatmap.png"
    data = clean_nnls(strategies)
    data = data[data["placement_evidence_class"].isin({"current_reference", "deployable_generated"})].copy()
    data = data.sort_values(["sensor_count", "placement"])
    dataset_order = sorted(data["dataset"].unique(), key=dataset_sort_key)
    row_order = sorted(data["placement_sensor_label"].unique(), key=lambda value: (int(str(value).rsplit("=", 1)[-1]), str(value)))
    pivot = data.pivot_table(index="placement_sensor_label", columns="dataset", values="mean_graph_localisation_error", aggfunc="mean")
    pivot = pivot.reindex(row_order).reindex(columns=dataset_order)
    fig, ax = plt.subplots(figsize=(max(8.0, 1.2 * len(dataset_order) + 4.0), max(5.2, 0.34 * len(row_order) + 2.0)))
    matrix = pivot.to_numpy(dtype=float)
    image = ax.imshow(matrix, cmap="YlGnBu_r", aspect="auto")
    ax.set_xticks(np.arange(len(pivot.columns)))
    ax.set_xticklabels(pivot.columns, rotation=25, ha="right")
    ax.set_yticks(np.arange(len(pivot.index)))
    ax.set_yticklabels(pivot.index)
    ax.set_title("Clean NNLS Mean Graph Error: Current and Deployable Rows")
    for i in range(matrix.shape[0]):
        for j in range(matrix.shape[1]):
            value = matrix[i, j]
            if np.isfinite(value):
                ax.text(j, i, f"{value:.2f}", ha="center", va="center", fontsize=8, color="#111827")
    cbar = fig.colorbar(image, ax=ax)
    cbar.set_label("Mean graph error (hops)")
    fig.tight_layout()
    fig.savefig(path, dpi=220)
    plt.close(fig)
    return path


def plot_current_noise_gap(strategies: pd.DataFrame, output: Path) -> Path:
    path = output / "current_clean_vs_scenario_noisy_gap.png"
    data = strategies[(strategies["placement"] == "current") & (strategies["model"] == "nnls")].copy()
    dataset_order = sorted(data["dataset"].unique(), key=dataset_sort_key)
    modes = [mode for mode in ("clean", "synthetic_noise", "scenario_noisy") if mode in set(data["measurement_mode"])]
    pivot = data.pivot_table(index="dataset", columns="measurement_mode", values="mean_graph_localisation_error", aggfunc="mean")
    pivot = pivot.reindex(dataset_order).reindex(columns=modes)
    fig, ax = plt.subplots(figsize=(max(9.0, 1.0 * len(dataset_order) + 4.0), 5.2))
    x = np.arange(len(pivot.index))
    width = min(0.24, 0.72 / max(1, len(modes)))
    colors = {"clean": "#2563eb", "synthetic_noise": "#d97706", "scenario_noisy": "#dc2626"}
    for i, mode in enumerate(modes):
        ax.bar(x + (i - (len(modes) - 1) / 2) * width, pivot[mode], width, label=mode.replace("_", " "), color=colors.get(mode, "#6b7280"))
    ax.set_xticks(x)
    ax.set_xticklabels(pivot.index.astype(str), rotation=25, ha="right")
    ax.set_ylabel("Mean graph localisation error (hops)")
    ax.set_title("Current Placement: Clean vs Noise Measurement Modes")
    ax.legend(frameon=False)
    ax.grid(axis="y", alpha=0.25)
    fig.tight_layout()
    fig.savefig(path, dpi=220)
    plt.close(fig)
    return path


def plot_residual_vs_error(strategies: pd.DataFrame, output: Path) -> Path:
    path = output / "residual_vs_graph_error_all_models.png"
    data = strategies[strategies["measurement_mode"] == "clean"].copy()
    fig, ax = plt.subplots(figsize=(9.2, 6.0))
    for model, sub in data.groupby("model"):
        ax.scatter(
            np.maximum(sub["mean_residual_norm"].astype(float), 1e-18),
            sub["mean_graph_localisation_error"].astype(float),
            label=model,
            marker=MODEL_MARKERS.get(model, "o"),
            s=55,
            alpha=0.78,
            edgecolor="#111827",
            linewidth=0.25,
        )
    ax.set_xscale("log")
    ax.set_xlabel("Mean residual norm (log scale; diagnostic only)")
    ax.set_ylabel("Mean graph localisation error (hops)")
    ax.set_title("Residual Fit Does Not Rank Localisation")
    ax.grid(alpha=0.25, which="both")
    ax.legend(frameon=False, fontsize=8)
    fig.tight_layout()
    fig.savefig(path, dpi=220)
    plt.close(fig)
    return path


def plot_node56_family(strategies: pd.DataFrame, output: Path) -> Path | None:
    data = clean_nnls(strategies).copy()
    data["node56_family_max_abs_corr"] = pd.to_numeric(data.get("node56_family_max_abs_corr"), errors="coerce")
    data = data[np.isfinite(data["node56_family_max_abs_corr"])].copy()
    if data.empty:
        return None
    path = output / "node56_family_correlation_vs_error.png"
    data["node56_family_correlation_gap_ppm"] = (1.0 - data["node56_family_max_abs_corr"].astype(float)) * 1_000_000.0
    fig, ax = plt.subplots(figsize=(9.4, 6.0))
    for cls, sub in data.groupby("placement_evidence_class"):
        ax.scatter(
            sub["node56_family_correlation_gap_ppm"].astype(float),
            sub["mean_graph_localisation_error"].astype(float),
            s=70 + 150 * sub["top3_any_hit_rate"].astype(float),
            label=cls.replace("_", " "),
            color=CLASS_COLORS.get(cls, CLASS_COLORS["unknown"]),
            alpha=0.82,
            edgecolor="#111827",
            linewidth=0.35,
        )
    ax.set_xlabel("Node-56-family separation from perfect correlation, (1 - max corr) x 1e6")
    ax.set_ylabel("Mean graph localisation error (hops)")
    ax.set_title("Node-56 Family: Correlation Gaps vs Localisation")
    ax.grid(alpha=0.25)
    ax.legend(frameon=False, fontsize=8, loc="lower center", bbox_to_anchor=(0.5, -0.31), ncol=2)
    fig.tight_layout(rect=(0, 0.10, 1, 1))
    fig.savefig(path, dpi=220)
    plt.close(fig)
    return path


def plot_topk_scorecard(scorecard: pd.DataFrame, stress_label: str, output: Path) -> Path:
    path = output / "key_rows_topk_scorecard.png"
    data = scorecard[scorecard["dataset"] == stress_label].copy()
    order = ["current_reference", "best_deployable_generated", "best_diagnostic_or_probe"]
    data["row_type"] = pd.Categorical(data["row_type"], categories=order, ordered=True)
    data = data.sort_values("row_type")
    metrics = ["top1_any_hit_rate", "top3_any_hit_rate", "top5_any_hit_rate", "top3_all_hit_rate"]
    labels = ["Top-1 any", "Top-3 any", "Top-5 any", "Top-3 all"]
    fig, ax = plt.subplots(figsize=(9.5, 5.3))
    x = np.arange(len(metrics))
    width = min(0.24, 0.72 / max(1, len(data)))
    for i, (_, row) in enumerate(data.iterrows()):
        offset = (i - (len(data) - 1) / 2) * width
        color = CLASS_COLORS.get(row["evidence_class"], CLASS_COLORS["unknown"])
        label = f"{str(row['row_type']).replace('_', ' ')}: {row['placement']} s={int(row['sensor_count'])}"
        ax.bar(x + offset, [row[m] for m in metrics], width, label=label, color=color)
    ax.set_xticks(x)
    ax.set_xticklabels(labels)
    ax.set_ylim(0, 1.05)
    ax.set_ylabel("Hit rate")
    ax.set_title(f"{stress_label}: Key Rows Top-k Localisation Rates")
    ax.grid(axis="y", alpha=0.25)
    ax.legend(frameon=False, fontsize=8)
    fig.tight_layout()
    fig.savefig(path, dpi=220)
    plt.close(fig)
    return path


def write_report(output: Path, paths: list[Path], strategies: pd.DataFrame, node0: pd.DataFrame, scorecard: pd.DataFrame, stress_label: str) -> Path:
    path = output / "visual_summary_report.md"
    current = scorecard[(scorecard["dataset"] == stress_label) & (scorecard["row_type"] == "current_reference")].iloc[0]
    deployable = scorecard[(scorecard["dataset"] == stress_label) & (scorecard["row_type"] == "best_deployable_generated")].head(1)
    diagnostic = scorecard[(scorecard["dataset"] == stress_label) & (scorecard["row_type"] == "best_diagnostic_or_probe")].head(1)
    expanded_sources = sorted(source for source in strategies["source_run"].astype(str).unique() if source != "stabilized_baseline")
    expanded_labels = sorted(strategies[strategies["source_run"].astype(str).isin(expanded_sources)]["dataset"].unique(), key=dataset_sort_key)
    node0_expanded = int(node0[node0["source_run"].astype(str).isin(expanded_sources)]["node0_raw_rows"].sum()) if not node0.empty else 0
    lines = [
        "# Expanded Sensor-Density Visual Summary",
        "",
        "This folder summarizes the expanded node/sensor-density benchmark phase. Existing stabilized baselines are included only as labelled comparators; versioned expanded outputs remain separate from historical results.",
        "",
        "## Headline Metrics",
        "",
        f"- Expanded source run(s): `{', '.join(expanded_sources) if expanded_sources else 'none'}`.",
        f"- Expanded datasets included: `{', '.join(expanded_labels) if expanded_labels else 'none'}`.",
        f"- Expanded raw rows containing node 0: `{node0_expanded}`.",
        f"- Current stress row `{stress_label}` clean NNLS: mean graph error `{current['mean_graph_localisation_error']:.2f}`, top-3 any-hit `{current['top3_any_hit_rate']:.2f}`.",
    ]
    if not deployable.empty:
        row = deployable.iloc[0]
        lines.append(
            f"- Best deployable stress row: `{row['placement']}` with `{int(row['sensor_count'])}` sensors, mean graph error `{row['mean_graph_localisation_error']:.2f}`, top-3 any-hit `{row['top3_any_hit_rate']:.2f}`."
        )
    if not diagnostic.empty:
        row = diagnostic.iloc[0]
        lines.append(
            f"- Best diagnostic/oracle stress row: `{row['placement']}` with mean graph error `{row['mean_graph_localisation_error']:.2f}`. This is diagnostic evidence, not deployable evidence."
        )
    lines.extend(
        [
            "",
            "Residual norm is retained as a fit diagnostic only. Deployable rows are not ranked using diagnostic/oracle rows such as `ambiguity_family_cover`.",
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
            "### `node0_audit_historical_vs_expanded.png`",
            "",
            "Checks whether fixed source/reference node 0 appears in any raw placement rows. Historical stabilized-baseline context is shown separately from versioned expanded rows.",
            "",
            "### `expanded_clean_nnls_placement_comparison.png`",
            "",
            "Shows clean-measurement NNLS graph localisation error for the largest available stress dataset, separated by placement, sensor count, and evidence class.",
            "",
            "### `cross_dataset_clean_nnls_graph_error_heatmap.png`",
            "",
            "Compares current-reference and deployable-generated clean NNLS rows across datasets. Diagnostic/oracle rows are excluded from this deployment-facing heatmap.",
            "",
            "### `current_clean_vs_scenario_noisy_gap.png`",
            "",
            "Compares the current placement under clean, synthetic-noise, and scenario-noisy measurement modes where those rows exist. Clean alternative rows should not be mixed with noisy current rows without this label.",
            "",
            "### `residual_vs_graph_error_all_models.png`",
            "",
            "Shows that sensor-space residual and graph localisation can remain misaligned. This is a diagnostic plot, not a localisation ranking.",
            "",
            "### `node56_family_correlation_vs_error.png`",
            "",
            "Included when node 56 exists. It tracks whether node-56-family correlation changes with placement without claiming the ambiguity has disappeared. For generated graph sizes beyond the original n60 case, this is a fixed node-ID diagnostic unless the family is explicitly re-derived for that graph.",
            "",
            "### `key_rows_topk_scorecard.png`",
            "",
            "Compares top-k rates for current, best deployable, and best diagnostic/oracle rows on the largest available stress dataset.",
            "",
            "## Tables",
            "",
            "- `expanded_visual_metric_bundle.csv`: all strategy-summary rows with dataset labels.",
            "- `deployable_diagnostic_scorecard.csv`: current, best deployable, and best diagnostic/oracle rows per dataset.",
            "- `node0_audit.csv`: raw node-0 row counts by dataset/source run.",
        ]
    )
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return path


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.ArgumentDefaultsHelpFormatter)
    parser.add_argument("--expanded-results-root", type=Path, default=RESULTS / DEFAULT_VERSION)
    parser.add_argument("--sensor-subdir", default=DEFAULT_SENSOR_SUBDIR)
    parser.add_argument("--output-dir", type=Path, default=RESULTS / f"{DEFAULT_VERSION}_visual_summary")
    parser.add_argument("--include-stabilized-baselines", action=argparse.BooleanOptionalAction, default=True)
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    args.output_dir.mkdir(parents=True, exist_ok=True)
    strategies, node0 = discover_inputs(args.expanded_results_root, args.sensor_subdir, args.include_stabilized_baselines)
    if strategies.empty:
        raise RuntimeError("No strategy summary inputs were found.")

    scorecard = scorecard_rows(strategies)
    stress_label = stress_dataset_label(strategies)
    strategies.to_csv(args.output_dir / "expanded_visual_metric_bundle.csv", index=False)
    scorecard.to_csv(args.output_dir / "deployable_diagnostic_scorecard.csv", index=False)
    node0.to_csv(args.output_dir / "node0_audit.csv", index=False)

    paths: list[Path] = [
        plot_node0_audit(node0, args.output_dir),
        plot_stress_clean_nnls(strategies, stress_label, args.output_dir),
        plot_cross_dataset_heatmap(strategies, args.output_dir),
        plot_current_noise_gap(strategies, args.output_dir),
        plot_residual_vs_error(strategies, args.output_dir),
    ]
    node56_path = plot_node56_family(strategies, args.output_dir)
    if node56_path is not None:
        paths.append(node56_path)
    paths.append(plot_topk_scorecard(scorecard, stress_label, args.output_dir))
    report = write_report(args.output_dir, paths, strategies, node0, scorecard, stress_label)
    print(f"Wrote {len(paths)} figures and summary tables to {args.output_dir}")
    print(f"Report: {report}")


if __name__ == "__main__":
    main()
