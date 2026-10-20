"""P4P paper-surface style (docs/FIGURE_GUIDE.md, 'Reusable Matplotlib foundation').

DejaVu Sans is used deliberately (not Inter) so the new figures match the
reused 2026-09-29 paper suite, which embeds DejaVu Sans as TrueType.
"""
from __future__ import annotations

import hashlib
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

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
WIDTH_MM = 144.0
WIDTH_IN = WIDTH_MM / 25.4
PNG_DPI = 400


def apply_style() -> None:
    plt.rcdefaults()
    plt.rcParams.update({
        "font.family": "sans-serif",
        "font.sans-serif": ["DejaVu Sans"],
        "font.size": 8.0,
        "axes.labelsize": 8.0,
        "axes.titlesize": 8.6,
        "axes.titlepad": 4.0,
        "xtick.labelsize": 7.5,
        "ytick.labelsize": 7.5,
        "xtick.major.width": 0.6,
        "ytick.major.width": 0.6,
        "xtick.major.size": 2.8,
        "ytick.major.size": 2.8,
        "xtick.minor.size": 1.6,
        "ytick.minor.size": 1.6,
        "legend.fontsize": 7.5,
        "axes.linewidth": 0.65,
        "lines.linewidth": 1.25,
        "axes.labelcolor": P4P["grey_navy"],
        "axes.edgecolor": P4P["grey_navy"],
        "axes.titlecolor": P4P["navy"],
        "xtick.color": P4P["grey_navy"],
        "ytick.color": P4P["grey_navy"],
        "legend.frameon": False,
        "text.color": P4P["navy"],
        "figure.facecolor": "white",
        "axes.facecolor": "white",
        "savefig.facecolor": "white",
        "savefig.transparent": False,
        "pdf.fonttype": 42,
        "ps.fonttype": 42,
        "svg.fonttype": "none",
        "svg.hashsalt": "p4p",
        "axes.grid": False,
        "mathtext.default": "regular",
    })


def finish(ax, grid_axis: str | None = None) -> None:
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    if grid_axis:
        ax.grid(axis=grid_axis, color=P4P["pipe_grey"], linewidth=0.5, alpha=0.6, zorder=0)
    ax.set_axisbelow(True)


def panel_title(ax, letter: str, text: str, pad: float = 4.0) -> None:
    """Bold '(a)' label plus a neutral heading, top-left (FIGURE_GUIDE 'Titles and panel labels')."""
    ax.set_title(r"$\mathbf{(" + letter + r")}$ " + text, loc="left", fontsize=8.6,
                 color=P4P["navy"], pad=pad)


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def export(fig, stem: Path) -> list[dict]:
    stem.parent.mkdir(parents=True, exist_ok=True)
    outs = []
    for suffix in (".pdf", ".svg", ".png"):
        path = stem.with_suffix(suffix)
        if path.exists():
            raise FileExistsError(f"refusing to overwrite {path}")
        kw = {"facecolor": "white"}  # exact canvas: placed width = 144 mm, no tight re-cropping
        if suffix == ".png":
            kw["dpi"] = PNG_DPI
        fig.savefig(path, **kw)
        outs.append({"path": path.name, "format": suffix[1:], "sha256": sha256(path)})
    plt.close(fig)
    return outs
