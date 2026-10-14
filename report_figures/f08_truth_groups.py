"""Port stored cohort accuracy against noise; comparisons remain descriptive."""

import numpy as np
from inputs import frame
from matplotlib.lines import Line2D
from matplotlib.ticker import NullLocator
from style import EST, METHODS, TRUTH, C, canvas, heading, percent, points, save

STEM = "f08_truth_groups"


def build(out_dir):
    d = frame("groups")
    fig = canvas(118)
    axes = fig.subplots(2, 2, sharex=True, sharey=True)
    fig.subplots_adjust(left=0.11, right=0.985, bottom=0.12, top=0.86, wspace=0.20, hspace=0.40)
    for r, metric in enumerate(["top1_seeded", "within500_seeded"]):
        for c, method in enumerate(METHODS):
            ax = axes[r, c]
            for group, (color, marker, label) in TRUTH.items():
                for mode in ["noisy", "noiseless"]:
                    s = d[d.series_id.eq(f"{metric}:{method}:{group}:{mode}")].sort_values("sigma_mm")
                    points(
                        ax,
                        s,
                        x="display_x",
                        lo="ci_low",
                        hi="ci_high",
                        color=color,
                        ls=("-" if r == 0 else "--") if mode == "noisy" else "none",
                        marker=marker,
                        ms=3.8,
                        mfc=color,
                        mec=C["navy"],
                        mew=0.5,
                        elinewidth=0.6,
                        capsize=1.4,
                    )
            ax.set_xscale("log")
            ax.set_xlim(0.017, 1.45)
            ax.set_xticks([0.024, 0.05, 0.1, 0.2, 0.5, 1], ["0", "0.05", "0.1", "0.2", "0.5", "1"])
            ax.xaxis.set_minor_locator(NullLocator())
            ax.axvline(0.034, color=C["grey"], ls=":", lw=0.7)
            percent(ax, ("Top-1 accuracy (%)" if r == 0 else "Within 500 m (%)") if c == 0 else "")
            heading(ax, "abcd"[2 * r + c], EST[method]["label"])
            if r == 1:
                ax.set_xlabel("Noise σ (mm)")
    fig.legend(
        handles=[Line2D([], [], color=co, marker=mk, mec=C["navy"], mew=0.5, label=label) for co, mk, label in TRUTH.values()],
        loc="upper center",
        bbox_to_anchor=(0.53, 0.99),
        ncol=3,
    )
    if not np.isfinite(d.plot_y).all():
        raise ValueError("Non-finite cohort accuracy")
    return save(fig, out_dir, STEM, "groups")
