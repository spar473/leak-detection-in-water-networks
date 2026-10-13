"""Port corrected four-panel SNR figure and all 17 shared support columns."""

import numpy as np
from inputs import frame
from matplotlib.lines import Line2D
from matplotlib.patches import Patch
from matplotlib.ticker import NullLocator
from style import EST, METHODS, C, canvas, handle, heading, percent, points, save

STEM = "f09_snr_accuracy"


def snr_axis(ax, lower=0.001, noiseless=False):
    ax.set_xscale("log")
    ax.set_xlim(lower, 24000 if noiseless else 3000)
    ticks = [0.01, 1, 100, 12000] if noiseless else [0.01, 1, 100, 1000]
    labels = ["0.01", "1", "100", "∞"] if noiseless else ["0.01", "1", "100", "1000"]
    ax.set_xticks(ticks, labels)
    ax.xaxis.set_minor_locator(NullLocator())
    if noiseless:
        ax.axvline(4500, color=C["grey"], ls=":", lw=0.7)
    percent(ax)


def build(out_dir):
    d, support = frame("snr"), frame("support")
    fig = canvas(118)
    fig.legend(
        handles=[handle(m) for m in METHODS]
        + [
            Patch(facecolor=C["lavender"], alpha=0.25, label="95% CI envelope"),
            Patch(facecolor="white", edgecolor=C["navy"], hatch="////", label="Tie endpoints"),
        ],
        loc="upper center",
        bbox_to_anchor=(0.53, 1),
        ncol=2,
    )
    for c, metric in enumerate(["top1", "within500"]):
        ax = fig.add_axes([0.10 + c * 0.465, 0.675, 0.405, 0.20])
        snr_axis(ax, noiseless=True)
        if c:
            ax.set_ylabel("")
        heading(ax, "ab"[c], "Top-1" if c == 0 else "Within 500 m")
        for i, method in enumerate(METHODS):
            spec = EST[method]
            panel = "ab"[i]
            s = d[d.series_id.eq(f"{panel}:{metric}:low")].sort_values("plot_x")
            z = d[d.series_id.eq(f"{panel}:{metric}:noiseless")]
            ax.fill_between(s.plot_x, s.ci_low, s.ci_high, color=spec["color"], alpha=0.08, lw=0)
            ax.fill_between(s.plot_x, s.plot_y, s.tie_high, facecolor="none", edgecolor=spec["color"], hatch="////", alpha=0.4, lw=0.25)
            points(ax, s, color=spec["color"], ls=spec["ls"], marker=spec["marker"], ms=2.8, mec=C["navy"], mew=0.4)
            # Noiseless markers are separated in display space only, never connected.
            points(
                ax,
                z,
                lo="ci_low",
                hi="ci_high",
                fmt=spec["marker"],
                ls="none",
                color=spec["color"],
                ms=4,
                capsize=1.2,
                elinewidth=0.6,
                mfc=spec["color"] if i == 0 else "white",
            )
    fig.text(0.54, 0.612, "Sensor SNR; ∞ = noiseless (216 trials per estimator)", ha="center", fontsize=9)
    fig.text(0.015, 0.563, "Shared noisy-bin support: upper bounds; final bin ≥1000", fontsize=8)
    bins = support[support.group_kind.eq("pooled_bin")].reset_index(drop=True)
    positions = np.r_[np.linspace(0.15, 0.835, 15), 0.90, 0.965]
    for y, label in [(0.525, "SNR"), (0.492, "Trials"), (0.459, "Sites")]:
        fig.text(0.015, y, label, fontsize=8)
    for x, r in zip(positions, bins.itertuples(), strict=True):
        upper = "≥1000" if np.isinf(r.snr_upper) else f"{r.snr_upper:g}"
        for y, text in [(0.525, upper), (0.492, str(r.n_trials_per_estimator)), (0.459, str(r.n_sites))]:
            fig.text(x, y, text, ha="center", fontsize=8)
    for c, method in enumerate(METHODS):
        ax = fig.add_axes([0.10 + c * 0.465, 0.145, 0.405, 0.235])
        selected = d[d.series_id.str.startswith(f"c:{method}:")]
        snr_axis(ax, lower=min(0.001, float(selected.plot_x.min()) * 0.8))
        ax.set_ylabel("Top-1 accuracy (%)" if c == 0 else "")
        ax.set_xlabel("Sensor SNR")
        heading(ax, "cd"[c], EST[method]["label"])
        for tt, color, mk in [("sensor_node", C["navy"], "o"), ("non_sensor", C["azure"], "s")]:
            s = d[d.series_id.eq(f"c:{method}:{tt}")].sort_values("plot_x")
            points(
                ax,
                s,
                lo="ci_low",
                hi="ci_high",
                color=color,
                ls=EST[method]["ls"],
                marker=mk,
                ms=3.2,
                mfc=color if c == 0 else "white",
                mec=C["navy"],
                mew=0.5,
                elinewidth=0.5,
                capsize=1.1,
            )
    fig.legend(
        handles=[
            Line2D([], [], ls="none", marker="o", mfc=C["navy"], mec=C["navy"], label="Sensor-node truths"),
            Line2D([], [], ls="none", marker="s", mfc=C["azure"], mec=C["navy"], label="Non-sensor truths"),
        ],
        loc="lower center",
        bbox_to_anchor=(0.53, 0.005),
        ncol=2,
    )
    return save(fig, out_dir, STEM, "snr")
