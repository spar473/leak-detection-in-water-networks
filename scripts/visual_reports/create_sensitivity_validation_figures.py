#!/usr/bin/env python3
"""Figures for Phase 2A of the point-estimation model-validation study.

Every figure is generated from a persisted table written by
``benchmarks/run_sensitivity_validation.py``, so a plot can be changed without
re-running a hydraulic solve. Each figure answers one question, named in its
title, and writes its own source table alongside the image.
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

PRODUCTION_EPSILON = 1e-5
PRODUCTION_ROOT_TOLERANCE = 1e-9
SENSOR_NOISE_SD = 1e-4
N_SENSORS = 12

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

MACHINE_EPSILON = np.finfo(float).eps


def _floor(values: np.ndarray, level: float) -> np.ndarray:
    """Clamp exact zeros to a plotting floor so a log axis can show them."""
    values = np.asarray(values, dtype=float)
    return np.where(values <= 0.0, level, values)


def figure_pair_cosine(tables: Path, plots: Path) -> None:
    """The core gate figure: does the Jacobian invent separability between twins?"""
    frame = pd.read_csv(tables / "finite_difference_pair_cosines.csv")
    structural = frame[frame["is_structural"]].copy()
    other = frame[~frame["is_structural"]].copy()
    floor_level = MACHINE_EPSILON / 8.0

    fig, axes = plt.subplots(1, 2, figsize=(10.2, 4.2), sharey=True)
    for axis, (subset, title) in zip(
        axes,
        (
            (structural, "Structurally equivalent pairs\n(true value is exactly 0)"),
            (other, "Cosine-close but NOT structurally equivalent\n(true value is > 0)"),
        ),
    ):
        for pair, group in subset.groupby("pair"):
            for scheme, style in (("forward", "-o"), ("central", "--s")):
                run = group[group["scheme"] == scheme].sort_values("epsilon")
                if run.empty:
                    continue
                axis.plot(
                    run["epsilon"],
                    _floor(run["one_minus_cos"].to_numpy(), floor_level),
                    style,
                    markersize=3.4,
                    linewidth=1.1,
                    alpha=0.85,
                    label=f"{pair} ({scheme})",
                )
        axis.set_xscale("log")
        axis.set_yscale("log")
        axis.invert_xaxis()
        axis.axvline(PRODUCTION_EPSILON, color="crimson", linewidth=1.0, alpha=0.7)
        axis.axhline(MACHINE_EPSILON, color="grey", linewidth=0.9, linestyle=":")
        axis.set_xlabel(r"finite-difference step $\epsilon$  (m$^3$/s)")
        axis.set_title(title)
    axes[0].set_ylabel(r"$1-\cos(a_i,a_j)$")
    axes[0].annotate(
        "production\n$\\epsilon=10^{-5}$",
        xy=(PRODUCTION_EPSILON, 1e-13),
        fontsize=7.5,
        color="crimson",
        ha="center",
    )
    axes[0].annotate("machine epsilon", xy=(1e-3, MACHINE_EPSILON * 1.6), fontsize=7.5, color="grey")
    axes[1].legend(fontsize=6.6, ncol=2, loc="lower left")
    fig.suptitle(
        "Finite differencing does not manufacture separability between structurally equivalent candidates",
        fontsize=11,
        y=1.02,
    )
    fig.savefig(plots / "correctness" / "fig01_twin_pair_cosine_vs_epsilon.png")
    plt.close(fig)
    frame.to_csv(plots / "correctness" / "fig01_source.csv", index=False)


def figure_jacobian_convergence(tables: Path, plots: Path) -> None:
    """Order-of-accuracy check for the two differencing schemes."""
    frame = pd.read_csv(tables / "finite_difference_convergence.csv")
    fig, axis = plt.subplots(figsize=(6.0, 4.2))
    for scheme, style, colour in (("forward", "-o", "#2b6cb0"), ("central", "--s", "#b7791f")):
        run = frame[frame["scheme"] == scheme].sort_values("epsilon")
        axis.plot(
            run["epsilon"],
            run["matrix_relative_error_vs_reference"],
            style,
            color=colour,
            markersize=4,
            label=f"{scheme} difference",
        )
    reference = frame["epsilon"].max()
    guide = np.array(sorted(frame["epsilon"].unique()))
    axis.plot(guide, guide / reference * 3.0, ":", color="grey", linewidth=1.0, label=r"$O(\epsilon)$ guide")
    axis.plot(guide, (guide / reference) ** 2 * 3.0, "-.", color="grey", linewidth=1.0, label=r"$O(\epsilon^2)$ guide")
    axis.axvline(PRODUCTION_EPSILON, color="crimson", linewidth=1.0, alpha=0.7)
    axis.set_xscale("log")
    axis.set_yscale("log")
    axis.invert_xaxis()
    axis.set_xlabel(r"finite-difference step $\epsilon$  (m$^3$/s)")
    axis.set_ylabel(r"$\|A_\epsilon - A_{\mathrm{ref}}\|_F\ /\ \|A_{\mathrm{ref}}\|_F$")
    axis.set_title(
        "Jacobian convergence: forward is first-order, central second-order\n"
        f"production forward/$\\epsilon=10^{{-5}}$ carries "
        f"{frame.loc[frame['is_production'], 'matrix_relative_error_vs_reference'].iloc[0]:.1%} matrix error"
    )
    axis.legend(fontsize=7.5)
    fig.savefig(plots / "correctness" / "fig02_jacobian_convergence.png")
    plt.close(fig)
    frame.to_csv(plots / "correctness" / "fig02_source.csv", index=False)


def figure_tolerance_convergence(tables: Path, plots: Path) -> None:
    """Where does the hydraulic solve stop changing, and what is its floor?"""
    convergence = pd.read_csv(tables / "hydraulic_tolerance_convergence.csv")
    floor = pd.read_csv(tables / "numerical_reproducibility_floor.csv")
    fig, axes = plt.subplots(1, 2, figsize=(10.2, 4.2))

    axis = axes[0]
    axis.plot(
        convergence["root_tolerance"],
        _floor(convergence["leak_continuity_residual_m3s_max"].to_numpy(), 1e-18),
        "-o",
        markersize=4,
        label="continuity residual (m$^3$/s)",
    )
    axis.plot(
        convergence["root_tolerance"],
        _floor(convergence["leak_energy_residual_m_max"].to_numpy(), 1e-18),
        "-s",
        markersize=4,
        label="energy residual (m)",
    )
    axis.axvline(PRODUCTION_ROOT_TOLERANCE, color="crimson", linewidth=1.0, alpha=0.7)
    axis.set_xscale("log")
    axis.set_yscale("log")
    axis.invert_xaxis()
    axis.set_xlabel("root-finder tolerance")
    axis.set_ylabel("achieved residual")
    axis.set_title("The two residual components differ by\norders of magnitude and by units")
    axis.legend(fontsize=7.5)

    axis = axes[1]
    for magnitude, group in floor.groupby("magnitude"):
        run = group.sort_values("root_tolerance")
        axis.plot(
            run["root_tolerance"],
            run["relative_spread_max"],
            "-o",
            markersize=4,
            label=f"leak = {magnitude:.2e} m$^3$/s",
        )
    axis.axvline(PRODUCTION_ROOT_TOLERANCE, color="crimson", linewidth=1.0, alpha=0.7)
    axis.set_xscale("log")
    axis.set_yscale("log")
    axis.invert_xaxis()
    axis.set_xlabel("root-finder tolerance")
    axis.set_ylabel("max relative spread across solve routes")
    axis.set_title("Numerical reproducibility floor\n(warm vs cold vs perturbed start)")
    axis.legend(fontsize=7.5)
    fig.suptitle(
        "Hydraulic tolerance-convergence study: the floor that sets the nonlinear tie tolerance",
        fontsize=11,
        y=1.02,
    )
    fig.savefig(plots / "correctness" / "fig03_hydraulic_tolerance_convergence.png")
    plt.close(fig)


def figure_equivalence_separation(tables: Path, plots: Path) -> None:
    """Structural vs merely-close, on the nonlinear ground truth."""
    frame = pd.read_csv(tables / "hydraulic_equivalence_pairs.csv.gz")
    structural = pd.read_csv(tables / "structural_equivalence_classes.csv")
    members = {
        tuple(sorted((int(a), int(b))))
        for row in structural[structural["size"] > 1]["members"]
        for group in [sorted(int(v) for v in str(row).split(","))]
        for i, a in enumerate(group)
        for b in group[i + 1 :]
    }
    frame["is_structural"] = [
        tuple(sorted((int(a), int(b)))) in members
        for a, b in zip(frame["source_node"], frame["target_node"])
    ]
    subset = frame[frame["magnitude_fraction"] == 0.10]

    fig, axis = plt.subplots(figsize=(7.2, 4.4))
    bins = np.logspace(-16, 0, 65)
    axis.hist(
        _floor(subset.loc[~subset["is_structural"], "relative_residual"].to_numpy(), 1e-16),
        bins=bins,
        color="#2b6cb0",
        alpha=0.75,
        label=f"not structurally equivalent (n={int((~subset['is_structural']).sum())})",
    )
    axis.hist(
        _floor(subset.loc[subset["is_structural"], "relative_residual"].to_numpy(), 1e-16),
        bins=bins,
        color="#c53030",
        alpha=0.85,
        label=f"structurally equivalent (n={int(subset['is_structural'].sum())})",
    )
    axis.set_xscale("log")
    axis.set_yscale("log")
    axis.set_xlabel(r"relative residual of nonlinear cross-fit  $\min_q\|y_i-f_{NL}(q e_j)\|/\|y_i\|$")
    axis.set_ylabel("candidate pairs")
    axis.set_title(
        "Structural equivalence is separated from mere closeness by nine orders of magnitude\n"
        "nonlinear ground truth, 10% leak, no Jacobian involved"
    )
    axis.legend(fontsize=7.5, loc="upper left")
    axis.axvspan(1e-16, 1e-12, color="grey", alpha=0.12)
    axis.annotate("solver\nnumerical floor", xy=(2e-15, 1.4), fontsize=7, color="dimgrey", ha="center")
    fig.savefig(plots / "correctness" / "fig04_structural_vs_close.png")
    plt.close(fig)
    subset.to_csv(plots / "correctness" / "fig04_source.csv", index=False)


def figure_tolerance_artefact(tables: Path, plots: Path) -> None:
    """The blocking finding: loose hydraulic tolerance manufactures false separability."""
    frame = pd.read_csv(tables / "jacobian_tolerance_sensitivity.csv").sort_values("root_tolerance")
    ceiling = float(frame["structural_raw_ceiling"].iloc[0])

    fig, axes = plt.subplots(1, 2, figsize=(10.6, 4.3))

    axis = axes[0]
    axis.plot(
        frame["root_tolerance"],
        frame["within_class_column_gap_relative"],
        "-o",
        color="#553c9a",
        markersize=4,
    )
    axis.axvline(PRODUCTION_ROOT_TOLERANCE, color="crimson", linewidth=1.0, alpha=0.8)
    axis.axhline(np.finfo(float).eps, color="grey", linestyle=":", linewidth=0.9)
    axis.annotate("machine epsilon", xy=(1e-7, np.finfo(float).eps * 1.8), fontsize=7, color="grey")
    axis.annotate(
        "production\n$10^{-9}$", xy=(PRODUCTION_ROOT_TOLERANCE, 1e-6), fontsize=7.5, color="crimson", ha="center"
    )
    axis.set_xscale("log")
    axis.set_yscale("log")
    axis.invert_xaxis()
    axis.set_xlabel("root-finder tolerance used to build $A$")
    axis.set_ylabel(r"$\max\|a_i-a_j\|/\|a\|$  within structural classes")
    axis.set_title("Structurally identical columns are only\nidentical once the solve is tight enough")

    axis = axes[1]
    axis.plot(
        frame["root_tolerance"],
        frame["ll0_raw_exact_accuracy"],
        "-o",
        color="#2b6cb0",
        markersize=4,
        label="LL0 raw exact accuracy",
    )
    axis.plot(
        frame["root_tolerance"],
        frame["ll0_degeneracy_aware_accuracy"],
        "--s",
        color="#2f855a",
        markersize=4,
        label="LL0 degeneracy-aware accuracy",
    )
    axis.axhline(ceiling, color="black", linestyle="-.", linewidth=1.2, label=f"structural ceiling = {ceiling:.3f}")
    axis.axvline(PRODUCTION_ROOT_TOLERANCE, color="crimson", linewidth=1.0, alpha=0.8)
    inflated = frame[frame["exceeds_structural_ceiling"]]
    if not inflated.empty:
        axis.fill_between(
            [inflated["root_tolerance"].min(), inflated["root_tolerance"].max()],
            0,
            1,
            color="crimson",
            alpha=0.08,
        )
        axis.annotate(
            "impossible region:\naccuracy above the\nstructural ceiling",
            xy=(2e-8, 0.30),
            fontsize=7.5,
            color="crimson",
            ha="center",
        )
    axis.set_xscale("log")
    axis.invert_xaxis()
    axis.set_ylim(0, 1.02)
    axis.set_xlabel("root-finder tolerance used to build $A$")
    axis.set_ylabel("accuracy, BVLS on the exact linear cell")
    axis.set_title("At the production tolerance the linear cell\nscores above what any estimator can achieve")
    axis.legend(fontsize=7.2, loc="lower left")

    fig.suptitle(
        "Blocking gate: the artefact is hydraulic solver tolerance, not the differencing scheme",
        fontsize=11,
        y=1.02,
    )
    fig.savefig(plots / "correctness" / "fig06_jacobian_tolerance_artefact.png")
    plt.close(fig)
    frame.to_csv(plots / "correctness" / "fig06_source.csv", index=False)


def figure_linearisation(tables: Path, plots: Path) -> None:
    """Where does the local-linear approximation start to fail?"""
    frame = pd.read_csv(tables / "linearisation_error.csv.gz")
    grouped = frame.groupby("magnitude_fraction")["relative_error"]
    summary = pd.DataFrame(
        {
            "median": grouped.median(),
            "q25": grouped.quantile(0.25),
            "q75": grouped.quantile(0.75),
            "p90": grouped.quantile(0.90),
        }
    ).reset_index()

    fig, axes = plt.subplots(1, 2, figsize=(10.4, 4.2))
    axis = axes[0]
    axis.fill_between(summary["magnitude_fraction"], summary["q25"], summary["q75"], alpha=0.25, color="#2b6cb0", label="IQR")
    axis.plot(summary["magnitude_fraction"], summary["median"], "-o", color="#2b6cb0", markersize=4, label="median")
    axis.plot(summary["magnitude_fraction"], summary["p90"], "--^", color="#c53030", markersize=4, label="p90")
    guide = summary["magnitude_fraction"].to_numpy()
    axis.plot(guide, guide * summary["median"].iloc[0] / guide[0], ":", color="grey", linewidth=1.0, label=r"$O(q)$ guide")
    for fraction in (0.05, 0.10, 0.20):
        axis.axvline(fraction, color="crimson", linewidth=0.8, alpha=0.5)
    axis.set_xscale("log")
    axis.set_yscale("log")
    axis.set_xlabel("leak magnitude (fraction of total consumer demand)")
    axis.set_ylabel(r"$E_{lin}=\|f_{NL}(qe_j)-qa_j\|/\|f_{NL}(qe_j)\|$")
    axis.set_title("Linearisation error grows linearly with leak size\nred lines mark the study's magnitudes")
    axis.legend(fontsize=7.5)

    axis = axes[1]
    study = frame[frame["magnitude_fraction"].isin([0.05, 0.10, 0.20])]
    axis.scatter(
        study["signal_to_noise"],
        study["relative_error"],
        s=9,
        alpha=0.5,
        c=study["magnitude_fraction"],
        cmap="viridis",
    )
    axis.axvline(3.0, color="crimson", linewidth=1.0)
    axis.annotate("3$\\sigma$ detection floor", xy=(3.2, 4e-3), fontsize=7.5, color="crimson", rotation=90)
    axis.set_xscale("log")
    axis.set_yscale("log")
    axis.set_xlabel(r"signal-to-noise  $\|y\|/(\sigma\sqrt{n_{sensors}})$")
    axis.set_ylabel(r"$E_{lin}$")
    axis.set_title("Weak-signature candidates carry the worst\nlinearisation error and the least signal")
    fig.suptitle("Linearisation error dominates measurement noise at every study magnitude", fontsize=11, y=1.02)
    fig.savefig(plots / "linearisation" / "fig05_linearisation_error.png")
    plt.close(fig)
    summary.to_csv(plots / "linearisation" / "fig05_source.csv", index=False)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--study-root", type=Path, default=DEFAULT_STUDY)
    parser.add_argument("--dataset", default=DEFAULT_DATASET)
    args = parser.parse_args()

    base = args.study_root / args.dataset
    tables = base / "tables"
    plots = base / "plots"
    for name in ("correctness", "linearisation"):
        (plots / name).mkdir(parents=True, exist_ok=True)

    figure_pair_cosine(tables, plots)
    figure_jacobian_convergence(tables, plots)
    figure_tolerance_convergence(tables, plots)
    figure_equivalence_separation(tables, plots)
    figure_tolerance_artefact(tables, plots)
    figure_linearisation(tables, plots)
    print(f"wrote figures under {plots}")


if __name__ == "__main__":
    main()
