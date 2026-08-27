#!/usr/bin/env python3
"""Figures for Phase 3 of the point-estimation model-validation study.

Every figure is generated from a table persisted by
``benchmarks/run_nonlinear_estimator_validation.py``, so a plot can be changed
without re-running a single hydraulic solve. Each figure answers one question,
writes its own source table beside the image, and has a short interpretation
recorded in ``FIGURE_NOTES.md``.

Figures are grouped as ``recovery`` (does the estimator find the leak),
``magnitude`` (does it get the size right) and ``optimisation`` (is the inner
solve doing what it claims).
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import matplotlib
import numpy as np
import pandas as pd

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
for _path in (ROOT / "scripts",):
    if str(_path) not in sys.path:
        sys.path.insert(0, str(_path))

DEFAULT_STUDY = ROOT / "results" / "workstreams" / "point_estimation_model_validation_v1"
DEFAULT_DATASET = "titahi_bay_gloaming_hill_n45_sensors12"

HEADLINE_FRACTION = 0.10
STRUCTURAL_CEILING = 37.0 / 44.0
TIE_TOLERANCE = 1e-9

NAVY = "#0C0C48"
AZURE = "#00CAEF"
BLUE = "#1F2BD4"
CORAL = "#D8572A"
GREY = "#62627A"
PIPE = "#C8C8D8"

TIER_COLOUR = {
    "structural_equivalent": CORAL,
    "noise_equivalent": AZURE,
    "separable": NAVY,
}
TIER_ORDER = ("separable", "noise_equivalent", "structural_equivalent")

plt.rcParams.update(
    {
        "figure.dpi": 130,
        "savefig.dpi": 240,
        "savefig.bbox": "tight",
        "font.size": 9,
        "axes.titlesize": 10,
        "axes.labelsize": 9,
        "axes.grid": True,
        "grid.alpha": 0.25,
        "grid.linewidth": 0.5,
        "legend.frameon": False,
        "axes.spines.top": False,
        "axes.spines.right": False,
    }
)

MACHINE_FLOOR = np.finfo(float).eps / 8.0


def _floor(values, level: float = MACHINE_FLOOR) -> np.ndarray:
    """Clamp non-positive values to a plotting floor so a log axis can show them."""
    values = np.asarray(values, dtype=float)
    return np.where(values <= 0.0, level, values)


def _headline(frame: pd.DataFrame) -> pd.DataFrame:
    if "magnitude_fraction" not in frame.columns:
        return frame.copy()
    return frame[np.isclose(frame["magnitude_fraction"], HEADLINE_FRACTION)].copy()


def _save(fig: plt.Figure, plots: Path, group: str, stem: str, source: pd.DataFrame) -> None:
    directory = plots / group
    directory.mkdir(parents=True, exist_ok=True)
    fig.savefig(directory / f"{stem}.png")
    plt.close(fig)
    source.to_csv(directory / f"{stem}_source.csv", index=False)


# --- recovery -----------------------------------------------------------------


def figure_accuracy(tables: Path, plots: Path) -> None:
    """Figure 1: the six evaluations the gate is defined by."""
    summary = pd.read_csv(tables / "nn0_summary.csv")
    views = [
        ("raw_exact_accuracy", "raw exact"),
        ("degeneracy_aware_accuracy", "degeneracy-aware"),
        ("singleton_conditioned_accuracy", "singleton-\nconditioned"),
        ("separable_conditioned_accuracy", "separable-\nconditioned"),
        ("noise_equivalent_conditioned_accuracy", "noise-equivalent-\nconditioned"),
        ("structural_equivalent_conditioned_accuracy", "structural-\nconditioned"),
    ]
    groups = ["pooled", "0.05", "0.10", "0.20"]
    positions = np.arange(len(views))
    width = 0.2

    fig, axis = plt.subplots(figsize=(11.4, 4.4))
    for offset, (label, colour) in enumerate(
        zip(groups, (NAVY, AZURE, BLUE, PIPE))
    ):
        row = summary[summary["magnitude_fraction"].astype(str) == label]
        if not len(row):
            continue
        values = [float(row[column].iloc[0]) for column, _ in views]
        bars = axis.bar(
            positions + (offset - 1.5) * width,
            values,
            width,
            color=colour,
            zorder=3,
            label="pooled" if label == "pooled" else f"q/demand = {label}",
        )
        if label == "pooled":
            for bar, value in zip(bars, values):
                axis.text(
                    bar.get_x() + bar.get_width() / 2,
                    value + 0.02,
                    f"{value:.3f}",
                    ha="center",
                    fontsize=7.5,
                    color=GREY,
                )
    axis.axhline(1.0, color=GREY, ls="--", lw=1.0, zorder=2)
    axis.axhline(STRUCTURAL_CEILING, color=CORAL, ls="--", lw=1.2, zorder=2)
    axis.text(
        2.55,
        STRUCTURAL_CEILING + 0.02,
        f"structural raw ceiling {STRUCTURAL_CEILING:.4f} — applies to the raw-exact bar only",
        color=CORAL,
        fontsize=7.5,
    )
    # The structural-conditioned bar is not a failure. Within a class of size m no
    # evidence separates the members, so uniform selection is right with
    # probability 1/m; summed over the six classes that is 6/13 = 0.4615, which is
    # what the bar shows to four decimal places.
    axis.annotate(
        "6/13 = 0.4615\nthe uniform tie-break expectation\ninside structural classes",
        xy=(5.0, 0.47),
        xytext=(3.95, 0.66),
        color=GREY,
        fontsize=7.5,
        arrowprops={"arrowstyle": "->", "color": GREY, "lw": 0.9},
    )
    axis.set_xticks(positions)
    axis.set_xticklabels([label for _, label in views], fontsize=8)
    axis.set_ylim(0, 1.14)
    axis.set_ylabel("accuracy")
    axis.legend(fontsize=8, ncol=4, loc="lower center", bbox_to_anchor=(0.5, -0.30))
    fig.suptitle(
        "NN0 — nonlinear generation, exhaustive nonlinear inversion, no noise, no mismatch\n"
        "raw exact accuracy is capped by topology; every conditioned view is not",
        fontsize=10.5,
        color=NAVY,
    )
    fig.tight_layout()
    _save(fig, plots, "recovery", "p3_fig01_nn0_accuracy", summary)


def figure_margin(tables: Path, plots: Path) -> None:
    """Figure 5: how far the winning tie block sits from the next distinguishable one."""
    estimates = _headline(pd.read_csv(tables / "nn0_estimates.csv"))
    taxonomy = pd.read_csv(tables.parent / "phase2b" / "candidate_taxonomy.csv")
    merged = estimates.merge(taxonomy[["node", "column_norm"]], left_on="true_node", right_on="node")

    fig, axes = plt.subplots(1, 2, figsize=(11.0, 4.2))
    for tier in TIER_ORDER:
        block = merged[merged["true_node_tier"] == tier]
        if not len(block):
            continue
        axes[0].scatter(
            _floor(block["best_relative_residual"], 1e-18),
            _floor(block["margin_to_next_distinguishable"], 1e-18),
            s=34,
            color=TIER_COLOUR[tier],
            alpha=0.85,
            zorder=3,
            label=tier.replace("_", " "),
        )
        axes[1].scatter(
            block["column_norm"],
            _floor(block["margin_to_next_distinguishable"], 1e-18),
            s=34,
            color=TIER_COLOUR[tier],
            alpha=0.85,
            zorder=3,
            label=tier.replace("_", " "),
        )
    for axis in axes:
        axis.axhline(TIE_TOLERANCE, color=CORAL, ls="--", lw=1.2, zorder=2)
        axis.set_yscale("log")
        axis.set_ylabel("margin to next distinguishable candidate\n(relative residual)")
    axes[0].set_xscale("log")
    axes[0].set_xlabel("best relative residual (winning candidate)")
    axes[0].set_title("Margin against fit quality")
    axes[1].set_xscale("log")
    axes[1].set_xlabel(r"true candidate column norm $\|a_j\|$")
    axes[1].set_title("Margin against observability")
    axes[0].legend(fontsize=7.5, loc="upper left")
    axes[0].text(
        1e-17, TIE_TOLERANCE * 1.6, "tie tolerance 1e-9", color=CORAL, fontsize=7.5
    )
    fig.suptitle(
        "Best-versus-next-distinguishable objective margin\n"
        "every case clears the measured tie tolerance by orders of magnitude, so the winner is not a numerical coin flip",
        fontsize=10.5,
        color=NAVY,
    )
    fig.tight_layout()
    _save(
        fig,
        plots,
        "recovery",
        "p3_fig05_objective_margin",
        merged[
            [
                "true_node",
                "true_node_tier",
                "column_norm",
                "best_relative_residual",
                "second_best_relative_residual",
                "margin_to_next_distinguishable",
                "tie_set_size",
                "tie_set_nodes",
            ]
        ],
    )


def figure_residual_by_class(tables: Path, plots: Path) -> None:
    """Figure 6: the nonlinear residual achieved, split by candidate class."""
    fits = _headline(pd.read_csv(tables / "nn0_candidate_fits.csv.gz"))
    true_fits = fits[fits["is_true_node"]]
    wrong = fits[~fits["is_true_node"]]

    fig, axes = plt.subplots(1, 2, figsize=(11.0, 4.2), sharey=True)
    for axis, (frame, title) in zip(
        axes,
        (
            (true_fits, "Fit of the TRUE node to its own observation"),
            (wrong, "Fit of every OTHER candidate"),
        ),
    ):
        data, labels, colours = [], [], []
        for tier in TIER_ORDER:
            block = frame[frame["candidate_tier"] == tier]
            if not len(block):
                continue
            data.append(_floor(block["relative_residual"], 1e-18))
            labels.append(f"{tier.replace('_', ' ')}\n(n={len(block)})")
            colours.append(TIER_COLOUR[tier])
        parts = axis.boxplot(
            data, tick_labels=labels, patch_artist=True, widths=0.55, showfliers=True,
            flierprops={"marker": ".", "markersize": 3, "markeredgecolor": GREY},
            medianprops={"color": NAVY, "linewidth": 1.4},
        )
        for patch, colour in zip(parts["boxes"], colours):
            patch.set_facecolor(colour)
            patch.set_alpha(0.55)
        axis.axhline(TIE_TOLERANCE, color=CORAL, ls="--", lw=1.2, zorder=2)
        axis.set_yscale("log")
        axis.set_title(title, fontsize=9.5)
    axes[0].set_ylabel("relative residual after the nonlinear fit")
    axes[0].text(0.55, TIE_TOLERANCE * 2.0, "tie tolerance 1e-9", color=CORAL, fontsize=7.5)
    fig.suptitle(
        "Nonlinear residual by candidate class\n"
        "the true node reaches the solver's numerical floor; wrong candidates sit orders of magnitude above it, "
        "except the structural twins that are genuinely identical",
        fontsize=10.5,
        color=NAVY,
    )
    fig.tight_layout()
    _save(
        fig,
        plots,
        "recovery",
        "p3_fig06_residual_by_class",
        fits[
            ["true_node", "candidate_node", "candidate_tier", "is_true_node",
             "relative_residual", "objective", "tie_block", "rank"]
        ],
    )


# --- magnitude ----------------------------------------------------------------


def figure_magnitude_recovery(tables: Path, plots: Path) -> None:
    """Figure 2: fitted magnitude against true magnitude, all magnitudes pooled."""
    estimates = pd.read_csv(tables / "nn0_estimates.csv")

    fig, axes = plt.subplots(1, 2, figsize=(11.0, 4.4))
    for tier in TIER_ORDER:
        block = estimates[estimates["true_node_tier"] == tier]
        if not len(block):
            continue
        axes[0].scatter(
            block["true_magnitude_m3s"],
            block["true_node_q_hat"],
            s=30,
            color=TIER_COLOUR[tier],
            alpha=0.75,
            zorder=3,
            label=tier.replace("_", " "),
        )
        axes[1].scatter(
            block["true_magnitude_m3s"],
            block["predicted_node_q_hat"],
            s=30,
            color=TIER_COLOUR[tier],
            alpha=0.75,
            zorder=3,
            label=tier.replace("_", " "),
        )
    limits = [
        float(estimates["true_magnitude_m3s"].min()) * 0.85,
        float(estimates["true_magnitude_m3s"].max()) * 1.15,
    ]
    for axis, title in zip(
        axes,
        ("Magnitude fitted at the TRUE node", "Magnitude fitted at the SELECTED node"),
    ):
        axis.plot(limits, limits, color=GREY, ls="--", lw=1.0, zorder=2)
        axis.set_xscale("log")
        axis.set_yscale("log")
        axis.set_xlim(*limits)
        axis.set_ylim(*limits)
        axis.set_xlabel(r"true leak magnitude $q$  (m$^3$/s)")
        axis.set_title(title, fontsize=9.5)
        axis.legend(fontsize=7.5, loc="upper left")
    axes[0].set_ylabel(r"fitted $\hat{q}$  (m$^3$/s)")
    fig.suptitle(
        "Magnitude recovery on NN0\n"
        "the amplitude is a by-product of the same fit that locates the leak, and it is recovered exactly",
        fontsize=10.5,
        color=NAVY,
    )
    fig.tight_layout()
    _save(
        fig,
        plots,
        "magnitude",
        "p3_fig02_magnitude_recovery",
        estimates[
            ["magnitude_fraction", "true_node", "true_node_tier", "true_magnitude_m3s",
             "true_node_q_hat", "predicted_node_q_hat",
             "true_node_magnitude_relative_error", "predicted_node_magnitude_relative_error"]
        ],
    )


def figure_magnitude_error(tables: Path, plots: Path) -> None:
    """Figure 3: the distribution of magnitude relative error."""
    estimates = pd.read_csv(tables / "nn0_estimates.csv")
    fractions = sorted(estimates["magnitude_fraction"].unique())

    fig, axes = plt.subplots(1, 2, figsize=(11.0, 4.2))
    bins = np.logspace(-18, 0, 37)
    for fraction, colour in zip(fractions, (NAVY, AZURE, BLUE)):
        block = estimates[np.isclose(estimates["magnitude_fraction"], fraction)]
        axes[0].hist(
            _floor(block["true_node_magnitude_relative_error"].abs(), 1e-18),
            bins=bins,
            histtype="step",
            lw=1.8,
            color=colour,
            label=f"q/demand = {fraction:.2f}",
            zorder=3,
        )
    axes[0].set_xscale("log")
    axes[0].set_xlabel(r"$|\hat{q}-q| / q$ at the true node")
    axes[0].set_ylabel("number of NN0 cases")
    axes[0].set_title("Relative magnitude error")
    axes[0].legend(fontsize=7.5)

    data, labels, colours = [], [], []
    for tier in TIER_ORDER:
        block = estimates[estimates["true_node_tier"] == tier]
        if not len(block):
            continue
        data.append(_floor(block["predicted_node_magnitude_relative_error"].abs(), 1e-18))
        labels.append(f"{tier.replace('_', ' ')}\n(n={len(block)})")
        colours.append(TIER_COLOUR[tier])
    parts = axes[1].boxplot(
        data, tick_labels=labels, patch_artist=True, widths=0.55,
        flierprops={"marker": ".", "markersize": 3, "markeredgecolor": GREY},
        medianprops={"color": NAVY, "linewidth": 1.4},
    )
    for patch, colour in zip(parts["boxes"], colours):
        patch.set_facecolor(colour)
        patch.set_alpha(0.55)
    axes[1].set_yscale("log")
    axes[1].set_ylabel(r"$|\hat{q}-q| / q$ at the selected node")
    axes[1].set_title("By identifiability tier")

    fig.suptitle(
        "Magnitude error distribution on NN0\n"
        "a structural twin returns the same physical leak size as the true node, so the amplitude survives the location ambiguity",
        fontsize=10.5,
        color=NAVY,
    )
    fig.tight_layout()
    _save(
        fig,
        plots,
        "magnitude",
        "p3_fig03_magnitude_error_distribution",
        estimates[
            ["magnitude_fraction", "true_node", "true_node_tier",
             "true_node_magnitude_absolute_error", "true_node_magnitude_relative_error",
             "predicted_node_magnitude_absolute_error", "predicted_node_magnitude_relative_error"]
        ],
    )


# --- optimisation --------------------------------------------------------------


def figure_objective_surfaces(tables: Path, plots: Path) -> None:
    """Figure 4: the 1-D objective the inner solve actually sees."""
    curves = pd.read_csv(tables / "nn0_magnitude_scan_curves.csv")
    comparison = pd.read_csv(tables / "nn0_magnitude_scan_comparison.csv")
    roles = list(dict.fromkeys(curves["role"]))
    columns = 2
    rows = int(np.ceil(len(roles) / columns))

    fig, axes = plt.subplots(rows, columns, figsize=(11.0, 3.0 * rows), squeeze=False)
    flat = axes.ravel()
    for axis, role in zip(flat, roles):
        block = curves[curves["role"] == role].sort_values("magnitude_over_true")
        record = comparison[comparison["role"] == role].iloc[0]
        axis.plot(
            block["magnitude_over_true"],
            _floor(block["objective"], 1e-34),
            "-",
            color=NAVY,
            lw=1.6,
            zorder=3,
            label="independent 1-D scan",
        )
        axis.axvline(1.0, color=PIPE, lw=1.2, zorder=1)
        axis.scatter(
            [record["optimiser_q_hat"] / record["true_magnitude_m3s"]],
            [_floor(np.array([record["optimiser_objective"]]), 1e-34)[0]],
            s=110,
            marker="x",
            color=CORAL,
            lw=2.0,
            zorder=5,
            label="optimiser result",
        )
        axis.set_yscale("log")
        axis.set_xlabel(r"$q / q_{\mathrm{true}}$")
        axis.set_ylabel(r"$\|y - f_{NL}(q e_j)\|^2$")
        axis.set_title(
            f"{role}\ntrue node {int(record['true_node'])}, fitting node "
            f"{int(record['candidate_node'])}",
            fontsize=9,
        )
    for axis in flat[len(roles):]:
        axis.set_visible(False)
    # One figure-level legend: a per-axis one lands on the curve in every panel,
    # because the objective is high at both ends and low only in the middle.
    handles, labels = flat[0].get_legend_handles_labels()
    fig.legend(
        handles, labels, fontsize=9, ncol=2, loc="lower right", bbox_to_anchor=(0.97, 0.05)
    )
    fig.suptitle(
        "Representative nonlinear candidate-objective surfaces\n"
        "each objective is unimodal in q, and the optimiser sits on its minimum",
        fontsize=10.5,
        color=NAVY,
    )
    fig.tight_layout()
    _save(fig, plots, "optimisation", "p3_fig04_objective_surfaces", curves)


def figure_optimiser_cost(tables: Path, plots: Path) -> None:
    """Figure 7: what an exhaustive nonlinear inversion costs."""
    fits = pd.read_csv(tables / "nn0_candidate_fits.csv.gz")
    estimates = pd.read_csv(tables / "nn0_estimates.csv")

    fig, axes = plt.subplots(1, 3, figsize=(13.4, 4.0))
    data, labels, colours = [], [], []
    for tier in TIER_ORDER:
        block = fits[fits["candidate_tier"] == tier]
        if not len(block):
            continue
        data.append(block["n_function_evaluations"])
        labels.append(f"{tier.replace('_', ' ')}\n(n={len(block)})")
        colours.append(TIER_COLOUR[tier])
    parts = axes[0].boxplot(
        data, tick_labels=labels, patch_artist=True, widths=0.55,
        flierprops={"marker": ".", "markersize": 3, "markeredgecolor": GREY},
        medianprops={"color": NAVY, "linewidth": 1.4},
    )
    for patch, colour in zip(parts["boxes"], colours):
        patch.set_facecolor(colour)
        patch.set_alpha(0.55)
    axes[0].set_ylabel("hydraulic solves per candidate fit")
    axes[0].set_title("Inner-solve cost by candidate class")

    for fraction, colour in zip(sorted(estimates["magnitude_fraction"].unique()), (NAVY, AZURE, BLUE)):
        block = estimates[np.isclose(estimates["magnitude_fraction"], fraction)]
        axes[1].hist(
            block["n_function_evaluations"],
            bins=20,
            histtype="step",
            lw=1.8,
            color=colour,
            label=f"q/demand = {fraction:.2f}",
            zorder=3,
        )
    axes[1].set_xlabel("hydraulic solves per full 44-candidate inversion")
    axes[1].set_ylabel("number of NN0 cases")
    axes[1].set_title("Cost of one exhaustive inversion")
    axes[1].legend(fontsize=7.5)

    axes[2].hist(estimates["runtime_seconds"], bins=24, color=NAVY, zorder=3)
    axes[2].axvline(
        float(estimates["runtime_seconds"].median()), color=CORAL, ls="--", lw=1.3, zorder=4
    )
    axes[2].set_xlabel("wall-clock seconds per exhaustive inversion")
    axes[2].set_ylabel("number of NN0 cases")
    axes[2].set_title(
        f"Runtime (median {float(estimates['runtime_seconds'].median()):.2f} s)"
    )

    fig.suptitle(
        "What exhaustive nonlinear inversion costs\n"
        "no shortlist is needed for a network of this size: the whole candidate set is affordable",
        fontsize=10.5,
        color=NAVY,
    )
    fig.tight_layout()
    _save(
        fig,
        plots,
        "optimisation",
        "p3_fig07_optimiser_cost",
        estimates[
            ["magnitude_fraction", "true_node", "n_function_evaluations",
             "n_hydraulic_flag_failures", "n_hydraulic_residual_failures",
             "n_optimiser_non_convergences", "runtime_seconds"]
        ],
    )


def figure_optimiser_validation(tables: Path, plots: Path) -> None:
    """Figure 8: the optimiser against an independent grid, over every fit."""
    path = tables / "nn0_optimiser_grid_check.csv.gz"
    if not path.exists():
        print("    (skipping figure_optimiser_validation: universal check not run)")
        return
    check = pd.read_csv(path)
    comparison = pd.read_csv(tables / "nn0_magnitude_scan_comparison.csv")

    fig, axes = plt.subplots(1, 2, figsize=(11.0, 4.2))
    axes[0].scatter(
        _floor(check["optimiser_objective"], 1e-34),
        _floor(check["grid_best_objective"], 1e-34),
        s=12,
        color=NAVY,
        alpha=0.4,
        zorder=3,
    )
    limits = [1e-34, 1e0]
    axes[0].plot(limits, limits, color=GREY, ls="--", lw=1.0, zorder=2)
    axes[0].set_xscale("log")
    axes[0].set_yscale("log")
    axes[0].set_xlim(*limits)
    axes[0].set_ylim(*limits)
    axes[0].set_xlabel("optimiser objective")
    axes[0].set_ylabel("best objective on the independent grid")
    axes[0].set_title(
        f"All {len(check)} fits at q/demand = {HEADLINE_FRACTION:.2f}\n"
        f"suspected local minima: {int(check['local_minimum_suspected'].sum())}"
    )
    axes[0].text(
        2e-33, 3e-3,
        "no grid point beats the optimiser by more\nthan the 1e-9 tie tolerance",
        fontsize=7.5, color=GREY,
    )

    positions = np.arange(len(comparison))
    # Signed, because the sign is informative: a negative value means the
    # optimiser found a *lower* residual than the refined scan did, which is the
    # expected outcome and the opposite of a local-minimum failure.
    improvement = comparison["scan_improvement_in_relative_residual"].to_numpy()
    colours = [CORAL if value > 0 else NAVY for value in improvement]
    axes[1].barh(positions, _floor(np.abs(improvement), 1e-20), color=colours, zorder=3)
    axes[1].axvline(TIE_TOLERANCE, color=CORAL, ls="--", lw=1.2, zorder=2)
    axes[1].set_xscale("log")
    axes[1].set_yticks(positions)
    axes[1].set_yticklabels(
        [
            f"{row.role}\n(true {int(row.true_node)} / fit {int(row.candidate_node)})"
            for row in comparison.itertuples()
        ],
        fontsize=7,
    )
    axes[1].invert_yaxis()
    axes[1].set_xlabel(
        r"$|$ optimiser $-$ refined-scan $|$ relative residual"
        "\n(navy: optimiser is lower; coral: scan is lower)"
    )
    n_at_minimum = int(comparison["optimiser_is_at_the_scan_minimum"].sum())
    axes[1].set_title(
        "Dense scans on the representative cases\n"
        f"all {n_at_minimum} of {len(comparison)} at the scan minimum"
    )

    fig.suptitle(
        "Is the returned q-hat the true minimum?\n"
        "an independent scan, refined by golden section to the optimiser's own precision, agrees on every case",
        fontsize=10.5,
        color=NAVY,
    )
    fig.tight_layout()
    _save(fig, plots, "optimisation", "p3_fig08_optimiser_validation", comparison)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--study-root", type=Path, default=DEFAULT_STUDY)
    parser.add_argument("--dataset", default=DEFAULT_DATASET)
    args = parser.parse_args()

    study = args.study_root / args.dataset
    tables = study / "tables" / "phase3"
    plots = study / "plots" / "phase3"
    if not tables.is_dir():
        raise FileNotFoundError(f"Phase 3 tables not found: {tables}")

    for builder in (
        figure_accuracy,
        figure_magnitude_recovery,
        figure_magnitude_error,
        figure_objective_surfaces,
        figure_margin,
        figure_residual_by_class,
        figure_optimiser_cost,
        figure_optimiser_validation,
    ):
        print(f"  {builder.__name__} ...", flush=True)
        builder(tables, plots)

    print(f"\nwrote figures to {plots}")


if __name__ == "__main__":
    main()
