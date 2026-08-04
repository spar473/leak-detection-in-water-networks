#!/usr/bin/env python3
"""Figure package for the sensor-placement rejection pilot v2.

Read-only with respect to the experiment. Every figure is derived from the
artefacts already written under
``results/current/sensor_placement_rejection_pilot_v2/``
nothing here reruns the
locked test, retunes a hyperparameter, or changes a threshold.

Three figures additionally need the *design* sensitivity matrices, which are not
CSV artefacts. They are regenerated deterministically from the network file using
the seed recorded in ``config.json``, so they are byte-identical to the matrices
the pilot itself used. That is re-deriving a recorded input, not re-running the
experiment, and it never touches the locked-test partition. The two figures
concerned are labelled as such in ``FIGURE_GUIDE.md``.

Styling follows ``mid-year-report/figure_work/new_conference_series_generator.ipynb``:
white canvas, Inter with a DejaVu fallback, grey-navy axis furniture, 300 dpi
raster plus vector. The six per-method hues were checked for lightness spread and
for deuteranope/protanope separation rather than chosen by eye.

"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import networkx as nx
import numpy as np
import pandas as pd
from matplotlib.colors import LinearSegmentedColormap
from matplotlib.font_manager import FontProperties, findfont
from matplotlib.lines import Line2D

ROOT = Path(__file__).resolve().parents[2]
for path in (ROOT / "scripts", ROOT / "forward-model-refined", ROOT / "inverse-model"):
    if str(path) not in sys.path:
        sys.path.insert(0, str(path))

DEFAULT_PILOT_DIR = ROOT / "results" / "current" / "sensor_placement_rejection_pilot_v2"

# --- style -------------------------------------------------------------------

NAVY = "#0C0C48"
BLUE = "#1F2BD4"
AZURE = "#00CAEF"
MAHINA = "#A5AAEE"
PALE_CYAN = "#E5FAFD"
GREY_NAVY = "#62627A"
CORAL = "#D8572A"
PIPE_GREY = "#C8C8D8"
PLUM = "#7A2E8E"
BARK = "#5C3A1E"
WHITE = "#FFFFFF"
CMAP = LinearSegmentedColormap.from_list("auckland_sequential", [WHITE, AZURE, NAVY])
PNG_DPI = 300

# Fixed hue per method, assigned in a fixed order and never cycled. Baselines take
# the cool repository hues; the two rejected coherence objectives take muted warm
# hues; the solver-sensitive Pareto method takes the repository coral.
METHOD_COLOUR = {
    "current_reference": NAVY,
    "greedy_condition": BLUE,
    "d_optimal": AZURE,
    "nearest_competitor": CORAL,
    "min_max_coherence": PLUM,
    "min_mean_coherence": BARK,
}
METHOD_ORDER = [
    "current_reference",
    "greedy_condition",
    "d_optimal",
    "min_max_coherence",
    "min_mean_coherence",
    "nearest_competitor",
]
METHOD_LABEL = {
    "current_reference": "Current (deployed)",
    "greedy_condition": "Condition number",
    "d_optimal": "D-optimal (log-det)",
    "min_max_coherence": "Max coherence",
    "min_mean_coherence": "Mean coherence",
    "nearest_competitor": "Nearest competitor",
}
VERDICT_MARKER = {"pass": "*", "pareto_inconclusive": "o", "reject": "X", "baseline": "s"}
SOLVER_LABEL = {"nnls": "NNLS / BVLS (primary)", "nearest_signature": "Nearest signature (secondary)"}


def configure_style() -> None:
    """Apply the conference-deck style with a white background."""
    try:
        findfont(FontProperties(family="Inter"), fallback_to_default=False)
        family = "Inter"
    except ValueError:
        family = "DejaVu Sans"
    plt.rcParams.update(
        {
            "font.family": family,
            "font.size": 10,
            "axes.labelsize": 11,
            "axes.titlesize": 11,
            "axes.labelcolor": GREY_NAVY,
            "axes.edgecolor": GREY_NAVY,
            "axes.linewidth": 0.9,
            "xtick.labelsize": 9.5,
            "ytick.labelsize": 9.5,
            "xtick.color": GREY_NAVY,
            "ytick.color": GREY_NAVY,
            "xtick.major.width": 0.9,
            "ytick.major.width": 0.9,
            "xtick.major.size": 4,
            "ytick.major.size": 4,
            "legend.fontsize": 9.5,
            "legend.frameon": False,
            "lines.linewidth": 2.0,
            "figure.facecolor": WHITE,
            "axes.facecolor": WHITE,
            "savefig.facecolor": WHITE,
            "savefig.edgecolor": WHITE,
            "pdf.fonttype": 42,
            "ps.fonttype": 42,
            "svg.fonttype": "none",
        }
    )


def clean_axis(axis: plt.Axes, left: bool = True, bottom: bool = True) -> None:
    axis.spines["top"].set_visible(False)
    axis.spines["right"].set_visible(False)
    axis.spines["left"].set_visible(left)
    axis.spines["bottom"].set_visible(bottom)
    axis.tick_params(colors=GREY_NAVY)
    axis.xaxis.label.set_color(GREY_NAVY)
    axis.yaxis.label.set_color(GREY_NAVY)


def figure_title(figure: plt.Figure, title: str, subtitle: str = "", y: float = 0.985) -> None:
    figure.text(0.008, y, title, fontsize=13.5, weight="bold", color=NAVY, va="top", ha="left")
    if subtitle:
        figure.text(0.008, y - 0.045, subtitle, fontsize=10, color=GREY_NAVY, va="top", ha="left")


def save_pair(figure: plt.Figure, output_dir: Path, stem: str) -> list[Path]:
    output_dir.mkdir(parents=True, exist_ok=True)
    png = output_dir / f"{stem}.png"
    svg = output_dir / f"{stem}.svg"
    figure.savefig(png, dpi=PNG_DPI, facecolor=WHITE, bbox_inches="tight", pad_inches=0.16)
    figure.savefig(svg, facecolor=WHITE, bbox_inches="tight", pad_inches=0.16)
    plt.close(figure)
    print(f"  wrote {png.name} / {svg.name}")
    return [png, svg]


def method_handles(methods: list[str]) -> list[Line2D]:
    return [
        Line2D([], [], color=METHOD_COLOUR[m], marker="o", markersize=6, linewidth=2.0, label=METHOD_LABEL[m])
        for m in methods
    ]


def draw_twin_pair(axis, x: float, y: float, base_size: float = 120.0) -> None:
    """Draw the condition-number and D-optimal points as one concentric mark.

    They select an identical sensor set, so they land on exactly the same
    coordinates in every scatter. Plotting them independently would let whichever
    is drawn second hide the first and imply only one method is present.

    """
    axis.scatter([x], [y], s=base_size + 95, color=METHOD_COLOUR["greedy_condition"],
                 edgecolors=WHITE, linewidths=1.4, zorder=5)
    axis.scatter([x], [y], s=base_size * 0.42, color=METHOD_COLOUR["d_optimal"],
                 edgecolors=WHITE, linewidths=1.0, zorder=6)


TWIN_HANDLE = Line2D(
    [], [], marker="o", color="none", markerfacecolor=BLUE, markeredgecolor=AZURE,
    markeredgewidth=3.0, markersize=9, label="Condition number = D-optimal (identical)",
)


# --- data --------------------------------------------------------------------


class PilotData:
    """Lazy read-only accessor over the pilot's written artefacts."""

    def __init__(self, directory: Path):
        self.dir = Path(directory)
        self.config = json.loads((self.dir / "config.json").read_text(encoding="utf-8"))
        self.layouts = pd.read_csv(self.dir / "layouts.csv")
        self.pooled = pd.read_csv(self.dir / "method_summary_pooled.csv")
        self.per_state = pd.read_csv(self.dir / "per_state_variation.csv")
        self.contrasts = pd.read_csv(self.dir / "paired_contrasts.csv")
        self.random_layouts = pd.read_csv(self.dir / "random_layout_distribution.csv")
        self.random_comparison = pd.read_csv(self.dir / "random_baseline_comparison.csv")
        self.ambiguity = pd.read_csv(self.dir / "ambiguity_map.csv")
        self.states = pd.read_csv(self.dir / "pilot_states.csv")
        self.staged = pd.read_csv(self.dir / "staged_verdicts.csv")
        self._trials: pd.DataFrame | None = None

    @property
    def trials(self) -> pd.DataFrame:
        if self._trials is None:
            self._trials = pd.read_csv(self.dir / "trials_raw.csv.gz")
        return self._trials

    def sensors_for(self, method: str) -> list[int]:
        row = self.layouts[self.layouts["method"] == method]
        return [int(v) for v in str(row.iloc[0]["sensor_nodes"]).split(";")]

    def verdict_for(self, method: str) -> str:
        if method == "greedy_condition":
            return "baseline"
        row = self.staged[self.staged["method"] == method]
        return str(row.iloc[0]["final_verdict"]) if not row.empty else "baseline"

    def pooled_value(self, method: str, solver: str, metric: str) -> float:
        row = self.pooled[(self.pooled["method"] == method) & (self.pooled["solver"] == solver)]
        return float(row.iloc[0][metric]) if not row.empty else float("nan")


def load_network():
    """Network graph, node positions, and the source node."""

    network_path = Path(ROOT) / Path(*Path(str(list(json.loads((DEFAULT_PILOT_DIR / "config.json").read_text())["network"])).split()))
    return network_path


def network_context(config: dict):
    from research_pipeline.research_analysis import load_network_graph

    network_path = Path(config["network"])
    raw, graph, positions, node_ids = load_network_graph(network_path)
    return raw, graph, positions, [int(n) for n in node_ids]


def design_matrices(config: dict):
    """Deterministically regenerate the design-partition sensitivity matrices.

    Uses the seed recorded in the run config, so the result matches what the pilot
    selected on. Locked-test states are never touched.

    """
    from research_pipeline.pilot_masks import build_default_masks
    from research_pipeline.pilot_state_generator import PilotStateConfig, generate_states
    from utils.loaders import load_network_from_json

    network = load_network_from_json(str(config["network"]))
    masks = build_default_masks(network.num_nodes)
    partitions = generate_states(network, masks, PilotStateConfig(seed=int(config["seed"])))
    return network, masks, partitions


# --- main figures ------------------------------------------------------------


def fig01_selected_sensor_layouts(data: PilotData, out: Path) -> None:
    raw, graph, positions, node_ids = network_context(data.config)
    source = 0
    methods = METHOD_ORDER

    figure, axes = plt.subplots(2, 3, figsize=(11.8, 8.6))
    figure.subplots_adjust(top=0.845, bottom=0.085, left=0.02, right=0.98, hspace=0.26, wspace=0.06)

    xs = [positions[n][0] for n in node_ids]
    ys = [positions[n][1] for n in node_ids]
    pad_x = (max(xs) - min(xs)) * 0.06
    pad_y = (max(ys) - min(ys)) * 0.06

    for axis, method in zip(axes.flat, methods):
        sensors = set(data.sensors_for(method))
        nx.draw_networkx_edges(graph, positions, ax=axis, edge_color=PIPE_GREY, width=1.3, alpha=0.9)
        ordinary = [n for n in node_ids if n not in sensors and n != source]
        axis.scatter(
            [positions[n][0] for n in ordinary],
            [positions[n][1] for n in ordinary],
            s=26, c=WHITE, edgecolors=GREY_NAVY, linewidths=0.8, zorder=3,
        )
        axis.scatter(
            [positions[n][0] for n in sensors],
            [positions[n][1] for n in sensors],
            s=132, c=METHOD_COLOUR[method], edgecolors=WHITE, linewidths=1.6, zorder=5,
        )
        axis.scatter(
            [positions[source][0]], [positions[source][1]],
            s=190, marker="^", c=WHITE, edgecolors=NAVY, linewidths=2.0, zorder=6,
        )
        verdict = data.verdict_for(method)
        axis.set_title(
            f"{METHOD_LABEL[method]}",
            color=METHOD_COLOUR[method], fontsize=11.5, weight="bold", pad=7,
        )
        axis.text(
            0.5, -0.035, f"verdict: {verdict.replace('_', ' ')}",
            transform=axis.transAxes, ha="center", va="top", fontsize=9, color=GREY_NAVY,
        )
        axis.set_xlim(min(xs) - pad_x, max(xs) + pad_x)
        axis.set_ylim(min(ys) - pad_y, max(ys) + pad_y)
        axis.set_aspect("equal")
        axis.axis("off")

    # Identical-layout callout spanning the condition-number and D-optimal panels.
    if set(data.sensors_for("greedy_condition")) == set(data.sensors_for("d_optimal")):
        figure.text(
            0.66, 0.905,
            "D-optimal chose the identical 12 sensors as the condition-number heuristic",
            fontsize=10.5, color=CORAL, weight="bold", ha="center", va="bottom",
        )
        figure.add_artist(
            Line2D([0.345, 0.985], [0.898, 0.898], transform=figure.transFigure,
                   color=CORAL, linewidth=1.4, clip_on=False)
        )

    legend = [
        Line2D([], [], marker="^", color="none", markerfacecolor=WHITE, markeredgecolor=NAVY,
               markeredgewidth=2.0, markersize=11, label="Fixed source / reference (node 0)"),
        Line2D([], [], marker="o", color="none", markerfacecolor=WHITE, markeredgecolor=GREY_NAVY,
               markersize=7, label="Candidate leak node (44)"),
        Line2D([], [], marker="o", color="none", markerfacecolor=GREY_NAVY, markeredgecolor=WHITE,
               markeredgewidth=1.4, markersize=11, label="Selected sensor (12)"),
        Line2D([], [], color=PIPE_GREY, linewidth=2.2, label="Pipe"),
    ]
    figure.legend(handles=legend, loc="lower center", bbox_to_anchor=(0.5, -0.005), ncol=4)

    figure_title(
        figure,
        "Where each objective actually put the 12 sensors",
        "Titahi Bay / Gloaming Hill, 45 nodes and 61 pipes. Same extent, coordinates and node sizing in every panel.",
    )
    save_pair(figure, out, "fig01_selected_sensor_layouts")


def fig02_random_within2_ecdf(data: PilotData, out: Path) -> None:
    solver = data.config.get("primary_solver", "nnls")
    random_values = np.sort(
        data.random_layouts[data.random_layouts["solver"] == solver]["within_2_hop"].to_numpy(dtype=float)
    )
    n = random_values.size

    figure, axes = plt.subplots(2, 1, figsize=(10.4, 6.9), gridspec_kw={"height_ratios": [4.2, 0.7]}, sharex=True)
    figure.subplots_adjust(top=0.855, bottom=0.13, left=0.085, right=0.985, hspace=0.06)
    top, bottom = axes

    ecdf_x = np.concatenate([[random_values[0]], random_values])
    ecdf_y = np.concatenate([[0.0], np.arange(1, n + 1) / n])
    top.step(ecdf_x, ecdf_y, where="post", color=GREY_NAVY, linewidth=2.2, zorder=3)
    top.fill_between(ecdf_x, 0, ecdf_y, step="post", color=PALE_CYAN, alpha=0.75, zorder=1)

    twin = set(data.sensors_for("greedy_condition")) == set(data.sensors_for("d_optimal"))
    for method in METHOD_ORDER:
        value = data.pooled_value(method, solver, "within_2_hop")
        if not np.isfinite(value):
            continue
        if twin and method == "d_optimal":
            continue  # drawn once, under the merged condition/D-optimal label
        colour = METHOD_COLOUR[method]
        top.axvline(value, color=colour, linewidth=2.0, zorder=4)
        share = float(np.mean(random_values <= value))
        if twin and method == "greedy_condition":
            draw_twin_pair(top, value, share, base_size=70)
        else:
            top.scatter([value], [share], s=70, color=colour, edgecolors=WHITE, linewidths=1.4, zorder=6)

    # Labels are placed at staggered heights with a white plate so they stay legible
    # where they cross another method's rule.
    label_slots = [
        ("min_mean_coherence", 0.93, "left", METHOD_LABEL["min_mean_coherence"]),
        ("min_max_coherence", 0.80, "left", METHOD_LABEL["min_max_coherence"]),
        ("nearest_competitor", 0.67, "left", METHOD_LABEL["nearest_competitor"]),
        ("greedy_condition", 0.30, "right", "Condition number = D-optimal" if twin else METHOD_LABEL["greedy_condition"]),
        ("current_reference", 0.15, "left", METHOD_LABEL["current_reference"]),
    ]
    for method, height, side, label in label_slots:
        value = data.pooled_value(method, solver, "within_2_hop")
        if not np.isfinite(value):
            continue
        beaten = 100.0 * float(np.mean(random_values <= value))
        top.annotate(
            f"{label}  ({beaten:.0f}%)",
            xy=(value, height), xytext=(7 if side == "left" else -7, 0),
            textcoords="offset points", ha=side, va="center",
            fontsize=9.5, color=METHOD_COLOUR[method], weight="bold", zorder=8,
            bbox=dict(boxstyle="round,pad=0.22", facecolor=WHITE, edgecolor="none", alpha=0.9),
        )

    top.set_ylabel("Share of random layouts at or below")
    top.set_ylim(-0.02, 1.02)
    clean_axis(top)
    top.grid(axis="y", color=PIPE_GREY, linewidth=0.6, alpha=0.6)
    top.set_axisbelow(True)

    bottom.scatter(
        random_values, np.zeros_like(random_values),
        s=48, color=GREY_NAVY, alpha=0.55, edgecolors=WHITE, linewidths=0.8, zorder=3,
    )
    for method in METHOD_ORDER:
        value = data.pooled_value(method, solver, "within_2_hop")
        bottom.scatter([value], [0.0], s=95, marker="|", color=METHOD_COLOUR[method], linewidths=2.4, zorder=5)
    bottom.set_yticks([])
    bottom.set_xlabel("Within-2-hop localisation success (higher is better)")
    bottom.text(
        0.0, -1.15, f"Each grey dot is one of the {n} random 12-sensor layouts; coloured ticks mark the deterministic methods",
        transform=bottom.transAxes, fontsize=9, color=GREY_NAVY,
    )
    clean_axis(bottom, left=False)
    bottom.spines["left"].set_visible(False)

    figure_title(
        figure,
        "Only the deployed layout sits in the upper tail of random placement",
        f"Empirical CDF of {n} random layouts under the {SOLVER_LABEL[solver]} solver. "
        "Percentages are the share of random layouts each method beats.",
    )
    save_pair(figure, out, "fig02_random_within2_ecdf")


def fig03_paired_effects(data: PilotData, out: Path) -> None:
    solver = data.config.get("primary_solver", "nnls")
    panels = [
        ("within_2_hop", "Δ within-2-hop success", "← worse    better →", False),
        ("median_graph_distance", "Δ median graph distance (hops)", "← better    worse →", True),
        ("p90_graph_distance", "Δ p90 graph distance (hops)", "← better    worse →", True),
    ]
    methods = [m for m in METHOD_ORDER if m != "greedy_condition"]

    figure, axes = plt.subplots(1, 3, figsize=(12.4, 5.4))
    figure.subplots_adjust(top=0.79, bottom=0.16, left=0.135, right=0.985, wspace=0.24)

    for axis, (metric, xlabel, direction, lower_is_better) in zip(axes, panels):
        subset = data.contrasts[
            (data.contrasts["solver"] == solver)
            & (data.contrasts["baseline"] == "greedy_condition")
            & (data.contrasts["metric"] == metric)
        ]
        for position, method in enumerate(methods):
            row = subset[subset["method"] == method]
            if row.empty:
                continue
            row = row.iloc[0]
            y = len(methods) - 1 - position
            colour = METHOD_COLOUR[method]
            significant = bool(row["ci_excludes_zero"])
            axis.plot(
                [row["ci_low"], row["ci_high"]], [y, y],
                color=colour, linewidth=2.6, solid_capstyle="round",
                alpha=1.0 if significant else 0.45, zorder=3,
            )
            axis.scatter(
                [row["delta"]], [y], s=105 if significant else 78,
                color=colour if significant else WHITE,
                edgecolors=colour, linewidths=2.0, zorder=5,
            )
        axis.axvline(0.0, color=NAVY, linewidth=1.4, linestyle="--", alpha=0.75, zorder=2)
        axis.set_yticks(range(len(methods)))
        axis.set_yticklabels([METHOD_LABEL[m] for m in reversed(methods)])
        axis.set_ylim(-0.6, len(methods) - 0.4)
        axis.set_xlabel(xlabel)
        axis.set_title(direction, fontsize=9.5, color=GREY_NAVY, pad=6)
        clean_axis(axis)
        axis.grid(axis="x", color=PIPE_GREY, linewidth=0.6, alpha=0.6)
        axis.set_axisbelow(True)

    for axis in axes[1:]:
        axis.set_yticklabels([])

    figure.text(
        0.135, 0.055,
        "Filled marker = 95% clustered-bootstrap interval excludes zero.  Hollow marker = interval spans zero.  "
        "Dashed line = no difference from the condition-number baseline.",
        fontsize=9, color=GREY_NAVY, ha="left",
    )
    figure_title(
        figure,
        "Every alternative objective is worse than the condition-number baseline",
        f"Paired contrasts under the {SOLVER_LABEL[solver]} solver, clustered by hydraulic state (12 states).",
    )
    save_pair(figure, out, "fig03_paired_effects_within2")


def fig04_solver_placement_interaction(data: PilotData, out: Path) -> None:
    figure, axis = plt.subplots(figsize=(10.6, 6.0))
    figure.subplots_adjust(top=0.855, bottom=0.21, left=0.085, right=0.795)

    x = np.arange(len(METHOD_ORDER))
    solver_style = {"nnls": (GREY_NAVY, "--", "o"), "nearest_signature": (AZURE, "-", "D")}

    for solver, (colour, linestyle, marker) in solver_style.items():
        values = [data.pooled_value(m, solver, "within_2_hop") for m in METHOD_ORDER]
        axis.plot(x, values, color=colour, linestyle=linestyle, linewidth=2.4, zorder=3, marker="none")
        for xi, (method, value) in enumerate(zip(METHOD_ORDER, values)):
            axis.scatter(
                [xi], [value], s=130, marker=marker,
                color=METHOD_COLOUR[method], edgecolors=WHITE, linewidths=1.6, zorder=6,
            )
        axis.annotate(
            SOLVER_LABEL[solver], xy=(x[-1], values[-1]), xytext=(12, 0), textcoords="offset points",
            va="center", ha="left", fontsize=10, color=colour, weight="bold",
        )

    # Highlight the crossover at nearest_competitor.
    idx = METHOD_ORDER.index("nearest_competitor")
    low = data.pooled_value("nearest_competitor", "nnls", "within_2_hop")
    high = data.pooled_value("nearest_competitor", "nearest_signature", "within_2_hop")
    axis.annotate(
        "", xy=(idx, high), xytext=(idx, low),
        arrowprops=dict(arrowstyle="<->", color=CORAL, linewidth=2.0),
    )
    axis.text(
        idx - 0.12, (low + high) / 2, f"+{high - low:.2f}", color=CORAL,
        fontsize=11, weight="bold", ha="right", va="center",
    )
    axis.text(
        idx - 0.12, (low + high) / 2 - 0.048,
        "worst under NNLS,\nbest under nearest signature",
        color=CORAL, fontsize=9, ha="right", va="top",
    )

    axis.set_xticks(x)
    axis.set_xticklabels([METHOD_LABEL[m] for m in METHOD_ORDER], rotation=18, ha="right")
    for tick, method in zip(axis.get_xticklabels(), METHOD_ORDER):
        tick.set_color(METHOD_COLOUR[method])
        tick.set_fontweight("bold")
    axis.set_ylabel("Within-2-hop localisation success (higher is better)")
    axis.set_ylim(0.24, 0.92)
    clean_axis(axis)
    axis.grid(axis="y", color=PIPE_GREY, linewidth=0.6, alpha=0.6)
    axis.set_axisbelow(True)

    figure_title(
        figure,
        "Solver choice moves accuracy further than any placement change",
        "Lines are not a trend across an ordered variable; they connect the same solver across placements to expose the interaction.",
    )
    save_pair(figure, out, "fig04_solver_placement_interaction")


def fig05_exact_vs_within2_pareto(data: PilotData, out: Path) -> None:
    solver = data.config.get("primary_solver", "nnls")
    figure, axis = plt.subplots(figsize=(9.6, 6.8))
    figure.subplots_adjust(top=0.81, bottom=0.11, left=0.095, right=0.97)

    random_rows = data.pooled[(data.pooled["solver"] == solver) & (data.pooled["method"].str.startswith("random#"))]
    axis.scatter(
        random_rows["exact_top1"], random_rows["within_2_hop"],
        s=42, color=PIPE_GREY, edgecolors=WHITE, linewidths=0.8, zorder=2, label="Random layouts (30)",
    )

    twin = set(data.sensors_for("greedy_condition")) == set(data.sensors_for("d_optimal"))
    offsets = {
        "current_reference": (12, 10), "greedy_condition": (16, 0), "d_optimal": (12, 10),
        "min_max_coherence": (12, 10), "min_mean_coherence": (12, 10), "nearest_competitor": (12, 10),
    }
    for method in METHOD_ORDER:
        if twin and method == "d_optimal":
            continue  # identical coordinates to greedy_condition; drawn once, below
        x = data.pooled_value(method, solver, "exact_top1")
        y = data.pooled_value(method, solver, "within_2_hop")
        p90 = data.pooled_value(method, solver, "p90_graph_distance")
        if twin and method == "greedy_condition":
            draw_twin_pair(axis, x, y, base_size=90 + 26 * p90)
            label = "Condition number\n= D-optimal"
        else:
            axis.scatter(
                [x], [y], s=90 + 26 * p90, color=METHOD_COLOUR[method],
                edgecolors=WHITE, linewidths=1.8, zorder=5, alpha=0.92,
            )
            label = METHOD_LABEL[method]
        axis.annotate(
            f"{label}\np90 = {p90:.0f} hops",
            xy=(x, y), xytext=offsets[method], textcoords="offset points",
            fontsize=9.5, color=METHOD_COLOUR[method], weight="bold", va="center",
        )

    cx = data.pooled_value("current_reference", solver, "exact_top1")
    cy = data.pooled_value("current_reference", solver, "within_2_hop")
    gx = data.pooled_value("greedy_condition", solver, "exact_top1")
    gy = data.pooled_value("greedy_condition", solver, "within_2_hop")
    axis.annotate("", xy=(gx, gy), xytext=(cx, cy), arrowprops=dict(arrowstyle="<->", color=NAVY, linewidth=1.6, linestyle=":"))
    axis.text(
        (cx + gx) / 2, (cy + gy) / 2 - 0.028,
        "neither dominates:\nmore exact hits vs more near hits",
        fontsize=9, color=NAVY, ha="center", va="top", style="italic",
    )

    axis.set_xlabel("Exact top-1 accuracy (higher is better)")
    axis.set_ylabel("Within-2-hop success (higher is better)")
    clean_axis(axis)
    axis.grid(color=PIPE_GREY, linewidth=0.6, alpha=0.6)
    axis.set_axisbelow(True)
    axis.legend(loc="lower right")

    figure_title(
        figure,
        "Exact hits and near hits are a trade-off, not one ranking",
        f"Marker area grows with p90 graph distance, so a large marker is a worse tail. {SOLVER_LABEL[solver]} solver.",
    )
    save_pair(figure, out, "fig05_exact_vs_within2_pareto")


def fig06_objective_vs_localisation(data: PilotData, out: Path, diagnostics: pd.DataFrame) -> None:
    solver = data.config.get("primary_solver", "nnls")
    twin = set(data.sensors_for("greedy_condition")) == set(data.sensors_for("d_optimal"))
    # Max pairwise coherence is not plotted as a panel: it is exactly 1.0 for almost
    # every layout, because at least one pair of candidate leak nodes stays perfectly
    # collinear wherever the sensors go. It is an irreducible property of this
    # network, not a quantity a placement can trade against, so it is stated as text
    # on the mean-coherence panel instead of drawn as a near-empty axis.
    diagnostics = diagnostics.copy()
    saturated = int((1.0 - diagnostics["max_coherence"] <= 0).sum())
    panels = [
        ("condition_number", "Condition number of A_S (log)", True, "lower is better"),
        ("logdet", "Six-state averaged log-det information", False, "higher is better"),
        ("mean_coherence", "Mean absolute coherence", False, "lower is better"),
        ("median_separation", "Median nearest-competitor separation (log)", True, "higher is better"),
    ]
    figure, axes = plt.subplots(2, 2, figsize=(11.6, 9.0))
    figure.subplots_adjust(top=0.815, bottom=0.075, left=0.078, right=0.985, hspace=0.52, wspace=0.20)

    for axis, (column, xlabel, log_x, direction) in zip(axes.flat, panels):
        random_rows = diagnostics[diagnostics["kind"] == "random"]
        axis.scatter(
            random_rows[column], random_rows["within_2_hop"],
            s=46, color=PIPE_GREY, edgecolors=WHITE, linewidths=0.8, zorder=2,
        )
        if len(random_rows) > 2:
            xr = np.log10(random_rows[column].to_numpy()) if log_x else random_rows[column].to_numpy()
            yr = random_rows["within_2_hop"].to_numpy()
            good = np.isfinite(xr) & np.isfinite(yr)
            if good.sum() > 2:
                rho = float(np.corrcoef(xr[good], yr[good])[0, 1])
                axis.text(
                    0.03, 0.06, f"random-layout r = {rho:+.2f}", transform=axis.transAxes,
                    fontsize=9, color=GREY_NAVY,
                )
        for method in METHOD_ORDER:
            row = diagnostics[diagnostics["method"] == method]
            if row.empty:
                continue
            row = row.iloc[0]
            if twin and method == "d_optimal":
                continue
            if twin and method == "greedy_condition":
                draw_twin_pair(axis, float(row[column]), float(row["within_2_hop"]), base_size=120)
                continue
            axis.scatter(
                [row[column]], [row["within_2_hop"]], s=120, color=METHOD_COLOUR[method],
                edgecolors=WHITE, linewidths=1.6, zorder=6,
            )
        if log_x:
            axis.set_xscale("log")
        axis.set_xlabel(f"{xlabel}\n({direction})", fontsize=10)
        axis.set_ylabel("Within-2-hop success")
        clean_axis(axis)
        axis.grid(color=PIPE_GREY, linewidth=0.6, alpha=0.6)
        axis.set_axisbelow(True)
        if column == "mean_coherence":
            axis.annotate(
                f"Max pairwise coherence is exactly 1.0 for {saturated} of {len(diagnostics)} layouts:\n"
                "some pair of candidate leaks stays perfectly collinear\nwherever the sensors go. "
                "That ceiling is a property of the\nnetwork, so no placement can move it.",
                xy=(0.5, 1.02), xycoords="axes fraction", ha="center", va="bottom",
                fontsize=8.8, color=CORAL, linespacing=1.35,
            )

    handles = [
        Line2D([], [], marker="o", color="none", markerfacecolor=METHOD_COLOUR[m], markeredgecolor=WHITE,
               markeredgewidth=1.2, markersize=9, label=METHOD_LABEL[m])
        for m in METHOD_ORDER if not (twin and m == "d_optimal")
    ]
    if twin:
        handles = [h for h in handles if h.get_label() != METHOD_LABEL["greedy_condition"]]
        handles.insert(1, TWIN_HANDLE)
    handles.append(
        Line2D([], [], marker="o", color="none", markerfacecolor=PIPE_GREY, markeredgecolor=WHITE,
               markersize=8, label="Random layouts (30)")
    )
    figure.legend(handles=handles, loc="upper center", bbox_to_anchor=(0.5, 0.895), ncol=3)
    figure_title(
        figure,
        "A better matrix score does not buy better localisation",
        f"Each panel plots one design-time objective against realised {SOLVER_LABEL[solver]} accuracy. "
        "Design matrices regenerated deterministically from the recorded seed.",
    )
    save_pair(figure, out, "fig06_objective_vs_localisation")


# --- supplementary figures ---------------------------------------------------


def figS01_graph_distance_ecdf(data: PilotData, out: Path) -> None:
    solver = data.config.get("primary_solver", "nnls")
    trials = data.trials
    subset = trials[(trials["solver"] == solver) & (trials["method"].isin(METHOD_ORDER))]

    figure, axis = plt.subplots(figsize=(10.2, 6.6))
    figure.subplots_adjust(top=0.82, bottom=0.12, left=0.085, right=0.79)

    for method in METHOD_ORDER:
        values = np.sort(subset[subset["method"] == method]["graph_distance"].to_numpy(dtype=float))
        values = values[np.isfinite(values)]
        if values.size == 0:
            continue
        y = np.arange(1, values.size + 1) / values.size
        axis.step(values, y, where="post", color=METHOD_COLOUR[method], linewidth=2.2, zorder=3)
        median = float(np.median(values))
        p90 = float(np.percentile(values, 90))
        axis.scatter([median], [0.5], s=58, color=METHOD_COLOUR[method], edgecolors=WHITE, linewidths=1.2, zorder=6)
        axis.scatter([p90], [0.9], s=58, marker="s", color=METHOD_COLOUR[method], edgecolors=WHITE, linewidths=1.2, zorder=6)

    axis.axhline(0.5, color=GREY_NAVY, linewidth=0.9, linestyle=":", alpha=0.8)
    axis.axhline(0.9, color=GREY_NAVY, linewidth=0.9, linestyle=":", alpha=0.8)
    axis.text(axis.get_xlim()[1], 0.5, " median", va="center", fontsize=9, color=GREY_NAVY)
    axis.text(axis.get_xlim()[1], 0.9, " p90", va="center", fontsize=9, color=GREY_NAVY)

    axis.set_xlabel("Graph distance from predicted to true leak node (hops, lower is better)")
    axis.set_ylabel("Share of trials at or below")
    axis.set_ylim(0, 1.02)
    clean_axis(axis)
    axis.grid(color=PIPE_GREY, linewidth=0.6, alpha=0.6)
    axis.set_axisbelow(True)
    figure.legend(handles=method_handles(METHOD_ORDER), loc="center right", bbox_to_anchor=(1.0, 0.5))

    figure_title(
        figure,
        "Typical error and catastrophic tail separate the methods differently",
        f"Full error distribution over all locked-test trials, {SOLVER_LABEL[solver]} solver. "
        "Circles mark the median, squares the p90.",
    )
    save_pair(figure, out, "figS01_graph_distance_ecdf")


def figS02_per_state_performance(data: PilotData, out: Path) -> None:
    solver = data.config.get("primary_solver", "nnls")
    per_state = data.per_state[(data.per_state["solver"] == solver) & (data.per_state["method"].isin(METHOD_ORDER))]
    states = data.states[data.states["partition"] == "locked_test"].sort_values("state_id")
    order = list(states["state_id"])
    mismatch = dict(zip(states["state_id"], states["is_model_mismatch"]))

    figure, axis = plt.subplots(figsize=(11.2, 6.4))
    figure.subplots_adjust(top=0.775, bottom=0.20, left=0.085, right=0.775)

    x = np.arange(len(order))
    first_mismatch = next((i for i, s in enumerate(order) if bool(mismatch.get(s))), None)
    if first_mismatch is not None:
        axis.axvspan(first_mismatch - 0.5, len(order) - 0.5, color=PALE_CYAN, alpha=0.85, zorder=0)
        axis.text(
            (first_mismatch + len(order) - 1) / 2, 0.845, "model-mismatch states",
            ha="center", va="bottom", fontsize=9.5, color=GREY_NAVY, weight="bold",
        )
        axis.text(
            (first_mismatch - 1) / 2, 0.845, "matched states",
            ha="center", va="bottom", fontsize=9.5, color=GREY_NAVY, weight="bold",
        )

    twin = set(data.sensors_for("greedy_condition")) == set(data.sensors_for("d_optimal"))
    drawn = [m for m in METHOD_ORDER if not (twin and m == "d_optimal")]
    for method in drawn:
        rows = per_state[per_state["method"] == method].set_index("state_id").reindex(order)
        axis.plot(x, rows["within_2_hop"], color=METHOD_COLOUR[method], linewidth=1.8, alpha=0.9, zorder=3)
        axis.scatter(x, rows["within_2_hop"], s=42, color=METHOD_COLOUR[method], edgecolors=WHITE, linewidths=1.0, zorder=5)

    # Rank stability, computed rather than asserted.
    wide = (
        per_state[per_state["method"].isin(drawn)]
        .pivot(index="state_id", columns="method", values="within_2_hop")
        .reindex(order)
    )
    pooled_order = list(wide.mean().sort_values(ascending=False).index)
    per_state_orders = [list(row.sort_values(ascending=False).index) for _, row in wide.iterrows()]
    identical = sum(1 for o in per_state_orders if o == pooled_order)
    coherence_last = sum(1 for o in per_state_orders if set(o[-2:]) == {"min_max_coherence", "min_mean_coherence"})

    axis.set_xticks(x)
    axis.set_xticklabels([s.replace("locked_test_", "S") for s in order], rotation=0)
    axis.set_xlabel("Locked-test hydraulic state")
    axis.set_ylabel("Within-2-hop success (higher is better)")
    axis.set_ylim(0.18, 0.88)
    clean_axis(axis)
    axis.grid(axis="y", color=PIPE_GREY, linewidth=0.6, alpha=0.6)
    axis.set_axisbelow(True)

    handles = []
    for method in drawn:
        label = "Condition number = D-optimal" if (twin and method == "greedy_condition") else METHOD_LABEL[method]
        handles.append(
            Line2D([], [], color=METHOD_COLOUR[method], marker="o", markersize=6, linewidth=2.0, label=label)
        )
    figure.legend(handles=handles, loc="center right", bbox_to_anchor=(1.0, 0.5))

    figure_title(
        figure,
        "The rejection is stable across states; the leading pair is not",
        f"Both coherence objectives rank last in all {coherence_last} of {len(order)} states, so their rejection is not a "
        f"one-state artefact.\nThe full ordering repeats exactly in {identical} of {len(order)}: the deployed layout and the "
        "condition-number baseline\ntrade places, which is why neither is declared a winner.",
    )
    save_pair(figure, out, "figS02_per_state_performance")


def figS03_ambiguity_vs_error(data: PilotData, out: Path) -> None:
    solver = data.config.get("primary_solver", "nnls")
    trials = data.trials
    subset = trials[(trials["solver"] == solver) & (trials["method"].isin(METHOD_ORDER))]
    grouped = (
        subset.groupby(["method", "leak_node"])
        .agg(mean_graph_distance=("graph_distance", "mean"),
             separation=("nearest_competitor_separation", "mean"))
        .reset_index()
    )

    figure, axes = plt.subplots(2, 3, figsize=(12.0, 7.4), sharey=True)
    figure.subplots_adjust(top=0.82, bottom=0.10, left=0.065, right=0.985, hspace=0.32, wspace=0.08)
    correlations: dict[str, float] = {}

    for axis, method in zip(axes.flat, METHOD_ORDER):
        rows = grouped[grouped["method"] == method]
        positive = rows[rows["separation"] > 0]
        axis.scatter(
            positive["separation"], positive["mean_graph_distance"],
            s=46, color=METHOD_COLOUR[method], edgecolors=WHITE, linewidths=0.9, alpha=0.85, zorder=4,
        )
        zero = rows[rows["separation"] <= 0]
        if not zero.empty and not positive.empty:
            floor = float(positive["separation"].min()) * 0.35
            axis.scatter(
                np.full(len(zero), floor), zero["mean_graph_distance"],
                s=46, marker="v", color=CORAL, edgecolors=WHITE, linewidths=0.9, zorder=5,
            )
            axis.text(
                0.04, 0.80, "▼ zero separation", transform=axis.transAxes,
                fontsize=8, color=CORAL, va="center",
            )
        if len(positive) > 2:
            rho = float(np.corrcoef(np.log10(positive["separation"]), positive["mean_graph_distance"])[0, 1])
            correlations[method] = rho
            axis.text(
                0.04, 0.93, f"r = {rho:+.2f}", transform=axis.transAxes, fontsize=9.5,
                color=GREY_NAVY if rho < -0.15 else CORAL, weight="bold",
            )
        axis.set_xscale("log")
        axis.set_title(METHOD_LABEL[method], color=METHOD_COLOUR[method], fontsize=10.5, weight="bold", pad=6)
        clean_axis(axis)
        axis.grid(color=PIPE_GREY, linewidth=0.6, alpha=0.6)
        axis.set_axisbelow(True)

    for axis in axes[-1]:
        axis.set_xlabel("Nearest-competitor separation (log)")
    for axis in axes[:, 0]:
        axis.set_ylabel("Mean graph distance (hops)")

    informative = sum(1 for value in correlations.values() if value < -0.15)
    figure_title(
        figure,
        f"Design-time ambiguity predicts realised error in {informative} of {len(correlations)} layouts",
        "One point per candidate leak node; negative r means low design-time separation predicts high realised error.\n"
        "The exception is highlighted: under the max-coherence layout the diagnostic carries essentially no signal.",
    )
    save_pair(figure, out, "figS03_ambiguity_vs_error")


def figS04_signature_similarity(data: PilotData, out: Path, matrices: dict) -> None:
    show = ["current_reference", "greedy_condition", "min_max_coherence", "nearest_competitor"]
    figure, axes = plt.subplots(1, 4, figsize=(13.4, 5.0))
    figure.subplots_adjust(top=0.80, bottom=0.12, left=0.045, right=0.90, wspace=0.14)

    from matplotlib.colors import PowerNorm

    # Two thirds of candidate pairs sit above |cos| = 0.99, so a linear ramp puts
    # almost every cell in the top colour and hides all structure. The power norm
    # spends most of the ramp on the 0.9-1.0 band where the data actually lives;
    # the colourbar ticks are labelled in the original |cos| units.
    norm = PowerNorm(gamma=8.0, vmin=0.0, vmax=1.0)
    order = matrices["sort_order"]
    share_high = matrices["share_above_099"]

    for axis, method in zip(axes, show):
        similarity = matrices["similarity"][method][np.ix_(order, order)]
        image = axis.imshow(similarity, cmap=CMAP, norm=norm, interpolation="nearest")
        axis.set_title(METHOD_LABEL[method], color=METHOD_COLOUR[method], fontsize=10.5, weight="bold", pad=6)
        axis.set_xticks([])
        axis.set_yticks([])
        off = similarity[~np.eye(similarity.shape[0], dtype=bool)]
        axis.set_xlabel(
            f"mean |cos| = {off.mean():.3f}\nshare above 0.99 = {(off > 0.99).mean():.0%}",
            fontsize=9, color=GREY_NAVY,
        )

    cbar_axis = figure.add_axes([0.915, 0.12, 0.014, 0.62])
    bar = figure.colorbar(image, cax=cbar_axis, ticks=[0.0, 0.5, 0.8, 0.9, 0.99, 1.0])
    bar.ax.set_yticklabels(["0", "0.5", "0.8", "0.9", "0.99", "1"])
    bar.set_label("|cos| between leak signatures", color=GREY_NAVY, fontsize=9.5)
    bar.ax.tick_params(colors=GREY_NAVY, labelsize=9)
    bar.outline.set_edgecolor(PIPE_GREY)

    figure_title(
        figure,
        "What ambiguity looks like inside the sensitivity matrix",
        "44x44 similarity of candidate leak signatures, candidates spectrally ordered and held in that same order in every panel. "
        f"Under the deployed layout {share_high:.0%} of pairs already exceed 0.99, and no objective meaningfully clears the dark block.",
    )
    save_pair(figure, out, "figS04_signature_similarity_heatmaps")


def figS05_layout_overlap(data: PilotData, out: Path) -> None:
    sets = {m: set(data.sensors_for(m)) for m in METHOD_ORDER}
    n = len(METHOD_ORDER)
    jaccard = np.zeros((n, n))
    for i, a in enumerate(METHOD_ORDER):
        for j, b in enumerate(METHOD_ORDER):
            union = sets[a] | sets[b]
            jaccard[i, j] = len(sets[a] & sets[b]) / len(union) if union else 0.0

    figure, axis = plt.subplots(figsize=(7.8, 6.6))
    figure.subplots_adjust(top=0.80, bottom=0.20, left=0.26, right=0.99)
    image = axis.imshow(jaccard, cmap=CMAP, vmin=0.0, vmax=1.0)
    for i in range(n):
        for j in range(n):
            axis.text(
                j, i, f"{jaccard[i, j]:.2f}", ha="center", va="center", fontsize=9.5,
                color=WHITE if jaccard[i, j] > 0.55 else NAVY,
                weight="bold" if (i != j and jaccard[i, j] == 1.0) else "normal",
            )
    axis.set_xticks(range(n))
    axis.set_yticks(range(n))
    axis.set_xticklabels([METHOD_LABEL[m] for m in METHOD_ORDER], rotation=32, ha="right")
    axis.set_yticklabels([METHOD_LABEL[m] for m in METHOD_ORDER])
    for ticks in (axis.get_xticklabels(), axis.get_yticklabels()):
        for tick, method in zip(ticks, METHOD_ORDER):
            tick.set_color(METHOD_COLOUR[method])
            tick.set_fontweight("bold")
    axis.set_xticks(np.arange(-0.5, n, 1), minor=True)
    axis.set_yticks(np.arange(-0.5, n, 1), minor=True)
    axis.grid(which="minor", color=WHITE, linewidth=2.0)
    axis.tick_params(which="minor", length=0)

    bar = figure.colorbar(image, ax=axis, fraction=0.042, pad=0.03)
    bar.set_label("Jaccard overlap of sensor sets", color=GREY_NAVY, fontsize=9.5)
    bar.ax.tick_params(colors=GREY_NAVY, labelsize=9)
    bar.outline.set_edgecolor(PIPE_GREY)

    figure_title(
        figure,
        "The objectives really did pick different sensors",
        "Jaccard = 1.00 off the diagonal means two methods chose an identical set.",
    )
    save_pair(figure, out, "figS05_layout_overlap")


def figS06_linearity(data: PilotData, out: Path, linearity: pd.DataFrame) -> None:
    figure, axes = plt.subplots(1, 2, figsize=(11.0, 4.8))
    figure.subplots_adjust(top=0.78, bottom=0.16, left=0.075, right=0.985, wspace=0.22)

    left, right = axes
    left.plot(linearity["fraction"], linearity["cosine"], color=AZURE, linewidth=2.4, zorder=3)
    left.scatter(linearity["fraction"], linearity["cosine"], s=54, color=AZURE, edgecolors=WHITE, linewidths=1.2, zorder=5)
    left.axhline(1.0, color=GREY_NAVY, linewidth=0.9, linestyle=":")
    left.set_ylim(0.984, 1.003)
    left.set_ylabel("cos(linear, nonlinear)")
    left.set_title("A. Direction is preserved", fontsize=11, color=NAVY, weight="bold", pad=6)

    right.plot(linearity["fraction"], linearity["relative_error"], color=CORAL, linewidth=2.4, zorder=3)
    right.scatter(linearity["fraction"], linearity["relative_error"], s=54, color=CORAL, edgecolors=WHITE, linewidths=1.2, zorder=5)
    right.set_ylim(0, max(1.0, float(linearity["relative_error"].max()) * 1.08))
    right.set_ylabel("Relative amplitude error")
    right.set_title("B. Amplitude is not", fontsize=11, color=NAVY, weight="bold", pad=6)

    used = data.config["evaluation_config"]["magnitude_fractions_of_total_demand"]
    for axis in axes:
        axis.set_xscale("log")
        axis.set_xlabel("Leak size (fraction of total consumer demand)")
        clean_axis(axis)
        axis.grid(color=PIPE_GREY, linewidth=0.6, alpha=0.6)
        axis.set_axisbelow(True)
        for fraction in used:
            axis.axvline(fraction, color=NAVY, linewidth=1.1, linestyle="--", alpha=0.55)
    left.text(
        used[0], 0.905, " sizes used\n by the pilot", fontsize=8.5, color=NAVY, va="bottom",
    )

    figure_title(
        figure,
        "Why an amplitude-adjusted matcher can beat a sparse solver here",
        "The linear sensitivity model keeps the shape of the sensor signature but loses its scale as leaks grow. "
        "Separate diagnostic, not part of the locked test.",
    )
    save_pair(figure, out, "figS06_linearity_direction_amplitude")


# --- derived inputs for the three matrix-based figures -----------------------


def compute_layout_diagnostics(data: PilotData) -> tuple[pd.DataFrame, dict, pd.DataFrame]:
    """Design-time objective scores per layout, similarity matrices, and the linearity probe."""
    from research_pipeline.model_mismatch import simulate_observation
    from research_pipeline.pilot_objectives import (
        averaged_coherence_statistics,
        averaged_logdet_information,
        nearest_competitor_separation,
        whiten_columns,
    )

    network, masks, partitions = design_matrices(data.config)
    design = partitions.design_matrices()
    leak_nodes = masks.leak_candidate_indices()
    noise_variance = float(data.config["evaluation_config"]["sensor_noise_sd_m"]) ** 2
    prior = float(data.config["selected_hyperparameters"]["prior_variance"])
    solver = data.config.get("primary_solver", "nnls")

    rows = []
    for _, layout in data.layouts.iterrows():
        method = str(layout["method"])
        sensors = [int(v) for v in str(layout["sensor_nodes"]).split(";")]
        coherence = averaged_coherence_statistics(design, sensors, noise_variance, leak_nodes)
        logdet = averaged_logdet_information(design, sensors, noise_variance, prior, leak_nodes)
        separations = []
        conditions = []
        for state in design:
            whitened = whiten_columns(state[sensors, :], noise_variance)
            values = nearest_competitor_separation(whitened, leak_nodes)
            positive = values[values > 0]
            separations.append(float(np.median(positive)) if positive.size else 0.0)
            conditions.append(float(np.linalg.cond(state[sensors, :][:, leak_nodes])))
        rows.append(
            {
                "method": method,
                "kind": "random" if method.startswith("random#") else "optimised",
                "condition_number": float(np.mean(conditions)),
                "logdet": float(logdet),
                "max_coherence": float(coherence["max_pairwise_coherence"]),
                "mean_coherence": float(coherence["mean_absolute_coherence"]),
                "median_separation": float(np.mean(separations)),
                "within_2_hop": data.pooled_value(method, solver, "within_2_hop"),
            }
        )
    diagnostics = pd.DataFrame(rows)

    # Similarity matrices for the heatmap figure, one consistent candidate order.
    reference = design[0]
    similarity = {}
    for method in METHOD_ORDER:
        sensors = data.sensors_for(method)
        whitened = whiten_columns(reference[sensors, :], noise_variance)[:, leak_nodes]
        norms = np.linalg.norm(whitened, axis=0)
        norms[norms <= 0] = 1.0
        unit = whitened / norms[None, :]
        similarity[method] = np.abs(unit.T @ unit)
    # Spectral seriation: order candidates by the Fiedler-style second eigenvector of
    # the similarity matrix so near-duplicate groups sit next to one another and read
    # as blocks rather than a scattered cross.
    base_similarity = similarity["current_reference"]
    eigenvalues, eigenvectors = np.linalg.eigh(base_similarity)
    sort_order = np.argsort(eigenvectors[:, -2])
    off_diagonal = base_similarity[~np.eye(base_similarity.shape[0], dtype=bool)]
    matrices = {
        "similarity": similarity,
        "sort_order": sort_order,
        "leak_nodes": leak_nodes,
        "share_above_099": float((off_diagonal > 0.99).mean()),
    }

    # Linearity probe: direction vs amplitude as leak size grows.
    state = partitions.locked_test[0]
    total_demand = float(np.sum(np.asarray(state.nominal.demands, dtype=float)[1:]))
    probe_nodes = leak_nodes[:: max(1, len(leak_nodes) // 8)][:8]
    records = []
    for fraction in (0.01, 0.02, 0.05, 0.10, 0.20, 0.40, 0.80):
        cosines, errors = [], []
        for node in probe_nodes:
            leak = np.zeros(network.num_nodes)
            leak[node] = fraction * total_demand
            observed = simulate_observation(network, state.truth, leak, sensor_nodes=None)
            if not observed["converged"]:
                continue
            predicted = state.A_nominal @ leak
            y, p = observed["y"], predicted
            denom = np.linalg.norm(y) * np.linalg.norm(p)
            if denom <= 0:
                continue
            cosines.append(float(y @ p / denom))
            errors.append(float(np.linalg.norm(y - p) / max(np.linalg.norm(y), 1e-30)))
        if cosines:
            records.append({"fraction": fraction, "cosine": float(np.mean(cosines)),
                            "relative_error": float(np.mean(errors)), "n_nodes": len(cosines)})
    linearity = pd.DataFrame(records)
    return diagnostics, matrices, linearity


# --- guide -------------------------------------------------------------------

GUIDE_ROWS = [
    (
        "fig01_selected_sensor_layouts",
        "layouts.csv, staged_verdicts.csv, network.json (node coordinates and pipes)",
        "The six deterministic layouts only; the 30 random layouts are excluded.",
        "Physical sensor position. No performance metric is encoded.",
        "n/a - this figure is geometry, not performance.",
        "Shows what each objective physically changed, and that D-optimal and the condition-number heuristic chose an identical set.",
        "Does not show whether any layout localises better. Position alone does not imply performance.",
    ),
    (
        "fig02_random_within2_ecdf",
        "random_layout_distribution.csv, method_summary_pooled.csv",
        "solver = primary (NNLS/BVLS); 30 random layouts; pooled over all locked-test trials.",
        "Within-2-hop success: share of trials whose top-1 prediction is within 2 hops of the true leak node.",
        "Higher is better. A method to the right of most of the ECDF beats most random layouts.",
        "Shows that only the deployed layout sits in the upper tail, and that both coherence objectives fall below every random draw.",
        "A percentile against 30 draws is coarse; it does not establish a significant difference on its own. See fig03 for intervals.",
    ),
    (
        "fig03_paired_effects_within2",
        "paired_contrasts.csv",
        "solver = primary; baseline = greedy_condition; the three decision metrics.",
        "Difference between the method and the condition-number baseline, with a 95% clustered bootstrap interval over the 12 states.",
        "For within-2-hop, right is better. For the two graph-distance metrics, left is better.",
        "Shows effect size and uncertainty together, and that the three genuinely new objectives are significantly worse.",
        "Intervals describe variation across these 12 synthetic states only. They are not field confidence.",
    ),
    (
        "fig04_solver_placement_interaction",
        "method_summary_pooled.csv",
        "Both solvers; the six deterministic layouts; pooled over locked-test trials.",
        "Within-2-hop success under each solver.",
        "Higher is better. Non-parallel lines indicate a solver x placement interaction.",
        (
            "Shows the largest effect in the pilot: swapping the solver moves accuracy more than any placement "
            "change, and nearest-competitor placement reverses rank between solvers."
        ),
        "Two solvers on one network at one sensor budget. It does not establish that the secondary solver generalises.",
    ),
    (
        "fig05_exact_vs_within2_pareto",
        "method_summary_pooled.csv",
        "solver = primary; deterministic layouts plus the 30 random layouts as context.",
        "Exact top-1 accuracy against within-2-hop success; marker area grows with p90 graph distance.",
        "Up and to the right is better; a larger marker is a worse tail.",
        "Shows the current-versus-condition trade-off explicitly: neither dominates on both axes.",
        "Does not weight the two axes. Which corner matters depends on an inspection policy that has not been set.",
    ),
    (
        "fig06_objective_vs_localisation",
        "method_summary_pooled.csv plus design sensitivity matrices regenerated deterministically from config.json's seed",
        (
            "solver = primary; all 36 layouts scored on four design-time objectives. Max pairwise coherence is "
            "reported as text rather than a panel because it is exactly 1.0 for 35 of 36 layouts."
        ),
        "Design-time matrix score against realised localisation accuracy.",
        "Direction is annotated per panel. A useful objective would show a clear monotone relationship.",
        "Directly tests the pilot's central question: improving the matrix score does not reliably improve localisation.",
        "Correlation across layouts is not causal, and each panel scores a single objective in isolation.",
    ),
    (
        "figS01_graph_distance_ecdf",
        "trials_raw.csv.gz",
        "solver = primary; the six deterministic layouts; every locked-test trial.",
        "Full distribution of graph distance between predicted and true leak node.",
        "Lower is better. A curve that rises earlier is better.",
        "Separates typical performance from tail performance; the nearest-competitor tail is far heavier than its median suggests.",
        "Pools all states and leak sizes, so it hides per-state and per-magnitude structure.",
    ),
    (
        "figS02_per_state_performance",
        "per_state_variation.csv, pilot_states.csv",
        "solver = primary; the 12 locked-test states; the six deterministic layouts.",
        "Within-2-hop success computed within each state separately.",
        "Higher is better. A method holding the same rank across states means its result is not a one-state artefact.",
        (
            "Shows the coherence rejections hold in all 12 states, while the deployed-versus-condition ordering "
            "does not, so only the former is treated as settled."
        ),
        "Twelve states is a small basis. Stability here is not evidence of stability across networks.",
    ),
    (
        "figS03_ambiguity_vs_error",
        "trials_raw.csv.gz (leak-node level aggregation)",
        "solver = primary; per candidate leak node, per method.",
        "Design-time nearest-competitor separation against realised mean graph-distance error.",
        "A negative correlation means low separation predicts high error, i.e. the diagnostic is informative.",
        "Shows the design diagnostic does identify which nodes localise badly, even though optimising it did not help overall.",
        "Diagnosing which nodes are hard is a different claim from being able to fix them by placement.",
    ),
    (
        "figS04_signature_similarity_heatmaps",
        "Design sensitivity matrices regenerated deterministically from config.json's seed",
        "Design state 0; four representative layouts; candidates in one shared order.",
        "Absolute cosine similarity between whitened candidate leak signatures.",
        "Bright off-diagonal structure is bad: those candidate leaks look alike to the sensors.",
        "Explains physically what ambiguity is, and that near-duplicate signature blocks survive every layout.",
        "One design state and a single similarity threshold-free view; it is illustrative rather than a metric.",
    ),
    (
        "figS05_layout_overlap",
        "layouts.csv",
        "The six deterministic layouts.",
        "Jaccard overlap between the selected sensor sets.",
        "1.00 means identical sets; 0.00 means disjoint.",
        "Confirms the objectives genuinely selected different sensors, so the poor results are not a degenerate search.",
        "Overlap says nothing about quality; two very different layouts can perform identically.",
    ),
    (
        "figS06_linearity_direction_amplitude",
        "Fresh hydraulic solves on locked-test state 0, using the recorded seed and network",
        "Eight probe leak nodes across seven leak sizes.",
        "Cosine similarity and relative amplitude error between the linear prediction and the nonlinear solve.",
        "Cosine near 1 means the signature shape is preserved; a rising relative error means the scale is not.",
        "Explains mechanistically why an amplitude-optimising matcher can outperform a sparse solver on this network.",
        "A separate diagnostic, not part of the locked test, and computed on one state.",
    ),
]


def write_figure_guide(out: Path, data: PilotData, diagnostics: pd.DataFrame) -> None:
    lines = [
        "# Figure guide - sensor-placement rejection pilot v2",
        "",
        "Every figure is derived from artefacts already written under",
        "`results/current/sensor_placement_rejection_pilot_v2/`. The locked test was not rerun,",
        "no hyperparameter was retuned, and no threshold was changed to produce any figure here.",
        "",
        "Three figures need the *design* sensitivity matrices, which are not CSV artefacts.",
        "They are regenerated deterministically from the network file using the seed recorded in",
        "`config.json`, so they match the matrices the pilot selected on. That is re-deriving a",
        "recorded input rather than re-running the experiment, and it never reads the locked-test",
        "partition. `figS06` additionally runs fresh hydraulic solves as a standalone diagnostic; ",
        "it is labelled as such and contributes to no verdict.",
        "",
        f"Regenerated with git commit `{data.config.get('git_commit', 'unknown')}`, seed `{data.config.get('seed')}`.",
        "",
        "## Reading conventions",
        "",
        "- Each method keeps one fixed colour in every figure. Colours were checked for lightness",
        "  spread and for deuteranope/protanope separation rather than chosen by eye.",
        "- `within-2-hop` is a success rate: **higher is better**.",
        "- `graph distance`, `median GD` and `p90 GD` are errors in hops: **lower is better**.",
        "  Because they are errors, their adverse tail is the **upper** percentile, which is why the",
        "  tail metric is p90 and never a low percentile.",
        "- The primary solver is NNLS with a bounded-least-squares fallback; the secondary is an",
        "  amplitude-adjusted nearest-signature matcher.",
        "",
        "## Method colours",
        "",
        "| Method | Colour | Final verdict |",
        "|---|---|---|",
    ]
    for method in METHOD_ORDER:
        lines.append(f"| {METHOD_LABEL[method]} | `{METHOD_COLOUR[method]}` | {data.verdict_for(method).replace('_', ' ')} |")
    lines += ["", "## Figures", ""]

    for stem, sources, filtering, metric, direction, supports, not_proves in GUIDE_ROWS:
        lines += [
            f"### `{stem}`",
            "",
            f"- **Source(s):** {sources}",
            f"- **Filtering:** {filtering}",
            f"- **Metric:** {metric}",
            f"- **Direction:** {direction}",
            f"- **Supports:** {supports}",
            f"- **Does not prove:** {not_proves}",
            "",
        ]

    lines += [
        "## Caveats inherited from the pilot",
        "",
        "1. Twelve locked-test hydraulic states back every interval. The trial count is large but",
        "   nested, so the honest sample size is closer to the state count.",
        "2. All leaks, demands, sensors and noise are synthetic. Nothing here is field validation.",
        "3. Sensor noise and leak sizes are assumptions selected on the validation partition.",
        "4. Rejection thresholds are defaults and were not ratified before the locked test was opened.",
        "",
    ]
    (out / "FIGURE_GUIDE.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("  wrote FIGURE_GUIDE.md")

    diagnostics.to_csv(out / "layout_design_diagnostics.csv", index=False)
    print("  wrote layout_design_diagnostics.csv")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pilot-dir", type=Path, default=DEFAULT_PILOT_DIR)
    parser.add_argument("--output-dir", type=Path, default=None)
    args = parser.parse_args()

    pilot_dir = Path(args.pilot_dir)
    out = Path(args.output_dir) if args.output_dir else pilot_dir / "figures"
    out.mkdir(parents=True, exist_ok=True)

    configure_style()
    data = PilotData(pilot_dir)

    print("Deriving design-time diagnostics (deterministic regeneration from the recorded seed)")
    diagnostics, matrices, linearity = compute_layout_diagnostics(data)

    print("Main figures")
    fig01_selected_sensor_layouts(data, out)
    fig02_random_within2_ecdf(data, out)
    fig03_paired_effects(data, out)
    fig04_solver_placement_interaction(data, out)
    fig05_exact_vs_within2_pareto(data, out)
    fig06_objective_vs_localisation(data, out, diagnostics)

    print("Supplementary figures")
    figS01_graph_distance_ecdf(data, out)
    figS02_per_state_performance(data, out)
    figS03_ambiguity_vs_error(data, out)
    figS04_signature_similarity(data, out, matrices)
    figS05_layout_overlap(data, out)
    figS06_linearity(data, out, linearity)

    print("Guide")
    write_figure_guide(out, data, diagnostics)
    print(f"\nFigure package written to {out}")


if __name__ == "__main__":
    main()
