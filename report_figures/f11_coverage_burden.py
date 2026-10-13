"""Port retained Top-k coverage versus once-counted incident pipe-length proxy."""

from inputs import frame
from matplotlib.lines import Line2D
from style import EST, METHODS, C, canvas, heading, percent, points, save

STEM = "f11_coverage_burden"


def build(out_dir):
    d = frame("coverage")
    fig = canvas(70)
    styles = {
        9: (C["azure"], "o", "-"),
        20: (C["lavender"], "s", ":"),
        45: (C["grey"], "^", "-."),
        90: (C["blue"], "D", (0, (5, 2))),
        178: (C["navy"], "v", (0, (2, 1.4))),
    }
    fig.legend(
        handles=[
            Line2D([], [], color=color, marker=mk, ls=ls, ms=3.5, mec=C["navy"], mew=0.5, label=f"P = {p}")
            for p, (color, mk, ls) in styles.items()
        ],
        loc="upper center",
        bbox_to_anchor=(0.53, 1),
        ncol=5,
        columnspacing=0.9,
        handlelength=1.7,
    )
    for c, method in enumerate(METHODS):
        ax = fig.add_axes([0.10 + c * 0.465, 0.27, 0.405, 0.52])
        percent(ax, "Top-k coverage (%)" if c == 0 else "")
        ax.set_xlim(0, 2250)
        ax.set_xticks([0, 1000, 2000])
        ax.set_xlabel("Inspection-burden proxy (m)")
        heading(ax, "ab"[c], EST[method]["label"])
        for p, (color, mk, ls) in styles.items():
            s = d[d.series_id.eq(f"{method}:P{p}")].sort_values("k")
            if p in [9, 178]:
                ax.fill_between(s.mean_burden_m, s.band_low, s.band_high, color=color, alpha=0.14, lw=0)
            else:
                ax.errorbar(
                    s.mean_burden_m,
                    s.coverage,
                    yerr=[s.coverage - s.band_low, s.band_high - s.coverage],
                    xerr=[s.mean_burden_m - s.burden_p5_m, s.burden_p95_m - s.mean_burden_m],
                    fmt="none",
                    ecolor=C["grey"],
                    elinewidth=0.5,
                    alpha=0.6,
                )
            points(ax, s, x="mean_burden_m", y="coverage", color=color, ls=ls, marker=mk, ms=3.2, mec=C["navy"], mew=0.45)
            if p in [9, 178]:
                first, last = s.iloc[0], s.iloc[-1]
                ax.annotate(
                    "k = 1",
                    (first.mean_burden_m, first.coverage),
                    xytext=(0, 8) if p == 9 else (3, -11),
                    textcoords="offset points",
                    fontsize=8,
                    ha="center" if p == 9 else "left",
                )
                ax.annotate(
                    f"k = {int(last.k)}",
                    (last.mean_burden_m, last.coverage),
                    xytext=(5, -6) if p == 9 else (5, 0),
                    textcoords="offset points",
                    fontsize=8,
                    va="center",
                )
    fig.text(0.10, 0.025, "Shading: 95% CIs; whiskers: candidate-chain p5–p95", fontsize=8)
    return save(fig, out_dir, STEM, "coverage")
