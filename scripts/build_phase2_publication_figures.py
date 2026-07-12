#!/usr/bin/env python3
"""Build publication- and presentation-ready Phase 2 numerical-stability figures."""

from __future__ import annotations

import argparse
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import matplotlib as mpl
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.colors import BoundaryNorm, ListedColormap
from matplotlib.patches import Patch

ROOT = Path(__file__).resolve().parents[1]
EVIDENCE = ROOT / "results/next_phase/hydraulic_numerical_stability_v1"
DEFAULT_OUTPUT = ROOT / "results/next_phase/phase2_publication_figures"
SIZES = (45, 60, 75, 90, 100, 125, 150)
CASE_LABELS = (
    "Baseline",
    "Single q00",
    "Single q25",
    "Single q50",
    "Single q75",
    "Single q100",
    "Pair q00–q100",
    "Pair q25–q75",
    "Pair q00–q50",
    "Pair q50–q100",
    "Pair q25–q100",
)

BLUE = "#0072B2"
SKY = "#56B4E9"
GREEN = "#009E73"
ORANGE = "#E69F00"
VERMILLION = "#D55E00"
PURPLE = "#CC79A7"
CHARCOAL = "#2F3437"
MID_GREY = "#7A7F83"
LIGHT_GREY = "#D9DDE1"
PALE_GREY = "#F3F4F5"

METHOD_ORDER = (
    "Frozen zero start",
    "Flow-derived start",
    "MINPACK scaling",
    "TRF least squares",
)
METHOD_COLORS = {
    "Frozen zero start": CHARCOAL,
    "Flow-derived start": GREEN,
    "MINPACK scaling": ORANGE,
    "TRF least squares": PURPLE,
}
INTERVENTION_LABELS = {
    "flow_derived_initial_heads": "Flow-derived start",
    "minpack_diag_scaling": "MINPACK scaling",
    "least_squares_trf_jac": "TRF least squares",
}


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def configure_style() -> None:
    mpl.rcParams.update(
        {
            "font.family": "DejaVu Sans",
            "font.size": 9,
            "axes.titlesize": 10,
            "axes.labelsize": 9,
            "xtick.labelsize": 8,
            "ytick.labelsize": 8,
            "legend.fontsize": 8,
            "figure.titlesize": 12,
            "axes.spines.top": False,
            "axes.spines.right": False,
            "axes.edgecolor": CHARCOAL,
            "axes.labelcolor": CHARCOAL,
            "xtick.color": CHARCOAL,
            "ytick.color": CHARCOAL,
            "text.color": CHARCOAL,
            "grid.color": LIGHT_GREY,
            "grid.linewidth": 0.6,
            "grid.alpha": 0.65,
            "lines.linewidth": 1.6,
            "savefig.bbox": "tight",
            "savefig.facecolor": "white",
            "pdf.fonttype": 42,
            "ps.fonttype": 42,
            "svg.fonttype": "none",
            "svg.hashsalt": "phase2-publication-figures-v1",
        }
    )


def finish_axis(axis: plt.Axes, *, grid: bool = True) -> None:
    if grid:
        axis.grid(True, zorder=0)
    axis.set_axisbelow(True)


def panel_label(axis: plt.Axes, label: str) -> None:
    axis.text(-0.12, 1.06, label, transform=axis.transAxes, fontsize=11, fontweight="bold", va="bottom")


def save_figure(figure: plt.Figure, output: Path, stem: str) -> list[str]:
    paths: list[str] = []
    for suffix in ("png", "pdf", "svg"):
        path = output / f"{stem}.{suffix}"
        kwargs: dict[str, Any] = {"bbox_inches": "tight", "facecolor": "white"}
        if suffix == "png":
            kwargs["dpi"] = 450
            kwargs["metadata"] = {"Software": "P4P Phase 2 publication figure builder"}
        elif suffix == "pdf":
            fixed_date = datetime(2026, 7, 12, tzinfo=timezone.utc)
            kwargs["metadata"] = {
                "Title": stem,
                "Author": "P4P research project",
                "Creator": "P4P Phase 2 publication figure builder",
                "CreationDate": fixed_date,
                "ModDate": fixed_date,
            }
        else:
            kwargs["metadata"] = {
                "Title": stem,
                "Creator": "P4P Phase 2 publication figure builder",
                "Date": "2026-07-12",
            }
        figure.savefig(path, **kwargs)
        paths.append(path.relative_to(output).as_posix())
    plt.close(figure)
    return paths


def load_data() -> dict[str, Any]:
    files = {
        "networks": "network_manifest.csv",
        "cases": "case_manifest.csv",
        "attempts": "attempt_diagnostics.csv",
        "history": "function_evaluation_history.csv",
        "convergence": "convergence_by_size.csv",
        "intervention_attempts": "intervention_attempts.csv",
        "interventions": "intervention_comparison.csv",
        "epanet_original": "epanet_diagnostic_comparison.csv",
        "epanet_full": "epanet_full_size_diagnostic_comparison.csv",
    }
    data = {key: pd.read_csv(EVIDENCE / name, keep_default_na=False) for key, name in files.items()}
    data["source_files"] = list(files.values()) + [
        "epanet_full_size_supplement_protocol.yaml",
        "epanet_full_size_summary.json",
    ]
    if len(data["cases"]) != 77 or len(data["attempts"]) != 77:
        raise ValueError("Phase 2 baseline must contain exactly 77 retained cases and attempts")
    if len(data["intervention_attempts"]) != 231:
        raise ValueError("Phase 2 intervention table must contain exactly 231 attempts")
    if len(data["epanet_original"]) != 33 or len(data["epanet_full"]) != 77:
        raise ValueError("Expected the preserved 33-case EPANET table and the 77-case supplement")
    if tuple(sorted(data["attempts"]["network_size"].astype(int).unique())) != SIZES:
        raise ValueError("Controlled size sequence does not match the frozen seven-size contract")
    return data


def figure_scaling_breakpoint(data: dict[str, Any], output: Path) -> list[str]:
    convergence = data["convergence"].copy().sort_values("network_size")
    attempts = data["attempts"].copy()
    attempts["primary_converged"] = attempts["primary_converged"].astype(bool)
    x = np.arange(len(SIZES))

    figure = plt.figure(figsize=(12.2, 7.2), constrained_layout=True)
    grid = figure.add_gridspec(2, 2, height_ratios=(1.0, 1.08), width_ratios=(1.08, 1.0))
    ax_rate = figure.add_subplot(grid[0, 0])
    ax_cost = figure.add_subplot(grid[0, 1])
    ax_map = figure.add_subplot(grid[1, :])

    rates = convergence["convergence_rate"].to_numpy(dtype=float)
    ax_rate.plot(x, rates * 100, marker="o", markersize=7, color=BLUE, zorder=3)
    ax_rate.fill_between(x, rates * 100, 0, color=SKY, alpha=0.16)
    ax_rate.axvspan(2.5, 6.5, color=VERMILLION, alpha=0.055, linewidth=0)
    ax_rate.axvline(3, color=VERMILLION, linestyle="--", linewidth=1.1)
    for index, row in enumerate(convergence.itertuples(index=False)):
        ax_rate.text(index, row.convergence_rate * 100 + 4, f"{row.converged}/{row.attempted}", ha="center", fontsize=8)
    ax_rate.set(xticks=x, xticklabels=SIZES, ylim=(0, 110), xlabel="Network size (nodes)", ylabel="Primary convergence (%)")
    ax_rate.set_title("Convergence by network size")
    finish_axis(ax_rate)
    panel_label(ax_rate, "A")

    jitter = (attempts["case_order"].astype(float).to_numpy() - 5.0) * 0.025
    size_to_x = {size: index for index, size in enumerate(SIZES)}
    for converged, marker, color, label in (
        (True, "o", GREEN, "Converged"),
        (False, "X", VERMILLION, "Failed"),
    ):
        part = attempts[attempts["primary_converged"].eq(converged)]
        positions = np.array([size_to_x[int(size)] for size in part["network_size"]]) + jitter[part.index]
        ax_cost.scatter(
            positions,
            part["nfev"].astype(float),
            s=34 if converged else 48,
            marker=marker,
            color=color,
            edgecolor="white" if converged else color,
            linewidth=0.45,
            alpha=0.88,
            label=label,
            zorder=3,
        )
    medians = attempts.groupby("network_size")["nfev"].median().reindex(SIZES)
    ax_cost.plot(x, medians, color=CHARCOAL, marker="_", markersize=12, linestyle="--", linewidth=1.0, label="All-case median")
    ax_cost.set(xticks=x, xticklabels=SIZES, xlabel="Network size (nodes)", ylabel="Function evaluations", yscale="log")
    ax_cost.set_title("Function-evaluation count")
    ax_cost.legend(frameon=False, ncol=3, loc="upper left")
    finish_axis(ax_cost)
    panel_label(ax_cost, "B")

    outcome = np.full((len(CASE_LABELS), len(SIZES)), np.nan)
    for row in attempts.itertuples(index=False):
        outcome[int(row.case_order), SIZES.index(int(row.network_size))] = int(bool(row.primary_converged))
    cmap = ListedColormap([VERMILLION, GREEN])
    ax_map.imshow(outcome, aspect="auto", cmap=cmap, norm=BoundaryNorm([-0.5, 0.5, 1.5], cmap.N))
    ax_map.set(xticks=x, xticklabels=[f"n{size}" for size in SIZES], yticks=np.arange(len(CASE_LABELS)), yticklabels=CASE_LABELS)
    ax_map.set_xlabel("Network size (11 cases per size)")
    ax_map.set_title("Case-level convergence")
    ax_map.set_xticks(np.arange(-0.5, len(SIZES), 1), minor=True)
    ax_map.set_yticks(np.arange(-0.5, len(CASE_LABELS), 1), minor=True)
    ax_map.grid(which="minor", color="white", linewidth=1.2)
    ax_map.tick_params(which="minor", bottom=False, left=False)
    ax_map.legend(
        handles=[Patch(facecolor=GREEN, label="Converged"), Patch(facecolor=VERMILLION, label="Failed")],
        frameon=False,
        ncol=2,
        loc="upper center",
        bbox_to_anchor=(0.5, -0.16),
    )
    panel_label(ax_map, "C")
    return save_figure(figure, output, "fig01_scaling_breakpoint")


def figure_failure_mechanism(data: dict[str, Any], output: Path) -> list[str]:
    attempts = data["attempts"].copy()
    networks = data["networks"].copy()
    networks = networks[networks["record_type"].eq("generated_network")].copy()
    if len(networks) != len(SIZES):
        raise ValueError("Expected one generated-network manifest row for each controlled size")
    for column in ("network_size", "bridge_count", "maximum_source_distance_hops"):
        networks[column] = pd.to_numeric(networks[column])
    networks = networks.sort_values("network_size")
    history = data["history"].copy()

    figure = plt.figure(figsize=(12.2, 7.0), constrained_layout=True)
    grid = figure.add_gridspec(2, 2)
    ax_state = figure.add_subplot(grid[0, 0])
    ax_cond = figure.add_subplot(grid[0, 1])
    ax_history = figure.add_subplot(grid[1, 0])
    ax_topology = figure.add_subplot(grid[1, 1])

    for converged, marker, color, label in (
        (True, "o", GREEN, "Converged"),
        (False, "X", VERMILLION, "Failed"),
    ):
        part = attempts[attempts["primary_converged"].astype(bool).eq(converged)]
        ax_state.scatter(
            part["head_abs_max"].astype(float).clip(lower=1e-8),
            part["final_raw_continuity_linf"].astype(float).clip(lower=1e-15),
            s=34 if converged else 52,
            marker=marker,
            color=color,
            edgecolor="white" if converged else color,
            linewidth=0.45,
            alpha=0.86,
            label=label,
            zorder=3,
        )
    ax_state.axvline(1e-3, color=VERMILLION, linestyle="--", linewidth=1.0)
    ax_state.axhline(1e-6, color=CHARCOAL, linestyle=":", linewidth=1.0)
    ax_state.set(
        xscale="log",
        yscale="log",
        xlabel="Final maximum |head| (m)",
        ylabel="Final continuity residual, $L_\\infty$ (m³/s)",
    )
    ax_state.set_title("Final state and continuity residual")
    ax_state.legend(frameon=False)
    finish_axis(ax_state)
    panel_label(ax_state, "A")

    size_to_x = {size: index for index, size in enumerate(SIZES)}
    for converged, marker, color in ((True, "o", GREEN), (False, "X", VERMILLION)):
        part = attempts[attempts["primary_converged"].astype(bool).eq(converged)]
        jitter = (part["case_order"].astype(float).to_numpy() - 5.0) * 0.025
        positions = np.array([size_to_x[int(size)] for size in part["network_size"]]) + jitter
        ax_cond.scatter(
            positions,
            part["r_factor_condition_number"].astype(float),
            s=32 if converged else 48,
            marker=marker,
            color=color,
            alpha=0.82,
            zorder=3,
        )
    ax_cond.set(
        xticks=np.arange(len(SIZES)),
        xticklabels=SIZES,
        yscale="log",
        xlabel="Network size (nodes)",
        ylabel="Approx. MINPACK R condition number",
    )
    ax_cond.set_title("Approximate R-factor conditioning")
    finish_axis(ax_cond)
    panel_label(ax_cond, "B")

    chosen = ((75, "single_q50", GREEN, "n75 — converged"), (150, "single_q50", VERMILLION, "n150 — stagnated"))
    for size, case_id, color, label in chosen:
        attempt_id = f"n{size}:{case_id}"
        part = history[history["attempt_id"].eq(attempt_id)].sort_values("evaluation_index")
        ax_history.plot(
            part["evaluation_index"].astype(int),
            part["raw_continuity_linf"].astype(float).clip(lower=1e-15),
            color=color,
            label=label,
        )
    ax_history.axhline(1e-6, color=CHARCOAL, linestyle=":", linewidth=1.0, label="Primary continuity tolerance")
    ax_history.set(yscale="log", xlabel="Function evaluation", ylabel="Continuity residual, $L_\\infty$ (m³/s)")
    ax_history.set_title("Matched q50 residual histories")
    ax_history.legend(frameon=False)
    finish_axis(ax_history)
    panel_label(ax_history, "C")

    x = np.arange(len(networks))
    ax_topology.plot(x, networks["bridge_count"].astype(float), color=BLUE, marker="o", label="Bridge count")
    ax_topology.plot(x, networks["maximum_source_distance_hops"].astype(float), color=ORANGE, marker="s", label="Maximum source distance")
    ax_topology.set(
        xticks=x,
        xticklabels=[int(value) for value in networks["network_size"]],
        xlabel="Network size (nodes)",
        ylabel="Topology diagnostic",
    )
    ax_topology.set_title("Topology diagnostics")
    ax_topology.legend(frameon=False)
    finish_axis(ax_topology)
    panel_label(ax_topology, "D")
    return save_figure(figure, output, "fig02_failure_mechanism")


def method_attempt_table(data: dict[str, Any]) -> pd.DataFrame:
    baseline = data["attempts"][["attempt_id", "network_size", "case_order", "primary_converged", "elapsed_seconds"]].copy()
    baseline["method"] = "Frozen zero start"
    intervention = data["intervention_attempts"][[
        "attempt_id", "network_size", "case_order", "intervention_id", "primary_converged", "elapsed_seconds"
    ]].copy()
    intervention["method"] = intervention["intervention_id"].map(INTERVENTION_LABELS)
    return pd.concat([baseline, intervention.drop(columns="intervention_id")], ignore_index=True)


def figure_intervention_comparison(data: dict[str, Any], output: Path) -> list[str]:
    methods = method_attempt_table(data)
    comparison = data["interventions"].copy()
    figure = plt.figure(figsize=(12.2, 7.0), constrained_layout=True)
    grid = figure.add_gridspec(2, 2, width_ratios=(1.25, 1.0))
    ax_rate = figure.add_subplot(grid[0, 0])
    ax_pair = figure.add_subplot(grid[1, 0])
    ax_changes = figure.add_subplot(grid[0, 1])
    ax_runtime = figure.add_subplot(grid[1, 1])
    x = np.arange(len(SIZES))

    for method in METHOD_ORDER:
        part = methods[methods["method"].eq(method)]
        rates = part.groupby("network_size")["primary_converged"].mean().reindex(SIZES)
        ax_rate.plot(x, rates * 100, marker="o", color=METHOD_COLORS[method], label=method)
    ax_rate.set(xticks=x, xticklabels=SIZES, ylim=(-4, 105), xlabel="Network size (nodes)", ylabel="Primary convergence (%)")
    ax_rate.set_title("Convergence by method and size")
    ax_rate.legend(frameon=False, ncol=2)
    finish_axis(ax_rate)
    panel_label(ax_rate, "A")

    pair = methods.pivot_table(index=["network_size", "case_order"], columns="method", values="primary_converged", aggfunc="first")
    pair = pair.reindex(columns=METHOD_ORDER).sort_index()
    values = pair.to_numpy(dtype=int).T
    cmap = ListedColormap([VERMILLION, GREEN])
    ax_pair.imshow(values, aspect="auto", cmap=cmap, norm=BoundaryNorm([-0.5, 0.5, 1.5], cmap.N))
    boundaries = np.arange(0, 78, 11) - 0.5
    for boundary in boundaries[1:]:
        ax_pair.axvline(boundary, color="white", linewidth=1.4)
    centers = np.arange(7) * 11 + 5
    ax_pair.set(xticks=centers, xticklabels=[f"n{size}" for size in SIZES], yticks=np.arange(4), yticklabels=METHOD_ORDER)
    ax_pair.set_xlabel("Matched cases (11 per size)")
    ax_pair.set_title("Paired case outcomes")
    panel_label(ax_pair, "B")

    overall = comparison[comparison["network_size"].astype(str).eq("all")].set_index("intervention_id")
    labels = [INTERVENTION_LABELS[key] for key in INTERVENTION_LABELS]
    recovered = [float(overall.loc[key, "failed_cases_recovered"]) for key in INTERVENTION_LABELS]
    lost = [-float(overall.loc[key, "baseline_successes_lost"]) for key in INTERVENTION_LABELS]
    y = np.arange(len(labels))
    ax_changes.barh(y, recovered, color=GREEN, label="Baseline failures recovered")
    ax_changes.barh(y, lost, color=VERMILLION, label="Baseline successes lost")
    ax_changes.axvline(0, color=CHARCOAL, linewidth=0.8)
    for index, (gain, loss) in enumerate(zip(recovered, lost, strict=True)):
        ax_changes.text(gain + 0.5, index, f"+{int(gain)}", va="center", color=GREEN, fontweight="bold")
        if loss:
            ax_changes.text(loss - 0.5, index, f"{int(loss)}", va="center", ha="right", color=VERMILLION, fontweight="bold")
    ax_changes.set(yticks=y, yticklabels=labels, xlabel="Paired case count", xlim=(-63, 22))
    ax_changes.set_title("Recovered and lost cases")
    ax_changes.legend(frameon=False, loc="lower left")
    finish_axis(ax_changes)
    panel_label(ax_changes, "C")

    runtimes = methods.groupby("method")["elapsed_seconds"].sum().reindex(METHOD_ORDER)
    bars = ax_runtime.bar(np.arange(4), runtimes, color=[METHOD_COLORS[name] for name in METHOD_ORDER])
    ax_runtime.set(
        xticks=np.arange(4),
        xticklabels=["Frozen\nzero start", "Flow-derived\nstart", "MINPACK\nscaling", "TRF least\nsquares"],
        yscale="log",
        ylabel="Total runtime for 77 cases (s)",
    )
    ax_runtime.set_title("Total runtime")
    for bar, value in zip(bars, runtimes, strict=True):
        label = f"{value:.2f} s" if value < 10 else f"{value:.0f} s"
        ax_runtime.text(bar.get_x() + bar.get_width() / 2, value * 1.15, label, ha="center", fontsize=8)
    finish_axis(ax_runtime)
    panel_label(ax_runtime, "D")
    return save_figure(figure, output, "fig03_intervention_comparison")


def figure_external_engine_diagnosis(data: dict[str, Any], output: Path) -> list[str]:
    full = data["epanet_full"].copy()
    original_sizes = {75, 100, 150}
    figure = plt.figure(figsize=(12.2, 6.9), constrained_layout=True)
    grid = figure.add_gridspec(2, 2, height_ratios=(1.0, 1.0))
    ax_class = figure.add_subplot(grid[0, 0])
    ax_rate = figure.add_subplot(grid[0, 1])
    ax_agreement = figure.add_subplot(grid[1, 0])
    ax_coverage = figure.add_subplot(grid[1, 1])
    x = np.arange(len(SIZES))

    classifications = full.groupby(["network_size", "classification"]).size().unstack(fill_value=0).reindex(SIZES)
    both = classifications.get("both_converged", pd.Series(0, index=SIZES)).to_numpy()
    local_failure = classifications.get("local_numerical_failure_epanet_converged", pd.Series(0, index=SIZES)).to_numpy()
    ax_class.bar(x, both, color=GREEN, label="Both converged")
    ax_class.bar(x, local_failure, bottom=both, color=VERMILLION, label="Local failed; EPANET converged")
    for index, count in enumerate(local_failure):
        if count:
            ax_class.text(index, both[index] + count / 2, str(int(count)), ha="center", va="center", color="white", fontweight="bold")
    ax_class.set(xticks=x, xticklabels=SIZES, ylim=(0, 12), xlabel="Network size (nodes)", ylabel="Cases (11 per size)")
    ax_class.set_title("Local–EPANET classifications")
    ax_class.legend(frameon=False)
    finish_axis(ax_class)
    panel_label(ax_class, "A")

    local_rate = full.groupby("network_size")["local_primary_converged"].mean().reindex(SIZES) * 100
    epanet_rate = full.groupby("network_size")["epanet_primary_converged"].mean().reindex(SIZES) * 100
    ax_rate.plot(x, epanet_rate, color=BLUE, marker="s", label="EPANET 2.2")
    ax_rate.plot(x, local_rate, color=VERMILLION, marker="o", label="Local zero start")
    ax_rate.fill_between(x, local_rate, epanet_rate, color=SKY, alpha=0.17)
    ax_rate.set(xticks=x, xticklabels=SIZES, ylim=(-4, 105), xlabel="Network size (nodes)", ylabel="Convergence (%)")
    ax_rate.set_title("Convergence by engine")
    ax_rate.legend(frameon=False)
    finish_axis(ax_rate)
    panel_label(ax_rate, "B")

    mutual = full[full["classification"].eq("both_converged")]
    head = mutual.groupby("network_size")["head_normalised_mae"].median().reindex(SIZES) * 100
    flow = mutual.groupby("network_size")["flow_normalised_l1_error"].median().reindex(SIZES) * 100
    ax_agreement.plot(x, head, color=BLUE, marker="o", label="Head normalised MAE")
    ax_agreement.plot(x, flow, color=ORANGE, marker="s", label="Flow normalised L1 error")
    ax_agreement.set(xticks=x, xticklabels=SIZES, xlabel="Network size (nodes)", ylabel="Median transformed discrepancy (%)")
    ax_agreement.set_title("Mutually converged agreement")
    ax_agreement.legend(frameon=False)
    finish_axis(ax_agreement)
    panel_label(ax_agreement, "C")

    coverage = np.array([[int(size in original_sizes) for size in SIZES], [1] * len(SIZES)])
    cmap = ListedColormap([PALE_GREY, BLUE])
    ax_coverage.imshow(coverage, aspect="auto", cmap=cmap, norm=BoundaryNorm([-0.5, 0.5, 1.5], cmap.N))
    ax_coverage.set(
        xticks=x,
        xticklabels=[f"n{size}" for size in SIZES],
        yticks=(0, 1),
        yticklabels=("Original Phase 2E\n33 cases", "Preregistered supplement\n77 cases"),
    )
    for row in range(2):
        for column, value in enumerate(coverage[row]):
            ax_coverage.text(
                column,
                row,
                "11" if value else "—",
                ha="center",
                va="center",
                color="white" if value else MID_GREY,
                fontweight="bold",
            )
    ax_coverage.set_title("Independent-engine case coverage")
    ax_coverage.set_xlabel("Network size")
    ax_coverage.set_xticks(np.arange(-0.5, len(SIZES), 1), minor=True)
    ax_coverage.set_yticks(np.arange(-0.5, 2, 1), minor=True)
    ax_coverage.grid(which="minor", color="white", linewidth=1.2)
    ax_coverage.tick_params(which="minor", bottom=False, left=False)
    panel_label(ax_coverage, "D")
    return save_figure(figure, output, "fig04_external_engine_diagnosis")


def figure_casewise_evidence_map(data: dict[str, Any], output: Path) -> list[str]:
    methods = method_attempt_table(data)
    epanet = data["epanet_full"][["attempt_id", "network_size", "case_order", "epanet_primary_converged"]].copy()
    epanet = epanet.rename(columns={"epanet_primary_converged": "primary_converged"})
    epanet["method"] = "EPANET 2.2"
    combined = pd.concat([methods, epanet], ignore_index=True)
    order = METHOD_ORDER + ("EPANET 2.2",)
    pivot = combined.pivot_table(index=["network_size", "case_order"], columns="method", values="primary_converged", aggfunc="first")
    pivot = pivot.reindex(columns=order).sort_index()

    attempts = data["attempts"].set_index("attempt_id")
    epanet_full = data["epanet_full"].set_index("attempt_id")
    figure = plt.figure(figsize=(12.2, 6.7), constrained_layout=True)
    grid = figure.add_gridspec(2, 1, height_ratios=(1.0, 1.2))
    ax_map = figure.add_subplot(grid[0, 0])
    ax_fail = figure.add_subplot(grid[1, 0])

    values = pivot.to_numpy(dtype=int).T
    cmap = ListedColormap([VERMILLION, GREEN])
    ax_map.imshow(values, aspect="auto", cmap=cmap, norm=BoundaryNorm([-0.5, 0.5, 1.5], cmap.N))
    for boundary in np.arange(10.5, 77, 11):
        ax_map.axvline(boundary, color="white", linewidth=1.5)
    centers = np.arange(7) * 11 + 5
    ax_map.set(xticks=centers, xticklabels=[f"n{size}" for size in SIZES], yticks=np.arange(len(order)), yticklabels=order)
    ax_map.set_xlabel("Matched cases by network size")
    ax_map.set_title("Paired solver and engine outcomes")
    ax_map.legend(
        handles=[Patch(facecolor=GREEN, label="Converged"), Patch(facecolor=VERMILLION, label="Failed")],
        frameon=False,
        ncol=2,
        loc="upper right",
        bbox_to_anchor=(1.0, 1.22),
    )
    panel_label(ax_map, "A")

    failed_ids = attempts.index[~attempts["primary_converged"].astype(bool)].tolist()
    failed = attempts.loc[failed_ids].copy().sort_values(["network_size", "case_order"])
    x = np.arange(len(failed))
    colors = [VERMILLION if int(size) < 150 else PURPLE for size in failed["network_size"]]
    ax_fail.bar(x, failed["final_raw_continuity_linf"].astype(float), color=colors, alpha=0.9)
    ax_fail.axhline(1e-6, color=CHARCOAL, linestyle=":", linewidth=1.0, label="Primary tolerance")
    ax_fail.scatter(
        x,
        epanet_full.loc[failed.index, "epanet_max_continuity_linf"].astype(float),
        marker="D",
        color=BLUE,
        s=28,
        zorder=3,
        label="EPANET continuity residual",
    )
    labels = [f"n{int(row.network_size)}\n{row.case_id.replace('_', ' ')}" for row in failed.itertuples()]
    ax_fail.set(xticks=x, xticklabels=labels, yscale="log", ylabel="Continuity residual, $L_\\infty$ (m³/s)")
    ax_fail.tick_params(axis="x", labelrotation=55)
    ax_fail.set_title("Continuity residuals for local failures")
    ax_fail.legend(frameon=False, ncol=2)
    finish_axis(ax_fail)
    panel_label(ax_fail, "B")
    return save_figure(figure, output, "fig05_casewise_evidence_map")


def write_guide(output: Path) -> None:
    text = """# Phase 2 publication figure guide

This suite is generated by one deterministic script from the retained Phase 2
tables. PNG files are 450 dpi; PDF and SVG files are vector exports with
editable text.

## Figure 1 — Scaling breakpoint

**Files:** `fig01_scaling_breakpoint.*`

**Main-text use:** Primary numerical-scaling result. It shows the convergence
breakpoint, rising evaluation burden, and all 77 case outcomes. All seven
controlled sizes—n45, n60, n75, n90, n100, n125, and n150—are represented with
11 cases each.

## Figure 2 — Failure mechanism

**Files:** `fig02_failure_mechanism.*`

**Main-text or appendix use:** Shows the association between failures and
near-zero-state stagnation, the overlap in approximate conditioning, matched
q50 residual histories, and topology growth. These are diagnostic associations,
not a proof that any single topology statistic causes failure.

## Figure 3 — Intervention comparison

**Files:** `fig03_intervention_comparison.*`

**Main-text use:** Controlled one-factor comparison. Flow-derived initial heads
recover all 18 failures without losing a success. Explicit MINPACK scaling
recovers four but loses eight; zero-start TRF least squares loses 59 and is far
slower. The frozen baseline remains visible and is never replaced.

## Figure 4 — Independent-engine diagnosis

**Files:** `fig04_external_engine_diagnosis.*`

**Main-text use:** EPANET converges on all 77 controlled cases, including all 18
local failures. Panel D distinguishes the original outcome-independent 33-case
Phase 2E subset from the preregistered 77-case completeness supplement.

## Figure 5 — Complete casewise evidence map

**Files:** `fig05_casewise_evidence_map.*`

**Appendix or presentation use:** Compact audit trail over all matched baseline,
intervention, and EPANET outcomes, followed by the residuals for every retained
local failure.

## Recommended sequence

For a short presentation use Figures 1, 3, and 4. For a paper use Figures 1, 3,
and 4 in the main text, with Figures 2 and 5 in the appendix or supplementary
results.

## Claim boundary

These figures support controlled synthetic numerical-stability claims under the
Phase 1 zero-elevation, steady-state, demand-driven, fixed-withdrawal contract.
They do not establish absolute-pressure, real-elevation, pressure-dependent-
leak, transient, field, SCADA, or operational validity.
"""
    (output / "FIGURE_GUIDE.md").write_text(text, encoding="utf-8")


def build(output: Path) -> dict[str, Any]:
    if output.exists() and any(output.iterdir()):
        raise FileExistsError(f"Refusing to overwrite non-empty publication figure directory: {output}")
    output.mkdir(parents=True, exist_ok=True)
    configure_style()
    data = load_data()
    figures = {
        "fig01_scaling_breakpoint": figure_scaling_breakpoint(data, output),
        "fig02_failure_mechanism": figure_failure_mechanism(data, output),
        "fig03_intervention_comparison": figure_intervention_comparison(data, output),
        "fig04_external_engine_diagnosis": figure_external_engine_diagnosis(data, output),
        "fig05_casewise_evidence_map": figure_casewise_evidence_map(data, output),
    }
    write_guide(output)
    manifest = {
        "figure_suite": "phase2_publication_figures_v1",
        "source_package": EVIDENCE.relative_to(ROOT).as_posix(),
        "source_sha256": {name: sha256_file(EVIDENCE / name) for name in data["source_files"]},
        "formats": {"png": "450 dpi", "pdf": "vector", "svg": "vector with editable text"},
        "figures": figures,
        "controlled_cases": {"network_sizes": list(SIZES), "cases_per_size": 11, "total": 77},
        "external_engine_coverage": {
            "original_phase2e_cases": 33,
            "full_size_supplement_cases": 77,
            "original_table_replaced": False,
        },
        "claim_boundary": (
            "Controlled synthetic numerical stability under the Phase 1 zero-elevation, steady-state, "
            "demand-driven, fixed-withdrawal contract; not absolute-pressure, real-elevation, "
            "pressure-dependent-leak, transient, field, SCADA, or operational validity."
        ),
    }
    (output / "figure_manifest.json").write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return manifest


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT)
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    output = args.output_dir if args.output_dir.is_absolute() else ROOT / args.output_dir
    manifest = build(output)
    print(json.dumps({"figure_count": len(manifest["figures"]), "output_dir": str(output)}, sort_keys=True))


if __name__ == "__main__":
    main()
