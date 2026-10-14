"""Port retained on/off-active-sensor curves and individual subset dots."""

from inputs import frame
from matplotlib.legend_handler import HandlerTuple
from matplotlib.lines import Line2D
from style import C, canvas, heading, percent, points, save

STEM = "f10_sensor_subsets"


def build(out_dir):
    d = frame("subsets")
    fig = canvas(70)
    axes = fig.subplots(1, 2, sharey=True)
    fig.subplots_adjust(left=0.10, right=0.985, top=0.72, bottom=0.24, wspace=0.20)
    for i, ax in enumerate(axes):
        panel = "ab"[i]
        ax.axvspan(11.3, 12.7, color=C["azure"], alpha=0.08)
        for side, color, mk in [("on_active", C["navy"], "o"), ("off_active", C["azure"], "s")]:
            s = d[d.series_id.eq(f"{panel}:{side}:pooled")].sort_values("sensor_count")
            points(
                ax,
                s,
                lo="ci_low",
                hi="ci_high",
                color=color,
                marker=mk,
                ms=4,
                mec=C["navy"],
                mew=0.5,
                ls="-" if i == 0 else "--",
                capsize=1.5,
                elinewidth=0.7,
            )
            subsets = d[d.series_id.eq(f"{panel}:{side}:subsets")]
            # Two source rows have n=0 on-active truths; their undefined rates have no dot.
            subsets = subsets[subsets.plot_y.notna()]
            points(ax, subsets, ls="none", marker=mk, ms=2.5, color=color, mfc="white", mec=C["grey"], alpha=0.75)
        ax.set_xticks([12, 9, 6, 3], ["12\nreference layout", "9", "6", "3"])
        ax.set_xlim(13.3, 1.7)
        ax.set_xlabel("Active sensors")
        percent(ax, "Accuracy (%)" if i == 0 else "")
        heading(ax, panel, "Top-1" if i == 0 else "Within 500 m")
    fig.legend(
        handles=[
            Line2D([], [], color=C["navy"], marker="o", label="Truth on an active sensor"),
            Line2D([], [], color=C["azure"], marker="s", mec=C["navy"], label="Truth off the active sensors"),
            (
                Line2D([], [], ls="none", marker="o", mfc="white", color=C["grey"]),
                Line2D([], [], ls="none", marker="s", mfc="white", color=C["grey"]),
            ),
        ],
        labels=["Truth on an active sensor", "Truth off the active sensors", "Individual subsets (open markers)"],
        handler_map={tuple: HandlerTuple(ndivide=None)},
        loc="upper center",
        bbox_to_anchor=(0.53, 1.0),
        ncol=2,
    )
    return save(fig, out_dir, STEM, "subsets")
