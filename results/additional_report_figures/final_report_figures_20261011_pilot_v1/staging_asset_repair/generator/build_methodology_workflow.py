"""Build a compact, two-lane P4P methodology workflow schematic.

The truth-generation lane and inversion lane remain distinct until their
outputs meet at study-selected estimator alternatives. Experimental factors
are shown as study-specific contrasts, not as a sequential factorial design.

Alt text: GIS-informed Parent inputs branch to separately selected truth and
inversion representations. Nonlinear hydraulic observations, with optional
noise, and inversion candidates with finite-difference sensitivities feed
study-selected linear or nonlinear estimators. Hydraulic validity,
localisation ambiguity, shortlist coverage, inspection burden, and runtime
are then evaluated. A note keeps the historical Semester 1 45-node benchmark
separate from the controlled 45-node Map.
"""
from __future__ import annotations

import argparse
from pathlib import Path
import sys

import matplotlib.pyplot as plt
from matplotlib.patches import FancyArrowPatch, Rectangle

sys.path.insert(0, str(Path(__file__).parent))
from p4p_style import P4P, apply_style  # noqa: E402


MM = 1 / 25.4
WIDTH_MM = 160.0
HEIGHT_MM = 76.0


def add_box(ax, x, y, width, height, title, lines=(), *,
            edge=None, linestyle="-", title_size=8.2, body_size=7.5,
            line_gap=2.9, title_y=None, linewidth=0.8):
    edge = edge or P4P["navy"]
    ax.add_patch(Rectangle((x, y), width, height, facecolor="white",
                           edgecolor=edge, linewidth=linewidth,
                           linestyle=linestyle, zorder=2))
    left = x + 1.6
    if title_y is None:
        title_y = y + height - 3.5
    ax.text(left, title_y, title, ha="left", va="top", fontsize=title_size,
            fontweight="bold", color=P4P["navy"], zorder=3)
    body_top = title_y - 3.6
    for index, line in enumerate(lines):
        ax.text(left, body_top - index * line_gap, line, ha="left", va="top",
                fontsize=body_size, color=P4P["grey_navy"], zorder=3)


def add_arrow(ax, start, end, *, color=None, linestyle="-", linewidth=0.8,
              mutation_scale=6.5):
    ax.add_patch(FancyArrowPatch(start, end, arrowstyle="-|>",
                                 mutation_scale=mutation_scale,
                                 linewidth=linewidth,
                                 linestyle=linestyle,
                                 color=color or P4P["navy"],
                                 shrinkA=0, shrinkB=0, zorder=1))


def build(force=False):
    apply_style()
    fig, ax = plt.subplots(figsize=(WIDTH_MM * MM, HEIGHT_MM * MM))
    fig.patch.set_facecolor("white")
    ax.set_facecolor("white")
    ax.set_xlim(0, WIDTH_MM)
    ax.set_ylim(0, HEIGHT_MM)
    ax.axis("off")

    ax.text(3, 73.2,
            "Study-specific contrasts (not a complete factorial): representation | estimator | candidate pool | truth location",
            ha="left", va="top", fontsize=7.5, color=P4P["navy"])
    ax.text(3, 69.9,
            "leak magnitude | noise | sensor availability",
            ha="left", va="top", fontsize=7.5, color=P4P["grey_navy"])
    ax.plot([3, 157], [67.4, 67.4], color=P4P["pipe_grey"], linewidth=0.55)

    add_box(ax, 3, 24, 25, 30, "Parent network",
            ("GIS-derived", "topology", "imputed", "hydraulic data", "uncalibrated",
             "demand states", "sensor layout"), line_gap=2.7)
    add_box(ax, 31, 46, 27, 19, "Truth network",
            ("Parent / Exact", "or Map", "selected per study"), line_gap=2.8)
    add_box(ax, 31, 14, 27, 19, "Inversion model",
            ("Parent / Exact", "or Map", "selected per study"),
            edge=P4P["grey_navy"], linestyle=(0, (3, 2)), line_gap=2.8)

    add_box(ax, 61, 43, 31, 22, "Forward model",
            ("controlled nonlinear", "baseline + leak solves", "sensor head residual",
             "optional synthetic", "noise -> y"), line_gap=2.65)
    add_box(ax, 61, 13, 31, 23, "Sensitivity matrix A",
            ("finite-difference", "candidate pool", "study-defined"),
            edge=P4P["grey_navy"], linestyle=(0, (3, 2)), line_gap=2.8)

    ax.add_patch(Rectangle((96, 13), 32, 52, facecolor="white",
                           edgecolor=P4P["pipe_grey"], linewidth=0.65,
                           zorder=0))
    ax.text(97.6, 62.8, "Selected estimators", ha="left", va="top",
            fontsize=8.2, fontweight="bold", color=P4P["navy"], zorder=3)
    ax.text(97.6, 59.7, "selected as applicable", ha="left", va="top",
            fontsize=7.5, color=P4P["grey_navy"], zorder=3)
    add_box(ax, 98, 41, 29, 15, "Linear estimators",
            ("use A and y",), line_gap=2.8, title_y=52.8)
    add_box(ax, 98, 17, 29, 22, "One-sparse fit",
            ("fit observed y", "nonlinear hydraulic", "solve per candidate",
             "A projections", "initialise each fit"),
            edge=P4P["blue"], linestyle=(0, (3, 2)), line_gap=2.5,
            title_y=35.5)

    add_box(ax, 131, 23, 26, 33, "Evaluation",
            ("hydraulic validity", "localisation / ties", "ambiguity", "Top-k coverage",
             "inspection burden", "computational cost"),
            title_size=8.0, body_size=7.5, line_gap=2.75,
            title_y=52.5, linewidth=0.8)

    ax.plot([28, 29.5], [39, 39], color=P4P["navy"], linewidth=0.8, zorder=1)
    ax.plot([29.5, 29.5], [17.5, 48.5], color=P4P["navy"], linewidth=0.8, zorder=1)
    add_arrow(ax, (29.5, 48.5), (31, 48.5), color=P4P["navy"])
    add_arrow(ax, (29.5, 17.5), (31, 17.5), color=P4P["grey_navy"],
              linestyle=(0, (3, 2)))
    add_arrow(ax, (58, 48.5), (61, 48.5), color=P4P["navy"])
    add_arrow(ax, (58, 17.5), (61, 17.5), color=P4P["grey_navy"],
              linestyle=(0, (3, 2)))

    add_arrow(ax, (92, 45.5), (96, 48.5), color=P4P["navy"])
    add_arrow(ax, (92, 19), (96, 28), color=P4P["grey_navy"],
              linestyle=(0, (3, 2)))

    add_arrow(ax, (127, 48.5), (131, 48.5), color=P4P["navy"])
    add_arrow(ax, (127, 28), (131, 30.5), color=P4P["blue"],
              linestyle=(0, (3, 2)))

    ax.plot([3, 157], [10.2, 10.2], color=P4P["pipe_grey"], linewidth=0.55)
    ax.text(3, 7.7,
            "Historical Semester 1 45-node benchmark: separate lineage, not the controlled 45-node Map.",
            ha="left", va="top", fontsize=7.5, color=P4P["grey_navy"])

    fig.subplots_adjust(left=0, right=1, bottom=0, top=1)
    output_dir = Path(__file__).parent.parent / "figures"
    output_dir.mkdir(parents=True, exist_ok=True)
    pdf_path = output_dir / "methodology_workflow.pdf"
    svg_path = output_dir / "methodology_workflow.svg"
    for path in (pdf_path, svg_path):
        if path.exists() and not force:
            raise FileExistsError(f"Refusing to overwrite {path}; pass --force to rebuild")

    fig.savefig(pdf_path, facecolor="white", metadata={
        "Title": "P4P methodology workflow for pressure-based leak localisation",
        "Subject": "Separate hydraulic observation generation and inversion workflows",
        "Keywords": "Parent, Exact, Map, hydraulic modelling, leak localisation",
    })
    fig.savefig(svg_path, facecolor="white", metadata={
        "Title": "P4P methodology workflow for pressure-based leak localisation",
        "Description": (
            "GIS-informed Parent inputs branch to separate truth and inversion "
            "representations. Nonlinear sensor observations with optional noise "
            "and candidate sensitivities feed study-selected linear or nonlinear "
            "estimators, followed by hydraulic and localisation evaluation. The "
            "historical Semester 1 45-node network is distinct from the controlled Map."
        ),
    })
    plt.close(fig)
    print(pdf_path)
    print(svg_path)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--force", action="store_true",
                        help="replace existing PDF and SVG exports")
    build(force=parser.parse_args().force)