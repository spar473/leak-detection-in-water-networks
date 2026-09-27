#!/usr/bin/env python3
"""Build a cross-study E1-E5 figure suite from retained machine-readable evidence.

The generator performs no hydraulic simulation, inversion, or locked-test rerun.
It writes a new candidate package and never modifies the retained source packages.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

import matplotlib
import numpy as np
import pandas as pd

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.patches import Patch  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT / "scripts") not in sys.path:
    sys.path.insert(0, str(ROOT / "scripts"))

from visual_reports.p4p_figure_style import (  # noqa: E402
    P4P,
    apply_p4p_style,
    export_figure,
    finish_axis,
)

OUT = ROOT / "results/representation/e1_e5_cross_study_figures_v1"
SOURCES = {
    "e3_cases": ROOT / "results/representation/execution_20260912/comparison/E3/case_results.csv",
    "representation_contrasts": ROOT
    / "results/representation/execution_20260912/metrics/paired_accuracy_contrasts.csv",
    "model_fidelity": ROOT
    / "results/workstreams/point_estimation_model_validation_v1"
    / "titahi_bay_gloaming_hill_n45_sensors12/plots/nonlinear_comparison"
    / "p6_fig03_one_sparse_comparison_source.csv",
    "point_set_curve": ROOT
    / "results/workstreams/point_vs_set_estimation_v1"
    / "titahi_bay_gloaming_hill_n45_sensors12/analysis/coverage_burden_curve.csv",
    "point_set_summary": ROOT
    / "results/workstreams/point_vs_set_estimation_v1"
    / "titahi_bay_gloaming_hill_n45_sensors12/analysis/headline_summary_table.csv",
    "e5_scaling": ROOT
    / "results/representation/e5_rerun_noisebank_20260916/figures/tables"
    / "speed_vs_accuracy.csv",
}

METHODS = ["linear_nearest_signature", "nonlinear_one_sparse"]
METHOD_LABELS = {
    "linear_nearest_signature": "Linear nearest signature",
    "nonlinear_one_sparse": "Nonlinear one-sparse",
}
METHOD_STYLE = {
    "linear_nearest_signature": (P4P["navy"], "o"),
    "nonlinear_one_sparse": (P4P["coral"], "s"),
}
NOISE_ORDER = [0.0, 0.05, 0.1, 0.2, 0.5, 1.0]


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def relative(path: Path) -> str:
    return str(path.relative_to(ROOT)).replace("\\", "/")


def load_sources() -> dict[str, pd.DataFrame]:
    missing = [str(path) for path in SOURCES.values() if not path.exists()]
    if missing:
        raise FileNotFoundError(f"Missing retained evidence: {missing}")
    return {name: pd.read_csv(path) for name, path in SOURCES.items()}


def build_source_tables(data: dict[str, pd.DataFrame]) -> dict[str, pd.DataFrame]:
    e3 = data["e3_cases"]
    fig01 = (
        e3.groupby(
            ["method", "method_label", "noise_sd_mm", "magnitude_fraction"],
            as_index=False,
        )
        .agg(n_cases=("exact_location_correct", "size"), accuracy=("exact_location_correct", "mean"))
        .sort_values(["noise_sd_mm", "magnitude_fraction", "method"])
    )
    fig01["magnitude_status"] = np.where(
        np.isclose(fig01["magnitude_fraction"], 0.01), "exploratory", "retained"
    )
    contrasts = data["representation_contrasts"]
    fig02 = contrasts[
        (contrasts["contrast"] == "approximation_cost")
        & (contrasts["magnitude_label"] == "retained")
    ].copy()
    fig02["method"] = fig02["left"].str.split("|").str[1]
    fig02 = fig02.sort_values(["sigma_mm", "method"])

    model = data["model_fidelity"]
    fig03 = model[
        (model["population"] == "all_states")
        & model["metric"].isin(["raw_exact_accuracy", "degeneracy_aware_accuracy"])
    ].copy()
    fig03 = fig03.sort_values(["metric", "regime"])

    point_set = data["point_set_curve"]
    point_set_summary = data["point_set_summary"]
    point_set_denominator = int(
        point_set_summary.loc[
            (point_set_summary["partition"] == "locked_test")
            & (point_set_summary["method"] == "nearest_signature"),
            "n_trials",
        ].iloc[0]
    )
    fig04 = point_set[
        (point_set["partition"] == "locked_test")
        & (point_set["method"] == "nearest_signature")
    ].copy()
    fig04["n_cases"] = point_set_denominator
    fig04 = fig04.sort_values("k")

    fig05 = data["e5_scaling"].sort_values("n_nodes", ascending=False).copy()
    baseline = float(fig05.loc[fig05["n_nodes"].idxmax(), "linear_pipeline_seconds_sequential"])
    fig05["speedup_vs_770"] = baseline / fig05["linear_pipeline_seconds_sequential"]

    packed_rows = e3[
        (e3["magnitude_label"] == "retained")
        & np.isclose(e3["noise_sd_mm"], 0.1)
    ].copy()
    packed_curves = []
    for method, block in packed_rows.groupby("method", sort=False):
        for k, outcome in [(1, "exact_location_correct"), (3, "top3_correct")]:
            packed_curves.append(
                {
                    "dataset_id": "e3_parent_to_exact",
                    "dataset_label": "E3 Parent truth / Exact inversion",
                    "evidence_scope": "retained 5%, 10%, 20%; 0.1 mm noise",
                    "method": method,
                    "method_label": METHOD_LABELS[method],
                    "k": k,
                    "candidate_universe": 9,
                    "candidate_fraction": k / 9,
                    "coverage": float(block[outcome].mean()),
                    "n_cases": int(len(block)),
                    "mean_survey_length_m": np.nan,
                }
            )
    historical_curve = fig04.assign(
        dataset_id="historical_n45_locked_test",
        dataset_label="Historical n45 locked test",
        evidence_scope="locked test; original v1 routes",
        method_label=METHOD_LABELS["linear_nearest_signature"],
        candidate_universe=44,
        candidate_fraction=fig04["k"] / 44,
        n_cases=point_set_denominator,
    ).rename(columns={"method": "source_method"})
    historical_curve["method"] = "linear_nearest_signature"
    historical_curve = historical_curve[historical_curve["k"].isin([1, 3])].copy()
    fig06_columns = [
        "dataset_id",
        "dataset_label",
        "evidence_scope",
        "method",
        "method_label",
        "k",
        "candidate_universe",
        "candidate_fraction",
        "coverage",
        "n_cases",
        "mean_survey_length_m",
    ]
    fig06 = pd.concat(
        [pd.DataFrame(packed_curves), historical_curve[fig06_columns]],
        ignore_index=True,
    )[fig06_columns]

    fig07 = (
        e3.groupby(
            ["method", "method_label", "noise_sd_mm", "magnitude_fraction"],
            as_index=False,
        )
        .agg(
            n_cases=("exact_location_correct", "size"),
            top1_coverage=("exact_location_correct", "mean"),
            top3_coverage=("top3_correct", "mean"),
        )
        .sort_values(["noise_sd_mm", "magnitude_fraction", "method"])
    )
    fig07["top3_gain"] = fig07["top3_coverage"] - fig07["top1_coverage"]
    fig07["magnitude_status"] = np.where(
        np.isclose(fig07["magnitude_fraction"], 0.01), "exploratory", "retained"
    )
    return {
        "fig01_accuracy_by_noise_source.csv": fig01,
        "fig02_representation_penalty_source.csv": fig02,
        "fig03_model_fidelity_source.csv": fig03,
        "fig04_point_set_operating_curve_source.csv": fig04,
        "fig05_e5_scaling_source.csv": fig05,
        "fig06_cross_dataset_point_set_source.csv": fig06,
        "fig07_packed_topk_by_noise_source.csv": fig07,
    }


def write_source_tables(tables: dict[str, pd.DataFrame], overwrite: bool) -> None:
    target = OUT / "source_data"
    target.mkdir(parents=True, exist_ok=True)
    for name, table in tables.items():
        path = target / name
        if path.exists() and not overwrite:
            raise FileExistsError(f"Refusing to overwrite source table: {path}")
        table.to_csv(path, index=False)


def noise_title(sigma: float) -> str:
    return "No sensor noise" if sigma == 0 else f"{sigma:g} mm sensor noise"


def plot_fig01(table: pd.DataFrame, surface: str, overwrite: bool) -> dict:
    apply_p4p_style(surface)
    size = (13.8, 8.4) if surface == "discussion" else (7.08, 4.8)
    figure, grid = plt.subplots(2, 3, figsize=size, sharey=True, squeeze=False)
    axes = grid.ravel()
    for axis, sigma in zip(axes, NOISE_ORDER, strict=True):
        block = table[np.isclose(table["noise_sd_mm"], sigma)]
        fractions = sorted(block["magnitude_fraction"].unique())
        positions = np.arange(len(fractions))
        width = 0.36
        offsets = (-0.21, 0.21) if surface == "paper" else (-0.19, 0.19)
        axis.axvspan(-0.48, 0.48, color=P4P["pale_cyan"], zorder=0)
        for offset, method in zip(offsets, METHODS, strict=True):
            method_block = block[block["method"] == method].set_index("magnitude_fraction")
            values = method_block.loc[fractions, "accuracy"].to_numpy()
            colour, _ = METHOD_STYLE[method]
            bars = axis.bar(
                positions + offset,
                values,
                width,
                color=colour,
                edgecolor=P4P["navy"],
                linewidth=0.65,
                label=METHOD_LABELS[method],
                zorder=3,
            )
            label_size = 7.6 if surface == "discussion" else 5.6
            axis.bar_label(bars, fmt="%.2f", padding=1.5, fontsize=label_size)
        axis.set_xticks(positions, [f"{100 * value:.0f}%" for value in fractions])
        axis.get_xticklabels()[0].set_fontstyle("italic")
        axis.set_title(noise_title(sigma))
        axis.set_ylim(0, 1.08)
        axis.set_xlabel("Leak magnitude / total demand")
        finish_axis(axis, surface=surface, grid_axis="y")
    figure.supylabel("Exact parent-location accuracy", x=0.006)
    legend = [
        Patch(facecolor=METHOD_STYLE[m][0], edgecolor=P4P["navy"], label=METHOD_LABELS[m])
        for m in METHODS
    ]
    legend.append(Patch(facecolor=P4P["pale_cyan"], edgecolor=P4P["pipe_grey"], label="1% exploratory band"))
    figure.legend(handles=legend, loc="upper center", bbox_to_anchor=(0.5, 0.955), ncol=3)
    title = (
        "Linear and nonlinear point localisation on the packed network"
        if surface == "discussion"
        else "Point localisation accuracy by magnitude and sensor noise"
    )
    figure.suptitle(title, y=0.992)
    footer = (
        "E3 saved rows only; no rerun. Parent nonlinear truth, Exact reduced inversion, 9 candidates, "
        "3 selected states. Clean n=27/method/magnitude; noisy n=81. The 1% magnitude and noise "
        "levels except 0.1 mm are exploratory."
    )
    figure.text(0.5, 0.008, footer, ha="center", va="bottom", color=P4P["grey_navy"],
                fontsize=7.7 if surface == "discussion" else 5.7, wrap=True)
    figure.tight_layout(rect=(0, 0.055, 1, 0.90))
    outputs = export_figure(
        figure, OUT / f"figures/{surface}/fig01_accuracy_with_1pct", surface, overwrite=overwrite
    )
    plt.close(figure)
    return {"id": "FIG01", "outputs": outputs, "source": "fig01_accuracy_by_noise_source.csv"}


def plot_fig02(table: pd.DataFrame, surface: str, overwrite: bool) -> dict:
    apply_p4p_style(surface)
    figure, axis = plt.subplots(figsize=(10.5, 4.9) if surface == "discussion" else (7.08, 3.2))
    offsets = {METHODS[0]: -0.11, METHODS[1]: 0.11}
    for method in METHODS:
        block = table[table["method"] == method]
        colour, marker = METHOD_STYLE[method]
        y = np.arange(len(NOISE_ORDER)) + offsets[method]
        x = 100 * block["difference"].to_numpy()
        errors = np.vstack([x - 100 * block["low"].to_numpy(), 100 * block["high"].to_numpy() - x])
        axis.errorbar(x, y, xerr=errors, fmt=marker, color=colour, markerfacecolor=colour,
                      markeredgecolor=P4P["navy"], capsize=3, linewidth=1.3,
                      label=METHOD_LABELS[method], zorder=3)
    axis.axvline(0, color=P4P["grey_navy"], linewidth=0.9)
    axis.set_yticks(np.arange(len(NOISE_ORDER)), ["None", "0.05 mm", "0.1 mm", "0.2 mm", "0.5 mm", "1 mm"])
    axis.invert_yaxis()
    axis.set_xlabel("Map minus Exact top-1 accuracy (percentage points; 95% paired case bootstrap CI)")
    axis.set_ylabel("Sensor-noise level")
    title = (
        "Approximate Map reduction loses localisation accuracy across retained magnitudes"
        if surface == "discussion"
        else "Paired accuracy contrast: Map versus Exact reduction"
    )
    axis.set_title(title)
    axis.legend(loc="upper right")
    finish_axis(axis, surface=surface, grid_axis="x")
    figure.text(
        0.5, 0.015,
        "E4 Map-reduced inversion minus E3 Exact-reduced inversion; paired Parent-truth cases, 5%, 10%, "
        "20% magnitudes. n=81 paired cases per method/noise level. Candidate evidence, not preregistered inference.",
        ha="center", va="bottom", color=P4P["grey_navy"],
        fontsize=7.7 if surface == "discussion" else 6.0, wrap=True,
    )
    figure.tight_layout(rect=(0, 0.085, 1, 1))
    outputs = export_figure(
        figure, OUT / f"figures/{surface}/fig02_representation_penalty", surface, overwrite=overwrite
    )
    plt.close(figure)
    return {"id": "FIG02", "outputs": outputs, "source": "fig02_representation_penalty_source.csv"}


def plot_fig03(table: pd.DataFrame, surface: str, overwrite: bool) -> dict:
    apply_p4p_style(surface)
    figure, axes = plt.subplots(1, 2, figsize=(11.0, 5.0) if surface == "discussion" else (7.08, 3.25), sharey=True)
    metric_titles = {
        "raw_exact_accuracy": "Exact node",
        "degeneracy_aware_accuracy": "Structural-class aware",
    }
    regimes = ["clean", "noisy"]
    for axis, metric in zip(axes, metric_titles, strict=True):
        block = table[table["metric"] == metric].set_index("regime")
        positions = np.arange(len(regimes))
        for offset, method, column in [
            (-0.19, METHODS[0], "nearest_signature"),
            (0.19, METHODS[1], "nonlinear_one_sparse"),
        ]:
            colour, _ = METHOD_STYLE[method]
            values = block.loc[regimes, column].to_numpy()
            bars = axis.bar(positions + offset, values, 0.36, color=colour,
                            edgecolor=P4P["navy"], linewidth=0.65, zorder=3)
            axis.bar_label(bars, fmt="%.3f", padding=2,
                           fontsize=8 if surface == "discussion" else 6)
        for pos, regime in enumerate(regimes):
            row = block.loc[regime]
            axis.text(pos, 0.035, f"delta +{100 * row['delta']:.1f} pp\n"
                      f"95% CI [{100 * row['ci_low']:.1f}, {100 * row['ci_high']:.1f}]",
                      ha="center", va="bottom", fontsize=7.6 if surface == "discussion" else 5.7,
                      color=P4P["grey_navy"],
                      bbox={"boxstyle": "square,pad=0.18", "facecolor": P4P["white"],
                            "edgecolor": "none", "alpha": 0.92})
        axis.set_xticks(positions, ["Clean\n(n=3,300)", "Noisy\n(n=99,000)"])
        axis.set_ylim(0, 1.08)
        axis.set_title(metric_titles[metric])
        finish_axis(axis, surface=surface, grid_axis="y")
    axes[0].set_ylabel("Location accuracy")
    legend = [Patch(facecolor=METHOD_STYLE[m][0], edgecolor=P4P["navy"], label=METHOD_LABELS[m]) for m in METHODS]
    figure.legend(handles=legend, loc="upper center", bbox_to_anchor=(0.5, 0.955), ncol=2)
    title = (
        "Full nonlinear inversion improves the matched one-leak estimator"
        if surface == "discussion"
        else "Matched one-leak estimator comparison"
    )
    figure.suptitle(title, y=0.995)
    figure.text(
        0.5, 0.012,
        "Separate historical 45-node / 44-candidate validation experiment; identical observations within each pair. "
        "Do not compare its absolute accuracy numerically with the 770-node E3/E4 selected-state experiment.",
        ha="center", va="bottom", color=P4P["grey_navy"],
        fontsize=7.7 if surface == "discussion" else 5.8, wrap=True,
    )
    figure.tight_layout(rect=(0, 0.08, 1, 0.90))
    outputs = export_figure(
        figure, OUT / f"figures/{surface}/fig03_model_fidelity_validation", surface, overwrite=overwrite
    )
    plt.close(figure)
    return {"id": "FIG03", "outputs": outputs, "source": "fig03_model_fidelity_source.csv"}


def plot_fig04(table: pd.DataFrame, surface: str, overwrite: bool) -> dict:
    apply_p4p_style(surface)
    figure, axes = plt.subplots(1, 2, figsize=(11.0, 4.8) if surface == "discussion" else (7.08, 3.15))
    colour = P4P["azure"]
    axes[0].plot(table["k"], 100 * table["coverage"], color=colour, marker="o",
                 markeredgecolor=P4P["navy"], linewidth=1.8)
    axes[0].set_xlabel("Reported candidate-set size k")
    axes[0].set_ylabel("True-node coverage (%)")
    axes[0].set_title("Coverage rises with set size" if surface == "discussion" else "Coverage by set size")
    axes[0].set_ylim(0, 100)
    finish_axis(axes[0], surface=surface, grid_axis="y")

    axes[1].plot(table["mean_survey_length_m"] / 1000, 100 * table["coverage"], color=colour,
                 marker="o", markeredgecolor=P4P["navy"], linewidth=1.8)
    for k in [1, 3, 5, 10]:
        row = table[table["k"] == k].iloc[0]
        axes[1].annotate(f"k={k}", (row["mean_survey_length_m"] / 1000, 100 * row["coverage"]),
                         xytext=(4, 5), textcoords="offset points",
                         fontsize=8 if surface == "discussion" else 6)
    axes[1].set_xlabel("Mean incident-pipe survey burden (km)")
    axes[1].set_ylabel("True-node coverage (%)")
    axes[1].set_title(
        "Higher coverage costs more field survey" if surface == "discussion" else "Coverage by survey burden"
    )
    axes[1].set_ylim(0, 100)
    finish_axis(axes[1], surface=surface, grid_axis="y")
    title = (
        "Point estimates become candidate sets: coverage versus burden"
        if surface == "discussion"
        else "Candidate-set coverage and survey burden"
    )
    figure.suptitle(title, y=0.995)
    figure.text(
        0.5, 0.012,
        f"Nearest signature, locked test, n={int(table['n_cases'].iloc[0]):,} rows, "
        "historical 45-node / 44-candidate experiment. "
        "Burden is from the original v1 routes and was not recomputed after later solver repairs; nearest signature is route-invariant.",
        ha="center", va="bottom", color=P4P["grey_navy"],
        fontsize=7.7 if surface == "discussion" else 5.8, wrap=True,
    )
    figure.tight_layout(rect=(0, 0.09, 1, 0.92))
    outputs = export_figure(
        figure, OUT / f"figures/{surface}/fig04_point_set_tradeoff", surface, overwrite=overwrite
    )
    plt.close(figure)
    return {"id": "FIG04", "outputs": outputs, "source": "fig04_point_set_operating_curve_source.csv"}


def plot_fig05(table: pd.DataFrame, surface: str, overwrite: bool) -> dict:
    apply_p4p_style(surface)
    figure, axes = plt.subplots(1, 2, figsize=(11.0, 4.8) if surface == "discussion" else (7.08, 3.15))
    ordered = table.sort_values("n_nodes")
    axes[0].plot(ordered["n_nodes"], ordered["linear_pipeline_seconds_sequential"],
                 color=P4P["navy"], marker="o", markerfacecolor=P4P["azure"], linewidth=1.8)
    axes[0].set_xlabel("Nodes in exact-equivalent network")
    axes[0].set_ylabel("Sequential linear pipeline time (s)")
    axes[0].set_title("Reduction cuts sequential runtime" if surface == "discussion" else "Sequential runtime")
    axes[0].annotate(
        f"{ordered.iloc[0]['speedup_vs_770']:.1f}x faster",
        (ordered.iloc[0]["n_nodes"], ordered.iloc[0]["linear_pipeline_seconds_sequential"]),
        xytext=(12, 20), textcoords="offset points", arrowprops={"arrowstyle": "-", "color": P4P["grey_navy"]},
        fontsize=8 if surface == "discussion" else 6,
    )
    finish_axis(axes[0], surface=surface, grid_axis="y")

    axes[1].plot(ordered["n_nodes"], 100 * ordered["location_equivalence_top1_macro"],
                 color=P4P["navy"], marker="o", label="Top-1 macro")
    axes[1].plot(ordered["n_nodes"], 100 * ordered["top3_recall"],
                 color=P4P["coral"], marker="s", linestyle="--", label="Top-3 recall")
    axes[1].set_xlabel("Nodes in exact-equivalent network")
    axes[1].set_ylabel("Location accuracy (%)")
    axes[1].set_ylim(40, 72)
    axes[1].set_title("Saved predictions are unchanged" if surface == "discussion" else "Location accuracy")
    axes[1].legend(loc="center right")
    finish_axis(axes[1], surface=surface, grid_axis="y")
    title = (
        "E5 exact reduction changes cost, not the linear localisation result"
        if surface == "discussion"
        else "E5 exact-reduction ladder: runtime and localisation accuracy"
    )
    figure.suptitle(title, y=0.995)
    figure.text(
        0.5, 0.012,
        "Six exact-equivalent rungs, 770 to 179 nodes; 1,728 paired linear predictions per rung. "
        "Sequential timings are observational on the recorded execution path.",
        ha="center", va="bottom", color=P4P["grey_navy"],
        fontsize=7.7 if surface == "discussion" else 5.8, wrap=True,
    )
    figure.tight_layout(rect=(0, 0.09, 1, 0.92))
    outputs = export_figure(
        figure, OUT / f"figures/{surface}/fig05_e5_speed_accuracy", surface, overwrite=overwrite
    )
    plt.close(figure)
    return {"id": "FIG05", "outputs": outputs, "source": "fig05_e5_scaling_source.csv"}


def plot_fig06(table: pd.DataFrame, surface: str, overwrite: bool) -> dict:
    apply_p4p_style(surface)
    figure, axes = plt.subplots(
        1,
        2,
        figsize=(11.2, 5.0) if surface == "discussion" else (7.08, 3.35),
        sharey=True,
    )
    packed = table[table["dataset_id"] == "e3_parent_to_exact"]
    historical = table[table["dataset_id"] == "historical_n45_locked_test"]

    for method in METHODS:
        block = packed[packed["method"] == method]
        colour, marker = METHOD_STYLE[method]
        axes[0].plot(
            block["k"],
            100 * block["coverage"],
            color=colour,
            marker=marker,
            markeredgecolor=P4P["navy"],
            linewidth=1.8,
            label=METHOD_LABELS[method],
        )
        for k in [1, 3]:
            row = block[block["k"] == k].iloc[0]
            axes[0].annotate(
                f"{100 * row['coverage']:.0f}%",
                (k, 100 * row["coverage"]),
                xytext=(0, 7 if method == METHODS[0] else -12),
                textcoords="offset points",
                ha="center",
                fontsize=7.3 if surface == "discussion" else 5.5,
                color=colour,
            )
    axes[0].set_xlim(0.7, 3.3)
    axes[0].set_xticks([1, 3], ["Point estimate\nk=1", "Candidate set\nk=3"])
    axes[0].set_xlabel("Reported output")
    axes[0].set_ylabel("True-node coverage (%)")
    axes[0].set_title("E3 packed network | 9 candidates")
    axes[0].legend(loc="lower right")
    finish_axis(axes[0], surface=surface, grid_axis="y")

    axes[1].plot(
        historical["k"],
        100 * historical["coverage"],
        color=P4P["azure"],
        marker="o",
        markeredgecolor=P4P["navy"],
        linewidth=1.8,
        label="Linear nearest signature",
    )
    for k in [1, 3]:
        row = historical[historical["k"] == k].iloc[0]
        axes[1].annotate(
            f"k={k}: {100 * row['coverage']:.0f}%",
            (k, 100 * row["coverage"]),
            xytext=(0, -14 if k == 1 else 7),
            textcoords="offset points",
            ha="center",
            fontsize=7.3 if surface == "discussion" else 5.5,
            color=P4P["navy"],
        )
    axes[1].set_xlim(0.7, 3.3)
    axes[1].set_xticks([1, 3], ["Point estimate\nk=1", "Candidate set\nk=3"])
    axes[1].set_xlabel("Reported output")
    axes[1].set_title("Historical n45 locked test | 44 candidates")
    axes[1].legend(loc="lower right")
    finish_axis(axes[1], surface=surface, grid_axis="y")

    axes[0].set_ylim(0, 105)
    title = (
        "Three-candidate sets raise coverage in both studies, under different designs"
        if surface == "discussion"
        else "Point-to-set coverage in two distinct study designs"
    )
    figure.suptitle(title, y=0.995)
    figure.text(
        0.5,
        0.012,
        "Top-1 uses the selected prediction; Top-3 uses the retained ranked-set flag. "
        "Left: E3 Parent truth / Exact inversion, retained magnitudes at 0.1 mm, n=243/method. "
        f"Right: historical n45 nearest-signature locked test, n={int(historical['n_cases'].iloc[0]):,}. "
        "Panels are descriptive "
        "within-study curves; candidate universes and populations differ, so levels are not pooled.",
        ha="center",
        va="bottom",
        color=P4P["grey_navy"],
        fontsize=7.7 if surface == "discussion" else 5.8,
        wrap=True,
    )
    figure.tight_layout(rect=(0, 0.10, 1, 0.93))
    outputs = export_figure(
        figure,
        OUT / f"figures/{surface}/fig06_cross_dataset_point_set",
        surface,
        overwrite=overwrite,
    )
    plt.close(figure)
    return {"id": "FIG06", "outputs": outputs, "source": "fig06_cross_dataset_point_set_source.csv"}


def plot_fig07(table: pd.DataFrame, surface: str, overwrite: bool) -> dict:
    apply_p4p_style(surface)
    size = (13.8, 8.4) if surface == "discussion" else (7.08, 4.8)
    figure, grid = plt.subplots(2, 3, figsize=size, sharey=True, squeeze=False)
    axes = grid.ravel()
    for axis, sigma in zip(axes, NOISE_ORDER, strict=True):
        block = table[np.isclose(table["noise_sd_mm"], sigma)]
        axis.axvspan(0.7, 1.3, color=P4P["pale_cyan"], zorder=0)
        for method in METHODS:
            method_block = block[block["method"] == method].sort_values("magnitude_fraction")
            x = 100 * method_block["magnitude_fraction"].to_numpy()
            colour, marker = METHOD_STYLE[method]
            axis.plot(
                x,
                100 * method_block["top1_coverage"],
                color=colour,
                marker=marker,
                markerfacecolor=colour,
                markeredgecolor=P4P["navy"],
                linestyle="-",
                linewidth=1.55,
            )
            axis.plot(
                x,
                100 * method_block["top3_coverage"],
                color=colour,
                marker=marker,
                markerfacecolor=P4P["white"],
                markeredgecolor=colour,
                linestyle="--",
                linewidth=1.35,
            )
        axis.set_xticks([1, 5, 10, 20], ["1%", "5%", "10%", "20%"])
        axis.get_xticklabels()[0].set_fontstyle("italic")
        axis.set_xlim(0, 21)
        axis.set_ylim(0, 105)
        axis.set_title(noise_title(sigma))
        axis.set_xlabel("Leak magnitude / total demand")
        finish_axis(axis, surface=surface, grid_axis="y")
    figure.supylabel("True-node coverage (%)", x=0.006)
    legend = [
        plt.Line2D(
            [0],
            [0],
            color=METHOD_STYLE[method][0],
            marker=METHOD_STYLE[method][1],
            markerfacecolor=METHOD_STYLE[method][0],
            markeredgecolor=P4P["navy"],
            label=f"{METHOD_LABELS[method]} | Top-1",
        )
        for method in METHODS
    ]
    legend.extend(
        [
            plt.Line2D(
                [0],
                [0],
                color=METHOD_STYLE[method][0],
                marker=METHOD_STYLE[method][1],
                markerfacecolor=P4P["white"],
                markeredgecolor=METHOD_STYLE[method][0],
                linestyle="--",
                label=f"{METHOD_LABELS[method]} | Top-3 set",
            )
            for method in METHODS
        ]
    )
    figure.legend(handles=legend, loc="upper center", bbox_to_anchor=(0.5, 0.955), ncol=2)
    title = (
        "A three-location set recovers more noisy cases than a point estimate"
        if surface == "discussion"
        else "Packed-network Top-1 and Top-3 coverage"
    )
    figure.suptitle(title, y=0.995)
    figure.text(
        0.5,
        0.008,
        "E3 saved case rows only; no rerun. Parent truth / Exact inversion, 9 candidates, 3 selected states. "
        "Clean n=27/method/magnitude; noisy n=81. The 1% magnitude and noise levels except 0.1 mm are exploratory.",
        ha="center",
        va="bottom",
        color=P4P["grey_navy"],
        fontsize=7.7 if surface == "discussion" else 5.7,
        wrap=True,
    )
    figure.tight_layout(rect=(0, 0.055, 1, 0.88))
    outputs = export_figure(
        figure,
        OUT / f"figures/{surface}/fig07_packed_topk_by_noise",
        surface,
        overwrite=overwrite,
    )
    plt.close(figure)
    return {"id": "FIG07", "outputs": outputs, "source": "fig07_packed_topk_by_noise_source.csv"}


BUILDERS = [plot_fig01, plot_fig02, plot_fig03, plot_fig04, plot_fig05, plot_fig06, plot_fig07]
FIGURE_METADATA = {
    "FIG01": {
        "question": "How do linear and nonlinear point estimates change with leak magnitude and noise, including the saved 1% cases?",
        "takeaway": "Both estimators degrade similarly as noise rises; 1% cases are available but explicitly exploratory.",
        "boundary": "Three selected Parent states and nine candidates; 1% is exploratory and no field-performance claim is supported.",
        "evidence_label": "SYNTHETIC | E3 CANDIDATE; 1% EXPLORATORY",
        "denominator": "Per method and magnitude: clean n=27; each noisy condition n=81.",
        "uncertainty": "No interval plotted; bars are descriptive proportions from all retained rows in each displayed cell.",
        "alt_text": (
            "Six grouped-bar panels compare linear nearest-signature and nonlinear one-sparse exact-location "
            "accuracy at four leak magnitudes and six noise levels. Both methods are nearly coincident; "
            "accuracy falls as noise rises and improves as leak magnitude rises. The 1% groups are banded."
        ),
    },
    "FIG02": {
        "question": "What accuracy is lost when inversion uses the approximate Map reduction rather than the Exact reduction?",
        "takeaway": "Map reduction has a negative paired accuracy contrast across all retained noise levels for both methods.",
        "boundary": "Paired case-bootstrap intervals are candidate evidence and do not establish network-transfer performance.",
        "evidence_label": "SYNTHETIC | PAIRED CANDIDATE CONTRAST",
        "denominator": "n=81 paired Parent-truth cases per method and noise level, pooled over retained 5%, 10%, and 20% magnitudes.",
        "uncertainty": "95% paired case-bootstrap intervals read from the retained contrast table.",
        "alt_text": (
            "Horizontal point-and-interval chart of E4 Map minus E3 Exact top-1 accuracy. All twelve method-by-noise "
            "contrasts are negative; the largest penalty is about 33 percentage points without noise."
        ),
    },
    "FIG03": {
        "question": (
            "Does full nonlinear inversion improve the otherwise matched one-leak estimator "
            "in the historical validation experiment?"
        ),
        "takeaway": "Nonlinear one-sparse improves both exact-node and structural-class-aware accuracy in clean and noisy arms.",
        "boundary": "A separate 45-node, 44-candidate experiment; absolute levels must not be pooled with E3/E4.",
        "evidence_label": "SYNTHETIC | HISTORICAL MODEL-VALIDATION STUDY",
        "denominator": "Paired cases: clean n=3,300 and noisy n=99,000 for each displayed metric.",
        "uncertainty": "95% paired bootstrap intervals for the nonlinear-minus-linear accuracy delta.",
        "alt_text": (
            "Two grouped-bar panels compare matched linear and nonlinear one-leak estimators for exact-node and "
            "structural-class-aware accuracy. Nonlinear accuracy is higher in clean and noisy regimes, with paired "
            "delta intervals printed inside each bar group."
        ),
    },
    "FIG04": {
        "question": "How much coverage is gained by returning a candidate set, and what survey burden accompanies it?",
        "takeaway": "Candidate sets increase coverage monotonically while increasing the incident-pipe survey burden.",
        "boundary": "Nearest signature only; original v1 burden routes, which were not recomputed after later solver repairs.",
        "evidence_label": "SYNTHETIC | HISTORICAL LOCKED TEST",
        "denominator": "n=42,840 locked-test rows for nearest signature at every reported k.",
        "uncertainty": "No interval plotted; the curve is a descriptive census of the retained locked-test rows.",
        "alt_text": (
            "Two line charts show nearest-signature true-node coverage rising from 32 percent at k=1 toward 100 "
            "percent at large candidate sets, while mean incident-pipe survey burden rises from under one kilometre "
            "to more than seventeen kilometres."
        ),
    },
    "FIG05": {
        "question": "What does the E5 exact-reduction ladder change in runtime and localisation accuracy?",
        "takeaway": (
            "The complete sequential linear sweep pipeline has a 90.7x runtime ratio from 770 to 179 nodes "
            "with identical saved linear predictions."
        ),
        "boundary": "Sequential timings are observational; accuracy equivalence is specific to the retained E5 cases.",
        "evidence_label": "SYNTHETIC | E5 RETAINED EXACT-REDUCTION LADDER",
        "denominator": "1,728 paired linear predictions per exact-equivalent rung; six rungs from 770 to 179 nodes.",
        "uncertainty": "No inferential interval; timings are observed sequential totals and accuracies are retained paired summaries.",
        "alt_text": (
            "A complete linear sweep-pipeline timing falls from 450 seconds at 770 nodes to about 5 seconds at 179 nodes, "
            "a 90.7x runtime ratio. A companion panel shows flat Top-1 and Top-3 accuracy lines "
            "across all six exact-equivalent rungs."
        ),
    },
    "FIG06": {
        "question": "What coverage is gained by returning three candidates instead of one in each available study?",
        "takeaway": (
            "Returning three ranked candidates raises coverage in both studies, while the different candidate "
            "universes prevent pooled level claims."
        ),
        "boundary": (
            "Faceted descriptive coordination only: E3 has 9 candidates and n=243 per method; the historical "
            "locked test has 44 candidates and n=42,840."
        ),
        "evidence_label": "SYNTHETIC | DISTINCT STUDIES; NOT POOLED",
        "denominator": (
            "E3: n=243 per method at retained magnitudes and 0.1 mm noise. Historical n45: n=42,840 "
            "nearest-signature locked-test rows."
        ),
        "uncertainty": "No interval plotted; each panel is a descriptive census of its retained rows.",
        "alt_text": (
            "Two separate slope charts coordinate point-to-set evidence without pooling studies. In the "
            "nine-candidate E3 panel, linear and nonlinear coverage rises from roughly 63 percent at k=1 to "
            "roughly 81 to 82 percent at k=3. In the 44-candidate historical panel, nearest-signature coverage "
            "rises from 32 percent at k=1 to 63 percent at k=3."
        ),
    },
    "FIG07": {
        "question": "How much does a three-location set improve on a point estimate across E3 magnitude and noise conditions?",
        "takeaway": (
            "Top-3 coverage consistently exceeds Top-1 coverage, especially once sensor noise makes exact point "
            "localisation difficult."
        ),
        "boundary": "Three selected Parent states and nine candidates; 1% and all noise levels except 0.1 mm are exploratory.",
        "evidence_label": "SYNTHETIC | E3 SAVED CASES; 1% EXPLORATORY",
        "denominator": "Per method and magnitude: clean n=27; each noisy condition n=81.",
        "uncertainty": "No interval plotted; lines are descriptive proportions from all retained rows in each displayed cell.",
        "alt_text": (
            "Six panels by sensor-noise level compare Top-1 point coverage with Top-3 candidate-set coverage "
            "for linear nearest signature and nonlinear one-sparse estimation across 1, 5, 10 and 20 percent "
            "leak magnitudes. Open dashed Top-3 lines generally sit above filled solid Top-1 lines."
        ),
    },
}


def png_dimensions(path: Path) -> list[int]:
    header = path.read_bytes()[16:24]
    return [int.from_bytes(header[:4], "big"), int.from_bytes(header[4:], "big")]


def build_manifest(surface: str, records: list[dict], tables: dict[str, pd.DataFrame]) -> dict:
    figures = []
    for record in records:
        meta = FIGURE_METADATA[record["id"]]
        source_path = OUT / "source_data" / record["source"]
        outputs = []
        for path in record["outputs"]:
            item = {"path": relative(path), "format": path.suffix.lstrip(".")}
            if path.suffix == ".png":
                item["pixel_dimensions"] = png_dimensions(path)
                item["dpi"] = 350 if surface == "paper" else 180
            outputs.append(item)
        figures.append(
            {
                "figure_id": record["id"],
                "status": "candidate",
                "analytical_question": meta["question"],
                "supported_takeaway": meta["takeaway"],
                "claim_boundary": meta["boundary"],
                "display_evidence_labels": [meta["evidence_label"]],
                "denominators": meta["denominator"],
                "uncertainty": meta["uncertainty"],
                "alt_text": meta["alt_text"],
                "qualifications": [meta["boundary"]],
                "source_data": {"path": relative(source_path), "sha256": sha256(source_path),
                                "rows": int(tables[record["source"]].shape[0])},
                "outputs": outputs,
                "manual_values_used": False,
            }
        )
    return {
        "figure_suite": f"e1_e5_cross_study_figures_v1_{surface}",
        "surface": surface,
        "status": "candidate",
        "suite_claim_boundary": (
            "Coordinated synthetic evidence from distinct experiments. Absolute accuracy is never pooled across "
            "the E3/E4 selected-state study and the historical 45-node workstreams."
        ),
        "design_contract": {
            "guide": "docs/FIGURE_GUIDE.md",
            "background": P4P["white"],
            "palette": "P4P mid-year conference palette",
            "formats": ["pdf", "svg", "png"] if surface == "paper" else ["pdf", "png"],
            "png_dpi": 350 if surface == "paper" else 180,
            "paper_title_policy": "neutral" if surface == "paper" else "not_applicable",
        },
        "no_hydraulic_or_inversion_rerun": True,
        "no_retained_evidence_modification": True,
        "generator": {"path": relative(Path(__file__)), "sha256": sha256(Path(__file__))},
        "style": {"path": "scripts/visual_reports/p4p_figure_style.py",
                  "sha256": sha256(ROOT / "scripts/visual_reports/p4p_figure_style.py")},
        "retained_sources": [
            {"key": key, "path": relative(path), "sha256": sha256(path)}
            for key, path in SOURCES.items()
        ],
        "figures": figures,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--surface", choices=["discussion", "paper", "all"], default="all")
    parser.add_argument("--overwrite", action="store_true")
    args = parser.parse_args()
    data = load_sources()
    tables = build_source_tables(data)
    write_source_tables(tables, args.overwrite)
    surfaces = ["discussion", "paper"] if args.surface == "all" else [args.surface]
    for surface in surfaces:
        records = [builder(table, surface, args.overwrite) for builder, table in zip(BUILDERS, tables.values(), strict=True)]
        manifest_path = OUT / f"figure_manifest_{surface}.json"
        if manifest_path.exists() and not args.overwrite:
            raise FileExistsError(f"Refusing to overwrite manifest: {manifest_path}")
        manifest_path.write_text(json.dumps(build_manifest(surface, records, tables), indent=2) + "\n", encoding="utf-8")
        for record in records:
            for path in record["outputs"]:
                print(f"wrote {relative(path)}")
        print(f"wrote {relative(manifest_path)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
