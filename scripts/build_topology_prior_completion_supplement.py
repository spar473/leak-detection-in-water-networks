#!/usr/bin/env python3
"""Build non-retuning completion supplements from frozen workstream evidence."""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
from typing import Any, cast

import matplotlib
import numpy as np
import pandas as pd
from matplotlib.lines import Line2D

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
WORKSTREAM = (
    ROOT
    / "results"
    / "workstreams"
    / "numerically_verified_topology_prior_replication_v1"
)
REPLICATION = WORKSTREAM / "replication_final_v3"
ANALYSIS = REPLICATION / "analysis_final"
AUDIT = WORKSTREAM / "invalidated_vs_corrected_audit"
SOURCE = ROOT / "results" / "next_phase" / "cross_seed_generalisation_v1"
DEFAULT_OUTPUT = WORKSTREAM / "completion_supplement_v3"
PROTOCOL_ID = "numerically_verified_topology_prior_replication_v1"
REPRESENTATIVE_DATASET = "seed_20260723:n60:s16"
REPRESENTATIVE_CASE = (
    f"{REPRESENTATIVE_DATASET}:two_leak:all_node:clean:test:0:"
    "graph_positive_ridge"
)

plt.rcParams["svg.hashsalt"] = "topology-prior-completion-v3"


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def refuse_nonempty(path: Path) -> None:
    if path.exists() and any(path.iterdir()):
        raise FileExistsError(f"Refusing to overwrite completion supplement: {path}")


def save_figure(fig: Any, output: Path, stem: str) -> list[Path]:
    png = output / f"{stem}.png"
    svg = output / f"{stem}.svg"
    fig.savefig(png, dpi=180, metadata={"Software": "P4P completion supplement"})
    fig.savefig(svg, metadata={"Date": None})
    plt.close(fig)
    return [png, svg]


def solver_validity_figure(output: Path) -> list[Path]:
    frame = pd.read_csv(
        WORKSTREAM / "solver_validity_final_v4" / "solver_validation_cases.csv",
        low_memory=False,
    )
    display_floor = 1e-18
    production_fit = frame["objective_data_fit"].to_numpy(dtype=float)
    reference_fit = frame["reference_objective_data_fit"].to_numpy(dtype=float)
    production_relative = frame["data_relative_residual"].to_numpy(dtype=float)
    reference_relative = production_relative * np.sqrt(
        np.divide(
            reference_fit,
            production_fit,
            out=np.ones_like(reference_fit),
            where=production_fit > 0,
        )
    )

    bounded_columns = [
        "kkt_stationarity_normalised",
        "kkt_dual_normalised",
        "kkt_complementarity_normalised",
        "kkt_projected_gradient_lipschitz_normalised",
    ]
    reference_bounded_columns = [f"reference_{name}" for name in bounded_columns]
    production_optimality = np.nanmax(
        frame[
            bounded_columns + ["stationarity_stationarity_normalised"]
        ].to_numpy(dtype=float),
        axis=1,
    )
    reference_optimality = np.nanmax(
        frame[
            reference_bounded_columns
            + ["reference_stationarity_stationarity_normalised"]
        ].to_numpy(dtype=float),
        axis=1,
    )

    fig, axes = plt.subplots(2, 2, figsize=(12.5, 9.2), constrained_layout=True)
    residual_x = np.log10(np.maximum(reference_relative, display_floor))
    residual_y = np.log10(np.maximum(production_relative, display_floor))
    residual_limits = (
        float(min(residual_x.min(), residual_y.min())),
        float(max(residual_x.max(), residual_y.max())),
    )
    axes[0, 0].hexbin(residual_x, residual_y, gridsize=52, mincnt=1, cmap="viridis")
    axes[0, 0].plot(residual_limits, residual_limits, color="black", linewidth=0.8)
    axes[0, 0].set_xlabel("reference log10 relative data residual")
    axes[0, 0].set_ylabel("production log10 relative data residual")
    axes[0, 0].set_title("Production versus reference (display floor 1e-18)")

    for validation_class, group in frame.groupby("validation_class"):
        values = np.sort(
            np.maximum(
                np.abs(
                    group["comparison_objective_gap_problem_scaled"].to_numpy(
                        dtype=float
                    )
                ),
                display_floor,
            )
        )
        axes[0, 1].plot(
            values,
            np.arange(1, len(values) + 1) / len(values),
            label=str(validation_class).replace("_", " "),
        )
    axes[0, 1].axvline(1e-8, color="#d95f02", linestyle="--", label="1e-8 limit")
    axes[0, 1].set_xscale("log")
    axes[0, 1].set_xlabel("absolute objective gap (values below 1e-18 at floor)")
    axes[0, 1].set_ylabel("empirical cumulative fraction")
    axes[0, 1].set_title("Independent objective agreement")
    axes[0, 1].legend(fontsize=7)

    optimality_x = np.log10(np.maximum(reference_optimality, display_floor))
    optimality_y = np.log10(np.maximum(production_optimality, display_floor))
    optimality_limits = (
        float(min(optimality_x.min(), optimality_y.min(), -8.0)),
        float(max(optimality_x.max(), optimality_y.max(), -8.0)),
    )
    axes[1, 0].hexbin(
        optimality_x,
        optimality_y,
        gridsize=52,
        mincnt=1,
        cmap="magma",
    )
    axes[1, 0].plot(optimality_limits, optimality_limits, color="black", linewidth=0.8)
    axes[1, 0].axhline(-8, color="#d95f02", linestyle="--", linewidth=0.8)
    axes[1, 0].axvline(-8, color="#d95f02", linestyle="--", linewidth=0.8)
    axes[1, 0].set_xlabel("reference log10 normalised optimality residual")
    axes[1, 0].set_ylabel("production log10 normalised optimality residual")
    axes[1, 0].set_title("KKT/stationarity diagnostic (display floor 1e-18)")

    counts = cast(pd.DataFrame, (
        cast(Any, frame).groupby(["validation_class", "validity_pass"])
        .size()
        .unstack(fill_value=0)
    ))
    counts = cast(
        pd.DataFrame,
        cast(Any, counts).rename(columns={False: "failed", True: "passed"}),
    )
    for column in ("failed", "passed"):
        if column not in counts:
            counts[column] = 0
    counts[["passed", "failed"]].plot(
        kind="bar",
        stacked=True,
        color=["#1b9e77", "#d95f02"],
        ax=axes[1, 1],
    )
    axes[1, 1].set_ylabel("validation cases")
    axes[1, 1].set_xlabel("validation class")
    axes[1, 1].set_title("Frozen validity pass/fail")
    axes[1, 1].tick_params(axis="x", rotation=18)
    axes[1, 1].legend(title="status")
    fig.suptitle("Gate 1 solver-validity evidence: 79,450 frozen cases")
    return save_figure(fig, output, "solver_validity_complete")


def seed_level_paired_effect_figure(output: Path) -> list[Path]:
    effects = pd.read_csv(ANALYSIS / "seed_paired_effects.csv")
    effects = effects[
        effects["comparator"].eq("positive_ridge")
        & effects["metric"].eq("mean_matched_graph_distance")
    ].copy()
    conditions = [
        ("all_node", "clean"),
        ("all_node", "scenario_noisy"),
        ("candidate", "clean"),
        ("candidate", "scenario_noisy"),
    ]
    labels = ["all\nclean", "all\nnoisy", "candidate\nclean", "candidate\nnoisy"]
    seeds = sorted(cast(Any, effects["seed"]).unique())
    colours = plt.get_cmap("tab10")(np.linspace(0, 0.8, len(seeds)))
    fig, axes = plt.subplots(
        1,
        3,
        figsize=(15.5, 5.3),
        gridspec_kw={"width_ratios": [1.15, 1.15, 0.9]},
        constrained_layout=True,
    )
    for axis, view, title in zip(
        axes[:2],
        ("two_leak", "one_leak"),
        ("Primary two-leak", "Derived one-leak"),
        strict=True,
    ):
        view_frame = cast(
            pd.DataFrame,
            effects[cast(Any, effects["leak_view"]).eq(view)],
        )
        for colour, seed in zip(colours, seeds, strict=True):
            seed_frame = cast(
                pd.DataFrame,
                view_frame[cast(Any, view_frame["seed"]).eq(seed)],
            )
            ordered = cast(
                pd.DataFrame,
                cast(Any, seed_frame)
                .set_index(["space", "measurement_mode"])
                .loc[conditions],
            )
            axis.plot(
                range(len(conditions)),
                ordered["mean_effect"],
                color=colour,
                marker="o",
                linewidth=1.2,
                label=str(seed),
            )
        totals = cast(pd.DataFrame, (
            cast(Any, view_frame).groupby(["space", "measurement_mode"])[
                ["valid_pairs", "attempted_pairs"]
            ].sum()
        ))
        axis.set_xticks(range(len(conditions)))
        axis.set_xticklabels(
            [
                f"{label}\nn={int(cast(Any, totals).loc[key, 'valid_pairs'])}/"
                f"{int(cast(Any, totals).loc[key, 'attempted_pairs'])}"
                for label, key in zip(labels, conditions, strict=True)
            ]
        )
        axis.axhline(0, color="black", linewidth=0.8)
        axis.set_ylabel("distance benefit: Positive Ridge minus Graph (hops)")
        axis.set_title(title)
        axis.grid(axis="y", alpha=0.2)
    axes[0].legend(title="seed", fontsize=7)

    counts = pd.read_csv(ANALYSIS / "sample_counts.csv")
    counts = counts[
        counts["leak_view"].eq("two_leak")
        & counts["space"].eq("all_node")
        & counts["measurement_mode"].eq("clean")
        & counts["method"].eq("graph_positive_ridge")
    ]
    composition = counts.pivot_table(
        index="seed",
        columns="network_size",
        values="attempted_rows",
        aggfunc="sum",
        fill_value=0,
    ).reindex(seeds)
    composition.plot(kind="bar", stacked=True, ax=axes[2], colormap="Blues")
    axes[2].set_title("Primary sample composition")
    axes[2].set_xlabel("seed")
    axes[2].set_ylabel("attempted paired scenarios")
    axes[2].tick_params(axis="x", rotation=35)
    axes[2].legend(title="network size")
    fig.suptitle("Every equal-seed paired distance estimate and frozen composition")
    return save_figure(fig, output, "seed_level_paired_effects_complete")


def calibration_transfer_figure(output: Path) -> list[Path]:
    frame = pd.read_csv(ANALYSIS / "calibration_test_transfer.csv")
    frame = frame[frame["leak_view"].eq("two_leak")].copy()
    frame["boundary"] = frame[
        ["lambda_boundary_graph", "gamma_boundary_graph"]
    ].any(axis=1)
    combinations = [
        ("all_node", "clean", "o", "#1b9e77"),
        ("all_node", "scenario_noisy", "s", "#d95f02"),
        ("candidate", "clean", "^", "#7570b3"),
        ("candidate", "scenario_noisy", "D", "#e7298a"),
    ]
    fig, axes = plt.subplots(1, 3, figsize=(16, 5.3), constrained_layout=True)
    for space, mode, marker, colour in combinations:
        subset = cast(
            pd.DataFrame,
            frame[
                cast(Any, frame["space"]).eq(space)
                & cast(Any, frame["measurement_mode"]).eq(mode)
            ],
        )
        axes[0].scatter(
            subset["calibration_distance_effect"],
            subset["test_distance_effect"],
            marker=marker,
            color=colour,
            s=32,
            alpha=0.75,
            label=f"{space}, {mode.replace('scenario_', '')}",
        )
        boundary = cast(pd.DataFrame, subset[cast(Any, subset["boundary"])])
        axes[0].scatter(
            boundary["calibration_distance_effect"],
            boundary["test_distance_effect"],
            marker=marker,
            facecolors="none",
            edgecolors="black",
            s=76,
            linewidths=1.0,
        )
    axes[0].axhline(0, color="black", linewidth=0.7)
    axes[0].axvline(0, color="black", linewidth=0.7)
    axes[0].set_xlabel("dataset calibration distance benefit (hops)")
    axes[0].set_ylabel("held-out test distance benefit (hops)")
    axes[0].set_title("Dataset-level transfer")
    axes[0].legend(fontsize=7)

    lambda_values = sorted(cast(Any, frame["lambda_graph"]).unique())
    gamma_values = sorted(cast(Any, frame["gamma_graph"]).unique())
    for axis, mode in zip(axes[1:], ("clean", "scenario_noisy"), strict=True):
        mode_frame = cast(
            pd.DataFrame,
            frame[cast(Any, frame["measurement_mode"]).eq(mode)],
        )
        for space, colour in (("all_node", "#1b9e77"), ("candidate", "#7570b3")):
            selected = cast(
                pd.DataFrame,
                mode_frame[cast(Any, mode_frame["space"]).eq(space)],
            )
            grouped = cast(pd.DataFrame, (
                cast(Any, selected).groupby(
                    ["lambda_graph", "gamma_graph", "boundary"], dropna=False
                )
                .size()
                .reset_index(name="datasets")
            ))
            axis.scatter(
                grouped["lambda_graph"].map(lambda_values.index),
                grouped["gamma_graph"].map(gamma_values.index),
                s=20 + 16 * grouped["datasets"],
                color=colour,
                marker="o" if space == "all_node" else "s",
                edgecolors=np.where(grouped["boundary"], "black", colour),
                linewidths=np.where(grouped["boundary"], 1.3, 0.3),
                alpha=0.75,
                label=space,
            )
        axis.set_xticks(range(len(lambda_values)))
        axis.set_xticklabels(
            ["0" if value == 0 else f"{value:.0e}" for value in lambda_values],
            rotation=45,
            ha="right",
        )
        axis.set_yticks(range(len(gamma_values)))
        axis.set_yticklabels(
            ["0" if value == 0 else f"{value:.0e}" for value in gamma_values]
        )
        axis.set_xlabel("selected lambda")
        axis.set_ylabel("selected gamma")
        axis.set_title(f"{mode.replace('scenario_', '').title()} selections")
        axis.legend(fontsize=7)
    fig.suptitle(
        "Frozen calibration-to-test transfer and selections; black outlines mark grid boundaries"
    )
    return save_figure(fig, output, "calibration_test_transfer_complete")


def support_spread_figure(output: Path) -> list[Path]:
    frame = pd.read_csv(ANALYSIS / "mechanism_cases.csv.gz", low_memory=False)
    frame = frame[frame["leak_view"].eq("two_leak") & frame["pair_valid"]].copy()
    fig, axes = plt.subplots(2, 2, figsize=(12.5, 9.2), constrained_layout=True)
    axes[0, 0].hexbin(
        frame["fraction_mass_at_true_nodes_positive"],
        frame["fraction_mass_at_true_nodes_graph"],
        gridsize=45,
        mincnt=1,
        cmap="viridis",
    )
    axes[0, 0].plot([0, 1], [0, 1], color="black", linewidth=0.8)
    axes[0, 0].set_xlabel("Positive Ridge exact true-node mass fraction")
    axes[0, 0].set_ylabel("Graph exact true-node mass fraction")
    axes[0, 0].set_title("Exact true-node coefficient mass")

    mass_changes = [
        frame["fraction_mass_at_true_nodes_graph"]
        - frame["fraction_mass_at_true_nodes_positive"],
        frame["fraction_mass_within_1_hop_graph"]
        - frame["fraction_mass_within_1_hop_positive"],
        frame["fraction_mass_within_2_hops_graph"]
        - frame["fraction_mass_within_2_hops_positive"],
    ]
    axes[0, 1].boxplot(
        mass_changes,
        tick_labels=["exact", "within 1 hop", "within 2 hops"],
        showfliers=False,
    )
    axes[0, 1].axhline(0, color="black", linewidth=0.8)
    axes[0, 1].set_ylabel("Graph minus Positive Ridge mass fraction")
    axes[0, 1].set_title("Neighbourhood mass redistribution")

    distance_benefit = (
        frame["mean_matched_graph_distance_positive"]
        - frame["mean_matched_graph_distance_graph"]
    )
    non_event = ~frame["oversmoothing_event"]
    axes[1, 0].scatter(
        frame.loc[non_event, "effective_support_change_fraction"],
        distance_benefit[non_event],
        s=10,
        alpha=0.25,
        color="#4c78a8",
        label="other valid pair",
    )
    event = frame["oversmoothing_event"]
    axes[1, 0].scatter(
        frame.loc[event, "effective_support_change_fraction"],
        distance_benefit[event],
        s=22,
        alpha=0.85,
        color="#d62728",
        label="strict oversmoothing event",
    )
    axes[1, 0].axhline(0, color="black", linewidth=0.7)
    axes[1, 0].axvline(0, color="black", linewidth=0.7)
    axes[1, 0].set_xlabel("effective-support change fraction (Graph vs Positive)")
    axes[1, 0].set_ylabel("distance benefit: Positive Ridge minus Graph (hops)")
    axes[1, 0].set_title("Distance improvement versus support degradation")
    axes[1, 0].legend(fontsize=8)

    tiny = np.finfo(float).tiny
    roughness_positive = np.log10(
        np.maximum(cast(Any, frame["graph_roughness_positive"]).to_numpy(dtype=float), tiny)
    )
    roughness_graph = np.log10(
        np.maximum(cast(Any, frame["graph_roughness_graph"]).to_numpy(dtype=float), tiny)
    )
    limits = (
        float(min(roughness_positive.min(), roughness_graph.min())),
        float(max(roughness_positive.max(), roughness_graph.max())),
    )
    axes[1, 1].hexbin(
        roughness_positive,
        roughness_graph,
        gridsize=45,
        mincnt=1,
        cmap="magma",
    )
    axes[1, 1].plot(limits, limits, color="black", linewidth=0.8)
    axes[1, 1].set_xlabel("Positive Ridge log10 graph roughness")
    axes[1, 1].set_ylabel("Graph log10 graph roughness")
    axes[1, 1].set_title("Recovered-coefficient graph roughness")
    fig.suptitle("Primary matched support spreading and oversmoothing evidence")
    return save_figure(fig, output, "support_spreading_oversmoothing_complete")


def _seed_bootstrap_interval(values: np.ndarray) -> tuple[float, float, float]:
    rng = np.random.default_rng(20260718)
    draws = rng.choice(values, size=(5000, len(values)), replace=True).mean(axis=1)
    lower, upper = np.quantile(draws, [0.025, 0.975])
    return float(values.mean()), float(lower), float(upper)


def corrected_primary_performance_figure(output: Path) -> list[Path]:
    frame = pd.read_csv(ANALYSIS / "seed_method_summary.csv")
    frame = frame[
        frame["leak_view"].eq("two_leak") & frame["space"].eq("candidate")
    ].copy()
    methods = ["nnls", "positive_ridge", "graph_positive_ridge", "ridge"]
    method_labels = ["NNLS", "Positive\nRidge", "Graph Positive\nRidge", "Ridge"]
    modes = [("clean", "#1b9e77"), ("scenario_noisy", "#d95f02")]
    seeds = sorted(cast(Any, frame["seed"]).unique())
    seed_markers = ["o", "s", "^", "D", "P"]
    fig, axes = plt.subplots(1, 2, figsize=(13, 5.8), constrained_layout=True)
    for axis, metric, ylabel in zip(
        axes,
        ("mean_mean_matched_graph_distance", "mean_top_5_complete_support"),
        (
            "absolute matched distance (hops; lower is better)",
            "absolute Top-5 complete support",
        ),
        strict=True,
    ):
        for mode_index, (mode, colour) in enumerate(modes):
            offset = -0.16 if mode_index == 0 else 0.16
            for method_index, method in enumerate(methods):
                subset = cast(
                    pd.DataFrame,
                    frame[
                        cast(Any, frame["measurement_mode"]).eq(mode)
                        & cast(Any, frame["method"]).eq(method)
                    ],
                )
                subset = cast(
                    pd.DataFrame,
                    cast(Any, subset).sort_values("seed"),
                )
                values = subset[metric].to_numpy(dtype=float)
                mean, lower, upper = _seed_bootstrap_interval(values)
                for seed_index, value in enumerate(values):
                    axis.scatter(
                        method_index + offset + (seed_index - 2) * 0.018,
                        value,
                        marker=seed_markers[seed_index],
                        s=28,
                        facecolor=colour,
                        edgecolor="black",
                        linewidth=0.35,
                        alpha=0.8,
                    )
                axis.errorbar(
                    method_index + offset,
                    mean,
                    yerr=[[mean - lower], [upper - mean]],
                    fmt="_",
                    markersize=13,
                    color=colour,
                    capsize=4,
                    linewidth=2,
                )
                count = int(cast(Any, subset["valid_rows"]).sum())
                axis.annotate(
                    f"n={count}",
                    (method_index + offset, upper),
                    xytext=(0, 5),
                    textcoords="offset points",
                    ha="center",
                    fontsize=6.5,
                    color=colour,
                )
        axis.set_xticks(range(len(methods)), method_labels)
        axis.set_ylabel(ylabel)
        axis.grid(axis="y", alpha=0.2)
    mode_handles = [
        Line2D(
            [0],
            [0],
            color=colour,
            linewidth=3,
            label=mode.replace("scenario_", ""),
        )
        for mode, colour in modes
    ]
    seed_handles = [
        Line2D(
            [0],
            [0],
            marker=marker,
            linestyle="none",
            markerfacecolor="white",
            markeredgecolor="black",
            label=str(seed),
        )
        for seed, marker in zip(seeds, seed_markers, strict=True)
    ]
    axes[0].legend(handles=mode_handles + seed_handles, fontsize=7, ncol=2)
    fig.suptitle(
        "Corrected primary candidate-space performance: seed values, "
        "equal-seed 95% bootstrap intervals, and valid n"
    )
    return save_figure(fig, output, "corrected_primary_performance_complete")


def invalidated_coefficient_figure(output: Path) -> list[Path]:
    frame = pd.read_csv(
        AUDIT / "invalidated_corrected_case_audit.csv.gz", low_memory=False
    )
    invalidated = np.load(AUDIT / "invalidated_coefficients.npz")
    corrected_path = (
        REPLICATION
        / "two_leak"
        / "test"
        / "per_solve"
        / "seed_20260723__n60__s16.npz"
    )
    corrected = np.load(corrected_path)
    invalidated_lookup = {
        str(case_id): index for index, case_id in enumerate(invalidated["case_ids"])
    }
    corrected_lookup = {
        str(case_id): index for index, case_id in enumerate(corrected["case_ids"])
    }
    old_index = invalidated_lookup[REPRESENTATIVE_CASE]
    new_index = corrected_lookup[REPRESENTATIVE_CASE]
    length = int(corrected["coefficient_lengths"][new_index])
    old_x = invalidated["invalidated_coefficients"][old_index, :length]
    new_x = corrected["production_coefficients"][new_index, :length]

    fig, axes = plt.subplots(1, 2, figsize=(11, 4.6))
    maximum = max(float(np.max(old_x)), float(np.max(new_x)), np.finfo(float).eps)
    axes[0].scatter(old_x * 1e3, new_x * 1e3, s=20, alpha=0.75)
    axes[0].plot([0, maximum * 1e3], [0, maximum * 1e3], color="black", linewidth=0.8)
    axes[0].set_xlabel("invalidated coefficient (L/s)")
    axes[0].set_ylabel("corrected coefficient (L/s)")
    axes[0].set_title("Representative coefficient vector")

    methods = ["nnls", "positive_ridge", "graph_positive_ridge", "ridge"]
    values = [
        frame.loc[
            frame["method"].eq(method),
            "invalidated_corrected_coefficient_relative_l2_difference",
        ].to_numpy(dtype=float)
        for method in methods
    ]
    axes[1].boxplot(values, tick_labels=methods, showfliers=False)
    axes[1].set_yscale("log")
    axes[1].set_ylabel("relative coefficient L2 difference")
    axes[1].set_title("All invalidated-versus-corrected cases")
    axes[1].tick_params(axis="x", rotation=25)
    fig.suptitle("Invalidated-versus-corrected coefficient comparison")
    fig.tight_layout()
    return save_figure(fig, output, "invalidated_corrected_coefficients")


def parameter_selection_figure(output: Path) -> list[Path]:
    grid = pd.read_csv(
        REPLICATION / "two_leak" / "calibration" / "calibration_grid_summary.csv"
    )
    selections = pd.read_csv(
        REPLICATION / "two_leak" / "calibration" / "calibration_selections.csv"
    )
    grid = grid[
        grid["space"].eq("candidate")
        & grid["method"].eq("graph_positive_ridge")
    ].copy()
    selections = selections[
        selections["space"].eq("candidate")
        & selections["method"].eq("graph_positive_ridge")
    ].copy()
    lambda_values = sorted(cast(Any, grid["lambda"]).unique())
    gamma_values = sorted(cast(Any, grid["gamma"]).unique())
    fig, axes = plt.subplots(2, 2, figsize=(12, 9), constrained_layout=True)
    for row, mode in enumerate(("clean", "scenario_noisy")):
        mode_grid = cast(
            pd.DataFrame,
            grid[cast(Any, grid["measurement_mode"]).eq(mode)],
        )
        performance = cast(pd.DataFrame, (
            cast(Any, mode_grid).groupby(["gamma", "lambda"])[
                "mean_matched_graph_distance"
            ]
            .mean()
            .unstack("lambda")
            .reindex(index=gamma_values, columns=lambda_values)
        ))
        image = axes[row, 0].imshow(performance.to_numpy(), aspect="auto", origin="lower")
        axes[row, 0].set_title(f"{mode}: mean calibration distance")
        fig.colorbar(image, ax=axes[row, 0], label="hops")

        mode_selected = cast(
            pd.DataFrame,
            selections[cast(Any, selections["measurement_mode"]).eq(mode)],
        )
        counts = cast(pd.DataFrame, (
            cast(Any, mode_selected).groupby(["gamma", "lambda"])
            .size()
            .unstack("lambda", fill_value=0)
            .reindex(index=gamma_values, columns=lambda_values, fill_value=0)
        ))
        count_image = axes[row, 1].imshow(
            counts.to_numpy(), aspect="auto", origin="lower", vmin=0
        )
        axes[row, 1].set_title(f"{mode}: selected configuration counts")
        fig.colorbar(count_image, ax=axes[row, 1], label="datasets")
        for axis in axes[row]:
            axis.set_xticks(range(len(lambda_values)))
            axis.set_xticklabels(
                ["0" if item == 0 else f"{item:.0e}" for item in lambda_values],
                rotation=45,
                ha="right",
            )
            axis.set_yticks(range(len(gamma_values)))
            axis.set_yticklabels([f"{value:.0e}" for value in gamma_values])
            axis.set_xlabel("lambda")
            axis.set_ylabel("gamma")
    fig.suptitle("Frozen Graph Positive Ridge parameter surfaces: candidate space")
    return save_figure(fig, output, "parameter_selection_surfaces")


def size_stratified_figure(output: Path) -> list[Path]:
    frame = pd.read_csv(ANALYSIS / "size_paired_effects.csv")
    frame = frame[
        frame["leak_view"].eq("two_leak")
        & frame["comparator"].eq("positive_ridge")
        & frame["metric"].isin(
            ["mean_matched_graph_distance", "top_5_complete_support"]
        )
    ].copy()
    fig, axes = plt.subplots(1, 2, figsize=(11, 4.8))
    for axis, metric, label in zip(
        axes,
        ("mean_matched_graph_distance", "top_5_complete_support"),
        ("matched-distance effect (hops)", "complete-support Top-5 effect"),
        strict=True,
    ):
        subset = cast(
            pd.DataFrame, frame[cast(Any, frame["metric"]).eq(metric)]
        )
        for raw_keys, group in subset.groupby(["space", "measurement_mode"]):
            space, mode = cast(tuple[str, str], raw_keys)
            ordered = cast(pd.DataFrame, cast(Any, group).sort_values("network_size"))
            axis.plot(
                ordered["network_size"],
                ordered["mean_effect"],
                marker="o",
                label=f"{space}, {mode}",
            )
        axis.axhline(0, color="black", linewidth=0.8)
        axis.set_xlabel("network size")
        axis.set_ylabel(label)
        axis.set_xticks(sorted(cast(Any, subset["network_size"]).unique()))
        axis.legend(fontsize=8)
    fig.suptitle("Primary effects stratified by network size")
    fig.tight_layout()
    return save_figure(fig, output, "size_stratified_effects")


def _load_representative_coefficients() -> tuple[np.ndarray, np.ndarray, list[int]]:
    package = np.load(
        REPLICATION
        / "two_leak"
        / "test"
        / "per_solve"
        / "seed_20260723__n60__s16.npz"
    )
    ids = [str(value) for value in package["case_ids"]]
    graph_id = REPRESENTATIVE_CASE
    positive_id = graph_id.replace("graph_positive_ridge", "positive_ridge")
    graph_index = ids.index(graph_id)
    positive_index = ids.index(positive_id)
    length = int(package["coefficient_lengths"][graph_index])
    truth = package["truth_coefficients"][graph_index, :length]
    return (
        package["production_coefficients"][graph_index, :length],
        package["production_coefficients"][positive_index, :length],
        [int(value) + 1 for value in np.flatnonzero(truth > 0)],
    )


def topology_overlay_figure(output: Path) -> list[Path]:
    network_path = SOURCE / "networks" / "seed_20260723" / "n60" / "network.json"
    network = json.loads(network_path.read_text(encoding="utf-8"))
    graph_x, positive_x, true_nodes = _load_representative_coefficients()
    nodes = {int(item["id"]): item for item in network["nodes"]}
    sensor_nodes = [node for node, item in nodes.items() if item["type"] == "Sensor"]
    coefficient_nodes = list(range(1, 60))
    fig, axes = plt.subplots(1, 2, figsize=(12, 5.4), sharex=True, sharey=True)
    maximum = max(float(np.max(graph_x)), float(np.max(positive_x)), np.finfo(float).eps)
    scatter: Any = None
    for axis, coefficients, title in zip(
        axes,
        (positive_x, graph_x),
        ("Positive Ridge", "Graph Positive Ridge"),
        strict=True,
    ):
        for edge in network["edges"]:
            left = nodes[int(edge["source"])]
            right = nodes[int(edge["target"])]
            axis.plot([left["x"], right["x"]], [left["y"], right["y"]], color="#cccccc", linewidth=0.8, zorder=1)
        x = np.asarray([nodes[node]["x"] for node in coefficient_nodes])
        y = np.asarray([nodes[node]["y"] for node in coefficient_nodes])
        scatter = axis.scatter(
            x,
            y,
            c=coefficients / maximum,
            s=20 + 260 * coefficients / maximum,
            cmap="viridis",
            vmin=0,
            vmax=1,
            edgecolor="black",
            linewidth=0.25,
            zorder=2,
        )
        axis.scatter(
            [nodes[node]["x"] for node in sensor_nodes],
            [nodes[node]["y"] for node in sensor_nodes],
            marker="s",
            facecolors="none",
            edgecolors="#d95f02",
            s=55,
            label="sensor",
            zorder=3,
        )
        axis.scatter(
            [nodes[node]["x"] for node in true_nodes],
            [nodes[node]["y"] for node in true_nodes],
            marker="*",
            color="#e41a1c",
            edgecolors="black",
            s=180,
            label="true leak",
            zorder=4,
        )
        axis.set_title(title)
        axis.set_aspect("equal")
        axis.set_axis_off()
        axis.legend(loc="best", fontsize=8)
    if scatter is None:
        raise RuntimeError("Representative topology figure has no panels")
    fig.colorbar(scatter, ax=axes, shrink=0.78, label="coefficient / panel maximum")
    fig.suptitle("Representative n60/s16 topology and corrected coefficient mass")
    return save_figure(fig, output, "representative_topology_overlay")


def failure_diagnostics_figure(output: Path) -> list[Path]:
    failures = pd.read_csv(ANALYSIS / "failed_test_solves.csv")
    metrics = [
        "kkt_stationarity_normalised",
        "kkt_projected_gradient_lipschitz_normalised",
        "comparison_objective_gap_problem_scaled",
    ]
    labels = ["stationarity", "projected gradient", "objective gap"]
    values = failures[metrics].to_numpy(dtype=float)
    fig, axis = plt.subplots(figsize=(8.5, 4.8))
    width = 0.34
    positions = np.arange(len(metrics))
    for row, method in enumerate(failures["method"]):
        axis.bar(positions + (row - 0.5) * width, values[row], width, label=str(method))
    axis.axhline(1e-8, color="#d95f02", linestyle="--", label="frozen KKT limit")
    axis.set_yscale("log")
    axis.set_xticks(positions, labels)
    axis.set_ylabel("normalised diagnostic")
    axis.set_title("Retained corrected-test numerical failures")
    axis.legend()
    fig.tight_layout()
    return save_figure(fig, output, "test_failure_diagnostics")


def completion_audit() -> pd.DataFrame:
    rows = [
        (
            "A",
            "repository and protocol freeze audit",
            "passed",
            "FREEZE_AUDIT.md; freeze_audit.json; freeze_input_manifest.csv",
        ),
        (
            "B",
            "formal optimisation contract for four methods",
            "passed",
            "frozen protocol; verified topology-prior solver source",
        ),
        (
            "C-D",
            "independent solver validation and Gate 1",
            "passed",
            "solver_validity_final_v4/: 79,450/79,450 cases",
        ),
        (
            "E-F",
            "frozen replication and calibration/test separation",
            "passed",
            "replication_final_v3/: selections precede test authorization",
        ),
        (
            "G",
            "seed-aware paired statistics and predefined thresholds",
            "passed",
            "paired_effect_summary.csv; FINAL_REPLICATION_MANIFEST.json",
        ),
        (
            "H",
            "localisation, support, reconstruction, mass, and burden metrics",
            "passed",
            "two_leak and one_leak corrected test result tables",
        ),
        (
            "I-J",
            "matched/unrestricted comparators and oversmoothing mechanism",
            "passed",
            "case_paired_effects.csv.gz; mechanism_cases.csv.gz",
        ),
        (
            "K",
            "separate sensitivity-matrix robustness study",
            "passed",
            "sensitivity_matrix_robustness_v2/; separate report",
        ),
        (
            "L",
            "invalidated-versus-corrected comparison",
            "passed",
            "invalidated_vs_corrected_audit/; audit report",
        ),
        (
            "M",
            "Decision Gate 2 methodological validity",
            "passed",
            "reports/GATE_DECISIONS.json",
        ),
        (
            "N-T",
            "Gate 3, claim rubric, reports, figures, and final language",
            "passed",
            "reports/; completion supplement; claim classifications",
        ),
        (
            "R",
            "research-critical tests, lint, and type checking",
            "passed",
            "205 tests before supplement; final verification recorded",
        ),
        (
            "U",
            "evidence vocabulary and workstream terminology",
            "passed",
            "canonical documentation and reports",
        ),
        (
            "repository",
            "feature-branch publication",
            "pending_external_authorization",
            "kevin-test local commits; external upload not authorized",
        ),
    ]
    return pd.DataFrame(rows, columns=["protocol_section", "requirement", "status", "evidence"])


def final_report() -> str:
    gate = json.loads((WORKSTREAM / "reports" / "GATE_DECISIONS.json").read_text())
    audit = json.loads((AUDIT / "audit_summary.json").read_text())
    sensitivity = json.loads(
        (WORKSTREAM / "sensitivity_matrix_robustness_v2" / "sensitivity_robustness_summary.json").read_text()
    )
    mechanism = pd.read_csv(ANALYSIS / "mechanism_summary.csv")
    primary_mechanism = mechanism[mechanism["leak_view"].eq("two_leak")]
    oversmoothing_events = int(
        cast(Any, primary_mechanism["oversmoothing_events"].sum())
    )
    oversmoothing_opportunities = int(
        cast(Any, primary_mechanism["valid_pairs"].sum())
    )
    return f"""# Final numerically verified topology-prior workstream report

## 1. Executive Summary

Gate 1 passed all 79,450 validation cases and Gate 2 passed the frozen
methodological contract. Gate 3 failed. The corrected replication therefore
has outcome **No Defensible Graph-Prior Benefit**. The exact required language
is given in section 22.

## 2. Research Questions

The primary question is whether correcting only the inverse solvers changes
the frozen two-leak conclusion. Confirmatory questions concern reproducible,
practically meaningful improvement over matched Positive Ridge and honest
comparison with NNLS and unrestricted Ridge. The mechanistic question is
whether any apparent improvement is genuine localisation or coefficient mass
spreading over graph neighbourhoods.

## 3. Workstream Scope

This is a research workstream, not a new sequential phase and not a new
algorithm. It covers 40 retained sensor configurations, 12 successful
networks, five seeds, candidate and all-node spaces, clean and frozen noisy
measurements, primary two-leak cases, and derived one-leak diagnostics. The 13
upstream failed networks remain accounted for.

## 4. Frozen Protocol

The protocol is `docs/NUMERICALLY_VERIFIED_TOPOLOGY_PRIOR_REPLICATION_PROTOCOL.md`
with executed SHA-256 `7130ade900957bd4aef68eefe6020907c7a33e12d0fe2a93ae2329413e9ee92c`.
The Phase 4 parent is `c9320bd6a15d17dca6d21f505f8db74ae90aa6a6` and the
invalidated implementation is `27ce09c028bbace14d2264b4b4467f042617e5ea`.

## 5. Protocol Deviations

Declared deviations are limited to replacing bounded TRF with dedicated NNLS,
retaining full coefficients/diagnostics, reconstructing absent invalidated
machine outputs separately, recording actual committed Phase 3 hashes beside
legacy expectations, and using the maintained CPython 3.12 validation lock.
Pre-test rank-cutoff amendments are versioned. No test-informed amendment was
made. Post-run typing changes are recorded as runtime-equivalent and did not
rerun outputs.

## 6. Formal Optimisation Problems

NNLS solves `min_{{x>=0}} ||Ax-y||_2^2`. Positive Ridge adds
`lambda||x||_2^2`. Graph Positive Ridge additionally adds
`gamma x^T L x`. Unrestricted Ridge removes the non-negativity constraint.
All implementations use the common sensitivity scaling and augmented systems
specified in the frozen protocol; NNLS is not described as sparse.

## 7. Solver Validity

Production bounded solves use SciPy NNLS and independent bounded references use
BVLS. Unrestricted production/reference solves use common-scaled pivoted
QR/SVD. Gate 1 passed 79,450/79,450 cases; maximum clean exact-fit residual was
`4.027e-14`, maximum production bounded KKT was `2.696e-16`, and maximum
problem-scaled objective gap was `8.563e-09`.

## 8. Numerical Acceptance Contract

Acceptance combines backend status, finiteness, non-negativity, objective
reconstruction, scale-normalised KKT or stationarity, projected-gradient
diagnostics, independent objective agreement, and exact-fit residual where
applicable. Backend success alone never passes. The frozen normalised KKT limit
is `1e-8`.

## 9. Frozen Replication

The exact retained inputs, networks, roles, seeds, spaces, measurements,
one-/two-leak views, grids, selection rules, and metric definitions were used.
The primary test has 7,680 rows and the derived test has 15,360 rows. No failed
network or unfavourable seed was replaced or removed.

## 10. Calibration and Model Selection

Primary calibration passed 230,880/230,880 solves; derived calibration passed
461,760/461,760. Each view froze 640 selections and its selection hash before
test authorization. Test data were not used for grid, solver, tie-break, or
threshold selection. Parameter surfaces are in
`figures/parameter_selection_surfaces.*`; the selected parameters, boundary
flags, and dataset-level transfer are in
`figures/calibration_test_transfer_complete.*`.

## 11. Experimental Validity

Frozen inputs and role separation are complete, all deviations and failures are
declared, per-case vectors and diagnostics are retained, and 336 reproduction
hash checks pass. Two primary test rows fail the numerical contract and remain
in denominators/exclusions; the test was not rerun.

## 12. Statistical Evidence

Five seeds are independent generalisation clusters. Comparisons are paired
within scenario and seed. Equal-seed effects and deterministic 5,000-replicate
seed-cluster percentile intervals are descriptive because five clusters are
small. Size, dataset, seed, common-support, and pooled summaries are retained;
dependent case rows are not represented as independent replications.

## 13. Primary Two-Leak Results

Protocol distance benefits (Positive Ridge minus Graph Positive Ridge) were
-2.240 hops (all-node clean), -0.428 (all-node noisy), -0.639 (candidate clean),
and +0.203
(candidate noisy). The sole positive mean is below the frozen +0.25-hop
threshold, has only three of five seeds positive, and its descriptive interval
includes zero. Candidate noisy Top-5 improves by 0.072, but the joint distance,
seed, clean/noisy, burden, and spreading contract fails.

## 14. Derived One-Leak Results

The one-leak view is derived from two-leak cases and remains secondary. Some
noisy Top-5 effects are positive, but distance improvements are small or
inconsistent and inspection burden often rises. These diagnostics cannot
support a headline claim.

## 15. Support Spreading and Oversmoothing

The strict oversmoothing event occurred {oversmoothing_events}/
{oversmoothing_opportunities} primary matched pairs, while companion
spread-and-worsening cases were more frequent. Clean graph regularisation often
increased effective support while worsening distance. Neighbourhood diffusion
is not treated as exact leak identification. See
`figures/support_spreading_oversmoothing_complete.*` and
`figures/representative_topology_overlay.*`.

## 16. Invalidated-Versus-Corrected Comparison

The invalidated replay had {audit['invalidated_numerically_invalid_solves']:,}
numerically invalid solves despite backend success. It produced
{audit['material_coefficient_changes']:,} material coefficient changes,
{audit['top1_ranking_changes']:,} Top-1 changes, and
{audit['selection_configuration_changes']:,} selection changes relative to the
corrected workstream. Invalidated outputs remain diagnostic artefacts only.

## 17. Sensitivity-Matrix Robustness

The separate study retained {sensitivity['matrix_packages']} alternative
matrices across five finite-difference steps and three demand multipliers. It
records {sensitivity['failed_generation_attempts']} failed generations,
median local-linearity mismatch
{100 * sensitivity['median_local_linearity_relative_mismatch']:.2f}%, and
maximum mismatch {100 * sensitivity['maximum_local_linearity_relative_mismatch']:.2f}%.
Effects vary by step, size, and operating condition but do not reverse the
negative primary decision.

## 18. Result Interpretation

The correction invalidates the earlier bounded-solver evidence but does not
establish graph-prior efficacy. A few isolated secondary gains coexist with
distance losses, burden increases, seed inconsistency, test numerical failures,
and sensitivity-dependent directions. This is evidence against the defined
claim, not evidence that every possible topology prior must fail.

## 19. Claim Classification

The Phase 4 numerical invalidation and Gate 1 correction are fully supported
within the tested synthetic scope. A broad or conditional efficacy benefit is
unsupported. The noisy candidate Top-5 effect is preliminary. Field transfer,
Jacobian convergence, and operational benefit are unsupported. Each claim's
evidence, validity, scope, limitation, and minimal improvement appear in
`../reports/CLAIM_CLASSIFICATIONS.csv`.

## 20. Limitations

| Issue | Why it matters | Severity | Affected conclusions | Minimal improvement required |
|---|---|---|---|---|
| Five synthetic seeds | Limits generalisation | high | consistency | more independent network families |
| Two test KKT failures | Breaks full test validity | high | baseline comparison | every held-out row passes |
| Derived one-leak view | Not an independent test | moderate | single leaks | independent one-leak data |
| No field leaks | Limits operational transfer | high | deployment | blinded field-like evidence |
| Jacobian non-convergence | Matrix choice changes effects | high | robustness | converged independent Jacobians |
| n100/n150 failures | Removes large sizes | moderate | scaling | unbiased successful large networks |

## 21. Decision Gates

Gate 1: **PASS** (79,450/79,450). Gate 2: **PASS** (complete frozen
methodological record). Gate 3: **FAIL** because complete test numerical
validity, practical distance magnitude, four-of-five-seed consistency,
clean/noisy joint benefit, operational burden, and sensitivity robustness are
not jointly satisfied.

## 22. Final Workstream Decision

**{gate['outcome']}.**

> {gate['final_language']}

## 23. Recommended Subsequent Research Direction

Open a distinct future workstream only after this record is frozen. Priorities
are: validate a solver contract that passes every held-out scale without
test-informed changes; establish finite-difference convergence across operating
conditions; expand independent network families and successful large-network
coverage; and use independently generated single-leak and blinded field-like
data. Do not reinterpret this negative result as method development evidence.

## 24. Reproduction Instructions

Use the locked CPython 3.12 environment documented in `environment.json` and
`docs/REPRODUCTION.md`. Verify Gate 1, then prepare/calibrate/freeze selections,
authorize test access, run each frozen test once, analyse, and build reports.
The command sequence and the expected non-zero primary-test exit caused by the
two retained invalid solves are documented there. Verify with `pytest`, the
workstream Ruff/Pyright commands, the reproduction audit, and Git LFS fsck.

## 25. Artifact Manifest

`FINAL_REPLICATION_MANIFEST.json` is the frozen top-level manifest;
`RESULT_INDEX.json` is the authoritative result index;
`completion_supplement_v3/SUPPLEMENT_MANIFEST.json` hashes this report, the
completion audit, and all required main and supplementary figures. Historical
and superseded
attempts remain versioned and clearly labelled. External publication of the
feature branch remains pending explicit user authorization and does not alter
the scientific decision.
"""


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args()
    output = args.output_dir.resolve()
    refuse_nonempty(output)
    figures = output / "figures"
    figures.mkdir(parents=True)

    artifacts: list[Path] = []
    artifacts += solver_validity_figure(figures)
    artifacts += seed_level_paired_effect_figure(figures)
    artifacts += calibration_transfer_figure(figures)
    artifacts += support_spread_figure(figures)
    artifacts += corrected_primary_performance_figure(figures)
    artifacts += invalidated_coefficient_figure(figures)
    artifacts += parameter_selection_figure(figures)
    artifacts += size_stratified_figure(figures)
    artifacts += topology_overlay_figure(figures)
    artifacts += failure_diagnostics_figure(figures)

    audit = completion_audit()
    audit_path = output / "COMPLETION_AUDIT.csv"
    audit.to_csv(audit_path, index=False, lineterminator="\n")
    artifacts.append(audit_path)
    audit_summary_path = output / "COMPLETION_AUDIT.json"
    audit_summary = {
        "protocol_id": PROTOCOL_ID,
        "scientific_contract_status": "passed",
        "publication_status": "pending_external_authorization",
        "requirements": len(audit),
        "passed_requirements": int(
            cast(Any, audit["status"].eq("passed").sum())
        ),
        "pending_requirements": int(
            cast(
                Any,
                audit["status"].eq("pending_external_authorization").sum(),
            )
        ),
        "frozen_experiment_outputs_modified": False,
        "corrected_test_rerun": False,
    }
    audit_summary_path.write_bytes(
        (json.dumps(audit_summary, indent=2, sort_keys=True) + "\n").encode()
    )
    artifacts.append(audit_summary_path)

    report_path = output / "FINAL_WORKSTREAM_REPORT.md"
    report_path.write_bytes(final_report().encode("utf-8"))
    artifacts.append(report_path)

    manifest = {
        "protocol_id": PROTOCOL_ID,
        "status": "complete_scientific_contract_publication_pending",
        "source_sha256": sha256(Path(__file__)),
        "frozen_experiment_outputs_modified": False,
        "corrected_test_rerun": False,
        "artifacts": {
            path.relative_to(output).as_posix(): {
                "bytes": path.stat().st_size,
                "sha256": sha256(path),
            }
            for path in sorted(artifacts)
        },
    }
    manifest_path = output / "SUPPLEMENT_MANIFEST.json"
    manifest_path.write_bytes(
        (json.dumps(manifest, indent=2, sort_keys=True) + "\n").encode()
    )
    print(json.dumps({"status": manifest["status"], "artifacts": len(artifacts)}))


if __name__ == "__main__":
    main()
