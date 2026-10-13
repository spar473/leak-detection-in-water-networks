"""Restyle the seven-box workflow actually embedded in the attached report.

The retained v5 SVG supplies content/layout authority. Box and arrow primitives
are ported from the located earlier workflow generator; no v5 generator was found.
"""

from inputs import path
from matplotlib.patches import Circle, FancyArrowPatch, Rectangle
from style import C, canvas, save

STEM = "f02_methodology_workflow"


def box(ax, x, y, w, h, number, title, body):
    ax.add_patch(Rectangle((x, y), w, h, facecolor="white", edgecolor=C["grey"], lw=0.7))
    ax.add_patch(Circle((x + 3, y + h - 3.5), 1.7, facecolor=C["navy"], edgecolor="none"))
    ax.text(x + 3, y + h - 3.5, str(number), fontsize=8, weight="bold", color="white", ha="center", va="center")
    ax.text(x + 5.5, y + h - 2.1, title, fontsize=8.5, weight="bold", va="top", linespacing=1.1)
    ax.text(x + 1.5, y + h - (10 if "\n" in title else 8), body, fontsize=8, va="top", linespacing=1.15, color=C["grey"])


def arrow(ax, start, end):
    ax.add_patch(FancyArrowPatch(start, end, arrowstyle="-|>", mutation_scale=6, lw=0.8, color=C["navy"], shrinkA=0, shrinkB=0))


def build(out_dir):
    path("workflow")
    path("workflow_reference")
    fig = canvas(55)
    ax = fig.add_axes([0, 0, 1, 1], xlim=(0, 144), ylim=(0, 55))
    ax.axis("off")
    specs = [
        (1, 28, 32, 24, 1, "Parent network\nconstruction", "GIS-informed,\nsynthetic, uncalibrated"),
        (37, 28, 33, 24, 2, "Comparison\nrepresentations", "Parent, Exact and Map;\nstudy-specific model pairs"),
        (74, 28, 32, 24, 3, "Hydraulic\nsimulation", "Leak-free and leaked\nsteady-state simulations"),
        (110, 28, 33, 24, 4, "Observations &\nsensitivities", "Sensor changes y (+ noise);\ncandidate sensitivities A"),
        (1, 3, 44, 17, 5, "Inverse estimation", "Linear estimators;\nNonlinear one-sparse fitting"),
        (50, 3, 44, 17, 6, "Controlled studies", "Vary representation, candidate pool,\nleak size, noise and sensors"),
        (99, 3, 44, 17, 7, "Evaluation", "Top-1/Top-k, distance, inspection\nburden, fidelity and cost"),
    ]
    for spec in specs:
        box(ax, *spec)
    for start, end in [
        ((33, 40), (37, 40)),
        ((70, 40), (74, 40)),
        ((106, 40), (110, 40)),
        ((45, 11.5), (50, 11.5)),
        ((94, 11.5), (99, 11.5)),
    ]:
        arrow(ax, start, end)
    ax.plot([126.5, 126.5, 23, 23], [28, 24, 24, 22], color=C["navy"], lw=0.8)
    arrow(ax, (23, 22), (23, 20))
    return save(fig, out_dir, STEM)
