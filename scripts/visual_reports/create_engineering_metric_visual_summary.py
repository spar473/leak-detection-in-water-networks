"""Create clean visual summaries for engineering-aware localisation metrics.

The script reads regenerated full-experiment outputs under ``results/current``
and writes a compact visual dashboard to one dedicated folder. It does not
modify per-dataset result folders.
"""

from __future__ import annotations

import argparse
import json
import os
from pathlib import Path

os.environ.setdefault("MPLCONFIGDIR", "/tmp/p4p-matplotlib-cache")

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd


DEFAULT_DATASETS = (
    "titahi_bay_gloaming_hill_n45_sensors8",
    "titahi_bay_gloaming_hill_n45_sensors12",
    "titahi_bay_gloaming_hill_n60_sensors12",
)

METHOD_COLORS = {
    "OLS": "#6d28d9",
    "Ridge": "#2563eb",
    "LASSO": "#dc2626",
}

METHOD_ORDER = ("OLS", "Ridge", "LASSO")
PRIMARY_SORT = [
    "mean_graph_distance",
    "mean_geographic_error_m",
    "within_2_hop_accuracy",
    "top_5_accuracy",
    "mean_residual_norm",
]
PRIMARY_ASC = [True, True, False, False, True]


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--results-root", type=Path, default=Path("results/current"))
    parser.add_argument("--output-dir", type=Path, default=Path("results/current/engineering_metric_visual_summary"))
    parser.add_argument("--datasets", nargs="*", default=list(DEFAULT_DATASETS))
    return parser.parse_args()


def short_dataset(name: str) -> str:
    return name.replace("titahi_bay_gloaming_hill_", "")


def load_metric_bundle(results_root: Path, datasets: list[str]) -> tuple[pd.DataFrame, pd.DataFrame]:
    rows = []
    per_case = []
    for dataset in datasets:
        summary_path = results_root / dataset / "full_experiment" / "tables" / "ols_ridge_lasso_summary.json"
        case_path = results_root / dataset / "full_experiment" / "tables" / "ols_ridge_lasso_comparison.csv"
        if not summary_path.exists():
            raise FileNotFoundError(f"Missing summary JSON: {summary_path}")
        if not case_path.exists():
            raise FileNotFoundError(f"Missing comparison CSV: {case_path}")

        payload = json.loads(summary_path.read_text(encoding="utf-8"))
        best_method = str(payload.get("best_performing_method", {}).get("method", ""))
        for row in payload.get("by_method", []):
            item = dict(row)
            item["dataset"] = short_dataset(dataset)
            item["dataset_path_name"] = dataset
            item["is_best_method"] = item.get("method") == best_method
            rows.append(item)

        cases = pd.read_csv(case_path)
        cases["dataset"] = short_dataset(dataset)
        cases["dataset_path_name"] = dataset
        per_case.append(cases)

    bundle = pd.DataFrame(rows)
    cases_df = pd.concat(per_case, ignore_index=True) if per_case else pd.DataFrame()
    return bundle, cases_df


def ordered_methods(df: pd.DataFrame) -> list[str]:
    present = set(df["method"].astype(str))
    return [method for method in METHOD_ORDER if method in present] + sorted(present - set(METHOD_ORDER))


def savefig(path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    plt.tight_layout()
    plt.savefig(path, dpi=240)
    plt.close()


def plot_headline_scorecard(bundle: pd.DataFrame, output: Path) -> Path:
    datasets = list(bundle["dataset"].drop_duplicates())
    methods = ordered_methods(bundle)
    metric_specs = [
        ("mean_graph_distance", "Mean Graph\nDistance", False),
        ("mean_geographic_error_m", "Mean Geo\nError (m)", False),
        ("within_2_hop_accuracy", "Within\n2 Hops", True),
        ("top_5_accuracy", "Top-5\nExact", True),
    ]
    fig, axes = plt.subplots(2, 2, figsize=(12.0, 8.2))
    for ax, (metric, title, higher_is_better) in zip(axes.ravel(), metric_specs):
        table = bundle.pivot(index="dataset", columns="method", values=metric).reindex(index=datasets, columns=methods)
        image = ax.imshow(table.values, cmap="YlGnBu" if higher_is_better else "YlOrRd_r", aspect="auto")
        ax.set_xticks(np.arange(len(methods)))
        ax.set_xticklabels(methods)
        ax.set_yticks(np.arange(len(datasets)))
        ax.set_yticklabels(datasets)
        ax.set_title(title)
        for i in range(table.shape[0]):
            for j in range(table.shape[1]):
                value = table.iloc[i, j]
                text = "" if pd.isna(value) else (f"{value:.2f}" if abs(float(value)) < 10 else f"{value:.0f}")
                ax.text(j, i, text, ha="center", va="center", fontsize=9, color="#111827")
        fig.colorbar(image, ax=ax, fraction=0.046, pad=0.04)
    fig.suptitle("Engineering-Aware Localisation Scorecard", fontsize=15, fontweight="bold")
    path = output / "headline_engineering_scorecard.png"
    savefig(path)
    return path


def plot_method_ranking(bundle: pd.DataFrame, output: Path) -> Path:
    ranked = bundle.sort_values(PRIMARY_SORT, ascending=PRIMARY_ASC).copy()
    ranked["rank"] = ranked.groupby("dataset").cumcount() + 1
    best = ranked[ranked["rank"] == 1]
    datasets = list(bundle["dataset"].drop_duplicates())
    fig, axes = plt.subplots(1, 3, figsize=(14.0, 4.8), sharey=True)
    metrics = [
        ("mean_graph_distance", "Mean graph distance\n(lower better)"),
        ("mean_geographic_error_m", "Mean geographic error m\n(lower better)"),
        ("within_2_hop_accuracy", "Within 2-hop accuracy\n(higher better)"),
    ]
    y = np.arange(len(datasets))
    for ax, (metric, label) in zip(axes, metrics):
        for method in ordered_methods(bundle):
            values = []
            for dataset in datasets:
                sub = bundle[(bundle["dataset"] == dataset) & (bundle["method"] == method)]
                values.append(float(sub[metric].iloc[0]) if not sub.empty else np.nan)
            ax.scatter(values, y, s=120, label=method, color=METHOD_COLORS.get(method, "#111827"), alpha=0.85)
        for _, row in best.iterrows():
            ax.scatter([row[metric]], [datasets.index(row["dataset"])], s=260, facecolors="none", edgecolors="#111827", linewidths=1.8)
        ax.set_xlabel(label)
        ax.grid(axis="x", alpha=0.25)
    axes[0].set_yticks(y)
    axes[0].set_yticklabels(datasets)
    axes[-1].legend(loc="lower right")
    fig.suptitle("Best Method Highlighted By Primary Ranking", fontsize=15, fontweight="bold")
    path = output / "best_method_ranking_triptych.png"
    savefig(path)
    return path


def plot_tradeoff_scatter(bundle: pd.DataFrame, output: Path) -> Path:
    fig, ax = plt.subplots(figsize=(8.8, 6.2))
    for method in ordered_methods(bundle):
        sub = bundle[bundle["method"] == method]
        sizes = 200 + 900 * np.asarray(sub["top_5_accuracy"], dtype=float)
        scatter = ax.scatter(
            sub["mean_graph_distance"],
            sub["mean_geographic_error_m"],
            s=sizes,
            c=sub["within_2_hop_accuracy"],
            cmap="viridis",
            vmin=0,
            vmax=1,
            color=None,
            marker="o",
            edgecolors=METHOD_COLORS.get(method, "#111827"),
            linewidths=2.0,
            label=method,
            alpha=0.9,
        )
        for row in sub.itertuples(index=False):
            ax.annotate(str(row.dataset), (row.mean_graph_distance, row.mean_geographic_error_m), xytext=(5, 4), textcoords="offset points", fontsize=8)
    ax.set_xlabel("Mean graph distance (hops, lower is better)")
    ax.set_ylabel("Mean geographic error (m, lower is better)")
    ax.set_title("Localisation Tradeoff: Distance, Region Success, and Top-5")
    ax.grid(alpha=0.3)
    ax.legend(title="Marker outline")
    cbar = fig.colorbar(scatter, ax=ax)
    cbar.set_label("Within 2-hop accuracy")
    path = output / "localisation_tradeoff_scatter.png"
    savefig(path)
    return path


def plot_success_curves(bundle: pd.DataFrame, output: Path) -> Path:
    datasets = list(bundle["dataset"].drop_duplicates())
    fig, axes = plt.subplots(len(datasets), 3, figsize=(13.8, 3.5 * len(datasets)), sharey=True)
    if len(datasets) == 1:
        axes = np.asarray([axes])
    curve_specs = [
        ("Top-k Exact", [(1, "top_1_accuracy"), (3, "top_3_accuracy"), (5, "top_5_accuracy")], "k"),
        ("Within-Hop", [(1, "within_1_hop_accuracy"), (2, "within_2_hop_accuracy"), (3, "within_3_hop_accuracy")], "hop tolerance"),
        ("Inspection", [(3, "inspection_success_at_3_nodes"), (5, "inspection_success_at_5_nodes"), (10, "inspection_success_at_10_nodes")], "nodes inspected"),
    ]
    for row_idx, dataset in enumerate(datasets):
        data = bundle[bundle["dataset"] == dataset]
        for col_idx, (title, specs, xlabel) in enumerate(curve_specs):
            ax = axes[row_idx, col_idx]
            for method in ordered_methods(data):
                sub = data[data["method"] == method]
                if sub.empty:
                    continue
                xs = [x for x, _ in specs]
                ys = [float(sub[col].iloc[0]) for _, col in specs]
                ax.plot(xs, ys, marker="o", linewidth=1.8, color=METHOD_COLORS.get(method, "#111827"), label=method)
            ax.set_ylim(0, 1.02)
            ax.set_title(f"{dataset}: {title}")
            ax.set_xlabel(xlabel)
            ax.grid(alpha=0.3)
            if col_idx == 0:
                ax.set_ylabel("Success rate")
            if row_idx == 0 and col_idx == 2:
                ax.legend(loc="lower right")
    fig.suptitle("Success Curves For Dispatch-Friendly Metrics", fontsize=15, fontweight="bold")
    path = output / "success_curves_by_dataset.png"
    savefig(path)
    return path


def plot_residual_warning(cases: pd.DataFrame, output: Path) -> Path:
    fig, ax = plt.subplots(figsize=(8.8, 5.8))
    for method in ordered_methods(cases):
        sub = cases[cases["method"] == method]
        ax.scatter(
            sub["residual_norm"],
            sub["mean_graph_distance"],
            s=45,
            alpha=0.55,
            color=METHOD_COLORS.get(method, "#111827"),
            label=method,
        )
    ax.set_xscale("symlog", linthresh=1e-4)
    ax.set_xlabel("Residual norm (symlog)")
    ax.set_ylabel("Graph localisation error (hops)")
    ax.set_title("Low Residual Does Not Guarantee Good Localisation")
    ax.grid(alpha=0.3, which="both")
    ax.legend()
    path = output / "residual_vs_graph_error_warning.png"
    savefig(path)
    return path


def plot_best_method_table(bundle: pd.DataFrame, output: Path) -> Path:
    ranked = bundle.sort_values(PRIMARY_SORT, ascending=PRIMARY_ASC).copy()
    ranked["rank"] = ranked.groupby("dataset").cumcount() + 1
    best = ranked[ranked["rank"] == 1].copy()
    cols = ["dataset", "method", "mean_graph_distance", "mean_geographic_error_m", "within_2_hop_accuracy", "top_5_accuracy"]
    labels = ["Dataset", "Best", "Graph hops", "Geo m", "Within 2-hop", "Top-5"]
    table = best.loc[:, cols].copy()
    for col in ["mean_graph_distance", "within_2_hop_accuracy", "top_5_accuracy"]:
        table[col] = table[col].map(lambda v: f"{float(v):.3f}")
    table["mean_geographic_error_m"] = table["mean_geographic_error_m"].map(lambda v: f"{float(v):.1f}")
    fig, ax = plt.subplots(figsize=(10.5, 2.8))
    ax.axis("off")
    rendered = ax.table(cellText=table.values, colLabels=labels, loc="center", cellLoc="center")
    rendered.auto_set_font_size(False)
    rendered.set_fontsize(10)
    rendered.scale(1.0, 1.55)
    for (row, col), cell in rendered.get_celld().items():
        if row == 0:
            cell.set_facecolor("#e5e7eb")
            cell.set_text_props(weight="bold")
        elif col == 1:
            method = table.iloc[row - 1, 1]
            cell.set_facecolor(METHOD_COLORS.get(method, "#f3f4f6"))
            cell.set_text_props(color="white", weight="bold")
    ax.set_title("Best Method Under Engineering-Aware Ranking", fontsize=14, fontweight="bold", pad=16)
    path = output / "best_method_table.png"
    savefig(path)
    return path


def write_report(output: Path, paths: list[Path], bundle: pd.DataFrame) -> Path:
    ranked = bundle.sort_values(PRIMARY_SORT, ascending=PRIMARY_ASC).copy()
    ranked["rank"] = ranked.groupby("dataset").cumcount() + 1
    best = ranked[ranked["rank"] == 1]
    lines = [
        "# Engineering Metric Visual Summary",
        "",
        "This folder is a clean, presentation-oriented view over the regenerated result metrics. It reads from `results/current/*/full_experiment/tables` and keeps all summary images in this one folder.",
        "",
        "## Best Method",
        "",
    ]
    for row in best.itertuples(index=False):
        lines.append(
            f"- `{row.dataset}`: **{row.method}** by mean graph distance first "
            f"({row.mean_graph_distance:.3f} hops, {row.mean_geographic_error_m:.1f} m, "
            f"within-2-hop {row.within_2_hop_accuracy:.3f}, Top-5 {row.top_5_accuracy:.3f})."
        )
    lines.extend(["", "## Figures", ""])
    descriptions = {
        "headline_engineering_scorecard.png": "Small-multiple heatmap of the four primary interpretation metrics.",
        "best_method_ranking_triptych.png": "Dataset-level method comparison with the selected method circled.",
        "localisation_tradeoff_scatter.png": "Distance tradeoff view; bubble size is Top-5 and color is within-2-hop accuracy.",
        "success_curves_by_dataset.png": "Top-k, within-hop, and inspection success curves.",
        "residual_vs_graph_error_warning.png": "Why residual norm should remain a diagnostic rather than the headline metric.",
        "best_method_table.png": "Slide-friendly best-method table.",
    }
    for path in paths:
        lines.append(f"- `{path.name}`: {descriptions.get(path.name, 'Generated visual summary.')}")
    lines.extend(
        [
            "",
            "## Data Files",
            "",
            "- `engineering_metric_bundle.csv`: one row per dataset/model aggregate.",
            "- `engineering_metric_per_case.csv`: all full-experiment cases used for distribution/scatter plots.",
        ]
    )
    report = output / "visual_summary_report.md"
    report.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return report


def main() -> None:
    args = parse_args()
    args.output_dir.mkdir(parents=True, exist_ok=True)
    bundle, cases = load_metric_bundle(args.results_root, list(args.datasets))
    bundle.to_csv(args.output_dir / "engineering_metric_bundle.csv", index=False)
    cases.to_csv(args.output_dir / "engineering_metric_per_case.csv", index=False)
    paths = [
        plot_headline_scorecard(bundle, args.output_dir),
        plot_method_ranking(bundle, args.output_dir),
        plot_tradeoff_scatter(bundle, args.output_dir),
        plot_success_curves(bundle, args.output_dir),
        plot_residual_warning(cases, args.output_dir),
        plot_best_method_table(bundle, args.output_dir),
    ]
    report = write_report(args.output_dir, paths, bundle)
    print(f"Wrote {len(paths)} figures and 2 CSVs to {args.output_dir}")
    print(f"Report: {report}")


if __name__ == "__main__":
    main()
