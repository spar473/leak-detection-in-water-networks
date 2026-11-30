"""Shared 144 mm figure contract, set in Inter.

Inter is not shipped with the repository. Install it system-wide
(https://rsms.me/inter/, SIL Open Font License); the build stops if it is missing.
"""

import json
import os
import re
from pathlib import Path

os.environ.setdefault("MPLCONFIGDIR", str(Path(__file__).resolve().parent / ".cache"))
import matplotlib

matplotlib.use("Agg")
import matplotlib.font_manager as fm
import matplotlib.pyplot as plt
import numpy as np
from inputs import FigureStopped
from matplotlib.lines import Line2D
from matplotlib.text import Text
from matplotlib.ticker import FuncFormatter

MM = 1 / 25.4
INTER_SCALE = 0.88
MIN_TEXT_PT = 7
C = dict(navy="#0C0C48", blue="#1F2BD4", azure="#00CAEF", lavender="#A5AAEE", coral="#D8572A", grey="#62627A", pipe="#C8C8D8")
METHODS = ["linear_nearest_signature", "nonlinear_one_sparse"]
EST = {
    METHODS[0]: dict(color=C["navy"], ls="-", marker="o", label="Nearest signature"),
    METHODS[1]: dict(color=C["blue"], ls="--", marker="s", label="Nonlinear one-sparse"),
}
TRUTH = {
    "original_sensor_node": (C["navy"], "o", "Original sensor-node"),
    "original_non_sensor": (C["azure"], "s", "Original non-sensor"),
    "new_retained": (C["lavender"], "^", "Newly sampled"),
}


def apply():
    try:
        fm.findfont(fm.FontProperties(family="Inter"), fallback_to_default=False)
    except ValueError as error:
        raise FigureStopped("Inter is not installed; see https://rsms.me/inter/") from error
    plt.rcdefaults()
    plt.rcParams.update(
        {
            "font.family": "Inter",
            "font.size": 8,
            "axes.labelsize": 9,
            "xtick.labelsize": 8,
            "ytick.labelsize": 8,
            "legend.fontsize": 8,
            "axes.titlesize": 9,
            "axes.titlepad": 5,
            "axes.linewidth": 0.6,
            "lines.linewidth": 1.1,
            "lines.markersize": 3.5,
            "pdf.fonttype": 42,
            "ps.fonttype": 42,
            "svg.fonttype": "none",
            "svg.hashsalt": "report-figures-final",
            "mathtext.fontset": "custom",
            "mathtext.rm": "Inter",
            "mathtext.it": "Inter:italic",
            "mathtext.bf": "Inter:bold",
            "mathtext.sf": "Inter",
            "mathtext.fallback": None,
            "legend.frameon": False,
            "legend.columnspacing": 1.1,
            "legend.handletextpad": 0.5,
            "text.color": C["navy"],
            "axes.labelcolor": C["navy"],
            "axes.edgecolor": C["grey"],
            "xtick.color": C["grey"],
            "ytick.color": C["grey"],
        }
    )


def canvas(height=70):
    apply()
    return plt.figure(figsize=(144 * MM, height * MM))


def finish(ax):
    ax.spines[["top", "right"]].set_visible(False)
    ax.grid(axis="y", color=C["pipe"], linewidth=0.4, alpha=0.6)
    ax.set_axisbelow(True)


def percent(ax, label="Accuracy (%)"):
    ax.set_ylim(0, 1)
    ax.set_yticks([0, 0.25, 0.5, 0.75, 1])
    ax.yaxis.set_major_formatter(FuncFormatter(lambda v, _: f"{100 * v:.0f}"))
    ax.set_ylabel(label)
    finish(ax)


def heading(ax, letter, label):
    ax.set_title(f"({letter})  {label}", loc="left", fontweight="bold", fontsize=9)


def handle(method, **kwargs):
    spec = EST[method].copy()
    spec.update(kwargs)
    return Line2D([], [], **spec)


def points(ax, rows, x="plot_x", y="plot_y", lo=None, hi=None, **kwargs):
    """Record the actual plotted coordinates alongside their retained source rows."""
    fig = ax.figure
    kwargs.setdefault("clip_on", False)
    if not hasattr(fig, "_points"):
        fig._points = []
    for _, row in rows.iterrows():
        fig._points.append(
            {
                "source_row": int(row["_source_row"]),
                "series_id": row.get("series_id", ""),
                "x_column": x,
                "y_column": y,
                "x": float(row[x]),
                "y": float(row[y]),
                "lo": None if lo is None else float(row[lo]),
                "hi": None if hi is None else float(row[hi]),
                "lo_column": lo,
                "hi_column": hi,
            }
        )
    if lo:
        return ax.errorbar(rows[x], rows[y], yerr=np.array([rows[y] - rows[lo], rows[hi] - rows[y]]), **kwargs)
    return ax.plot(rows[x], rows[y], **kwargs)


def save(fig, out_dir, stem, source_key=None):
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    for t in fig.findobj(Text):
        if t.get_text():
            t.set_text(re.sub(r"(?<![A-Za-z])-(?=\d)", "−", t.get_text()))
            # Layouts were set for Times New Roman; Inter is wider at the same size.
            # Mathtext keeps its size so exponents stay at or above the 7 pt minimum.
            if "$" not in t.get_text():
                t.set_fontsize(max(MIN_TEXT_PT, t.get_fontsize() * INTER_SCALE))
    fig.canvas.draw()
    renderer = fig.canvas.get_renderer()
    texts = [t for t in fig.findobj(Text) if t.get_visible() and t.get_text()]
    clipped = []
    boxes = []
    for t in texts:
        # Matplotlib retains invisible out-of-range tick objects; they are not exported.
        if t.axes and t in t.axes.get_xticklabels() + t.axes.get_yticklabels():
            continue
        b = t.get_window_extent(renderer)
        if b.width and b.height and (b.x0 < -1 or b.y0 < -1 or b.x1 > fig.bbox.width + 1 or b.y1 > fig.bbox.height + 1):
            clipped.append(t.get_text())
        boxes.append(dict(text=t.get_text(), size_pt=t.get_fontsize(), bounds=list(b.bounds)))
    overlapping = []
    # Text.get_window_extent measures the glyphs only; an Annotation's own extent includes its leader line.
    extents = [(t.get_text(), Text.get_window_extent(t, renderer)) for t in texts]
    for i, (a, ba) in enumerate(extents):
        for b_text, bb in extents[i + 1 :]:
            w = min(ba.x1, bb.x1) - max(ba.x0, bb.x0)
            h = min(ba.y1, bb.y1) - max(ba.y0, bb.y0)
            # Line boxes include leading; touching boxes of stacked labels are not a collision.
            if w > 1 and h > 0.4 * min(ba.height, bb.height):
                overlapping.append([a, b_text])
    for ext in ["pdf", "svg", "png"]:
        fig.savefig(
            out / f"{stem}.{ext}", dpi=300, facecolor="white", metadata={"Creator": "Final report figures"} if ext == "pdf" else None
        )
        if ext == "svg":
            svg_path = out / f"{stem}.svg"
            text = svg_path.read_text(encoding="utf-8")
            svg_path.write_text("\n".join(line.rstrip() for line in text.splitlines()) + "\n", encoding="utf-8", newline="\n")
    meta = dict(
        width_mm=144,
        height_mm=float(fig.get_size_inches()[1] / MM),
        min_font_pt=min(t.get_fontsize() for t in texts),
        clipped_text=clipped,
        overlapping_text=overlapping,
        source_key=source_key,
        points=getattr(fig, "_points", []),
        texts=boxes,
    )
    if hasattr(fig, "_signature_plot"):
        meta["signature_plot"] = fig._signature_plot
    if hasattr(fig, "_data_plot"):
        meta["data_plot"] = fig._data_plot
    (out / f"{stem}.artists.json").write_text(json.dumps(meta, indent=2), encoding="utf-8", newline="\n")
    plt.close(fig)
    return meta
