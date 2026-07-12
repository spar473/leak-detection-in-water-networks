#!/usr/bin/env python3
"""Audit a clean Phase 2 reproduction against the retained evidence package."""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
from typing import Any

import pandas as pd
from pandas.testing import assert_frame_equal

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_AUTHORITY = ROOT / "results" / "next_phase" / "hydraulic_numerical_stability_v1"
DEFAULT_REPRODUCTION = Path("/tmp/p4p-phase2-reproduction")
DEFAULT_PUBLICATION_AUTHORITY = ROOT / "results" / "next_phase" / "phase2_publication_figures"
DEFAULT_PUBLICATION_REPRODUCTION = Path("/tmp/p4p-phase2-publication-reproduction")


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def hydraulic_projection(data: dict[str, Any]) -> dict[str, Any]:
    return {
        "num_nodes": data["num_nodes"],
        "num_edges": data["num_edges"],
        "directed": data["directed"],
        "nodes": [
            {
                "id": node["id"],
                "type": node["type"],
                "demand": node["demand"],
                "x": node.get("x"),
                "y": node.get("y"),
            }
            for node in data["nodes"]
        ],
        "edges": [
            {
                "source": edge["source"],
                "target": edge["target"],
                "length": edge["length"],
                "diameter": edge["diameter"],
                "roughness": edge["roughness"],
                "pipe_id": edge.get("pipe_id"),
            }
            for edge in data["edges"]
        ],
        "source_node": data["metadata"]["source_node"],
        "seed": data["metadata"]["seed"],
        "target_nodes": data["metadata"]["target_nodes"],
        "population_equivalent": data["metadata"]["population_equivalent"],
    }


def material_differences(left: dict[str, Any], right: dict[str, Any]) -> list[dict[str, Any]]:
    rows = []
    for index, (left_edge, right_edge) in enumerate(zip(left["edges"], right["edges"], strict=True)):
        if left_edge.get("material") != right_edge.get("material"):
            rows.append(
                {
                    "edge_index": index,
                    "pipe_id": left_edge.get("pipe_id"),
                    "authoritative_material": left_edge.get("material"),
                    "reproduced_material": right_edge.get("material"),
                }
            )
    return rows


def csv_scientific_equal(left: Path, right: Path, drop_columns: list[str]) -> bool:
    left_frame = pd.read_csv(left).drop(columns=drop_columns, errors="ignore")
    right_frame = pd.read_csv(right).drop(columns=drop_columns, errors="ignore")
    try:
        assert_frame_equal(left_frame, right_frame, check_exact=True)
    except AssertionError:
        return False
    return True


def audit(
    authority: Path,
    reproduction: Path,
    publication_authority: Path = DEFAULT_PUBLICATION_AUTHORITY,
    publication_reproduction: Path = DEFAULT_PUBLICATION_REPRODUCTION,
) -> dict[str, Any]:
    exact_files = (
        "protocol_snapshot.yaml",
        "case_manifest.csv",
        "function_evaluation_history.csv",
        "node_states.csv",
        "pipe_states.csv",
        "failure_taxonomy.csv",
        "baseline_summary.json",
        "intervention_protocol.yaml",
        "epanet_full_size_supplement_protocol.yaml",
        "epanet_full_size_summary.json",
    )
    exact_checks = {name: (authority / name).read_bytes() == (reproduction / name).read_bytes() for name in exact_files}
    scientific_csvs = {
        "attempt_diagnostics.csv": ["elapsed_seconds", "network_sha256"],
        "convergence_by_size.csv": ["elapsed_seconds_total"],
        "intervention_attempts.csv": ["elapsed_seconds"],
        "intervention_comparison.csv": ["median_elapsed_seconds"],
        "epanet_diagnostic_comparison.csv": ["epanet_elapsed_seconds"],
        "epanet_full_size_diagnostic_comparison.csv": ["epanet_elapsed_seconds"],
    }
    scientific_checks = {
        name: csv_scientific_equal(authority / name, reproduction / name, columns)
        for name, columns in scientific_csvs.items()
    }
    network_checks = []
    all_material_differences = []
    for size in (45, 60, 75, 90, 100, 125, 150):
        relative = Path("generated_networks") / f"n{size}" / "network.json"
        left_path = authority / relative
        right_path = reproduction / relative
        left = json.loads(left_path.read_text(encoding="utf-8"))
        right = json.loads(right_path.read_text(encoding="utf-8"))
        differences = material_differences(left, right)
        for difference in differences:
            all_material_differences.append({"network_size": size, **difference})
        network_checks.append(
            {
                "network_size": size,
                "byte_identical": left_path.read_bytes() == right_path.read_bytes(),
                "hydraulic_projection_identical": hydraulic_projection(left) == hydraulic_projection(right),
                "material_label_differences": len(differences),
            }
        )
    figure_checks = {}
    for path in sorted((authority / "figures").glob("*.png")):
        relative = path.relative_to(authority)
        figure_checks[str(relative)] = sha256_file(path) == sha256_file(reproduction / relative)
    publication_checks = {}
    for path in sorted(publication_authority.glob("*")):
        if path.is_file():
            publication_checks[path.name] = sha256_file(path) == sha256_file(publication_reproduction / path.name)
    authority_summary = json.loads((authority / "phase2_summary.json").read_text(encoding="utf-8"))
    reproduced_summary = json.loads((reproduction / "phase2_summary.json").read_text(encoding="utf-8"))
    summary_keys = (
        "completion_status",
        "phase2c_classification",
        "best_intervention",
        "best_intervention_converged",
        "best_intervention_attempted",
        "best_intervention_recovered_failures",
        "best_intervention_lost_successes",
        "epanet_cases",
        "epanet_converged",
        "epanet_classification_counts",
        "epanet_max_continuity_linf",
        "epanet_full_size_cases",
        "epanet_full_size_converged",
        "epanet_full_size_local_failures_compared",
        "epanet_full_size_classification_counts",
        "epanet_full_size_max_continuity_linf",
        "epanet_original_33_case_table_replaced",
    )
    summary_checks = {key: authority_summary[key] == reproduced_summary[key] for key in summary_keys}
    all_scientific = (
        all(exact_checks.values())
        and all(scientific_checks.values())
        and all(row["hydraulic_projection_identical"] for row in network_checks)
        and all(figure_checks.values())
        and bool(publication_checks)
        and all(publication_checks.values())
        and all(summary_checks.values())
    )
    return {
        "protocol_id": "hydraulic_numerical_stability_v1",
        "status": (
            "scientific_outputs_reproduced_nonhydraulic_material_labels_nondeterministic"
            if all_scientific and all_material_differences
            else "scientific_outputs_reproduced"
            if all_scientific
            else "reproduction_failed"
        ),
        "scientific_outputs_reproduced": all_scientific,
        "exact_file_checks": exact_checks,
        "scientific_csv_checks": scientific_checks,
        "network_checks": network_checks,
        "nonhydraulic_material_label_differences": all_material_differences,
        "figure_byte_checks": figure_checks,
        "publication_figure_byte_checks": publication_checks,
        "summary_checks": summary_checks,
        "runtime_columns_excluded_from_exact_comparison": {
            "attempt_diagnostics.csv": ["elapsed_seconds"],
            "convergence_by_size.csv": ["elapsed_seconds_total"],
            "intervention_attempts.csv": ["elapsed_seconds"],
            "intervention_comparison.csv": ["median_elapsed_seconds"],
            "epanet_diagnostic_comparison.csv": ["epanet_elapsed_seconds"],
            "epanet_full_size_diagnostic_comparison.csv": ["epanet_elapsed_seconds"],
        },
        "network_sha256_excluded_reason": "Nonhydraulic material labels vary while hydraulic projections are identical.",
    }


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--authority", type=Path, default=DEFAULT_AUTHORITY)
    parser.add_argument("--reproduction", type=Path, default=DEFAULT_REPRODUCTION)
    parser.add_argument("--output", type=Path, default=None)
    parser.add_argument("--publication-authority", type=Path, default=DEFAULT_PUBLICATION_AUTHORITY)
    parser.add_argument("--publication-reproduction", type=Path, default=DEFAULT_PUBLICATION_REPRODUCTION)
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    result = audit(
        args.authority.resolve(),
        args.reproduction.resolve(),
        args.publication_authority.resolve(),
        args.publication_reproduction.resolve(),
    )
    output = args.output or args.authority / "reproduction_audit.json"
    output.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps({"status": result["status"], "scientific_outputs_reproduced": result["scientific_outputs_reproduced"]}))
    if not result["scientific_outputs_reproduced"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
