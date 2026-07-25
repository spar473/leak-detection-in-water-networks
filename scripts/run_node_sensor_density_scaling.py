#!/usr/bin/env python3
"""Run the densification-grid tier of node_sensor_density_scaling_v1.

Authorised 2026-07-24 (see docs/RESEARCH_LOG.md, "Node-sensor density
scaling: pilot and tier sign-off"), following the 110-attempt pilot in
results/next_phase/node_sensor_density_scaling_v1_pilot/.

Generates the frozen 45-90 node, 10-seed factorial (100 networks, 2,200
primary attempts across zero_start/flow_derived) plus the sensitivity-
eligibility pass, exactly per
docs/node_sensor_leak_scaling_v1/NODE_SENSOR_DENSITY_SCALING_PROTOCOL.md.

The large-scale tier (150-700 node, 550 attempts) is deferred pending a
contract redesign and is NOT run by this script.
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path
from typing import Any

import networkx as nx
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from scripts import run_node_sensor_density_scaling_pilot as lib  # noqa: E402

PROTOCOL_ID = "node_sensor_density_scaling_v1"
PROTOCOL_DOCUMENT = lib.PROTOCOL_DOCUMENT
DEFAULT_OUTPUT = ROOT / "results" / "next_phase" / PROTOCOL_ID

DENSIFICATION_SIZES = (45, 50, 55, 60, 65, 70, 75, 80, 85, 90)
DENSIFICATION_SEEDS = (
    20260801, 20260802, 20260803, 20260804, 20260805,
    20260806, 20260807, 20260808, 20260809, 20260810,
)
CELLS = [
    {"tier": "densification", "size": size, "seed": seed}
    for size in DENSIFICATION_SIZES
    for seed in DENSIFICATION_SEEDS
]
LARGE_SCALE_DEFERRED = True


def cell_tag(size: int, seed: int) -> str:
    return lib.cell_tag(size, seed)


def generate_networks(output: Path) -> pd.DataFrame:
    generated_root = output / "generated_networks"
    generated_root.mkdir(parents=True, exist_ok=True)
    import os
    import subprocess

    environment = os.environ.copy()
    environment.setdefault("MPLCONFIGDIR", "/tmp/p4p-nsds-mpl")
    environment.setdefault("XDG_CACHE_HOME", "/tmp/p4p-nsds-cache")
    rows: list[dict[str, Any]] = []
    for cell in CELLS:
        size, seed, tier = cell["size"], cell["seed"], cell["tier"]
        tag = cell_tag(size, seed)
        folder = generated_root / tag
        if (folder / "network.json").exists():
            rows.append(
                {
                    "tier": tier, "network_size": size, "network_seed": seed, "cell_tag": tag,
                    "generation_status": "generated", "generation_returncode": 0,
                    "generation_elapsed_seconds": 0.0, "generation_stdout_tail": "already_present",
                    "generation_stderr_tail": "",
                }
            )
            continue
        command = lib.generator_command(size, seed, folder)
        started = time.perf_counter()
        completed = subprocess.run(command, cwd=ROOT, env=environment, check=False, text=True, capture_output=True)
        elapsed = time.perf_counter() - started
        status = "generated" if completed.returncode == 0 else "generation_failed"
        rows.append(
            {
                "tier": tier, "network_size": size, "network_seed": seed, "cell_tag": tag,
                "generation_status": status, "generation_returncode": completed.returncode,
                "generation_elapsed_seconds": elapsed,
                "generation_stdout_tail": completed.stdout[-1500:], "generation_stderr_tail": completed.stderr[-1500:],
            }
        )
        if completed.returncode != 0:
            continue
        lib.normalize_generated_paths(folder, output)
    generation_log = pd.DataFrame(rows)
    generation_log.to_csv(output / "generation_log.csv", index=False, lineterminator="\n")
    failed = generation_log[generation_log["generation_status"] != "generated"]
    if not failed.empty:
        raise RuntimeError(
            "Network generation failed for cell(s): " + ", ".join(failed["cell_tag"].tolist())
            + ". Retained in generation_log.csv; the cell is not regenerated with a different seed."
        )
    return generation_log


def write_manifests(output: Path) -> pd.DataFrame:
    snapshot_rows: list[dict[str, Any]] = []
    for path in sorted(lib.GIS_SNAPSHOT.glob("*")):
        snapshot_rows.append(
            {"record_type": "snapshot_file", "source_file": path.relative_to(ROOT).as_posix(), "sha256": lib.sha256_file(path)}
        )

    network_rows: list[dict[str, Any]] = []
    case_rows: list[dict[str, Any]] = []
    for cell in CELLS:
        size, seed, tier = cell["size"], cell["seed"], cell["tier"]
        tag = cell_tag(size, seed)
        folder = output / "generated_networks" / tag
        network_path = folder / "network.json"
        data = json.loads(network_path.read_text(encoding="utf-8"))
        validation = json.loads((folder / "validation_summary.json").read_text(encoding="utf-8"))
        graph = lib.network_graph(data)
        source = int(data["metadata"]["source_node"])
        connected = nx.is_connected(graph)
        distances = (
            nx.single_source_shortest_path_length(graph, source)
            if connected
            else nx.single_source_shortest_path_length(graph.subgraph(nx.node_connected_component(graph, source)), source)
        )
        source_reachable = len(distances) == graph.number_of_nodes()
        demands = np.asarray([float(node["demand"]) for node in data["nodes"]], dtype=float)
        network_rows.append(
            {
                "record_type": "generated_network", "tier": tier, "network_size": size, "network_seed": seed,
                "cell_tag": tag, "source_file": str(network_path.relative_to(output)), "sha256": lib.sha256_file(network_path),
                "node_count": graph.number_of_nodes(), "edge_count": graph.number_of_edges(),
                "cycle_rank": graph.number_of_edges() - graph.number_of_nodes() + nx.number_connected_components(graph),
                "bridge_count": len(list(nx.bridges(graph))) if connected else -1,
                "connected": connected, "source_reachable": source_reachable,
                "maximum_source_distance_hops": max(distances.values()) if distances else -1,
                "median_source_distance_hops": float(np.median(list(distances.values()))) if distances else float("nan"),
                "total_non_source_demand_m3s": float(demands[demands > 0].sum()),
                "demand_balance_m3s": float(demands.sum()),
                "generator_baseline_converged": bool(validation["hydraulic_solver"]["strict_tolerance_1e-6"]["converged"]),
                "generator_baseline_residual": float(validation["hydraulic_solver"]["strict_tolerance_1e-6"]["residual"]),
                "generator_baseline_nfev": int(validation["hydraulic_solver"]["strict_tolerance_1e-6"]["iterations"]),
                "artifact_count": sum(1 for path in folder.rglob("*") if path.is_file()),
            }
        )
        if not (connected and source_reachable):
            continue
        case_rows.extend(lib.case_rows_for_cell(tier, size, seed, data))

    manifest = pd.DataFrame(snapshot_rows + network_rows)
    manifest.to_csv(output / "network_manifest.csv", index=False, lineterminator="\n")
    cases = pd.DataFrame(case_rows).sort_values(["tier", "network_size", "network_seed", "case_order"])
    cases.to_csv(output / "case_manifest.csv", index=False, lineterminator="\n")
    return cases


def run_primary_solves(output: Path) -> None:
    cases = pd.read_csv(output / "case_manifest.csv", keep_default_na=False)
    attempt_rows: list[dict[str, Any]] = []
    history_rows: list[dict[str, Any]] = []
    node_rows: list[dict[str, Any]] = []
    pipe_rows: list[dict[str, Any]] = []
    baseline_heads_cache: dict[str, np.ndarray] = {}

    for cell_index, cell in enumerate(CELLS):
        size, seed, tier = cell["size"], cell["seed"], cell["tier"]
        tag = cell_tag(size, seed)
        network_path = output / "generated_networks" / tag / "network.json"
        if not network_path.exists():
            continue
        network = lib.load_network_from_json(str(network_path))
        data = json.loads(network_path.read_text(encoding="utf-8"))
        graph = lib.network_graph(data)
        connected = nx.is_connected(graph)
        distances = (
            nx.single_source_shortest_path_length(graph, 0)
            if connected
            else nx.single_source_shortest_path_length(graph.subgraph(nx.node_connected_component(graph, 0)), 0)
        )
        bridges = {frozenset(edge) for edge in nx.bridges(graph)} if connected else set()
        cell_cases = cases[(cases["network_size"] == size) & (cases["network_seed"] == seed)].sort_values("case_order")

        # Only record full evaluation history / node / pipe states for the fixed
        # near/far diagnostic pair, matching Phase 2's plotting convention, to
        # bound output size across the full 100-network grid; every attempt's
        # summary row (attempt_diagnostics.csv) is retained regardless.
        detail_case_ids = {"baseline", "pair_q00_q100"}

        for policy in lib.INITIALIZATION_POLICIES:
            for case in cell_cases.itertuples(index=False):
                leaks = lib.leak_vector_from_case(network, case)
                record_detail = case.case_id in detail_case_ids
                result = lib.hydraulic_attempt(
                    network, np.asarray(network.demands, dtype=float), leaks,
                    initialization_policy=policy, record_history=record_detail,
                )
                if policy == "flow_derived" and case.case_id == "baseline" and result["primary_converged"]:
                    baseline_heads_cache[tag] = result["final_heads"].copy()

                attempt = {
                    key: value for key, value in result.items()
                    if key not in {
                        "initial_heads", "initial_flows", "initial_continuity",
                        "final_heads", "final_flows", "final_continuity", "history", "solver", "balanced_demands",
                    }
                }
                attempt.update(
                    {
                        "attempt_id": case.attempt_id, "tier": tier, "network_size": size, "network_seed": seed,
                        "case_order": case.case_order, "case_id": case.case_id, "case_type": case.case_type,
                        "support_nodes": case.support_nodes, "rates_m3s": case.rates_m3s,
                        "total_leak_rate_m3s": case.total_leak_rate_m3s, "evidence_class": "primary_controlled_scaling",
                        "network_sha256": lib.sha256_file(network_path), "exception_type": "", "exception_message": "",
                    }
                )
                attempt_rows.append(attempt)

                if record_detail:
                    for history in result["history"]:
                        history_rows.append(
                            {
                                "attempt_id": case.attempt_id, "tier": tier, "network_size": size, "network_seed": seed,
                                "initialization_policy": policy, "case_id": case.case_id, **history,
                            }
                        )
                    support = {int(item) for item in str(case.support_nodes).split(";") if item}
                    leak_rates = {
                        int(node): float(rate)
                        for node, rate in zip(
                            [item for item in str(case.support_nodes).split(";") if item],
                            [item for item in str(case.rates_m3s).split(";") if item],
                            strict=True,
                        )
                    }
                    for index, node in enumerate(network.nodes):
                        node_id = int(node)
                        node_rows.append(
                            {
                                "attempt_id": case.attempt_id, "tier": tier, "network_size": size, "network_seed": seed,
                                "initialization_policy": policy, "case_id": case.case_id, "node_id": node_id,
                                "source_distance_hops": int(distances.get(node_id, -1)), "is_source": node_id == 0,
                                "is_leak": node_id in support, "leak_rate_m3s": leak_rates.get(node_id, 0.0),
                                "balanced_demand_m3s": float(result["balanced_demands"][index]),
                                "initial_head": float(result["initial_heads"][index]),
                                "final_head": float(result["final_heads"][index]),
                                "final_continuity_residual": float(result["final_continuity"][index]),
                                "finite": bool(np.isfinite(result["final_heads"][index])),
                            }
                        )
                    solver = result["solver"]
                    for index, edge in enumerate(data["edges"]):
                        source = int(edge["source"])
                        target = int(edge["target"])
                        pipe_rows.append(
                            {
                                "attempt_id": case.attempt_id, "tier": tier, "network_size": size, "network_seed": seed,
                                "initialization_policy": policy, "case_id": case.case_id, "pipe_index": index,
                                "pipe_id": str(edge.get("pipe_id") or f"P{index}"), "source": source, "target": target,
                                "is_bridge": frozenset((source, target)) in bridges,
                                "final_flow": float(result["final_flows"][index]),
                                "finite": bool(np.isfinite(result["final_flows"][index])),
                            }
                        )

    attempts = pd.DataFrame(attempt_rows).sort_values(["tier", "network_size", "network_seed", "initialization_policy", "case_order"])
    attempts.to_csv(output / "attempt_diagnostics.csv", index=False, lineterminator="\n")
    pd.DataFrame(history_rows).to_csv(output / "function_evaluation_history.csv", index=False, lineterminator="\n")
    pd.DataFrame(node_rows).to_csv(output / "node_states.csv", index=False, lineterminator="\n")
    pd.DataFrame(pipe_rows).to_csv(output / "pipe_states.csv", index=False, lineterminator="\n")

    np.savez(output / "flow_derived_baseline_heads.npz", **{tag: heads for tag, heads in baseline_heads_cache.items()})
    (output / "flow_derived_baseline_eligible_cells.json").write_text(
        json.dumps(sorted(baseline_heads_cache.keys()), indent=2), encoding="utf-8"
    )

    lib.write_rescue_analysis(output, attempts)
    lib.write_failure_taxonomy(output, attempts)
    write_convergence_by_size(output, attempts)


def write_convergence_by_size(output: Path, attempts: pd.DataFrame) -> None:
    rows = []
    for (size, policy), group in attempts.groupby(["network_size", "initialization_policy"], sort=True):
        perturbed = group[group["case_type"] != "baseline"]
        converged_perturbed = perturbed[perturbed["primary_converged"]]
        rows.append(
            {
                "network_size": int(size), "initialization_policy": policy,
                "attempted": len(group), "converged": int(group["primary_converged"].sum()),
                "convergence_rate": float(group["primary_converged"].mean()),
                "perturbed_attempted": len(perturbed), "perturbed_converged": int(perturbed["primary_converged"].sum()),
                "nfev_median_converged_perturbed": float(converged_perturbed["nfev"].median()) if not converged_perturbed.empty else float("nan"),
                "elapsed_seconds_total": float(group["elapsed_seconds"].sum()),
            }
        )
    by_size_policy = pd.DataFrame(rows).sort_values(["initialization_policy", "network_size"])

    degraded_rows = []
    for policy, group in by_size_policy.groupby("initialization_policy", sort=True):
        n45 = group[group["network_size"] == 45]
        n45_median = float(n45["nfev_median_converged_perturbed"].iloc[0]) if not n45.empty else float("nan")
        for row in group.itertuples(index=False):
            fewer_converged = row.converged < 99
            nfev_doubled = bool(np.isfinite(row.nfev_median_converged_perturbed) and np.isfinite(n45_median) and row.nfev_median_converged_perturbed >= 2 * n45_median)
            degraded_rows.append(
                {
                    "initialization_policy": policy, "network_size": row.network_size,
                    "converged": row.converged, "attempted": row.attempted,
                    "fewer_than_99_of_110_converged": fewer_converged,
                    "median_nfev_at_least_2x_n45": nfev_doubled,
                    "degraded_by_frozen_definition": bool(fewer_converged or nfev_doubled),
                }
            )
    degraded = pd.DataFrame(degraded_rows)
    by_size_policy = by_size_policy.merge(
        degraded[["initialization_policy", "network_size", "degraded_by_frozen_definition"]],
        on=["initialization_policy", "network_size"], how="left",
    )
    by_size_policy.to_csv(output / "convergence_by_size_and_policy.csv", index=False, lineterminator="\n")

    wide = by_size_policy.pivot(index="network_size", columns="initialization_policy", values=["attempted", "converged", "convergence_rate"])
    wide.columns = [f"{metric}_{policy}" for metric, policy in wide.columns]
    wide = wide.reset_index()
    wide.to_csv(output / "convergence_by_size.csv", index=False, lineterminator="\n")


def run_sensitivity_eligibility(output: Path) -> None:
    eligible_cells = json.loads((output / "flow_derived_baseline_eligible_cells.json").read_text(encoding="utf-8"))
    baseline_heads_archive = np.load(output / "flow_derived_baseline_heads.npz")
    rows: list[dict[str, Any]] = []
    b_eligibility_rows: list[dict[str, Any]] = []
    network_manifest = pd.read_csv(output / "network_manifest.csv")
    network_manifest = network_manifest[network_manifest["record_type"] == "generated_network"]

    for cell in CELLS:
        size, seed, tier = cell["size"], cell["seed"], cell["tier"]
        tag = cell_tag(size, seed)
        manifest_row = network_manifest[network_manifest["cell_tag"] == tag]
        generation_ok = bool(manifest_row.iloc[0]["connected"]) and bool(manifest_row.iloc[0]["source_reachable"]) if not manifest_row.empty else False
        baseline_converged = tag in eligible_cells
        if not baseline_converged:
            b_eligibility_rows.append(
                {
                    "tier": tier, "network_size": size, "network_seed": seed, "cell_tag": tag,
                    "generation_ok": generation_ok, "flow_derived_baseline_converged": False,
                    "all_columns_converged": False, "columns_attempted": 0, "columns_converged": 0,
                    "b_eligible": False,
                    "b_eligibility_status": "hydraulic_generation_failed" if generation_ok else "generation_failed",
                }
            )
            continue

        network_path = output / "generated_networks" / tag / "network.json"
        network = lib.load_network_from_json(str(network_path))
        baseline_heads = np.asarray(baseline_heads_archive[tag], dtype=float)
        demands = np.asarray(network.demands, dtype=float)
        columns_converged = 0
        for node_index in range(network.num_nodes):
            if node_index == 0:
                continue
            leaks = np.zeros(network.num_nodes, dtype=float)
            leaks[node_index] = lib.SENSITIVITY_EPSILON_M3S
            result = lib.hydraulic_attempt(
                network, demands, leaks, initialization_policy="warm_start_from_baseline",
                warm_start_heads=baseline_heads, record_history=False,
            )
            converged = bool(result["primary_converged"])
            columns_converged += int(converged)
            rows.append(
                {
                    "tier": tier, "network_size": size, "network_seed": seed, "cell_tag": tag,
                    "column_node": node_index, "primary_converged": converged,
                    "failure_category": result["failure_category"], "nfev": result["nfev"],
                    "final_raw_continuity_linf": result["final_raw_continuity_linf"],
                    "final_scaled_continuity_linf": result["final_scaled_continuity_linf"],
                    "final_energy_linf": result["final_energy_linf"],
                    "source_balance_abs_m3s": result["source_balance_abs_m3s"],
                    "elapsed_seconds": result["elapsed_seconds"],
                }
            )
        columns_attempted = network.num_nodes - 1
        all_columns_converged = columns_converged == columns_attempted
        b_eligibility_rows.append(
            {
                "tier": tier, "network_size": size, "network_seed": seed, "cell_tag": tag,
                "generation_ok": generation_ok, "flow_derived_baseline_converged": True,
                "all_columns_converged": all_columns_converged, "columns_attempted": columns_attempted,
                "columns_converged": columns_converged, "b_eligible": bool(generation_ok and all_columns_converged),
                "b_eligibility_status": "b_eligible" if (generation_ok and all_columns_converged) else "hydraulic_generation_failed",
            }
        )

    pd.DataFrame(rows).to_csv(output / "sensitivity_eligibility.csv", index=False, lineterminator="\n")
    pd.DataFrame(b_eligibility_rows).to_csv(output / "b_eligibility_manifest.csv", index=False, lineterminator="\n")


def write_protocol_snapshot(output: Path) -> None:
    lines = [
        f"protocol_id: {PROTOCOL_ID}",
        "baseline_commit: 3d79d1b2384824810047f796ba6efefa149c7897",
        f"protocol_document_sha256: {lib.sha256_file(PROTOCOL_DOCUMENT)}",
        "authorised: densification_grid",
        "authorisation_date: 2026-07-24",
        "authorisation_record: docs/RESEARCH_LOG.md#2026-07-24-node-sensor-density-scaling-pilot-and-tier-sign-off",
        "large_scale_tier_status: deferred_not_run_by_this_script",
        "primary_environment:",
        "  python: 3.12.10",
        "  numpy: 2.0.0",
        "  scipy: 1.14.0",
        "  pandas: 2.2.2",
        "  networkx: 3.6.1",
        "  matplotlib: 3.9.0",
        "  scikit_learn: 1.5.1",
        f"densification_sizes: {list(DENSIFICATION_SIZES)}",
        f"densification_seeds: {list(DENSIFICATION_SEEDS)}",
        "initialization_policies: [zero_start, flow_derived]",
        "cases_per_network: 11",
        "densification_primary_attempts: 2200",
        "solver:",
        "  backend: scipy.optimize.root",
        "  method: hybr",
        f"  root_tolerance: {lib.ROOT_TOLERANCE}",
        f"  maxfev: {lib.MAXFEV}",
        f"  project_tolerance_m3s: {lib.PROJECT_TOLERANCE_M3S}",
        f"  energy_tolerance_m: {lib.ENERGY_TOLERANCE_M}",
        f"  balance_tolerance_m3s: {lib.BALANCE_TOLERANCE_M3S}",
        f"sensitivity_epsilon_m3s: {lib.SENSITIVITY_EPSILON_M3S}",
        "source_hashes:",
        *(f"  {relative}: {digest}" for relative, digest in lib.SOURCE_HASHES.items()),
        "gis_hashes:",
        *(f"  {name}: {digest}" for name, digest in lib.GIS_HASHES.items()),
    ]
    (output / "protocol_snapshot.yaml").write_text("\n".join(lines) + "\n", encoding="utf-8")


def plot_figures(output: Path, attempts: pd.DataFrame, conv: pd.DataFrame, rescue: pd.DataFrame, beli: pd.DataFrame) -> None:
    import os

    os.environ.setdefault("MPLCONFIGDIR", "/tmp/p4p-nsds-mpl")
    os.environ.setdefault("XDG_CACHE_HOME", "/tmp/p4p-nsds-cache")
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    figures = output / "figures"
    figures.mkdir(exist_ok=True)

    fig, axis = plt.subplots(figsize=(8.4, 4.8))
    for policy, marker in (("zero_start", "o"), ("flow_derived", "s")):
        part = conv[conv["initialization_policy"] == policy].sort_values("network_size")
        axis.plot(part["network_size"], part["convergence_rate"], marker=marker, label=policy)
    axis.set_ylim(0, 1.05)
    axis.set_xlabel("Network size")
    axis.set_ylabel("Primary convergence rate")
    axis.set_title("Densification grid: convergence by size and policy (11 cases x 10 seeds)")
    axis.legend()
    fig.tight_layout()
    fig.savefig(figures / "convergence_by_size_and_policy.png", dpi=220)
    plt.close(fig)

    agg = rescue[rescue["network_seed"] == "all"].sort_values("network_size") if "network_seed" in rescue.columns else rescue
    agg = agg[agg["tier"] == "densification"] if "tier" in agg.columns else agg
    fig, axis = plt.subplots(figsize=(7.6, 4.6))
    width = 0.35
    x = np.arange(len(agg))
    axis.bar(x - width / 2, agg["zero_start_failures"], width, label="zero_start failures")
    axis.bar(x + width / 2, agg["recovered_by_flow_derived"], width, label="recovered by flow_derived")
    axis.set_xticks(x, agg["network_size"].astype(int).astype(str))
    axis.set_xlabel("Network size")
    axis.set_ylabel("Case count")
    axis.set_title("Densification grid: rescue analysis")
    axis.legend()
    fig.tight_layout()
    fig.savefig(figures / "rescue_analysis.png", dpi=220)
    plt.close(fig)

    history_path = output / "function_evaluation_history.csv"
    fig, axis = plt.subplots(figsize=(7.6, 4.8))
    if history_path.exists():
        history = pd.read_csv(history_path)
        selected = history[(history["case_id"] == "pair_q00_q100") & (history["initialization_policy"] == "flow_derived")]
        for size, group in selected.groupby("network_size", sort=True):
            sample_seed = group["network_seed"].iloc[0]
            single = group[group["network_seed"] == sample_seed]
            axis.plot(single["evaluation_index"], np.maximum(single["scaled_continuity_linf"], 1e-18), label=f"n{size}")
        axis.set_yscale("log")
    axis.set_xlabel("Residual-function evaluation")
    axis.set_ylabel("Scaled continuity L-inf")
    axis.set_title("flow_derived evaluation histories, fixed near/far pair (one seed per size)")
    axis.legend(ncol=2, fontsize=8)
    fig.tight_layout()
    fig.savefig(figures / "residual_trajectories.png", dpi=220)
    plt.close(fig)

    fig, axis = plt.subplots(figsize=(7.6, 4.6))
    for converged, marker, label in ((True, "o", "Converged"), (False, "x", "Failed")):
        for policy, color in (("zero_start", "#0072B2"), ("flow_derived", "#D55E00")):
            part = attempts[(attempts["primary_converged"] == converged) & (attempts["initialization_policy"] == policy)]
            axis.scatter(part["network_size"], part["final_scaled_continuity_linf"].clip(lower=1e-12), marker=marker, color=color, alpha=0.4, s=14, label=f"{policy} {label.lower()}" if converged else None)
    axis.set_yscale("log")
    axis.set_xlabel("Network size")
    axis.set_ylabel("Final scaled continuity L-inf")
    axis.set_title("Densification grid: final residual by size (proxy for conditioning)")
    fig.tight_layout()
    fig.savefig(figures / "jacobian_condition_by_size.png", dpi=220)
    plt.close(fig)

    fig, axis = plt.subplots(figsize=(7.6, 4.6))
    rate_by_size = beli[beli["tier"] == "densification"].groupby("network_size")["b_eligible"].mean().sort_index()
    axis.bar(rate_by_size.index.astype(str), rate_by_size.values, color="#009E73")
    axis.set_ylim(0, 1.05)
    axis.set_xlabel("Network size")
    axis.set_ylabel("B-eligibility rate (of 10 seeds)")
    axis.set_title("Densification grid: B-eligibility rate by size")
    fig.tight_layout()
    fig.savefig(figures / "b_eligibility_by_size.png", dpi=220)
    plt.close(fig)


def finalize(output: Path) -> None:
    attempts = pd.read_csv(output / "attempt_diagnostics.csv")
    conv = pd.read_csv(output / "convergence_by_size_and_policy.csv")
    rescue = pd.read_csv(output / "rescue_analysis.csv")
    beli = pd.read_csv(output / "b_eligibility_manifest.csv")
    sens = pd.read_csv(output / "sensitivity_eligibility.csv")
    taxonomy = pd.read_csv(output / "failure_taxonomy.csv")

    plot_figures(output, attempts, conv, rescue, beli)

    degraded_by_policy = {}
    for policy, group in conv.groupby("initialization_policy"):
        degraded = group[group["degraded_by_frozen_definition"]].sort_values("network_size")
        degraded_by_policy[policy] = int(degraded["network_size"].iloc[0]) if not degraded.empty else None

    b_eligible_count = int(beli["b_eligible"].sum())
    payload = {
        "protocol_id": PROTOCOL_ID,
        "tier": "densification",
        "completion_status": "densification_tier_complete_pending_review",
        "large_scale_tier_status": "deferred",
        "authorisation_record": "docs/RESEARCH_LOG.md 2026-07-24",
        "networks_generated": 100,
        "primary_attempts": int(len(attempts)),
        "primary_attempts_expected": 2200,
        "all_attempts_retained": len(attempts) == 2200,
        "convergence_by_policy": {
            policy: {
                "converged": int(group["converged"].sum()),
                "attempted": int(group["attempted"].sum()),
                "rate": float(group["converged"].sum() / group["attempted"].sum()),
            }
            for policy, group in conv.groupby("initialization_policy")
        },
        "first_degraded_size_by_policy": degraded_by_policy,
        "rescue": {
            "zero_start_failures": int(rescue[(rescue["network_seed"] != "all")]["zero_start_failures"].sum()) if "network_seed" in rescue.columns else None,
            "recovered_by_flow_derived": int(rescue[(rescue["network_seed"] != "all")]["recovered_by_flow_derived"].sum()) if "network_seed" in rescue.columns else None,
            "flow_derived_only_failures_lost_vs_zero_start": int(rescue[(rescue["network_seed"] != "all")]["flow_derived_only_failures_lost_vs_zero_start"].sum()) if "network_seed" in rescue.columns else None,
        },
        "sensitivity_eligibility": {
            "cells_with_flow_derived_baseline_converged": int(beli["flow_derived_baseline_converged"].sum()),
            "cells_tested_for_columns": int((beli["flow_derived_baseline_converged"]).sum()),
            "cells_b_eligible": b_eligible_count,
            "b_eligibility_rate_of_100": b_eligible_count / 100.0,
            "columns_attempted": int(len(sens)),
            "columns_converged": int(sens["primary_converged"].sum()) if len(sens) else 0,
        },
        "failure_taxonomy_counts": taxonomy.groupby("failure_category")["attempt_count"].sum().to_dict(),
        "thresholds_unchanged": True,
        "warm_start_disabled_for_primary_arms": True,
        "retry_disabled": True,
        "claim_boundary": (
            "Controlled synthetic numerical behaviour of the current local head-based solver across "
            "independently generated seeds on the densified 45-90 node family only; not field, "
            "absolute-pressure, operational, or large-scale (150-700 node) validity. The large-scale "
            "tier is deferred and unresolved."
        ),
    }
    (output / "nsds_summary.json").write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")

    readout_lines = [
        "# Node-Sensor Density Scaling — Densification Grid Readout",
        "",
        "## Scope",
        "",
        "This closes out the densification tier only (10 sizes x 10 seeds, 100 "
        "networks, 2,200 primary attempts), authorised 2026-07-24. The large-scale "
        "tier (150-700 node, 550 attempts) remains deferred and is not covered here.",
        "",
        "## Convergence by policy",
        "",
        "| Policy | Converged / attempted | Rate |",
        "| --- | ---: | ---: |",
        *(
            f"| {policy} | {stats['converged']} / {stats['attempted']} | {stats['rate']:.1%} |"
            for policy, stats in payload["convergence_by_policy"].items()
        ),
        "",
        f"First degraded size (frozen definition): zero_start = "
        f"{degraded_by_policy.get('zero_start')}, flow_derived = {degraded_by_policy.get('flow_derived')}.",
        "",
        "## Rescue",
        "",
        f"zero_start failures: {payload['rescue']['zero_start_failures']}; recovered by flow_derived: "
        f"{payload['rescue']['recovered_by_flow_derived']}; lost successes: "
        f"{payload['rescue']['flow_derived_only_failures_lost_vs_zero_start']}.",
        "",
        "## Sensitivity-eligibility and B-eligibility",
        "",
        f"{payload['sensitivity_eligibility']['cells_with_flow_derived_baseline_converged']}/100 cells reached "
        f"a converged flow_derived baseline and were attempted for sensitivity eligibility. "
        f"{b_eligible_count}/100 cells (rate {b_eligible_count/100.0:.1%}) are B-eligible: every "
        "non-source candidate-node finite-difference column converged. This is the realised rate that "
        "supersedes the pilot's 4-cell (25%) estimate.",
        "",
        "## Claim boundary",
        "",
        payload["claim_boundary"],
    ]
    (output / "NSDS_READOUT.md").write_text("\n".join(readout_lines) + "\n", encoding="utf-8")

    manifest_path = output / "artifact_manifest.json"
    rows = []
    for path in sorted(output.rglob("*")):
        if not path.is_file() or path == manifest_path:
            continue
        rows.append({"path": str(path.relative_to(output)), "sha256": lib.sha256_file(path), "bytes": path.stat().st_size})
    manifest_path.write_text(
        json.dumps({"protocol_id": PROTOCOL_ID, "tier": "densification", "artifact_count_excluding_manifest": len(rows), "artifacts": rows}, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.ArgumentDefaultsHelpFormatter)
    parser.add_argument("--stage", choices=("generate", "solve", "sensitivity", "finalize", "all"), default="all")
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT)
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    output = args.output_dir.resolve()
    lib.verify_frozen_sources()
    if args.stage in {"generate", "all"}:
        output.mkdir(parents=True, exist_ok=True)
        if not (output / "protocol_snapshot.yaml").exists():
            write_protocol_snapshot(output)
        generate_networks(output)
        write_manifests(output)
    if args.stage in {"solve", "all"}:
        run_primary_solves(output)
    if args.stage in {"sensitivity", "all"}:
        run_sensitivity_eligibility(output)
    if args.stage in {"finalize", "all"}:
        finalize(output)


if __name__ == "__main__":
    main()
