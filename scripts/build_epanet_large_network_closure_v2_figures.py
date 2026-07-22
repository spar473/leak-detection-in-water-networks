"""Build v2 figures and tables only from retained machine-readable evidence."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Callable, cast

import matplotlib
import networkx as nx
import numpy as np

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd
from matplotlib.axes import Axes

from scripts.epanet_large_network_closure import atomic_write_csv, atomic_write_json, atomic_write_text, graph_from_data
from scripts.epanet_large_network_closure_v2 import DEFAULT_OUTPUT, PHASE3_ROOT, repository_relative, utc_now


def _read(output: Path, relative: str) -> pd.DataFrame:
    path = output / relative
    return pd.read_csv(path) if path.exists() and path.stat().st_size else pd.DataFrame()


def _save(
    output: Path,
    number: int,
    stem: str,
    source: pd.DataFrame,
    draw: Callable[[Axes], object],
    *,
    title: str,
    denominator: str,
    filters: str,
    metric: str,
) -> dict[str, Any]:
    source_path = output / "figures/source_data" / f"{stem}.csv"
    atomic_write_csv(source_path, source if len(source.columns) else pd.DataFrame(columns=["status"]))
    metadata = {
        "figure_number": number,
        "canonical_stem": stem,
        "source_csv": repository_relative(source_path),
        "row_count": len(source),
        "denominator": denominator,
        "filters": filters,
        "metric_definition": metric,
        "generation_command": "python scripts/run_epanet_large_network_closure_v2.py --stage figures --resume",
        "generated_at_utc": utc_now(),
        "missing_cases_visible": number in {1, 2},
    }
    atomic_write_json(output / "figures/source_data" / f"{stem}_metadata.json", metadata)
    if source.empty:
        return {**metadata, "status": "skipped_insufficient_evidence", "outputs": []}
    fig, axis = plt.subplots(figsize=(8.4, 5.2), constrained_layout=True)
    draw(axis)
    axis.set_title(title)
    outputs: list[str] = []
    for extension in ("svg", "pdf", "png"):
        path = output / "figures/paper" / f"{stem}.{extension}"
        fig.savefig(path, dpi=220)
        outputs.append(repository_relative(path))
    for audience in ("report", "presentation"):
        path = output / "figures" / audience / f"{stem}.png"
        fig.savefig(path, dpi=180)
        outputs.append(repository_relative(path))
    plt.close(fig)
    return {**metadata, "status": "complete", "outputs": outputs}


def _bar_by_size(axis: Axes, frame: pd.DataFrame, metric: str, group: str | None = None) -> None:
    if group is None:
        axis.bar(frame.network_size.astype(str), frame[metric], color="#2878b5")
    else:
        pivot = frame.pivot_table(index="network_size", columns=group, values=metric, aggfunc="mean")
        pivot.plot(kind="bar", ax=axis, width=0.8)
        axis.legend(title=group)
    axis.set_xlabel("Network size")
    axis.set_ylabel(metric.replace("_", " "))
    axis.tick_params(axis="x", rotation=0)


def _draw_sensor_split(axis: Axes, frame: pd.DataFrame) -> None:
    for key, group in frame.groupby(["condition", "is_sensor_node"]):
        condition, flag = cast(tuple[object, object], key)
        axis.plot(group.network_size, group.exact_top1_rate, "o", label=f"{condition}:{flag}")


def build_figures(output: Path = DEFAULT_OUTPUT) -> dict[str, Any]:
    output = output.resolve()
    manifests: list[dict[str, Any]] = []
    completion = _read(output, "summaries/full_family_completion_by_size.csv")
    completion_long = (
        completion.melt(
            id_vars=["network_size"],
            value_vars=["complete_matrix_rate", "column_completion_rate"],
            var_name="completion_measure",
            value_name="rate",
        )
        if not completion.empty
        else pd.DataFrame()
    )
    manifests.append(
        _save(
            output,
            1,
            "figure_01_full_family_matrix_completion",
            completion_long,
            lambda ax: _bar_by_size(ax, completion_long, "rate", "completion_measure"),
            title="Full-family EPANET completion",
            denominator="5 frozen seeds per size; 25 networks total",
            filters="EPANET matched; all declared networks retained",
            metric="baseline/full-column complete-matrix and column completion rates",
        )
    )

    grid = _read(output, "comparisons/sensor_fraction_grid.csv")
    manifests.append(
        _save(
            output,
            2,
            "figure_02_sensor_fraction_across_frozen_grid",
            grid,
            lambda ax: [
                ax.scatter(group.network_size, group.sensor_fraction, label=f"s{count}", alpha=0.75)
                for count, group in grid.groupby("sensor_count")
            ],
            title="Frozen sensor-to-candidate fractions",
            denominator="80 frozen sensor configurations",
            filters="all declared configurations; no localisation-based selection",
            metric="sensor_count / all-node candidate_count",
        )
    )

    highest = _read(output, "comparisons/highest_sensor_count/clean_nnls_summary.csv")
    manifests.append(
        _save(
            output,
            3,
            "figure_03_clean_localisation_highest_sensor_count",
            highest,
            lambda ax: (
                ax.scatter(highest.network_size, highest.exact_top1_rate, c=highest.seed, cmap="viridis"),
                ax.set_ylim(0, 1.05),
                ax.set_ylabel("Exact Top-1"),
                ax.set_xlabel("Network size"),
            ),
            title="Clean NNLS: highest available sensor count",
            denominator="all candidates in each complete EPANET network",
            filters="all-node; NNLS; noiseless; highest sensor count per network",
            metric="exact Top-1 rate; seed-level network points",
        )
    )

    matched = _read(output, "comparisons/matched_sensor_fraction/clean_nnls_summary.csv")
    manifests.append(
        _save(
            output,
            4,
            "figure_04_clean_localisation_matched_sensor_fraction",
            matched,
            lambda ax: [
                ax.plot(group.network_size, group.exact_top1_rate, "o-", label=str(band))
                for band, group in matched.groupby("fraction_band")
            ],
            title="Clean NNLS within frozen sensor-fraction bands",
            denominator="all complete networks/configurations in each predeclared band",
            filters="all-node; NNLS; noiseless; fixed bands",
            metric="seed-level exact Top-1 rate by actual sensor fraction",
        )
    )

    degradation = _read(output, "summaries/clean_to_noisy_case_degradation.csv")
    degrade_summary = cast(
        pd.DataFrame,
        degradation.groupby(["network_size", "condition"], as_index=False).agg(
            top1_degradation=("top1_degradation", "mean"),
            within_1_hop_degradation=("within_1_hop_degradation", "mean"),
            top5_degradation=("top5_degradation", "mean"),
            case_count=("true_node", "size"),
        )
        if not degradation.empty
        else pd.DataFrame(),
    )
    manifests.append(
        _save(
            output,
            5,
            "figure_05_clean_to_noisy_degradation",
            degrade_summary,
            lambda ax: [
                ax.plot(group.network_size, group.top1_degradation, "o-", label=condition)
                for condition, group in degrade_summary.groupby("condition")
            ],
            title="Clean-to-noisy exact Top-1 degradation",
            denominator="all noisy repeats and candidates in complete EPANET matrices",
            filters="all-node NNLS; fixed noise/drift grid",
            metric="clean indicator minus noisy indicator",
        )
    )

    margins = _read(output, "audit/column_ranking_audit.csv")
    manifests.append(
        _save(
            output,
            6,
            "figure_06_coefficient_margin_distribution",
            margins,
            lambda ax: [ax.ecdf(group.coefficient_margin, label=f"n{size}") for size, group in margins.groupby("network_size")],
            title="Clean NNLS coefficient-margin distributions",
            denominator="every candidate/configuration in complete EPANET matrices",
            filters="exact-matrix noiseless audit",
            metric="true-node coefficient minus largest competing coefficient",
        )
    )

    margin_subset = cast(
        pd.DataFrame,
        margins[["network_id", "sensor_count", "candidate_node", "nearest_column_cosine", "ambiguity_family_size_0p98"]],
    ).rename(columns={"candidate_node": "true_node"})
    fragility = cast(
        pd.DataFrame,
        degradation.merge(
            margin_subset,
            on=["network_id", "sensor_count", "true_node"],
            how="left",
            validate="many_to_one",
        )
        if not degradation.empty and not margins.empty
        else pd.DataFrame(),
    )
    manifests.append(
        _save(
            output,
            7,
            "figure_07_ambiguity_vs_noise_fragility",
            fragility,
            lambda ax: ax.scatter(fragility.nearest_column_cosine, 1 - fragility.top1_hit, c=fragility.network_size, alpha=0.08, s=12),
            title="Column ambiguity and noisy Top-1 failure",
            denominator="all fixed-noise NNLS cases with matched clean audit rows",
            filters="all-node; noisy conditions",
            metric="nearest competing cosine versus noisy failure indicator",
        )
    )

    diagnostics = _read(output, "identifiability/matrix_diagnostics.csv")
    rank_source = cast(pd.DataFrame, diagnostics[diagnostics["engine"] == "epanet_matched"]) if not diagnostics.empty else diagnostics
    manifests.append(
        _save(
            output,
            8,
            "figure_08_effective_rank_and_ambiguity",
            rank_source,
            lambda ax: (
                ax.scatter(
                    rank_source.normalised_effective_rank, rank_source.maximum_ambiguity_family_fraction_0_98, c=rank_source.network_size
                ),
                ax.set_xlabel("Normalised effective rank"),
                ax.set_ylabel("Maximum ambiguity-family fraction (0.98)"),
            ),
            title="Effective rank and sensitivity ambiguity",
            denominator="all complete EPANET sensor matrices",
            filters="EPANET matched only",
            metric="normalised entropy rank and maximum 0.98 ambiguity-family fraction",
        )
    )

    sensor_split = _read(output, "summaries/sensor_vs_non_sensor_summary.csv")
    sensor_plot = cast(
        pd.DataFrame,
        sensor_split[(sensor_split["method"] == "nnls") & (sensor_split["scope"] == "all_node")]
        if not sensor_split.empty
        else sensor_split,
    )
    manifests.append(
        _save(
            output,
            9,
            "figure_09_sensor_vs_non_sensor_robustness",
            sensor_plot,
            lambda ax: _draw_sensor_split(ax, sensor_plot),
            title="Sensor versus non-sensor exact recovery",
            denominator="case_count is retained in source data",
            filters="all-node NNLS; clean and fixed-noise rows",
            metric="exact Top-1 stratified by true candidate sensor membership",
        )
    )

    topology_source = _deterministic_topology_source(output, margins, diagnostics)
    manifests.append(
        _save(
            output,
            10,
            "figure_10_deterministic_ambiguity_topology",
            topology_source,
            lambda ax: _draw_topology(ax, topology_source),
            title="Deterministically selected ambiguity topology",
            denominator="one predeclared median n150 network/candidate",
            filters="median n150 network by maximum ambiguity fraction; median family-size candidate; node-ID tie-break",
            metric="topology, sensors, true candidate, 0.98 ambiguity candidates",
        )
    )

    figure_manifest = {
        "workstream_id": output.name,
        "generated_at_utc": utc_now(),
        "figures": manifests,
        "figure_11_local_intervention_recovery": {
            "status": "not_generated_design_only",
            "reason": "local intervention stretch package not executed",
        },
    }
    atomic_write_json(output / "config/figure_manifest.json", figure_manifest)
    return figure_manifest


def _deterministic_topology_source(output: Path, margins: pd.DataFrame, diagnostics: pd.DataFrame) -> pd.DataFrame:
    if margins.empty or diagnostics.empty or 150 not in set(diagnostics["network_size"].tolist()):
        return pd.DataFrame()
    diag = cast(
        pd.DataFrame,
        diagnostics[(diagnostics["engine"] == "epanet_matched") & (diagnostics["network_size"] == 150)],
    )
    highest = diag.groupby("network_id")["sensor_count"].transform("max")
    diag = cast(pd.DataFrame, diag[diag["sensor_count"] == highest]).sort_values(
        ["maximum_ambiguity_family_fraction_0_98", "network_id"]
    )
    selected_network = str(diag.iloc[(len(diag) - 1) // 2].network_id)
    subset = cast(pd.DataFrame, margins[margins["network_id"] == selected_network])
    max_sensor = int(subset.sensor_count.max())
    subset = cast(pd.DataFrame, subset[subset["sensor_count"] == max_sensor]).sort_values(
        ["ambiguity_family_size_0p98", "candidate_node"]
    )
    selected = subset.iloc[(len(subset) - 1) // 2]
    seed = int(selected.seed)
    network = json.loads((PHASE3_ROOT / "networks" / f"seed_{seed}" / "n150/network.json").read_text())
    graph = graph_from_data(network)
    true_node = int(selected.candidate_node)
    sensors = set()
    inventory = pd.read_csv(output / "inventory/sensor_configuration_inventory.csv")
    sensor_text = inventory[(inventory.network_id == selected_network) & (inventory.sensor_count == max_sensor)].iloc[0].sensor_nodes
    sensors = {int(value) for value in str(sensor_text).split(";")}
    metadata_path = output / "matrices/metadata" / f"n150_seed_{seed}_epanet_matched_sensitivity_metadata.json"
    metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
    matrix_record = next(item for item in metadata["sensor_matrices"] if int(item["sensor_count"]) == max_sensor)
    matrix = np.load(output.parents[2] / matrix_record["path"])
    norms = np.linalg.norm(matrix, axis=0)
    normalised = np.divide(matrix, norms, out=np.zeros_like(matrix), where=norms > 0)
    cosine = np.abs(normalised.T @ normalised)
    adjacency = cosine >= 0.98
    true_index = [int(node) for node in metadata["candidate_nodes"]].index(true_node)
    family_indices = {true_index}
    frontier = [true_index]
    while frontier:
        current = frontier.pop()
        for neighbour in np.flatnonzero(adjacency[current]):
            index = int(neighbour)
            if index not in family_indices:
                family_indices.add(index)
                frontier.append(index)
    related = {int(metadata["candidate_nodes"][index]) for index in family_indices}
    rows = []
    for node in graph.nodes:
        data = next(item for item in network["nodes"] if int(item["id"]) == int(node))
        rows.append(
            {
                "network_id": selected_network,
                "node_id": int(node),
                "x": float(data.get("x", node)),
                "y": float(data.get("y", 0.0)),
                "is_sensor": node in sensors,
                "is_true": node == true_node,
                "is_ambiguity_candidate": node in related,
                "distance_from_true_hops": int(nx.shortest_path_length(graph, true_node, node)),
                "ambiguity_threshold": 0.98,
                "true_candidate_family_size": int(selected.ambiguity_family_size_0p98),
            }
        )
    return pd.DataFrame(rows)


def _draw_topology(axis: Axes, source: pd.DataFrame) -> None:
    if source.empty:
        return
    lookup = source.set_index("node_id")
    network_id = str(source.iloc[0].network_id)
    seed = int(network_id.split(":")[0].split("_")[1])
    size = int(network_id.split(":n")[1])
    network = json.loads((PHASE3_ROOT / "networks" / f"seed_{seed}" / f"n{size}/network.json").read_text())
    for edge in network["edges"]:
        a, b = int(edge["source"]), int(edge["target"])
        axis.plot([lookup.at[a, "x"], lookup.at[b, "x"]], [lookup.at[a, "y"], lookup.at[b, "y"]], color="#c7c7c7", linewidth=0.7, zorder=1)
    axis.scatter(source.x, source.y, color="#7f8c8d", s=12, zorder=2)
    amb = source[source.is_ambiguity_candidate.astype(bool)]
    axis.scatter(amb.x, amb.y, color="#f39c12", s=36, label="ambiguity", zorder=3)
    sensors = source[source.is_sensor.astype(bool)]
    axis.scatter(sensors.x, sensors.y, marker="s", color="#2878b5", s=36, label="sensor", zorder=4)
    truth = source[source.is_true.astype(bool)]
    axis.scatter(truth.x, truth.y, marker="*", color="#c0392b", s=130, label="true", zorder=5)
    axis.set_aspect("equal")
    axis.legend()


TABLE_SOURCES = {
    "table_01_full_frozen_family_inventory": "inventory/phase3_network_inventory.csv",
    "table_02_matrix_completion_by_seed_and_size": "summaries/full_family_completion_ledger.csv",
    "table_03_sensor_fraction_grid": "comparisons/sensor_fraction_grid.csv",
    "table_04_exact_matrix_alignment_audit": "audit/candidate_alignment_audit.csv",
    "table_05_clean_localisation_highest_sensor_count": "comparisons/highest_sensor_count/clean_nnls_summary.csv",
    "table_06_clean_localisation_matched_sensor_fraction": "comparisons/matched_sensor_fraction/clean_nnls_summary.csv",
    "table_07_noise_stress_summary": "summaries/inverse_network_summary.csv",
    "table_08_coefficient_and_residual_margin_summary": "audit/column_ranking_audit.csv",
    "table_09_ambiguity_fragility_association": "summaries/ambiguity_fragility_association.csv",
    "table_10_sensor_vs_non_sensor_summary": "summaries/sensor_vs_non_sensor_summary.csv",
    "table_11_failure_ledger": "tables/source_data/table_11_failure_ledger.csv",
}


def _markdown_table(frame: pd.DataFrame) -> str:
    columns = [str(column) for column in frame.columns]
    lines = ["| " + " | ".join(columns) + " |", "| " + " | ".join("---" for _ in columns) + " |"]
    for row in frame.itertuples(index=False, name=None):
        values = [str(value).replace("|", "\\|").replace("\n", " ") for value in row]
        lines.append("| " + " | ".join(values) + " |")
    return "\n".join(lines)


def build_tables(output: Path = DEFAULT_OUTPUT) -> None:
    for stem, relative in TABLE_SOURCES.items():
        frame = _read(output, relative)
        atomic_write_csv(output / "tables/source_data" / f"{stem}.csv", frame if len(frame.columns) else pd.DataFrame(columns=["status"]))
        markdown = _markdown_table(frame) if not frame.empty and len(frame) <= 200 else f"Rows: {len(frame)}. See source CSV `{stem}.csv`."
        atomic_write_text(output / "tables/report" / f"{stem}.md", f"# {stem}\n\n{markdown}\n")
        if not frame.empty and len(frame) <= 60:
            atomic_write_text(output / "tables/paper" / f"{stem}.tex", frame.to_latex(index=False))
    local = pd.DataFrame(
        [{"status": "design_only_not_executed", "reason": "timebox prioritised EPANET full-family closure and fixed-noise audit"}]
    )
    atomic_write_csv(output / "tables/source_data/table_12_local_intervention_recovery.csv", local)
    atomic_write_text(
        output / "tables/report/table_12_local_intervention_recovery.md",
        "# table_12_local_intervention_recovery\n\nDesign only; no intervention results were executed.\n",
    )


if __name__ == "__main__":
    build_figures(DEFAULT_OUTPUT)
    build_tables(DEFAULT_OUTPUT)
