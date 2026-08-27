#!/usr/bin/env python3
"""Figures for Phase 2B of the point-estimation model-validation study.

Every figure is generated from a table persisted by
``benchmarks/run_estimator_correctness_gates.py``, so a plot can be changed
without re-solving a single optimisation problem. Each figure answers one
question, writes its own source table beside the image, and has a short
interpretation recorded in ``FIGURE_NOTES.md``.

The figures are grouped the way the phase is: ``correctness`` for the ones that
test whether a solver reaches its stated optimum, ``ambiguity`` for the ones that
test whether that optimum identifies the leak, and ``regularisation`` for the
penalty paths.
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


def _headline(frame: pd.DataFrame, arm: str = "validated") -> pd.DataFrame:
    subset = frame
    if "jacobian_arm" in subset.columns:
        subset = subset[subset["jacobian_arm"] == arm]
    if "magnitude_fraction" in subset.columns:
        subset = subset[np.isclose(subset["magnitude_fraction"], HEADLINE_FRACTION)]
    return subset.copy()


def _save(fig: plt.Figure, plots: Path, group: str, stem: str, source: pd.DataFrame) -> None:
    directory = plots / group
    directory.mkdir(parents=True, exist_ok=True)
    fig.savefig(directory / f"{stem}.png")
    plt.close(fig)
    source.to_csv(directory / f"{stem}_source.csv", index=False)


# --- NNLS / BVLS ---------------------------------------------------------------


def figure_scaling_accuracy(tables: Path, plots: Path) -> None:
    """Plot 1: does column scaling change which valid optimum gets selected?"""
    frame = pd.read_csv(tables / "nnls_bvls_scaling_comparison.csv")
    subset = frame[np.isclose(frame["magnitude_fraction"], HEADLINE_FRACTION)].copy()
    views = [
        ("raw_exact_accuracy", "raw exact"),
        ("degeneracy_aware_accuracy", "degeneracy-aware"),
        ("singleton_conditioned_accuracy", "singleton-conditioned"),
        ("separable_conditioned_accuracy", "separable-conditioned"),
    ]

    fig, axes = plt.subplots(1, 2, figsize=(10.4, 4.0), sharey=True)
    for axis, estimator in zip(axes, ("nnls", "bvls")):
        rows = subset[subset["estimator"] == estimator]
        positions = np.arange(len(views))
        width = 0.36
        for offset, (scaling, colour) in enumerate((("raw", NAVY), ("unit", AZURE))):
            values = [
                float(rows[rows["column_scaling"] == scaling][column].iloc[0]) for column, _ in views
            ]
            axis.bar(
                positions + (offset - 0.5) * width,
                values,
                width,
                label=f"{scaling} columns",
                color=colour,
                zorder=3,
            )
            for x, value in zip(positions + (offset - 0.5) * width, values):
                axis.text(x, value + 0.02, f"{value:.2f}", ha="center", fontsize=7.5, color=GREY)
        axis.axhline(STRUCTURAL_CEILING, color=CORAL, ls="--", lw=1.2, zorder=2)
        axis.set_xticks(positions)
        axis.set_xticklabels([label for _, label in views], rotation=18, ha="right")
        axis.set_ylim(0, 1.12)
        axis.set_title(f"{estimator.upper()} on LL0")
        axis.legend(loc="upper left")
    axes[0].set_ylabel("accuracy")
    axes[1].text(
        -0.42, STRUCTURAL_CEILING + 0.025, f"structural raw ceiling {STRUCTURAL_CEILING:.4f}",
        color=CORAL, fontsize=7.5,
    )
    fig.suptitle(
        "Column scaling changes which optimum is selected, not which are optimal\n"
        "exact, matched, noise-free linear data; validated Jacobian",
        fontsize=10.5, color=NAVY,
    )
    fig.tight_layout()
    _save(fig, plots, "ambiguity", "p2b_fig01_scaling_accuracy", subset)


def figure_support_distribution(tables: Path, plots: Path) -> None:
    """Plot 2: how many candidates carry mass in the returned optimum?"""
    cases = _headline(pd.read_csv(tables / "nnls_bvls_cases.csv"))
    face = _headline(pd.read_csv(tables / "nnls_bvls_optimal_face.csv"))

    fig, axes = plt.subplots(1, 2, figsize=(10.4, 4.0))
    bins = np.arange(0, 13) - 0.5
    for axis, scaling in zip(axes, ("raw", "unit")):
        rows = cases[cases["column_scaling"] == scaling]
        axis.hist(
            [rows["nnls_support_size"], rows["bvls_support_size"], face["admissible_support_size"]],
            bins=bins,
            label=["NNLS returned", "BVLS returned", "admissible (whole optimal face)"],
            color=[NAVY, AZURE, PIPE],
            zorder=3,
        )
        axis.set_title(f"{scaling} columns")
        axis.set_xlabel("support size")
        axis.set_xticks(range(0, 12))
        axis.legend(fontsize=7.5)
    axes[0].set_ylabel("number of LL0 cases")
    fig.suptitle(
        "Returned support vs the support the optimal set permits\n"
        "the grey histogram is a property of the problem; the coloured ones of the algorithm",
        fontsize=10.5, color=NAVY,
    )
    fig.tight_layout()
    source = pd.concat(
        [
            cases[["column_scaling", "true_node", "nnls_support_size", "bvls_support_size"]],
            face[["true_node", "admissible_support_size"]].assign(column_scaling="face (invariant)"),
        ],
        ignore_index=True,
    )
    _save(fig, plots, "ambiguity", "p2b_fig02_support_distribution", source)


def figure_objective_comparison(tables: Path, plots: Path) -> None:
    """Plot 3: are NNLS and BVLS reaching the same objective value?"""
    cases = _headline(pd.read_csv(tables / "nnls_bvls_cases.csv"))
    converged = cases[cases["nnls_converged"]]

    fig, axes = plt.subplots(1, 2, figsize=(10.4, 4.0))
    for axis, scaling in zip(axes, ("raw", "unit")):
        rows = converged[converged["column_scaling"] == scaling]
        axis.scatter(
            _floor(rows["nnls_objective"]),
            _floor(rows["bvls_objective"]),
            s=26, color=NAVY, alpha=0.75, zorder=3, label="converged NNLS rows",
        )
        failed = cases[(cases["column_scaling"] == scaling) & (~cases["nnls_converged"])]
        if len(failed):
            axis.scatter(
                _floor(failed["nnls_objective"]),
                _floor(failed["bvls_objective"]),
                s=42, facecolors="none", edgecolors=CORAL, lw=1.3, zorder=4,
                label="scipy.optimize.nnls raised",
            )
        limits = [1e-40, 1e-2]
        axis.plot(limits, limits, color=GREY, ls="--", lw=1.0, zorder=2)
        axis.set_xscale("log")
        axis.set_yscale("log")
        axis.set_xlim(*limits)
        axis.set_ylim(*limits)
        axis.set_xlabel(r"NNLS objective $\frac{1}{2}\|Ax-y\|^2$")
        axis.set_title(f"{scaling} columns")
        axis.legend(fontsize=7.5, loc="upper left")
    axes[0].set_ylabel(r"BVLS objective $\frac{1}{2}\|Ax-y\|^2$")
    fig.suptitle(
        "Both routes reach the global minimum of zero, to machine precision\n"
        "the only points off the floor are rows where the primary NNLS route raised",
        fontsize=10.5, color=NAVY,
    )
    fig.tight_layout()
    _save(
        fig, plots, "correctness", "p2b_fig03_objective_comparison",
        cases[["column_scaling", "true_node", "nnls_converged", "nnls_objective", "bvls_objective",
               "objective_gap", "nnls_kkt_violation", "bvls_kkt_violation"]],
    )


def figure_disagreement(tables: Path, plots: Path) -> None:
    """Plot 4: coefficient disagreement against reconstruction disagreement."""
    cases = _headline(pd.read_csv(tables / "nnls_bvls_cases.csv"))
    taxonomy = pd.read_csv(tables / "candidate_taxonomy.csv")
    merged = cases.merge(taxonomy[["node", "identifiability_tier"]], left_on="true_node", right_on="node")
    converged = merged[merged["nnls_converged"]]

    fig, axes = plt.subplots(1, 2, figsize=(10.4, 4.0), sharey=True)
    for axis, scaling in zip(axes, ("raw", "unit")):
        rows = converged[converged["column_scaling"] == scaling]
        for tier, colour in TIER_COLOUR.items():
            block = rows[rows["identifiability_tier"] == tier]
            axis.scatter(
                _floor(block["coefficient_distance_relative"], 1e-18),
                _floor(block["reconstruction_distance_relative"], 1e-18),
                s=28, color=colour, alpha=0.8, zorder=3, label=tier.replace("_", " "),
            )
        axis.plot([1e-18, 5.0], [1e-18, 5.0], color=GREY, ls="--", lw=1.0, zorder=2)
        axis.axhline(1e-12, color=GREY, ls=":", lw=1.0, zorder=2)
        axis.set_xscale("log")
        axis.set_yscale("log")
        axis.set_xlim(1e-18, 5.0)
        axis.set_ylim(1e-18, 5.0)
        axis.text(
            2e-17, 1.0, "equal disagreement", color=GREY, fontsize=7, rotation=32,
        )
        axis.set_xlabel(r"$\|x_{nnls}-x_{bvls}\|_2 \,/\, q$")
        axis.set_title(f"{scaling} columns")
        axis.legend(fontsize=7.5, loc="upper left")
    axes[0].set_ylabel(r"$\|A(x_{nnls}-x_{bvls})\|_2 \,/\, \|y\|$")
    fig.suptitle(
        r"$x_1 \neq x_2$ but $Ax_1 = Ax_2$: the two solutions differ by up to a whole leak"
        "\nwhile reconstructing the same observation to machine precision",
        fontsize=10.5, color=NAVY,
    )
    fig.tight_layout()
    _save(
        fig, plots, "ambiguity", "p2b_fig04_coefficient_vs_reconstruction_disagreement",
        merged[["column_scaling", "true_node", "identifiability_tier", "nnls_converged",
                "coefficient_distance_relative", "reconstruction_distance_relative",
                "objective_gap", "agree_on_top1"]],
    )


def figure_rank_comparison(tables: Path, plots: Path) -> None:
    """Plot 5: the rank the true node gets under each of the two routes."""
    cases = _headline(pd.read_csv(tables / "nnls_bvls_cases.csv"))
    taxonomy = pd.read_csv(tables / "candidate_taxonomy.csv")
    merged = cases.merge(taxonomy[["node", "identifiability_tier"]], left_on="true_node", right_on="node")

    fig, axes = plt.subplots(1, 2, figsize=(10.4, 4.2), sharey=True, sharex=True)
    rng = np.random.default_rng(20260815)
    for axis, scaling in zip(axes, ("raw", "unit")):
        rows = merged[merged["column_scaling"] == scaling]
        for tier, colour in TIER_COLOUR.items():
            block = rows[rows["identifiability_tier"] == tier]
            jitter = rng.uniform(-0.18, 0.18, size=(len(block), 2))
            axis.scatter(
                block["nnls_true_node_rank"] + jitter[:, 0],
                block["bvls_true_node_rank"] + jitter[:, 1],
                s=28, color=colour, alpha=0.8, zorder=3, label=tier.replace("_", " "),
            )
        axis.plot([0, 45], [0, 45], color=GREY, ls="--", lw=1.0, zorder=2)
        axis.set_xlabel("true-node rank, NNLS")
        axis.set_title(f"{scaling} columns")
        axis.set_xlim(0, 45)
        axis.set_ylim(0, 45)
        axis.legend(fontsize=7.5, loc="lower right")
    axes[0].set_ylabel("true-node rank, BVLS")
    fig.suptitle(
        "Two algorithms, one objective, one feasible set: the rank they give the true node\n"
        "points off the diagonal are different vertices of the same optimal face",
        fontsize=10.5, color=NAVY,
    )
    fig.tight_layout()
    _save(
        fig, plots, "ambiguity", "p2b_fig05_true_node_rank_nnls_vs_bvls",
        merged[["column_scaling", "true_node", "identifiability_tier",
                "nnls_true_node_rank", "bvls_true_node_rank"]],
    )


def figure_representative_vectors(tables: Path, plots: Path) -> None:
    """Plot 6: what the recovered coefficient vector actually looks like."""
    vectors = pd.read_csv(tables / "nnls_bvls_representative_vectors.csv")
    face = _headline(pd.read_csv(tables / "nnls_bvls_optimal_face.csv"))
    taxonomy = pd.read_csv(tables / "candidate_taxonomy.csv")
    nodes = sorted(vectors["true_node"].unique())

    fig, axes = plt.subplots(len(nodes), 1, figsize=(10.6, 3.0 * len(nodes)), sharex=True)
    axes = np.atleast_1d(axes)
    for axis, node in zip(axes, nodes):
        row = face[face["true_node"] == node].iloc[0]
        tier = taxonomy[taxonomy["node"] == node]["identifiability_tier"].iloc[0]
        admissible = [int(v) for v in str(row["admissible_support_nodes"]).split(",") if v != ""]
        block = vectors[vectors["true_node"] == node]
        candidates = sorted(block["node"].unique())
        positions = np.arange(len(candidates))
        index = {int(n): position for position, n in enumerate(candidates)}

        axis.bar(
            [index[n] for n in admissible], [1.02] * len(admissible),
            width=0.94, color=PIPE, zorder=1,
            label=f"admissible in some exact optimum ({len(admissible)} nodes)",
        )
        for offset, (scaling, solver, colour) in enumerate(
            (("raw", "nnls", NAVY), ("raw", "bvls", CORAL), ("unit", "nnls", AZURE), ("unit", "bvls", BLUE))
        ):
            series = block[(block["column_scaling"] == scaling) & (block["solver"] == solver)]
            series = series.set_index("node").reindex(candidates)["coefficient_fraction"].to_numpy()
            axis.bar(
                positions + (offset - 1.5) * 0.2, series, 0.2,
                color=colour, zorder=3, label=f"{solver.upper()} / {scaling}",
            )
        axis.axvline(index[int(node)], color=GREY, ls=":", lw=1.2, zorder=2)
        axis.set_ylabel("coefficient / q")
        axis.set_ylim(0, 1.12)
        axis.set_title(
            f"node {node} — {tier.replace('_', ' ')}; optimal face dimension {int(row['face_dimension'])}; "
            f"true-node mass admissible over [{row['true_node_min_mass_fraction']:.2f}, "
            f"{row['true_node_max_mass_fraction']:.2f}] q"
        )
        axis.legend(fontsize=7, ncol=3, loc="upper right")
    # Almost all admissible mass sits in a contiguous band of low-numbered nodes;
    # showing all 44 columns would render three mostly-empty axes.
    shown = face[face["true_node"].isin(nodes)]
    interesting = sorted(
        {int(v) for row in shown.itertuples()
         for v in str(row.admissible_support_nodes).split(",") if v != ""}
        | set(int(n) for n in nodes)
        | {int(n) for n in vectors[vectors["coefficient_fraction"] > 1e-6]["node"].unique()}
    )
    all_nodes = sorted(vectors["node"].unique())
    lookup = {int(n): position for position, n in enumerate(all_nodes)}
    low, high = lookup[min(interesting)] - 1.0, lookup[max(interesting)] + 1.0
    ticks = [position for position in range(len(all_nodes)) if low <= position <= high]
    for axis in axes:
        axis.set_xlim(low, high)
    axes[-1].set_xticks(ticks)
    axes[-1].set_xticklabels([all_nodes[t] for t in ticks], fontsize=7.5)
    axes[-1].set_xlabel("candidate node (axis limited to the nodes that carry admissible mass)")
    fig.suptitle(
        "Representative coefficient vectors, all with identical zero reconstruction residual\n"
        "grey band = every node that can legitimately carry mass in *some* exact optimum",
        fontsize=10.5, color=NAVY,
    )
    fig.tight_layout()
    _save(fig, plots, "ambiguity", "p2b_fig06_representative_coefficient_vectors", vectors)


def figure_column_norm(tables: Path, plots: Path) -> None:
    """Plot 7: column energy against selection, and the greedy first step."""
    cases = _headline(pd.read_csv(tables / "nnls_bvls_cases.csv"))
    taxonomy = pd.read_csv(tables / "candidate_taxonomy.csv")

    selection = []
    for scaling in ("raw", "unit"):
        rows = cases[cases["column_scaling"] == scaling]
        counts = rows["nnls_predicted_node"].value_counts()
        for _, entry in taxonomy.iterrows():
            selection.append(
                {
                    "column_scaling": scaling,
                    "node": int(entry["node"]),
                    "column_norm": float(entry["column_norm"]),
                    "identifiability_tier": entry["identifiability_tier"],
                    "times_selected_top1": int(counts.get(int(entry["node"]), 0)),
                }
            )
    selection = pd.DataFrame(selection)

    fig, axes = plt.subplots(1, 2, figsize=(10.4, 4.0))
    for scaling, marker, colour in (("raw", "o", NAVY), ("unit", "s", AZURE)):
        rows = selection[selection["column_scaling"] == scaling]
        axes[0].scatter(
            rows["column_norm"], rows["times_selected_top1"],
            s=30, marker=marker, color=colour, alpha=0.8, zorder=3, label=f"{scaling} columns",
        )
    axes[0].axhline(1.0, color=GREY, ls="--", lw=1.0, zorder=2)
    axes[0].set_xscale("log")
    axes[0].set_xlabel(r"candidate column norm $\|a_j\|$")
    axes[0].set_ylabel("times returned as top-1 over 44 LL0 cases")
    axes[0].set_title("Selection frequency vs column energy (NNLS)")
    axes[0].legend(fontsize=7.5)
    axes[0].text(
        0.02, 0.96, "1 = every node wins exactly its own case",
        transform=axes[0].transAxes, fontsize=7.5, color=GREY, va="top",
    )

    for scaling, colour in (("raw", NAVY), ("unit", AZURE)):
        rows = cases[cases["column_scaling"] == scaling]
        axes[1].scatter(
            rows["true_column_norm"], rows["greedy_first_choice_norm_ratio"],
            s=30, color=colour, alpha=0.8, zorder=3,
            label=f"{scaling}: greedy hits truth {rows['greedy_first_choice_is_true'].mean():.1%}",
        )
    axes[1].axhline(1.0, color=GREY, ls="--", lw=1.0, zorder=2)
    axes[1].set_xscale("log")
    axes[1].set_yscale("log")
    axes[1].set_xlabel(r"true column norm $\|a_j\|$")
    axes[1].set_ylabel(r"$\|a_{\mathrm{greedy}}\| / \|a_{\mathrm{true}}\|$")
    axes[1].set_title(r"First active-set step: $\arg\max_k a_k^{\top} y$")
    axes[1].legend(fontsize=7.5, loc="upper right")

    fig.suptitle(
        "Where the mass goes, and why: the first column an active set admits\n"
        "raw columns rank by energy times alignment; unit columns rank by alignment alone",
        fontsize=10.5, color=NAVY,
    )
    fig.tight_layout()
    source = selection.merge(
        cases[["column_scaling", "true_node", "true_column_norm", "greedy_first_choice_node",
               "greedy_first_choice_is_true", "greedy_first_choice_norm_ratio"]],
        left_on=["column_scaling", "node"], right_on=["column_scaling", "true_node"], how="left",
    )
    _save(fig, plots, "ambiguity", "p2b_fig07_column_norm_and_selection", source)


def figure_coherence(tables: Path, plots: Path) -> None:
    """Plot 8: does near-collinearity outside the exact classes broaden the face?"""
    face = _headline(pd.read_csv(tables / "nnls_bvls_optimal_face.csv"))
    cases = _headline(pd.read_csv(tables / "nnls_bvls_cases.csv"))
    taxonomy = pd.read_csv(tables / "candidate_taxonomy.csv")
    merged = face.merge(taxonomy, left_on="true_node", right_on="node")
    raw = cases[cases["column_scaling"] == "raw"][["true_node", "bvls_support_size", "bvls_true_node_rank"]]
    merged = merged.merge(raw, on="true_node")

    fig, axes = plt.subplots(1, 3, figsize=(13.2, 4.0))
    gap = 1.0 - merged["max_coherence_outside_class"]
    for tier, colour in TIER_COLOUR.items():
        mask = merged["identifiability_tier"] == tier
        axes[0].scatter(
            _floor(gap[mask], 1e-9), merged["admissible_support_size"][mask],
            s=32, color=colour, alpha=0.8, zorder=3, label=tier.replace("_", " "),
        )
        axes[1].scatter(
            _floor(gap[mask], 1e-9), merged["face_dimension"][mask],
            s=32, color=colour, alpha=0.8, zorder=3,
        )
        axes[2].scatter(
            _floor(gap[mask], 1e-9), merged["bvls_true_node_rank"][mask],
            s=32, color=colour, alpha=0.8, zorder=3,
        )
    for axis, label in zip(
        axes,
        ("admissible support size", "optimal-face dimension", "true-node rank (BVLS, raw)"),
    ):
        axis.set_xscale("log")
        axis.set_xlabel(r"$1-\max_{k \notin \mathrm{class}} \cos(a_j, a_k)$")
        axis.set_ylabel(label)
    axes[0].legend(fontsize=7.5, loc="upper right")
    fig.suptitle(
        "Coherence outside the exact structural classes does not explain the ambiguity\n"
        "conic dependence does: a column inside the cone of the others has a face whether or not any single column is close to it",
        fontsize=10.5, color=NAVY,
    )
    fig.tight_layout()
    _save(
        fig, plots, "ambiguity", "p2b_fig08_coherence_vs_face",
        merged[["true_node", "identifiability_tier", "max_coherence_outside_class",
                "admissible_support_size", "face_dimension", "is_extreme_ray",
                "bvls_support_size", "bvls_true_node_rank"]],
    )


def figure_optimal_face(tables: Path, plots: Path) -> None:
    """The central figure: how much of the leak the optimal set actually pins down."""
    face = _headline(pd.read_csv(tables / "nnls_bvls_optimal_face.csv"))
    taxonomy = pd.read_csv(tables / "candidate_taxonomy.csv")
    merged = face.merge(taxonomy, left_on="true_node", right_on="node").sort_values(
        ["is_extreme_ray", "face_dimension", "true_node"], ascending=[False, True, True]
    )

    fig, axes = plt.subplots(1, 2, figsize=(11.6, 5.0), gridspec_kw={"width_ratios": [2.2, 1.0]})
    positions = np.arange(len(merged))
    colours = [TIER_COLOUR[t] for t in merged["identifiability_tier"]]
    axes[0].vlines(
        positions,
        merged["true_node_min_mass_fraction"],
        merged["true_node_max_mass_fraction"],
        colors=colours, lw=4.0, zorder=3,
    )
    # Unique optima have zero-length ranges, so they need a marker or they vanish.
    unique = merged["optimum_is_unique"].to_numpy()
    axes[0].scatter(
        positions[unique], merged["true_node_max_mass_fraction"][unique],
        s=46, marker="D", color=[c for c, u in zip(colours, unique) if u],
        edgecolors="white", lw=0.8, zorder=5,
    )
    axes[0].scatter(
        positions[~unique], merged["true_node_min_mass_fraction"][~unique],
        s=18, marker="v", color=[c for c, u in zip(colours, unique) if not u], zorder=5,
    )
    axes[0].axhline(1.0, color=GREY, ls="--", lw=1.0, zorder=2)
    axes[0].set_ylim(-0.06, 1.12)
    axes[0].set_xticks(positions)
    axes[0].set_xticklabels(merged["true_node"].astype(int), rotation=90, fontsize=6.5)
    axes[0].set_xlabel("true leak node (ordered: unique optimum first)")
    axes[0].set_ylabel("true-node mass admissible in an exact optimum, / q")
    axes[0].set_title(
        "Range of true-node mass over the whole optimal set\n"
        "a full-height bar means an exact optimum exists that puts *zero* mass on the leak"
    )
    handles = [plt.Line2D([], [], color=c, lw=6, label=t.replace("_", " ")) for t, c in TIER_COLOUR.items()]
    handles.append(
        plt.Line2D([], [], color=GREY, marker="D", ls="", label="unique optimum (extreme ray)")
    )
    axes[0].legend(handles=handles, fontsize=7.5, loc="center left")

    counts = merged["face_dimension"].value_counts().sort_index()
    axes[1].bar(counts.index, counts.to_numpy(), color=NAVY, width=0.7, zorder=3)
    for x, value in zip(counts.index, counts.to_numpy()):
        axes[1].text(x, value + 0.2, str(int(value)), ha="center", fontsize=8, color=GREY)
    axes[1].set_xlabel(r"$\dim F = |S^*| - \mathrm{rank}\,A_{S^*}$")
    axes[1].set_ylabel("number of LL0 cases")
    axes[1].set_title(
        f"Optimal-face dimension\n{int(merged['is_extreme_ray'].sum())} of 44 candidates are extreme rays "
        "(unique optimum)"
    )
    fig.suptitle(
        r"On LL0 the NNLS optimum is $\{x \geq 0 : Ax = q\,a_j\}$, not a point",
        fontsize=11, color=NAVY,
    )
    fig.tight_layout()
    _save(
        fig, plots, "ambiguity", "p2b_fig09_optimal_face_structure",
        merged[["true_node", "identifiability_tier", "is_extreme_ray", "optimum_is_unique",
                "admissible_support_size", "admissible_support_outside_class", "face_dimension",
                "face_dimension_machine_precision", "true_node_min_mass_fraction",
                "true_node_max_mass_fraction", "admissible_support_nodes"]],
    )


def figure_face_tolerance(tables: Path, plots: Path) -> None:
    """Is the uniqueness verdict a property of the problem or of the LP tolerance?"""
    ladder = pd.read_csv(tables / "nnls_bvls_face_tolerance_ladder.csv")
    fig, axes = plt.subplots(1, 2, figsize=(10.4, 4.0))
    for node, marker in zip(sorted(ladder["true_node"].unique()), ("o", "s", "^")):
        rows = ladder[ladder["true_node"] == node].sort_values("residual_tolerance")
        x = _floor(rows["residual_tolerance"], 1e-16)
        axes[0].plot(x, rows["admissible_support_size"], marker + "-", label=f"node {int(node)}")
        axes[1].plot(x, rows["true_node_max_mass_fraction"], marker + "-", label=f"node {int(node)}")
        axes[1].plot(x, rows["true_node_min_mass_fraction"], marker + "--", alpha=0.6)
    for axis, label in zip(axes, ("admissible support size", "true-node mass bounds, / q")):
        axis.set_xscale("log")
        axis.set_xlabel("LP relative residual half-width (leftmost = exact equality)")
        axis.set_ylabel(label)
        axis.legend(fontsize=7.5)
    fig.suptitle(
        "The true-node mass bounds (right) hold across six orders of LP relaxation; the admissible\n"
        "support (left) grows, as an epsilon-optimal set must. The verdict rests on the right panel.",
        fontsize=10.5, color=NAVY,
    )
    fig.tight_layout()
    _save(fig, plots, "correctness", "p2b_fig10_face_tolerance_ladder", ladder)


def figure_solver_correctness(tables: Path, plots: Path) -> None:
    """Solver correctness beside estimator recovery, for every estimator arm."""
    summary = pd.read_csv(tables / "solver_correctness_vs_estimator_recovery.csv")
    labels = [
        f"{row.estimator}\n{row.column_scaling.split(' ')[0]}" for row in summary.itertuples()
    ]
    positions = np.arange(len(summary))

    fig, axes = plt.subplots(1, 2, figsize=(12.4, 4.6), sharey=True)
    kkt = summary["solver_correctness_metric_name"].str.contains("KKT")
    axes[0].barh(
        positions[kkt.to_numpy()],
        _floor(summary["solver_correctness_metric"][kkt], 1e-32),
        color=NAVY, zorder=3, label="constrained solve: KKT residual",
    )
    axes[0].barh(
        positions[(~kkt).to_numpy()],
        _floor(summary["solver_correctness_metric"][~kkt], 1e-32),
        color=AZURE, zorder=3, label="closed form: difference vs reference",
    )
    axes[0].axvline(1e-6, color=CORAL, ls="--", lw=1.2, zorder=2)
    axes[0].set_xscale("log")
    axes[0].set_xlim(1e-33, 1e2)
    axes[0].set_xlabel("maximum relative optimality residual over 44 LL0 cases")
    axes[0].set_title("Solver correctness")
    axes[0].legend(fontsize=7.5, loc="lower left")
    axes[0].text(1.4e-6, -0.4, "tolerance 1e-6", color=CORAL, fontsize=7.5)

    width = 0.26
    for offset, (column, label, colour) in enumerate(
        (
            ("raw_exact_accuracy", "raw exact", NAVY),
            ("degeneracy_aware_accuracy", "degeneracy-aware", AZURE),
            ("singleton_conditioned_accuracy", "singleton-conditioned", BLUE),
        )
    ):
        axes[1].barh(positions + (offset - 1) * width, summary[column], width, color=colour, label=label, zorder=3)
    axes[1].axvline(STRUCTURAL_CEILING, color=CORAL, ls="--", lw=1.2, zorder=2)
    axes[1].set_xlim(0, 1.08)
    axes[1].set_xlabel("accuracy on LL0")
    axes[1].set_title("Estimator recovery")
    axes[1].legend(fontsize=7.5, loc="lower right")
    axes[0].set_yticks(positions)
    axes[0].set_yticklabels(labels, fontsize=7.5)
    axes[0].invert_yaxis()

    fig.suptitle(
        "Two different questions: solving the objective, and identifying the leak\n"
        "several arms are exactly optimal and still localise poorly — that is the finding, not a defect",
        fontsize=10.5, color=NAVY,
    )
    fig.tight_layout()
    _save(fig, plots, "correctness", "p2b_fig11_solver_correctness_vs_recovery", summary)


# --- nearest signature and oracle ---------------------------------------------


def figure_reference_validation(tables: Path, plots: Path) -> None:
    """Nearest-signature and oracle against independent reimplementations."""
    nearest = _headline(pd.read_csv(tables / "nearest_signature_cases.csv"))
    oracle = _headline(pd.read_csv(tables / "oracle_matched_filter_cases.csv"))

    fig, axes = plt.subplots(1, 3, figsize=(13.2, 4.0))
    axes[0].scatter(
        nearest["true_node"], _floor(nearest["score_reproduction_max_abs_error"], 1e-20),
        s=30, color=NAVY, zorder=3, label="direct reproduction",
    )
    axes[0].scatter(
        nearest["true_node"], _floor(nearest["cosine_identity_max_rel_error"], 1e-20),
        s=30, color=AZURE, zorder=3, label=r"vs $\cos^2 \cdot \|y/\sigma\|^2$",
    )
    axes[0].axhline(np.finfo(float).eps, color=CORAL, ls="--", lw=1.0, zorder=2)
    axes[0].set_yscale("log")
    axes[0].set_ylim(1e-21, 1e-10)
    axes[0].set_xlabel("true leak node")
    axes[0].set_ylabel("maximum relative score error")
    axes[0].set_title("Nearest signature: score identity")
    axes[0].legend(fontsize=7.5, loc="upper left")
    axes[0].text(1, np.finfo(float).eps * 1.6, "machine epsilon", color=CORAL, fontsize=7.5)

    axes[1].bar(
        [0, 1, 2, 3],
        [
            nearest["ranking_equivalent_to_positive_cosine"].mean(),
            nearest["top1_set_matches_cosine"].mean(),
            oracle["ranking_equivalent_to_objective"].mean(),
            oracle["top1_set_matches_objective"].mean(),
        ],
        color=[NAVY, AZURE, NAVY, AZURE], width=0.65, zorder=3,
    )
    axes[1].set_xticks([0, 1, 2, 3])
    axes[1].set_xticklabels(
        ["NS: rank\nequivalent", "NS: top-1\nset", "oracle: rank\nequivalent", "oracle: top-1\nset"],
        fontsize=7.5,
    )
    axes[1].set_ylim(0, 1.15)
    axes[1].set_ylabel("fraction of LL0 cases")
    axes[1].set_title("Agreement with the reference, up to ties")
    for x, value in enumerate(
        [
            nearest["ranking_equivalent_to_positive_cosine"].mean(),
            nearest["top1_set_matches_cosine"].mean(),
            oracle["ranking_equivalent_to_objective"].mean(),
            oracle["top1_set_matches_objective"].mean(),
        ]
    ):
        axes[1].text(x, value + 0.03, f"{value:.2f}", ha="center", fontsize=8, color=GREY)

    ties = pd.concat(
        [
            nearest["n_exact_ties_at_top"].value_counts().rename("nearest signature"),
            oracle["n_exact_ties_at_top"].value_counts().rename("oracle"),
        ],
        axis=1,
    ).fillna(0).sort_index()
    ties.plot(kind="bar", ax=axes[2], color=[NAVY, AZURE], width=0.7, zorder=3, legend=True)
    axes[2].set_xlabel("exact tie multiplicity at the top")
    axes[2].set_ylabel("number of LL0 cases")
    axes[2].set_title("Ties fire only inside structural classes")
    axes[2].legend(fontsize=7.5)

    fig.suptitle(
        "Both single-column references reproduce exactly and rank equivalently\n"
        "score values are not equal and are not claimed to be; the ordering is what is validated",
        fontsize=10.5, color=NAVY,
    )
    fig.tight_layout()
    source = pd.concat(
        [
            nearest.assign(estimator="nearest_signature")[
                ["estimator", "true_node", "score_reproduction_max_abs_error",
                 "cosine_identity_max_rel_error", "n_discordant_pairs_vs_cosine",
                 "top1_set_matches_cosine", "n_exact_ties_at_top", "exact_correct",
                 "degeneracy_aware_correct", "true_node_rank"]
            ],
            oracle.assign(estimator="oracle_ml").rename(
                columns={"n_discordant_pairs_vs_objective": "n_discordant_pairs_vs_cosine",
                         "top1_set_matches_objective": "top1_set_matches_cosine",
                         "score_max_abs_error_vs_reference": "score_reproduction_max_abs_error"}
            )[
                ["estimator", "true_node", "score_reproduction_max_abs_error",
                 "n_discordant_pairs_vs_cosine", "top1_set_matches_cosine",
                 "n_exact_ties_at_top", "exact_correct", "degeneracy_aware_correct", "true_node_rank"]
            ],
        ],
        ignore_index=True,
    )
    _save(fig, plots, "correctness", "p2b_fig12_reference_validation", source)


# --- ridge and lasso -----------------------------------------------------------


def figure_ridge_reference(tables: Path, plots: Path) -> None:
    """Normal equations against the SVD reference at the identical alpha."""
    frame = pd.read_csv(tables / "ridge_reference_comparison.csv")
    subset = frame[np.isclose(frame["magnitude_fraction"], HEADLINE_FRACTION)]

    fig, axes = plt.subplots(1, 2, figsize=(10.6, 4.2))
    for scaling, colour, marker in (("raw", NAVY, "o"), ("unit", AZURE, "s")):
        rows = subset[subset["column_scaling"] == scaling].sort_values("ridge_alpha_relative")
        axes[0].plot(
            rows["ridge_alpha_relative"], _floor(rows["coefficient_rel_difference_max"]),
            marker + "-", color=colour, label=f"{scaling} columns",
        )
        frozen = rows[rows["is_frozen_benchmark_alpha"]]
        axes[0].scatter(
            frozen["ridge_alpha_relative"], _floor(frozen["coefficient_rel_difference_max"]),
            s=140, facecolors="none", edgecolors=CORAL, lw=1.8, zorder=5,
        )
        axes[1].plot(
            rows["ridge_alpha_relative"], _floor(rows["prediction_difference_max"]),
            marker + "-", color=colour, label=f"{scaling}: prediction",
        )
        axes[1].plot(
            rows["ridge_alpha_relative"], _floor(rows["objective_difference_max"]),
            marker + "--", color=colour, alpha=0.6, label=f"{scaling}: objective",
        )
    axes[0].axhline(1e-6, color=CORAL, ls=":", lw=1.0)
    axes[0].set_ylabel("max relative coefficient difference")
    axes[1].set_ylabel("max absolute prediction / objective difference")
    for axis in axes:
        axis.set_xscale("log")
        axis.set_yscale("log")
        axis.set_xlabel(r"$\alpha_{\mathrm{rel}}$ (both routes at the identical $\alpha$)")
        axis.legend(fontsize=7.5)
    axes[0].set_title("Coefficients")
    axes[1].set_title("Predictions and objective")
    axes[0].text(
        1.2e-12, 3e-11, "circled = frozen benchmark alpha", color=CORAL, fontsize=7.5,
    )
    axes[0].text(1.2e-12, 1.4e-6, "1e-6", color=CORAL, fontsize=7)
    fig.suptitle(
        r"Ridge normal equations vs $V\,\mathrm{diag}(\sigma_i/(\sigma_i^2+\alpha))\,U^{\top}y$ at the same $\alpha$"
        "\nexact to 4e-11 at the locked alpha; crossing the 1e-6 line near "
        r"$\alpha_{\mathrm{rel}}=10^{-9}$, which is inside the selection grid",
        fontsize=10.5, color=NAVY,
    )
    fig.tight_layout()
    _save(fig, plots, "regularisation", "p2b_fig13_ridge_normal_vs_svd", subset)


def figure_ridge_path(tables: Path, plots: Path) -> None:
    """Localisation and shrinkage along the ridge alpha path."""
    frame = pd.read_csv(tables / "ridge_alpha_path.csv")
    subset = frame[np.isclose(frame["magnitude_fraction"], HEADLINE_FRACTION)]

    fig, axes = plt.subplots(1, 3, figsize=(13.2, 4.0))
    for scaling, colour, marker in (("raw", NAVY, "o"), ("unit", AZURE, "s")):
        rows = subset[subset["column_scaling"] == scaling].sort_values("ridge_alpha_relative")
        frozen = float(rows[rows["is_frozen_benchmark_alpha"]]["ridge_alpha_relative"].iloc[0])
        axes[0].plot(rows["ridge_alpha_relative"], rows["raw_exact_accuracy"], marker + "-", color=colour, label=f"{scaling}: raw exact")
        axes[0].plot(
            rows["ridge_alpha_relative"],
            rows["degeneracy_aware_accuracy"],
            marker + "--",
            color=colour,
            alpha=0.6,
            label=f"{scaling}: degeneracy-aware",
        )
        axes[1].plot(rows["ridge_alpha_relative"], rows["support_size_median_at_1e-3"], marker + "-", color=colour, label=scaling)
        axes[2].plot(
            rows["ridge_alpha_relative"],
            rows["relative_reconstruction_residual_median"],
            marker + "-",
            color=colour,
            label=f"{scaling}: residual",
        )
        axes[2].plot(
            rows["ridge_alpha_relative"],
            rows["coefficient_norm_median"],
            marker + "--",
            color=colour,
            alpha=0.6,
            label=f"{scaling}: $\\|x\\|_2$",
        )
        for axis in axes:
            axis.axvline(frozen, color=CORAL, ls=":", lw=1.2, zorder=2)
    axes[0].axhline(STRUCTURAL_CEILING, color=CORAL, ls="--", lw=1.0)
    axes[0].set_ylabel("accuracy")
    axes[0].set_ylim(0, 1.05)
    axes[0].set_title("Localisation")
    axes[1].set_ylabel(r"median support size at $10^{-3}$ relative")
    axes[1].set_title("Support")
    axes[2].set_yscale("log")
    axes[2].set_ylabel("median value")
    axes[2].set_title("Fit and shrinkage")
    for axis in axes:
        axis.set_xscale("log")
        axis.set_xlabel(r"$\alpha_{\mathrm{rel}}$")
        axis.legend(fontsize=7)
    fig.suptitle(
        "Ridge alpha path on LL0, frozen benchmark alpha marked (dotted)\n"
        "the frozen value sits on the flat part of the curve; ridge is a poor localiser at every alpha",
        fontsize=10.5, color=NAVY,
    )
    fig.tight_layout()
    _save(fig, plots, "regularisation", "p2b_fig14_ridge_alpha_path", subset)


def figure_lasso_path(tables: Path, plots: Path) -> None:
    """LASSO KKT validity and the lambda -> 0 path."""
    path = pd.read_csv(tables / "lasso_alpha_path.csv")
    cases = pd.read_csv(tables / "lasso_kkt_cases.csv")
    subset = path[np.isclose(path["magnitude_fraction"], HEADLINE_FRACTION)]
    case_subset = cases[np.isclose(cases["magnitude_fraction"], HEADLINE_FRACTION)]

    fig, axes = plt.subplots(1, 3, figsize=(13.2, 4.0))
    for scaling, colour, marker in (("raw", NAVY, "o"), ("unit", AZURE, "s")):
        rows = subset[subset["column_scaling"] == scaling].sort_values("lasso_alpha")
        frozen = float(rows[rows["is_frozen_benchmark_alpha"]]["lasso_alpha"].iloc[0])
        axes[0].plot(rows["lasso_alpha"], rows["raw_exact_accuracy"], marker + "-", color=colour, label=f"{scaling}: raw exact")
        axes[0].plot(
            rows["lasso_alpha"],
            rows["singleton_conditioned_accuracy"],
            marker + "--",
            color=colour,
            alpha=0.6,
            label=f"{scaling}: singleton-conditioned",
        )
        axes[1].plot(rows["lasso_alpha"], rows["support_size_median"], marker + "-", color=colour, label=f"{scaling}: support")
        axes[1].plot(
            rows["lasso_alpha"],
            rows["median_true_node_rank"],
            marker + "--",
            color=colour,
            alpha=0.6,
            label=f"{scaling}: true-node rank",
        )
        axes[2].plot(rows["lasso_alpha"], _floor(rows["max_kkt_violation"]), marker + "-", color=colour, label=f"{scaling}: repaired route")
        for axis in axes:
            axis.axvline(frozen, color=CORAL, ls=":", lw=1.2, zorder=2)
    for scaling, colour in (("raw", NAVY), ("unit", AZURE)):
        v1 = case_subset[(case_subset["column_scaling"] == scaling) & (case_subset["solver_variant"] == "v1")]
        if len(v1):
            axes[2].scatter(
                v1["lasso_alpha"], _floor(v1["max_kkt_violation"]),
                s=60, facecolors="none", edgecolors=colour, lw=1.4, zorder=5,
                label=f"{scaling}: v1 coordinate descent",
            )
    axes[2].axhline(1e-6, color=CORAL, ls="--", lw=1.0)
    axes[0].axhline(STRUCTURAL_CEILING, color=CORAL, ls="--", lw=1.0)
    axes[0].set_ylabel("accuracy")
    axes[0].set_ylim(0, 1.05)
    axes[0].set_title("Localisation")
    axes[1].set_ylabel("median value")
    axes[1].set_title("Support and rank")
    axes[2].set_yscale("log")
    axes[2].set_ylabel("maximum relative KKT violation")
    axes[2].set_title("Optimality at the requested lambda")
    for axis in axes:
        axis.set_xscale("log")
        axis.set_xlabel(r"$\lambda$")
        axis.legend(fontsize=7)
    fig.suptitle(
        "LASSO lambda path on LL0, frozen benchmark lambda marked (dotted)\n"
        "the repaired route satisfies the KKT conditions at every lambda; the shipped v1 route does not",
        fontsize=10.5, color=NAVY,
    )
    fig.tight_layout()
    _save(fig, plots, "regularisation", "p2b_fig15_lasso_lambda_path", subset)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--study-root", type=Path, default=DEFAULT_STUDY)
    parser.add_argument("--dataset", default=DEFAULT_DATASET)
    args = parser.parse_args()

    study = args.study_root / args.dataset
    tables = study / "tables" / "phase2b"
    plots = study / "plots" / "phase2b"
    if not tables.is_dir():
        raise FileNotFoundError(f"Phase 2B tables not found: {tables}")

    for builder in (
        figure_scaling_accuracy,
        figure_support_distribution,
        figure_objective_comparison,
        figure_disagreement,
        figure_rank_comparison,
        figure_representative_vectors,
        figure_column_norm,
        figure_coherence,
        figure_optimal_face,
        figure_face_tolerance,
        figure_solver_correctness,
        figure_reference_validation,
        figure_ridge_reference,
        figure_ridge_path,
        figure_lasso_path,
    ):
        print(f"  {builder.__name__} ...", flush=True)
        builder(tables, plots)

    print(f"\nwrote figures to {plots}")


if __name__ == "__main__":
    main()
