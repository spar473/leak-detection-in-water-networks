"""Poster and report figures from retained evidence; no hydraulic or inverse runs.

The companion notebook selects figures and calls these small rendering functions.
Numerical evidence is loaded separately from rendering. Output is confined to a
new figure package; input hashes are checked again when the package is finalised.
"""

from __future__ import annotations

import hashlib
import json
import platform
import sys
from dataclasses import dataclass, field
from pathlib import Path

import matplotlib
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.backends.backend_pdf import PdfPages
from matplotlib.collections import LineCollection
from matplotlib.lines import Line2D
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch
from matplotlib.ticker import PercentFormatter
from visual_reports.p4p_figure_style import P4P, apply_p4p_style

ROOT = Path(__file__).resolve().parents[2]
NETWORK = "data/network_design/titahi_bay_gloaming_hill"
CD = "results/candidate_density/candidate_density_20260921"
PILOT = "results/current/solver_placement_generalisation_pilot_v1"
SETS = "results/workstreams/point_vs_set_estimation_v1/titahi_bay_gloaming_hill_n45_sensors12"
VALIDATION = "results/next_phase/external_hydraulic_validation_v1"
METHODS = {
    "linear_nearest_signature": ("Linear signature", P4P["navy"], "o", "-"),
    "nonlinear_one_sparse": ("Nonlinear hydraulic", P4P["blue"], "s", "--"),
}
SOURCES = {
    "parent_nodes": f"{NETWORK}/parent/parent_nodes.csv",
    "parent_pipes": f"{NETWORK}/parent/parent_pipes.csv",
    "exact_nodes": f"{NETWORK}/exact_reduced/exact_reduced_nodes.csv",
    "exact_pipes": f"{NETWORK}/exact_reduced/exact_reduced_pipes.csv",
    "map_nodes": f"{NETWORK}/map_reduced/map_reduced_node_parent_crosswalk.csv",
    "map_pipes": f"{NETWORK}/map_reduced/map_reduced_edge_parent_paths.csv",
    "roles": f"{NETWORK}/parent_experiment/parent_experiment_definition.json",
    "runtime": f"{NETWORK}/phase9_decision/runtime_summary.csv",
    "closeout": f"{NETWORK}/phase9_decision/exact_parent_closeout.csv",
    "density_claim": f"{CD}/06_tables/primary_claim.json",
    "density_trials": f"{CD}/04_inference_pool178/case_results.csv",
    "solver_contrasts": f"{PILOT}/solver_contrasts_all_datasets.csv",
    "solver_protocol": f"{PILOT}/PREREGISTRATION.md",
    "solver_ratification": f"{PILOT}/THRESHOLD_RATIFICATION.md",
    "solver_n45_states": f"{PILOT}/n45_sensors12/pilot_states.csv",
    "solver_n60_states": f"{PILOT}/n60_sensors12/pilot_states.csv",
    "solver_n45_summary": f"{PILOT}/n45_sensors12/summary_by_arm.csv",
    "solver_n60_summary": f"{PILOT}/n60_sensors12/summary_by_arm.csv",
    "coverage": f"{SETS}/analysis/coverage_burden_curve.csv",
    "coverage_summary": f"{SETS}/analysis/headline_summary_table.csv",
    "coverage_config": f"{SETS}/run_config.json",
    "coverage_states": f"{SETS}/states.csv",
    "epanet_nodes": f"{VALIDATION}/canonical_node_comparison.csv",
    "epanet_pipes": f"{VALIDATION}/canonical_pipe_comparison.csv",
    "epanet_summary": f"{VALIDATION}/validation_summary.json",
    "sensitivity_summary": "results/next_phase/external_hydraulic_validation_v1_leak_sensitivity/validation_summary.json",
    "equations": "docs/PROJECT_GUIDE.md",
    "corrections": "docs/CORRECTIONS.md",
}


def digest(path: Path) -> str:
    """Hash a source or export without importing an experiment runner."""
    with path.open("rb") as handle:
        return hashlib.file_digest(handle, "sha256").hexdigest()


def require(condition: bool, message: str) -> None:
    if not condition:
        raise ValueError(message)


@dataclass
class Evidence:
    root: Path
    values: dict
    hashes: dict
    checks: dict

    def __getitem__(self, key):
        return self.values[key]

    def source_records(self, keys):
        return [{"path": SOURCES[k], "sha256": self.hashes[k]} for k in keys]

    def verify_unchanged(self):
        changed = [SOURCES[k] for k in self.hashes if digest(self.root / SOURCES[k]) != self.hashes[k]]
        require(not changed, f"Retained inputs changed during rendering: {changed}")


def load_evidence(root: Path = ROOT) -> Evidence:
    """Load bounded summaries and reconcile consequential values independently."""
    values, hashes = {}, {}
    for key, rel in SOURCES.items():
        path = root / rel
        require(path.is_file(), f"Missing retained source: {path}")
        hashes[key] = digest(path)
        if path.suffix == ".csv":
            values[key] = pd.read_csv(path, float_precision="round_trip")
        elif path.suffix == ".json":
            values[key] = json.loads(path.read_text(encoding="utf-8"))
        else:
            values[key] = path.read_text(encoding="utf-8")
    e = Evidence(root, values, hashes, {})
    require(len(e["parent_nodes"]) == 770 and len(e["parent_pipes"]) == 869, "Parent inventory changed")
    require(len(e["exact_nodes"]) == 179 and len(e["exact_pipes"]) == 259, "Exact inventory changed")
    require(len(e["map_nodes"]) == 45 and len(e["map_pipes"]) == 61, "Map inventory changed")
    parent_ids = set(e["parent_nodes"].parent_node_id)
    for key in ("exact_nodes", "map_nodes"):
        require(set(e[key].parent_node_id) <= parent_ids, f"Unresolved identities in {key}")
        require(e[key].parent_node_id.is_unique, f"Duplicate identities in {key}")
    runtime = e["runtime"].query("task == 'selected_40_solve_suite'").set_index("arm")
    require((runtime.n == 3).all(), "Matched forward benchmark must have three suite repetitions")
    np.testing.assert_allclose(runtime.parent_over_arm_speedup, runtime.loc["parent", "median_s"] / runtime.median_s, rtol=1e-12)
    e.checks["network_inventories_and_matched_runtime"] = "passed"
    headline = e["density_trials"][e["density_trials"].magnitude_fraction.round(6).isin([0.05, 0.1, 0.2])]
    trial_key = ["estimator", "case_id", "sigma_mm", "replicate"]
    require(not headline.duplicated(trial_key).any(), "Duplicated candidate-density trial keys")
    for method, claim in e["density_claim"]["per_estimator"].items():
        frame = headline[headline.estimator == method]
        require(len(frame) == claim["trials_per_pool"] == 1296, "Candidate-density headline denominator changed")
        np.testing.assert_allclose(frame.exact_location_correct.mean(), claim["macro_top1_p178"], atol=1e-12)
        np.testing.assert_allclose(claim["point_estimate"], claim["macro_top1_p178"] - claim["macro_top1_p9"], atol=1e-12)
        require(frame.state_id.nunique() == 3 and frame.true_parent_node_id.nunique() == 9, "Density scope changed")
    e.checks["density_primary_vs_retained_trial_rows"] = "passed"
    for n in (45, 60):
        states = e[f"solver_n{n}_states"].query("partition == 'locked_test'")
        require(len(states) == 12 and int(states.usable.sum()) == 10, "Solver pilot feasibility scope changed")
        arms = e[f"solver_n{n}_summary"]
        contrasts = e["solver_contrasts"]
        contrasts = contrasts[contrasts.dataset == f"n{n}_sensors12"]
        for metric in ("within_2_hop", "p90_graph_distance"):
            column = "within_2_hop" if metric == "within_2_hop" else "p90_graph_distance"
            primary = arms[arms.placement.isin(["current_reference", "greedy_condition", "nearest_competitor"])]
            pivot = primary.pivot(index="placement", columns="solver", values=column)
            delta = pivot.nearest_signature - pivot.nnls_bvls
            recorded = contrasts[(contrasts.estimand == "solver_main_effect") & (contrasts.metric == metric)].iloc[0]
            np.testing.assert_allclose(delta.mean(), recorded.estimate, atol=1e-12)
    e.checks["solver_main_effect_vs_independent_arm_summaries"] = "passed"
    coverage = e["coverage"].query("partition == 'locked_test' and method == 'nearest_signature'").sort_values("k")
    require(coverage.k.is_unique and set(coverage.k) == set(range(1, 45)), "Shortlist curve is incomplete")
    require((np.diff(coverage.coverage) >= -1e-12).all(), "Shortlist coverage decreases")
    summary = e["coverage_summary"].query("method == 'nearest_signature'").iloc[0]
    np.testing.assert_allclose(coverage.set_index("k").loc[5, "coverage"], summary.top5_coverage, atol=1e-12)
    np.testing.assert_allclose(coverage.set_index("k").loc[5, "mean_survey_length_m"], summary.top5_burden_m, atol=1e-9)
    e.checks["shortlist_curve_vs_headline_summary"] = "passed"
    nodes, pipes = e["epanet_nodes"], e["epanet_pipes"]
    metrics = e["epanet_summary"]["canonical"]["metrics"]
    err = np.abs(nodes.local_transformed_head_m - nodes.epanet_source_referenced_head_m)
    head_scale = np.abs(nodes.epanet_source_referenced_head_m).max()
    np.testing.assert_allclose(err.mean() / head_scale, metrics["head_normalised_mae"], rtol=1e-10)
    flowerr = np.abs(pipes.local_transformed_flow_m3s - pipes.epanet_flow_m3s)
    np.testing.assert_allclose(flowerr.sum() / np.abs(pipes.epanet_flow_m3s).sum(), metrics["flow_normalised_l1_error"], rtol=1e-10)
    require(len(nodes) == 45 and len(pipes) == 61, "EPANET baseline inventory changed")
    e.checks["epanet_metrics_vs_retained_comparison_rows"] = "passed"
    return e


def canvas(profile: str, ratio: float, poster_width_mm: float = 240):
    """Physical-size profiles, consistent across the notebook's figure calls."""
    require(profile in ("poster", "report"), "Profile must be poster or report")
    apply_p4p_style("presentation" if profile == "poster" else "paper")
    width = (poster_width_mm if profile == "poster" else 144) / 25.4
    size = 16 if profile == "poster" else 8.7
    plt.rcParams.update(
        {
            "font.family": "DejaVu Sans",
            "font.size": size,
            "axes.labelsize": size,
            "axes.titlesize": size + 0.3,
            "xtick.labelsize": size - 1,
            "ytick.labelsize": size - 1,
            "legend.fontsize": size - 1,
            "pdf.fonttype": 42,
            "svg.fonttype": "none",
            "figure.facecolor": "white",
            "savefig.facecolor": "white",
        }
    )
    return plt.figure(figsize=(width, width * ratio), layout="constrained")


def clean(axis, grid=True):
    axis.spines[["top", "right"]].set_visible(False)
    axis.tick_params(colors=P4P["grey_navy"])
    axis.grid(False, axis="both")
    if grid:
        axis.grid(True, axis="y", color=P4P["pipe_grey"], alpha=0.45, linewidth=0.5)
    axis.set_axisbelow(True)


def percent_axis(axis, label):
    axis.set_ylim(0, 105)
    axis.set_yticks([0, 25, 50, 75, 100])
    axis.yaxis.set_major_formatter(PercentFormatter(100, decimals=0))
    axis.set_ylabel(label)
    clean(axis)


def result(figure, rows, title, caption, sources, scope, uncertainty="None displayed", status="retained evidence"):
    return {
        "figure": figure,
        "rows": pd.DataFrame(rows),
        "title": title,
        "caption": caption,
        "source_keys": sources,
        "scope": scope,
        "uncertainty": uncertainty,
        "evidence_status": status,
    }


def pipeline(e: Evidence, profile="poster", poster_width_mm=240):
    """An equation-led diagram that separates predicted signatures from observations."""
    fig = canvas(profile, 0.64, poster_width_mm)
    ax = fig.add_subplot()
    ax.set(xlim=(0, 10), ylim=(0, 6.3))
    ax.axis("off")
    boxes = [
        (0.2, 4.4, "GIS-informed network\nPipes, junctions, demands"),
        (3.55, 4.4, "Forward hydraulics\nSteady-state flow"),
        (6.9, 4.4, "Candidate signatures\nSensitivity matrix A"),
        (0.2, 0.8, "Sensor head changes\nSynthetic observations y"),
        (3.55, 0.8, "Inverse comparison\nRank candidate locations"),
        (6.9, 0.8, "Ranked shortlist\nCoverage + search extent"),
    ]
    for i, (x, y, text) in enumerate(boxes):
        ax.add_patch(
            FancyBboxPatch(
                (x, y),
                2.9,
                1.05,
                boxstyle="round,pad=0.12",
                linewidth=1,
                edgecolor=P4P["navy"],
                facecolor=P4P["pale_cyan"] if i in (2, 5) else "white",
            )
        )
        ax.text(x + 1.45, y + 0.525, text, ha="center", va="center", color=P4P["navy"], fontsize=plt.rcParams["font.size"] - 1)
    for start, end in [
        ((3.2, 4.925), (3.4, 4.925)),
        ((6.55, 4.925), (6.75, 4.925)),
        ((3.2, 1.325), (3.4, 1.325)),
        ((6.55, 1.325), (6.75, 1.325)),
        ((8.35, 4.15), (6.0, 2.05)),
    ]:
        ax.add_patch(FancyArrowPatch(start, end, arrowstyle="-|>", mutation_scale=14, color=P4P["navy"], linewidth=1.2))
    ax.text(
        3.25,
        3.05,
        r"$\mathbf{y}\approx\mathbf{A}\mathbf{x}+\boldsymbol{\varepsilon}$",
        ha="center",
        fontsize=plt.rcParams["font.size"] + 8,
        color=P4P["navy"],
    )
    ax.text(
        3.25,
        2.37,
        "x: leak withdrawals    ε: observation/model error",
        ha="center",
        color=P4P["grey_navy"],
        fontsize=max(7.5, plt.rcParams["font.size"] - 2),
    )
    rows = [{"step": i + 1, "label": t.replace("\n", ": ")} for i, (_, _, t) in enumerate(boxes)]
    return result(
        fig,
        rows,
        "From sparse head changes to a ranked shortlist",
        "Conceptual diagram of the implemented workflow. GIS informs network geometry; demands, sensors and observations are synthetic. "
        "The sensitivity matrix is a local linear approximation. Nonlinear hydraulic comparisons use the full forward model. "
        "A shortlist is a set of candidates and need not be a connected region. The solver head variable is a source-referenced head drop; "
        "an increase in that variable corresponds to lower absolute head.",
        ["equations", "corrections"],
        {"denominator": "not applicable", "role": "method illustration"},
        status="conceptual, protocol-backed",
    )


def network_reduction(e: Evidence, profile="poster", poster_width_mm=240):
    fig = canvas(profile, 0.94, poster_width_mm)
    grid = fig.add_gridspec(2, 3, height_ratios=[1.8, 1.0])
    nodes = e["parent_nodes"].set_index("parent_node_id")
    xy = nodes[["x_m", "y_m"]] / 1000
    pipes = e["parent_pipes"].set_index("parent_pipe_id")
    exact_pipe_ids = set()
    for ids in e["exact_pipes"].contributing_parent_pipe_ids:
        exact_pipe_ids.update(str(ids).split("|"))
    require(exact_pipe_ids <= set(pipes.index), "Exact edge provenance does not resolve to Parent pipes")
    variants = [
        ("Parent", e["parent_nodes"].parent_node_id, pipes, "770 nodes · 869 pipes"),
        ("Exact", e["exact_nodes"].parent_node_id, pipes.loc[sorted(exact_pipe_ids)], "179 nodes · 259 links"),
        ("Map", e["map_nodes"].parent_node_id, e["map_pipes"], "45 nodes · 61 links"),
    ]
    rows = []
    roles = e["roles"]
    for i, (name, ids, edges, subtitle) in enumerate(variants):
        ax = fig.add_subplot(grid[0, i])
        segments = []
        for _, edge in edges.iterrows():
            a, b = edge.from_parent_node_id, edge.to_parent_node_id
            coords = xy.loc[[a, b]].to_numpy()
            segments.append(coords)
            rows.append(
                {
                    "panel": name,
                    "kind": "edge",
                    "from": a,
                    "to": b,
                    "x0_km": coords[0, 0],
                    "y0_km": coords[0, 1],
                    "x1_km": coords[1, 0],
                    "y1_km": coords[1, 1],
                }
            )
        ax.add_collection(
            LineCollection(
                segments,
                colors=P4P["pipe_grey"] if name == "Parent" else P4P["grey_navy"],
                linewidths=0.55 if name == "Parent" else 0.8,
                zorder=1,
            )
        )
        ax.scatter(
            xy.loc[ids, "x_m"],
            xy.loc[ids, "y_m"],
            s=3 if name == "Parent" else 6,
            color=P4P["pipe_grey"] if name == "Parent" else P4P["navy"],
            zorder=2,
        )
        for kind, selected, marker, color, size in [
            ("tested leak site", roles["leak_candidate_parent_node_ids"], "o", P4P["coral"], 35),
            ("sensor", roles["sensor_parent_node_ids"], "s", P4P["azure"], 22),
            ("source", ["PN0000"], "^", P4P["mahina"], 48),
        ]:
            ax.scatter(
                xy.loc[selected, "x_m"],
                xy.loc[selected, "y_m"],
                marker=marker,
                s=size,
                color=color,
                edgecolors=P4P["navy"],
                linewidths=0.6,
                zorder=3 if kind == "tested leak site" else 4,
            )
        ax.set_title(f"{name}\n{subtitle}", color=P4P["navy"])
        ax.set_aspect("equal")
        ax.set_xlim(-0.2, xy.x_m.max() + 0.2)
        ax.set_ylim(-0.2, xy.y_m.max() + 0.2)
        ax.set_xticks([])
        ax.set_yticks([])
        ax.spines[:].set_visible(False)
        ax.plot([0.1, 0.6], [0, 0], color=P4P["navy"], linewidth=2)
        ax.text(0.35, -0.12, "500 m", ha="center", va="top", fontsize=max(7.5, plt.rcParams["font.size"] - 2))
        for identity in ids:
            rows.append({"panel": name, "kind": "node", "id": identity, "x0_km": xy.loc[identity, "x_m"], "y0_km": xy.loc[identity, "y_m"]})
    ax = fig.add_subplot(grid[1, :])
    runtime = e["runtime"].query("task == 'selected_40_solve_suite'").set_index("arm")
    order = ["parent", "exact_reduced", "map_reduced"]
    pos = np.arange(3)
    ax.barh(pos, runtime.loc[order, "median_s"], color=[P4P["navy"], P4P["azure"], P4P["mahina"]], edgecolor=P4P["navy"], linewidth=0.7)
    ax.set_yticks(pos, ["Parent", "Exact", "Map"])
    ax.invert_yaxis()
    ax.set_xlim(0, runtime.median_s.max() * 1.31)
    ax.set_xlabel("Time for the same 40 hydraulic solves (s)")
    ax.set_title("Exact and Map are separate reductions of Parent", loc="left", color=P4P["navy"])
    clean(ax, grid=False)
    for i, arm in enumerate(order):
        row = runtime.loc[arm]
        label = f"{row.median_s:.2f} s"
        if arm == "exact_reduced":
            label += f"   {row.parent_over_arm_speedup:.1f}× faster"
        ax.text(row.median_s + 0.5, i, label, va="center", fontsize=plt.rcParams["font.size"] - 1, color=P4P["navy"])
        rows.append({"panel": "runtime", "kind": "median", "id": arm, "time_s": row.median_s, "repetitions": int(row.n)})
    handles = [
        Line2D([], [], marker=m, linestyle="", markerfacecolor=c, markeredgecolor=P4P["navy"], label=label)
        for m, c, label in [
            ("s", P4P["azure"], "12 sensors"),
            ("o", P4P["coral"], "9 tested leak sites"),
            ("^", P4P["mahina"], "Supply point"),
        ]
    ]
    fig.legend(handles=handles, loc="outside upper center", ncol=3, frameon=False)
    head = e["closeout"][e["closeout"].metric.str.startswith("hydraulics:")].iloc[0]
    speed = runtime.loc["exact_reduced", "parent_over_arm_speedup"]
    return result(
        fig,
        rows,
        "Two network reductions with different fidelity",
        f"Parent (770 nodes, 869 pipes), Exact (179 nodes, 259 equivalent links), and the separate approximate Map arm "
        f"(45 nodes, 61 links) at common spatial scale. Exact is drawn using its contributing Parent pipe segments; "
        f"other edges are schematic endpoint connections, not surveyed pipe alignments. Exact and Map both descend from Parent. "
        f"Exact removes {100 * (1 - 179 / 770):.1f}% of nodes. Across 336 controlled states the retained maximum head discrepancy "
        f"is {head.exact_value:.3e} m, with no measured primary localisation cost in the retained closeout. "
        f"Bars are median times for a matched 40-solve forward workload over three repetitions; Exact is {speed:.2f}× faster. "
        "This is a forward workload, separate from inverse-estimator trials and the later full linear pipeline. "
        "Map is faster but not hydraulically equivalent. "
        "GIS context and synthetic experimental roles do not establish field calibration.",
        ["parent_nodes", "parent_pipes", "exact_nodes", "exact_pipes", "map_nodes", "map_pipes", "roles", "runtime", "closeout"],
        {"hydraulic_validation": "336 controlled states", "runtime": "40 solves per suite; 3 repetitions per arm"},
        "Runtime medians; no sampling confidence interval",
    )


def candidate_pool(e: Evidence, profile="poster", poster_width_mm=240):
    fig = canvas(profile, 0.58, poster_width_mm)
    ax = fig.add_subplot()
    rows = []
    claims = e["density_claim"]["per_estimator"]
    for i, (method, (label, color, marker, line)) in enumerate(METHODS.items()):
        claim = claims[method]
        y = 1 - i
        values = [100 * claim["macro_top1_p9"], 100 * claim["macro_top1_p178"]]
        ax.plot(values, [y, y], linestyle=line, color=color, linewidth=2)
        ax.scatter(values[0], y, s=65, marker=marker, facecolors="white", edgecolors=color, linewidths=1.5, zorder=3)
        ax.scatter(values[1], y, s=65, marker=marker, facecolors=color, edgecolors=color, zorder=3)
        for pool, x in zip([9, 178], values, strict=True):
            ax.annotate(
                f"{x:.1f}%\n{pool} candidates",
                (x, y),
                xytext=(0, 14),
                textcoords="offset points",
                ha="center",
                va="bottom",
                color=P4P["navy"],
                fontsize=plt.rcParams["font.size"] - 1,
            )
            rows.append({"estimator": method, "pool": pool, "exact_recovery_pct": x, "trials": claim["trials_per_pool"]})
        ax.text(
            42,
            y - 0.29,
            f"Change: {100 * claim['point_estimate']:+.1f} percentage points\n"
            f"95% CI [{100 * claim['ci_low']:+.1f}, {100 * claim['ci_high']:+.1f}]",
            ha="center",
            va="top",
            color=P4P["grey_navy"],
            fontsize=max(7.5, plt.rcParams["font.size"] - 2),
        )
        rows.append(
            {
                "estimator": method,
                "pool": "178 minus 9",
                "contrast_pp": 100 * claim["point_estimate"],
                "ci_low_pp": 100 * claim["ci_low"],
                "ci_high_pp": 100 * claim["ci_high"],
            }
        )
    ax.set_yticks([1, 0], ["Linear\nsignature", "Nonlinear\nhydraulic"])
    ax.set_ylim(-0.62, 1.73)
    ax.set_xlim(0, 100)
    ax.set_xticks([0, 25, 50, 75, 100])
    ax.xaxis.set_major_formatter(PercentFormatter(100, decimals=0))
    ax.set_xlabel("Exact-location recovery")
    clean(ax, grid=False)
    return result(
        fig,
        rows,
        "Expanding the candidate search lowers exact recovery",
        "Predeclared H1 comparison: inherited 9-site pool versus all 178 non-source nodes of Exact. "
        "Each pool always includes the true leak. "
        "Both estimators use 1,296 headline trials per pool: 9 selected truth sites × 3 selected demand states × 3 leak sizes "
        "(5/10/20% of demand) × 16 noise/repeat conditions. Endpoints use the retained seeded tie-breaking rule; displayed intervals are "
        "95% hierarchical paired-bootstrap intervals on the P=178 minus P=9 contrast (2,000 resamples; state → case → noise/replicate). "
        "These intervals are not endpoint uncertainty bars or tie bounds. "
        "Full candidate search at selected truth sites is not network-wide accuracy.",
        ["density_claim", "density_trials"],
        {"attempted_per_pool_and_estimator": 1296, "truth_sites": 9, "states": 3, "pool_design": "truth included in both pools"},
        "Retained 95% hierarchical paired-bootstrap contrast intervals",
        "predeclared primary comparison",
    )


def solver_effect(e: Evidence, profile="poster", poster_width_mm=240):
    fig = canvas(profile, 0.6, poster_width_mm)
    axes = fig.subplots(1, 2)
    df = e["solver_contrasts"].query("estimand == 'solver_main_effect'")
    rows = []
    for ax, metric, factor, title, xlabel in zip(
        axes,
        ["within_2_hop", "p90_graph_distance"],
        [100, 1],
        ["(a) Within two pipe hops", "(b) Adverse-tail error"],
        ["Increase in success\n(percentage points)", "Change in 90th-percentile\nerror (pipe hops)"],
        strict=True,
    ):
        for i, dataset in enumerate(["n45_sensors12", "n60_sensors12"]):
            row = df[(df.dataset == dataset) & (df.metric == metric)].iloc[0]
            x, lo, hi = factor * row.estimate, factor * row.ci_low, factor * row.ci_high
            y = 1 - i
            ax.errorbar(
                x,
                y,
                xerr=np.array([[x - lo], [hi - x]]),
                fmt="o" if i == 0 else "s",
                color=P4P["navy"] if i == 0 else P4P["blue"],
                capsize=4,
                markersize=7,
            )
            ax.annotate(f"{x:+.1f}", (x, y), xytext=(0, 14), textcoords="offset points", ha="center", color=P4P["navy"])
            rows.append(
                {
                    "dataset": dataset,
                    "metric": metric,
                    "display_value": x,
                    "ci_low": lo,
                    "ci_high": hi,
                    "n_usable_states": int(row.n_states),
                    "n_attempted_states": 12,
                }
            )
        ax.set_yticks([1, 0], ["45 nodes", "60 nodes"])
        ax.set_ylim(-0.5, 1.6)
        ax.axvline(0, color=P4P["grey_navy"], linestyle=":", linewidth=1)
        ax.set_title(title, loc="left", color=P4P["navy"])
        ax.set_xlabel(xlabel)
        ax.set_xlim((-2, 35) if metric == "within_2_hop" else (-9, 1))
        clean(ax, grid=False)
    return result(
        fig,
        rows,
        "Changing the solver improves both tested networks",
        "Amplitude-adjusted nearest-signature minus NNLS/BVLS on fresh 45- and 60-node networks, each with 12 sensors. "
        "(a) Change in within-two-hop success; (b) change in 90th-percentile graph-distance error. Positive values in (a) and negative "
        "values in (b) favour nearest-signature. Each main effect is the equal-weighted mean of paired contrasts across three primary "
        "placements; diagnostic D-optimal rows are excluded. Intervals are the retained 95% whole-state clustered bootstrap intervals "
        "(2,000 resamples). Each dataset retained 10 of 12 attempted locked-test states; failed states were recorded without replacement. "
        "Arm summaries contain 8,620 trials per arm for n45 and 10,740 for n60, including recorded abstentions. These are two controlled "
        "network studies, not universal solver superiority. Practical-effect verdicts remain subject to supervisor threshold ratification; "
        "the numerical estimates and intervals are independent of that ratification.",
        [
            "solver_contrasts",
            "solver_protocol",
            "solver_ratification",
            "solver_n45_states",
            "solver_n60_states",
            "solver_n45_summary",
            "solver_n60_summary",
        ],
        {
            "n45": {"attempted_locked_states": 12, "usable": 10, "failed": 2, "trials_per_arm": 8620},
            "n60": {"attempted_locked_states": 12, "usable": 10, "failed": 2, "trials_per_arm": 10740},
        },
        "Retained 95% whole-state clustered paired-bootstrap intervals",
        "frozen pilot estimates; verdict thresholds not yet ratified",
    )


def shortlist(e: Evidence, profile="poster", poster_width_mm=240):
    fig = canvas(profile, 0.59, poster_width_mm)
    ax = fig.add_subplot()
    curve = e["coverage"].query("partition == 'locked_test' and method == 'nearest_signature'").sort_values("k")
    # This retained study's pipe-length measure counts every edge incident to the shortlist, once.
    x, y = curve.mean_survey_length_m / 1000, curve.coverage * 100
    ax.plot(x, y, color=P4P["navy"], linewidth=1.7)
    highlight = curve[curve.k.isin([1, 5, 10])]
    for _, row in highlight.iterrows():
        px, py = row.mean_survey_length_m / 1000, row.coverage * 100
        ax.scatter(px, py, color=P4P["blue"], marker={1: "o", 5: "s", 10: "D"}[int(row.k)], s=45, zorder=3)
        label_position = {1: (1.0, 38), 5: (5.5, 54), 10: (9.0, 79)}[int(row.k)]
        ax.annotate(
            f"{int(row.k)} location{'s' if row.k > 1 else ''}\n{py:.1f}% · {px:.2f} km",
            (px, py),
            xytext=label_position,
            textcoords="data",
            va="bottom",
            color=P4P["navy"],
            fontsize=plt.rcParams["font.size"] - 1,
            arrowprops={"arrowstyle": "-", "color": P4P["grey_navy"], "linewidth": 0.65},
        )
    ax.set_xlim(0, max(x) * 1.05)
    ax.set_xlabel("Mean pipe length incident to the shortlist (km)")
    percent_axis(ax, "True leak included in shortlist")
    # Draw the reported operating range prominently without selecting a new optimum.
    require(len(highlight) == 3, "Missing declared shortlist sizes")
    rows = curve[["k", "coverage", "mean_survey_length_m", "mean_set_size"]].copy()
    summary = e["coverage_summary"].query("method == 'nearest_signature'").iloc[0]
    states = e["coverage_states"].query("partition == 'locked_test'")
    return result(
        fig,
        rows,
        "Larger shortlists improve coverage at higher search extent",
        f"Nearest-signature inversion on the historical 45-node network with 44 candidate locations and 12 sensors, locked-test "
        f"partition only ({int(summary.n_trials):,} retained trials across {int(states.usable.sum())} usable locked-test states). "
        "The retained curve spans shortlist sizes 1–44; markers identify k=1 and the formally retained headline sizes k=5 and k=10. "
        "k=4 is not proposed as an operating recommendation. The horizontal measure is the total length of pipes incident to at least "
        "one shortlisted node, averaged over trials: it is a search-extent proxy, not measured crew travel, cost, a connected region, or "
        "a guaranteed field survey. No confidence interval is supplied for this retained curve, so none is invented. "
        f"The source study records {e['coverage_config']['n_hydraulic_scenario_failures']} hydraulic scenario failures across all "
        "partitions; these are retained in the source ledger and are not silently relabelled as scored trials. This is a separate study "
        "from the 178-candidate result; its rates must not be combined with that study's rates.",
        ["coverage", "coverage_summary", "coverage_states", "coverage_config"],
        {
            "retained_locked_test_trials": int(summary.n_trials),
            "usable_locked_test_states": int(states.usable.sum()),
            "candidate_count": 44,
            "study_hydraulic_scenario_failures_all_partitions": e["coverage_config"]["n_hydraulic_scenario_failures"],
        },
        "Retained descriptive curve; no curve confidence interval available",
        "locked-test descriptive curve; retained headline sizes",
    )


def hydraulic_validation(e: Evidence, profile="poster", poster_width_mm=240):
    fig = canvas(profile, 0.55, poster_width_mm)
    axes = fig.subplots(1, 2)
    nodes, pipes = e["epanet_nodes"], e["epanet_pipes"]
    m = e["epanet_summary"]["canonical"]["metrics"]
    series = [
        (
            -nodes.local_transformed_head_m,
            -nodes.epanet_source_referenced_head_m,
            "Head drop from source (m)",
            "(a) Nodal head",
            f"Normalised mean error\n{100 * m['head_normalised_mae']:.3f}%",
            "node",
        ),
        (
            1000 * pipes.local_transformed_flow_m3s,
            1000 * pipes.epanet_flow_m3s,
            "Signed pipe flow (L/s)",
            "(b) Pipe flow",
            f"Normalised L1 error\n{100 * m['flow_normalised_l1_error']:.4f}%",
            "pipe",
        ),
    ]
    rows = []
    for ax, (x, y, unit, title, annotation, kind) in zip(axes, series, strict=True):
        low, high = min(x.min(), y.min()), max(x.max(), y.max())
        pad = (high - low) * 0.07
        ax.plot([low - pad, high + pad], [low - pad, high + pad], linestyle="--", color=P4P["grey_navy"], linewidth=0.8)
        ax.scatter(x, y, color=P4P["blue"], edgecolors="white", linewidths=0.4, s=18)
        ax.set(xlim=(low - pad, high + pad), ylim=(low - pad, high + pad))
        ax.set_aspect("equal")
        ax.set_title(title, loc="left", color=P4P["navy"])
        ax.set_xlabel(f"Local model\n{unit}")
        ax.set_ylabel(f"EPANET 2.2\n{unit}")
        ax.text(
            0.03,
            0.98,
            annotation,
            transform=ax.transAxes,
            va="top",
            color=P4P["navy"],
            fontsize=max(7.5, plt.rcParams["font.size"] - 2),
            bbox={"facecolor": "white", "edgecolor": "none", "alpha": 0.85},
        )
        clean(ax, grid=False)
        identities = nodes.node_id if kind == "node" else pipes.pipe_id
        rows.extend(
            {"kind": kind, "id": identity, "local_display_value": a, "epanet_display_value": b}
            for identity, a, b in zip(identities, x, y, strict=True)
        )
    sensitivity = e["sensitivity_summary"]["full_matrix"]["metrics"]["relative_frobenius_error"]
    return result(
        fig,
        rows,
        "Independent hydraulic comparison under matched assumptions",
        f"Canonical historical n45/12 baseline: 45 nodal heads and 61 signed pipe flows. Identity lines denote agreement. "
        f"Head is plotted as drop from the common source datum, not calibrated absolute pressure. Normalised mean head error is "
        f"{100 * m['head_normalised_mae']:.3f}%: mean absolute disagreement divided by maximum absolute EPANET source-referenced head. "
        f"Normalised flow L1 error is {100 * m['flow_normalised_l1_error']:.4f}%: summed absolute flow disagreement divided by summed "
        f"absolute EPANET flow. All {m['active_pipe_count']} active flow directions agree. The separate freshly constructed 12×44 "
        f"sensitivity comparison has {100 * sensitivity:.3f}% relative Frobenius difference, but its historical saved-cache reproduction "
        "gate failed; do not describe that entire gate as passed. This validates matched steady-state demand-driven, zero-elevation "
        "Hazen–Williams equations and implementation, not field calibration or operational performance.",
        ["epanet_nodes", "epanet_pipes", "epanet_summary", "sensitivity_summary"],
        {"nodes": 45, "pipes": 61, "active_directions_agree": 61},
        "Deterministic matched-model comparison",
        "matched-equation validation",
    )


def distance_distribution(e: Evidence, profile="poster", poster_width_mm=240):
    fig = canvas(profile, 0.57, poster_width_mm)
    ax = fig.add_subplot()
    headline = e["density_trials"][e["density_trials"].magnitude_fraction.round(6).isin([0.05, 0.1, 0.2])]
    rows = []
    for method, (label, color, marker, line) in METHODS.items():
        frame = headline[headline.estimator == method].copy()
        valid = frame.disposition.eq("ok") & np.isfinite(frame.graph_distance_m)
        errors = frame.loc[valid, "graph_distance_m"].to_numpy()
        thresholds = np.unique(np.r_[0.0, errors])
        cumulative = np.searchsorted(np.sort(errors), thresholds, side="right") / len(frame)
        ax.step(thresholds, cumulative * 100, where="post", color=color, linestyle=line, label=label, linewidth=1.7)
        rows.extend(
            {
                "estimator": method,
                "distance_m": x,
                "fraction_within_pct": 100 * y,
                "attempted": len(frame),
                "valid": int(valid.sum()),
                "failed": int((~valid).sum()),
            }
            for x, y in zip(thresholds, cumulative, strict=True)
        )
    ax.set_xlim(0, max(r["distance_m"] for r in rows) * 1.015)
    ax.set_xlabel("Distance from prediction to true leak along pipes (m)")
    percent_axis(ax, "Trials within this distance")
    ax.legend(frameon=False, loc="lower right")
    return result(
        fig,
        rows,
        "How far wrong are the point predictions?",
        "Empirical cumulative distance-error distributions for P=178, using 1,296 headline trials per estimator (9 selected truth sites, "
        "3 demand states, 5/10/20% leaks, all retained noise/repeat conditions). Distance is the stored length-weighted shortest path on "
        "the common Parent pipe network, not straight-line geographic separation or a count of reduced-network edges. The step at "
        "zero is exact-location recovery under the seeded tie rule. Failed or missing winners would remain in the denominator and "
        "beyond every finite threshold; none occurs in this retained subset. All tails are displayed. No confidence bands were "
        "recomputed: these are descriptive empirical distributions conditional on the selected sites and states.",
        ["density_trials", "density_claim"],
        {"attempted_per_estimator": 1296, "valid_per_estimator": 1296, "failed": 0, "truth_sites": 9, "states": 3},
        "No confidence band displayed; empirical distribution",
        "post-hoc descriptive, retained trial rows",
    )


FIGURES = {
    "fig01_methodology": pipeline,
    "fig02_network_reduction": network_reduction,
    "fig03_candidate_pool": candidate_pool,
    "fig04_solver_effect": solver_effect,
    "fig05_shortlist_tradeoff": shortlist,
    "fig06_hydraulic_validation": hydraulic_validation,
    "fig07_distance_error": distance_distribution,
}

ALT_TEXT = {
    "fig01_methodology": "Workflow diagram: GIS-informed hydraulics generate candidate signatures; synthetic sensor head changes and "
    "signatures enter inverse comparison to produce a ranked shortlist. The matrix model is a local approximation.",
    "fig02_network_reduction": "Three network maps at a common scale, with sensors and selected leak sites. "
    "Parent has 770 nodes, Exact 179, "
    "and the separate approximate Map 45. A matched forward benchmark shows Exact about 76 times faster than Parent.",
    "fig03_candidate_pool": "Paired recovery comparisons: expanding nine candidates to 178 lowers linear exact recovery from 54.2 to 28.8 "
    "percent and nonlinear recovery from 53.9 to 34.9 percent. Truth sites remain nine selected sites; intervals describe paired changes.",
    "fig04_solver_effect": "Paired-effect plots with 95 percent intervals. "
    "Nearest-signature improves within-two-hop success over NNLS/BVLS "
    "by about 20.9 percentage points on each tested network and lowers tail error. These are two controlled network studies.",
    "fig05_shortlist_tradeoff": "Coverage-versus-pipe-length curve on the historical 44-candidate study. Shortlists of one, five and ten "
    "locations cover 32.3, 75.2 and 89.0 percent of true leaks, with increasing search extent. "
    "Length is a proxy, not measured crew workload.",
    "fig06_hydraulic_validation": "Two parity plots compare source-referenced head drop and signed flow with EPANET 2.2. Values lie close "
    "to the identity lines under matched hydraulic assumptions; the comparison does not establish field calibration.",
    "fig07_distance_error": "Cumulative distance-error curves for linear and nonlinear methods with 178 candidates. Both show many misses "
    "near the truth and long tails up to about three kilometres, conditional on nine selected truth sites and three demand states.",
}


@dataclass
class FigurePackage:
    """Export one figure at a time; an existing foreign package cannot be overwritten."""

    path: Path
    evidence: Evidence
    poster_width_mm: float = 240
    records: list = field(default_factory=list)

    def __post_init__(self):
        self.path = self.path.resolve()
        allowed = (self.evidence.root / "results").resolve()
        require(self.path.is_relative_to(allowed), "Figure output must be a new package inside results/")
        marker = self.path / ".final_figure_package"
        if self.path.exists():
            require(
                marker.is_file() and marker.read_text() == "final_report_poster_v1\n", "Refusing to overwrite an existing result package"
            )
        else:
            self.path.mkdir(parents=True)
            marker.write_text("final_report_poster_v1\n")

    def export(self, stem: str, profile: str, rendered: dict):
        require(stem in FIGURES and profile in ("poster", "report"), "Unknown figure or surface")
        directory = self.path / profile
        directory.mkdir(exist_ok=True)
        fig = rendered["figure"]
        # Retain the declared physical canvas rather than tight-cropping exports.
        outputs = []
        for ext in ("pdf", "svg", "png"):
            path = directory / f"{stem}.{ext}"
            kwargs = {"dpi": 350} if ext == "png" else {}
            fig.savefig(path, **kwargs)
            outputs.append({"path": path.relative_to(self.path).as_posix(), "sha256": digest(path)})
        source = directory / f"{stem}.source.csv"
        rendered["rows"].to_csv(source, index=False)
        metadata = {k: v for k, v in rendered.items() if k not in ("figure", "rows", "source_keys")}
        metadata.update(
            {
                "figure_id": stem,
                "surface": profile,
                "width_mm": float(fig.get_figwidth() * 25.4),
                "height_mm": float(fig.get_figheight() * 25.4),
                "dpi_png": 350,
                "canvas": "fixed physical size; no tight crop",
                "sources": self.evidence.source_records(rendered["source_keys"]),
                "outputs": outputs,
                "plotted_source_csv": {"path": source.relative_to(self.path).as_posix(), "sha256": digest(source)},
                "alt_text": ALT_TEXT[stem],
                "long_description": rendered["caption"],
            }
        )
        caption = directory / f"{stem}.caption.json"
        caption.write_text(json.dumps(metadata, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        metadata["caption_path"] = caption.relative_to(self.path).as_posix()
        self.records = [r for r in self.records if (r["figure_id"], r["surface"]) != (stem, profile)] + [metadata]
        return directory / f"{stem}.png"

    def finalise(self, notebook: Path):
        self.evidence.verify_unchanged()
        expected = {(s, p) for s in FIGURES for p in ("poster", "report")}
        require({(r["figure_id"], r["surface"]) for r in self.records} == expected, "Incomplete figure exports")
        manifest = {
            "suite": "final_report_poster_20261007_v1",
            "claim_boundary": "Controlled synthetic studies; study-specific denominators and metrics",
            "no_hydraulic_or_inverse_runs": True,
            "retained_inputs_unchanged": True,
            "validation": self.evidence.checks,
            "sources": self.evidence.source_records(list(SOURCES)),
            "environment": {
                "python": platform.python_version(),
                "executable": sys.executable,
                "platform": platform.platform(),
                "numpy": np.__version__,
                "pandas": pd.__version__,
                "matplotlib": matplotlib.__version__,
            },
            "generator": {"path": Path(__file__).relative_to(self.evidence.root).as_posix(), "sha256": digest(Path(__file__))},
            "notebook": {"path": notebook.relative_to(self.evidence.root).as_posix(), "code_sha256": notebook_code_digest(notebook)},
            "figure_records": self.records,
        }
        (self.path / "manifest.json").write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        for profile in ("poster", "report"):
            surface_manifest = {key: value for key, value in manifest.items() if key != "figure_records"}
            surface_manifest["surface"] = profile
            surface_manifest["figure_records"] = [r for r in self.records if r["surface"] == profile]
            (self.path / profile / "manifest.json").write_text(
                json.dumps(surface_manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
            )
        pd.DataFrame(
            [{k: r[k] for k in ("figure_id", "surface", "title", "width_mm", "height_mm", "caption_path")} for r in self.records]
        ).to_csv(self.path / "figure_index.csv", index=False)
        captions = "\n\n".join(f"### {r['figure_id']}\n\n{r['title']}\n\n{r['caption']}" for r in self.records if r["surface"] == "report")
        (self.path / "CAPTIONS.md").write_text("# Figure captions\n\n" + captions + "\n", encoding="utf-8")
        return manifest

    def review_pdf(self):
        """Collect all seven poster figures in a convenient multi-page review PDF."""
        path = self.path / "figure_review.pdf"
        with PdfPages(path) as pages:
            for stem, renderer in FIGURES.items():
                rendered = renderer(self.evidence, "poster", self.poster_width_mm)
                rendered["figure"].suptitle(rendered["title"], fontsize=14, color=P4P["navy"])
                pages.savefig(rendered["figure"])
                plt.close(rendered["figure"])
        return path


def notebook_code_digest(path: Path) -> str:
    """Stable across execution: hash cell sources, excluding saved outputs."""
    notebook = json.loads(path.read_text(encoding="utf-8"))
    sources = [(c["cell_type"], "".join(c["source"])) for c in notebook["cells"]]
    return hashlib.sha256(json.dumps(sources, ensure_ascii=False).encode("utf-8")).hexdigest()


# The original FIGURES registry and FigurePackage.finalise contract above remain
# the v1 defaults. The notebook must explicitly select this retained-data v2 API.
POSTER_WIDTH_MM = 240
REPORT_WIDTH_MM = 144
RS = "results/additional_report_figures/report_support_20260928"
RELOCATED_REPORT_PACKAGES = ("results/report_support_20260928/", "results/final_report_figures_")
WU = "results/candidate_density/candidate_density_wrapup_20260926_v2"
SNR = "results/candidate_density/snr_detectability_20260926_v2"
STYLE = {
    "linear_nearest_signature": {
        "label": "nearest-signature (linear)",
        "color": P4P["navy"],
        "marker": "P",
        "linestyle": "-",
    },
    "nonlinear_one_sparse": {
        "label": "nonlinear one-sparse",
        "color": P4P["blue"],
        "marker": "X",
        "linestyle": "--",
    },
}
HIERARCHICAL_CI = (
    "Retained 95% hierarchical percentile bootstrap CI; B = 2,000, seed = 20260802; "
    "state → case → (σ, repeat); conditional on the retained sites and states"
)
REFERENCE_300 = "BattLeDIM true-positive radius (Vrachimis et al., 2022), reference only"
REFERENCE_500 = "study-defined Parent pipe-path reporting tolerance"
V2_SOURCES = {
    **{
        k: SOURCES[k]
        for k in [
            "parent_nodes",
            "parent_pipes",
            "exact_nodes",
            "exact_pipes",
            "map_nodes",
            "map_pipes",
            "roles",
            "runtime",
            "density_claim",
            "density_trials",
        ]
    },
    "operations": f"{NETWORK}/exact_reduced/exact_reduction_operations.json",
    "edge_provenance": f"{NETWORK}/exact_reduced/exact_reduced_edge_provenance.json",
    "e5_gate": "results/representation/e5_20260915/e5_forward_map_gate.json",
    "e5_cost": "results/representation/e5_rungs_clean_20260921/figures/tables/nonlinear_tractability.csv",
    "e5_linear": "results/representation/e5_rerun_noisebank_20260916/1F_linear/1F_linear_summary.json",
    "e5_prefix": "results/representation/e5_20260915/figures/tables/head_error_curve.csv",
    "paired_representation": "results/representation/execution_20260912/metrics/paired_accuracy_contrasts.csv",
    "representation_metrics": "results/representation/execution_20260912/metrics/metrics_by_noise.csv",
    "pool_curves": f"{WU}/curves.csv",
    "pool_chains": f"{CD}/06_tables/point_top1_per_chain.csv",
    "pool_slices": f"{CD}/05_rung_slices/slices_long.csv.gz",
    "shortlist_curves": f"{WU}/shortlist_curve.csv",
    "distance_ecdf": f"{WU}/distance_ecdf.csv",
    "distance_thresholds": f"{WU}/distance_thresholds.csv",
    "candidate_columns": f"{CD}/01_sensitivity_pool178/candidate_columns.csv",
    "snr_trials": f"{SNR}/05_analysis/trial_rows.csv",
    "snr_accuracy": f"{SNR}/05_analysis/accuracy_by_snr.csv",
    "snr_cells": f"{SNR}/05_analysis/accuracy_by_cell.csv",
    "snr_support": f"{RS}/tables/snr_support.csv",
    "sensor_attractor": f"{RS}/tables/sensor_attractor.csv",
    "magnitude_quantiles": f"{RS}/tables/magnitude_tables.csv",
    "sensor_mechanism": f"{RS}/tables/sensor_count_mechanism.csv",
    "sensor_subsets": "results/candidate_density/sensor_count_20260926/subsets.csv",
    "sensor_summary": "results/candidate_density/sensor_count_20260926/summary.csv",
    "solver_n60_network": "data/current/titahi_bay_gloaming_hill_n60_sensors12/network.json",
    "solver_n45_config": f"{PILOT}/n45_sensors12/config.json",
    "solver_n60_config": f"{PILOT}/n60_sensors12/config.json",
    "followup_trials": "results/candidate_density/candidate_density_followup_20260923/03_inference/trial_rows.csv",
    "guide": "docs/FIGURE_GUIDE.md",
    "results_index": "results/README.md",
}
for _slot in (
    "fig01_network_and_reduction",
    "fig02_exactness_and_cost",
    "fig04_accuracy_by_truth_group",
    "fig05_candidate_density",
    "fig06_coverage_burden",
    "fig07_magnitude_error",
    "fig08_snr_accuracy",
    "fig09_sensor_count",
):
    V2_SOURCES[_slot] = f"{RS}/figures/paper/source/{_slot}.csv"


@dataclass
class EvidenceV2(Evidence):
    paths: dict = field(default_factory=dict)
    derived: dict = field(default_factory=dict)
    claims: pd.DataFrame = field(default_factory=pd.DataFrame)
    claim_reconciliation: dict = field(default_factory=dict)
    style_sheet: str = ""

    def source_records(self, keys):
        return [{"path": self.paths[k], "sha256": self.hashes[k]} for k in dict.fromkeys(keys)]

    def verify_unchanged(self):
        changed = [p for k, p in self.paths.items() if digest(self.root / p) != self.hashes[k]]
        require(not changed, f"Retained inputs changed during rendering: {changed}")


def locate_report_kit(root=ROOT, folder=None):
    """An explicit folder wins; absent documents remain pending, never substitutes."""
    locations = ([Path(folder)] if folder else []) + [root / "report_kit", root, Path.home() / "Downloads"]
    return {
        name: next((p / name for p in locations if (p / name).is_file()), None)
        for name in ("report_kit_claim_table.csv", "report_kit_style_sheet.md")
    }


def source_allowed(path):
    text = str(path).replace("\\", "/").lower()
    prohibited = ["/archive/", "previous_generated", "phase4_readout", "pfig06", "f_snr_collapse", "e5_rungs_clean_20260921/figures/efig03"]
    prohibited += [f"e5_20260915/figures/efig{x:02d}" for x in (3, 4)]
    require(not any(x in text for x in prohibited), f"Banned figure source: {path}")


def load_evidence_v2(root=ROOT, report_kit_folder=None):
    """Read retained files only. Large pool slices are streamed once for means."""
    paths = dict(V2_SOURCES)
    found = locate_report_kit(root, report_kit_folder)
    for filename, path in found.items():
        if path:
            paths["claim_table" if filename.endswith("csv") else "style_sheet"] = str(path.resolve())
    values, hashes = {}, {}
    for key, rel in paths.items():
        source_allowed(rel)
        p = root / rel
        require(p.is_file(), f"Missing retained source: {p}")
        hashes[key] = digest(p)
        if key == "pool_slices":
            continue
        if p.suffix == ".csv":
            values[key] = pd.read_csv(p, float_precision="round_trip")
        elif p.suffix == ".json":
            values[key] = json.loads(p.read_text(encoding="utf-8"))
        else:
            values[key] = p.read_text(encoding="utf-8-sig")
    e = EvidenceV2(root, values, hashes, {}, paths)
    e.claims = values.get("claim_table", pd.DataFrame())
    e.style_sheet = values.get("style_sheet", "")
    for key, count in [("parent_nodes", 770), ("exact_nodes", 179), ("map_nodes", 45)]:
        require(len(e[key]) == count, f"Unexpected network inventory: {key}")
    headline = e["density_trials"].query("magnitude_fraction in [0.05, 0.1, 0.2]")
    require(set(headline.truth_arm) == {"exact_reduced"} and set(headline.inversion_arm) == {"exact_reduced"}, "Density lineage drift")
    require(not headline.duplicated(["estimator", "case_id", "sigma_mm", "replicate"]).any(), "Duplicated density trial keys")
    for method, claim in e["density_claim"]["per_estimator"].items():
        d = headline[headline.estimator.eq(method)]
        require(len(d) == claim["trials_per_pool"], "Density denominator drift")
        np.testing.assert_allclose(d.exact_location_correct.mean(), claim["macro_top1_p178"], atol=1e-12)
    e.checks["density_lineage_denominators_and_seeded_endpoints"] = "passed"
    protected = set(e["roles"]["sensor_parent_node_ids"] + e["roles"]["leak_candidate_parent_node_ids"] + ["PN0000"])
    require(
        not any(op.get("removed_parent_node_id") in protected for op in e["operations"]),
        "A protected role is removed in the retained operation ledger",
    )
    require(protected <= set(e["exact_nodes"].parent_node_id), "Protected roles are missing from the exact representation")
    e.checks["protected_roles_survive_operation_ledger"] = "passed"
    rung_table = e["fig02_exactness_and_cost"]
    for rung in e["e5_gate"]["per_rung"]:
        q = rung_table.query("series_id == 'a:sensor_dh' and node_count == @rung['target']")
        np.testing.assert_allclose(q.value_m, [rung["max_abs_diff_m"]], rtol=1e-12, atol=0)
    for rung in e["e5_linear"]["rungs"]:
        q = rung_table[rung_table.series_id.eq("b:linear_sequential_sweep") & rung_table.node_count.eq(rung["target"])]
        np.testing.assert_allclose(q.seconds, [rung["timing_seconds"]["total"]], rtol=1e-12)
    nonlinear = rung_table.query("series_id == 'b:nonlinear_per_trial'").set_index("node_count").seconds
    raw = e["e5_cost"].set_index("n_nodes").mean_estimator_seconds
    np.testing.assert_allclose(nonlinear.sort_index(), raw.sort_index(), rtol=1e-12)
    e.checks["F2_paper_values_vs_raw_gate_and_workload_tables"] = "passed"
    for method in STYLE:
        raw = e["snr_trials"][e["snr_trials"].estimator.eq(method)]
        require(len(raw) == 4752, "SNR attempted denominator drift")
        for bin_id, q in raw[~raw.noiseless].groupby("snr_bin"):
            for metric in ["top1", "within500"]:
                retained = e["snr_accuracy"][
                    e["snr_accuracy"].estimator.eq(method) & e["snr_accuracy"].snr_bin.eq(bin_id) & e["snr_accuracy"].metric.eq(metric)
                ].iloc[0]
                require(len(q) == retained.n_trials, "SNR bin denominator mismatch")
                np.testing.assert_allclose(
                    [q[metric].mean(), q[metric + "_low"].mean(), q[metric + "_high"].mean()],
                    [retained.value, retained.low, retained.high],
                    atol=1e-12,
                )
    e.checks["F8_seeded_and_tie_values_vs_retained_trials"] = "passed"
    sensor_truths = set(e["roles"]["sensor_parent_node_ids"])
    for r in e["fig04_accuracy_by_truth_group"].itertuples():
        if r.group == "new_retained":
            raw = e["followup_trials"].query("stratum == 'R' and magnitude_fraction in [0.05,0.1,0.2]")
        else:
            raw = headline
            on = raw.true_parent_node_id.isin(sensor_truths)
            raw = raw[on if r.group == "original_sensor_node" else ~on]
        raw = raw[raw.estimator.eq(r.estimator) & raw.sigma_mm.eq(r.sigma_mm)]
        metric = raw.predicted_parent_node_id.eq(raw.true_parent_node_id) if r.metric == "top1_seeded" else raw.graph_distance_m.le(500)
        require(len(raw) == r.n_trials, "F4 truth-group denominator mismatch")
        np.testing.assert_allclose(metric.mean(), r.plot_y, atol=1e-12)
    e.checks["F4_seeded_values_and_group_denominators_vs_original_and_followup_trials"] = "passed"
    # Follow the paper CSV's metadata down to its retained numerical authorities.
    for key in [k for k in V2_SOURCES if k.startswith("fig")]:
        caption = root / RS / "figures/paper" / f"{key}.caption.json"
        c = json.loads(caption.read_text(encoding="utf-8"))
        require(hashes[key] == c["plotted_values"]["sha256"], f"Paper plotted-values hash mismatch: {key}")
        e.paths[f"authority_{key}"] = caption.relative_to(root).as_posix()
        e.hashes[f"authority_{key}"] = digest(caption)
        for item in c["sources"]:
            p = root / item["path"]
            if not p.exists() and item["path"].startswith("results/candidate_density_"):
                p = root / item["path"].replace("results/", "results/candidate_density/", 1)
            if not p.exists() and item["path"].startswith(RELOCATED_REPORT_PACKAGES):
                # Relocated on 2026-10-20; retained captions keep the original paths.
                p = root / item["path"].replace("results/", "results/additional_report_figures/", 1)
            require(p.is_file(), f"Unresolved paper source: {item['path']}")
            source_allowed(p)
            require(digest(p) == item["sha256"], f"Retained source hash mismatch: {p}")
            source_key = "paper_input_" + hashlib.sha256(str(p).encode()).hexdigest()[:12]
            e.paths[source_key] = p.relative_to(root).as_posix()
            e.hashes[source_key] = item["sha256"]
    e.checks["paper_source_authority_hashes"] = "passed"
    e.checks["no_simulation_inference_training_or_bootstrap"] = "retained reads and deterministic aggregates only"
    return e


def v2_canvas(profile, ratio):
    """The guide specifies presentation sizes, not poster sizes; use 18/20 pt."""
    require(profile in ("report", "poster"), "Unknown v2 profile")
    font, tick = (20, 18) if profile == "poster" else (8.7, 8)
    plt.rcParams.update(
        {
            "font.family": "DejaVu Sans",
            "font.size": font,
            "axes.labelsize": font,
            "axes.titlesize": font,
            "xtick.labelsize": tick,
            "ytick.labelsize": tick,
            "legend.fontsize": font,
            "text.color": P4P["navy"],
            "axes.labelcolor": P4P["grey_navy"],
            "xtick.color": P4P["grey_navy"],
            "ytick.color": P4P["grey_navy"],
            "axes.edgecolor": P4P["grey_navy"],
            "figure.facecolor": P4P["white"],
            "savefig.facecolor": P4P["white"],
            "pdf.fonttype": 42,
            "ps.fonttype": 42,
            "svg.fonttype": "none",
            "axes.linewidth": 0.7,
            "hatch.linewidth": 0.6,
        }
    )
    width = (POSTER_WIDTH_MM if profile == "poster" else REPORT_WIDTH_MM) / 25.4
    return plt.figure(figsize=(width, width * ratio), layout="constrained")


def sequential_blue():
    from matplotlib.colors import LinearSegmentedColormap, to_rgb

    tint = 0.12 * np.array(to_rgb(P4P["blue"])) + 0.88
    return LinearSegmentedColormap.from_list("guide_blue_to_navy", [tint, P4P["blue"], P4P["navy"]])


def panel(axis, letter, label):
    label = label.replace("exact-reduced (179)", "exact-reduced\n(179)").replace("map-reduced (45)", "map-reduced\n(45)")
    label = label.replace("nearest-signature (linear)", "nearest-signature\n(linear)")
    axis.set_title(f"({letter}) {label}", loc="left", weight="bold", pad=9)


def method_line(axis, data, x, y, method, scale=100, ci=None, label=True):
    s = STYLE[method]
    axis.plot(
        data[x],
        data[y] * scale,
        color=s["color"],
        marker=s["marker"],
        linestyle=s["linestyle"],
        markersize=4.5,
        linewidth=1.4,
        label=s["label"] if label else None,
    )
    if ci:
        # Draw intervals by endpoints: percentile intervals need not enclose the point.
        axis.vlines(data[x], data[ci[0]] * scale, data[ci[1]] * scale, color=s["color"], linewidth=0.85)
        axis.scatter(np.r_[data[x], data[x]], np.r_[data[ci[0]], data[ci[1]]] * scale, marker="_", color=s["color"], s=22)


def tie_band(axis, data, x, lo, hi, method):
    s = STYLE[method]
    axis.fill_between(
        data[x],
        data[lo] * 100,
        data[hi] * 100,
        facecolor=s["color"],
        alpha=0.10,
        edgecolor=s["color"],
        linewidth=0.6,
        hatch="///" if method == "nonlinear_one_sparse" else None,
    )


def v2_percent(axis, label):
    percent_axis(axis, label)
    axis.set_ylim(-2, 103)


def condition(truth="Parent (770)", inversion="exact-reduced (179)", pool="178", sensors="12"):
    return f"{truth} → {inversion} | P = {pool} | sensors = {sensors}"


def scope(truth, inversion, pool, sensors, sites_states, magnitudes_noise, denominator):
    return dict(
        truth_network=truth,
        inversion_network=inversion,
        candidate_pool=pool,
        sensors=sensors,
        sites_states=sites_states,
        magnitudes_noise=magnitudes_noise,
        denominator=denominator,
    )


def v2_result(fig, rows, title, what, takeaway, keys, conditions, uncertainty, status, claims=(), notes="", tag=None, partial=()):
    details = "; ".join(f"{k.replace('_', ' ')}: {v}" for k, v in conditions.items())
    caption = (
        f"{what.rstrip('.')}. {takeaway.rstrip('.')}. {details}. Uncertainty: {uncertainty}. Evidence status: {status}. {notes}".strip()
    )
    return {
        "figure": fig,
        "rows": pd.DataFrame(rows),
        "title": title,
        "caption": caption,
        "source_keys": list(keys),
        "scope": conditions,
        "uncertainty": uncertainty,
        "evidence_status": status,
        "claim_ids": list(claims),
        "condition_tag": tag
        or condition(conditions["truth_network"], conditions["inversion_network"], conditions["candidate_pool"], conditions["sensors"]),
        "status": "partial" if partial else "built",
        "pending_items": list(partial),
    }


def network_panel(axis, e, representation, annotate=True, accuracy=None):
    """Reduced geometry follows retained Parent edge paths, at one shared extent."""
    from matplotlib.colors import Normalize

    xy = e["parent_nodes"].set_index("parent_node_id")[["x_m", "y_m"]] / 1000
    p = e["parent_pipes"].set_index("parent_pipe_id")
    if representation == "parent":
        ids, edges = e["parent_nodes"].parent_node_id, p
    elif representation == "exact":
        ids = e["exact_nodes"].parent_node_id
        selected = set("|".join(e["exact_pipes"].contributing_parent_pipe_ids).split("|"))
        edges = p.loc[sorted(selected)]
    else:
        ids, edges = e["map_nodes"].parent_node_id, e["map_pipes"]
    seg = [xy.loc[[r.from_parent_node_id, r.to_parent_node_id]].to_numpy() for r in edges.itertuples()]
    axis.add_collection(LineCollection(seg, colors=P4P["pipe_grey"], linewidths=0.7, zorder=1))
    axis.scatter(xy.loc[ids].x_m, xy.loc[ids].y_m, s=3, facecolors=P4P["white"], edgecolors=P4P["grey_navy"], linewidths=0.4)
    roles = e["roles"]
    sensor_ids, truth_ids = roles["sensor_parent_node_ids"], roles["leak_candidate_parent_node_ids"]
    axis.scatter(
        xy.loc[sensor_ids].x_m,
        xy.loc[sensor_ids].y_m,
        marker="s",
        s=28,
        color=P4P["azure"],
        edgecolors=P4P["navy"],
        linewidths=0.7,
        zorder=4,
    )
    if accuracy is None:
        axis.scatter(
            xy.loc[truth_ids].x_m,
            xy.loc[truth_ids].y_m,
            marker="o",
            s=45,
            color=P4P["coral"],
            edgecolors=P4P["white"],
            linewidths=3,
            zorder=5,
        )
        axis.scatter(
            xy.loc[truth_ids].x_m,
            xy.loc[truth_ids].y_m,
            marker="o",
            s=45,
            color=P4P["coral"],
            edgecolors=P4P["navy"],
            linewidths=0.7,
            zorder=6,
        )
    else:
        values = accuracy.set_index("true_parent_node_id").loc[truth_ids, "top1"]
        axis.scatter(xy.loc[truth_ids].x_m, xy.loc[truth_ids].y_m, marker="o", s=150, color=P4P["white"], zorder=5)
        axis.scatter(
            xy.loc[truth_ids].x_m,
            xy.loc[truth_ids].y_m,
            marker="o",
            s=90,
            c=values,
            cmap=sequential_blue(),
            norm=Normalize(0, 1),
            edgecolors=P4P["grey_navy"],
            linewidths=0.8,
            zorder=6,
        )
        if annotate:
            midpoint = (xy.x_m.min() + xy.x_m.max()) / 2
            for left in (True, False):
                selected = [k for k in truth_ids if (xy.loc[k].x_m <= midpoint) == left]
                selected.sort(key=lambda k: xy.loc[k].y_m)
                labels_y = np.linspace(xy.y_m.min() + 0.08, xy.y_m.max() - 0.08, len(selected))
                for identity, y in zip(selected, labels_y, strict=True):
                    x = xy.x_m.min() - 0.22 if left else xy.x_m.max() + 0.22
                    axis.annotate(
                        f"{values.loc[identity]:.0%}",
                        xy.loc[identity],
                        xytext=(x, y),
                        ha="right" if left else "left",
                        va="center",
                        fontsize=plt.rcParams["font.size"],
                        zorder=7,
                        arrowprops=dict(arrowstyle="-", color=P4P["grey_navy"], linewidth=0.55),
                        bbox=dict(facecolor=P4P["white"], edgecolor="none", pad=0.5),
                    )
    axis.scatter(*xy.loc["PN0000"], marker="^", s=60, color=P4P["mahina"], edgecolors=P4P["navy"], zorder=7)
    axis.set_aspect("equal")
    axis.set_xlim(xy.x_m.min() - (0.65 if accuracy is not None else 0.15), xy.x_m.max() + (0.65 if accuracy is not None else 0.2))
    axis.set_ylim(xy.y_m.min() - 0.2, xy.y_m.max() + 0.15)
    axis.axis("off")
    axis.plot([0.1, 0.6], [-0.02, -0.02], color=P4P["grey_navy"], linewidth=2)
    axis.text(0.35, -0.08, "500 m", ha="center", va="top")
    rows = [
        {
            "kind": "edge",
            "representation": representation,
            "from": r.from_parent_node_id,
            "to": r.to_parent_node_id,
            "x0_km": a[0, 0],
            "y0_km": a[0, 1],
            "x1_km": a[1, 0],
            "y1_km": a[1, 1],
        }
        for r, a in zip(edges.itertuples(), seg, strict=True)
    ]
    rows += [
        {
            "kind": "node",
            "representation": representation,
            "parent_node_id": k,
            "x_km": xy.loc[k].x_m,
            "y_km": xy.loc[k].y_m,
            "is_sensor": k in sensor_ids,
            "is_truth": k in truth_ids,
            "is_source": k == "PN0000",
        }
        for k in ids
    ]
    return rows


def role_legend(fig):
    handles = [
        Line2D([], [], color="none", marker=m, markerfacecolor=P4P[c], markeredgecolor=P4P["navy"], label=label, markersize=6)
        for m, c, label in [("s", "azure", "pressure sensor"), ("o", "coral", "selected truth site"), ("^", "mahina", "supply")]
    ]
    fig.legend(handles=handles, loc="outside lower center", ncol=3, frameon=False)


def f1_v2(e, profile="report"):
    fig = v2_canvas(profile, 0.87)
    g = fig.add_gridspec(2, 3, height_ratios=[1.2, 1])
    rows = []
    for i, (name, label) in enumerate([("parent", "Parent (770)"), ("exact", "exact-reduced (179)"), ("map", "map-reduced (45)")]):
        ax = fig.add_subplot(g[0, i])
        panel(ax, chr(97 + i), label)
        rows += network_panel(ax, e, name)
    ax = fig.add_subplot(g[1, :])
    panel(ax, "d", "Exact-reduction ladder; approximate branch is separate")
    d = e["fig01_network_and_reduction"].query("series_id == 'c:nodes'")
    checkpoints = pd.DataFrame(e["e5_gate"]["per_rung"]).sort_values("k")
    ax.step(checkpoints.k, checkpoints.target, where="post", color=P4P["grey_navy"], linewidth=1.2)
    gate = e["e5_gate"]
    require(bool(gate), "Missing retained rung gate")
    counts = sorted(e["fig02_exactness_and_cost"].node_count.unique(), reverse=True)
    for count in counts:
        r = d.iloc[(d.node_count - count).abs().argmin()]
        ax.plot(r.operations_applied, count, marker="|", color=P4P["grey_navy"], markersize=8)
        ax.annotate(str(count), (r.operations_applied, count), xytext=(0, 5), textcoords="offset points", ha="center")
        rows.append({"kind": "rung", "node_count": int(count), "operations_applied": r.operations_applied})
    ax.set(xlabel="Exact operations applied", ylabel="Network nodes", ylim=(120, 880))
    clean(ax)
    ax.text(0.45, 0.8, "Protected throughout: 9 truth sites,\n12 sensors and the supply", transform=ax.transAxes, va="top")
    rows += d.to_dict("records")
    role_legend(fig)
    return v2_result(
        fig,
        rows,
        "Exact reduction preserves protected roles",
        "Three common-scale network maps and the retained exact-reduction staircase show the representations",
        "The approximate map branch is distinct from the exact-reduction ladder",
        [
            "parent_nodes",
            "parent_pipes",
            "exact_nodes",
            "exact_pipes",
            "map_nodes",
            "map_pipes",
            "roles",
            "operations",
            "edge_provenance",
            "fig01_network_and_reduction",
            "e5_gate",
        ],
        scope(
            "Parent (770)",
            "exact-reduced (179) / map-reduced (45)",
            "9 selected identities",
            "12-sensor reference layout",
            "9 truth sites; protected roles throughout 610 operations",
            "not a scoring experiment",
            "770 / 179 / 45 nodes; 869 / 259 / 61 links",
        ),
        "None; deterministic geometry and operation counts",
        "design",
        ["D-001", "D-002", "D-003", "D-004"],
    )


def f2_v2(e, profile="report"):
    fig = v2_canvas(profile, 0.71)
    axes = fig.subplots(1, 2)
    d = e["fig02_exactness_and_cost"]
    a = d[d.series_id.eq("a:sensor_dh")].sort_values("node_count")
    axes[0].plot(a.node_count, a.plot_y, "D-", color=P4P["grey_navy"], markersize=4)
    gate = float(a.gate_m.iloc[0])
    axes[0].axhline(gate, color=P4P["grey_navy"], linestyle=":", linewidth=0.8)
    axes[0].text(190, gate * 2, f"Identity gate: {gate:.0e} m")
    axes[0].annotate("exact zero\n(display floor)", (179, a.plot_y.iloc[0]), xytext=(9, 5), textcoords="offset points")
    axes[0].set(yscale="log", ylim=(1e-22, 1e-7), xlabel="Rung nodes", ylabel="Worst sensor head difference (m)")
    panel(axes[0], "a", "Forward-map identity")
    rows = a.to_dict("records")
    for method, series, workload in [
        ("nonlinear_one_sparse", "b:nonlinear_per_trial", "one-sparse, per trial"),
        ("linear_nearest_signature", "b:linear_sequential_sweep", "linear, full sweep"),
    ]:
        q = d[d.series_id.eq(series)].sort_values("node_count")
        method_line(axes[1], q, "node_count", "seconds", method, scale=1, label=False)
        ratio = q.seconds.iloc[-1] / q.seconds.iloc[0]
        axes[1].text(
            195,
            q.seconds.iloc[0] * (1.4 if method == "nonlinear_one_sparse" else 0.7),
            f"{workload}\n{ratio:.1f}×",
            color=STYLE[method]["color"],
        )
        rows += q.to_dict("records")
    axes[1].set(xscale="log", yscale="log", xlabel="Rung nodes", ylabel="Wall time (s)", ylim=(1, 4000))
    panel(axes[1], "b", "Separate timing workloads")
    for ax in axes:
        from matplotlib.ticker import NullFormatter

        ax.set_xticks([179, 370, 770], ["179", "370", "770"])
        ax.xaxis.set_minor_formatter(NullFormatter())
        clean(ax)
    runtime = e["runtime"].query("task == 'selected_40_solve_suite'")
    rows += runtime.to_dict("records")
    return v2_result(
        fig,
        rows,
        "Exact hydraulics with lower computation cost",
        "Sensor-head identity and two separately labelled runtime workloads are shown at six exact-reduction rungs",
        "All retained sensor differences lie below the identity gate while each named workload becomes faster",
        ["fig02_exactness_and_cost", "e5_gate", "e5_cost", "e5_linear", "e5_prefix", "runtime"],
        scope(
            "Parent (770) / exact rungs",
            "exact-reduced (179)",
            "9 selected Parent identities",
            "12-sensor reference layout",
            "9 truth sites; 3 demand states in the sensor gate",
            "gate: 5/10/20% leaks; no added noise; linear sweep also retains separate exploratory 1% trials",
            (
                "1,296 sensor values per rung; 9 completed, clean nonlinear trials per rung; 1 sequential linear "
                "sweep of 1,728 scores per rung"
            ),
        ),
        "None; deterministic maxima and workload-specific single-run timing summaries",
        "validation gate; post-hoc descriptive runtime",
        ["R-002", "R-003", "T-001", "T-002", "T-003"],
        (
            "Exact zero is placed at a labelled 1e-21 m display floor, not measured as positive error. T-003 is "
            "separate: median of 3 matched 40-forward-solve suites; Parent/exact and Parent/map ratios are "
        )
        + "/".join(f"{x:.2f}×" for x in runtime.set_index("arm").loc[["exact_reduced", "map_reduced"], "parent_over_arm_speedup"])
        + ".",
    )


def f4_v2(e, profile="report"):
    fig = v2_canvas(profile, 0.94)
    axes = fig.subplots(2, 3, sharex=True, sharey=True)
    d = e["fig04_accuracy_by_truth_group"].copy()
    group_labels = [
        ("original_sensor_node", "Original\nsensor-node truths"),
        ("original_non_sensor", "Original\nnon-sensor truths"),
        ("new_retained", "New retained\ntruths"),
    ]
    for i, metric in enumerate(["top1_seeded", "within500_seeded"]):
        for j, (group, label) in enumerate(group_labels):
            ax = axes[i, j]
            for method in STYLE:
                q = d[d.group.eq(group) & d.metric.eq(metric) & d.estimator.eq(method)].sort_values("sigma_mm")
                method_line(ax, q[q.sigma_mm.gt(0)], "sigma_mm", "plot_y", method, ci=("ci_low", "ci_high"))
                method_line(ax, q[q.sigma_mm.eq(0)], "sigma_mm", "plot_y", method, ci=("ci_low", "ci_high"), label=False)
                if metric == "top1_seeded":
                    tie_band(ax, q[q.sigma_mm.gt(0)], "sigma_mm", "top1_tie_low", "top1_tie_high", method)
            panel(ax, chr(97 + i * 3 + j), label if i == 0 else "Within 500 m")
            ax.set_xscale("symlog", linthresh=0.025)
            ax.set_xticks([0, 0.1, 1], ["0", "0.1", "1"])
            v2_percent(ax, "Top-1 accuracy (%)" if i == 0 and j == 0 else ("Within 500 m (%)" if j == 0 else ""))
            if i:
                ax.set_xlabel("σ (mm)")
            n = d[d.group.eq(group) & d.sigma_mm.eq(0.1)].n_trials.iloc[0]
            ax.text(0.96, 0.95, f"n = {int(n)} per σ", transform=ax.transAxes, ha="right", va="top")
    handles, labels = axes[0, 0].get_legend_handles_labels()
    fig.legend(handles, labels, loc="outside lower center", frameon=False, ncol=2)
    return v2_result(
        fig,
        d,
        "Truth-site choice changes reported accuracy",
        "Seeded accuracy and retained intervals are shown by synthetic noise level and truth-site group",
        "Original sensor-node truths have higher top-1 recovery than the original non-sensor and newly sampled groups",
        ["fig04_accuracy_by_truth_group", "density_trials", "followup_trials", "snr_trials"],
        scope(
            "original: exact-reduced (179); new: Parent (770)",
            "exact-reduced (179)",
            "full retained-node pool (P = 178)",
            "12-sensor reference layout",
            "original: 4 sensor-node and 5 non-sensor sites; new: 12 stratum-R sites; 3 states",
            "5/10/20% leaks; σ = 0, 0.05, 0.1, 0.2, 0.5, 1 mm",
            "original groups: n = 108 / 135 per noisy σ; new retained: n = 108 per σ; all attempted rows retained",
        ),
        HIERARCHICAL_CI + "; top-1 tie bounds are bands; within-500 m uses seeded CIs only",
        "post-hoc descriptive",
        ["P-019", "P-020", "P-026"],
        (
            "The tie interval is not retained for the within-500 m metric in this source table. PN0082 sits in "
            "stratum R. The repeats are not matched between the original and follow-up studies; noiseless "
            "denominators differ from noisy denominators."
        ),
    )


def pool_seeded(e):
    if "pool_seeded" in e.derived:
        return e.derived["pool_seeded"]["values"]
    cols = ["pool_size", "chain", "estimator", "magnitude_fraction", "correct", "covered_curve_k1", "graph_distance_m", "disposition"]
    parts = []
    rank_parts = []
    for d in pd.read_csv(e.root / e.paths["pool_slices"], usecols=cols, chunksize=100000):
        d = d[d.magnitude_fraction.round(6).isin([0.05, 0.1, 0.2])].copy()
        d["within500"] = d.disposition.eq("ok") & d.graph_distance_m.le(500)
        d["top1"] = d.correct.astype(float)
        endpoint = d[d.pool_size.isin([9, 178])].copy()
        endpoint["different"] = endpoint.correct.ne(endpoint.covered_curve_k1)
        rank_parts.append(endpoint.groupby(["pool_size", "estimator"]).agg(n=("correct", "size"), different=("different", "sum")))
        parts.append(d.groupby(["pool_size", "chain", "estimator"])[["top1", "within500"]].agg(["sum", "count"]))
    aggregate = pd.concat(parts).groupby(level=[0, 1, 2]).sum()
    records = []
    for metric in ("top1", "within500"):
        means = aggregate[metric]["sum"] / aggregate[metric]["count"]
        for (pool, method), q in means.groupby(level=[0, 2]):
            records.append(
                dict(
                    P=int(pool),
                    estimator=method,
                    metric=metric,
                    seeded=q.mean(),
                    chain_p5=q.quantile(0.05),
                    chain_p95=q.quantile(0.95),
                    n_chains=len(q),
                    n_per_chain=int(aggregate[metric]["count"].loc[(pool, slice(None), method)].iloc[0]),
                )
            )
    out = pd.DataFrame(records).sort_values(["metric", "estimator", "P"])
    e.derived["pool_seeded"] = dict(
        values=out,
        inputs=["pool_slices"],
        operation="Retained seeded outcomes averaged per chain then across chains; deterministic 5th/95th chain percentiles, no resampling",
    )
    rank_check = pd.concat(rank_parts).groupby(level=[0, 1]).sum().reset_index()
    e.derived["rank_k1_vs_seeded_point"] = dict(
        values=rank_check,
        inputs=["pool_slices"],
        operation="Compare each endpoint trial's retained rank-defined k=1 coverage with its actual seeded point recovery; no resampling",
    )
    for method, claim in e["density_claim"]["per_estimator"].items():
        endpoints = out.query("metric == 'top1' and estimator == @method").set_index("P")
        np.testing.assert_allclose(endpoints.loc[[9, 178], "seeded"], [claim["macro_top1_p9"], claim["macro_top1_p178"]], atol=1e-12)
    return out


def f5_v2(e, profile="report"):
    fig = v2_canvas(profile, 1.03 if profile == "report" else 1.16)
    axes = fig.subplots(3, 1, gridspec_kw={"height_ratios": [1, 1, 0.7]})
    curves = e["pool_curves"].query("magnitude_band == 'headline' and pool_type == 'random177'")
    seeded = pool_seeded(e)
    rows, comparisons = [], []
    for i, metric in enumerate(["top1", "within500"]):
        ax = axes[i]
        for method in STYLE:
            q = curves[curves.metric.eq(metric) & curves.estimator.eq(method)].sort_values("x")
            tie_band(ax, q, "x", "low", "high", method)
            ax.plot(q.x, q.low * 100, color=STYLE[method]["color"], linestyle=":", linewidth=0.7)
            ax.plot(q.x, q.high * 100, color=STYLE[method]["color"], linestyle=":", linewidth=0.7)
            s = seeded[seeded.metric.eq(metric) & seeded.estimator.eq(method)].copy()
            method_line(ax, s, "P", "seeded", method)
            chains = s[s.P.isin([20, 45, 90])]
            ax.vlines(chains.P, chains.chain_p5 * 100, chains.chain_p95 * 100, color=STYLE[method]["color"], linewidth=3, alpha=0.28)
            # Seeded CIs actually retained at P178; paired H1 CIs below are separate.
            if metric == "top1":
                if method == "linear_nearest_signature":
                    rank = e.derived["rank_k1_vs_seeded_point"]["values"]
                    require(
                        int(rank.query("pool_size == 9 and estimator == @method").different.iloc[0]) == 0,
                        "Cannot use rank-coverage CI for a different seeded-point metric",
                    )
                    p9 = e["fig06_coverage_burden"].query("pool_size == 9 and k == 1 and estimator == @method").iloc[0]
                    np.testing.assert_allclose(p9.coverage, s.set_index("P").loc[9, "seeded"], atol=1e-12)
                    ax.vlines(9, p9.band_low * 100, p9.band_high * 100, color=STYLE[method]["color"], linewidth=1)
                    rows.append(
                        dict(
                            kind="seeded_ci",
                            P=9,
                            metric=metric,
                            estimator=method,
                            value=p9.coverage,
                            ci_low=p9.band_low,
                            ci_high=p9.band_high,
                        )
                    )
                ci = e["shortlist_curves"].query("k == 1 and estimator == @method").iloc[0]
                ax.vlines(178, ci.value_ci_low * 100, ci.value_ci_high * 100, color=STYLE[method]["color"], linewidth=1)
                for r in s.itertuples():
                    bounds = q[q.x.eq(r.P)].iloc[0]
                    comparisons.append(
                        dict(
                            estimator=method,
                            P=r.P,
                            seeded=r.seeded,
                            random_low=bounds.low,
                            random_high=bounds.high,
                            below_random_low=bool(r.seeded < bounds.low),
                            above_random_high=bool(r.seeded > bounds.high),
                        )
                    )
                rows.append(
                    {
                        "kind": "seeded_ci",
                        "P": 178,
                        "metric": metric,
                        "estimator": method,
                        "value": ci.value,
                        "ci_low": ci.value_ci_low,
                        "ci_high": ci.value_ci_high,
                    }
                )
            else:
                ci = e["distance_thresholds"].query("distance_m == 500 and estimator == @method").iloc[0]
                ax.vlines(178, ci.ci_low * 100, ci.ci_high * 100, color=STYLE[method]["color"], linewidth=1)
                rows.append(
                    {
                        "kind": "seeded_ci",
                        "P": 178,
                        "metric": metric,
                        "estimator": method,
                        "value": ci.fraction,
                        "ci_low": ci.ci_low,
                        "ci_high": ci.ci_high,
                    }
                )
            rows += [dict(kind="random_tie_bounds", **r) for r in q.to_dict("records")]
            rows += [dict(kind="seeded_nested_pool", **r) for r in s.to_dict("records")]
        if i == 0:
            p = np.arange(1, 179)
            ax.plot(p, 100 / p, color=P4P["grey_navy"], linestyle="-.", linewidth=0.85)
            ax.text(2.0, 72, "Chance: 1/P", color=P4P["grey_navy"])
            rows += [dict(kind="chance", P=int(x), value=1 / x) for x in p]
            e.derived["chance_pool"] = dict(
                values=pd.DataFrame({"P": p, "chance": 1 / p}),
                inputs=["candidate_columns", "density_claim"],
                operation="Deterministic chance for one uniformly selected candidate: 1/P",
            )
        ax.set(xscale="log", xlim=(1, 200), xticks=[1, 9, 20, 45, 90, 178], xticklabels=["1", "9", "20", "45", "90", "178"])
        v2_percent(ax, "Top-1 accuracy (%)" if i == 0 else "Within 500 m (%)")
        panel(ax, chr(97 + i), "Seeded line / random-pool tie band")
        ax.text(0.98, 0.95, "n = 1,296 / pool / estimator", transform=ax.transAxes, ha="right", va="top")
        if i:
            ax.text(0.03, 0.14, "Chain 5–95%: not a CI", transform=ax.transAxes, color=P4P["grey_navy"])
            ax.set_xlabel("Candidate pool size P (log scale)")
    ax = axes[2]
    for i, (method, claim) in enumerate(e["density_claim"]["per_estimator"].items()):
        s = STYLE[method]
        ax.hlines(i, claim["ci_low"] * 100, claim["ci_high"] * 100, color=s["color"])
        ax.scatter(claim["point_estimate"] * 100, i, marker=s["marker"], color=s["color"], s=30)
        rows.append(dict(kind="paired_H1_CI", estimator=method, **claim))
    ax.axvline(0, color=P4P["grey_navy"], linestyle=":", linewidth=0.7)
    ax.set(
        yticks=[0, 1], yticklabels=[STYLE[m]["label"] for m in STYLE], xlabel="Seeded top-1 change: P = 178 − P = 9 (pp)", ylim=(-0.5, 1.5)
    )
    clean(ax, False)
    panel(ax, "c", "Paired H1 CIs")
    table = pd.DataFrame(comparisons)
    nonlinear_p9_rank_difference = int(
        e.derived["rank_k1_vs_seeded_point"]["values"].query("pool_size == 9 and estimator == 'nonlinear_one_sparse'").different.iloc[0]
    )
    e.derived["fixed_nine_comparisons"] = dict(
        values=table,
        inputs=["pool_curves", "pool_slices"],
        operation="Compare seeded top1 to random-pool lower and upper tie bounds at matching P; no blanket ordering claim",
    )
    comparisons_text = "; ".join(
        f"{STYLE[m]['label']}: P = " + ", ".join(str(int(p)) for p in table[(table.estimator.eq(m)) & table.below_random_low].P)
        for m in STYLE
    )
    return v2_result(
        fig,
        rows,
        "A larger candidate pool lowers recovery",
        "Seeded nested-pool accuracy is drawn as lines and markers, separately from continuous random-pool tie bands",
        "The retained paired H1 intervals show lower top-1 recovery at the full pool for both estimators",
        [
            "pool_curves",
            "pool_slices",
            "pool_chains",
            "density_claim",
            "shortlist_curves",
            "distance_thresholds",
            "fig05_candidate_density",
            "fig06_coverage_burden",
            "candidate_columns",
        ],
        scope(
            "exact-reduced (179)",
            "exact-reduced (179)",
            "known-shortlist scenario (P = 9, closed world) → full retained-node pool (P = 178); random pools P = 1–178",
            "12-sensor reference layout",
            "9 selected truth sites; 3 states",
            "5/10/20% leaks; all 6 retained σ levels and their repeats",
            "1,296 attempted trials per endpoint and estimator; 50 chains at P = 20/45/90",
        ),
        HIERARCHICAL_CI
        + (
            "; seeded P178 whiskers and paired-change CIs; tie bands describe ambiguity, not sampling "
            "uncertainty; chain 5th–95th percentiles are not a confidence interval"
        ),
        "H1 endpoints pre-declared; curves post-hoc descriptive",
        ["P-001", "P-002", "P-003", "P-004", "P-005", "P-006"],
        (
            "The linear P9 seeded CI is retained in the F6 k=1 source and its outcomes match point recovery on every trial. "
            f"The nonlinear F6 k=1 outcomes differ on {nonlinear_p9_rank_difference} P9 trials, so that CI cannot be transferred. "
            "A nonlinear seeded P9 CI and within-500 m P9 CIs remain pending; no new bootstrap is run. "
            "Fixed-nine inclusion guarantees a harder candidate comparison for a given truth "
            "but does not order every seeded point against a random-pool tie bound. Programmatically, seeded "
            "top-1 is below the random-pool lower bound only for "
        )
        + comparisons_text
        + (
            ". Seeded values otherwise overlap the tie band; P178 is shared. The lines connect retained pool "
            "sizes and do not imply new seeded evaluations at intermediate P."
        ),
        tag="exact→exact | P = 9–178 | sensors = 12",
        partial=["Nonlinear seeded P9 endpoint CI and within-500 m P9 CIs are not retained for these metrics; no new bootstrap authorised"],
    )


def f7_v2(e, profile="report"):
    fig = v2_canvas(profile, 1.0)
    axes = fig.subplots(2, 3, sharey=True)
    trials = e["snr_trials"].query("sigma_mm == 0.1 and magnitude_fraction in [0.05, 0.1, 0.2]").copy()
    trials["absolute_error_ls"] = (trials.q_hat - trials.true_magnitude_m3s).abs() * 1000
    table = e["magnitude_quantiles"].query(
        "grid == 'snr_detectability_20260926_v2' and magnitude_band == 'headline_5_10_20pct' and sigma_scope == 'sigma_0.1mm'"
    )
    rows = []
    for i, (quantity, prefix, xlabel) in enumerate(
        [
            ("relative_magnitude_error", "rel_err", "Relative magnitude\nerror (%)"),
            ("absolute_error_ls", "abs_err_ls", "Absolute magnitude\nerror (L/s)"),
        ]
    ):
        for j, (split, label) in enumerate(
            [("all", "All locations"), ("correct_location", "Correct location"), ("incorrect_location", "Incorrect location")]
        ):
            ax = axes[i, j]
            for method in STYLE:
                q = trials[trials.estimator.eq(method)]
                if split != "all":
                    q = q[q.top1.eq(1 if split == "correct_location" else 0)]
                scale = 100 if i == 0 else 1
                values = q[quantity].to_numpy() * scale
                valid = np.sort(values[np.isfinite(values) & q.winner_gate_passed.to_numpy()])
                xs = np.unique(np.r_[0, valid])
                ys = np.searchsorted(valid, xs, side="right") / len(q)
                ax.step(
                    xs,
                    ys * 100,
                    where="post",
                    color=STYLE[method]["color"],
                    linestyle=STYLE[method]["linestyle"],
                    linewidth=1.3,
                    label=STYLE[method]["label"],
                )
                rows += [
                    dict(
                        kind="ecdf",
                        quantity=quantity,
                        split=split,
                        estimator=method,
                        error=x,
                        fraction=y,
                        n=len(q),
                        n_failed=int((~q.winner_gate_passed).sum()),
                    )
                    for x, y in zip(xs, ys, strict=True)
                ]
                stats = table[table.split.eq(split) & table.estimator.eq(method)].iloc[0]
                for suffix, probability in [("median", 0.5), ("p90", 0.9), ("p95", 0.95)]:
                    base = f"{prefix}_{suffix}"
                    x = stats[base] * scale
                    lo, hi = stats[base + "_ci_low"] * scale, stats[base + "_ci_high"] * scale
                    ax.hlines(probability * 100, lo, hi, color=STYLE[method]["color"], linewidth=0.8)
                    ax.scatter(x, probability * 100, marker=STYLE[method]["marker"], color=STYLE[method]["color"], s=25, zorder=5)
                    rows.append(
                        dict(
                            kind="retained_quantile_ci",
                            quantity=quantity,
                            split=split,
                            estimator=method,
                            quantile=probability,
                            error=x,
                            ci_low=lo,
                            ci_high=hi,
                            n=stats.n_trials,
                        )
                    )
                ax.text(
                    0.97,
                    0.1 + (0.13 if method == "nonlinear_one_sparse" else 0),
                    f"n = {len(q)}",
                    color=STYLE[method]["color"],
                    transform=ax.transAxes,
                    ha="right",
                )
            ax.set_xscale("symlog", linthresh=0.5 if i == 0 else 0.0001)
            from matplotlib.ticker import NullFormatter

            ax.xaxis.set_minor_formatter(NullFormatter())
            ax.set_xticks([0, 1, 100, 1000] if i == 0 else [0, 0.001, 0.1, 1])
            ax.set_xticklabels(["0", "1", "100", "1,000"] if i == 0 else ["0", "0.001", "0.1", "1"])
            ax.set_xlabel(xlabel)
            v2_percent(ax, "Cumulative trials (%)" if j == 0 else "")
            panel(ax, chr(97 + i * 3 + j), label)
    handles, labels = axes[0, 0].get_legend_handles_labels()
    fig.legend(handles, labels, loc="outside lower center", frameon=False, ncol=2)
    return v2_result(
        fig,
        rows,
        "Magnitude accuracy depends on location recovery",
        "Full empirical magnitude-error distributions are shown unconditionally and conditional on location correctness",
        "The nonlinear estimator has lower magnitude error when it recovers the correct location",
        ["snr_trials", "magnitude_quantiles", "fig07_magnitude_error"],
        scope(
            "Parent (770)",
            "exact-reduced (179)",
            "full retained-node pool (P = 178)",
            "12-sensor reference layout",
            "9 selected sites; 3 states",
            "5/10/20% leaks; σ = 0.1 mm only",
            "243 attempted trials per estimator; correct/incorrect split denominators are printed in each panel",
        ),
        HIERARCHICAL_CI
        + "; markers at the median, 90th and 95th percentiles carry horizontal retained quantile CIs; no continuous ECDF confidence bands",
        "post-hoc descriptive",
        ["Q-001", "Q-004", "Q-005", "Q-006", "Q-007"],
        (
            "All finite tails are displayed. Relative error is |q̂−q|/q, shown as a percentage; absolute error is"
            " in L/s. Collapse refers to q̂ < 1e-9 m³/s; any collapse statement for this figure is restricted to "
            "the σ = 0.1 mm headline subset."
        ),
    )


def f8_v2(e, profile="report"):
    fig = v2_canvas(profile, 1.38 if profile == "report" else 1.55)
    axes = fig.subplots(4, 1, gridspec_kw={"height_ratios": [1, 1, 0.55, 0.9]})
    d = e["snr_accuracy"]
    rows = []
    for i, metric in enumerate(["top1", "within500"]):
        ax = axes[i]
        for method in STYLE:
            q = d[d.estimator.eq(method) & d.metric.eq(metric) & np.isfinite(d.snr) & (d.snr > 0)].sort_values("snr")
            method_line(ax, q, "snr", "value", method, ci=("value_ci_low", "value_ci_high"))
            tie_band(ax, q, "snr", "low", "high", method)
            rows += [dict(kind="finite_snr", **r) for r in q.to_dict("records")]
            noiseless = e["snr_trials"].query("noiseless and estimator == @method")
            value = noiseless[metric].mean()
            marker_x = max(d.loc[np.isfinite(d.snr), "snr"]) * (2 if method == "linear_nearest_signature" else 3)
            ax.scatter(marker_x, value * 100, marker=STYLE[method]["marker"], color=STYLE[method]["color"], s=36)
            rows.append(
                dict(kind="noiseless", estimator=method, metric=metric, value=value, n=len(noiseless), display_x=marker_x, snr="infinity")
            )
        ax.set(xscale="log", xlim=(0.001, 14000))
        v2_percent(ax, "Top-1 accuracy (%)" if i == 0 else "Within 500 m (%)")
        ax.text(0.98, 0.13, "Noiseless\n(∞; n = 216)", transform=ax.transAxes, ha="right")
        panel(ax, chr(97 + i), "Seeded accuracy + retained intervals" if profile == "report" else "Seeded accuracy + intervals")
        if i == 1:
            ax.set_xlabel("SNR = ‖clean head change‖₂ / σ (log scale)")
    support = e["snr_support"].query("group_kind == 'pooled_bin'").copy()
    support["bin"] = support.snr_group.str.replace("bin_", "").astype(int)
    centres = d.query("estimator == 'linear_nearest_signature' and metric == 'top1'").set_index("snr_bin").snr
    support["snr"] = support.bin.map(centres)
    axes[2].plot(support.snr, support.n_trials_per_estimator, color=P4P["grey_navy"], marker="|", linewidth=1)
    axes[2].set(xscale="log", xlim=(0.001, 14000), xlabel="SNR (same finite-bin centres)", ylabel="Trials / bin")
    clean(axes[2])
    panel(axes[2], "c", "Support varies across bins")
    rows += [dict(kind="bin_support", **r) for r in support.to_dict("records")]
    attractor = e["sensor_attractor"].query("snr_group == 'snr_lt_0.5'")
    ax = axes[3]
    for i, method in enumerate(STYLE):
        q = attractor[attractor.estimator.eq(method)].iloc[0]
        ax.hlines(i, q.ci_low * 100, q.ci_high * 100, color=STYLE[method]["color"])
        ax.scatter(q.share_predictions_on_sensor_nodes * 100, i, marker=STYLE[method]["marker"], color=STYLE[method]["color"], s=35)
        rows.append(dict(kind="sensor_attractor", **q.to_dict()))
    for col, label, dash in [("pool_share_reference", "Pool", ":"), ("share_sensor_node_truths", "Truths", "-.")]:
        value = attractor.iloc[0][col] * 100
        ax.axvline(value, color=P4P["grey_navy"], linestyle=dash, linewidth=0.8)
        ax.text(value + 1, 0.45, f"{label}: {value:.1f}%", va="center")
    ax.set(
        yticks=[0, 1],
        yticklabels=[STYLE[m]["label"] for m in STYLE],
        xlabel="Predictions on sensor nodes (%)",
        xlim=(0, 105),
        ylim=(-0.5, 1.7),
    )
    clean(ax, False)
    panel(ax, "d", "Sensor-node attractor: SNR < 0.5")
    handles, labels = axes[0].get_legend_handles_labels()
    if profile == "report":
        fig.legend(handles, labels, loc="outside lower center", frameon=False, ncol=2)
    return v2_result(
        fig,
        rows,
        "Recovery varies with signal-to-noise ratio",
        "Seeded localisation accuracy, tie bands, retained bin CIs and bin support are shown against SNR",
        "At low SNR, predictions disproportionately select sensor nodes relative to both the candidate-pool and truth-site shares",
        ["snr_accuracy", "snr_trials", "snr_support", "sensor_attractor", "fig08_snr_accuracy"],
        scope(
            "Parent (770)",
            "exact-reduced (179)",
            "full retained-node pool (P = 178)",
            "12-sensor reference layout",
            "9 selected sites; 3 states; bin composition varies",
            "0.1/0.2/0.5/1/2/5/10/20% leaks; σ = 0, 0.01, 0.02, 0.05, 0.1, 0.2, 0.5, 1 mm",
            "4,752 attempted trials per estimator: 4,536 finite-SNR + 216 noiseless; zero failed winning fits",
        ),
        HIERARCHICAL_CI + "; tie bands show ambiguity; seeded bin CIs are whiskers; noiseless aggregate markers have no recomputed CI",
        "characterisation; sensor-attractor panel post-hoc descriptive",
        ["S-001", "S-002", "S-003", "S-004", "S-005", "S-006", "S-007", "S-008"],
        (
            "No SNR threshold is inferred. Noiseless points are displayed beyond the finite axis and represent "
            "infinity, not a finite SNR. Common random numbers pair estimators. Declining bin support and "
            "changing site composition qualify the apparent high-SNR pattern; unacceptable intermediate search "
            "fits remain in the retained records."
        ),
        tag="Parent→exact | P = 178 | sensors = 12",
    )


def f9_v2(e, profile="report"):
    fig = v2_canvas(profile, 0.88)
    axes = fig.subplots(2, 2, sharex=True, sharey=True)
    d = e["sensor_mechanism"]
    rows = []
    method = "linear_nearest_signature"
    for i, metric in enumerate(["top1", "within500"]):
        for j, (side, label) in enumerate([("on_active", "Truth on active sensor"), ("off_active", "Truth off active sensor")]):
            ax = axes[i, j]
            q = d[d.subset.eq("pooled") | d.sensor_count.eq(12)].sort_values("sensor_count").copy()
            if q.empty:
                q = d[d.subset.isna()].sort_values("sensor_count").copy()
            col = f"{side}_{metric}_seeded"
            low = f"{side}_{metric}_low"
            high = f"{side}_{metric}_high"
            method_line(ax, q, "sensor_count", col, method, ci=(col + "_ci_low", col + "_ci_high"))
            tie_band(ax, q, "sensor_count", low, high, method)
            ax.vlines(
                q.sensor_count,
                q[low + "_ci_low"] * 100,
                q[high + "_ci_high"] * 100,
                color=P4P["grey_navy"],
                alpha=0.5,
                linewidth=3,
                zorder=1,
            )
            subset = d[~d.index.isin(q.index)]
            ax.scatter(
                subset.sensor_count, subset[col] * 100, facecolors=P4P["white"], edgecolors=P4P["grey_navy"], marker="d", s=15, zorder=3
            )
            for r in q.itertuples():
                ax.annotate(
                    f"n = {int(getattr(r, 'n_' + side))}",
                    (r.sensor_count, getattr(r, col) * 100),
                    xytext=(0, 9),
                    textcoords="offset points",
                    ha="center",
                )
            v2_percent(ax, "Top-1 accuracy (%)" if i == 0 and j == 0 else ("Within 500 m (%)" if j == 0 else ""))
            ax.set_xticks([3, 6, 9, 12])
            ax.set_xlim(2, 13)
            if i:
                ax.set_xlabel("Active pressure sensors")
            panel(ax, chr(97 + i * 2 + j), label)
            rows += [dict(metric=metric, side=side, **r) for r in d.to_dict("records")]
    return v2_result(
        fig,
        rows,
        "Sensor count and placement are confounded",
        "Linear-estimator accuracy is split by whether the truth site remains an active sensor, with individual subset points",
        "The observed sensor-count pattern also tracks which truth-site sensors survive",
        ["sensor_mechanism", "sensor_subsets", "sensor_summary", "fig09_sensor_count"],
        scope(
            "Parent (770)",
            "exact-reduced (179)",
            "full retained-node pool (P = 178)",
            "12-sensor reference layout; random 9/6/3 subsets",
            "9 selected sites; 3 states",
            "5/10/20% leaks; σ = 0.1 mm",
            "3,888 attempted and accepted trials; 243 reference trials, 1,215 per lower sensor count; split n printed",
        ),
        HIERARCHICAL_CI
        + (
            "; tie intervals are bands; seeded CIs are whiskers; grey outer whiskers envelope the separately "
            "retained tie-endpoint CIs; hollow diamonds are individual subsets"
        ),
        "characterisation; post-hoc descriptive",
        ["N-001", "N-002", "N-003", "N-004"],
        (
            "nearest-signature (linear) only. Five random subsets per lower count are fixed before scoring. Count"
            " and placement cannot be separated; the intervals condition on these sampled subsets. This is a "
            "subset study of the 12-sensor reference layout. One three-sensor subset has no on-active truth trials; "
            "its conditional accuracy is undefined and is not drawn, while its trials remain in the overall denominator."
        ),
    )


def site_map_v2(e, profile="report"):
    from matplotlib.cm import ScalarMappable
    from matplotlib.colors import Normalize

    fig = v2_canvas(profile, 0.68 if profile == "report" else 1.06)
    axes = fig.subplots(1, 2) if profile == "report" else fig.subplots(2, 1)
    rows = []
    d = e["density_trials"].query("sigma_mm == 0.1 and magnitude_fraction in [0.05,0.1,0.2]").copy()
    d["failed_winner"] = ~d.disposition.eq("ok")
    accuracy = (
        d.groupby(["estimator", "true_parent_node_id"])
        .agg(top1=("exact_location_correct", "mean"), n=("exact_location_correct", "size"), failures=("failed_winner", "sum"))
        .reset_index()
    )
    for i, method in enumerate(STYLE):
        q = accuracy[accuracy.estimator.eq(method)]
        rows += network_panel(axes[i], e, "exact", accuracy=q)
        panel(axes[i], chr(97 + i), STYLE[method]["label"])
    cb = fig.colorbar(
        ScalarMappable(norm=Normalize(0, 1), cmap=sequential_blue()), ax=axes, orientation="horizontal", fraction=0.08, pad=0.04
    )
    cb.set_label("Seeded top-1 accuracy (%)")
    cb.set_ticks([0, 0.25, 0.5, 0.75, 1], labels=["0", "25", "50", "75", "100"])
    rows += [dict(kind="site_accuracy", **r) for r in accuracy.to_dict("records")]
    e.derived["site_accuracy"] = dict(
        values=accuracy,
        inputs=["density_trials"],
        operation="All attempted headline trials at σ = 0.1 mm grouped by estimator and truth site; no bootstrap",
    )
    return v2_result(
        fig,
        rows,
        "Recovery is uneven across the nine truth sites",
        "Nine selected truth sites are coloured by seeded top-1 accuracy on the exact-reduced network",
        "Accuracy varies spatially and the same nine sites do not represent the whole retained-node pool",
        ["density_trials", "parent_nodes", "parent_pipes", "exact_nodes", "exact_pipes", "roles"],
        scope(
            "exact-reduced (179)",
            "exact-reduced (179)",
            "full retained-node pool (P = 178)",
            "12-sensor reference layout",
            "9 selected sites; 3 states",
            "5/10/20% leaks; σ = 0.1 mm",
            "27 attempted trials per site and estimator; 243 per estimator",
        ),
        "None; descriptive site fractions, no new resampling",
        "post-hoc descriptive",
        ["P-007", "P-026"],
        (
            "Continuous fill uses a single-hue guide-blue tint-to-navy ramp. Azure squares mark pressure sensors,"
            " the Mahina triangle marks supply, and percentage labels repeat the site colour. Each marker "
            "represents a truth site, not a predicted leak."
        ),
        tag="exact→exact | P = 178 | sensors = 12",
    )


def chance_distance(e):
    import heapq

    graph = {k: [] for k in e["parent_nodes"].parent_node_id}
    for r in e["parent_pipes"].itertuples():
        graph[r.from_parent_node_id].append((r.to_parent_node_id, r.length_m))
        graph[r.to_parent_node_id].append((r.from_parent_node_id, r.length_m))
    pool = e["candidate_columns"].parent_node_id.tolist()
    require(len(pool) == 178 and len(set(pool)) == 178, "Chance distance candidate universe drift")
    trial = e["density_trials"].query("magnitude_fraction in [0.05,0.1,0.2]")
    weights = trial[trial.estimator.eq(next(iter(STYLE)))].true_parent_node_id.value_counts()
    records = []
    for truth, n in weights.items():
        dist = {truth: 0}
        queue = [(0, truth)]
        while queue:
            value, node = heapq.heappop(queue)
            if value != dist[node]:
                continue
            for neighbour, length in graph[node]:
                new = value + length
                if new < dist.get(neighbour, np.inf):
                    dist[neighbour] = new
                    heapq.heappush(queue, (new, neighbour))
        for candidate in pool:
            records.append(dict(truth=truth, candidate=candidate, distance_m=dist.get(candidate, np.inf), weight=n / len(pool)))
    d = pd.DataFrame(records)
    thresholds = np.unique(np.r_[0, d.loc[np.isfinite(d.distance_m), "distance_m"]])
    cdf = pd.DataFrame(
        {"distance_m": thresholds, "fraction": [d.loc[d.distance_m.le(x), "weight"].sum() / weights.sum() for x in thresholds]}
    )
    e.derived["chance_distance"] = dict(
        values=cdf,
        inputs=["parent_nodes", "parent_pipes", "candidate_columns", "density_trials"],
        operation=(
            "Uniform candidate over the 178 retained identities; Parent weighted shortest-path distance; "
            "truth-site weights equal attempted trial counts; deterministic Dijkstra, no hydraulic solve"
        ),
    )
    return cdf


def distance_v2(e, profile="report"):
    fig = v2_canvas(profile, 0.72)
    ax = fig.add_subplot()
    rows = []
    d = e["distance_ecdf"]
    for method in STYLE:
        q = d[d.estimator.eq(method)].sort_values("distance_m")
        ax.step(
            q.distance_m,
            q.fraction * 100,
            where="post",
            color=STYLE[method]["color"],
            linestyle=STYLE[method]["linestyle"],
            label=STYLE[method]["label"],
            linewidth=1.5,
        )
        # Only retained threshold CIs, not a fresh continuous band.
        t = e["distance_thresholds"].query("estimator == @method")
        ax.vlines(t.distance_m, t.ci_low * 100, t.ci_high * 100, color=STYLE[method]["color"], linewidth=0.7)
        rows += [dict(kind="ecdf", **r) for r in q.to_dict("records")] + [
            dict(kind="retained_threshold_ci", **r) for r in t.to_dict("records")
        ]
    c = chance_distance(e)
    ax.step(
        c.distance_m,
        c.fraction * 100,
        where="post",
        color=P4P["grey_navy"],
        linestyle="-.",
        label="Uniform random candidate",
        linewidth=0.9,
    )
    rows += [dict(kind="derived_chance", **r) for r in c.to_dict("records")]
    for value, label, dash in [(300, REFERENCE_300, ":"), (500, REFERENCE_500, "--")]:
        ax.axvline(value, color=P4P["grey_navy"], linestyle=dash, linewidth=0.8)
        rows.append(dict(kind="reference", distance_m=value, label=label))
    ax.set_xlabel("Parent pipe-path distance from prediction to truth (m)")
    v2_percent(ax, "Trials within distance (%)")
    ax.legend(frameon=False, loc="lower right")
    ax.text(0.45, 0.22, "300 m: BattLeDIM reference\n500 m: study reporting tolerance", transform=ax.transAxes)
    return v2_result(
        fig,
        rows,
        "Point predictions include long distance tails",
        "Distance-error ECDFs are compared with a uniformly random retained candidate on the Parent pipe graph",
        "Both estimators outperform the chance reference but retain long distance-error tails",
        ["distance_ecdf", "distance_thresholds", "density_trials", "parent_nodes", "parent_pipes", "candidate_columns"],
        scope(
            "exact-reduced (179)",
            "exact-reduced (179)",
            "full retained-node pool (P = 178)",
            "12-sensor reference layout",
            "9 selected truth sites; 3 states",
            "5/10/20% leaks; pooled over all 6 retained σ levels and repeats",
            "1,296 attempted trials per estimator; zero failed winners",
        ),
        HIERARCHICAL_CI + "; retained threshold CIs only; ECDF lines and deterministic chance curve have no new confidence band",
        "post-hoc descriptive",
        ["P-005", "P-006"],
        f"300 m: {REFERENCE_300}. 500 m: {REFERENCE_500}. "
        "Distances are shortest pipe-path lengths, not Euclidean distances or reduced-network hop counts; "
        "failed winners would remain beyond finite thresholds. Reference: https://battledim.ucy.ac.cy/?page_id=144.",
    )


def f6_v2(e, profile="report"):
    fig = v2_canvas(profile, 0.65)
    ax = fig.add_subplot()
    d = e["fig06_coverage_burden"]
    for method in STYLE:
        q = d[d.estimator.eq(method) & d.pool_size.eq(178)].sort_values("k")
        method_line(ax, q, "mean_burden_m", "coverage", method)
        ax.vlines(q.mean_burden_m, q.band_low * 100, q.band_high * 100, color=STYLE[method]["color"], alpha=0.35)
        for r in q[q.k.isin([1, 5, 10])].itertuples():
            ax.annotate(f"k = {int(r.k)}", (r.mean_burden_m, r.coverage * 100), xytext=(2, 6), textcoords="offset points")
    ax.set_xlabel("inspection-burden proxy (incident pipe length, m)")
    v2_percent(ax, "Shortlist coverage (%)")
    ax.legend(frameon=False)
    return v2_result(
        fig,
        d,
        "Coverage increases with inspection burden",
        "Shortlist coverage is plotted against retained incident-pipe inspection length for the full candidate pool",
        "Larger shortlists cover more truths at a higher inspection-burden proxy",
        ["fig06_coverage_burden", "shortlist_curves"],
        scope(
            "exact-reduced (179)",
            "exact-reduced (179)",
            "full retained-node pool (P = 178)",
            "12-sensor reference layout",
            "9 sites; 3 states",
            "5/10/20% leaks; all retained noise levels",
            "1,296 trials per estimator and shortlist size",
        ),
        "Retained band_kind field specifies each interval; vertical limits are the retained coverage bounds",
        "post-hoc descriptive",
        ["P-013"],
        "Incident pipe length is a proxy for inspection extent, not measured crew cost.",
    )


def methodology_v2(e, profile="poster"):
    fig = v2_canvas(profile, 1.05)
    ax = fig.add_subplot()
    ax.set(xlim=(0, 10), ylim=(0, 10))
    ax.axis("off")
    boxes = [
        (
            0.4,
            7.0,
            9.1,
            1.65,
            "Truth lane: study-specific truth network\nParent (770) or exact-reduced (179)\n+ leak + chosen synthetic head noise → y",
        ),
        (
            0.4,
            3.8,
            9.1,
            2.1,
            (
                "Inversion lane: exact-reduced / map-reduced\nCandidate signatures A; y ≈ Ax + ε\nnearest-signature "
                "(linear) / nonlinear one-sparse\n→ ranked candidate identities"
            ),
        ),
        (0.4, 0.8, 9.1, 1.25, "Scored on Parent pipe paths\nTop-k coverage and localisation distance (m)"),
    ]
    for x, y, w, h, label in boxes:
        ax.add_patch(
            FancyBboxPatch((x, y), w, h, boxstyle="round,pad=.12", facecolor=P4P["pale_cyan"], edgecolor=P4P["grey_navy"], linewidth=1)
        )
        ax.text(x + w / 2, y + h / 2, label, ha="center", va="center")
    for a, b in [((5, 6.9), (5, 6.0)), ((5, 3.7), (5, 2.2))]:
        ax.add_patch(FancyArrowPatch(a, b, arrowstyle="-|>", mutation_scale=18, color=P4P["grey_navy"], linewidth=1.2))
    rows = [dict(lane=i, label=r[4]) for i, r in enumerate(boxes)]
    return v2_result(
        fig,
        rows,
        "Separate truth, inversion and scoring networks",
        "Two study-specific lanes connect synthetic observations and candidate inversion to common Parent scoring",
        "The truth network is study-specific and the scoring geometry is retained separately from inversion",
        ["roles", "density_trials", "snr_trials", "guide"],
        scope(
            "study-specific: Parent (770) / exact-reduced (179)",
            "exact-reduced (179) / map-reduced (45)",
            "study-specific: 9–178",
            "study-specific: 3–12",
            "study-specific retained sites and states",
            "chosen synthetic noise and leak withdrawals",
            "conceptual schematic; no pooled denominator",
        ),
        "None; method schematic",
        "design",
        ["D-001", "D-003", "D-005", "D-012"],
        (
            "Steady-state, demand-driven Hazen–Williams hydraulics; a leak is an additional withdrawal. Supply "
            "conditions are fixed; no pumps, tanks, valves or transients are represented. Nonlinear one-sparse "
            "uses retained forward re-solves; this notebook performs no solve."
        ),
        tag="Study-specific truth→inversion | P and sensors vary",
    )


def cost_accuracy_v2(e, profile="poster"):
    fig = v2_canvas(profile, 1.35)
    g = fig.add_gridspec(2, 3, height_ratios=[1, 1.5])
    rows = []
    for i, (name, label) in enumerate([("parent", "Parent (770)"), ("exact", "exact-reduced (179)"), ("map", "map-reduced (45)")]):
        ax = fig.add_subplot(g[0, i])
        panel(ax, chr(97 + i), label)
        rows += network_panel(ax, e, name)
    ax = fig.add_subplot(g[1, :])
    d = e["representation_metrics"]
    rt = e["runtime"].query("task == 'selected_40_solve_suite'").set_index("arm")
    metrics = []
    # Same truth/candidates/noise within this representation comparison. Runtime
    # is a separate forward-only workload, never estimator execution time.
    for method in STYLE:
        values = []
        for experiment, arm in [("E2", "parent"), ("E3", "exact_reduced"), ("E4", "map_reduced")]:
            q = d[d.experiment.eq(experiment) & d.estimator.eq(method) & d.sigma_mm.gt(0) & d.magnitude_label.eq("retained")]
            require(len(q) > 0, "Missing representation accuracy scope")
            value = q.exact_hits.sum() / q.n.sum()
            values.append(value)
            metrics.append(
                dict(
                    kind="cost_accuracy",
                    experiment=experiment,
                    arm=arm,
                    estimator=method,
                    top1=value,
                    n=int(q.n.sum()),
                    forward_40_solve_seconds=rt.loc[arm, "median_s"],
                )
            )
        q = pd.DataFrame([r for r in metrics if r["estimator"] == method])
        method_line(ax, q, "forward_40_solve_seconds", "top1", method)
    ax.set(xscale="log", xlabel="Forward-only workload: median time for 40 solves (s)")
    v2_percent(ax, "Top-1 accuracy (%)")
    for arm, label in [("parent", "Parent (770)"), ("exact_reduced", "exact-reduced (179)"), ("map_reduced", "map-reduced (45)")]:
        q = [r for r in metrics if r["arm"] == arm]
        ax.annotate(
            label,
            (q[0]["forward_40_solve_seconds"], 100 * q[0]["top1"]),
            xytext=(8, -30 if arm == "map_reduced" else 25),
            textcoords="offset points",
            ha="left" if arm != "parent" else "right",
        )
    ax.legend(frameon=False, loc="lower right")
    panel(ax, "d", "Recovery and forward-only cost")
    rows += metrics
    rows += rt.reset_index().to_dict("records")
    accuracy_n = int(metrics[0]["n"])
    require(all(r["n"] == accuracy_n for r in metrics), "Representation comparison denominators differ")
    ax.text(0.04, 0.63, f"n = {accuracy_n:,} / arm / estimator", transform=ax.transAxes)
    return v2_result(
        fig,
        rows,
        "Exact reduction cuts cost\nwithout added localisation loss",
        "Common-scale network maps accompany retained accuracy and separately measured forward-only runtime",
        "Exact reduction preserves observed recovery while approximate reduction lowers it in the matched representation comparison",
        [
            "parent_nodes",
            "parent_pipes",
            "exact_nodes",
            "exact_pipes",
            "map_nodes",
            "map_pipes",
            "roles",
            "representation_metrics",
            "runtime",
            "paired_representation",
        ],
        scope(
            "E2: exact-reduced (179); E3/E4: Parent (770)",
            "E2/E3: exact-reduced (179); E4: map-reduced (45)",
            "9 selected Parent identities",
            "12-sensor reference layout",
            "9 selected sites; 3 states",
            "5/10/20% leaks; all retained nonzero noise levels",
            f"accuracy: {accuracy_n:,} attempted retained trials per estimator and arm; forward benchmark: 40 solves × 3 repetitions",
        ),
        (
            "None in this display; descriptive pooled accuracy and median timing; paired accuracy intervals "
            "remain in their separate retained table"
        ),
        "post-hoc descriptive accuracy comparison; matched forward benchmark",
        ["R-005", "R-008", "R-009", "T-003"],
        (
            "The Parent point denotes the Parent-sized hydraulic representation; E2 truth and inversion use the "
            "exact-reduced model, whereas E3 uses Parent truth. No operational noise claim is made. The x-axis is"
            " forward-only cost, not inverse estimator runtime. Map–Exact interpretation is post-hoc descriptive;"
            " no numerical attribution is implied."
        ),
        tag="E2 exact→exact; E3/E4 Parent→reduced | P = 9 | sensors = 12",
    )


FIGURES_V2 = {
    "fig01_network_and_reduction": f1_v2,
    "fig02_exactness_and_cost": f2_v2,
    "fig04_accuracy_by_truth_group": f4_v2,
    "fig05_candidate_density": f5_v2,
    "fig07_magnitude_error": f7_v2,
    "fig08_snr_accuracy": f8_v2,
    "fig09_sensor_count": f9_v2,
    "sfig01_site_accuracy": site_map_v2,
    "sfig02_distance_ecdf": distance_v2,
    "poster01_methodology": methodology_v2,
    "poster02_cost_accuracy": cost_accuracy_v2,
}
FIGURE_REGISTRIES = {"v1": FIGURES, "v2": FIGURES_V2}
V2_REPORT = tuple(k for k in FIGURES_V2 if not k.startswith("poster"))
V2_POSTER = ("poster01_methodology", "poster02_cost_accuracy", "fig05_candidate_density", "fig08_snr_accuracy", "sfig01_site_accuracy")


def historical_v2(e, profile="report", kind="shortlist"):
    """Explicit appendix lineage; no pooled comparison with the P178 study."""
    fig = v2_canvas(profile, 0.68)
    rows = []
    if kind == "shortlist":
        ax = fig.add_subplot()
        d = e["coverage"].query("partition == 'locked_test' and method == 'nearest_signature'").sort_values("k")
        method_line(ax, d, "mean_survey_length_m", "coverage", "linear_nearest_signature")
        for r in d[d.k.isin([1, 5, 10])].itertuples():
            ax.annotate(f"k = {int(r.k)}", (r.mean_survey_length_m, r.coverage * 100), xytext=(3, 6), textcoords="offset points")
        ax.set_xlabel("inspection-burden proxy (incident pipe length, m)")
        v2_percent(ax, "Shortlist coverage (%)")
        summary = e["coverage_summary"].query("method == 'nearest_signature'").iloc[0]
        states = e["coverage_states"].query("partition == 'locked_test'")
        n = f"{int(summary.n_trials)} retained locked-test trials; {int(states.usable.sum())} usable states; {
            e[('coverage_config')][('n_hydraulic_scenario_failures')]
        } recorded hydraulic scenario failures across all partitions"
        rows = d.to_dict("records")
        keys = ["coverage", "coverage_summary", "coverage_states", "coverage_config"]
        what = "The historical n45 shortlist curve shows coverage against incident pipe length"
        takeaway = "The retained shortlist operating sizes trade higher coverage for a larger inspection-burden proxy"
        uncertainty = "None retained for the curve; descriptive fractions, no new interval"
        title = "Historical n45 shortlist coverage"
        claims = ["H-002"]
    elif kind == "epanet":
        axes = fig.subplots(1, 2)
        nodes, pipes = e["epanet_nodes"], e["epanet_pipes"]
        for i, (d, x, y, label) in enumerate(
            [
                (nodes, -nodes.local_transformed_head_m, -nodes.epanet_source_referenced_head_m, "Source-referenced head drop (m)"),
                (pipes, pipes.local_transformed_flow_m3s * 1000, pipes.epanet_flow_m3s * 1000, "Signed pipe flow (L/s)"),
            ]
        ):
            ax = axes[i]
            lo = min(x.min(), y.min())
            hi = max(x.max(), y.max())
            ax.plot([lo, hi], [lo, hi], color=P4P["grey_navy"], linestyle=":")
            ax.scatter(x, y, color=P4P["mahina"], edgecolors=P4P["grey_navy"], marker="d", s=16)
            ax.set(xlabel=f"Local model\n{label}", ylabel=f"EPANET 2.2\n{label}")
            clean(ax, False)
            panel(ax, chr(97 + i), "Heads" if i == 0 else "Flows")
            rows += [dict(kind="node" if i == 0 else "pipe", local=a, epanet=b) for a, b in zip(x, y, strict=True)]
        n = "45 nodal heads; 61 signed pipe flows; deterministic matched baseline"
        keys = ["epanet_nodes", "epanet_pipes", "epanet_summary", "sensitivity_summary"]
        what = "Historical n45 nodal heads and pipe flows are compared with matched EPANET equations"
        takeaway = "The retained comparison supports equation-level hydraulic agreement under the matched assumptions"
        uncertainty = "None; deterministic matched-equation validation"
        title = "Historical n45 hydraulic agreement"
        claims = ["M-009"]
    else:
        axes = fig.subplots(1, 2)
        d = e["solver_contrasts"].query("estimand == 'solver_main_effect'")
        for i, (metric, factor, label) in enumerate(
            [
                ("within_2_hop", 100, "Change in within-2-hop\naccuracy (pp)"),
                ("p90_graph_distance", 1, "Change in 90th-percentile\nerror (hops)"),
            ]
        ):
            ax = axes[i]
            for j, dataset in enumerate(["n45_sensors12", "n60_sensors12"]):
                r = d[d.dataset.eq(dataset) & d.metric.eq(metric)].iloc[0]
                ax.hlines(j, r.ci_low * factor, r.ci_high * factor, color=P4P["grey_navy"])
                ax.scatter(r.estimate * factor, j, color=P4P["grey_navy"], marker="d" if j == 0 else "|", s=35)
                rows.append(
                    dict(
                        dataset=dataset,
                        metric=metric,
                        estimate=r.estimate * factor,
                        ci_low=r.ci_low * factor,
                        ci_high=r.ci_high * factor,
                        n_states=r.n_states,
                    )
                )
            ax.axvline(0, color=P4P["grey_navy"], linestyle=":")
            ax.set(yticks=[0, 1], yticklabels=["n45", "n60 companion"], xlabel=label, ylim=(-0.5, 1.5))
            clean(ax, False)
        n = "each dataset: 10 usable / 12 attempted locked-test states, 2 failed retained; n45 8,620 and n60 10,740 trials per arm"
        keys = [
            "solver_contrasts",
            "solver_protocol",
            "solver_ratification",
            "solver_n45_states",
            "solver_n60_states",
            "solver_n45_summary",
            "solver_n60_summary",
            "solver_n60_network",
            "solver_n45_config",
            "solver_n60_config",
        ]
        what = "Retained paired solver contrasts compare nearest-signature with NNLS/BVLS in historical network benchmarks"
        takeaway = "The observed solver contrasts favour nearest-signature on both tested networks"
        uncertainty = "Retained 95% whole-state clustered paired bootstrap CIs, B = 2,000; no new resampling; frozen pilot estimates"
        title = "Historical solver comparisons"
        claims = ["H-007", "H-008"]
    return v2_result(
        fig,
        rows,
        title,
        what,
        takeaway,
        keys,
        scope(
            "historical n45 benchmark (45 nodes, 44 candidates)" + ("; separate n60 companion" if kind == "solver" else ""),
            "same historical network(s)",
            (
                f"44 in n45; {sum(n['type'] != 'Reservoir' for n in e['solver_n60_network']['nodes'])} in the n60 companion"
                if kind == "solver"
                else "44 in n45"
            ),
            "12 sensors per historical benchmark",
            "historical study-specific states and sites",
            "historical retained configuration; separate from representation and density noise grids",
            n,
        ),
        uncertainty,
        "historical retained appendix evidence",
        claims,
        (
            "These historical rates are not combined with P = 178. Practical-effect thresholds for the solver "
            "pilot remain unratified. The historical saved-sensitivity cache reproduction gate fails; the matched"
            " freshly constructed sensitivity comparison does not upgrade that gate."
        ),
    )


def _historical_shortlist(e, profile="report"):
    return historical_v2(e, profile, "shortlist")


def _historical_epanet(e, profile="report"):
    return historical_v2(e, profile, "epanet")


def _historical_solver(e, profile="report"):
    return historical_v2(e, profile, "solver")


FIGURES_V2.update(
    {
        "sfig04_historical_shortlist": _historical_shortlist,
        "sfig05_historical_epanet": _historical_epanet,
        "sfig06_historical_solver": _historical_solver,
    }
)
V2_REPORT = tuple(k for k in FIGURES_V2 if not k.startswith("poster"))
for _key in [
    "coverage",
    "coverage_summary",
    "coverage_config",
    "coverage_states",
    "epanet_nodes",
    "epanet_pipes",
    "epanet_summary",
    "sensitivity_summary",
    "solver_contrasts",
    "solver_protocol",
    "solver_ratification",
    "solver_n45_states",
    "solver_n60_states",
    "solver_n45_summary",
    "solver_n60_summary",
]:
    V2_SOURCES[_key] = SOURCES[_key]


def lint_strings(text):
    import re

    banned = [
        r"\bdesigned\b",
        r"\boptimal\b",
        r"realistic noise",
        r"\blossless\b",
        r"error budget",
        r"% attributable",
        r"\bconfirms\b",
        r"\bproves\b",
    ]
    legacy = [r"Linear signature", r"Nonlinear hydraulic", r"\bCividis\b", r"Okabe", r"standard tolerance"]
    return [pattern for pattern in banned + legacy if re.search(pattern, text, re.I)]


def caption_lint(rendered):
    required = ["truth_network", "inversion_network", "candidate_pool", "sensors", "sites_states", "magnitudes_noise", "denominator"]
    problems = [key for key in required if not str(rendered["scope"].get(key, ""))]
    for key in ["uncertainty", "evidence_status"]:
        if not rendered.get(key):
            problems.append(key)
    import re

    opening = re.split(r"\.\s+", rendered["caption"], maxsplit=2)
    if len(opening) < 3:
        problems.append("two opening sentences")
    problems += lint_strings(rendered["caption"] + " " + rendered["title"] + " " + rendered["condition_tag"])
    return problems


def figure_text_qa(fig, profile):
    from matplotlib.text import Text

    fig.canvas.draw()
    renderer = fig.canvas.get_renderer()
    problems = []
    texts = []
    excluded = set()
    for ax in fig.axes:
        for axis in (ax.xaxis, ax.yaxis):
            drawn = {id(t) for tick in axis._update_ticks() for t in (tick.label1, tick.label2)} if ax.axison else set()
            for tick in axis.get_major_ticks() + axis.get_minor_ticks():
                for t in (tick.label1, tick.label2):
                    if id(t) not in drawn:
                        excluded.add(id(t))
            if not ax.axison:
                excluded.update([id(axis.label), id(axis.offsetText)])
    width, height = fig.canvas.get_width_height()
    for t in fig.findobj(Text):
        if id(t) in excluded or not t.get_visible() or not t.get_text().strip():
            continue
        # Suppressed shared-axis tick labels and out-of-range locator ticks are
        # excluded because they are not rendered within the axes viewport.
        bb = t.get_window_extent(renderer)
        if bb.x1 < 0 or bb.y1 < 0 or bb.x0 > width or bb.y0 > height:
            continue
        minimum = 18 if profile == "poster" else 8
        if t.get_fontsize() < minimum - 1e-6:
            problems.append(f"font {t.get_fontsize()}: {t.get_text()}")
        if bb.x0 < -2 or bb.y0 < -2 or bb.x1 > width + 2 or bb.y1 > height + 2:
            problems.append(f"clipped text: {t.get_text()}")
        problems += [f"wording: {x}" for x in lint_strings(t.get_text())]
        texts.append(dict(text=t.get_text(), font_pt=t.get_fontsize(), bounds_px=list(bb.bounds)))
    return dict(problems=problems, minimum_rendered_font_pt=min((t["font_pt"] for t in texts), default=None), texts=texts)


CVD_MATRICES = {
    "protanopia": np.array([[0.152286, 1.052583, -0.204868], [0.114503, 0.786281, 0.099216], [-0.003882, -0.048116, 1.051998]]),
    "deuteranopia": np.array([[0.367322, 0.860646, -0.227968], [0.280085, 0.672501, 0.047413], [-0.011820, 0.042940, 0.968881]]),
    "tritanopia_model": np.array([[1.255528, -0.076749, -0.178779], [-0.078411, 0.930809, 0.147602], [0.004733, 0.691367, 0.303900]]),
}
CVD_SOURCE = "https://raw.githubusercontent.com/colour-science/colour/develop/colour/blindness/datasets/machado2010.py"


def srgb_linear(rgb):
    a = np.asarray(rgb)
    return np.where(a <= 0.04045, a / 12.92, ((a + 0.055) / 1.055) ** 2.4)


def linear_srgb(rgb):
    a = np.clip(rgb, 0, 1)
    return np.where(a <= 0.0031308, 12.92 * a, 1.055 * a ** (1 / 2.4) - 0.055)


def rgb_lab(rgb):
    xyz = (
        srgb_linear(rgb)
        @ np.array([[0.4124564, 0.3575761, 0.1804375], [0.2126729, 0.7151522, 0.0721750], [0.0193339, 0.1191920, 0.9503041]]).T
    )
    normalized = xyz / np.array([0.95047, 1, 1.08883])
    delta = 6 / 29
    f = np.where(normalized > delta**3, np.cbrt(normalized), normalized / (3 * delta**2) + 4 / 29)
    return np.stack([116 * f[..., 1] - 16, 500 * (f[..., 0] - f[..., 1]), 200 * (f[..., 1] - f[..., 2])], axis=-1)


def colour_pairs_qa(png):
    """Measure actual rendered solid pixels, including adjacent blended tie fills.

    Numeric gates are intentionally absent: neither user nor guide supplies a
    ΔL*/ΔE threshold. No implicit acceptance criterion or palette exception.
    """
    from itertools import combinations

    from matplotlib.colors import to_rgb
    from PIL import Image

    pixels = np.asarray(Image.open(png).convert("RGB"))
    packed = pixels[..., 0].astype(np.uint32) * 65536 + pixels[..., 1].astype(np.uint32) * 256 + pixels[..., 2]
    unique = np.unique(packed)
    pixel_codes = set(unique.tolist())
    unique_rgb = np.column_stack([unique // 65536, (unique // 256) % 256, unique % 256]).astype(float)
    colors = {}
    for token, value in P4P.items():
        try:
            rgb = np.array(to_rgb(value))
        except (ValueError, TypeError):
            continue
        code = np.rint(rgb * 255).astype(int)
        if int(code @ np.array([65536, 256, 1])) in pixel_codes:
            colors[token] = rgb
    for method, s in STYLE.items():
        rgb = 0.1 * np.array(to_rgb(s["color"])) + 0.9
        if ((np.abs(unique_rgb - rgb * 255) <= 1).all(axis=-1)).any():
            colors[method + "_tie_fill"] = rgb
    # Adjacent quartiles of the ordered map are a resolution diagnostic, not
    # categorical identities. The continuous field also has explicit numerals.
    if "site_accuracy" in png.stem:
        for i, value in enumerate([0, 0.25, 0.5, 0.75, 1]):
            colors[f"map_quartile_{i}"] = np.array(sequential_blue()(float(value))[:3])
    pairs = []
    for a, b in combinations(colors, 2):
        A, B = colors[a], colors[b]
        record = dict(
            a=a,
            b=b,
            delta_L_star=float(abs(rgb_lab(A)[0] - rgb_lab(B)[0])),
            delta_E_ab_normal=float(np.linalg.norm(rgb_lab(A) - rgb_lab(B))),
        )
        for kind, matrix in CVD_MATRICES.items():
            sims = [linear_srgb(srgb_linear(c) @ matrix.T) for c in [A, B]]
            record[f"delta_E_ab_{kind}"] = float(np.linalg.norm(rgb_lab(sims[0]) - rgb_lab(sims[1])))
        pairs.append(record)
    return dict(
        metric="CIE 1976 ΔE*ab; D65; sRGB; Machado severity 1.0, clipped linear RGB",
        simulation_source=CVD_SOURCE,
        criterion=(
            "No numerical ΔL*/ΔE acceptance threshold supplied by user or FIGURE_GUIDE; measurements require review, no palette exception"
        ),
        pairs=pairs,
    )


def reconcile_claims(e, rendered):
    """Missing rows are pending; explicit mapped numeric disagreements hard-fail."""
    claims = rendered["claim_ids"]
    table = e.claims
    if table.empty or "claim_id" not in table:
        return dict(pending=claims, checked=[], status="pending: full claim table unavailable", row_count=len(table))
    available = set(table.claim_id.astype(str))
    pending = [k for k in claims if k not in available]
    checks = []
    # A reviewable schema for direct numeric reconciliation. General prose
    # claim schemas remain pending mapping rather than being claimed checked.
    mapped = {"figure_id", "source_field", "expected_value"}.issubset(table.columns)
    if mapped:
        rows = rendered["rows"]
        for r in table[table.claim_id.isin(claims)].to_dict("records"):
            field = r["source_field"]
            require(field in rows, f"Claim {r['claim_id']} field unavailable: {field}")
            selection = rows
            for key in ["estimator", "P", "metric", "kind"]:
                if key in r and pd.notna(r[key]) and key in selection:
                    selection = selection[selection[key].astype(str).eq(str(r[key]))]
            expected = float(r["expected_value"])
            actual = pd.to_numeric(selection[field], errors="coerce").dropna().to_numpy()
            require(
                len(actual) > 0 and np.allclose(actual, expected, atol=5e-7, rtol=0),
                f"Claim mismatch {r['claim_id']}: retained {actual.tolist()} vs claim {expected}",
            )
            checks.append(r["claim_id"])
    else:
        pending += [k for k in claims if k in available]
    return dict(
        pending=sorted(set(pending)),
        checked=checks,
        status="numeric reconciliation complete" if not pending else "pending IDs or numeric schema mapping",
        row_count=len(table),
    )


@dataclass
class FigurePackageV2(FigurePackage):
    """Explicit versioned export; v1 registry and finalise expectations unchanged."""

    registry_version: str = "v2"

    def __post_init__(self):
        require(self.registry_version == "v2", "Select the v2 registry explicitly")
        require(self.poster_width_mm == POSTER_WIDTH_MM, "Poster width must use POSTER_WIDTH_MM")
        self.path = self.path.resolve()
        allowed = (self.evidence.root / "results/final").resolve()
        require(self.path.is_relative_to(allowed), "v2 output must be inside results/final")
        require(self.path.name != "report_poster_figures_20261007", "Baseline package is immutable")
        marker = self.path / ".final_figure_package"
        if self.path.exists():
            require(marker.is_file() and marker.read_text() == "final_report_poster_v2\n", "Refusing foreign result package")
        else:
            self.path.mkdir(parents=True)
            marker.write_text("final_report_poster_v2\n")

    def export(self, stem, profile, rendered):
        require(stem in FIGURES_V2, "Unknown v2 figure")
        require(stem in (V2_POSTER if profile == "poster" else V2_REPORT), "Figure not selected for this surface")
        require(not caption_lint(rendered), f"Caption lint: {caption_lint(rendered)}")
        fig = rendered["figure"]
        if profile == "poster":
            fig.suptitle(rendered["title"], fontsize=22, weight="bold", color=P4P["navy"])
            fig.supxlabel(rendered["condition_tag"], fontsize=20, color=P4P["grey_navy"])
        qa = figure_text_qa(fig, profile)
        require(not qa["problems"], f"Rendered text QA {stem}: {qa['problems']}")
        reconciliation = reconcile_claims(self.evidence, rendered)
        directory = self.path / profile
        directory.mkdir(exist_ok=True)
        outputs = []
        for ext in ("pdf", "svg", "png"):
            path = directory / f"{stem}.{ext}"
            fig.savefig(path, **({"dpi": 350} if ext == "png" else {}))
            outputs.append(dict(path=path.relative_to(self.path).as_posix(), sha256=digest(path)))
        source = directory / f"{stem}.source.csv"
        rendered["rows"].to_csv(source, index=False)
        record = {k: v for k, v in rendered.items() if k not in ["figure", "rows", "source_keys"]}
        record.update(
            figure_id=stem,
            surface=profile,
            width_mm=fig.get_figwidth() * 25.4,
            height_mm=fig.get_figheight() * 25.4,
            sources=self.evidence.source_records(rendered["source_keys"]),
            outputs=outputs,
            plotted_source_csv=dict(path=source.relative_to(self.path).as_posix(), sha256=digest(source)),
            caption_placement="Below asset, in notebook/manuscript; report asset has panel headings only",
            font_family="DejaVu Sans",
            font_embedded_pdf="TrueType; verified by PDF font inventory at package QA",
            text_qa=qa,
            claim_reconciliation=reconciliation,
            colour_qa=colour_pairs_qa(directory / f"{stem}.png"),
            alt_text=rendered["caption"].split(". ", 2)[0] + ". " + rendered["condition_tag"],
            long_description=rendered["caption"],
        )
        caption = directory / f"{stem}.caption.json"
        record["caption_path"] = caption.relative_to(self.path).as_posix()
        caption.write_text(json.dumps(record, indent=2, ensure_ascii=False, default=_json_value) + "\n", encoding="utf-8")
        record["caption_sha256"] = digest(caption)
        self.records = [r for r in self.records if (r["figure_id"], r["surface"]) != (stem, profile)] + [record]
        return directory / f"{stem}.png"

    def finalise(self, notebook):
        import subprocess

        self.evidence.verify_unchanged()
        expected = {(k, "report") for k in V2_REPORT} | {(k, "poster") for k in V2_POSTER}
        require({(r["figure_id"], r["surface"]) for r in self.records} == expected, "Incomplete v2 exports")
        shared = []
        for stem in set(V2_REPORT) & set(V2_POSTER):
            records = [r for r in self.records if r["figure_id"] == stem]
            require(len({r["plotted_source_csv"]["sha256"] for r in records}) == 1, f"Report/poster data differ: {stem}")
            shared.append(stem)
        derived = []
        for key, item in self.evidence.derived.items():
            path = self.path / f"derived_{key}.csv"
            item["values"].to_csv(path, index=False)
            derived.append(
                dict(
                    kind="derived",
                    name=key,
                    path=path.name,
                    sha256=digest(path),
                    operation=item["operation"],
                    inputs=self.evidence.source_records(item["inputs"]),
                )
            )
        source = Path(__file__)
        commit = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=self.evidence.root, text=True).strip()
        pending = sorted(set(k for r in self.records for k in r["claim_reconciliation"]["pending"]))
        if self.evidence.claims.empty or "claim_id" not in self.evidence.claims or "P-013" not in set(self.evidence.claims.claim_id):
            pending = sorted(set(pending) | {"P-013"})
        manifest = dict(
            suite="final_report_poster_20261007_v2",
            registry_version="v2",
            commit=commit,
            config=dict(
                report_width_mm=REPORT_WIDTH_MM,
                POSTER_WIDTH_MM=POSTER_WIDTH_MM,
                style=STYLE,
                palette="FIGURE_GUIDE tokens only; blue tint to navy sequential ramp",
                font="DejaVu Sans; PDF TrueType",
                poster_minimum_ticks_pt=18,
                poster_minimum_labels_pt=20,
                report_minimum_text_pt=8,
            ),
            environment=dict(
                python=platform.python_version(),
                executable=sys.executable,
                platform=platform.platform(),
                numpy=np.__version__,
                pandas=pd.__version__,
                matplotlib=matplotlib.__version__,
            ),
            no_hydraulic_or_inverse_runs=True,
            no_training_or_bootstrap=True,
            retained_inputs_unchanged=True,
            generator=dict(path=source.relative_to(self.evidence.root).as_posix(), sha256=digest(source)),
            notebook=dict(path=notebook.relative_to(self.evidence.root).as_posix(), code_sha256=notebook_code_digest(notebook)),
            validation={
                **self.evidence.checks,
                "report_poster_shared_data": shared,
                "caption_and_string_lint": "passed for all displayed text and authored metadata; frozen source content is not rewritten",
            },
            sources=self.evidence.source_records(list(self.evidence.paths)),
            derived=derived,
            claim_table_row_count=len(self.evidence.claims),
            pending_claim_ids=pending,
            style_sheet_status="loaded" if self.evidence.style_sheet else "pending: supplied path unavailable",
            optional_F6=(
                "Existing paper F6 left unchanged: nonlinear rank-defined k=1 coverage differs from seeded point recovery; "
                "paired reviewed coverage/burden authority is pending"
            ),
            figure_records=self.records,
        )
        pd.DataFrame(
            [{k: r[k] for k in ["figure_id", "surface", "title", "status", "width_mm", "height_mm", "caption_path"]} for r in self.records]
        ).to_csv(self.path / "figure_index.csv", index=False)
        (self.path / "CAPTIONS.md").write_text(
            "# Figure captions\n\n" + "\n\n".join(f"### {r['surface']}/{r['figure_id']}\n\n{r['caption']}" for r in self.records) + "\n",
            encoding="utf-8",
        )
        manifest["package_artifacts"] = [
            dict(path=p.relative_to(self.path).as_posix(), sha256=digest(p))
            for p in sorted(self.path.rglob("*"))
            if p.is_file() and p.name != "manifest.json"
        ]
        for profile in [None, "report", "poster"]:
            path = self.path if profile is None else self.path / profile
            contents = (
                manifest
                if profile is None
                else {**manifest, "surface": profile, "figure_records": [r for r in self.records if r["surface"] == profile]}
            )
            (path / "manifest.json").write_text(
                json.dumps(contents, indent=2, ensure_ascii=False, default=_json_value) + "\n", encoding="utf-8"
            )
        return manifest

    def review_pdf(self):
        """Render the selected scene in its physical profile; retained data only."""
        target = self.path / "figure_review.pdf"
        with PdfPages(target) as pages:
            for r in self.records:
                rendered = FIGURES_V2[r["figure_id"]](self.evidence, r["surface"])
                fig = rendered["figure"]
                if r["surface"] == "poster":
                    fig.suptitle(rendered["title"], fontsize=22, weight="bold")
                    fig.supxlabel(rendered["condition_tag"], fontsize=20)
                pages.savefig(fig)
                plt.close(fig)
        return target

    def visual_qa(self):
        """Export whole-figure colour, grayscale and CVD review sheets and metrics."""
        import re

        from PIL import Image, ImageDraw

        directory = self.path / "qa"
        directory.mkdir(exist_ok=True)
        measurements = []
        font_inventory = []
        sheet_records = []
        for record in self.records:
            measurements += [dict(figure_id=record["figure_id"], surface=record["surface"], **p) for p in record["colour_qa"]["pairs"]]
            path = self.path / next(o["path"] for o in record["outputs"] if o["path"].endswith(".pdf"))
            content = path.read_bytes()
            fonts = sorted(set(x.decode("ascii") for x in re.findall(rb"/FontName /([^\s/]+)", content)))
            fontfile2 = len(re.findall(rb"/FontFile2 \d+ \d+ R", content))
            require(fonts and fontfile2 >= len(fonts), f"PDF font embedding unresolved: {path}")
            font_inventory.append(
                dict(figure_id=record["figure_id"], surface=record["surface"], font_names=fonts, embedded_truetype_programs=fontfile2)
            )
        for surface in ("report", "poster"):
            selected = [r for r in self.records if r["surface"] == surface]
            for start in range(0, len(selected), 4):
                batch = selected[start : start + 4]
                for mode in ["colour", "grayscale", *CVD_MATRICES]:
                    sheet = Image.new("RGB", (2000, 2800), "white")
                    draw = ImageDraw.Draw(sheet)
                    for i, r in enumerate(batch):
                        png = self.path / next(o["path"] for o in r["outputs"] if o["path"].endswith(".png"))
                        im = Image.open(png).convert("RGB")
                        im.thumbnail((960, 1300))
                        if mode == "grayscale":
                            rgb = np.asarray(im) / 255
                            y = srgb_linear(rgb) @ np.array([0.2126729, 0.7151522, 0.0721750])
                            gray = linear_srgb(np.repeat(y[..., None], 3, axis=-1))
                            im = Image.fromarray(np.rint(gray * 255).astype(np.uint8))
                        elif mode in CVD_MATRICES:
                            rgb = np.asarray(im) / 255
                            sim = linear_srgb(srgb_linear(rgb) @ CVD_MATRICES[mode].T)
                            im = Image.fromarray(np.rint(sim * 255).astype(np.uint8))
                        x = (i % 2) * 1000 + (1000 - im.width) // 2
                        y = (i // 2) * 1400 + 40
                        sheet.paste(im, (x, y))
                        draw.text(((i % 2) * 1000 + 15, (i // 2) * 1400 + 10), r["figure_id"] + " | " + mode, fill="black")
                    path = directory / f"{surface}_{start // 4:02d}_{mode}.jpg"
                    sheet.save(path, quality=92)
                    sheet_records.append(
                        dict(
                            path=path.relative_to(self.path).as_posix(),
                            sha256=digest(path),
                            figures=[r["figure_id"] for r in batch],
                            mode=mode,
                        )
                    )
        pd.DataFrame(measurements).to_csv(directory / "colour_pairs.csv", index=False)
        payload = dict(
            pdf_fonts=font_inventory,
            review_sheets=sheet_records,
            colour_metric="CIE 1976 ΔE*ab; Machado severity 1.0; D65 sRGB",
            numerical_colour_acceptance="No threshold supplied; metrics reported without changing palette or an acceptance criterion",
            manual_inspection="Review the exported sheets; inspection decisions are recorded separately after viewing",
        )
        (directory / "render_checks.json").write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        return payload


def _json_value(value):
    if isinstance(value, (np.integer, np.floating)):
        return value.item()
    if isinstance(value, np.bool_):
        return bool(value)
    if isinstance(value, Path):
        return str(value)
    raise TypeError(type(value).__name__)
