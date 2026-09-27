"""Review surfaces: true zone sizes and sensor count/placement qualification."""
from __future__ import annotations

import json
from pathlib import Path

import matplotlib
import pandas as pd

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.lines import Line2D  # noqa: E402
from matplotlib.ticker import PercentFormatter, ScalarFormatter  # noqa: E402
from visual_reports.p4p_figure_style import P4P, apply_p4p_style, export_figure, finish_axis  # noqa: E402

from representation_study.candidate_density.wrapup_density import METHODS, METRICS, rel, sha256, write_json  # noqa: E402
from representation_study.candidate_density.wrapup_figures import METRIC_STYLE, STYLE  # noqa: E402
from representation_study.candidate_density.wrapup_review import OUT, SENSORS  # noqa: E402

ZONE_STYLE = {2: (P4P["navy"], "o"), 4: (P4P["blue"], "s"), 8: (P4P["azure"], "^"),
              16: (P4P["mahina"], "D"), 32: (P4P["grey_navy"], "v")}


def panel_zone_size(axis, evidence, *, surface, estimator, metric):
    data = evidence[(evidence.estimator == estimator) & evidence.metric.eq(metric)]
    for z, block in data.groupby("Z"):
        colour, marker = ZONE_STYLE[z]
        block = block.sort_values("zone_size")
        axis.fill_between(block.zone_size, block.low_ci_low, block.high_ci_high, color=colour, alpha=.045, linewidth=0)
        axis.fill_between(block.zone_size, block.low, block.high, facecolor="none", edgecolor=colour,
                          hatch="///", alpha=.25, linewidth=0)
        for end, dash in (("low", "-"), ("high", "--")):
            axis.plot(block.zone_size, block[end], color=colour, linestyle=dash, marker=marker,
                      markersize=2.5, linewidth=.8)
    axis.set_ylim(0, 1.025)
    axis.yaxis.set_major_formatter(PercentFormatter(1, decimals=0))
    axis.set_xscale("log")
    axis.set_xlim(1, 178)
    axis.set_xticks([1, 3, 8, 20, 50, 178])
    axis.xaxis.set_major_formatter(ScalarFormatter())
    finish_axis(axis, surface=surface, grid_axis="y")


def panel_sensor(axis, evidence, *, surface):
    metrics = ("top1", "within500") if surface == "presentation" else METRICS
    for metric in metrics:
        colour, _, label = METRIC_STYLE[metric]
        means = evidence["summary"][evidence["summary"].metric.eq(metric)].sort_values("sensor_count")
        subsets = evidence["subsets"][evidence["subsets"].metric.eq(metric)]
        axis.fill_between(means.sensor_count, means.low_ci_low, means.high_ci_high, color=colour, alpha=.06, linewidth=0)
        axis.fill_between(means.sensor_count, means.low, means.high, facecolor="none", edgecolor=colour,
                          hatch="///", alpha=.22, linewidth=0)
        axis.plot(means.sensor_count, means.low, color=colour, linestyle="-", label=label)
        axis.plot(means.sensor_count, means.high, color=colour, linestyle="--")
        axis.vlines(subsets.sensor_count, subsets.low, subsets.high, color=colour, alpha=.3, linewidth=.7)
    axis.set_ylim(0, 1.025)
    axis.yaxis.set_major_formatter(PercentFormatter(1, decimals=0))
    axis.set_xticks([3, 6, 9, 12])
    axis.set_xlim(2.5, 12.5)
    axis.set_xlabel("Number of sensors")
    axis.set_ylabel("Accuracy interval")
    finish_axis(axis, surface=surface, grid_axis="y")


def build_zone(evidence, surface):
    figure, axes = plt.subplots(5, 2, figsize=(7.09, 9.8), sharex=True, sharey=True)
    for i, metric in enumerate(METRICS):
        for j, method in enumerate(METHODS):
            panel_zone_size(axes[i, j], evidence, surface=surface, estimator=method, metric=metric)
            if i == 0:
                axes[i, j].set_title(STYLE[method]["label"], loc="left")
            if j == 0:
                axes[i, j].set_ylabel(METRIC_STYLE[metric][2])
    for axis in axes[-1]:
        axis.set_xlabel("Truth's actual zone size")
    handles = [Line2D([], [], color=c, marker=m, linewidth=1, label=f"Z={z}") for z, (c, m) in ZONE_STYLE.items()]
    figure.legend(handles=handles, ncol=5, loc="lower center", bbox_to_anchor=(.5, .035), frameon=False)
    figure.text(.5, .01, "Post-hoc descriptive; three states; no singleton-truth trials\n"
                "Hatching: tie endpoints; pale shading: endpoint bootstrap CI envelope", ha="center", fontsize=7)
    figure.subplots_adjust(left=.10, right=.98, top=.95, bottom=.11, hspace=.13, wspace=.14)
    return figure


def build_sensor(evidence, surface):
    canvas = (9, 4.7) if surface == "presentation" else (7.09, 4.7)
    figure, axis = plt.subplots(figsize=canvas)
    panel_sensor(axis, evidence, surface=surface)
    figure.legend(*axis.get_legend_handles_labels(), loc="lower center", bbox_to_anchor=(.5, .11),
                  ncol=2 if surface == "presentation" else 3, frameon=False)
    figure.text(.5, .015, "12: designed placement; 9/6/3: random subsets\n"
                "12-to-9 mixes count and placement; tie intervals with conditional bootstrap CIs",
                ha="center", fontsize=10 if surface == "presentation" else 7.5, color=P4P["grey_navy"])
    figure.subplots_adjust(left=.13 if surface == "presentation" else .09, right=.97, top=.95, bottom=.36)
    return figure


SURFACE_BUILDERS = {"paper": {"F_zone_size": build_zone, "F_sensor_review": build_sensor},
                    "presentation": {"F_sensor_review": build_sensor}}


def build_manifest(out, surface, records, sources):
    return {"surface": surface, "evidence_status": "post-hoc descriptive", "STYLE": STYLE,
            "source_sha256": {rel(p): sha256(p) for p in sources},
            "generator": {"path": rel(Path(__file__)), "sha256": sha256(Path(__file__))},
            "analysis_manifest_sha256": sha256(out / "manifest.json"),
            "uncertainty": "2000 hierarchical resamples, seed20260802, state/case/(sigma,replicate); separate endpoint CIs",
            "manual_values_used": False, "clustering_changed": False, "new_inference": False,
            "figures": records}


def render(out=OUT):
    sources = [out / "zone_size_accuracy.csv", SENSORS / "summary.csv", SENSORS / "trial_rows.csv"]
    trial_rows = pd.read_csv(sources[-1])
    subset_rows = []
    for (count, subset), block in trial_rows.groupby(["sensor_count", "subset"]):
        for metric in METRICS:
            subset_rows.append({"sensor_count": count, "subset": subset, "metric": metric,
                                "low": block[f"{metric}_low"].mean(), "high": block[f"{metric}_high"].mean()})
    subset_path = out / "sensor_subset_tie_endpoints.csv"
    pd.DataFrame(subset_rows).to_csv(subset_path, index=False)
    evidence = {"zone": pd.read_csv(sources[0]), "summary": pd.read_csv(sources[1]), "subsets": pd.read_csv(subset_path)}
    sources.append(subset_path)
    directory = out / "figures"
    directory.mkdir()
    for surface, builders in SURFACE_BUILDERS.items():
        apply_p4p_style(surface)
        records = []
        for figure_id, builder in builders.items():
            figure = builder(evidence["zone"] if figure_id == "F_zone_size" else evidence, surface)
            outputs = export_figure(figure, directory / surface / figure_id, surface=surface,
                                    expected_canvas=(9, 4.7) if surface == "presentation" else None)
            caption = ("Unchanged average-linkage partitions; each point conditions on actual truth-zone size separately "
                       "within Z, avoiding duplicate trials pooled across Z. All five metrics, both estimators. "
                       "There are no singleton-truth trials; exclusion changes nothing. Solid/dashed lines bound tie "
                       "intervals; pale shading spans endpoint bootstrap CIs, not chain percentiles." if figure_id == "F_zone_size" else
                       json.loads((out / "sensor_caption_addendum.json").read_text())["caption_addendum"]
                       + " Accuracy is reported as tie intervals; vertical thin segments show each subset's interval. "
                       "Shading spans separate endpoint hierarchical CIs, conditional on the five sampled subsets.")
            records.append({"figure_id": figure_id, "caption": caption,
                            "denominators": "zone-size conditional counts in zone_size_accuracy.csv; sensor243/subset, 3888 total",
                            "outputs": [{"path": rel(p), "sha256": sha256(p)} for p in outputs]})
            plt.close(figure)
        write_json(directory / surface / "manifest.json", build_manifest(out, surface, records, sources))


if __name__ == "__main__":
    render()
