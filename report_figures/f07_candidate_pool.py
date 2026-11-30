"""Port the corrected candidate-pool curves, stored bands and formal contrast."""

from inputs import frame, read_json
from matplotlib.lines import Line2D
from matplotlib.patches import Patch
from matplotlib.ticker import NullLocator
from style import EST, METHODS, C, canvas, heading, percent, points, save

STEM = "f07_candidate_pool"


def build(out_dir):
    d, claim = frame("pool"), read_json("contrast")
    fig = canvas(70)
    axes = fig.subplots(1, 2, sharey=True)
    fig.subplots_adjust(left=0.10, right=0.985, bottom=0.20, top=0.72, wspace=0.20)
    for i, (ax, method) in enumerate(zip(axes, METHODS, strict=True)):
        spec = EST[method]
        panel = "ab"[i]
        for metric, ls in [("top1", "-"), ("within500", "--")]:
            s = d[(d.series_id == f"{panel}:{metric}:random177") & (d.P >= 9)].sort_values("P")
            if metric == "top1":
                ax.fill_between(s.P, s.ci_low, s.ci_high, color=spec["color"], alpha=0.10, lw=0)
            ax.fill_between(s.P, s.plot_y, s.tie_high, facecolor="none", edgecolor=spec["color"], hatch="////", lw=0.25, alpha=0.4)
            points(ax, s, x="P", color=spec["color"], ls=ls, lw=1.2)
            a = s[s.P.isin([9, 178])]
            points(
                ax,
                a,
                x="P",
                ls="none",
                marker=spec["marker"],
                color=spec["color"],
                ms=4,
                mfc=spec["color"] if metric == "top1" else "white",
            )
        fixed = d[d.series_id.eq(f"{panel}:top1:fixed9")].sort_values("P")
        points(ax, fixed, x="P", color=C["grey"], ls="-.", lw=0.9)
        chains = d[d.series_id.eq(f"{panel}:top1:retained_chains")].sort_values("P")
        points(
            ax,
            chains,
            x="P",
            lo="chain_p5",
            hi="chain_p95",
            fmt="D",
            ls="none",
            color=spec["color"],
            mfc="white",
            ms=3.4,
            capsize=1.5,
            elinewidth=0.7,
        )
        ax.plot([9, 20, 45, 90, 178], [1 / 9, 1 / 20, 1 / 45, 1 / 90, 1 / 178], color=C["grey"], ls=":", lw=0.7)
        ax.set_xscale("log")
        ax.set_xlim(8, 200)
        ax.set_xticks([9, 20, 45, 90, 178], ["9", "20", "45", "90", "178"])
        ax.xaxis.set_minor_locator(NullLocator())
        ax.set_xlabel("Candidate pool size P")
        percent(ax, "Accuracy (%)" if i == 0 else "")
        heading(ax, panel, spec["label"])
        v = claim["per_estimator"][method]
        annotation = (
            f"ΔTop-1, P = 9→178: {v['macro_difference'] * 100:.1f} pp\n(95% CI {v['ci_low'] * 100:.1f} to {v['ci_high'] * 100:.1f})"
        ).replace("-", "−")
        annotation = annotation.replace("Top−1", "Top-1")
        ax.text(0.05, 0.92, annotation, transform=ax.transAxes, fontsize=8, va="top", linespacing=1.15)
    handles = [
        Line2D([], [], color=C["navy"], ls="-", label="Top-1"),
        Line2D([], [], color=C["navy"], ls="--", label="Within 500 m"),
        Patch(facecolor=C["lavender"], alpha=0.25, label="95% CI envelope (Top-1)"),
        Patch(facecolor="white", edgecolor=C["navy"], hatch="////", label="Tie endpoints"),
    ]
    handles += [
        Line2D([], [], color=C["grey"], ls="-.", label="All nine truths + random fill"),
        Line2D(
            [], [], color=C["navy"], ls="none", marker="D", mfc="white", label="Pre-declared nested pools;\n5th–95th pct. of random pools"
        ),
        Line2D([], [], color=C["grey"], ls=":", label="Chance 1/P"),
    ]
    fig.legend(handles=handles, loc="upper center", bbox_to_anchor=(0.53, 1.01), ncol=3, columnspacing=0.8, handlelength=1.6)
    return save(fig, out_dir, STEM, "pool")
