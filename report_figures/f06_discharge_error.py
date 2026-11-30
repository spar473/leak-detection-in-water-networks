"""Port of the retained fig07 ECDF; no trial scoring or resampling."""

import numpy as np
from inputs import FigureStopped, frame
from matplotlib.lines import Line2D
from matplotlib.ticker import NullLocator
from style import EST, METHODS, C, canvas, handle, heading, percent, points, save

STEM = "f06_discharge_error"


def build(out_dir):
    d = frame("discharge")
    for method, count in zip(METHODS, [72, 87], strict=True):
        s = d[d.series_id.eq(f"a:{method}:correct_location")]
        if len(s) != count:
            raise FigureStopped(f"{method}: expected {count} correct trials; found {len(s)}")
    fig = canvas(70)
    axes = fig.subplots(1, 2, sharey=True)
    fig.subplots_adjust(left=0.10, right=0.985, top=0.70, bottom=0.27, wspace=0.20)
    legends = []
    for i, ax in enumerate(axes):
        panel = "ab"[i]
        for method in METHODS:
            spec = EST[method]
            for split, fill in [("correct_location", spec["color"]), ("incorrect_location", "white")]:
                s = d[d.series_id.eq(f"{panel}:{method}:{split}")].sort_values("plot_y")
                points(
                    ax,
                    s,
                    drawstyle="steps-post",
                    color=spec["color"],
                    ls=spec["ls"],
                    marker=spec["marker"],
                    markevery=max(1, len(s) // 10),
                    ms=3,
                    mfc=fill,
                    mec=spec["color"],
                    mew=0.7,
                    alpha=1 if split == "correct_location" else 0.65,
                )
                for q, marker in [("p90", "v"), ("p95", "x")]:
                    t = d[d.series_id.eq(f"{panel}:{method}:{split}:{q}")]
                    points(ax, t, ls="none", color=spec["color"], marker=marker, ms=4.5, mfc=fill, mec=spec["color"])
                if i == 0:
                    legends.append(
                        handle(method, mfc=fill, label=f"{spec['label']}, Top-1 {'correct' if fill != 'white' else 'wrong'} (n={len(s)})")
                    )
        ax.set_xscale("symlog", linthresh=0.001 if i == 0 else 0.0001)
        ax.xaxis.set_minor_locator(NullLocator())
        vals = d[(d.panel == panel) & ~d.series_id.str.endswith((":p90", ":p95"))].plot_x
        ax.set_xlim(0, vals.max() * 1.12)
        # The previous zero tick represented exact zero on a symmetric-log axis, not a floor.
        # Remove its tick label while preserving all zero-valued observations.
        ticks = [0.001, 0.01, 0.1, 1, 10] if i == 0 else [0.0001, 0.001, 0.01, 0.1, 1]
        ticks = [v for v in ticks if v <= ax.get_xlim()[1]]
        ax.set_xticks(ticks, [f"{v:g}" for v in ticks])
        ax.set_xlabel("Relative discharge error" if i == 0 else "Absolute discharge error (L/s)")
        percent(ax, "Cumulative share (%)" if i == 0 else "")
        heading(ax, panel, "Relative error" if i == 0 else "Absolute error")
    fig.legend(handles=legends, loc="upper center", bbox_to_anchor=(0.53, 1.01), ncol=2, handlelength=1.8, columnspacing=0.9)
    fig.legend(
        handles=[
            Line2D([], [], color=C["grey"], ls="none", marker="v", label="90th percentile"),
            Line2D([], [], color=C["grey"], ls="none", marker="x", label="95th percentile"),
        ],
        loc="lower center",
        bbox_to_anchor=(0.53, -0.01),
        ncol=2,
    )
    if not np.isfinite(d[["plot_x", "plot_y"]]).all().all():
        raise FigureStopped("Non-finite ECDF values")
    return save(fig, out_dir, STEM, "discharge")
