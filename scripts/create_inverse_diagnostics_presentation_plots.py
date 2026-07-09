"""Create simplified, annotated plots for the inverse diagnostics summary."""

from __future__ import annotations

import json
import os
from pathlib import Path

os.environ.setdefault("MPLCONFIGDIR", "/tmp/p4p-matplotlib-cache")

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.ticker import PercentFormatter
import numpy as np
import pandas as pd


ROOT = Path(__file__).resolve().parents[1]
RESULTS_ROOT = ROOT / "results" / "current"
OUTPUT_DIR = RESULTS_ROOT / "inverse_diagnostics_presentation"

DATASETS = {
    "titahi_bay_gloaming_hill_n45_sensors8": "n45 / 8 sensors",
    "titahi_bay_gloaming_hill_n45_sensors12": "n45 / 12 sensors",
    "titahi_bay_gloaming_hill_n60_sensors12": "n60 / 12 sensors",
}

COLORS = {
    "ols": "#d55e00",
    "stable": "#0072b2",
    "regional": "#009e73",
    "neutral": "#6b7280",
    "light": "#d1d5db",
}


def _method_display_name(method: str) -> str:
    if method == "ols_pinv_clipped":
        return "clipped OLS"
    if method == "ols_pinv_raw":
        return "raw OLS"
    if method.startswith("ridge_alpha"):
        return "ridge"
    if method.startswith("lasso_alpha"):
        return "lasso"
    if method.startswith("tsvd_"):
        parts = method.split("_")
        k_part = next((part for part in parts if part.startswith("k")), "k?")
        clipped = " clipped" if method.endswith("_clipped") else ""
        return f"TSVD {k_part}{clipped}"
    return method.replace("_", " ")


def _base(dataset: str) -> Path:
    return RESULTS_ROOT / dataset / "inverse_diagnostics"


def _caption(fig: plt.Figure, text: str) -> None:
    fig.text(
        0.02,
        0.015,
        text,
        ha="left",
        va="bottom",
        fontsize=10,
        color="#374151",
        bbox={"boxstyle": "round,pad=0.35", "facecolor": "#f9fafb", "edgecolor": "#d1d5db"},
    )


def _save(fig: plt.Figure, filename: str) -> Path:
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    path = OUTPUT_DIR / filename
    fig.tight_layout(rect=(0.02, 0.10, 0.98, 0.92))
    fig.savefig(path, dpi=240, bbox_inches="tight")
    plt.close(fig)
    return path


def _ols_summary() -> pd.DataFrame:
    rows = []
    for dataset, label in DATASETS.items():
        df = pd.read_csv(_base(dataset) / "ols_instability" / "ols_instability_summary.csv")
        raw = df[df["method"] == "ols_pinv_raw"].iloc[0].to_dict()
        best = df.sort_values(["top3_any_hit_rate", "median_graph_localisation_error"], ascending=[False, True]).iloc[0].to_dict()
        rows.append(
            {
                "dataset": dataset,
                "label": label,
                "rank": raw["rank"],
                "unknowns": raw["num_unknowns"],
                "nullity": raw["nullity"],
                "effective_rank": raw["effective_rank_entropy"],
                "condition_number": raw["condition_number"],
                "raw_residual": raw["median_sensor_residual_norm"],
                "raw_graph_error": raw["median_graph_localisation_error"],
                "raw_top3": raw["top3_any_hit_rate"],
                "raw_sparsity": raw["median_prediction_sparsity"],
                "best_method": best["method"],
                "best_method_label": _method_display_name(str(best["method"])),
                "best_residual": best["median_sensor_residual_norm"],
                "best_graph_error": best["median_graph_localisation_error"],
                "best_top3": best["top3_any_hit_rate"],
            }
        )
    return pd.DataFrame(rows)


def _topology_summary() -> tuple[pd.DataFrame, pd.DataFrame]:
    node_frames = []
    corr_rows = []
    for dataset, label in DATASETS.items():
        node = pd.read_csv(_base(dataset) / "topology_analysis" / "node_topology_error_analysis.csv")
        node["dataset"] = dataset
        node["label"] = label
        node_frames.append(node)
        corr = pd.read_csv(_base(dataset) / "topology_analysis" / "topology_metric_correlations.csv")
        nearest = corr[
            (corr["metric"] == "nearest_sensor_distance_hops")
            & (corr["outcome"].isin(["mean_graph_localisation_error", "top3_any_hit_rate", "top1_any_hit_rate"]))
        ].copy()
        nearest["dataset"] = dataset
        nearest["label"] = label
        corr_rows.append(nearest)
    return pd.concat(node_frames, ignore_index=True), pd.concat(corr_rows, ignore_index=True)


def _effective_summary() -> pd.DataFrame:
    rows = []
    for dataset, label in DATASETS.items():
        df = pd.read_csv(_base(dataset) / "effective_network" / "effective_network_summary.csv")
        best = df.iloc[0].to_dict()
        rows.append({"dataset": dataset, "label": label, **best})
    return pd.DataFrame(rows)


def plot_task1_observability() -> Path:
    df = _ols_summary()
    y = np.arange(len(df))
    height = 0.32
    fig, ax = plt.subplots(figsize=(10.5, 5.4))
    ax.barh(y + height / 2, df["unknowns"], height, color=COLORS["light"], label="Leak-node unknowns")
    ax.barh(y - height / 2, df["rank"], height, color=COLORS["stable"], label="Observable sensor directions")
    for i, row in df.iterrows():
        ax.text(row["unknowns"] + 0.8, i + height / 2, f"{int(row['unknowns'])}", va="center", fontsize=9)
        ax.text(row["rank"] + 0.8, i - height / 2, f"{int(row['rank'])}", va="center", fontsize=9)
        ax.text(
            float(df["unknowns"].max()) + 3.5,
            i,
            f"{int(row['nullity'])} unobservable\n"
            f"eff. rank {row['effective_rank']:.1f}",
            va="center",
            fontsize=9,
            color="#374151",
        )
    ax.set_xlim(0, float(df["unknowns"].max()) + 18)
    ax.set_yticks(y)
    ax.set_yticklabels(df["label"])
    ax.invert_yaxis()
    ax.set_ylim(len(df) - 0.45, -0.85)
    ax.set_xlabel("Number of directions")
    ax.set_title("More leak nodes than observable sensor directions", fontsize=13, weight="bold")
    ax.grid(axis="x", alpha=0.25)
    ax.legend(loc="upper left", frameon=False)
    _caption(fig, "Summary link: OLS is unstable because most node-level leak combinations are not observable from the sensors.")
    return _save(fig, "task1_observability_rank_vs_unknowns.png")


def plot_task1_fit_vs_localisation() -> Path:
    df = _ols_summary()
    x = np.arange(len(df))
    width = 0.34
    fig, axes = plt.subplots(1, 2, figsize=(13.2, 5.8), gridspec_kw={"width_ratios": [1, 1.1]})

    residual_ax = axes[0]
    residual_ax.bar(x - width / 2, df["raw_residual"], width, color=COLORS["ols"], label="Raw OLS")
    residual_ax.bar(x + width / 2, df["best_residual"], width, color=COLORS["stable"], label="Best stabilised method")
    residual_ax.set_yscale("log")
    residual_ax.set_ylim(1e-17, max(float(df["best_residual"].max()) * 8.0, 1e-1))
    residual_ax.set_xticks(x)
    residual_ax.set_xticklabels(df["label"], rotation=12)
    residual_ax.set_ylabel("Median sensor residual norm")
    residual_ax.set_title("Residual fit at sensors", fontsize=11, weight="bold")
    residual_ax.grid(axis="y", alpha=0.25, which="both")
    for i, row in df.iterrows():
        residual_ax.annotate(
            f"{row['raw_residual']:.1e}",
            (i - width / 2, row["raw_residual"]),
            xytext=(0, 8),
            textcoords="offset points",
            ha="center",
            fontsize=8.3,
        )
        residual_ax.annotate(
            f"{row['best_residual']:.1e}",
            (i + width / 2, row["best_residual"]),
            xytext=(0, 8),
            textcoords="offset points",
            ha="center",
            fontsize=8.3,
        )

    error_ax = axes[1]
    error_ax.bar(x - width / 2, df["raw_graph_error"], width, color=COLORS["ols"], label="Raw OLS")
    error_ax.bar(x + width / 2, df["best_graph_error"], width, color=COLORS["stable"], label="Best stabilised method")
    error_ax.set_xticks(x)
    error_ax.set_xticklabels(df["label"], rotation=12)
    error_ax.set_ylabel("Median graph localisation error (hops)")
    error_ax.set_title("Localisation quality", fontsize=11, weight="bold")
    error_ax.set_ylim(0, float(max(df["raw_graph_error"].max(), df["best_graph_error"].max())) + 0.9)
    error_ax.grid(axis="y", alpha=0.25)
    for i, row in df.iterrows():
        error_ax.annotate(
            f"top-3 {row['raw_top3']:.0%}",
            (i - width / 2, row["raw_graph_error"]),
            xytext=(0, 8),
            textcoords="offset points",
            ha="center",
            fontsize=8.5,
        )
        error_ax.annotate(
            f"{row['best_method_label']}\ntop-3 {row['best_top3']:.0%}",
            (i + width / 2, row["best_graph_error"]),
            xytext=(0, 8),
            textcoords="offset points",
            ha="center",
            fontsize=8.3,
        )

    handles, labels = error_ax.get_legend_handles_labels()
    fig.legend(handles, labels, frameon=False, loc="upper center", ncol=2, bbox_to_anchor=(0.52, 0.94))
    fig.suptitle("Near-perfect sensor fit can still miss the leak", fontsize=13, weight="bold")
    _caption(fig, "Summary link: residuals are shown directly; in n60/12 raw OLS has residual 2.9e-15 but 5.5-hop median error.")
    return _save(fig, "task1_low_residual_vs_localisation.png")


def plot_task2_sensor_distance() -> Path:
    nodes, corrs = _topology_summary()
    fig, ax = plt.subplots(figsize=(10.5, 5.6))
    palette = ["#0072b2", "#009e73", "#d55e00"]
    for colour, (dataset, label) in zip(palette, DATASETS.items()):
        sub = nodes[(nodes["dataset"] == dataset) & (nodes["true_leak_frequency"].fillna(0) > 0)].copy()
        grouped = (
            sub.groupby("nearest_sensor_distance_hops", as_index=False)
            .agg(top3_any_hit_rate=("top3_any_hit_rate", "mean"), mean_error=("mean_graph_localisation_error", "mean"))
            .sort_values("nearest_sensor_distance_hops")
        )
        metric_corr = corrs[
            (corrs["dataset"] == dataset)
            & (corrs["metric"] == "nearest_sensor_distance_hops")
            & (corrs["outcome"] == "top3_any_hit_rate")
        ]
        rho = metric_corr["spearman"].iloc[0] if not metric_corr.empty else np.nan
        ax.plot(
            grouped["nearest_sensor_distance_hops"],
            grouped["top3_any_hit_rate"],
            marker="o",
            linewidth=2.4,
            markersize=7,
            color=colour,
            label=f"{label} (trend {rho:.2f})",
        )
    ax.set_xlabel("Nearest sensor distance (hops)")
    ax.set_ylabel("Average top-3 hit rate")
    ax.yaxis.set_major_formatter(PercentFormatter(1.0))
    ax.set_ylim(-0.05, 1.05)
    ax.set_xticks([0, 1, 2, 3])
    ax.set_title("Leaks farther from sensors are harder to localise", fontsize=13, weight="bold")
    ax.grid(alpha=0.25)
    ax.legend(title="Dataset and distance trend", frameon=False, loc="lower left")
    _caption(fig, "Summary link: sensor placement is a strong topology signal; top-3 hit rate drops as leak nodes move farther from sensors.")
    return _save(fig, "task2_sensor_distance_vs_error_clean.png")


def plot_task2_confusions() -> Path:
    rows = []
    for dataset, label in DATASETS.items():
        df = pd.read_csv(_base(dataset) / "topology_analysis" / "commonly_confused_node_pairs.csv")
        if df.empty:
            continue
        primary = df[df["method"].str.startswith("ridge_alpha", na=False)]
        if primary.empty:
            primary = df
        top = primary.head(5).copy()
        top["label"] = label
        top["pair"] = top["true_node"].astype(str) + " -> " + top["predicted_node"].astype(str)
        rows.append(top)
    data = pd.concat(rows, ignore_index=True) if rows else pd.DataFrame()
    fig, ax = plt.subplots(figsize=(10.5, 5.8))
    if data.empty:
        ax.text(0.5, 0.5, "No confusion pairs found", ha="center", va="center")
    else:
        data = data[data["mean_graph_error"] > 0].copy()
        data["plot_label"] = data["label"] + ": " + data["pair"]
        data = data.sort_values(["count", "mean_graph_error"], ascending=[False, False]).head(8)
        data = data.sort_values("count", ascending=True)
        if data.empty:
            ax.text(0.5, 0.5, "No non-zero-error confusion pairs found", ha="center", va="center")
        else:
            ax.barh(data["plot_label"], data["count"], color=COLORS["stable"])
            for i, row in enumerate(data.itertuples(index=False)):
                ax.text(row.count + 0.08, i, f"{row.count} cases, {row.mean_graph_error:.1f} hops avg", va="center", fontsize=9)
            ax.set_xlim(0, data["count"].max() + 1.6)
            ax.set_xlabel("Top-1 predictions using this wrong pair")
            ax.set_title("Repeated wrong-node predictions reveal ambiguity", fontsize=13, weight="bold")
            ax.grid(axis="x", alpha=0.25)
    _caption(fig, "Summary link: repeated confusion pairs show localisation failure is structured, not random noise.")
    return _save(fig, "task2_common_confusions_clean.png")


def plot_task3_regional_benefit() -> Path:
    df = _effective_summary()
    x = np.arange(len(df))
    width = 0.34
    fig, ax = plt.subplots(figsize=(10.5, 6.0))
    ax.bar(x - width / 2, df["mean_direct_graph_error"], width, label="Direct node-level inverse", color=COLORS["light"], edgecolor="#6b7280")
    ax.bar(x + width / 2, df["mean_refined_graph_error"], width, label="Region then local refinement", color=COLORS["regional"])
    for i, row in df.iterrows():
        ax.annotate(
            f"{row['grouping_method']}\nk={int(row['cluster_count'])}, {str(row['solver']).upper()}\n{row['mean_search_space_reduction']:.0%} fewer candidates",
            (i + width / 2, row["mean_refined_graph_error"]),
            xytext=(0, 10),
            textcoords="offset points",
            ha="center",
            fontsize=8.5,
        )
    ax.set_xticks(x)
    ax.set_xticklabels(df["label"])
    ax.set_ylabel("Mean graph localisation error (hops)")
    ax.set_title("Regional refinement reduces localisation error", fontsize=13, weight="bold")
    ax.grid(axis="y", alpha=0.25)
    ax.legend(frameon=False)
    _caption(fig, "Summary link: the hardest n60/12 case improves from 5.06 direct graph error to 2.26 after regional refinement.")
    return _save(fig, "task3_direct_vs_regional_clean.png")


def plot_task3_accuracy_tradeoff() -> Path:
    df = _effective_summary()
    x = np.arange(len(df))
    width = 0.54
    fig, ax = plt.subplots(figsize=(9.5, 5.8))
    bars = ax.bar(x, df["mean_search_space_reduction"], width, color=COLORS["regional"], alpha=0.85, label="Search-space reduction")
    ax.scatter(x, df["node_top3_any_hit_rate"], marker="D", s=95, color=COLORS["stable"], zorder=3, label="Node top-3 hit rate")
    for i, row in df.iterrows():
        ax.text(i, row["mean_search_space_reduction"] + 0.035, f"{row['mean_search_space_reduction']:.0%} fewer nodes", ha="center", fontsize=8.5)
        top3_offset = -18 if row["node_top3_any_hit_rate"] >= 0.97 else 14
        ax.annotate(
            f"top-3 {row['node_top3_any_hit_rate']:.0%}",
            (i, row["node_top3_any_hit_rate"]),
            xytext=(0, top3_offset),
            textcoords="offset points",
            ha="center",
            fontsize=8.5,
        )
        ax.text(i, 0.05, f"{row['grouping_method']}\nk={int(row['cluster_count'])}", ha="center", va="bottom", fontsize=8.5, color="#f9fafb")
    ax.set_xticks(x)
    ax.set_xticklabels(df["label"])
    ax.set_ylim(0, 1.08)
    ax.set_yticks(np.linspace(0, 1.0, 6))
    ax.yaxis.set_major_formatter(PercentFormatter(1.0))
    ax.set_ylabel("Rate")
    ax.set_title("Regional models narrow the search while keeping high top-3 recall", fontsize=13, weight="bold")
    ax.grid(axis="y", alpha=0.25)
    ax.legend(frameon=False, loc="upper left")
    _caption(fig, "Summary link: regional modelling is useful even when accuracy is similar because it narrows candidate nodes and improves interpretability.")
    return _save(fig, "task3_accuracy_search_space_tradeoff.png")


def write_plot_index(paths: list[Path]) -> Path:
    index = OUTPUT_DIR / "plot_index.md"
    lines = [
        "# Inverse Diagnostics Presentation Plots",
        "",
        "These plots are simplified companions for `results/current/inverse_diagnostics_executive_summary.md`.",
        "The image titles avoid task labels so they work as standalone meeting figures; the mapping below connects each figure to the analysis stage.",
        "",
        "## Recommended Send Set",
        "",
        "1. `task1_observability_rank_vs_unknowns.png`",
        "   - Use for Task 1: explains why the inverse problem is underdetermined and low-rank.",
        "2. `task1_low_residual_vs_localisation.png`",
        "   - Use for Task 1: shows that near-zero OLS residual does not imply good localisation.",
        "3. `task2_sensor_distance_vs_error_clean.png`",
        "   - Use for Task 2: shows that localisation errors are spatially/topologically structured.",
        "4. `task2_common_confusions_clean.png`",
        "   - Use for Task 2: shows repeated node confusions and motivates ambiguity/region language.",
        "5. `task3_direct_vs_regional_clean.png`",
        "   - Use for Task 3: compares direct node-level inverse against region-then-local refinement.",
        "6. `task3_accuracy_search_space_tradeoff.png`",
        "   - Use for Task 3: shows the accuracy/search-space/interpretability tradeoff.",
        "",
        "## Generated Files",
        "",
    ]
    for path in paths:
        lines.append(f"- `{path.name}`")
    index.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return index


def main() -> None:
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    paths = [
        plot_task1_observability(),
        plot_task1_fit_vs_localisation(),
        plot_task2_sensor_distance(),
        plot_task2_confusions(),
        plot_task3_regional_benefit(),
        plot_task3_accuracy_tradeoff(),
    ]
    index = write_plot_index(paths)
    print(f"Wrote {len(paths)} plots and index to {OUTPUT_DIR}")
    print(index)


if __name__ == "__main__":
    main()
