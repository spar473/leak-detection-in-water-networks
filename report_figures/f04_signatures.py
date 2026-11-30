"""Descriptive directions of the retained Exact-network sensitivity tensor."""

from pathlib import Path

import numpy as np
import pandas as pd
from inputs import FigureStopped, signature_inputs
from matplotlib.lines import Line2D
from matplotlib.ticker import NullLocator
from style import C, canvas, finish, heading, percent, save

STEM = "f04_signatures"


def describe():
    tensor, states, columns, sensors, sensor_mask, truth_mask = signature_inputs()
    norms = np.linalg.norm(tensor, axis=1)
    if np.any(norms <= 0):
        raise FigureStopped("Zero-norm sensitivity column")
    unit = tensor / norms[:, None, :]
    nearest = []
    separation = []
    for u in unit:
        # Mathematically 1-cosine for unit vectors; stable even when dot products round to 1.
        distances = 0.5 * np.sum((u[:, :, None] - u[:, None, :]) ** 2, axis=0)
        np.fill_diagonal(distances, np.inf)
        neighbour = np.argmin(distances, axis=1)
        nearest.append(neighbour)
        separation.append(distances[np.arange(178), neighbour])
    separation = np.asarray(separation)
    nearest = np.asarray(nearest)
    cosine = 1 - separation
    truths = np.flatnonzero(truth_mask)
    sensor_truths = truths[sensor_mask[truths]]
    other_truths = truths[~sensor_mask[truths]]
    site_a = int(sensor_truths[np.argmax(separation[0, sensor_truths])])
    site_b = int(nearest[0, site_a])
    other = int(other_truths[np.argmin(separation[0, other_truths])])
    summaries = []
    for i, state in enumerate(states.state):
        shown_pair_separation = 0.5 * np.sum((unit[i, :, site_a] - unit[i, :, site_b]) ** 2)
        summaries.append(
            dict(
                tensor_position=i,
                demand_state=int(state),
                n_candidates=178,
                n_sensor_candidates=12,
                median_nearest_cosine=float(np.median(cosine[i])),
                share_above_0_99=float(np.mean(cosine[i] > 0.99)),
                share_above_0_999=float(np.mean(cosine[i] > 0.999)),
                share_above_0_999999=float(np.mean(cosine[i] > 1 - 1e-6)),
                sensor_median_cosine=float(np.median(cosine[i, sensor_mask])),
                non_sensor_median_cosine=float(np.median(cosine[i, ~sensor_mask])),
                shown_pair_cosine=float(1 - shown_pair_separation),
                non_sensor_shown_pair_cosine=float(1 - 0.5 * np.sum((unit[i, :, other] - unit[i, :, nearest[0, other]]) ** 2)),
                left_truth_position=site_a,
                left_competitor_position=site_b,
                right_truth_position=other,
                right_competitor_position=int(nearest[0, other]),
                minimum_separation=float(separation[i].min()),
                below_machine_epsilon=int((separation[i] < np.finfo(float).eps).sum()),
            )
        )
    dominant = np.argmax(np.abs(unit[0]), axis=0)
    order = np.lexsort((np.arange(178), norms[0], dominant))
    return dict(
        unit=unit,
        norms=norms,
        nearest=nearest,
        separation=separation,
        cosine=cosine,
        states=states,
        sensor_mask=sensor_mask,
        truth_mask=truth_mask,
        order=order,
        summary=pd.DataFrame(summaries),
        pair=(site_a, site_b),
        pairs=[(site_a, site_b), (other, int(nearest[0, other]))],
    )


def write_values(data, out):
    out = Path(out)
    data["summary"].to_csv(out / f"{STEM}_summary.csv", index=False, lineterminator="\n", float_format="%.17g")
    rows = []
    for i, state in enumerate(data["states"].state):
        for c in range(178):
            rows.append(
                dict(
                    tensor_position=i,
                    demand_state=int(state),
                    candidate_position=c,
                    sensor_node=bool(data["sensor_mask"][c]),
                    truth_site=bool(data["truth_mask"][c]),
                    column_norm=float(data["norms"][i, c]),
                    nearest_position=int(data["nearest"][i, c]),
                    nearest_cosine=float(data["cosine"][i, c]),
                    one_minus_cosine=float(data["separation"][i, c]),
                )
            )
    pd.DataFrame(rows).to_csv(out / f"{STEM}_candidates.csv", index=False, lineterminator="\n", float_format="%.17g")
    pd.DataFrame(rows).loc[
        lambda d: d.truth_site,
        ["tensor_position", "demand_state", "candidate_position", "sensor_node", "nearest_position", "one_minus_cosine"],
    ].to_csv(out / "f04_truth_nearest.csv", index=False, lineterminator="\n", float_format="%.17g")


def build(out_dir):
    data = describe()
    u = data["unit"]
    order = data["order"]
    fig = canvas(90)
    ax = fig.add_axes([0.10, 0.62, 0.76, 0.30])
    image = ax.pcolormesh(
        np.arange(179) - 0.5, np.arange(13) - 0.5, u[0][:, order], cmap="cividis", shading="flat", rasterized=False, linewidth=0
    )
    ax.set_xlim(-0.5, 177.5)
    ax.set_ylim(11.5, -0.5)
    ax.set_yticks(range(12), [f"S{i + 1}" for i in range(12)])
    ax.tick_params(axis="y", length=0, pad=3)
    ax.set_xticks([])
    heading(ax, "a", "Linearised signature directions")
    color_ax = fig.add_axes([0.90, 0.62, 0.022, 0.30])
    colorbar = fig.colorbar(image, cax=color_ax)
    colorbar.solids.set_rasterized(False)
    colorbar.set_label("Normalised sensitivity", fontsize=9)
    colorbar.set_ticks([0.2, 0.5, 0.8], labels=["0.2", "0.5", "0.8"])
    colorbar.ax.tick_params(pad=2)
    colorbar.set_label("Normalised sensitivity", fontsize=9, labelpad=3)
    rug = fig.add_axes([0.10, 0.545, 0.76, 0.055], xlim=(-0.5, 177.5), ylim=(-0.5, 1.5))
    rug.plot(np.flatnonzero(data["sensor_mask"][order]), np.ones(12), ls="none", marker="|", ms=5, color=C["navy"])
    rug.plot(np.flatnonzero(data["truth_mask"][order]), np.zeros(9), ls="none", marker="|", ms=5, color=C["coral"])
    rug.set_yticks([0, 1], ["Truth", "Sensor"])
    rug.tick_params(axis="y", length=0, pad=3)
    rug.set_xticks([0, 49, 99, 149, 177], ["1", "50", "100", "150", "178"])
    rug.tick_params(axis="x", length=2, pad=2)
    rug.set_xlabel("Sorted candidates", labelpad=1, loc="left")
    rug.spines[:].set_visible(False)
    axb = fig.add_axes([0.10, 0.15, 0.32, 0.25])
    percent(axb, "Cumulative share (%)")
    heading(axb, "b", "Nearest direction")
    for mask, color, marker in [(data["sensor_mask"], C["navy"], "o"), (~data["sensor_mask"], C["azure"], "s")]:
        xs = np.maximum(np.sort(data["separation"][0, mask]), 1e-12)
        ys = np.arange(1, len(xs) + 1) / len(xs)
        axb.plot(
            xs,
            ys,
            drawstyle="steps-post",
            color=color,
            ls="-",
            marker=marker,
            markevery=max(1, len(xs) // 7),
            ms=2.4,
            mec=C["navy"],
            mew=0.4,
            lw=0.9,
        )
    axb.set_xscale("log")
    axb.set_xlim(1e-12, 1)
    axb.set_xticks([1e-12, 1e-8, 1e-4, 1], [r"$\leq10^{-12}$", r"$10^{-8}$", r"$10^{-4}$", "1"], fontsize=10)
    axb.xaxis.set_minor_locator(NullLocator())
    axb.set_xlabel("1 − nearest-neighbour cosine", labelpad=3, fontsize=8)
    axb.legend(
        handles=[
            Line2D([], [], color=C["navy"], marker="o", ms=3, label="Sensor-node (12)"),
            Line2D([], [], color=C["azure"], marker="s", ms=3, mec=C["navy"], label="Non-sensor (166)"),
        ],
        loc="upper left",
        fontsize=8,
        handlelength=1.0,
        labelspacing=0.2,
        borderaxespad=0.2,
    )
    fig.text(0.54, 0.46, "(c)  Truth-site contrasts", weight="bold", fontsize=9)
    xs = np.arange(1, 13)
    contrasts = []
    for k, (truth, competitor) in enumerate(data["pairs"]):
        left = 0.54 + 0.235 * k
        axc = fig.add_axes([left, 0.235, 0.195, 0.105])
        label = "Site A (sensor-node truth)" if k == 0 else "Site B (non-sensor truth)"
        axc.plot(xs, u[0, :, truth], color=C["navy"], marker="o", ms=2.3, label=label.replace(" (", "\n("))
        axc.plot(xs, u[0, :, competitor], color=C["blue"], ls="--", marker="s", mfc="white", ms=2.3, label="nearest competitor")
        axc.set_ylim(0, 1.7)
        axc.set_yticks([0, 1])
        axc.tick_params(axis="x", labelbottom=False)
        if k == 0:
            axc.set_ylabel("Unit direction", labelpad=2, fontsize=8)
        finish(axc)
        axc.legend(loc="lower left", bbox_to_anchor=(-0.02, 1.05), fontsize=7.5, handlelength=1, labelspacing=0.15, borderaxespad=0)
        delta = float(data["separation"][0, truth])
        exponent = int(np.floor(np.log10(delta)))
        axc.text(
            0.02, 0.93, rf"$1 − \rho = {delta / 10**exponent:.1f} \times 10^{{{exponent}}}$", transform=axc.transAxes, fontsize=10, va="top"
        )
        diff = fig.add_axes([left, 0.12, 0.195, 0.065], sharex=axc)
        difference = u[0, :, truth] - u[0, :, competitor]
        diff.axhline(0, color=C["grey"], lw=0.5)
        diff.plot(xs, difference, color=C["grey"], lw=0.8, marker=".", ms=2)
        # Every sensor keeps a tick; odd sensors are labelled so Inter numerals do not collide.
        diff.set_xticks(xs, [str(i) if i % 2 else "" for i in xs], fontsize=7)
        diff.set_xlabel("Sensor", labelpad=2)
        diff.tick_params(axis="x", length=2, pad=2)
        diff.set_yticks(
            [-0.5, 0, 0.5] if k == 0 else [-0.002, 0, 0.002], ["−0.5", "0", "0.5"] if k == 0 else ["−.002", "0", ".002"], fontsize=7
        )
        if k == 0:
            diff.set_ylabel("Difference", labelpad=2, fontsize=8)
        finish(diff)
        contrasts.append(
            dict(pair=[truth, competitor], profiles=[line.get_ydata().tolist() for line in axc.lines], difference=difference.tolist())
        )
    fig._signature_plot = dict(
        heatmap=np.asarray(image.get_array()).reshape(12, 178).tolist(),
        sensor_rug=list(map(int, np.flatnonzero(data["sensor_mask"][order]))),
        truth_rug=list(map(int, np.flatnonzero(data["truth_mask"][order]))),
        ecdf=[dict(x=line.get_xdata().tolist(), y=line.get_ydata().tolist()) for line in axb.lines],
        display_floor=1e-12,
        state_position=0,
        contrasts=contrasts,
    )
    write_values(data, out_dir)
    return save(fig, out_dir, STEM)
