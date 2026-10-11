"""P4P A4-report figure profile (docs/FIGURE_GUIDE.md, 'Final paper and report standard').

A4 LaTeX page, 25 mm margins -> \\textwidth = 160 mm. Figures are drawn on an exact
144 mm canvas (0.9\\textwidth, the report convention used by F10 and the 29 Sep suite) and
inserted with  \\includegraphics[width=0.9\\textwidth]{...}  so they print at 100 % scale.

Heights come from two standard rows so the suite reads as one set:
    ROW   = 62 mm  (one row of panels)
    TALL  = 118 mm (two rows, or map + staircase)

Typography (FIGURE_GUIDE paper column): Inter (TrueType, converted from the OFL-licensed
Inter OTF so it embeds as TrueType); base and axis labels 8.5 pt, ticks 7.5 pt,
legend/direct labels 7.5 pt, panel headings 9 pt with a bold "(a)".
Colours: the University of Auckland / P4P tokens in FIGURE_GUIDE 'Core colour system'.
"""
from __future__ import annotations

import glob
import hashlib
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.font_manager as fm  # noqa: E402
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.ticker import FuncFormatter  # noqa: E402

P4P = {
    "navy": "#0C0C48", "blue": "#1F2BD4", "azure": "#00CAEF", "mahina": "#A5AAEE",
    "pale_cyan": "#E5FAFD", "grey_navy": "#62627A", "coral": "#D8572A",
    "pipe_grey": "#C8C8D8", "white": "#FFFFFF",
}
MM = 1 / 25.4
WIDTH_MM, ROW_MM, TALL_MM = 144.0, 62.0, 118.0
PNG_DPI = 400

# Fixed semantic identities (FIGURE_GUIDE 'Stable semantic mappings'); never re-coloured per figure.
EST = {
    "linear_nearest_signature": dict(color=P4P["navy"], ls="-", marker="o", label="Nearest signature (linear)"),
    "nonlinear_one_sparse": dict(color=P4P["blue"], ls="--", marker="s", label="Nonlinear one-sparse"),
}
TRUTH = {
    "sensor_node": dict(color=P4P["navy"], marker="o", label="Sensor-node truths"),
    "non_sensor": dict(color=P4P["azure"], marker="s", label="Non-sensor truths"),
    "new_retained": dict(color=P4P["mahina"], marker="^", label="Newly sampled truths"),
}
# Metric is always encoded by line style + marker fill, never by colour.
METRIC = {"top1": dict(ls="-", filled=True), "within500": dict(ls=(0, (4, 2)), filled=False)}


def _register_inter() -> str:
    here = Path(__file__).parent / "fonts"
    ttf = sorted(glob.glob(str(here / "Inter-*.ttf")))
    if not ttf:
        return "DejaVu Sans"
    fm.fontManager.ttflist = [f for f in fm.fontManager.ttflist
                              if not (f.name.startswith("Inter") and f.fname.lower().endswith(".otf"))]
    for f in ttf:
        fm.fontManager.addfont(f)
    return "Inter"


def apply_style() -> str:
    family = _register_inter()
    plt.rcdefaults()
    plt.rcParams.update({
        "font.family": "sans-serif", "font.sans-serif": [family, "DejaVu Sans"],
        "mathtext.fontset": "custom", "mathtext.rm": family, "mathtext.it": f"{family}:italic",
        "mathtext.bf": f"{family}:bold", "mathtext.sf": family, "mathtext.default": "regular",
        "font.size": 8.5, "axes.labelsize": 8.5, "axes.titlesize": 9.0, "axes.titlepad": 4.0,
        "xtick.labelsize": 7.5, "ytick.labelsize": 7.5, "legend.fontsize": 7.5,
        "xtick.major.width": 0.65, "ytick.major.width": 0.65, "xtick.major.size": 3.0, "ytick.major.size": 3.0,
        "xtick.minor.size": 1.7, "ytick.minor.size": 1.7, "xtick.minor.width": 0.5, "ytick.minor.width": 0.5,
        "axes.linewidth": 0.65, "lines.linewidth": 1.25, "lines.markersize": 4.2,
        "axes.labelcolor": P4P["grey_navy"], "axes.edgecolor": P4P["grey_navy"], "axes.titlecolor": P4P["navy"],
        "xtick.color": P4P["grey_navy"], "ytick.color": P4P["grey_navy"], "text.color": P4P["navy"],
        "legend.frameon": False, "legend.handlelength": 2.2, "legend.columnspacing": 1.2,
        "legend.handletextpad": 0.5, "legend.borderaxespad": 0.2,
        "figure.facecolor": "white", "axes.facecolor": "white", "savefig.facecolor": "white",
        "savefig.transparent": False, "axes.grid": False,
        "pdf.fonttype": 42, "ps.fonttype": 42, "svg.fonttype": "none", "svg.hashsalt": "p4p",
        "figure.constrained_layout.h_pad": 0.03, "figure.constrained_layout.w_pad": 0.03,
        "figure.constrained_layout.hspace": 0.05, "figure.constrained_layout.wspace": 0.04,
    })
    return family


def figure(height_mm: float, **kw):
    return plt.figure(figsize=(WIDTH_MM * MM, height_mm * MM), layout="constrained", **kw)


def finish(ax, grid: str | None = "y") -> None:
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    if grid:
        ax.grid(axis=grid, color=P4P["pipe_grey"], linewidth=0.5, alpha=0.7, zorder=0)
    ax.set_axisbelow(True)


def heading(ax, letter: str, text: str) -> None:
    """Bold '(a)' plus a short neutral heading, flush left (no figure super-title)."""
    ax.set_title(r"$\mathbf{(" + letter + r")}$  " + text, loc="left", fontsize=9.0, color=P4P["navy"])


PCT = FuncFormatter(lambda v, _: f"{v * 100:.0f}")


def percent_axis(ax, label: str, lo: float = 0.0, hi: float = 1.0) -> None:
    ax.set_ylim(lo - 0.02, hi + 0.02)
    ax.set_yticks([0, 0.2, 0.4, 0.6, 0.8, 1.0])
    ax.yaxis.set_major_formatter(PCT)
    ax.set_ylabel(label)


def legend_top(fig, handles, ncol: int) -> None:
    fig.legend(handles=handles, loc="outside upper center", ncol=ncol, fontsize=7.5)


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
        kw = {"facecolor": "white"}  # exact canvas, no tight re-crop
        if suffix == ".png":
            kw["dpi"] = PNG_DPI
        fig.savefig(path, **kw)
        outs.append({"path": path.name, "format": suffix[1:], "sha256": sha256(path)})
    plt.close(fig)
    return outs
