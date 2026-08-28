#!/usr/bin/env python3
"""Figures for Phases 6/7 of the point-estimation model-validation study.

Every figure is generated from a table persisted by
``benchmarks/analyse_point_estimation_matrix.py`` or
``benchmarks/run_error_decomposition_validated_jacobian.py``, so a plot can be
changed without re-reading the raw rows or re-running a hydraulic solve. Each
figure answers one question, writes its own source table beside the image, and
has a short interpretation recorded in ``FIGURE_NOTES.md``.

Style follows the Phase 1-3 figures of this workstream rather than the newer
repository-wide figure module, so the whole study reads as one suite.

Groups, matching the brief's sections:

``individual_linear_estimators``  one figure per linear estimator, across the four
                                  linear-inversion cells (22A)
``linear_comparison``             all linear estimators, one figure per metric (22B)
``nonlinear_comparison``          the controlled one-sparse comparison (22C)
``overall_matrix``                the eight-cell map (22D)
``error_decomposition``           the paired deltas (22E)
``candidate_tiers``               performance by identifiability mechanism (22F)
``observability``                 response magnitude against the noise scale (22G)
``scaling``                       NNLS raw versus unit columns (22H)
``historical_compatibility``      legacy versus validated Jacobian (22I)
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
from matplotlib.colors import LinearSegmentedColormap  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
for _path in (ROOT / "scripts",):
    if str(_path) not in sys.path:
        sys.path.insert(0, str(_path))

DEFAULT_STUDY = ROOT / "results" / "workstreams" / "point_estimation_model_validation_v1"
DEFAULT_DATASET = "titahi_bay_gloaming_hill_n45_sensors12"

STRUCTURAL_CEILING = 37.0 / 44.0

NAVY = "#0C0C48"
AZURE = "#00CAEF"
BLUE = "#1F2BD4"
CORAL = "#D8572A"
GREY = "#62627A"
PIPE = "#C8C8D8"
MAHINA = "#A5AAEE"

SEQUENTIAL = LinearSegmentedColormap.from_list("p4p_seq", ["#FFFFFF", AZURE, NAVY])
DIVERGING = LinearSegmentedColormap.from_list("p4p_div", [CORAL, "#FFFFFF", NAVY])

#: The four linear-inversion cells, in the order the story runs: ideal, then one
#: error source at a time, then both.
LINEAR_CELLS = ("LL0", "LLN", "NL0", "NLN")
LINEAR_CELL_LABELS = {
    "LL0": "LL0\nideal\nlinear",
    "LLN": "LLN\n+ noise",
    "NL0": "NL0\n+ nonlinear\ntruth",
    "NLN": "NLN\nboth",
}
ALL_CELLS = ("LL0", "LLN", "LN0", "LNN", "NL0", "NLN", "NN0", "NNN")

METHOD_LABELS = {
    "nearest_signature": "Nearest signature",
    "oracle_ml": "Oracle matched filter",
    "nnls_bvls": "NNLS / BVLS",
    "ridge": "Ridge",
    "lasso": "LASSO",
    "nonlinear_one_sparse": "Nonlinear one-sparse",
}
LINEAR_METHODS = ("nearest_signature", "oracle_ml", "nnls_bvls", "ridge", "lasso")
METHOD_COLOUR = {
    "nearest_signature": NAVY,
    "oracle_ml": CORAL,
    "nnls_bvls": AZURE,
    "ridge": BLUE,
    "lasso": MAHINA,
    "nonlinear_one_sparse": CORAL,
}

TIER_COLOUR = {"structural_equivalent": CORAL, "noise_equivalent": AZURE, "separable": NAVY}
TIER_ORDER = ("separable", "noise_equivalent", "structural_equivalent")
TIER_LABEL = {
    "separable": "Separable (5)",
    "noise_equivalent": "Noise-equivalent (26)",
    "structural_equivalent": "Structural (13)",
}

#: Metric display names and whether higher is better. The direction is carried
#: into every axis label, because half these metrics are errors.
METRICS = {
    "raw_exact_accuracy": ("Exact-node accuracy", True),
    "degeneracy_aware_accuracy": ("Degeneracy-aware accuracy", True),
    "singleton_conditioned_accuracy": ("Singleton-conditioned accuracy", True),
    "separable_conditioned_accuracy": ("Separable-conditioned accuracy", True),
    "noise_equivalent_conditioned_accuracy": ("Noise-equivalent-conditioned accuracy", True),
    "within_2_hop_accuracy": ("Within-2-hop accuracy", True),
    "median_graph_distance": ("Median graph distance (hops)", False),
    "median_true_node_rank": ("Median true-node rank", False),
}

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


def save(figure: plt.Figure, path: Path, source: pd.DataFrame) -> None:
    """Write the image and its machine-readable source table together."""
    path.parent.mkdir(parents=True, exist_ok=True)
    figure.savefig(path)
    plt.close(figure)
    source.to_csv(path.with_name(path.stem + "_source.csv"), index=False)


def axis_label(metric: str) -> str:
    name, higher = METRICS[metric]
    return f"{name}\n({'higher is better' if higher else 'lower is better'})"


def panel_title(metric: str) -> str:
    """Metric name with its direction underneath.

    In a strip of panels the direction cannot go on the y-axis: with independent
    scales every panel needs its own ticks, and a rotated y-label then overlaps
    the neighbouring panel's numbers. Half of these metrics are errors, so the
    direction has to be visible somewhere on every panel.
    """
    name, higher = METRICS[metric]
    return f"{name}\n({'higher is better' if higher else 'lower is better'})"


def pick(summary: pd.DataFrame, population: str = "all_states", grouping: str = "overall") -> pd.DataFrame:
    return summary[(summary["population"] == population) & (summary["grouping"] == grouping)]


# --- 22A: one figure per linear estimator --------------------------------------


def figure_individual_estimators(summary: pd.DataFrame, out: Path) -> None:
    """How does each linear estimator move from the ideal cell to the realistic one?

    One figure per estimator so the reader is never asked to track five lines
    through five panels at once. The ordering of the x axis is the story: the
    ideal matched-linear cell, then noise alone, then linearisation alone, then
    both.
    """
    overall = pick(summary)
    metrics = (
        "raw_exact_accuracy",
        "degeneracy_aware_accuracy",
        "within_2_hop_accuracy",
        "median_graph_distance",
        "median_true_node_rank",
    )
    for method in LINEAR_METHODS:
        rows = overall[(overall["method"] == method) & (overall["cell_id"].isin(LINEAR_CELLS))]
        rows = rows.set_index("cell_id").loc[list(LINEAR_CELLS)].reset_index()
        figure, axes = plt.subplots(1, len(metrics), figsize=(12.4, 3.1))
        for axis, metric in zip(axes, metrics):
            values = rows[metric].to_numpy(dtype=float)
            axis.plot(range(len(LINEAR_CELLS)), values, marker="o", color=METHOD_COLOUR[method], lw=1.8)
            axis.set_xticks(range(len(LINEAR_CELLS)))
            axis.set_xticklabels([LINEAR_CELL_LABELS[c] for c in LINEAR_CELLS], fontsize=7)
            axis.set_title(panel_title(metric), fontsize=8)
            if metric == "raw_exact_accuracy":
                axis.axhline(STRUCTURAL_CEILING, color=GREY, ls="--", lw=0.9)
                axis.text(0.02, STRUCTURAL_CEILING + 0.02, "structural ceiling",
                          fontsize=6.5, color=GREY, transform=axis.get_yaxis_transform())
            if METRICS[metric][1]:
                axis.set_ylim(0, 1.05)
        figure.suptitle(
            f"{METHOD_LABELS[method]}: ideal linear -> noisy -> nonlinear truth -> both",
            fontsize=10.5, y=1.06,
        )
        figure.tight_layout()
        save(figure, out / f"p6_fig01_{method}_progression.png", rows)


# --- 22B: the linear estimators against each other ------------------------------


def figure_linear_comparison(summary: pd.DataFrame, out: Path) -> None:
    """Which linear estimator is best, and does the answer depend on the cell?

    One figure per metric, because forcing six metrics onto shared axes would
    hide that they disagree: the estimator that wins on exact accuracy is not the
    one that wins on median rank.
    """
    overall = pick(summary)
    for metric in (
        "raw_exact_accuracy",
        "degeneracy_aware_accuracy",
        "singleton_conditioned_accuracy",
        "within_2_hop_accuracy",
        "median_graph_distance",
        "median_true_node_rank",
    ):
        rows = overall[overall["cell_id"].isin(LINEAR_CELLS) & overall["method"].isin(LINEAR_METHODS)]
        pivot = rows.pivot_table(index="cell_id", columns="method", values=metric).loc[list(LINEAR_CELLS)]
        figure, axis = plt.subplots(figsize=(6.4, 3.3))
        width = 0.15
        positions = np.arange(len(LINEAR_CELLS))
        for index, method in enumerate(LINEAR_METHODS):
            axis.bar(positions + (index - 2) * width, pivot[method].to_numpy(), width,
                     label=METHOD_LABELS[method], color=METHOD_COLOUR[method])
        if metric == "raw_exact_accuracy":
            axis.axhline(STRUCTURAL_CEILING, color=GREY, ls="--", lw=1.0)
            axis.text(len(LINEAR_CELLS) - 0.45, STRUCTURAL_CEILING + 0.015,
                      "structural ceiling 0.8409", fontsize=7, color=GREY, ha="right")
        axis.set_xticks(positions)
        axis.set_xticklabels([LINEAR_CELL_LABELS[c].replace("\n", " ") for c in LINEAR_CELLS], fontsize=8)
        axis.set_ylabel(axis_label(metric))
        axis.set_title(f"Linear estimators across the four linear-inversion cells: {METRICS[metric][0]}")
        axis.legend(ncol=3, fontsize=7.5, loc="upper right")
        axis.grid(axis="y", alpha=0.25)
        save(figure, out / f"p6_fig02_linear_{metric}.png", pivot.reset_index())


# --- 22C: the central comparison ------------------------------------------------


def figure_one_sparse(one_sparse: pd.DataFrame, out: Path) -> None:
    """Does full nonlinear inversion beat the linear sensitivity approximation?

    The cleanest comparison the study can make. Both estimators assume exactly
    one leak, search all 44 candidates, and optimise the magnitude separately per
    candidate; they see the *identical* observations, and in the noisy arm the
    identical noise vector. The only difference is whether the forward model is
    ``A`` or the hydraulics, so the gap is forward-model fidelity and nothing
    else.
    """
    rows = one_sparse[(one_sparse["population"] == "all_states") & (one_sparse["metric"] != "case_agreement")]
    metrics = ["raw_exact_accuracy", "degeneracy_aware_accuracy", "within_2_hop_accuracy",
               "median_graph_distance", "median_true_node_rank"]
    figure, axes = plt.subplots(1, len(metrics), figsize=(12.4, 3.4))
    for axis, metric in zip(axes, metrics):
        block = rows[rows["metric"] == metric].set_index("regime")
        regimes = [r for r in ("clean", "noisy") if r in block.index]
        positions = np.arange(len(regimes))
        axis.bar(positions - 0.19, block.loc[regimes, "nearest_signature"], 0.36,
                 label="Nearest signature (linear)", color=NAVY)
        axis.bar(positions + 0.19, block.loc[regimes, "nonlinear_one_sparse"], 0.36,
                 label="Nonlinear one-sparse", color=CORAL)
        axis.set_xticks(positions)
        axis.set_xticklabels([f"{r}\n{'NL0 vs NN0' if r == 'clean' else 'NLN vs NNN'}" for r in regimes],
                             fontsize=7.5)
        axis.set_title(panel_title(metric), fontsize=8)
        if METRICS[metric][1]:
            axis.set_ylim(0, 1.12)
        axis.grid(axis="y", alpha=0.25)
    handles, labels = axes[0].get_legend_handles_labels()
    figure.legend(handles, labels, ncol=2, fontsize=8.5, loc="lower center",
                  bbox_to_anchor=(0.5, -0.14))
    figure.suptitle(
        "Linear versus nonlinear one-leak inversion on identical observations",
        fontsize=11, y=1.06,
    )
    figure.tight_layout()
    save(figure, out / "p6_fig03_one_sparse_comparison.png", rows)

    # The paired deltas with their intervals, which is what the claim rests on.
    figure, axis = plt.subplots(figsize=(6.6, 3.2))
    block = rows[rows["metric"].isin(["raw_exact_accuracy", "degeneracy_aware_accuracy"])]
    labels, values, lows, highs, colours = [], [], [], [], []
    for _, row in block.iterrows():
        labels.append(f"{row['regime']}\n{METRICS[row['metric']][0].split()[0]}")
        values.append(row["mean_paired_delta"])
        lows.append(row["mean_paired_delta"] - row["ci_low"])
        highs.append(row["ci_high"] - row["mean_paired_delta"])
        colours.append(NAVY if row["regime"] == "clean" else AZURE)
    positions = np.arange(len(labels))
    axis.bar(positions, values, 0.6, yerr=[lows, highs], color=colours, capsize=3.5,
             error_kw={"ecolor": GREY, "lw": 1.0})
    axis.axhline(0.0, color=GREY, lw=0.9)
    axis.set_xticks(positions)
    axis.set_xticklabels(labels, fontsize=7.5)
    axis.set_ylabel("Nonlinear minus linear\n(positive favours nonlinear inversion)")
    axis.set_title("Paired advantage of nonlinear inversion, 95% bootstrap intervals")
    axis.grid(axis="y", alpha=0.25)
    save(figure, out / "p6_fig04_one_sparse_paired_delta.png", block)


# --- 22D: the eight-cell map -----------------------------------------------------


def figure_matrix_map(summary: pd.DataFrame, out: Path) -> None:
    """The whole experiment on one page, one panel per metric.

    Rows are estimators and columns are cells; the nonlinear estimator only
    exists in the nonlinear-inversion cells and the linear ones only in the
    linear-inversion cells, so the blank blocks are the design rather than
    missing data.
    """
    overall = pick(summary)
    order = list(LINEAR_METHODS) + ["nonlinear_one_sparse"]
    for metric in ("raw_exact_accuracy", "degeneracy_aware_accuracy",
                   "within_2_hop_accuracy", "median_graph_distance"):
        grid = overall.pivot_table(index="method", columns="cell_id", values=metric)
        grid = grid.reindex(index=order, columns=list(ALL_CELLS))
        figure, axis = plt.subplots(figsize=(7.6, 3.1))
        higher = METRICS[metric][1]
        image = axis.imshow(grid.to_numpy(dtype=float), cmap=SEQUENTIAL if higher else SEQUENTIAL.reversed(),
                            aspect="auto", vmin=0.0,
                            vmax=1.0 if higher else float(np.nanmax(grid.to_numpy(dtype=float))))
        for i in range(grid.shape[0]):
            for j in range(grid.shape[1]):
                value = grid.to_numpy(dtype=float)[i, j]
                if np.isnan(value):
                    axis.text(j, i, "-", ha="center", va="center", color=PIPE, fontsize=8)
                    continue
                span = 1.0 if higher else max(float(np.nanmax(grid.to_numpy(dtype=float))), 1e-9)
                axis.text(j, i, f"{value:.3f}", ha="center", va="center", fontsize=7,
                          color="white" if value / span > 0.55 else NAVY)
        axis.set_xticks(range(len(ALL_CELLS)))
        axis.set_xticklabels(ALL_CELLS)
        axis.set_yticks(range(len(order)))
        axis.set_yticklabels([METHOD_LABELS[m] for m in order], fontsize=8)
        title = f"Eight-cell map: {METRICS[metric][0]} ({'higher' if higher else 'lower'} is better)"
        if metric == "raw_exact_accuracy":
            title += f"   |   structural ceiling {STRUCTURAL_CEILING:.4f}"
        axis.set_title(title)
        axis.grid(False)
        # Separate the noise-free cells from the noisy ones.
        for boundary in (1.5, 3.5, 5.5):
            axis.axvline(boundary, color=PIPE, lw=1.0)
        figure.colorbar(image, ax=axis, fraction=0.025, pad=0.02)
        save(figure, out / f"p6_fig05_matrix_{metric}.png", grid.reset_index())


# --- 22E: the error decomposition ------------------------------------------------


def figure_error_decomposition(deltas: pd.DataFrame, out: Path) -> None:
    """How much does each error source cost, per estimator?

    Sign convention: every bar is *the change caused by adding the error source*,
    so negative is worse for the accuracy metrics. The nonlinear-inversion bar is
    the reverse -- it is the change caused by *removing* the linearisation, so
    positive is better -- and it is drawn on its own axis and labelled as such
    rather than mixed in.
    """
    rows = deltas[
        (deltas["population"] == "all_states")
        & (deltas["metric"] == "degeneracy_aware_accuracy")
        & (deltas["comparison"].isin(["noise", "linearisation", "combined"]))
    ]
    figure, axis = plt.subplots(figsize=(7.2, 3.4))
    comparisons = ["noise", "linearisation", "combined"]
    titles = {
        "noise": "Noise alone\nLL0 -> LLN",
        "linearisation": "Linearisation alone\nLL0 -> NL0",
        "combined": "Both\nLL0 -> NLN",
    }
    width = 0.15
    positions = np.arange(len(comparisons))
    for index, method in enumerate(LINEAR_METHODS):
        values = [
            float(rows[(rows["comparison"] == c) & (rows["from_method"] == method)]["delta"].iloc[0])
            if len(rows[(rows["comparison"] == c) & (rows["from_method"] == method)])
            else np.nan
            for c in comparisons
        ]
        axis.bar(positions + (index - 2) * width, values, width,
                 label=METHOD_LABELS[method], color=METHOD_COLOUR[method])
    axis.axhline(0.0, color=GREY, lw=0.9)
    axis.set_xticks(positions)
    axis.set_xticklabels([titles[c] for c in comparisons], fontsize=8)
    axis.set_ylabel("Change in degeneracy-aware accuracy\n(negative is worse)")
    axis.set_title("What each error source costs the linear inverse")
    axis.legend(ncol=3, fontsize=7.5, loc="lower left")
    axis.grid(axis="y", alpha=0.25)
    save(figure, out / "p6_fig06_error_source_cost.png", rows)

    # The nonlinear-inversion recovery, drawn separately and signed the other way.
    recovery = deltas[
        (deltas["population"] == "all_states")
        & (deltas["comparison"] == "nonlinear_noise")
        & (deltas["metric"].isin(["raw_exact_accuracy", "degeneracy_aware_accuracy"]))
    ]
    figure, axis = plt.subplots(figsize=(5.0, 3.2))
    labels = [METRICS[m][0] for m in recovery["metric"]]
    axis.bar(np.arange(len(recovery)), recovery["delta"].to_numpy(), 0.55, color=CORAL)
    axis.axhline(0.0, color=GREY, lw=0.9)
    axis.set_xticks(np.arange(len(recovery)))
    axis.set_xticklabels(labels, fontsize=7.5)
    axis.set_ylabel("Change from NN0 to NNN\n(negative is worse)")
    axis.set_title("Noise sensitivity of the matched nonlinear inverse")
    axis.grid(axis="y", alpha=0.25)
    save(figure, out / "p6_fig07_nonlinear_noise_sensitivity.png", recovery)


# --- 22F: candidate tiers --------------------------------------------------------


def figure_candidate_tiers(tiers: pd.DataFrame, out: Path) -> None:
    """Which physical mechanism is limiting performance, per cell?

    The three tiers fail for different reasons and must not be pooled: the
    structural tier is irreducible, the noise-equivalent tier is separable in
    exact arithmetic and moves if sigma improves, and the separable tier is the
    only one where a miss is chargeable to the estimator.
    """
    for cell, method in (("NLN", "nearest_signature"), ("NNN", "nonlinear_one_sparse"),
                         ("NL0", "nearest_signature"), ("NN0", "nonlinear_one_sparse")):
        rows = tiers[(tiers["cell_id"] == cell) & (tiers["method"] == method)]
        if rows.empty:
            continue
        rows = rows.set_index("candidate_tier").reindex(TIER_ORDER).reset_index()
        figure, axis = plt.subplots(figsize=(5.4, 3.2))
        positions = np.arange(len(TIER_ORDER))
        axis.bar(positions - 0.19, rows["raw_exact_accuracy"], 0.36, label="Exact-node",
                 color=[TIER_COLOUR[t] for t in TIER_ORDER])
        axis.bar(positions + 0.19, rows["degeneracy_aware_accuracy"], 0.36,
                 label="Degeneracy-aware", color=[TIER_COLOUR[t] for t in TIER_ORDER], alpha=0.55)
        axis.set_xticks(positions)
        axis.set_xticklabels([TIER_LABEL[t] for t in TIER_ORDER], fontsize=8)
        axis.set_ylim(0, 1.05)
        axis.set_ylabel("Accuracy (higher is better)")
        axis.set_title(f"{cell}: {METHOD_LABELS[method]} by identifiability tier")
        axis.legend(fontsize=7.5)
        axis.grid(axis="y", alpha=0.25)
        save(figure, out / f"p6_fig08_tiers_{cell}_{method}.png", rows)


# --- 22G: observability -----------------------------------------------------------


def figure_observability(observability: pd.DataFrame, out: Path) -> None:
    """Is a candidate's failure explained by how small its signal is?

    The dashed line is ``3 sigma sqrt(12)``, a *visual* reference for the scale of
    the sensor noise. It is not a detector threshold: no estimator in this study
    tests an observation against it, and nothing is abstained on it here.
    """
    columns = [c for c in observability.columns if c.startswith("observation_norm_f")]
    if not columns:
        return
    column = columns[len(columns) // 2]
    reference = float(observability["noise_norm_reference_m"].iloc[0])
    outcome = next((c for c in observability.columns if c.startswith("NNN_")), None)
    figure, axis = plt.subplots(figsize=(6.4, 3.4))
    for tier in TIER_ORDER:
        rows = observability[observability["identifiability_tier"] == tier]
        axis.scatter(rows[column], rows[outcome] if outcome else np.zeros(len(rows)),
                     s=26, color=TIER_COLOUR[tier], label=TIER_LABEL[tier], zorder=3)
    axis.axvline(reference, color=GREY, ls="--", lw=1.0)
    axis.text(reference * 1.08, 0.04, "3 sigma sqrt(12)\nnoise-norm reference",
              fontsize=6.5, color=GREY)
    axis.set_xscale("log")
    axis.set_xlabel(f"Sensor response norm at magnitude {column.split('_f')[1]} of total demand (m)")
    axis.set_ylabel("NNN exact-node accuracy\n(higher is better)")
    axis.set_title("Observability against outcome; association only, not causation")
    axis.legend(fontsize=7.5, loc="lower right")
    axis.grid(alpha=0.25)
    save(figure, out / "p6_fig09_observability.png", observability)


# --- 22H: column scaling ----------------------------------------------------------


def figure_scaling(scaling: pd.DataFrame, out: Path) -> None:
    """Does the clean-data NNLS scaling effect survive nonlinear, noisy truth?

    Phase 2B showed unit scaling does not resolve NNLS's mathematical
    non-identifiability -- the optimal face is unchanged -- it changes which point
    of that face the active-set walk selects. The question here is whether that
    algorithmic selection effect still helps once the observation carries
    linearisation error and noise.
    """
    rows = scaling[scaling["method"] == "nnls_bvls"]
    if rows.empty:
        return
    rows = rows.set_index("cell_id").reindex(list(LINEAR_CELLS)).reset_index()
    metrics = ("raw_exact_accuracy", "degeneracy_aware_accuracy",
               "singleton_conditioned_accuracy", "median_true_node_rank")
    figure, axes = plt.subplots(1, len(metrics), figsize=(11.0, 3.0))
    positions = np.arange(len(LINEAR_CELLS))
    for axis, metric in zip(axes, metrics):
        axis.bar(positions - 0.19, rows[f"{metric}__raw"], 0.36, label="raw columns", color=NAVY)
        axis.bar(positions + 0.19, rows[f"{metric}__unit"], 0.36, label="unit columns", color=AZURE)
        axis.set_xticks(positions)
        axis.set_xticklabels(LINEAR_CELLS, fontsize=8)
        axis.set_title(panel_title(metric), fontsize=8)
        axis.grid(axis="y", alpha=0.25)
    handles, labels = axes[0].get_legend_handles_labels()
    figure.legend(handles, labels, ncol=2, fontsize=8.5, loc="lower center",
                  bbox_to_anchor=(0.5, -0.13))
    figure.suptitle("NNLS/BVLS under raw and unit column scaling: selection among valid optima",
                    fontsize=10.5, y=1.06)
    figure.tight_layout()
    save(figure, out / "p6_fig10_nnls_column_scaling.png", rows)


# --- 22I: historical compatibility -------------------------------------------------


def figure_historical(comparison: pd.DataFrame, out: Path) -> None:
    """Does the historical decomposition survive the corrected Jacobian?

    The single most important line on this figure is the structural ceiling. Any
    clean-linear bar above it is reporting localisation the sensor layout cannot
    support, and that is precisely what the legacy Jacobian produced.
    """
    rows = comparison[comparison["metric"] == "exact_accuracy"]
    if rows.empty:
        return
    arms = ["N3_linear_noiseless", "N2_nonlinear_noiseless", "N1_nonlinear_noisy"]
    arm_titles = {
        "N3_linear_noiseless": "N3 clean linear\n(= LL0)",
        "N2_nonlinear_noiseless": "N2 clean nonlinear\n(= NL0)",
        "N1_nonlinear_noisy": "N1 noisy nonlinear\n(= NLN)",
    }
    figure, axes = plt.subplots(1, 3, figsize=(11.0, 3.4), sharey=True)
    for axis, arm in zip(axes, arms):
        block = rows[rows["arm"] == arm].set_index("method").reindex(list(LINEAR_METHODS))
        positions = np.arange(len(LINEAR_METHODS))
        axis.bar(positions - 0.19, block["legacy_jacobian"], 0.36, label="legacy Jacobian (1e-9)", color=CORAL)
        axis.bar(positions + 0.19, block["validated_jacobian"], 0.36, label="validated Jacobian (1e-14)", color=NAVY)
        axis.axhline(STRUCTURAL_CEILING, color=GREY, ls="--", lw=1.0)
        axis.set_xticks(positions)
        axis.set_xticklabels([METHOD_LABELS[m].replace(" ", "\n") for m in LINEAR_METHODS], fontsize=6.8)
        axis.set_title(arm_titles[arm], fontsize=9)
        axis.grid(axis="y", alpha=0.25)
    axes[0].set_ylabel("Exact-node accuracy\n(higher is better)")
    # The legend and the ceiling annotation both want the top-left of the first
    # panel, and the ceiling is the load-bearing element here, so the legend moves
    # out of the axes entirely and the annotation goes to the emptiest panel.
    axes[2].text(0.98, STRUCTURAL_CEILING + 0.015, "structural ceiling 0.8409",
                 fontsize=7, color=GREY, ha="right",
                 transform=axes[2].get_yaxis_transform())
    handles, labels = axes[0].get_legend_handles_labels()
    figure.legend(handles, labels, ncol=2, fontsize=8.5, loc="lower center",
                  bbox_to_anchor=(0.5, -0.10))
    figure.suptitle("Historical error decomposition under the legacy and validated Jacobian",
                    fontsize=11, y=1.05)
    figure.tight_layout()
    save(figure, out / "p6_fig11_historical_compatibility.png", rows)


# --- state-population robustness ----------------------------------------------------


def figure_population_robustness(robustness: pd.DataFrame, out: Path) -> None:
    """Does reinstating ``locked_test_01`` change any conclusion?

    One compact figure rather than a duplicated suite, per the brief. If the bars
    coincide the choice is immaterial and the primary 25-state numbers stand as
    reported.
    """
    rows = robustness[
        robustness["metric"].isin(["raw_exact_accuracy", "degeneracy_aware_accuracy"])
        & robustness["cell_id"].isin(["LL0", "NLN", "NN0", "NNN"])
        & robustness["method"].isin(["nearest_signature", "nonlinear_one_sparse"])
    ]
    if rows.empty:
        return
    figure, axis = plt.subplots(figsize=(8.2, 3.4))
    labels = [f"{r.cell_id}\n{METRICS[r.metric][0].split()[0]}" for r in rows.itertuples()]
    positions = np.arange(len(rows))
    axis.bar(positions - 0.26, rows["all_states"], 0.25, label="all 25 states", color=NAVY)
    axis.bar(positions, rows["frozen_compatible"], 0.25, label="frozen-compatible 23", color=AZURE)
    axis.bar(positions + 0.26, rows["hydraulically_sound"], 0.25, label="hydraulically sound 24", color=MAHINA)
    axis.axhline(STRUCTURAL_CEILING, color=GREY, ls="--", lw=1.0)
    axis.set_xticks(positions)
    axis.set_xticklabels(labels, fontsize=7)
    axis.set_ylabel("Accuracy (higher is better)")
    axis.set_title("State-population robustness: does reinstating locked_test_01 matter?")
    axis.legend(fontsize=7.5, ncol=3)
    axis.grid(axis="y", alpha=0.25)
    save(figure, out / "p6_fig12_state_population_robustness.png", rows)


def run(study: Path, dataset: str) -> Path:
    tables = study / dataset / "tables" / "phase7"
    plots = study / dataset / "plots"

    summary = pd.read_csv(tables / "cell_method_summary_by_population.csv")
    deltas = pd.read_csv(tables / "paired_error_decomposition.csv")
    one_sparse = pd.read_csv(tables / "one_sparse_comparison.csv")
    tiers = pd.read_csv(tables / "candidate_tier_performance.csv")
    robustness = pd.read_csv(tables / "state_population_robustness.csv")
    observability = pd.read_csv(tables / "observability.csv")

    print("[1/9] individual linear estimators ...", flush=True)
    figure_individual_estimators(summary, plots / "individual_linear_estimators")
    print("[2/9] linear estimator comparison ...", flush=True)
    figure_linear_comparison(summary, plots / "linear_comparison")
    print("[3/9] linear versus nonlinear one-sparse ...", flush=True)
    figure_one_sparse(one_sparse, plots / "nonlinear_comparison")
    print("[4/9] eight-cell map ...", flush=True)
    figure_matrix_map(summary, plots / "overall_matrix")
    print("[5/9] error decomposition ...", flush=True)
    figure_error_decomposition(deltas, plots / "error_decomposition")
    print("[6/9] candidate tiers ...", flush=True)
    figure_candidate_tiers(tiers, plots / "candidate_tiers")
    print("[7/9] observability ...", flush=True)
    figure_observability(observability, plots / "observability")
    print("[8/9] column scaling ...", flush=True)
    scaling_path = tables / "column_scaling_sensitivity.csv"
    if scaling_path.is_file():
        figure_scaling(pd.read_csv(scaling_path), plots / "scaling")
    else:
        print("      (skipped: scaling arm not present)", flush=True)
    print("[9/9] historical compatibility and population robustness ...", flush=True)
    historical = (
        study / dataset / "phase6_error_decomposition" / "jacobian_compatibility_comparison.csv"
    )
    if historical.is_file():
        figure_historical(pd.read_csv(historical), plots / "historical_compatibility")
    else:
        print("      (skipped: compatibility arm not present)", flush=True)
    figure_population_robustness(robustness, plots / "overall_matrix")
    print(f"  -> {plots.relative_to(ROOT)}")
    return plots


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--study", type=Path, default=DEFAULT_STUDY)
    parser.add_argument("--dataset", default=DEFAULT_DATASET)
    args = parser.parse_args()
    run(args.study, args.dataset)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
