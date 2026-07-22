#!/usr/bin/env python3
"""Synthesize Phase 4 results and build the publication figure suite."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import matplotlib.pyplot as plt
import networkx as nx
import numpy as np
import pandas as pd
import seaborn as sns
from matplotlib.lines import Line2D
from research_pipeline.common import load_network_data
from run_phase4_graph_structured_inverse import SOURCE, load_view, solve, space_context

METHOD_ORDER = ["ridge", "nnls", "positive_ridge", "graph_positive_ridge"]
LABELS = {
    "ridge": "Ridge",
    "nnls": "NNLS",
    "positive_ridge": "Positive Ridge",
    "graph_positive_ridge": "Graph Positive Ridge",
}
COLORS = dict(zip(METHOD_ORDER, ["#0072B2", "#6B7280", "#D55E00", "#009E73"], strict=True))


def bootstrap_seed(values: pd.DataFrame, column: str, seed: int = 20260713) -> tuple[float, float]:
    by_seed = values.groupby("seed")[column].mean().dropna().to_numpy()
    if not len(by_seed):
        return np.nan, np.nan
    rng = np.random.default_rng(seed)
    sampled = rng.choice(by_seed, size=(5000, len(by_seed)), replace=True).mean(axis=1)
    return tuple(np.percentile(sampled, [2.5, 97.5]))


def synthesize(root: Path) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    two = pd.read_csv(root / "test_results.csv")
    two["leak_view"] = "two_leak"
    one = pd.read_csv(root / "one_leak_test_results.csv")
    data = pd.concat([two, one], ignore_index=True)
    metrics = [
        "mean_graph_distance",
        "within_2_hop_success",
        "top_5_complete_support",
        "residual_norm",
        "effective_support_size",
        "normalised_entropy",
        "runtime_seconds",
    ]
    summary = data.groupby(["leak_view", "space", "measurement_mode", "method"], as_index=False)[metrics].mean()
    summary.to_csv(root / "controlled_comparison_summary.csv", index=False)

    index = ["dataset_id", "seed", "network_size", "sensor_count", "leak_view", "space", "measurement_mode", "scenario_index"]
    paired = data.pivot_table(
        index=index, columns="method", values=["mean_graph_distance", "effective_support_size", "residual_norm", "runtime_seconds"]
    ).reset_index()
    paired.columns = ["_".join(part for part in item if part) if isinstance(item, tuple) else item for item in paired.columns]
    for metric in ("mean_graph_distance", "effective_support_size", "residual_norm", "runtime_seconds"):
        paired[f"delta_{metric}"] = paired[f"{metric}_graph_positive_ridge"] - paired[f"{metric}_positive_ridge"]
    paired["graph_win"] = paired["delta_mean_graph_distance"] < 0
    paired["tie"] = paired["delta_mean_graph_distance"] == 0
    paired["graph_loss"] = paired["delta_mean_graph_distance"] > 0
    paired["oversmoothing_pattern"] = (paired.delta_mean_graph_distance > 0) & (paired.delta_effective_support_size > 0)
    paired.to_csv(root / "paired_graph_comparison.csv", index=False)

    seed_rows = []
    for keys, group in paired.groupby(["leak_view", "space", "measurement_mode", "seed"]):
        seed_rows.append(
            {
                "leak_view": keys[0],
                "space": keys[1],
                "measurement_mode": keys[2],
                "seed": keys[3],
                "mean_delta_graph_distance": group.delta_mean_graph_distance.mean(),
                "mean_delta_support": group.delta_effective_support_size.mean(),
                "wins": int(group.graph_win.sum()),
                "ties": int(group.tie.sum()),
                "losses": int(group.graph_loss.sum()),
                "oversmoothing_patterns": int(group.oversmoothing_pattern.sum()),
                "cases": len(group),
            }
        )
    seed_summary = pd.DataFrame(seed_rows)
    seed_summary.to_csv(root / "seed_level_graph_comparison.csv", index=False)

    pooled_rows = []
    for keys, group in paired.groupby(["leak_view", "space", "measurement_mode"]):
        low, high = bootstrap_seed(group, "delta_mean_graph_distance")
        pooled_rows.append(
            {
                "leak_view": keys[0],
                "space": keys[1],
                "measurement_mode": keys[2],
                "mean_delta_graph_distance": group.groupby("seed").delta_mean_graph_distance.mean().mean(),
                "ci_low": low,
                "ci_high": high,
                "wins": int(group.graph_win.sum()),
                "ties": int(group.tie.sum()),
                "losses": int(group.graph_loss.sum()),
                "oversmoothing_patterns": int(group.oversmoothing_pattern.sum()),
                "cases": len(group),
            }
        )
    pooled = pd.DataFrame(pooled_rows)
    pooled.to_csv(root / "pooled_graph_comparison.csv", index=False)

    payload = {
        "protocol_id": "graph_structured_inverse_v1",
        "completion_status": "phase4_analysis_complete_pending_reproduction_and_review",
        "two_leak_test_rows": len(two),
        "one_leak_test_rows": len(one),
        "solver_failures": int(data.status.ne("evaluated").sum()),
        "graph_wins": int(paired.graph_win.sum()),
        "ties": int(paired.tie.sum()),
        "graph_losses": int(paired.graph_loss.sum()),
        "oversmoothing_patterns": int(paired.oversmoothing_pattern.sum()),
        "claim_boundary": "Controlled synthetic n45-n75 linear inverse evidence; no n100/n150, field, SCADA, or operational claim.",
    }
    (root / "phase4_summary.json").write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n")
    return data, paired, pooled


def save(fig: plt.Figure, output: Path, stem: str) -> None:
    for suffix in ("png", "pdf", "svg"):
        fig.savefig(output / f"{stem}.{suffix}", dpi=450 if suffix == "png" else None, bbox_inches="tight")
    plt.close(fig)


def figures(root: Path, data: pd.DataFrame, paired: pd.DataFrame, pooled: pd.DataFrame) -> None:
    output = root / "figures"
    output.mkdir(exist_ok=True)
    sns.set_theme(style="whitegrid", context="talk")

    fig, axes = plt.subplots(2, 3, figsize=(16, 9), constrained_layout=True)
    metrics = [
        ("mean_graph_distance", "Mean graph distance (hops)"),
        ("within_2_hop_success", "Within 2 hops (%)"),
        ("top_5_complete_support", "Top-5 complete support (%)"),
    ]
    for row, leak_view in enumerate(("one_leak", "two_leak")):
        subset = data[(data.leak_view == leak_view) & (data.measurement_mode == "scenario_noisy")]
        for col, (metric, ylabel) in enumerate(metrics):
            plot = subset.groupby(["space", "method"])[metric].mean().reset_index()
            if metric != "mean_graph_distance":
                plot[metric] *= 100
            sns.barplot(data=plot, x="space", y=metric, hue="method", hue_order=METHOD_ORDER, palette=COLORS, ax=axes[row, col])
            axes[row, col].set_title(["Graph distance", "Within-2-hop success", "Top-5 recovery"][col])
            axes[row, col].set_xlabel("Inverse space")
            axes[row, col].set_xticks([0, 1], ["All nodes", "Candidates"])
            axes[row, col].set_ylabel(ylabel)
            axes[row, col].text(-0.12, 1.08, chr(65 + row * 3 + col), transform=axes[row, col].transAxes, fontweight="bold")
            if not (row == 0 and col == 0):
                axes[row, col].legend_.remove()
        axes[row, 0].text(
            -0.27,
            0.5,
            "One leak" if row == 0 else "Two leaks",
            transform=axes[row, 0].transAxes,
            rotation=90,
            va="center",
            ha="center",
            fontweight="bold",
        )
    handles, labels = axes[0, 0].get_legend_handles_labels()
    axes[0, 0].legend(handles, [LABELS[label] for label in labels], frameon=False, fontsize=10)
    save(fig, output, "fig01_controlled_performance")

    fig, axes = plt.subplots(1, 2, figsize=(13, 6), constrained_layout=True)
    for axis, leak_view in zip(axes, ("one_leak", "two_leak"), strict=True):
        subset = pooled[(pooled.leak_view == leak_view)].copy()
        subset["label"] = subset.space.str.replace("_", " ") + " · " + subset.measurement_mode.str.replace("_", " ")
        y = np.arange(len(subset))
        axis.errorbar(
            subset.mean_delta_graph_distance,
            y,
            xerr=[subset.mean_delta_graph_distance - subset.ci_low, subset.ci_high - subset.mean_delta_graph_distance],
            fmt="o",
            color=COLORS["graph_positive_ridge"],
            capsize=4,
        )
        axis.axvline(0, color="#333333", lw=1)
        axis.set_yticks(y, subset.label)
        axis.set_xlabel("Graph minus Positive Ridge (hops)")
        axis.set_title(leak_view.replace("_", " ").title())
    save(fig, output, "fig02_paired_graph_effect")

    calibration = pd.read_csv(root / "calibration_grid_summary.csv")
    calibration = calibration[
        (calibration.method == "graph_positive_ridge")
        & (calibration.space == "all_node")
        & (calibration.measurement_mode == "scenario_noisy")
    ]
    heat = calibration.groupby(["gamma", "lambda"]).mean_graph_distance.mean().unstack()
    fig, axis = plt.subplots(figsize=(10, 7), constrained_layout=True)
    sns.heatmap(heat, cmap="viridis_r", ax=axis, cbar_kws={"label": "Calibration mean graph distance (hops)"})

    def format_value(value: float) -> str:
        return "0" if value == 0 else f"{value:.1e}"

    axis.set_xticklabels([format_value(value) for value in heat.columns], rotation=45, ha="right")
    axis.set_yticklabels([format_value(value) for value in heat.index], rotation=0)
    axis.set_xlabel("Lambda")
    axis.set_ylabel("Gamma")
    axis.set_title("Lambda–gamma calibration surface")
    save(fig, output, "fig03_lambda_gamma_surface")

    sampled = paired.sample(min(5000, len(paired)), random_state=20260713)
    fig, axis = plt.subplots(figsize=(9, 7), constrained_layout=True)
    sns.scatterplot(
        data=sampled,
        x="delta_effective_support_size",
        y="delta_mean_graph_distance",
        hue="leak_view",
        style="space",
        alpha=0.55,
        ax=axis,
        legend=False,
    )
    axis.axhline(0, color="#333333", lw=1)
    axis.axvline(0, color="#333333", lw=1)
    axis.set_xlabel("Change in effective support size")
    axis.set_ylabel("Change in graph distance (hops)")
    axis.set_title("Localisation and solution spread")
    handles = [
        Line2D([0], [0], marker="o", color="none", markerfacecolor="#4C72B0", label="One leak"),
        Line2D([0], [0], marker="o", color="none", markerfacecolor="#DD8452", label="Two leaks"),
        Line2D([0], [0], marker="o", color="#666666", linestyle="none", label="Candidate space"),
        Line2D([0], [0], marker="X", color="#666666", linestyle="none", label="All-node space"),
    ]
    axis.legend(handles=handles, frameon=False, loc="upper right")
    save(fig, output, "fig04_oversmoothing_analysis")

    runtime = data.groupby(["leak_view", "method"]).runtime_seconds.mean().reset_index()
    fig, axis = plt.subplots(figsize=(10, 6), constrained_layout=True)
    sns.barplot(data=runtime, x="method", y="runtime_seconds", hue="leak_view", order=METHOD_ORDER, ax=axis)
    axis.set_xticks(range(len(METHOD_ORDER)), [LABELS[item] for item in METHOD_ORDER], rotation=15, ha="right")
    axis.set_xlabel("Method")
    axis.set_ylabel("Mean solve time (seconds)")
    axis.set_title("Inverse solve runtime")
    handles, _ = axis.get_legend_handles_labels()
    axis.legend(handles, ["One leak", "Two leaks"], title="Leak count", frameon=False)
    save(fig, output, "fig05_runtime_comparison")

    example = (
        paired[(paired.leak_view == "two_leak") & (paired.space == "candidate") & (paired.measurement_mode == "scenario_noisy")]
        .sort_values("delta_mean_graph_distance", ascending=False)
        .iloc[0]
    )
    manifest = pd.read_csv(root / "dataset_manifest.csv").set_index("dataset_id")
    dataset = manifest.loc[example.dataset_id]
    dataset_dir = SOURCE / dataset.dataset_dir
    network_dir = SOURCE / "networks" / f"seed_{int(dataset.seed)}" / f"n{int(dataset.network_size)}"
    matrix, truth_full, measurements = load_view(dataset_dir, "test", "scenario_noisy", "two_leak")
    matrix, truth, nodes, _, sqrt_l, _ = space_context(matrix, truth_full, network_dir, "candidate")
    selections = pd.read_csv(root / "calibration_selections.csv")
    chosen = selections[
        selections.dataset_id.eq(example.dataset_id) & selections.space.eq("candidate") & selections.measurement_mode.eq("scenario_noisy")
    ].set_index("method")
    scenario = int(example.scenario_index)
    estimates = []
    for method in ("positive_ridge", "graph_positive_ridge"):
        selection = chosen.loc[method]
        estimate, _, _, _ = solve(
            method,
            matrix,
            measurements[scenario],
            sqrt_l,
            float(selection["lambda"]),
            float(selection["gamma"]),
        )
        estimates.append(estimate)
    network = load_network_data(network_dir / "network.json")
    positions = {node: network.node_xy(node) for node in network.nodes}
    values = [truth[scenario], *estimates]
    titles = ["Leak support", "Positive Ridge", "Graph Positive Ridge"]
    fig, axes = plt.subplots(1, 3, figsize=(15, 5), constrained_layout=True)
    maximum = max(float(np.max(value)) for value in values)
    for axis, value, title in zip(axes, values, titles, strict=True):
        full = {node: 0.0 for node in network.nodes}
        full.update({node: float(value[index]) for index, node in enumerate(nodes)})
        sizes = [35 + 700 * full[node] / maximum for node in network.nodes]
        colors = [full[node] / maximum for node in network.nodes]
        nx.draw_networkx_edges(network.graph, positions, ax=axis, edge_color="#B8BEC8", width=0.8)
        nx.draw_networkx_nodes(
            network.graph,
            positions,
            ax=axis,
            node_size=sizes,
            node_color=colors,
            cmap="magma",
            vmin=0,
            vmax=1,
            edgecolors="white",
            linewidths=0.4,
        )
        axis.set_title(title)
        axis.set_axis_off()
    save(fig, output, "fig06_representative_topology")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--evidence-dir", type=Path, required=True)
    args = parser.parse_args()
    data, paired, pooled = synthesize(args.evidence_dir)
    figures(args.evidence_dir, data, paired, pooled)
    print(json.dumps({"status": "phase4_synthesis_complete", "figures": 6, "paired_rows": len(paired)}))


if __name__ == "__main__":
    main()
