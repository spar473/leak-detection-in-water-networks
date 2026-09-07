#!/usr/bin/env python3
"""Reusable Matplotlib foundation for the P4P figure standard.

This module is the executable form of the ``docs/FIGURE_GUIDE.md`` "Reusable
Matplotlib foundation" section: the palette tokens, the three surface profiles
(discussion, paper, presentation), the axis scaffolding rule, and the export
contract with its per-surface format, resolution, and canvas checks.

It exists so a new figure suite cannot silently drift from the standard, and so
the older repository figure module (``create_rejection_pilot_figures``) does not
have to be restyled in place. Existing frozen figures keep their own style.

The guide, not this module, remains the design authority; a retained result
package remains the scientific authority.
"""

from __future__ import annotations

from pathlib import Path

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt  # noqa: E402
from cycler import cycler  # noqa: E402
from matplotlib.colors import LinearSegmentedColormap  # noqa: E402

P4P = {
    "navy": "#0C0C48",
    "blue": "#1F2BD4",
    "azure": "#00CAEF",
    "mahina": "#A5AAEE",
    "pale_cyan": "#E5FAFD",
    "grey_navy": "#62627A",
    "coral": "#D8572A",
    "pipe_grey": "#C8C8D8",
    "white": "#FFFFFF",
}

P4P_SEQUENTIAL = LinearSegmentedColormap.from_list(
    "p4p_sequential",
    [P4P["white"], P4P["azure"], P4P["navy"]],
)

P4P_DIVERGING = LinearSegmentedColormap.from_list(
    "p4p_diverging",
    [
        (0.00, P4P["coral"]),
        (0.50, P4P["white"]),
        (0.75, P4P["azure"]),
        (1.00, P4P["navy"]),
    ],
)

PROFILES = {
    "discussion": {
        "font.size": 10.5,
        "axes.labelsize": 10.5,
        "axes.titlesize": 11.5,
        "axes.titlepad": 8.0,
        "xtick.labelsize": 9.5,
        "ytick.labelsize": 9.5,
        "xtick.major.width": 0.8,
        "ytick.major.width": 0.8,
        "xtick.major.size": 3.5,
        "ytick.major.size": 3.5,
        "legend.fontsize": 9.5,
        "axes.linewidth": 0.9,
        "lines.linewidth": 1.6,
    },
    "paper": {
        "font.size": 8.7,
        "axes.labelsize": 8.7,
        "axes.titlesize": 9.5,
        "axes.titlepad": 6.0,
        "xtick.labelsize": 8.0,
        "ytick.labelsize": 8.0,
        "xtick.major.width": 0.65,
        "ytick.major.width": 0.65,
        "xtick.major.size": 3.0,
        "ytick.major.size": 3.0,
        "legend.fontsize": 7.8,
        "axes.linewidth": 0.65,
        "lines.linewidth": 1.25,
    },
    "presentation": {
        "font.size": 14,
        "axes.labelsize": 16,
        "axes.titlesize": 18,
        "axes.titlepad": 8.0,
        "xtick.labelsize": 13,
        "ytick.labelsize": 13,
        "xtick.major.width": 0.9,
        "ytick.major.width": 0.9,
        "xtick.major.size": 4.0,
        "ytick.major.size": 4.0,
        "legend.fontsize": 13,
        "axes.linewidth": 0.9,
        "lines.linewidth": 2.2,
    },
}

GRID_WIDTHS = {
    "discussion": 0.70,
    "paper": 0.55,
    "presentation": 0.80,
}


def apply_p4p_style(surface: str) -> None:
    """Reset inherited styles and install the profile for ``surface``."""
    if surface not in PROFILES:
        raise ValueError(f"Unknown figure surface: {surface}")
    plt.rcdefaults()
    shared = {
        "font.family": "sans-serif",
        "font.sans-serif": ["Inter", "DejaVu Sans"],
        "axes.labelcolor": P4P["grey_navy"],
        "axes.edgecolor": P4P["grey_navy"],
        "axes.titlecolor": P4P["navy"],
        "axes.titleweight": "bold",
        "axes.grid": False,
        "axes.prop_cycle": cycler(
            color=[P4P["navy"], P4P["azure"], P4P["blue"], P4P["mahina"]]
        ),
        "xtick.color": P4P["grey_navy"],
        "ytick.color": P4P["grey_navy"],
        "legend.frameon": False,
        "text.color": P4P["navy"],
        "figure.facecolor": P4P["white"],
        "axes.facecolor": P4P["white"],
        "savefig.facecolor": P4P["white"],
        "savefig.edgecolor": P4P["white"],
        "savefig.transparent": False,
        "pdf.fonttype": 42,
        "ps.fonttype": 42,
        "svg.fonttype": "none",
        "svg.hashsalt": "p4p",
    }
    shared.update(PROFILES[surface])
    plt.rcParams.update(shared)


def finish_axis(
    axis: plt.Axes,
    *,
    surface: str,
    grid_axis: str | None = None,
) -> None:
    """Hide the top/right spines and add the single comparison-axis grid."""
    if surface not in GRID_WIDTHS:
        raise ValueError(f"Unknown figure surface: {surface}")
    axis.spines["top"].set_visible(False)
    axis.spines["right"].set_visible(False)
    if grid_axis is not None:
        axis.grid(
            axis=grid_axis,
            color=P4P["pipe_grey"],
            linewidth=GRID_WIDTHS[surface],
            alpha=0.55,
            zorder=0,
        )
    axis.set_axisbelow(True)


def export_figure(
    figure: plt.Figure,
    stem: Path,
    surface: str,
    *,
    expected_canvas: tuple[float, float] | None = None,
    overwrite: bool = False,
) -> list[Path]:
    """Write the surface's declared formats and return the written paths.

    Discussion exports PDF + 180 dpi PNG, paper exports PDF + SVG + 350 dpi PNG,
    both tight-cropped with a 0.06 in pad. Presentation exports an exact-canvas
    PDF + 300 dpi PNG and refuses a canvas that drifts more than 0.02 in from the
    measured slide placeholder.
    """
    if surface not in PROFILES:
        raise ValueError(f"Unknown figure surface: {surface}")

    if surface == "presentation":
        if expected_canvas is None:
            raise ValueError("Presentation export requires the measured canvas")
        actual_canvas = tuple(float(value) for value in figure.get_size_inches())
        if any(
            abs(actual - expected) > 0.02
            for actual, expected in zip(actual_canvas, expected_canvas, strict=True)
        ):
            raise ValueError(
                f"Canvas {actual_canvas} differs from {expected_canvas} by >0.02 in"
            )
        exports = [(".pdf", {}), (".png", {"dpi": 300})]
    else:
        dpi = 350 if surface == "paper" else 180
        suffixes = [".pdf", ".svg", ".png"] if surface == "paper" else [".pdf", ".png"]
        exports = []
        for suffix in suffixes:
            options: dict = {"bbox_inches": "tight", "pad_inches": 0.06}
            if suffix == ".png":
                options["dpi"] = dpi
            exports.append((suffix, options))

    outputs = [stem.with_suffix(suffix) for suffix, _ in exports]
    existing = [path for path in outputs if path.exists()]
    if existing and not overwrite:
        joined = ", ".join(str(path) for path in existing)
        raise FileExistsError(f"Refusing to overwrite existing figure(s): {joined}")

    stem.parent.mkdir(parents=True, exist_ok=True)
    for path, (_, options) in zip(outputs, exports, strict=True):
        figure.savefig(path, facecolor=P4P["white"], **options)
    return outputs
