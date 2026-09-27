"""Render the approved wrap-up surfaces, reading every plotted value from files.

F-dens/F-zone: log-P, metric means and CIs, thin site curves. F-dens alone
carries fixed-nine references and retained markers with chain-percentile bars.
F-partition: Z accuracy and zone sizes. F-map: common 54-trial site comparison.
F-topk/F-dist: primary P178 shortlist and actual seeded-winner distance ECDF.
All surfaces are post-hoc descriptive, synthetic, with three state clusters.
"""
from __future__ import annotations

import argparse
import json
from dataclasses import dataclass
from pathlib import Path

import matplotlib
import numpy as np
import pandas as pd
from PIL import Image

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.collections import LineCollection  # noqa: E402
from matplotlib.lines import Line2D  # noqa: E402
from matplotlib.ticker import PercentFormatter, ScalarFormatter  # noqa: E402
from visual_reports.create_e1_e5_cross_study_figures import METHOD_LABELS, METHOD_STYLE  # noqa: E402
from visual_reports.p4p_figure_style import (  # noqa: E402
    P4P,
    P4P_SEQUENTIAL,
    apply_p4p_style,
    export_figure,
    finish_axis,
)

from representation_study.candidate_density.wrapup_density import (  # noqa: E402
    DEFAULT_OUT,
    METHODS,
    PARENT,
    POSTHOC,
    json_safe,
    rel,
    sha256,
    write_json,
)

STYLE = {method: {"colour": METHOD_STYLE[method][0], "marker": METHOD_STYLE[method][1], "label": METHOD_LABELS[method]}
         for method in METHODS}
METRIC_STYLE = {
    "top1": (P4P["navy"], "-", "Top-1"),
    "top3": (P4P["blue"], (0, (5, 1.5)), "Top-3"),
    "top5": (P4P["azure"], (0, (2, 1)), "Top-5"),
    "top10": (P4P["mahina"], (0, (6, 1.5, 1, 1.5)), "Top-10"),
    "within500": (P4P["grey_navy"], (0, (1, 1)), "Within 500 m"),
}
PROFILES = {"report": "paper", "slides": "presentation"}
CANVAS = {"report": (7.09, 4.7), "slides": (9.0, 4.7)}


@dataclass
class Evidence:
    tables: dict[str, pd.DataFrame]
    paths: dict[str, Path]


def load_evidence(out: Path, completion: Path | None = None) -> Evidence:
    paths = {name: out / filename for name, filename in {
        "curves": "curves.csv", "sites": "per_site_curves.csv", "chains": "chain_validation.csv",
        "partition_sizes": "partition_sizes.csv", "map": "site_map.csv", "shortlist": "shortlist_curve.csv",
        "distance": "distance_ecdf.csv", "thresholds": "distance_thresholds.csv",
    }.items()}
    paths.update(nodes=PARENT / "parent_nodes.csv", pipes=PARENT / "parent_pipes.csv")
    if completion is not None:
        paths["shortlist"] = completion / "shortlist_curve.csv"
    return Evidence({name: pd.read_csv(path) for name, path in paths.items()}, paths)


def metrics_for(surface: str):
    return ("top1", "within500") if surface == "slides" else tuple(METRIC_STYLE)


def axis_probability(axis, *, surface):
    axis.set_ylim(0, 1.025)
    axis.yaxis.set_major_formatter(PercentFormatter(1, decimals=0))
    finish_axis(axis, surface=PROFILES[surface], grid_axis="y")


def panel_density(axis, evidence: Evidence, *, surface: str, estimator: str, kind: str):
    curves = evidence.tables["curves"]
    curves = curves[(curves.estimator == estimator) & curves.magnitude_band.eq("headline")]
    sites = evidence.tables["sites"]
    sites = sites[(sites.estimator == estimator) & sites.magnitude_band.eq("headline") & sites.pool_type.eq(kind)]
    for metric in metrics_for(surface):
        colour, dash, label = METRIC_STYLE[metric]
        block = curves[curves.pool_type.eq(kind) & curves.metric.eq(metric)].sort_values("x")
        value = "high" if kind == "random177" else "value"
        for _, site in sites[sites.metric.eq(metric)].groupby("true_parent_node_id"):
            axis.plot(site.x, site[value], color=colour, linewidth=.35 if surface == "report" else .55,
                      alpha=.13, linestyle=dash, zorder=1)
        axis.fill_between(block.x, block[value + "_ci_low"], block[value + "_ci_high"],
                          color=colour, alpha=.09, linewidth=0, zorder=2)
        axis.fill_between(block.x, block.low, block.high, facecolor="none", edgecolor=colour,
                          hatch="///", alpha=.18, linewidth=0, zorder=2)
        axis.plot(block.x, block[value], color=colour, linestyle=dash,
                  linewidth=1.4 if surface == "report" else 2.2, label=label, zorder=3)
        if kind == "random177":
            reference = curves[curves.pool_type.eq("fixed9_random169") & curves.metric.eq(metric)].sort_values("x")
            axis.plot(reference.x, reference.high, color=colour, linewidth=.65 if surface == "report" else .9,
                      linestyle=dash, alpha=.55, zorder=2)
            retained = evidence.tables["chains"]
            retained = retained[(retained.estimator == estimator) & retained.metric.eq(metric)]
            axis.errorbar(retained.P, retained.retained_chain_mean,
                          yerr=[np.maximum(0, retained.retained_chain_mean - retained.chain_p5),
                                np.maximum(0, retained.chain_p95 - retained.retained_chain_mean)],
                          fmt=STYLE[estimator]["marker"], markersize=3.2 if surface == "report" else 6,
                          color=colour, markeredgecolor=P4P["navy"], markeredgewidth=.5,
                          capsize=2, linewidth=.65, zorder=4)
    axis.set_xscale("log")
    axis.set_xlim(1, 178)
    axis.set_xticks([1, 3, 9, 20, 45, 90, 178])
    axis.xaxis.set_major_formatter(ScalarFormatter())
    axis.set_xlabel("Candidate pool P")
    axis_probability(axis, surface=surface)


def panel_partition(axis, evidence: Evidence, *, surface: str, estimator: str):
    data = evidence.tables["curves"]
    data = data[data.pool_type.eq("partition_zone") & data.estimator.eq(estimator) & data.magnitude_band.eq("headline")]
    for metric in metrics_for(surface):
        colour, dash, label = METRIC_STYLE[metric]
        block = data[data.metric.eq(metric)].sort_values("x")
        axis.fill_between(block.x, block.value_ci_low, block.value_ci_high, color=colour, alpha=.09, linewidth=0)
        axis.plot(block.x, block.value, color=colour, linestyle=dash, marker=STYLE[estimator]["marker"],
                  markersize=3.5 if surface == "report" else 6, label=label)
    axis.set_xscale("log", base=2)
    axis.set_xticks(evidence.tables["partition_sizes"].Z)
    axis.xaxis.set_major_formatter(ScalarFormatter())
    axis.set_xlabel("Number of zones Z")
    axis_probability(axis, surface=surface)


def panel_map(axis, evidence: Evidence, *, surface: str, estimator: str):
    nodes = evidence.tables["nodes"].set_index("parent_node_id")
    pipes = evidence.tables["pipes"]
    segments = [[[nodes.loc[row.from_parent_node_id, "x_m"] / 1000, nodes.loc[row.from_parent_node_id, "y_m"] / 1000],
                 [nodes.loc[row.to_parent_node_id, "x_m"] / 1000, nodes.loc[row.to_parent_node_id, "y_m"] / 1000]]
                for row in pipes.itertuples()]
    axis.add_collection(LineCollection(segments, colors=P4P["pipe_grey"], linewidths=.4))
    data = evidence.tables["map"]
    data = data[data.estimator.eq(estimator)]
    for stratum, marker in (("O", "o"), ("R", "o"), ("D", "^"), ("S", "s")):
        block = data[data.stratum.eq(stratum)]
        xy = nodes.loc[block.node_id]
        axis.scatter(xy.x_m / 1000, xy.y_m / 1000, c=block.within500, cmap=P4P_SEQUENTIAL, vmin=0, vmax=1,
                     marker=marker, s=(35 if stratum == "O" else 19) if surface == "report" else (95 if stratum == "O" else 55),
                     edgecolor=P4P["navy"], linewidth=.9 if stratum == "O" else .5, zorder=3)
    axis.autoscale()
    axis.set_aspect("equal")
    axis.set_xlabel("East (km)" if surface == "slides" else "Projected east (km)")
    axis.set_ylabel("North (km)" if surface == "slides" else "Projected north (km)")
    x0, y0 = nodes.x_m.min() / 1000 + .15, nodes.y_m.min() / 1000 - .23
    axis.plot([x0, x0 + 1], [y0, y0], color=P4P["navy"], linewidth=2, zorder=4)
    axis.text(x0 + .5, y0 + .06, "1 km", ha="center", va="bottom",
              fontsize=7 if surface == "report" else 10, color=P4P["navy"])
    axis.set_ylim(bottom=y0 - .06)
    finish_axis(axis, surface=PROFILES[surface])


def panel_shortlist(axis, evidence: Evidence, *, surface: str):
    for estimator in METHODS:
        data = evidence.tables["shortlist"]
        block = data[data.estimator.eq(estimator)].sort_values("k")
        style = STYLE[estimator]
        axis.fill_between(block.k, block.value_ci_low, block.value_ci_high, color=style["colour"], alpha=.13)
        axis.fill_between(block.k, block.low, block.high, facecolor="none", edgecolor=style["colour"],
                          hatch="///", alpha=.3, linewidth=0)
        axis.plot(block.k, block.value, color=style["colour"], marker=style["marker"], label=style["label"])
    axis.set_xticks(evidence.tables["shortlist"].k.unique())
    axis.set_xlabel("Shortlist k at P=178")
    axis_probability(axis, surface=surface)


def panel_distance(axis, evidence: Evidence, *, surface: str):
    for estimator in METHODS:
        data = evidence.tables["distance"]
        block = data[data.estimator.eq(estimator)].sort_values("distance_m")
        style = STYLE[estimator]
        axis.fill_between(block.distance_m, block.ci_low, block.ci_high, color=style["colour"], alpha=.13, step="post")
        axis.step(block.distance_m, block.fraction, where="post", color=style["colour"], label=style["label"],
                  linestyle="-" if estimator == METHODS[0] else "--")
    axis.set_xlabel("Parent pipe-path error (m)")
    axis.set_xlim(left=0)
    axis_probability(axis, surface=surface)


def paired(evidence, surface, panel, **kwargs):
    figure, axes = plt.subplots(1, 2, figsize=CANVAS[surface], sharey=panel != panel_map)
    for axis, estimator, letter in zip(axes, METHODS, "ab", strict=True):
        panel(axis, evidence, surface=surface, estimator=estimator, **kwargs)
        label = STYLE[estimator]["label"] if surface == "report" else ("Linear" if estimator == METHODS[0] else "Nonlinear")
        axis.set_title(f"({letter}) {label}", color=P4P["navy"], loc="left")
    if panel != panel_map:
        axes[0].set_ylabel("Accuracy")
    return figure, axes


def build_density(evidence, surface):
    return paired(evidence, surface, panel_density, kind="random177")


def build_zone(evidence, surface):
    return paired(evidence, surface, panel_density, kind="nearest_zone")


def build_partition(evidence, surface):
    return paired(evidence, surface, panel_partition)


def build_map(evidence, surface):
    figure, axes = paired(evidence, surface, panel_map)
    scalar = plt.cm.ScalarMappable(norm=plt.Normalize(0, 1), cmap=P4P_SEQUENTIAL)
    cax = figure.add_axes([.865 if surface == "slides" else .89, .38, .018, .42])
    colourbar = figure.colorbar(scalar, cax=cax)
    colourbar.set_label("Within 500 m", fontsize=12 if surface == "slides" else 9)
    colourbar.ax.yaxis.set_major_formatter(PercentFormatter(1, decimals=0))
    return figure, axes


def build_single(evidence, surface, panel):
    figure, axis = plt.subplots(figsize=CANVAS[surface])
    panel(axis, evidence, surface=surface)
    axis.set_ylabel("Coverage" if panel == panel_shortlist else "Fraction within error")
    return figure, [axis]


SURFACE_BUILDERS = {surface: {
    "F_dens": build_density, "F_zone": build_zone, "F_partition": build_partition, "F_map": build_map,
    "F_topk": lambda evidence, surface: build_single(evidence, surface, panel_shortlist),
    "F_dist": lambda evidence, surface: build_single(evidence, surface, panel_distance),
} for surface in PROFILES}

CAPTIONS = {
    "F_dens": "Post-hoc descriptive random pools contain truth plus P-1 uniformly sampled candidates from 177. "
              "Bold means use the optimistic tie endpoint; hatching spans the pessimistic and optimistic tie means. "
              "Shading is a 95% hierarchical bootstrap CI for the displayed mean. Thin site curves retain all nine truths. "
              "The thin fixed-nine analytic reference and retained markers use nine fixed truths plus P-9 from 169. "
              "Marker bars at P20/45/90 are 5th–95th chain percentiles, not CIs; P9 is a fixed pool. "
              "Markers are attached to that reference, not the 177-candidate curve.",
    "F_zone": "Post-hoc descriptive nearest-zone pools contain truth plus its P-1 nearest candidates by Parent pipe-path "
              "distance, ties by node ID. This truth-centred pool is a hard case, not an operational estimator. Bold means "
              "replay retained seeded winners and ranks; thin lines are site means, shading 95% hierarchical bootstrap CIs, "
              "and hatching the truth-rank tie envelope.",
    "F_partition": "Post-hoc descriptive partition zones are average-linkage clusters of all 178 candidates on Parent "
                   "pipe-path distance, cut into exactly 2/4/8/16/32 zones. The pool is the zone containing truth. "
                   "Clustering and sorted-node tie order were fixed before scoring. Means replay stored-score selection; "
                   "shading is 95% hierarchical bootstrap uncertainty. Zone-size ranges are retained in partition_sizes.csv.",
    "F_map": "Post-hoc descriptive site map on projected Parent geometry. Colour is P178 within-500 m accuracy, with the "
             "same 54 trials per site and estimator: three states, three headline magnitudes, six noise conditions, "
             "replicate 0 at noisy levels. Large circles are the primary nine; smaller circles retained follow-up truths; "
             "triangles pruned dead ends; squares series interiors. Removed truths are scored by physical distance.",
    "F_topk": "Post-hoc descriptive P178 shortlist coverage uses retained truth ranks at k=1..20. "
              "Coverage at k=1 is a rank quantity and can differ from seeded point top-1 under ties. "
              "Hatching shows tie-interval endpoints; shading 95% hierarchical bootstrap CIs.",
    "F_dist": "Post-hoc descriptive P178 empirical CDF of the actual seeded point-winner error on the Parent pipe graph. "
              "Every attempted trial remains in the denominator; failed winners would stay beyond every finite threshold. "
              "Shading is a 95% hierarchical bootstrap CI.",
}


def build_manifest(out: Path, evidence: Evidence, records: list[dict]):
    analysis = json.loads((out / "manifest.json").read_text(encoding="utf-8"))
    return {"evidence_status": POSTHOC, "analysis_manifest_sha256": sha256(out / "manifest.json"),
            "analysis_plan_sha256": analysis["analysis_plan_sha256"], "code_commit": analysis["code_commit"],
            "environment": analysis["environment"], "bootstrap": analysis["bootstrap"],
            "runtime_citable": False, "STYLE": STYLE, "metric_style": json_safe(METRIC_STYLE),
            "source_sha256": {rel(path): sha256(path) for path in evidence.paths.values()},
            "generator": {"path": rel(Path(__file__)), "sha256": sha256(Path(__file__))}, "figures": records}


def render(out: Path, completion: Path | None = None, directory: str = "figures"):
    evidence = load_evidence(out, completion)
    destination = completion or out
    figure_dir = destination / directory
    figure_dir.mkdir()
    records = []
    for surface, builders in SURFACE_BUILDERS.items():
        surface_dir = figure_dir / surface
        surface_dir.mkdir()
        apply_p4p_style(PROFILES[surface])
        for figure_id, builder in builders.items():
            figure, axes = builder(evidence, surface)
            if figure_id != "F_map":
                handles, labels = axes[0].get_legend_handles_labels()
                if figure_id == "F_dens":
                    handles.append(Line2D([], [], color=P4P["grey_navy"], marker="o", linewidth=.6))
                    labels.append("Fixed-nine / chains" if surface == "slides" else "Fixed-nine reference / retained chains")
                figure.legend(handles, labels, loc="lower center", bbox_to_anchor=(.5, .07),
                              ncol=3 if figure_id == "F_dens" else 2 if surface == "slides" else 3,
                              fontsize=11 if surface == "slides" else 7.8, frameon=False)
            else:
                handles = [Line2D([], [], marker=marker, markerfacecolor="white", markeredgecolor=P4P["navy"],
                                  linestyle="none", label=label) for marker, label in
                           (("o", "Retained truth"), ("^", "Pruned truth"), ("s", "Series truth"))]
                figure.legend(handles=handles, loc="lower center", bbox_to_anchor=(.5, .07), ncol=3, frameon=False)
            footer = "Post-hoc descriptive · synthetic · 3 states · headline 5/10/20%"
            if figure_id == "F_dens":
                footer += "\nRetained marker bars: chain percentiles, not CIs"
            elif figure_id == "F_zone":
                footer += "\nTruth-centred nearest pool: hard case"
            elif figure_id == "F_map":
                footer += "\n54 matched trials per site and estimator"
            else:
                footer += "\n95% hierarchical bootstrap; 2,000 resamples"
            figure.text(.5, .015, footer, ha="center", va="bottom", color=P4P["grey_navy"],
                        fontsize=7.5 if surface == "report" else 10)
            if figure_id != "F_map":
                figure.subplots_adjust(left=.13 if surface == "slides" else .09,
                                       right=.96 if surface == "slides" else .98, top=.88 if surface == "slides" else .91,
                                       bottom=.36 if surface == "slides" else .28, wspace=.17)
            else:
                figure.subplots_adjust(left=.10 if surface == "slides" else .09,
                                       right=.81 if surface == "slides" else .84, top=.88 if surface == "slides" else .91,
                                       bottom=.33 if surface == "slides" else .28, wspace=.38)
            outputs = export_figure(figure, surface_dir / f"{figure_id}_{surface}", surface=PROFILES[surface],
                                    expected_canvas=CANVAS[surface] if surface == "slides" else None)
            caption = CAPTIONS[figure_id]
            if figure_id == "F_partition":
                caption += " Zone sizes (Z: mean, min-max): " + "; ".join(
                    f"{r.Z}: {r.mean_zone_size:g}, {r.min_zone_size}-{r.max_zone_size}"
                    for r in evidence.tables["partition_sizes"].itertuples()) + "."
            output_records = []
            for path in outputs:
                item = {"path": rel(path), "sha256": sha256(path), "format": path.suffix[1:]}
                if path.suffix == ".png":
                    with Image.open(path) as raster:
                        item.update(pixel_dimensions=list(raster.size), dpi=300 if surface == "slides" else 350)
                        item["exported_bbox_inches"] = [s / item["dpi"] for s in raster.size]
                output_records.append(item)
            record = {"figure_id": figure_id, "surface": surface, "caption": caption,
                      "evidence_status": POSTHOC, "alt_text": CAPTIONS[figure_id],
                      "denominators": {"attempted": 2430 if figure_id == "F_map" else 1296,
                                       "valid": 2430 if figure_id == "F_map" else 1296, "failed": 0,
                                       "scope": "per estimator; map 54 per site across 45 sites",
                                       "independent_unit": "three states, nine truth sites; map 45 sites"},
                      "uncertainty": {"method": "hierarchical bootstrap", "B": 2000, "seed": 20260802,
                                      "clustering": "state -> case -> (sigma, replicate)",
                                      "retained_marker_bars": "chain p5-p95 percentiles, not CIs"},
                      "layout_contract": {"nominal_figure_inches": CANVAS[surface],
                                          "placement_scale": 1.0 if surface == "slides" else None},
                      "manual_values_used": False, "status": "candidate for report/deck embedding",
                      "outputs": output_records}
            write_json(surface_dir / f"{figure_id}_{surface}.json", record)
            records.append(record)
            plt.close(figure)
        manifest = build_manifest(out, evidence, [r for r in records if r["surface"] == surface])
        manifest.update(surface=PROFILES[surface], no_rerun_of_locked_tests=True,
                        no_modification_of_retained_evidence=True,
                        design_contract={"dpi_png": 300 if surface == "slides" else 350,
                                         "bbox_policy": "exact_canvas" if surface == "slides" else "tight_with_0.06_in_pad"})
        write_json(surface_dir / "manifest.json", manifest)
    print(f"Rendered {len(records)} surfaces in {figure_dir}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT)
    parser.add_argument("--completion", type=Path, help="New completion package supplying A3 and receiving the figure suite")
    parser.add_argument("--figure-directory", default="figures", help="New named subdirectory; existing suites are never overwritten")
    args = parser.parse_args()
    render(args.out.resolve(), args.completion.resolve() if args.completion else None, args.figure_directory)
