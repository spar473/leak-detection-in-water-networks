"""Build figures and tables only from retained closure-workstream evidence."""

from __future__ import annotations

import json
import sys
from collections.abc import Callable
from pathlib import Path
from typing import Any

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

REPOSITORY_ROOT = Path(__file__).resolve().parents[1]
if str(REPOSITORY_ROOT) not in sys.path:
    sys.path.insert(0, str(REPOSITORY_ROOT))

from scripts.epanet_large_network_closure import (  # noqa: E402
    DEFAULT_OUTPUT,
    atomic_write_csv,
    atomic_write_json,
    atomic_write_text,
    repository_relative,
    utc_now,
)

ENGINE_ORDER = ["local_zero_start", "local_flow_initialised", "epanet_matched"]
ENGINE_LABEL = {
    "local_zero_start": "Local: zero start",
    "local_flow_initialised": "Local: flow start",
    "epanet_matched": "EPANET matched",
}
COLOURS = ["#0072B2", "#D55E00", "#009E73", "#CC79A7"]
MARKERS = ["o", "s", "^", "D"]
LINESTYLES = ["-", "--", "-.", ":"]
PAPER_SIZE = (6.7, 4.2)
REPORT_SIZE = (7.5, 4.8)
PRESENTATION_SIZE = (11.0, 6.0)
DPI = 320


def _style() -> dict[str, Any]:
    return {
        "font.size": 9,
        "axes.labelsize": 9,
        "axes.titlesize": 11,
        "legend.fontsize": 8,
        "lines.linewidth": 1.6,
        "lines.markersize": 5.5,
        "axes.spines.top": False,
        "axes.spines.right": False,
        "axes.grid": True,
        "axes.axisbelow": True,
        "grid.alpha": 0.22,
        "grid.linewidth": 0.6,
        "savefig.dpi": DPI,
    }


def _read(output: Path, relative: str) -> pd.DataFrame:
    path = output / relative
    return pd.read_csv(path, keep_default_na=False) if path.exists() else pd.DataFrame()


def _save_source(
    output: Path,
    stem: str,
    data: pd.DataFrame,
    *,
    purpose: str,
    sources: list[str],
    filters: str,
    denominators: str,
    metric: str,
    units: str,
    outputs: list[str],
    status: str,
    reason: str = "",
) -> None:
    if len(data.columns):
        atomic_write_csv(output / "figures/source_data" / f"{stem}.csv", data)
    atomic_write_json(
        output / "figures/source_data" / f"{stem}_metadata.json",
        {
            "canonical_stem": stem,
            "purpose": purpose,
            "source_files": sources,
            "filters": filters,
            "denominators": denominators,
            "metric_definition": metric,
            "units": units,
            "generated_at_utc": utc_now(),
            "builder": "scripts/build_epanet_large_network_closure_figures.py",
            "output_files": outputs,
            "completion_status": status,
            "reason": reason,
        },
    )


def _save_variants(output: Path, stem: str, draw: Callable[[plt.Axes], None], title: str) -> list[str]:
    paths: list[str] = []
    variants = (
        ("paper", PAPER_SIZE, None, ("svg", "pdf", "png")),
        ("report", REPORT_SIZE, title, ("png",)),
        ("presentation", PRESENTATION_SIZE, title, ("png",)),
    )
    with plt.rc_context(_style()):
        for variant, size, variant_title, formats in variants:
            figure, axis = plt.subplots(figsize=size)
            draw(axis)
            if variant_title:
                axis.set_title(variant_title)
            figure.tight_layout()
            for extension in formats:
                path = output / "figures" / variant / f"{stem}.{extension}"
                figure.savefig(path, bbox_inches="tight", dpi=DPI)
                paths.append(repository_relative(path))
            plt.close(figure)
    return paths


def _grouped_bars(axis: plt.Axes, frame: pd.DataFrame, metric: str, ylabel: str) -> None:
    sizes = sorted(frame["network_size"].astype(int).unique())
    engines = [engine for engine in ENGINE_ORDER if engine in set(frame["engine"])]
    x = np.arange(len(sizes), dtype=float)
    width = 0.8 / max(len(engines), 1)
    for index, engine in enumerate(engines):
        subset = frame[frame["engine"] == engine].set_index("network_size")
        values = [float(subset.loc[size, metric]) if size in subset.index else np.nan for size in sizes]
        axis.bar(
            x + (index - (len(engines) - 1) / 2) * width,
            values,
            width,
            label=ENGINE_LABEL[engine],
            color=COLOURS[index],
            edgecolor="black",
            linewidth=0.5,
            hatch=("", "//", "xx")[index % 3],
        )
    axis.set_xticks(x, [f"n{size}" for size in sizes])
    axis.set_xlabel("Network size")
    axis.set_ylabel(ylabel)
    axis.set_ylim(0, 1.05)
    axis.legend(frameon=False)


def _line_by_engine(axis: plt.Axes, frame: pd.DataFrame, metric: str, ylabel: str, log: bool = False) -> None:
    for index, engine in enumerate(ENGINE_ORDER):
        subset = frame[frame["engine"] == engine].sort_values("network_size")
        if subset.empty:
            continue
        axis.plot(
            subset["network_size"], subset[metric], label=ENGINE_LABEL[engine],
            color=COLOURS[index], marker=MARKERS[index], linestyle=LINESTYLES[index],
        )
    axis.set_xlabel("Network size (junctions)")
    axis.set_ylabel(ylabel)
    if log:
        axis.set_yscale("log")
    axis.legend(frameon=False)


def build_figures(output: Path = DEFAULT_OUTPUT) -> dict[str, str]:
    """Generate supported figures and explicit skipped statuses from saved evidence."""

    output = output.resolve()
    manifest_path = output / "config/figure_manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    entries = {item["canonical_stem"]: item for item in manifest["figures"]}
    statuses: dict[str, str] = {}

    def complete(
        stem: str,
        data: pd.DataFrame,
        draw: Callable[[plt.Axes], None],
        *,
        title: str,
        sources: list[str],
        filters: str,
        denominators: str,
        metric: str,
        units: str,
    ) -> None:
        if data.empty:
            skip(stem, "Required evidence has no eligible rows", sources)
            return
        outputs = _save_variants(output, stem, draw, title)
        _save_source(
            output, stem, data, purpose=entries[stem]["scientific_question"], sources=sources,
            filters=filters, denominators=denominators, metric=metric, units=units,
            outputs=outputs, status="preliminary_pilot_complete",
        )
        entries[stem].update(
            {
                "source_table": f"figures/source_data/{stem}.csv",
                "required_columns": list(data.columns),
                "output_variants": outputs,
                "completion_status": "preliminary_pilot_complete",
                "reason": "",
            }
        )
        statuses[stem] = "preliminary_pilot_complete"

    def skip(stem: str, reason: str, sources: list[str]) -> None:
        _save_source(
            output, stem, pd.DataFrame(), purpose=entries[stem]["scientific_question"], sources=sources,
            filters="none", denominators="no eligible plotted rows", metric="not computed", units="not applicable",
            outputs=[], status="skipped_insufficient_evidence", reason=reason,
        )
        entries[stem].update(
            {"source_table": "", "required_columns": [], "output_variants": [],
             "completion_status": "skipped_insufficient_evidence", "reason": reason}
        )
        statuses[stem] = "skipped_insufficient_evidence"

    size = _read(output, "summaries/size_level_summary.csv")
    if not size.empty:
        completion = size[[
            "network_size", "engine", "network_count", "baseline_completion_rate",
            "sensitivity_column_completion_rate", "complete_matrix_rate",
        ]].copy()

        def draw_completion(axis: plt.Axes) -> None:
            for index, engine in enumerate(ENGINE_ORDER):
                subset = completion[completion["engine"] == engine].sort_values("network_size")
                if subset.empty:
                    continue
                for metric_index, (metric_name, metric_label) in enumerate(
                    (("baseline_completion_rate", "baseline"), ("sensitivity_column_completion_rate", "columns"))
                ):
                    axis.plot(
                        subset["network_size"], subset[metric_name],
                        label=f"{ENGINE_LABEL[engine]} — {metric_label}", color=COLOURS[index],
                        marker=MARKERS[index], linestyle=LINESTYLES[metric_index],
                    )
            axis.set_xlabel("Network size (junctions)")
            axis.set_ylabel("Completion rate (fraction)")
            axis.set_ylim(0, 1.05)
            axis.legend(frameon=False, ncols=2)

        complete(
            "figure_01_hydraulic_completion_by_network_size", completion,
            draw_completion,
            title="Hydraulic perturbation completion by network size", sources=["summaries/size_level_summary.csv"],
            filters="all executed networks and engines", denominators="declared attempted perturbation columns",
            metric="successful perturbation columns / attempted columns", units="fraction",
        )
        complete(
            "figure_02_complete_sensitivity_matrix_rate", completion,
            lambda ax: _grouped_bars(ax, completion, "complete_matrix_rate", "Complete sensitivity matrices (fraction)"),
            title="Complete sensitivity-matrix rate", sources=["summaries/size_level_summary.csv"],
            filters="all executed networks and engines", denominators="executed network-engine matrices",
            metric="complete matrices / attempted matrices", units="fraction",
        )
        runtime = size[[
            "network_size", "engine", "network_count", "median_baseline_runtime_seconds",
            "median_matrix_runtime_seconds",
        ]].copy()
        complete(
            "figure_03_solver_runtime_by_network_size", runtime,
            lambda ax: _line_by_engine(ax, runtime, "median_matrix_runtime_seconds", "Median perturbation runtime (s)", True),
            title="Sensitivity-generation runtime scaling", sources=["summaries/size_level_summary.csv"],
            filters="all executed network-engine attempts", denominators="network count shown in source data",
            metric="median of summed perturbation runtimes per network", units="seconds (log scale)",
        )
    else:
        for stem in list(entries)[:3]:
            skip(stem, "Run synthesize after hydraulic stages", ["summaries/size_level_summary.csv"])

    comparison = _read(output, "hydraulics/solver_comparison.csv")
    external = comparison[
        comparison.get("reference_engine", pd.Series(dtype=str)).eq("epanet_matched")
        & comparison.get("hydraulic_comparison_available", pd.Series(dtype=str)).astype(str).str.lower().eq("true")
    ].copy()
    if not external.empty:
        complete(
            "figure_04_epanet_local_head_agreement", external,
            lambda ax: _line_by_engine(
                ax,
                external.rename(columns={"comparison_engine": "engine"}),
                "head_normalised_mae", "Head normalised MAE", True,
            ),
            title="EPANET–local baseline head agreement", sources=["hydraulics/solver_comparison.csv"],
            filters="reference_engine = epanet_matched; common retained cases", denominators="common network-engine pairs",
            metric="mean absolute source-referenced head error / maximum EPANET head magnitude", units="dimensionless (log scale)",
        )
        matrix_external = external[external["matrix_comparison_available"].astype(str).str.lower().eq("true")].copy()
        complete(
            "figure_05_sensitivity_matrix_frobenius_error", matrix_external,
            lambda ax: _line_by_engine(
                ax, matrix_external.rename(columns={"comparison_engine": "engine"}),
                "matrix_relative_frobenius_error", "Relative Frobenius error", True,
            ),
            title="EPANET–local sensitivity-matrix error", sources=["hydraulics/solver_comparison.csv"],
            filters="complete matrices for EPANET and local comparison", denominators="common complete matrix pairs",
            metric="||A_local - A_epanet||F / ||A_epanet||F", units="dimensionless (log scale)",
        )
        complete(
            "figure_06_minimum_column_cosine_by_network_size", matrix_external,
            lambda ax: _line_by_engine(
                ax, matrix_external.rename(columns={"comparison_engine": "engine"}),
                "minimum_column_cosine", "Minimum matched-column cosine",
            ),
            title="Worst matched sensitivity-column agreement", sources=["hydraulics/solver_comparison.csv"],
            filters="complete matrices for EPANET and local comparison", denominators="common complete matrix pairs",
            metric="minimum cosine across node-matched sensitivity columns", units="cosine similarity",
        )
    else:
        for stem in (
            "figure_04_epanet_local_head_agreement", "figure_05_sensitivity_matrix_frobenius_error",
            "figure_06_minimum_column_cosine_by_network_size",
        ):
            skip(stem, "No common EPANET/local evidence", ["hydraulics/solver_comparison.csv"])

    ambiguity = _read(output, "identifiability/column_ambiguity.csv")
    if not ambiguity.empty:
        ambiguity = ambiguity[ambiguity["engine"] == "epanet_matched"].copy()
        ambiguity["ambiguity_family_size_0_98"] = pd.to_numeric(ambiguity["ambiguity_family_size_0_98"])

        def draw_ambiguity(axis: plt.Axes) -> None:
            groups, labels = [], []
            for size_value in sorted(ambiguity["network_size"].astype(int).unique()):
                subset = ambiguity[ambiguity["network_size"].astype(int) == size_value]
                groups.append(subset["ambiguity_family_size_0_98"].astype(float).to_numpy())
                labels.append(f"n{size_value}\nN={len(subset)}")
            axis.boxplot(groups, tick_labels=labels, showfliers=False)
            axis.set_xlabel("Network size")
            axis.set_ylabel("Ambiguity-family size at cosine ≥ 0.98")

        complete(
            "figure_07_ambiguity_family_size_distribution", ambiguity, draw_ambiguity,
            title="Sensitivity ambiguity-family size", sources=["identifiability/column_ambiguity.csv"],
            filters="engine = epanet_matched; complete sensor-sliced matrices",
            denominators="candidate columns (rows retained in source data)",
            metric="connected-component size under project sensitivity-column cosine threshold 0.98", units="candidates",
        )
    else:
        skip(
            "figure_07_ambiguity_family_size_distribution",
            "No complete matrix identifiability evidence",
            ["identifiability/column_ambiguity.csv"],
        )

    singular = _read(output, "identifiability/singular_value_summary.csv")
    if not singular.empty:
        singular = singular[singular["engine"] == "epanet_matched"].copy()
        spectrum = (
            singular.groupby(["network_size", "singular_index"], as_index=False)
            .agg(
                median_normalised_singular_value=("normalised_singular_value", "median"),
                trace_count=("normalised_singular_value", "size"),
            )
        )

        def draw_spectrum(axis: plt.Axes) -> None:
            for index, size_value in enumerate(sorted(spectrum["network_size"].astype(int).unique())):
                subset = spectrum[spectrum["network_size"].astype(int) == size_value]
                axis.plot(subset["singular_index"], subset["median_normalised_singular_value"],
                          label=f"n{size_value}", color=COLOURS[index % len(COLOURS)],
                          linestyle=LINESTYLES[index % len(LINESTYLES)])
            axis.set_yscale("log")
            axis.set_xlabel("Singular-value index")
            axis.set_ylabel("Median normalised singular value")
            axis.legend(frameon=False)

        complete(
            "figure_08_singular_value_spectrum", spectrum, draw_spectrum,
            title="Normalised sensitivity singular spectra", sources=["identifiability/singular_value_summary.csv"],
            filters="engine = epanet_matched; complete matrices; aggregated across sensor/seed traces by size",
            denominators="trace_count per size and singular index", metric="median(s_i / s_1)", units="dimensionless (log scale)",
        )
    else:
        skip("figure_08_singular_value_spectrum", "No singular-value evidence", ["identifiability/singular_value_summary.csv"])

    inverse = _read(output, "inverse/aggregate_results.csv")
    inverse_all = inverse[
        inverse.get("scope", pd.Series(dtype=str)).eq("all_node")
        & inverse.get("method", pd.Series(dtype=str)).eq("nnls")
    ].copy()
    if not inverse_all.empty:
        inverse_all = (
            inverse_all.sort_values("sensor_count")
            .groupby(["network_size", "engine"], as_index=False)
            .tail(1)
            .sort_values(["network_size", "engine"])
        )
        complete(
            "figure_09_single_leak_localisation_by_network_size", inverse_all,
            lambda ax: _line_by_engine(ax, inverse_all, "exact_top1_rate", "Exact Top-1 (fraction)"),
            title="Noiseless linear single-leak localisation", sources=["inverse/aggregate_results.csv"],
            filters="scope = all_node; method = NNLS; highest declared sensor count per size/engine",
            denominators="case_count shown in source data",
            metric="exact Top-1 cases / declared linear-identifiability cases", units="fraction",
        )
    else:
        skip("figure_09_single_leak_localisation_by_network_size", "No all-node NNLS inverse aggregates", ["inverse/aggregate_results.csv"])

    cases = _read(output, "inverse/case_results.csv")
    if not cases.empty:
        cases = cases[(cases["scope"] == "all_node") & (cases["method"] == "nnls")].copy()
        maximum_sensors = cases.groupby(["network_size", "engine"])["sensor_count"].transform("max")
        cases = cases[cases["sensor_count"] == maximum_sensors].copy()
        sensor = (
            cases.groupby(["network_size", "engine", "is_sensor_node"], as_index=False)
            .agg(case_count=("true_node", "size"), exact_top1_rate=("top1_hit", "mean"), within_1_hop_rate=("within_1_hop", "mean"))
        )

        def draw_sensor(axis: plt.Axes) -> None:
            grouped = sensor.groupby("is_sensor_node")
            for index, (flag, subset) in enumerate(grouped):
                summary = subset.groupby("network_size", as_index=False).agg(exact_top1_rate=("exact_top1_rate", "mean"))
                axis.plot(summary["network_size"], summary["exact_top1_rate"],
                          label="Sensor-node leak" if str(flag).lower() == "true" else "Non-sensor leak",
                          color=COLOURS[index], marker=MARKERS[index], linestyle=LINESTYLES[index])
            axis.set_xlabel("Network size (junctions)")
            axis.set_ylabel("Exact Top-1 (fraction)")
            axis.set_ylim(0, 1.05)
            axis.legend(frameon=False)

        complete(
            "figure_10_sensor_vs_non_sensor_localisation", sensor, draw_sensor,
            title="Sensor-node advantage in linear localisation", sources=["inverse/case_results.csv"],
            filters="scope = all_node; method = NNLS; highest declared sensor count per size/engine",
            denominators="case_count by engine, size, and sensor membership",
            metric="exact Top-1 cases / declared group cases", units="fraction",
        )
    else:
        skip("figure_10_sensor_vs_non_sensor_localisation", "No inverse case evidence", ["inverse/case_results.csv"])

    manifest["figures"] = [entries[item["canonical_stem"]] for item in manifest["figures"]]
    manifest["last_built_at_utc"] = utc_now()
    atomic_write_json(manifest_path, manifest)
    return statuses


def _markdown(frame: pd.DataFrame) -> str:
    if frame.empty:
        return "_No eligible rows._\n"
    try:
        return frame.to_markdown(index=False) + "\n"
    except ImportError:
        return "```csv\n" + frame.to_csv(index=False, lineterminator="\n") + "```\n"


def build_tables(output: Path = DEFAULT_OUTPUT) -> None:
    """Generate seven canonical tables from machine-readable evidence."""

    output = output.resolve()
    inventory = _read(output, "inventory/phase3_network_inventory.csv")
    size = _read(output, "summaries/size_level_summary.csv")
    comparison = _read(output, "hydraulics/solver_comparison.csv")
    diagnostics = _read(output, "identifiability/matrix_diagnostics.csv")
    inverse = _read(output, "inverse/aggregate_results.csv")
    failures = _read(output, "hydraulics/warnings_and_failures.csv")
    if diagnostics.empty:
        ident_by_size = pd.DataFrame(columns=["network_size", "engine", "sensor_count", "matrix_count"])
    else:
        ident_by_size = (
            diagnostics.groupby(["network_size", "engine", "sensor_count"], as_index=False)
            .agg(
                matrix_count=("network_id", "size"),
                median_normalised_rank=("normalised_rank", "median"),
                median_normalised_effective_rank=("normalised_effective_rank", "median"),
                median_nearest_competing_cosine=("median_nearest_competing_cosine", "median"),
                median_maximum_ambiguity_family_size_0_98=("maximum_ambiguity_family_size_0_98", "median"),
                median_maximum_ambiguity_family_fraction_0_98=("maximum_ambiguity_family_fraction_0_98", "median"),
            )
        )
    tables = {
        "table_01_frozen_network_inventory": inventory,
        "table_02_hydraulic_completion_summary": size,
        "table_03_solver_agreement_summary": comparison,
        "table_04_sensitivity_matrix_diagnostics": diagnostics,
        "table_05_identifiability_by_network_size": ident_by_size,
        "table_06_inverse_localisation_summary": inverse,
        "table_07_failure_ledger_summary": failures,
    }
    for stem, frame in tables.items():
        if len(frame.columns) == 0:
            frame = pd.DataFrame(columns=["status"])
        atomic_write_csv(output / "tables/source_data" / f"{stem}.csv", frame)
        atomic_write_text(output / "tables/report" / f"{stem}.md", f"# {stem}\n\n" + _markdown(frame))
        latex = "% No eligible rows.\n" if frame.empty else frame.to_latex(index=False, float_format="%.4g")
        atomic_write_text(output / "tables/paper" / f"{stem}.tex", latex)


if __name__ == "__main__":
    build_figures(DEFAULT_OUTPUT)
    build_tables(DEFAULT_OUTPUT)
