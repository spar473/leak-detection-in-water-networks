#!/usr/bin/env python3
"""Build publication-quality Phase 3 cross-seed generalisation figures."""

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
EVIDENCE = ROOT / "results/next_phase/cross_seed_generalisation_v1"
DEFAULT_OUTPUT = EVIDENCE / "figures"
SEEDS = (20260721, 20260722, 20260723, 20260724, 20260725)
SIZES = (45, 60, 75, 100, 150)
BLUE = "#0072B2"
SKY = "#56B4E9"
GREEN = "#009E73"
ORANGE = "#E69F00"
VERMILLION = "#D55E00"
PURPLE = "#CC79A7"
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
            "lines.linewidth": 1.6,
            "savefig.bbox": "tight",
            "savefig.facecolor": "white",
            "pdf.fonttype": 42,
            "ps.fonttype": 42,
            "svg.fonttype": "none",
            "svg.hashsalt": "phase3-publication-figures-v1",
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
            kwargs["metadata"] = {"Software": "P4P Phase 3 publication figure builder"}
        elif suffix == "pdf":
            date = datetime(2026, 7, 13, tzinfo=timezone.utc)
            kwargs["metadata"] = {
                "Title": stem,
                "Author": "P4P research project",
                "Creator": "P4P Phase 3 publication figure builder",
                "CreationDate": date,
                "ModDate": date,
            }
        else:
            kwargs["metadata"] = {
                "Title": stem,
                "Creator": "P4P Phase 3 publication figure builder",
                "Date": "2026-07-13",
            }
        figure.savefig(path, **kwargs)
        paths.append(path.name)
    plt.close(figure)
    return paths


def load_data() -> dict[str, pd.DataFrame]:
    names = (
        "network_manifest.csv",
        "dataset_manifest.csv",
        "hydraulic_generation_diagnostics.csv",
        "failed_hydraulic_generation_diagnostics.csv",
        "calibration_selections.csv",
        "test_results.csv",
        "oracle_diagnostics.csv",
        "candidate_calibration_selections.csv",
        "candidate_results.csv",
        "candidate_oracle_diagnostics.csv",
        "ambiguity_diagnostics.csv",
        "seed_level_summary.csv",
        "pooled_summary.csv",
        "cross_seed_contrasts.csv",
    )
    data = {Path(name).stem: pd.read_csv(EVIDENCE / name) for name in names}
    if len(data["network_manifest"]) != 25 or len(data["dataset_manifest"]) != 40:
        raise ValueError("Unexpected Phase 3 generation denominators")
    return data


def figure_generation_coverage(data: dict[str, pd.DataFrame], output: Path) -> list[str]:
    networks = data["network_manifest"]
    diagnostics = pd.concat(
        [data["hydraulic_generation_diagnostics"], data["failed_hydraulic_generation_diagnostics"]],
        ignore_index=True,
    )
    figure = plt.figure(figsize=(12.0, 6.7), constrained_layout=True)
    grid = figure.add_gridspec(2, 2, height_ratios=(1.0, 1.0))
    ax_map = figure.add_subplot(grid[:, 0])
    ax_count = figure.add_subplot(grid[0, 1])
    ax_solver = figure.add_subplot(grid[1, 1])

    matrix = np.zeros((len(SEEDS), len(SIZES)), dtype=int)
    for row in networks.itertuples(index=False):
        matrix[SEEDS.index(int(row.seed)), SIZES.index(int(row.network_size))] = int(
            row.hydraulic_projection_status == "generated"
        )
    cmap = ListedColormap([VERMILLION, GREEN])
    ax_map.imshow(matrix, aspect="auto", cmap=cmap, norm=BoundaryNorm([-0.5, 0.5, 1.5], cmap.N))
    ax_map.set(
        xticks=np.arange(len(SIZES)),
        xticklabels=[f"n{size}" for size in SIZES],
        yticks=np.arange(len(SEEDS)),
        yticklabels=SEEDS,
        xlabel="Network size",
        ylabel="Independent seed",
    )
    for row in range(len(SEEDS)):
        for column in range(len(SIZES)):
            ax_map.text(
                column,
                row,
                "Complete" if matrix[row, column] else "Failed",
                ha="center",
                va="center",
                color="white",
                fontsize=8,
                fontweight="bold",
            )
    ax_map.set_title("Hydraulic generation status")
    ax_map.set_xticks(np.arange(-0.5, len(SIZES), 1), minor=True)
    ax_map.set_yticks(np.arange(-0.5, len(SEEDS), 1), minor=True)
    ax_map.grid(which="minor", color="white", linewidth=1.2)
    ax_map.tick_params(which="minor", bottom=False, left=False)
    ax_map.legend(
        handles=[Patch(facecolor=GREEN, label="Complete"), Patch(facecolor=VERMILLION, label="Failed")],
        frameon=False,
        ncol=2,
        loc="upper center",
        bbox_to_anchor=(0.5, -0.08),
    )
    panel_label(ax_map, "A")

    generated = networks.assign(success=networks["hydraulic_projection_status"].eq("generated")).groupby("seed")[
        "success"
    ].sum().reindex(SEEDS)
    expected = pd.Series(5, index=SEEDS)
    x = np.arange(len(SEEDS))
    ax_count.bar(x, generated, color=GREEN, label="Generated")
    ax_count.bar(x, expected - generated, bottom=generated, color=VERMILLION, label="Failed")
    ax_count.set(xticks=x, xticklabels=[str(seed)[-2:] for seed in SEEDS], ylim=(0, 5.5), ylabel="Networks per seed")
    ax_count.set_xlabel("Seed suffix")
    ax_count.set_title("Network denominator")
    ax_count.legend(frameon=False, ncol=2)
    finish_axis(ax_count)
    panel_label(ax_count, "B")

    baseline = diagnostics[diagnostics["attempt"].str.startswith("baseline")].copy()
    rates = baseline.groupby(["network_size", "attempt"])["converged"].mean().unstack().reindex(SIZES)
    ax_solver.plot(SIZES, rates.get("baseline_zero_start") * 100, marker="o", color=CHARCOAL, label="Zero start")
    ax_solver.plot(
        SIZES,
        rates.get("baseline_flow_derived_start") * 100,
        marker="s",
        color=GREEN,
        label="Flow-derived start",
    )
    ax_solver.set(xticks=SIZES, ylim=(-4, 105), xlabel="Network size", ylabel="Baseline convergence (%)")
    ax_solver.set_title("Baseline initialization")
    ax_solver.legend(frameon=False)
    finish_axis(ax_solver)
    panel_label(ax_solver, "C")
    return save_figure(figure, output, "fig01_generation_coverage")


def forest_axis(axis: plt.Axes, frame: pd.DataFrame, column: str, title: str, xlabel: str, zero: bool = False) -> None:
    y = np.arange(len(frame))[::-1]
    values = frame[column].to_numpy(dtype=float)
    colors = [GREEN if value > 0 else VERMILLION for value in values]
    axis.scatter(values, y, color=colors, s=45, zorder=3)
    if zero:
        axis.axvline(0, color=CHARCOAL, linewidth=1.0)
    axis.set(yticks=y, yticklabels=frame["seed"].astype(str), xlabel=xlabel)
    axis.set_title(title)
    finish_axis(axis)


def figure_cross_seed_contrasts(data: dict[str, pd.DataFrame], output: Path) -> list[str]:
    contrasts = data["cross_seed_contrasts"].sort_values("seed")
    pooled = data["pooled_summary"]
    figure, axes = plt.subplots(1, 3, figsize=(12.0, 4.6), constrained_layout=True)
    forest_axis(
        axes[0],
        contrasts,
        "residual_minus_graph_mean_distance",
        "Residual-minimum minus graph-primary",
        "Mean graph-distance difference (hops)",
        zero=True,
    )
    row = pooled[
        pooled["evidence_type"].eq("cross_seed_contrast")
        & pooled["metric"].eq("residual_minus_graph_mean_distance")
    ].iloc[0]
    axes[0].errorbar(
        float(row["estimate"]),
        -1,
        xerr=[[float(row["estimate"] - row["ci_low"])], [float(row["ci_high"] - row["estimate"])]],
        fmt="D",
        color=BLUE,
        capsize=3,
    )
    axes[0].set_yticks(list(axes[0].get_yticks()) + [-1], list(contrasts["seed"].astype(str)) + ["Pooled"])
    panel_label(axes[0], "A")

    forest_axis(
        axes[1],
        contrasts,
        "test_to_oracle_gap",
        "Test-to-oracle gap",
        "Mean graph-distance gap (hops)",
        zero=True,
    )
    panel_label(axes[1], "B")
    forest_axis(
        axes[2],
        contrasts,
        "residual_localisation_spearman",
        "Residual–localisation association",
        "Spearman correlation",
        zero=True,
    )
    panel_label(axes[2], "C")
    return save_figure(figure, output, "fig02_cross_seed_contrasts")


def figure_policy_performance(data: dict[str, pd.DataFrame], output: Path) -> list[str]:
    seed = data["seed_level_summary"]
    seed = seed[seed["evidence_type"].eq("parameter_policy")]
    methods = ("residual_minimum", "graph_primary", "l_curve")
    labels = {"residual_minimum": "Residual-minimum", "graph_primary": "Graph-primary", "l_curve": "L-curve"}
    colors = {"residual_minimum": BLUE, "graph_primary": GREEN, "l_curve": ORANGE}
    figure, axes = plt.subplots(1, 3, figsize=(12.0, 4.5), constrained_layout=True)
    specifications = (
        ("mean_graph_distance", "Mean graph distance", "Hops"),
        ("within_2_hop_success", "Within-2-hop success", "Success (%)"),
        ("top_5_complete_support", "Top-5 complete support", "Recovery (%)"),
    )
    for axis, (metric, title, ylabel) in zip(axes, specifications, strict=True):
        for method in methods:
            part = seed[seed["group"].eq(method)].sort_values("seed")
            values = part[metric].to_numpy(dtype=float)
            if "success" in metric or "support" in metric:
                values = values * 100
            axis.plot(np.arange(len(part)), values, marker="o", color=colors[method], label=labels[method])
        axis.set(xticks=np.arange(len(SEEDS)), xticklabels=[str(value)[-2:] for value in SEEDS], xlabel="Seed suffix", ylabel=ylabel)
        axis.set_title(title)
        finish_axis(axis)
    axes[0].legend(frameon=False)
    for index, axis in enumerate(axes):
        panel_label(axis, chr(ord("A") + index))
    return save_figure(figure, output, "fig03_policy_performance")


def figure_candidate_transfer(data: dict[str, pd.DataFrame], output: Path) -> list[str]:
    calibration = data["candidate_calibration_selections"]
    seed = data["seed_level_summary"]
    seed = seed[seed["evidence_type"].eq("candidate_policy")]
    figure, axes = plt.subplots(2, 2, figsize=(11.8, 7.0), constrained_layout=True)
    targets = (0.8, 0.9)
    x = np.arange(len(SEEDS))
    width = 0.34
    for offset, target in enumerate(targets):
        feasible = (
            calibration[calibration["target_coverage"].eq(target)]
            .groupby("seed")["status"]
            .apply(lambda values: int(values.eq("target_achieved").sum()))
            .reindex(SEEDS, fill_value=0)
        )
        axes[0, 0].bar(x + (offset - 0.5) * width, feasible, width, label=f"Target {target:.1f}")
    axes[0, 0].set(xticks=x, xticklabels=[str(value)[-2:] for value in SEEDS], xlabel="Seed suffix", ylabel="Feasible policies")
    axes[0, 0].set_title("Calibration feasibility")
    axes[0, 0].legend(frameon=False)
    finish_axis(axes[0, 0])

    for target, color in (("target_0.8", BLUE), ("target_0.9", PURPLE)):
        part = seed[seed["group"].eq(target)].sort_values("seed")
        axes[0, 1].plot(x, part["complete_support_coverage"] * 100, marker="o", color=color, label=target.replace("target_", "Target "))
        axes[1, 0].plot(x, part["mean_candidate_count"], marker="o", color=color, label=target.replace("target_", "Target "))
        axes[1, 1].plot(x, part["target_transfer_rate"] * 100, marker="o", color=color, label=target.replace("target_", "Target "))
    axes[0, 1].set_title("Untouched-test coverage")
    axes[0, 1].set_ylabel("Complete-support coverage (%)")
    axes[1, 0].set_title("Inspection burden")
    axes[1, 0].set_ylabel("Mean candidate count")
    axes[1, 1].set_title("Target transfer")
    axes[1, 1].set_ylabel("Policies meeting target on test (%)")
    for axis in (axes[0, 1], axes[1, 0], axes[1, 1]):
        axis.set(xticks=x, xticklabels=[str(value)[-2:] for value in SEEDS], xlabel="Seed suffix")
        axis.legend(frameon=False)
        finish_axis(axis)
    for index, axis in enumerate(axes.flat):
        panel_label(axis, chr(ord("A") + index))
    return save_figure(figure, output, "fig04_candidate_transfer")


def figure_ambiguity(data: dict[str, pd.DataFrame], output: Path) -> list[str]:
    ambiguity = data["ambiguity_diagnostics"]
    figure, axes = plt.subplots(1, 3, figsize=(12.0, 4.5), constrained_layout=True)
    size_colors = {45: BLUE, 60: GREEN, 75: ORANGE}
    for size, part in ambiguity.groupby("network_size", sort=True):
        color = size_colors[int(size)]
        axes[0].scatter(part["sensor_count"], part["rank"] / part["matrix_columns"], color=color, label=f"n{int(size)}", alpha=0.8)
        axes[1].scatter(part["sensor_count"], part["median_abs_column_correlation"], color=color, label=f"n{int(size)}", alpha=0.8)
        axes[2].scatter(part["sensor_count"], part["mean_ambiguity_family_size_098"], color=color, label=f"n{int(size)}", alpha=0.8)
    axes[0].set(title="Rank fraction", xlabel="Sensor count", ylabel="Rank / columns")
    axes[1].set(title="Column correlation", xlabel="Sensor count", ylabel="Median absolute correlation")
    axes[2].set(title="Ambiguity-family size", xlabel="Sensor count", ylabel="Mean nodes at |r| ≥ 0.98")
    axes[0].legend(frameon=False)
    for index, axis in enumerate(axes):
        finish_axis(axis)
        panel_label(axis, chr(ord("A") + index))
    return save_figure(figure, output, "fig05_sensitivity_ambiguity")


def write_guide(output: Path) -> None:
    text = """# Phase 3 publication figure guide

All plot titles are deliberately neutral. Interpretive statements belong in
captions and the Phase 3 readout.

## Figure 1 — Generation coverage

Shows every expected seed/size hydraulic attempt, the retained denominator by
seed, and zero-start versus flow-derived baseline convergence. The complete
absence of n100/n150 sensitivity matrices bounds all inverse conclusions.

## Figure 2 — Cross-seed contrasts

Forest-style seed display for residual-minimum minus graph-primary graph
distance, the test-to-oracle gap, and residual–localisation association. Positive
panel-A values favour graph-primary. The frozen transfer classification is
`not_consistent`.

## Figure 3 — Parameter-policy performance

Seed-level graph distance, within-2-hop success, and Top-5 complete-support
recovery. Residual-minimum has slightly lower pooled mean distance, while
graph-primary improves the latter two metrics.

## Figure 4 — Candidate transfer

Calibration feasibility, untouched-test coverage, inspection burden, and the
fraction of feasible calibration policies that retain their target on test.
Missing points represent no calibration-feasible policy, not removed tests.

## Figure 5 — Sensitivity ambiguity

Rank fraction, median absolute column correlation, and 0.98 ambiguity-family
size for every generated configuration. High correlation and large families
show why Top-k and candidate burden remain necessary context.

## Recommended use

Use Figures 1 and 2 in the main report to establish the evidence boundary and
cross-seed result. Use Figures 3 and 4 for localisation and candidate-policy
findings. Figure 5 is suitable for methods or supplementary material.
"""
    (output.parent / "FIGURE_GUIDE.md").write_text(text, encoding="utf-8")


def build(output: Path) -> dict[str, Any]:
    if output.exists() and any(output.iterdir()):
        raise FileExistsError(f"Refusing to overwrite non-empty Phase 3 figure directory: {output}")
    output.mkdir(parents=True, exist_ok=True)
    configure_style()
    data = load_data()
    figures = {
        "fig01_generation_coverage": figure_generation_coverage(data, output),
        "fig02_cross_seed_contrasts": figure_cross_seed_contrasts(data, output),
        "fig03_policy_performance": figure_policy_performance(data, output),
        "fig04_candidate_transfer": figure_candidate_transfer(data, output),
        "fig05_sensitivity_ambiguity": figure_ambiguity(data, output),
    }
    write_guide(output)
    sources = sorted(path for path in EVIDENCE.glob("*.csv")) + sorted(path for path in EVIDENCE.glob("*.json"))
    manifest = {
        "figure_suite": "phase3_publication_figures_v1",
        "formats": {"png": "450 dpi", "pdf": "vector", "svg": "vector with editable text"},
        "figures": figures,
        "source_sha256": {path.name: hashlib.sha256(path.read_bytes()).hexdigest() for path in sources},
        "claim_boundary": (
            "Partial cross-seed evidence conditional on successful n45-n75 hydraulic generation; no n100/n150 "
            "cross-seed inverse, field, SCADA, or operational generalisation claim."
        ),
    }
    (output.parent / "figure_manifest.json").write_text(
        json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    return manifest


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--evidence-dir", type=Path, default=EVIDENCE)
    return parser.parse_args()


def main() -> None:
    global EVIDENCE
    args = parse_args()
    EVIDENCE = args.evidence_dir if args.evidence_dir.is_absolute() else ROOT / args.evidence_dir
    output = args.output_dir if args.output_dir.is_absolute() else ROOT / args.output_dir
    manifest = build(output)
    print(json.dumps({"figure_count": len(manifest["figures"]), "output": str(output)}, sort_keys=True))


if __name__ == "__main__":
    main()
