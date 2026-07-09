"""Create presentation-ready visuals for stabilized sensor-placement results."""

from __future__ import annotations

import os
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
OUTPUT = RESULTS / "stabilized_sensor_placement_visual_summary"

DATASETS = [
    ("n60_sensors12", "titahi_bay_gloaming_hill_n60_sensors12"),
    ("n45_sensors8", "titahi_bay_gloaming_hill_n45_sensors8"),
    ("n45_sensors12", "titahi_bay_gloaming_hill_n45_sensors12"),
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

PREFERRED_PLACEMENT_ORDER = [
    "current",
    "degree",
    "spread",
    "random",
    "greedy_condition",
    "greedy_rank",
    "ambiguity_node56",
    "ambiguity_family_cover",
]


def ensure_output() -> None:
    OUTPUT.mkdir(parents=True, exist_ok=True)


def load_strategy(dataset_dir: str, subdir: str) -> pd.DataFrame:
    path = RESULTS / dataset_dir / "inverse_diagnostics" / subdir / "sensor_placement_strategy_summary.csv"
    df = pd.read_csv(path)
    return df


def load_raw(dataset_dir: str, subdir: str) -> pd.DataFrame:
    path = RESULTS / dataset_dir / "inverse_diagnostics" / subdir / "sensor_sweep_summary.csv"
    return pd.read_csv(path)


def includes_node0(series: pd.Series) -> pd.Series:
    def has_zero(value: object) -> bool:
        try:
            return 0 in [int(item) for item in str(value).split(";") if item.strip()]
        except ValueError:
            return False

    return series.map(has_zero)


def ordered_placements(values: pd.Series) -> list[str]:
    present = [placement for placement in PREFERRED_PLACEMENT_ORDER if placement in set(values.astype(str))]
    extras = sorted(set(values.astype(str)) - set(present))
    return present + extras


def clean_nnls(df: pd.DataFrame) -> pd.DataFrame:
    return df[(df["measurement_mode"] == "clean") & (df["model"] == "nnls")].copy()


def current_noisy_nnls(df: pd.DataFrame) -> pd.DataFrame:
    return df[(df["measurement_mode"] == "scenario_noisy") & (df["model"] == "nnls") & (df["placement"] == "current")].copy()


def finite_for_plot(values: pd.Series, cap: float | None = None) -> np.ndarray:
    arr = pd.to_numeric(values, errors="coerce").to_numpy(dtype=float)
    finite = arr[np.isfinite(arr)]
    if finite.size == 0:
        return np.zeros_like(arr, dtype=float)
    fill = cap if cap is not None else float(np.nanmax(finite) * 1.05)
    return np.where(np.isfinite(arr), arr, fill)


def build_tables() -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    all_rows = []
    score_rows = []
    node0_rows = []
    n60_rows = []

    for short_name, dataset_dir in DATASETS:
        old_raw = load_raw(dataset_dir, "sensor_placement_sweep")
        new_raw = load_raw(dataset_dir, "stabilized_sensor_placement_sweep")
        new_strategy = load_strategy(dataset_dir, "stabilized_sensor_placement_sweep")

        for label, raw in (("historical", old_raw), ("stabilized", new_raw)):
            if "includes_fixed_source_reference_node0" in raw.columns:
                mask = raw["includes_fixed_source_reference_node0"].astype(float) > 0
            else:
                mask = includes_node0(raw["sensor_nodes"])
            node0_rows.append(
                {
                    "dataset": short_name,
                    "run": label,
                    "raw_rows": int(len(raw)),
                    "node0_raw_rows": int(mask.sum()),
                    "node0_placements": ";".join(sorted(raw.loc[mask, "placement"].astype(str).unique())),
                }
            )

        clean = clean_nnls(new_strategy)
        current = clean[clean["placement"] == "current"].head(1)
        if current.empty:
            continue
        current_row = current.iloc[0]
        current_error = float(current_row["mean_graph_localisation_error"])
        current_top3 = float(current_row["top3_any_hit_rate"])

        clean = clean.assign(
            dataset=short_name,
            graph_error_delta_vs_current=clean["mean_graph_localisation_error"].astype(float) - current_error,
            top3_any_hit_delta_vs_current=clean["top3_any_hit_rate"].astype(float) - current_top3,
        )
        all_rows.append(clean)

        if short_name == "n60_sensors12":
            n60_rows.append(clean.copy())

        deployable = clean[clean["placement_evidence_class"] == "deployable_generated"].sort_values(
            ["mean_graph_localisation_error", "top3_any_hit_rate"],
            ascending=[True, False],
        )
        diagnostic = clean[clean["placement_evidence_class"].astype(str).str.startswith("diagnostic_")].sort_values(
            ["mean_graph_localisation_error", "top3_any_hit_rate"],
            ascending=[True, False],
        )

        rows_to_score = [("current_reference", current_row)]
        if not deployable.empty:
            rows_to_score.append(("best_deployable_generated", deployable.iloc[0]))
        if not diagnostic.empty:
            rows_to_score.append(("best_diagnostic_oracle_or_probe", diagnostic.iloc[0]))

        noisy = current_noisy_nnls(new_strategy)
        noisy_error = float(noisy.iloc[0]["mean_graph_localisation_error"]) if not noisy.empty else np.nan
        noisy_top3 = float(noisy.iloc[0]["top3_any_hit_rate"]) if not noisy.empty else np.nan

        for row_type, row in rows_to_score:
            score_rows.append(
                {
                    "dataset": short_name,
                    "row_type": row_type,
                    "placement": row["placement"],
                    "evidence_class": row.get("placement_evidence_class", ""),
                    "mean_graph_localisation_error": float(row["mean_graph_localisation_error"]),
                    "median_graph_localisation_error": float(row["median_graph_localisation_error"]),
                    "top1_any_hit_rate": float(row["top1_any_hit_rate"]),
                    "top3_any_hit_rate": float(row["top3_any_hit_rate"]),
                    "top5_any_hit_rate": float(row["top5_any_hit_rate"]),
                    "top3_all_hit_rate": float(row["top3_all_hit_rate"]),
                    "mean_residual_norm": float(row["mean_residual_norm"]),
                    "mean_prediction_sparsity": float(row["mean_prediction_sparsity"]),
                    "graph_error_delta_vs_current": float(row["mean_graph_localisation_error"]) - current_error,
                    "top3_any_hit_delta_vs_current": float(row["top3_any_hit_rate"]) - current_top3,
                    "current_scenario_noisy_mean_graph_error": noisy_error,
                    "current_scenario_noisy_top3_any_hit_rate": noisy_top3,
                    "includes_fixed_source_reference_node0": int(float(row.get("includes_fixed_source_reference_node0", 0.0)) > 0),
                }
            )

    all_clean = pd.concat(all_rows, ignore_index=True) if all_rows else pd.DataFrame()
    scorecard = pd.DataFrame(score_rows)
    node0 = pd.DataFrame(node0_rows)
    n60 = pd.concat(n60_rows, ignore_index=True) if n60_rows else pd.DataFrame()
    return all_clean, scorecard, node0, n60


def plot_node0_audit(node0: pd.DataFrame) -> Path:
    path = OUTPUT / "node0_audit_historical_vs_stabilized.png"
    pivot = node0.pivot(index="dataset", columns="run", values="node0_raw_rows").reindex([d[0] for d in DATASETS])
    fig, ax = plt.subplots(figsize=(8.8, 4.8))
    x = np.arange(len(pivot.index))
    width = 0.34
    ax.bar(x - width / 2, pivot.get("historical", pd.Series(index=pivot.index, dtype=float)), width, label="Historical", color="#b91c1c")
    ax.bar(x + width / 2, pivot.get("stabilized", pd.Series(index=pivot.index, dtype=float)), width, label="Stabilized", color="#16a34a")
    ax.set_xticks(x)
    ax.set_xticklabels(pivot.index)
    ax.set_ylabel("Rows including node 0")
    ax.set_title("Fixed Source/Reference Node Audit")
    ax.legend(frameon=False)
    ax.grid(axis="y", alpha=0.25)
    fig.tight_layout()
    fig.savefig(path, dpi=220)
    plt.close(fig)
    return path


def plot_n60_clean_nnls(n60: pd.DataFrame) -> Path:
    path = OUTPUT / "n60_clean_nnls_placement_comparison.png"
    data = n60.sort_values("mean_graph_localisation_error", ascending=False).copy()
    colors = [CLASS_COLORS.get(cls, CLASS_COLORS["unknown"]) for cls in data["placement_evidence_class"]]
    fig, ax = plt.subplots(figsize=(11.4, 6.3))
    ax.barh(data["placement"], data["mean_graph_localisation_error"], color=colors)
    xmax = float(data["mean_graph_localisation_error"].max()) * 1.18
    for _, row in data.iterrows():
        ax.text(
            min(float(row["mean_graph_localisation_error"]) + 0.06, xmax - 0.18),
            row["placement"],
            f"top3 {float(row['top3_any_hit_rate']):.2f}",
            va="center",
            fontsize=9,
        )
    ax.set_xlabel("Mean graph localisation error (hops)")
    ax.set_xlim(0, xmax)
    ax.set_title("n60 Stress Test: Clean NNLS by Placement")
    ax.grid(axis="x", alpha=0.25)
    handles = [
        plt.Line2D([0], [0], marker="s", linestyle="", color=color, label=label.replace("_", " "))
        for label, color in CLASS_COLORS.items()
        if label in set(data["placement_evidence_class"])
    ]
    ax.legend(handles=handles, frameon=False, loc="lower center", bbox_to_anchor=(0.5, -0.28), ncol=2)
    fig.tight_layout(rect=(0, 0.08, 1, 1))
    fig.savefig(path, dpi=220)
    plt.close(fig)
    return path


def plot_cross_dataset_heatmap(all_clean: pd.DataFrame) -> Path:
    path = OUTPUT / "cross_dataset_clean_nnls_graph_error_heatmap.png"
    keep_classes = {"current_reference", "deployable_generated"}
    data = all_clean[all_clean["placement_evidence_class"].isin(keep_classes)].copy()
    placement_order = ordered_placements(data["placement"])
    dataset_order = [d[0] for d in DATASETS]
    pivot = data.pivot_table(index="placement", columns="dataset", values="mean_graph_localisation_error", aggfunc="mean")
    pivot = pivot.reindex(placement_order).reindex(columns=dataset_order)

    fig, ax = plt.subplots(figsize=(8.8, 5.8))
    matrix = pivot.to_numpy(dtype=float)
    image = ax.imshow(matrix, cmap="YlGnBu_r", aspect="auto")
    ax.set_xticks(np.arange(len(pivot.columns)))
    ax.set_xticklabels(pivot.columns)
    ax.set_yticks(np.arange(len(pivot.index)))
    ax.set_yticklabels(pivot.index)
    ax.set_title("Clean NNLS Mean Graph Error: Current and Deployable Rows")
    for i in range(matrix.shape[0]):
        for j in range(matrix.shape[1]):
            value = matrix[i, j]
            if np.isfinite(value):
                ax.text(j, i, f"{value:.2f}", ha="center", va="center", fontsize=9, color="#111827")
    cbar = fig.colorbar(image, ax=ax)
    cbar.set_label("Mean graph error (hops)")
    fig.tight_layout()
    fig.savefig(path, dpi=220)
    plt.close(fig)
    return path


def plot_current_clean_vs_noisy(scorecard: pd.DataFrame) -> Path:
    path = OUTPUT / "current_clean_vs_scenario_noisy_gap.png"
    current = scorecard[scorecard["row_type"] == "current_reference"].set_index("dataset").reindex([d[0] for d in DATASETS])
    fig, ax = plt.subplots(figsize=(8.8, 4.8))
    x = np.arange(len(current.index))
    width = 0.34
    ax.bar(x - width / 2, current["mean_graph_localisation_error"], width, label="Clean recomputed", color="#2563eb")
    ax.bar(x + width / 2, current["current_scenario_noisy_mean_graph_error"], width, label="Scenario noisy", color="#dc2626")
    ax.set_xticks(x)
    ax.set_xticklabels(current.index)
    ax.set_ylabel("Mean graph localisation error (hops)")
    ax.set_title("Current Placement: Clean vs Scenario-Noisy NNLS")
    ax.legend(frameon=False)
    ax.grid(axis="y", alpha=0.25)
    fig.tight_layout()
    fig.savefig(path, dpi=220)
    plt.close(fig)
    return path


def plot_n60_residual_vs_error() -> Path:
    path = OUTPUT / "n60_residual_vs_graph_error_all_models.png"
    df = load_strategy("titahi_bay_gloaming_hill_n60_sensors12", "stabilized_sensor_placement_sweep")
    data = df[df["measurement_mode"] == "clean"].copy()
    fig, ax = plt.subplots(figsize=(8.8, 5.8))
    for model, sub in data.groupby("model"):
        ax.scatter(
            np.maximum(sub["mean_residual_norm"].astype(float), 1e-18),
            sub["mean_graph_localisation_error"].astype(float),
            label=model,
            marker=MODEL_MARKERS.get(model, "o"),
            s=58,
            alpha=0.82,
            edgecolor="#111827",
            linewidth=0.25,
        )
    ax.set_xscale("log")
    ax.set_xlabel("Mean residual norm (log scale; diagnostic only)")
    ax.set_ylabel("Mean graph localisation error (hops)")
    ax.set_title("n60: Residual Fit Does Not Rank Localisation")
    ax.grid(alpha=0.25, which="both")
    ax.legend(frameon=False, fontsize=8)
    fig.tight_layout()
    fig.savefig(path, dpi=220)
    plt.close(fig)
    return path


def plot_n60_node56_ambiguity(n60: pd.DataFrame) -> Path:
    path = OUTPUT / "n60_node56_family_correlation_vs_error.png"
    data = n60.copy()
    data["node56_family_correlation_gap_ppm"] = (1.0 - data["node56_family_max_abs_corr"].astype(float)) * 1_000_000.0
    fig, ax = plt.subplots(figsize=(9.2, 5.8))
    for cls, sub in data.groupby("placement_evidence_class"):
        ax.scatter(
            sub["node56_family_correlation_gap_ppm"].astype(float),
            sub["mean_graph_localisation_error"].astype(float),
            s=80 + 160 * sub["top3_any_hit_rate"].astype(float),
            label=cls.replace("_", " "),
            color=CLASS_COLORS.get(cls, CLASS_COLORS["unknown"]),
            alpha=0.85,
            edgecolor="#111827",
            linewidth=0.35,
        )
    for _, row in data.iterrows():
        if row["placement"] in {"current", "degree", "greedy_condition", "ambiguity_family_cover", "ambiguity_node56"}:
            ax.annotate(
                str(row["placement"]),
                (float(row["node56_family_correlation_gap_ppm"]), float(row["mean_graph_localisation_error"])),
                xytext=(5, 4),
                textcoords="offset points",
                fontsize=8,
            )
    ax.set_xlabel("Node-56-family separation from perfect correlation, (1 - max corr) x 1e6")
    ax.set_ylabel("Mean graph localisation error (hops)")
    ax.set_title("n60 Node-56 Family: Small Correlation Gaps Remain")
    ax.grid(alpha=0.25)
    ax.legend(frameon=False, fontsize=8, loc="lower center", bbox_to_anchor=(0.5, -0.34), ncol=2)
    fig.tight_layout(rect=(0, 0.11, 1, 1))
    fig.savefig(path, dpi=220)
    plt.close(fig)
    return path


def plot_n60_topk_scorecard(scorecard: pd.DataFrame) -> Path:
    path = OUTPUT / "n60_key_rows_topk_scorecard.png"
    data = scorecard[scorecard["dataset"] == "n60_sensors12"].copy()
    data["label"] = data["row_type"].map(
        {
            "current_reference": "Current",
            "best_deployable_generated": "Best deployable",
            "best_diagnostic_oracle_or_probe": "Diagnostic/oracle",
        }
    )
    metrics = ["top1_any_hit_rate", "top3_any_hit_rate", "top5_any_hit_rate", "top3_all_hit_rate"]
    labels = ["Top-1 any", "Top-3 any", "Top-5 any", "Top-3 all"]
    x = np.arange(len(metrics))
    width = 0.24
    fig, ax = plt.subplots(figsize=(9.2, 5.2))
    for offset, (_, row) in zip([-width, 0, width], data.iterrows()):
        color = CLASS_COLORS.get(row["evidence_class"], CLASS_COLORS["unknown"])
        ax.bar(x + offset, [row[m] for m in metrics], width, label=f"{row['label']}: {row['placement']}", color=color)
    ax.set_xticks(x)
    ax.set_xticklabels(labels)
    ax.set_ylim(0, 1.05)
    ax.set_ylabel("Hit rate")
    ax.set_title("n60 Key Rows: Top-k Localisation Rates")
    ax.grid(axis="y", alpha=0.25)
    ax.legend(frameon=False, fontsize=8)
    fig.tight_layout()
    fig.savefig(path, dpi=220)
    plt.close(fig)
    return path


def write_report(paths: list[Path], scorecard: pd.DataFrame, node0: pd.DataFrame) -> Path:
    path = OUTPUT / "visual_summary_report.md"
    n60 = scorecard[scorecard["dataset"] == "n60_sensors12"].copy()
    current = n60[n60["row_type"] == "current_reference"].iloc[0]
    deployable = n60[n60["row_type"] == "best_deployable_generated"].iloc[0]
    diagnostic = n60[n60["row_type"] == "best_diagnostic_oracle_or_probe"].iloc[0]
    n45_8 = scorecard[scorecard["dataset"] == "n45_sensors8"].copy()
    n45_12 = scorecard[scorecard["dataset"] == "n45_sensors12"].copy()
    n45_8_current = n45_8[n45_8["row_type"] == "current_reference"].iloc[0]
    n45_8_deployable = n45_8[n45_8["row_type"] == "best_deployable_generated"].iloc[0]
    n45_12_current = n45_12[n45_12["row_type"] == "current_reference"].iloc[0]
    n45_12_deployable = n45_12[n45_12["row_type"] == "best_deployable_generated"].iloc[0]
    node0_stabilized = int(node0[node0["run"] == "stabilized"]["node0_raw_rows"].sum())
    node0_historical = node0[node0["run"] == "historical"].set_index("dataset")["node0_raw_rows"].to_dict()
    lines = [
        "# Stabilized Sensor-Placement Visual Summary",
        "",
        "This folder is a presentation layer over the stabilized sensor-placement sweep outputs. It separates deployable rows from diagnostic/oracle rows and keeps residual norm as a fit diagnostic rather than a localisation metric.",
        "",
        "## Headline Metrics",
        "",
        f"- Stabilized raw rows containing node 0 across all datasets: `{node0_stabilized}`.",
        f"- n60 current clean NNLS: mean graph error `{current['mean_graph_localisation_error']:.2f}`, top-3 any-hit `{current['top3_any_hit_rate']:.2f}`.",
        f"- n60 best deployable clean NNLS: `{deployable['placement']}`, mean graph error `{deployable['mean_graph_localisation_error']:.2f}`, top-3 any-hit `{deployable['top3_any_hit_rate']:.2f}`.",
        f"- n60 best diagnostic/oracle clean NNLS: `{diagnostic['placement']}`, mean graph error `{diagnostic['mean_graph_localisation_error']:.2f}`, top-3 any-hit `{diagnostic['top3_any_hit_rate']:.2f}`. This is not deployable evidence.",
        f"- n60 current scenario-noisy NNLS: mean graph error `{current['current_scenario_noisy_mean_graph_error']:.2f}`, top-3 any-hit `{current['current_scenario_noisy_top3_any_hit_rate']:.2f}`.",
        "",
        "## Figures",
        "",
    ]
    for figure in paths:
        lines.append(f"- [{figure.name}]({figure.name})")
    lines.extend(
        [
            "",
            "## Figure Guide",
            "",
            "### `node0_audit_historical_vs_stabilized.png`",
            "",
            "This grouped bar chart checks the fixed source/reference node policy. The red historical bars count raw sensor-sweep rows whose `sensor_nodes` include node 0, while the green stabilized bars count the same condition after rerunning the sweep with the corrected candidate policy.",
            "",
            f"Key result: historical rows included node 0 in `{int(node0_historical.get('n60_sensors12', 0))}` n60 rows, `{int(node0_historical.get('n45_sensors8', 0))}` n45_sensors8 rows, and `{int(node0_historical.get('n45_sensors12', 0))}` n45_sensors12 rows. The stabilized rerun has `{node0_stabilized}` node-0 rows across all datasets.",
            "",
            "Use this visual as a reproducibility and policy-compliance check, not as a localisation-performance plot.",
            "",
            "### `n60_clean_nnls_placement_comparison.png`",
            "",
            "This horizontal bar chart is the primary stress-test visual. It compares clean-measurement NNLS mean graph localisation error for every n60 placement row. Lower bars are better. Bar colour encodes evidence type: current reference, deployable generated, diagnostic ambiguity-targeted, or diagnostic oracle. The text at the end of each bar gives the top-3 any-hit rate for that placement.",
            "",
            f"Key result: the best deployable-generated row is `{deployable['placement']}` with mean graph error `{deployable['mean_graph_localisation_error']:.2f}` and top-3 any-hit `{deployable['top3_any_hit_rate']:.2f}`, compared with current clean NNLS at `{current['mean_graph_localisation_error']:.2f}` and `{current['top3_any_hit_rate']:.2f}`. The lowest-error row is `{diagnostic['placement']}` at `{diagnostic['mean_graph_localisation_error']:.2f}`, but it is labelled `{diagnostic['evidence_class']}` and should be read as an oracle/diagnostic ceiling, not as deployable evidence.",
            "",
            "The important reading is the gap between deployable evidence and diagnostic/oracle evidence. The oracle row demonstrates that sensor placement can matter, but it does not by itself define a realistic deployment strategy.",
            "",
            "### `cross_dataset_clean_nnls_graph_error_heatmap.png`",
            "",
            "This heatmap compares clean NNLS mean graph error across the three benchmark datasets for only the current reference and deployable-generated placements. Diagnostic/oracle rows are intentionally excluded so the visual does not mix deployment evidence with oracle probes. Each cell is annotated with the mean graph localisation error in hops; lower values are better.",
            "",
            f"Key result: n60 remains the stress test, with current at `{current['mean_graph_localisation_error']:.2f}` and best deployable `{deployable['placement']}` at `{deployable['mean_graph_localisation_error']:.2f}`. The n45_sensors8 cross-check favours the current layout (`{n45_8_current['mean_graph_localisation_error']:.2f}`) over its best deployable row (`{n45_8_deployable['placement']}` at `{n45_8_deployable['mean_graph_localisation_error']:.2f}`). The n45_sensors12 cross-check is easier under clean NNLS, with `{n45_12_deployable['placement']}` reaching `{n45_12_deployable['mean_graph_localisation_error']:.2f}` mean graph error versus current at `{n45_12_current['mean_graph_localisation_error']:.2f}`.",
            "",
            "This plot is useful for guarding against overclaiming from n60 alone: the deployable placement story changes by dataset.",
            "",
            "### `current_clean_vs_scenario_noisy_gap.png`",
            "",
            "This grouped bar chart compares the current placement under two measurement modes: recomputed clean measurements and the actual scenario-noisy measurements from the existing test CSVs. It is restricted to the current placement because alternative sensor layouts do not have observed scenario-noisy measurement rows.",
            "",
            f"Key result: n60 current clean NNLS has mean graph error `{current['mean_graph_localisation_error']:.2f}`, while n60 current scenario-noisy NNLS rises to `{current['current_scenario_noisy_mean_graph_error']:.2f}`. The same clean/noisy gap appears in the n45 cross-checks, though less severely.",
            "",
            "Use this visual to prevent an unfair comparison between clean alternative placements and noisy current-placement rows. It motivates the next experiment: generate noise-consistent measurements for every candidate placement.",
            "",
            "### `n60_residual_vs_graph_error_all_models.png`",
            "",
            "This scatter plot puts mean residual norm on a log-scaled x-axis and mean graph localisation error on the y-axis for all clean n60 placement/model rows. Marker shape identifies the inverse model. The plot deliberately labels residual norm as diagnostic only.",
            "",
            "Key result: rows with very small residual norms still span a wide range of graph localisation errors. This directly supports the benchmark rule that residual norm must not be used as the localisation success metric.",
            "",
            "This is a model-diagnostic plot rather than a placement-selection plot. It does not separate deployable and oracle rows because its purpose is to show that sensor-space fit and graph localisation can be misaligned across solvers.",
            "",
            "### `n60_node56_family_correlation_vs_error.png`",
            "",
            "This scatter plot focuses on the n60 node-56 ambiguity family. The x-axis is `1 - node56_family_max_abs_corr`, scaled to parts per million, so values near zero mean the strongest node-56-family ambiguity is still almost perfectly correlated. The y-axis is mean graph localisation error. Colour encodes evidence class, and larger markers indicate higher top-3 any-hit rate.",
            "",
            "Key result: deployable rows can shift the correlation gap slightly, but the gaps remain tiny. `greedy_condition` creates the largest separation gap among labelled rows, yet its graph error remains worse than the current and degree rows. The oracle `ambiguity_family_cover` row localises well because it directly instruments the ambiguity family, not because the general identifiability problem is solved.",
            "",
            "Use this plot to explain node-56-family behaviour without claiming the ambiguity has disappeared.",
            "",
            "### `n60_key_rows_topk_scorecard.png`",
            "",
            "This grouped bar chart compares the top-k localisation rates for three n60 rows: current reference, best deployable-generated placement, and best diagnostic/oracle placement. It shows top-1 any-hit, top-3 any-hit, top-5 any-hit, and top-3 all-hit.",
            "",
            f"Key result: the deployable row `{deployable['placement']}` slightly improves top-3 any-hit from `{current['top3_any_hit_rate']:.2f}` to `{deployable['top3_any_hit_rate']:.2f}` and top-3 all-hit from `{current['top3_all_hit_rate']:.2f}` to `{deployable['top3_all_hit_rate']:.2f}`. The diagnostic/oracle row reaches top-3 any-hit `{diagnostic['top3_any_hit_rate']:.2f}` and top-3 all-hit `{diagnostic['top3_all_hit_rate']:.2f}`, but it remains non-deployable evidence.",
            "",
            "This scorecard is the easiest figure to use in a slide when explaining why the oracle result is promising diagnostically but should not be presented as a deployment-ready improvement.",
            "",
            "",
            "## Tables",
            "",
            "- `visual_metric_bundle.csv`: clean NNLS rows with deltas versus the current clean reference.",
            "- `deployable_diagnostic_scorecard.csv`: current, best deployable, and best diagnostic/oracle rows per dataset.",
            "- `historical_vs_stabilized_node0_audit.csv`: old versus stabilized node-0 row counts.",
            "- `n60_clean_nnls_selected_rows.csv`: n60 clean NNLS rows for detailed stress-test inspection.",
        ]
    )
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return path


def main() -> None:
    ensure_output()
    all_clean, scorecard, node0, n60 = build_tables()

    all_clean.to_csv(OUTPUT / "visual_metric_bundle.csv", index=False)
    scorecard.to_csv(OUTPUT / "deployable_diagnostic_scorecard.csv", index=False)
    node0.to_csv(OUTPUT / "historical_vs_stabilized_node0_audit.csv", index=False)
    n60.to_csv(OUTPUT / "n60_clean_nnls_selected_rows.csv", index=False)

    paths = [
        plot_node0_audit(node0),
        plot_n60_clean_nnls(n60),
        plot_cross_dataset_heatmap(all_clean),
        plot_current_clean_vs_noisy(scorecard),
        plot_n60_residual_vs_error(),
        plot_n60_node56_ambiguity(n60),
        plot_n60_topk_scorecard(scorecard),
    ]
    report = write_report(paths, scorecard, node0)
    print(f"Wrote {len(paths)} figures and summary tables to {OUTPUT}")
    print(f"Report: {report}")


if __name__ == "__main__":
    main()
