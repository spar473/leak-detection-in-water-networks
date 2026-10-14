"""Only the author's supplied, hand-verified literature comparison CSV."""

import matplotlib.colors as colors
import matplotlib.pyplot as plt
from inputs import FigureStopped, frame
from matplotlib.lines import Line2D
from matplotlib.ticker import NullLocator
from style import C, canvas, finish, save

STEM = "f15_lit_evaluation_design"


def build(out_dir):
    d = frame("literature_design")
    ours = d[d.citation_key.eq("this_study")]
    other = d[~d.citation_key.eq("this_study")]
    if len(ours) != 3 or not other.source_status.str.startswith("Verified").all():
        raise FigureStopped("Literature input must contain three study rows and verified literature only")
    if list(zip(ours.candidate_set_size, ours.tested_leak_locations, strict=True)) != [(9, 9), (178, 9), (178, 21)]:
        raise FigureStopped("This-study design rows differ from the declared CSV contract")
    fig = canvas(75)
    ax = fig.add_axes([0.10, 0.19, 0.73, 0.66])
    norm = colors.Normalize(vmin=d.sensors.min(), vmax=d.sensors.max())
    cmap = colors.LinearSegmentedColormap.from_list("sensor_shade", ["#EEEEF5", C["grey"]])
    ax.plot([6, 5000], [6, 5000], ls=":", color=C["grey"], lw=0.8)
    # Fixed label offsets are display choices only; no coordinates are modified.
    offsets = {
        "perez2011sensitivity": (0.71, 0.94),
        "quevedo2011correlation": (0.67, 0.19),
        "perez2014assessment": (0.83, 0.75),
        "blocher2021priors": (0.50, 0.33),
        "marzola2022comparison": (0.33, 0.78),
        "soldevila2016mixed": (0.04, 0.68),
        "moser2015reduction": (0.23, 1.01),
        "vrachimis2022battledim": (0.76, 0.41),
    }
    for r in other.itertuples():
        ax.scatter(
            r.candidate_set_size,
            r.tested_leak_locations,
            s=28,
            marker="o" if r.candidate_unit == "nodes" else "s",
            c=[r.sensors],
            cmap=cmap,
            norm=norm,
            edgecolors=C["navy"],
            linewidths=0.65,
            zorder=3,
        )
        label = (
            r.study_label.replace(" et al. ", " et al.\n").replace("; assessment", ";\nassessment").replace(") BattLeDIM", ")\nBattLeDIM")
        )
        dx, dy = offsets[r.citation_key]
        ax.annotate(
            label,
            (r.candidate_set_size, r.tested_leak_locations),
            xytext=(dx, dy),
            textcoords="axes fraction",
            fontsize=8,
            va="top",
            arrowprops=dict(arrowstyle="-", lw=0.5, color=C["grey"]),
            zorder=4,
        )
    ax.plot(ours.candidate_set_size, ours.tested_leak_locations, color=C["navy"], lw=0.6, marker="*", ms=8)
    for x, y, offset in [(9, 9, (0.08, 0.34)), (178, 9, (0.30, 0.24)), (178, 21, (0.27, 0.57))]:
        ax.annotate(
            f"This study\n({x}, {y})",
            (x, y),
            xytext=offset,
            textcoords="axes fraction",
            fontsize=8,
            va="top",
            arrowprops=dict(arrowstyle="-", lw=0.5, color=C["grey"]),
        )
    ax.set(xscale="log", yscale="log", xlim=(6, 5500), ylim=(0.6, 700), xlabel="Candidate-set size", ylabel="Tested leak locations")
    ax.set_xticks([10, 100, 1000], ["10", "100", "1000"])
    ax.set_yticks([1, 10, 100], ["1", "10", "100"])
    ax.xaxis.set_minor_locator(NullLocator())
    ax.yaxis.set_minor_locator(NullLocator())
    finish(ax)
    barax = fig.add_axes([0.88, 0.31, 0.022, 0.40])
    bar = fig.colorbar(plt.cm.ScalarMappable(norm=norm, cmap=cmap), cax=barax)
    bar.solids.set_rasterized(False)
    bar.set_label("Sensors", labelpad=5)
    bar.set_ticks([2, 15, 33])
    fig.legend(
        handles=[
            Line2D([], [], ls="none", marker="o", mfc="white", color=C["navy"], label="Node candidates"),
            Line2D([], [], ls="none", marker="s", mfc="white", color=C["navy"], label="Pipe candidates"),
            Line2D([], [], color=C["navy"], marker="*", ms=7, lw=0.6, label="This study"),
            Line2D([], [], color=C["grey"], ls=":", lw=0.8, label="every candidate tested"),
        ],
        loc="upper center",
        bbox_to_anchor=(0.52, 1.02),
        ncol=2,
    )
    fig._data_plot = dict(
        literature_points=[c.get_offsets().tolist()[0] for c in ax.collections],
        sensor_counts=[float(c.get_array()[0]) for c in ax.collections],
        study_x=ax.lines[1].get_xdata().tolist(),
        study_y=ax.lines[1].get_ydata().tolist(),
    )
    return save(fig, out_dir, STEM)
