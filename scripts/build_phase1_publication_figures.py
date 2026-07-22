"""Build publication- and presentation-ready Phase 1 validation figures."""

from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import matplotlib as mpl
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.colors import LogNorm, TwoSlopeNorm
from matplotlib.lines import Line2D

ROOT = Path(__file__).resolve().parents[1]
BASELINE = ROOT / "results/next_phase/external_hydraulic_validation_v1"
SENSITIVITY = ROOT / "results/next_phase/external_hydraulic_validation_v1_leak_sensitivity"
INVERSE = ROOT / "results/next_phase/external_hydraulic_validation_v1_inverse"
NETWORK_PATH = ROOT / "data/current/titahi_bay_gloaming_hill_n45_sensors12/network.json"
CANDIDATE_PATH = NETWORK_PATH.parent / "leak_candidates.csv"
DEFAULT_OUTPUT = ROOT / "results/next_phase/phase1_publication_figures"

LOCAL = "#D55E00"
EPANET = "#0072B2"
GREEN = "#009E73"
PURPLE = "#CC79A7"
SKY = "#56B4E9"
YELLOW = "#E69F00"
CHARCOAL = "#2F3437"
MID_GREY = "#7A7F83"
LIGHT_GREY = "#D9DDE1"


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
            "lines.linewidth": 1.5,
            "savefig.bbox": "tight",
            "savefig.facecolor": "white",
            "pdf.fonttype": 42,
            "ps.fonttype": 42,
            "svg.fonttype": "none",
            "svg.hashsalt": "phase1-publication-figures-v1",
        }
    )


def panel_label(axis: plt.Axes, label: str) -> None:
    axis.text(-0.12, 1.06, label, transform=axis.transAxes, fontsize=11, fontweight="bold", va="bottom")


def finish_axis(axis: plt.Axes, *, grid: bool = True) -> None:
    if grid:
        axis.grid(True, zorder=0)
    axis.set_axisbelow(True)


def save_figure(figure: plt.Figure, output: Path, stem: str) -> list[str]:
    paths = []
    for suffix in ("png", "pdf", "svg"):
        path = output / f"{stem}.{suffix}"
        kwargs: dict[str, Any] = {"bbox_inches": "tight", "facecolor": "white"}
        if suffix == "png":
            kwargs["dpi"] = 450
            kwargs["metadata"] = {"Software": "P4P Phase 1 publication figure builder"}
        elif suffix == "pdf":
            fixed_date = datetime(2026, 7, 11, tzinfo=timezone.utc)
            kwargs["metadata"] = {
                "Title": stem,
                "Author": "P4P research project",
                "Creator": "P4P Phase 1 publication figure builder",
                "CreationDate": fixed_date,
                "ModDate": fixed_date,
            }
        else:
            kwargs["metadata"] = {
                "Title": stem,
                "Creator": "P4P Phase 1 publication figure builder",
                "Date": "2026-07-11",
            }
        figure.savefig(path, **kwargs)
        paths.append(path.relative_to(output).as_posix())
    plt.close(figure)
    return paths


def load_data() -> dict[str, Any]:
    network = json.loads(NETWORK_PATH.read_text(encoding="utf-8"))
    node_comparison = pd.read_csv(BASELINE / "canonical_node_comparison.csv")
    pipe_comparison = pd.read_csv(BASELINE / "canonical_pipe_comparison.csv")
    baseline_summary = json.loads((BASELINE / "validation_summary.json").read_text(encoding="utf-8"))
    full_local = np.load(SENSITIVITY / "full_sensitivity_local.npy")
    full_epanet = np.load(SENSITIVITY / "full_sensitivity_epanet.npy")
    column_metrics = pd.read_csv(SENSITIVITY / "full_column_metrics.csv")
    singular_values = pd.read_csv(SENSITIVITY / "singular_values.csv")
    representative = pd.read_csv(SENSITIVITY / "representative_cases.csv")
    sensitivity_summary = json.loads((SENSITIVITY / "validation_summary.json").read_text(encoding="utf-8"))
    aggregate = pd.read_csv(INVERSE / "aggregate_localisation.csv")
    per_case = pd.read_csv(INVERSE / "per_case_localisation.csv")
    inverse_summary = json.loads((INVERSE / "comparison_summary.json").read_text(encoding="utf-8"))
    candidate_nodes = sorted(set(pd.read_csv(CANDIDATE_PATH)["node_index"].astype(int)))
    return {
        "network": network,
        "nodes": node_comparison,
        "pipes": pipe_comparison,
        "baseline_summary": baseline_summary,
        "local_A": full_local,
        "epanet_A": full_epanet,
        "column_metrics": column_metrics,
        "singular_values": singular_values,
        "representative": representative,
        "sensitivity_summary": sensitivity_summary,
        "aggregate": aggregate,
        "per_case": per_case,
        "inverse_summary": inverse_summary,
        "candidate_nodes": candidate_nodes,
    }


def figure_hydraulic_equivalence(data: dict[str, Any], output: Path) -> list[str]:
    nodes = data["nodes"]
    pipes = data["pipes"]
    figure = plt.figure(figsize=(12.0, 6.6), constrained_layout=True)
    grid = figure.add_gridspec(2, 2, height_ratios=(3.1, 1.45))
    ax_head = figure.add_subplot(grid[0, 0])
    ax_flow = figure.add_subplot(grid[0, 1])
    ax_head_error = figure.add_subplot(grid[1, 0])
    ax_flow_error = figure.add_subplot(grid[1, 1])

    head_x = nodes["epanet_source_referenced_head_m"].to_numpy()
    head_y = nodes["local_transformed_head_m"].to_numpy()
    head_limit = (min(head_x.min(), head_y.min()), max(head_x.max(), head_y.max()))
    ax_head.scatter(head_x, head_y, s=30, color=EPANET, edgecolor="white", linewidth=0.5, zorder=3)
    ax_head.plot(head_limit, head_limit, color=CHARCOAL, linewidth=1.0, linestyle="--", label="1:1 agreement")
    ax_head.set(xlabel="EPANET source-referenced head (m)", ylabel="Local transformed head (m)")
    ax_head.set_title("Canonical node heads")
    ax_head.text(
        0.04,
        0.94,
        "Normalised MAE  0.146%\nMaximum error  0.196 mm",
        transform=ax_head.transAxes,
        va="top",
        bbox={"boxstyle": "round,pad=0.35", "facecolor": "white", "edgecolor": LIGHT_GREY},
    )
    ax_head.legend(loc="lower right", frameon=False)
    finish_axis(ax_head)
    panel_label(ax_head, "A")

    flow_x = pipes["epanet_flow_m3s"].to_numpy() * 1000.0
    flow_y = pipes["local_transformed_flow_m3s"].to_numpy() * 1000.0
    flow_limit = max(abs(flow_x).max(), abs(flow_y).max()) * 1.08
    ax_flow.scatter(flow_x, flow_y, s=30, color=LOCAL, edgecolor="white", linewidth=0.5, zorder=3)
    ax_flow.plot([-flow_limit, flow_limit], [-flow_limit, flow_limit], color=CHARCOAL, linewidth=1.0, linestyle="--")
    ax_flow.axhline(0.0, color=LIGHT_GREY, linewidth=0.7)
    ax_flow.axvline(0.0, color=LIGHT_GREY, linewidth=0.7)
    ax_flow.set(
        xlim=(-flow_limit, flow_limit),
        ylim=(-flow_limit, flow_limit),
        xlabel="EPANET oriented flow (L/s)",
        ylabel="Local transformed flow (L/s)",
    )
    ax_flow.set_title("Canonical pipe flows")
    ax_flow.text(
        0.04,
        0.94,
        "Normalised L1 error  0.0045%\nActive directions  61 / 61",
        transform=ax_flow.transAxes,
        va="top",
        bbox={"boxstyle": "round,pad=0.35", "facecolor": "white", "edgecolor": LIGHT_GREY},
    )
    finish_axis(ax_flow)
    panel_label(ax_flow, "B")

    node_order = nodes.sort_values("epanet_source_referenced_head_m").reset_index(drop=True)
    head_gate_mm = 0.02 * float(np.max(np.abs(head_x))) * 1000.0
    ax_head_error.fill_between(
        np.arange(len(node_order)),
        node_order["absolute_error_m"].to_numpy() * 1000.0,
        color=SKY,
        alpha=0.32,
    )
    ax_head_error.plot(node_order["absolute_error_m"].to_numpy() * 1000.0, color=EPANET, linewidth=1.4)
    ax_head_error.axhline(
        head_gate_mm,
        color=PURPLE,
        linestyle="--",
        linewidth=1.0,
        label=f"2% normalised maximum gate ({head_gate_mm:.2f} mm)",
    )
    ax_head_error.set(xlabel="Nodes ordered by EPANET head", ylabel="Absolute error (mm)")
    ax_head_error.set_title("Node-level discrepancy")
    finish_axis(ax_head_error)
    panel_label(ax_head_error, "C")

    pipe_order = pipes.sort_values("epanet_flow_m3s").reset_index(drop=True)
    ax_flow_error.fill_between(
        np.arange(len(pipe_order)),
        pipe_order["absolute_error_m3s"].to_numpy() * 1e6,
        color=YELLOW,
        alpha=0.3,
    )
    ax_flow_error.plot(pipe_order["absolute_error_m3s"].to_numpy() * 1e6, color=LOCAL, linewidth=1.4)
    ax_flow_error.set(xlabel="Pipes ordered by EPANET flow", ylabel="Absolute error (mL/s)")
    ax_flow_error.set_title("Pipe-level discrepancy")
    finish_axis(ax_flow_error)
    panel_label(ax_flow_error, "D")

    figure.suptitle("Phase 1 hydraulic equation equivalence — canonical n45 network", fontweight="bold")
    return save_figure(figure, output, "fig01_hydraulic_equivalence")


def figure_network_discrepancy(data: dict[str, Any], output: Path) -> list[str]:
    network = data["network"]
    nodes = data["nodes"].set_index("node_id")
    pipes = data["pipes"].set_index("pipe_id")
    sensor_nodes = set(int(node) for node in network["metadata"]["sensor_nodes"])
    candidate_nodes = set(data["candidate_nodes"])
    positions = {int(node["id"]): (float(node["x"]), float(node["y"])) for node in network["nodes"]}
    figure, axis = plt.subplots(figsize=(11.8, 7.0), constrained_layout=True)

    edge_errors = np.array([max(float(pipes.loc[edge["pipe_id"], "absolute_error_m3s"]) * 1e6, 1e-6) for edge in network["edges"]])
    edge_norm = LogNorm(vmin=max(edge_errors.min(), 1e-5), vmax=edge_errors.max())
    edge_cmap = mpl.colormaps["magma"]
    for edge, error in zip(network["edges"], edge_errors, strict=True):
        source, target = int(edge["source"]), int(edge["target"])
        x_values = [positions[source][0], positions[target][0]]
        y_values = [positions[source][1], positions[target][1]]
        axis.plot(x_values, y_values, color=edge_cmap(edge_norm(error)), linewidth=1.8, alpha=0.88, zorder=1)

    node_ids = [int(node["id"]) for node in network["nodes"]]
    head_errors = np.array([float(nodes.loc[node, "absolute_error_m"]) * 1000.0 for node in node_ids])
    node_scatter = axis.scatter(
        [positions[node][0] for node in node_ids],
        [positions[node][1] for node in node_ids],
        c=head_errors,
        cmap="viridis",
        s=44,
        edgecolor="white",
        linewidth=0.55,
        zorder=3,
    )
    axis.scatter(
        [positions[node][0] for node in sensor_nodes],
        [positions[node][1] for node in sensor_nodes],
        marker="s",
        s=72,
        facecolor="none",
        edgecolor=EPANET,
        linewidth=1.35,
        zorder=4,
    )
    axis.scatter(
        [positions[node][0] for node in candidate_nodes],
        [positions[node][1] for node in candidate_nodes],
        marker="o",
        s=92,
        facecolor="none",
        edgecolor=LOCAL,
        linewidth=1.25,
        zorder=4,
    )
    source = int(network["metadata"]["source_node"])
    axis.scatter(
        [positions[source][0]],
        [positions[source][1]],
        marker="*",
        s=180,
        color=GREEN,
        edgecolor="white",
        linewidth=0.7,
        zorder=5,
    )

    worst_nodes = nodes.nlargest(3, "absolute_error_m")
    for node_id, row in worst_nodes.iterrows():
        x_value, y_value = positions[int(node_id)]
        axis.annotate(
            f"N{node_id}\n{row['absolute_error_m'] * 1000:.3f} mm",
            (x_value, y_value),
            xytext=(7, 7),
            textcoords="offset points",
            fontsize=7.5,
            bbox={"boxstyle": "round,pad=0.2", "facecolor": "white", "edgecolor": LIGHT_GREY, "alpha": 0.92},
        )

    node_bar = figure.colorbar(node_scatter, ax=axis, fraction=0.035, pad=0.02)
    node_bar.set_label("Node head error (mm)")
    edge_mappable = mpl.cm.ScalarMappable(norm=edge_norm, cmap=edge_cmap)
    edge_bar = figure.colorbar(edge_mappable, ax=axis, fraction=0.035, pad=0.08)
    edge_bar.set_label("Pipe flow error (mL/s, log scale)")
    legend = [
        Line2D([0], [0], marker="*", color="none", markerfacecolor=GREEN, markeredgecolor="white", markersize=12, label="Source"),
        Line2D([0], [0], marker="s", color="none", markerfacecolor="none", markeredgecolor=EPANET, markersize=8, label="Sensor"),
        Line2D([0], [0], marker="o", color="none", markerfacecolor="none", markeredgecolor=LOCAL, markersize=9, label="Leak candidate"),
    ]
    axis.legend(handles=legend, loc="lower left", frameon=False, ncol=3)
    axis.set_title("Spatial distribution of canonical local–EPANET discrepancies", fontweight="bold", pad=10)
    axis.set_xlabel("Local network x-coordinate (m)")
    axis.set_ylabel("Local network y-coordinate (m)")
    axis.set_aspect("equal", adjustable="datalim")
    axis.grid(False)
    return save_figure(figure, output, "fig02_network_discrepancy")


def figure_sensitivity_agreement(data: dict[str, Any], output: Path) -> list[str]:
    local = np.asarray(data["local_A"], dtype=float)
    epanet = np.asarray(data["epanet_A"], dtype=float)
    relative = (local - epanet) / epanet * 100.0
    singular = data["singular_values"]
    metrics = data["sensitivity_summary"]["full_matrix"]["metrics"]
    figure = plt.figure(figsize=(12.2, 7.6), constrained_layout=True)
    grid = figure.add_gridspec(2, 2)
    axes = [figure.add_subplot(grid[index // 2, index % 2]) for index in range(4)]
    norm = LogNorm(vmin=min(local.min(), epanet.min()), vmax=max(local.max(), epanet.max()))
    image_local = axes[0].imshow(local, aspect="auto", cmap="viridis", norm=norm, interpolation="nearest")
    axes[1].imshow(epanet, aspect="auto", cmap="viridis", norm=norm, interpolation="nearest")
    relative_limit = max(abs(relative.min()), abs(relative.max()))
    image_difference = axes[2].imshow(
        relative,
        aspect="auto",
        cmap="coolwarm",
        norm=TwoSlopeNorm(vmin=-relative_limit, vcenter=0.0, vmax=relative_limit),
        interpolation="nearest",
    )
    for axis, title, label in zip(
        axes[:3],
        ("Current local matrix", "EPANET matrix", "Relative difference"),
        ("A", "B", "C"),
        strict=True,
    ):
        axis.set_title(title)
        axis.set_xlabel("Non-source leak node column")
        axis.set_ylabel("Sensor row")
        axis.set_xticks(np.arange(0, 44, 5), np.arange(1, 45, 5))
        axis.set_yticks(np.arange(12), [f"S{index + 1}" for index in range(12)])
        panel_label(axis, label)
    shared_bar = figure.colorbar(image_local, ax=axes[:2], fraction=0.035, pad=0.02)
    shared_bar.set_label("Sensitivity (m head per m³/s, log scale)")
    difference_bar = figure.colorbar(image_difference, ax=axes[2], fraction=0.035, pad=0.02)
    difference_bar.set_label("Local − EPANET (%)")
    axes[2].text(
        0.03,
        0.06,
        f"Relative Frobenius error  {metrics['relative_frobenius_error']:.3%}",
        transform=axes[2].transAxes,
        bbox={"boxstyle": "round,pad=0.3", "facecolor": "white", "edgecolor": LIGHT_GREY},
    )

    axes[3].semilogy(
        singular["index"], singular["local_singular_value"], marker="o", markersize=4.5, color=LOCAL, label="Current local"
    )
    axes[3].semilogy(
        singular["index"], singular["epanet_singular_value"], marker="s", markersize=4.2, color=EPANET, label="EPANET"
    )
    axes[3].set(xlabel="Singular-value index", ylabel="Singular value", xticks=np.arange(1, 13))
    axes[3].set_title("Sensitivity spectra")
    axes[3].legend(frameon=False)
    axes[3].text(
        0.04,
        0.08,
        f"Spectrum relative L2 error  {metrics['singular_value_relative_l2_error']:.3%}\n"
        f"Minimum column cosine  {metrics['minimum_column_cosine_similarity']:.9f}",
        transform=axes[3].transAxes,
        bbox={"boxstyle": "round,pad=0.3", "facecolor": "white", "edgecolor": LIGHT_GREY},
    )
    finish_axis(axes[3])
    panel_label(axes[3], "D")
    figure.suptitle("Phase 1 sensitivity-matrix agreement — 12 sensors × 44 leak locations", fontweight="bold")
    return save_figure(figure, output, "fig03_sensitivity_agreement")


def figure_column_and_leak_validation(data: dict[str, Any], output: Path) -> list[str]:
    columns = data["column_metrics"].sort_values("node_id")
    representative = data["representative"].copy()
    figure, axes = plt.subplots(1, 2, figsize=(12.0, 4.8), constrained_layout=True)

    axes[0].scatter(
        columns["node_id"],
        columns["normalised_mae"] * 100.0,
        color=EPANET,
        s=27,
        edgecolor="white",
        linewidth=0.45,
        zorder=3,
        label="Column normalised MAE",
    )
    axes[0].axhline(1.0, color=PURPLE, linestyle="--", linewidth=1.2, label="Frozen 1% gate")
    axes[0].set(xlabel="Leak node", ylabel="Sensitivity-column normalised MAE (%)", ylim=(0.0, 1.05))
    axes[0].set_title("All 44 non-source sensitivity columns")
    axes[0].text(
        0.98,
        0.67,
        f"Maximum observed  {columns['normalised_mae'].max() * 100:.3f}%",
        transform=axes[0].transAxes,
        ha="right",
    )
    axes[0].legend(frameon=False, loc="center right")
    finish_axis(axes[0])
    panel_label(axes[0], "A")

    roles = ["near", "middle", "far"]
    representative["role_order"] = pd.Categorical(representative["representative_role"], roles, ordered=True)
    representative = representative.sort_values("role_order")
    x_positions = np.arange(len(representative))
    width = 0.23
    series = (
        ("head_response_normalised_mae", "Head response", EPANET),
        ("flow_response_normalised_l1_error", "Flow response", LOCAL),
        ("sensitivity_column_normalised_mae", "Sensitivity column", GREEN),
    )
    for index, (column, label, color) in enumerate(series):
        offset = (index - 1) * width
        axes[1].bar(x_positions + offset, representative[column] * 100.0, width, color=color, label=label)
    axes[1].axhline(1.0, color=PURPLE, linestyle="--", linewidth=1.2, label="Frozen 1% gate")
    axes[1].set_xticks(
        x_positions,
        [
            f"{role.title()}\nN{node} · {hops} hop{'s' if hops != 1 else ''}"
            for role, node, hops in zip(
                representative["representative_role"],
                representative["node_id"],
                representative["source_hops"],
                strict=True,
            )
        ],
    )
    axes[1].set(ylabel="Normalised response error (%)", ylim=(0.0, 1.05))
    axes[1].set_title("Representative leak-response gates")
    axes[1].legend(frameon=False, ncol=2, loc="center right")
    finish_axis(axes[1])
    panel_label(axes[1], "B")
    figure.suptitle("Leak-response and sensitivity-column validation", fontweight="bold")
    return save_figure(figure, output, "fig04_leak_and_column_validation")


def figure_inverse_performance(data: dict[str, Any], output: Path) -> list[str]:
    aggregate = data["aggregate"].copy()
    figure, axes = plt.subplots(1, 3, figsize=(13.2, 4.8), constrained_layout=True)
    method_labels = {"nnls": "NNLS", "positive_ridge": "Positive Ridge"}

    for axis, scope, label in zip(axes[:2], ("all_node", "candidate_constrained"), ("A", "B"), strict=True):
        subset = aggregate[aggregate["scope"] == scope]
        y_positions = np.arange(6)
        y_labels = []
        local_values = []
        epanet_values = []
        index = 0
        for method in ("nnls", "positive_ridge"):
            method_rows = subset[subset["method"] == method].set_index("matrix")
            for metric, metric_label in (("top1_rate", "Top-1"), ("top3_rate", "Top-3"), ("top5_rate", "Top-5")):
                y_labels.append(f"{method_labels[method]} · {metric_label}")
                local_value = float(method_rows.loc["current_local", metric]) * 100.0
                epanet_value = float(method_rows.loc["epanet", metric]) * 100.0
                local_values.append(local_value)
                epanet_values.append(epanet_value)
                axis.plot([local_value, epanet_value], [index, index], color=LIGHT_GREY, linewidth=2.0, zorder=1)
                index += 1
        axis.scatter(local_values, y_positions, color=LOCAL, marker="o", s=42, label="Current local", zorder=3)
        axis.scatter(epanet_values, y_positions, color=EPANET, marker="s", s=38, label="EPANET", zorder=3)
        axis.set_yticks(y_positions, y_labels)
        axis.invert_yaxis()
        axis.set(xlim=(-3, 103), xlabel="True-node inclusion rate (%)")
        axis.set_title(scope.replace("_", " ").title())
        finish_axis(axis)
        panel_label(axis, label)
    axes[1].legend(frameon=False, loc="lower right")

    x_positions = np.arange(4)
    labels = []
    local_errors = []
    epanet_errors = []
    for scope in ("all_node", "candidate_constrained"):
        for method in ("nnls", "positive_ridge"):
            rows = aggregate[(aggregate["scope"] == scope) & (aggregate["method"] == method)].set_index("matrix")
            labels.append(f"{scope.replace('_', ' ').title()}\n{method_labels[method]}")
            local_errors.append(float(rows.loc["current_local", "mean_top1_graph_distance"]))
            epanet_errors.append(float(rows.loc["epanet", "mean_top1_graph_distance"]))
    for index, (local_value, epanet_value) in enumerate(zip(local_errors, epanet_errors, strict=True)):
        axes[2].plot([index, index], [local_value, epanet_value], color=LIGHT_GREY, linewidth=2.0, zorder=1)
    axes[2].scatter(x_positions, local_errors, color=LOCAL, marker="o", s=44, label="Current local", zorder=3)
    axes[2].scatter(x_positions, epanet_errors, color=EPANET, marker="s", s=40, label="EPANET", zorder=3)
    axes[2].set_xticks(x_positions, labels, rotation=25, ha="right")
    axes[2].set(ylabel="Mean Top-1 graph distance (hops)", ylim=(-0.05, 1.08))
    axes[2].set_title("Spatial localisation error")
    finish_axis(axes[2])
    panel_label(axes[2], "C")
    figure.suptitle("External-truth inverse localisation — matrix-source comparison", fontweight="bold")
    return save_figure(figure, output, "fig05_external_inverse_performance")


def figure_casewise_ambiguity(data: dict[str, Any], output: Path) -> list[str]:
    per_case = data["per_case"]
    candidate_nodes = set(data["candidate_nodes"])
    figure, axes = plt.subplots(2, 1, figsize=(13.0, 6.8), sharex=True, constrained_layout=True)
    for axis, method, label in zip(axes, ("nnls", "positive_ridge"), ("A", "B"), strict=True):
        subset = per_case[(per_case["scope"] == "all_node") & (per_case["method"] == method)]
        pivot = subset.pivot(index="true_node", columns="matrix", values="top1_graph_distance").sort_index()
        nodes = pivot.index.to_numpy(dtype=int)
        local_values = pivot["current_local"].to_numpy(dtype=float)
        epanet_values = pivot["epanet"].to_numpy(dtype=float)
        for node, local_value, epanet_value in zip(nodes, local_values, epanet_values, strict=True):
            color = PURPLE if node in candidate_nodes else LIGHT_GREY
            axis.plot([node, node], [local_value, epanet_value], color=color, linewidth=1.8, alpha=0.9, zorder=1)
        axis.scatter(nodes, local_values, color=LOCAL, marker="o", s=30, label="Current local", zorder=3)
        axis.scatter(nodes, epanet_values, color=EPANET, marker="s", s=27, label="EPANET", zorder=3)
        axis.set_ylabel("Top-1 graph distance (hops)")
        axis.set_yticks(np.arange(0, max(local_values.max(), epanet_values.max()) + 1))
        axis.set_title("NNLS" if method == "nnls" else "Positive Ridge")
        finish_axis(axis)
        panel_label(axis, label)
    axes[0].legend(frameon=False, ncol=2, loc="upper right")
    axes[1].set_xlabel("True leak node (purple connectors identify candidate nodes)")
    axes[1].set_xticks(np.arange(1, 45))
    axes[1].tick_params(axis="x", labelsize=6.5)
    figure.suptitle("Casewise external-truth ambiguity across all 44 leak locations", fontweight="bold")
    return save_figure(figure, output, "fig06_casewise_ambiguity")


def write_guide(output: Path) -> None:
    text = """# Phase 1 Publication Figure Guide

These figures use a consistent colourblind-safe visual language: orange is the
current local solver or matrix, blue is EPANET, green marks accepted external
validation evidence, and purple marks thresholds or candidate-node emphasis.
Every figure is supplied as a 450 dpi PNG plus vector PDF and SVG.

## Figure 1 — Hydraulic equation equivalence

**Files:** `fig01_hydraulic_equivalence.*`

**Paper use:** Primary Phase 1 baseline-validation figure.

**Caption:** Canonical n45 local-versus-EPANET comparison under the frozen
zero-elevation equivalence contract. Source-referenced node heads and
orientation-corrected pipe flows closely follow the identity line. Node and
pipe discrepancy panels retain the full case-level error distribution. The
comparison validates equation equivalence, not absolute field pressure.

## Figure 2 — Spatial discrepancy map

**Files:** `fig02_network_discrepancy.*`

**Presentation use:** Shows where the small remaining differences occur and
locates the source, sensors, and leak-candidate subset.

**Caption:** Spatial distribution of canonical head and flow discrepancies.
Node colour encodes absolute transformed-head error; pipe colour encodes
absolute oriented-flow error on a logarithmic scale. Hollow squares are sensors,
hollow circles are leak candidates, and the star is the source.

## Figure 3 — Sensitivity-matrix agreement

**Files:** `fig03_sensitivity_agreement.*`

**Paper use:** Primary Phase 1D matrix-validation figure.

**Caption:** Current-local and EPANET 12×44 sensitivity matrices, their
elementwise relative difference, and aligned singular spectra. Relative
Frobenius error is 0.201%, while minimum column cosine similarity is
0.999999998. Close matrix agreement does not imply unique inverse localisation.

## Figure 4 — Leak and column gates

**Files:** `fig04_leak_and_column_validation.*`

**Paper or appendix use:** Documents the preregistered thresholds and shows that
all full-matrix columns and near/middle/far representative leaks lie within the
frozen gates.

## Figure 5 — External-truth inverse performance

**Files:** `fig05_external_inverse_performance.*`

**Paper use:** Primary Phase 1E inverse-result figure.

**Caption:** Localisation of noiseless EPANET-generated single-leak responses
using either the current local or EPANET sensitivity matrix. Candidate
restriction gives high Top-k coverage, whereas the 44-node problem remains
ambiguous. All-node NNLS Top-1 changes from 68.2% with the EPANET matrix to
43.2% with the current local matrix.

## Figure 6 — Casewise ambiguity

**Files:** `fig06_casewise_ambiguity.*`

**Presentation or appendix use:** Identifies individual nodes where matrix
source changes spatial error and separates candidate-node cases from the full
search space.

## Recommended sequence

For a short presentation use Figures 1, 3, and 5. For the research paper use
Figures 1, 3, and 5 in the main text, with Figures 2, 4, and 6 in the appendix or
supplementary results.
"""
    (output / "FIGURE_GUIDE.md").write_text(text, encoding="utf-8")


def build(output: Path) -> dict[str, Any]:
    configure_style()
    output.mkdir(parents=True, exist_ok=True)
    data = load_data()
    figures = {
        "fig01_hydraulic_equivalence": figure_hydraulic_equivalence(data, output),
        "fig02_network_discrepancy": figure_network_discrepancy(data, output),
        "fig03_sensitivity_agreement": figure_sensitivity_agreement(data, output),
        "fig04_leak_and_column_validation": figure_column_and_leak_validation(data, output),
        "fig05_external_inverse_performance": figure_inverse_performance(data, output),
        "fig06_casewise_ambiguity": figure_casewise_ambiguity(data, output),
    }
    write_guide(output)
    manifest = {
        "figure_suite": "phase1_publication_figures_v1",
        "source_packages": [
            BASELINE.relative_to(ROOT).as_posix(),
            SENSITIVITY.relative_to(ROOT).as_posix(),
            INVERSE.relative_to(ROOT).as_posix(),
        ],
        "formats": {"png": "450 dpi", "pdf": "vector", "svg": "vector with editable text"},
        "figures": figures,
        "claim_boundary": (
            "Zero-elevation, steady-state, noiseless single-leak validation; not absolute-pressure, field, SCADA, "
            "multiple-leak external, or pressure-dependent leak validation."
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
