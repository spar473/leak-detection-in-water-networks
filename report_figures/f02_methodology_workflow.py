"""Port the existing two-lane workflow drawing; terminology and typography only."""

from inputs import path
from matplotlib.patches import FancyArrowPatch, Rectangle
from style import C, canvas, save

STEM = "f02_methodology_workflow"


def box(ax, x, y, w, h, title, body, dashed=False):
    ax.add_patch(
        Rectangle((x, y), w, h, facecolor="white", edgecolor=C["grey"] if dashed else C["navy"], lw=0.7, ls="--" if dashed else "-")
    )
    ax.text(x + 1.6, y + h - 3.1, title, fontsize=7.5 if title == "Nonlinear one-sparse" else 8, weight="bold", va="top")
    ax.text(x + 1.6, y + h - 7.4, body, fontsize=7.5, va="top", linespacing=1.15, color=C["grey"])


def arrow(ax, start, end, dashed=False):
    ax.add_patch(
        FancyArrowPatch(
            start, end, arrowstyle="-|>", mutation_scale=6, lw=0.7, color=C["grey"] if dashed else C["navy"], ls="--" if dashed else "-"
        )
    )


def build(out_dir):
    path("workflow")
    fig = canvas(70)
    ax = fig.add_axes([0, 0, 1, 1], xlim=(0, 160), ylim=(0, 76))
    ax.axis("off")
    ax.text(3, 73.5, "Study-specific contrasts: representation · estimator · candidate pool · truth location", fontsize=8, va="top")
    ax.text(3, 69.7, "leak magnitude · noise · sensor availability", fontsize=8, va="top")
    ax.plot([3, 157], [66.4, 66.4], color=C["pipe"], lw=0.5)
    box(ax, 3, 24, 25, 30, "Parent network", "GIS-derived\ntopology\nimputed\nhydraulic data\nuncalibrated\ndemand states\nsensor layout")
    box(ax, 31, 46, 27, 19, "Truth network", "Parent / Exact\nor Map\nselected per study")
    box(ax, 31, 14, 27, 19, "Inversion model", "Parent / Exact\nor Map\nselected per study", True)
    box(ax, 61, 43, 31, 22, "Forward model", "nonlinear baseline\n+ leak solves\nsensor head residual\nsynthetic noise → y")
    box(ax, 61, 13, 31, 23, "Sensitivity matrix A", "finite-difference\ncandidate pool\nstudy-defined", True)
    ax.add_patch(Rectangle((96, 13), 32, 52, facecolor="white", edgecolor=C["pipe"], lw=0.6))
    ax.text(97.5, 63, "Study-selected\nestimators", fontsize=7.5, va="top", weight="bold")
    box(ax, 98, 41, 29, 15, "Nearest signature", "uses A and y")
    box(
        ax,
        98,
        15,
        29,
        24,
        "Nonlinear one-sparse",
        "fit observed y\nhydraulic solve\nper candidate\nA projections\ninitialise each fit",
        True,
    )
    box(
        ax,
        131,
        23,
        26,
        33,
        "Evaluation",
        "hydraulic validity\nlocalisation / ties\nambiguity\nTop-k coverage\ninspection burden\ncomputational cost",
    )
    ax.plot([28, 29.5, 29.5], [39, 39, 17.5], color=C["navy"], lw=0.7)
    ax.plot([29.5, 29.5], [39, 48.5], color=C["navy"], lw=0.7)
    for start, end, dashed in [
        ((29.5, 48.5), (31, 48.5), False),
        ((29.5, 17.5), (31, 17.5), True),
        ((58, 48.5), (61, 48.5), False),
        ((58, 17.5), (61, 17.5), True),
        ((92, 45.5), (96, 48.5), False),
        ((92, 19), (96, 28), True),
        ((127, 48.5), (131, 48.5), False),
        ((127, 28), (131, 30.5), True),
    ]:
        arrow(ax, start, end, dashed)
    ax.plot([3, 157], [10.2, 10.2], color=C["pipe"], lw=0.5)
    ax.text(3, 7.7, "The separate 45-node benchmark has a different lineage from the controlled Map.", fontsize=7.5, va="top")
    return save(fig, out_dir, STEM)
