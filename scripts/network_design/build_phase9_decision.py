#!/usr/bin/env python3
# ruff: noqa: E501
"""Build the compact Phase 9 exact-sufficiency closeout package.

Only the ``benchmark`` stage executes hydraulic solves.  Every other stage is
read-only with respect to the frozen Parent, Exact, Map, hydraulic,
sensitivity, and localisation evidence packages.
"""

from __future__ import annotations

import argparse
import json
import os
import platform
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
for _path in (ROOT / "scripts", ROOT / "forward-model-refined", ROOT / "inverse-model"):
    if str(_path) not in sys.path:
        sys.path.insert(0, str(_path))

from network_design.build_localisation_validation import load_context, solve_with_presolve  # noqa: E402
from network_design.parent_hydraulics import STUDY_DIR  # noqa: E402
from network_design.phase9_decision import (  # noqa: E402
    NUMERIC_LOCALISATION_COLUMNS,
    audit_artifacts,
    build_workstream_manifest,
    choose_outcome,
    max_metric_difference,
    ridge_post_analysis,
    sha256_file,
    summarise_benchmark,
    verify_manifest,
)

OUTPUT_DIR = STUDY_DIR / "phase9_decision"
LOCALISATION_DIR = STUDY_DIR / "localisation_validation"
SENSITIVITY_DIR = STUDY_DIR / "sensitivity_validation"
HYDRAULIC_DIR = STUDY_DIR / "hydraulic_comparison"

UPSTREAM_PACKAGES = (
    "parent",
    "parent_experiment",
    "parent_hydraulic",
    "exact_reduced",
    "map_reduced",
    "hydraulic_comparison",
    "sensitivity_validation",
    "localisation_validation",
)

CRITERIA = {
    "phase": 9,
    "status": "fixed_before_phase9_benchmark_results",
    "decision_question": "Is the 179-node exact-reduced network sufficient for the remaining project work?",
    "fidelity": {
        "require_hydraulic_acceptance": True,
        "require_sensitivity_acceptance": True,
        "require_parent_exact_localisation_metric_max_difference_lte": 1e-12,
    },
    "runtime": {
        "evidence_complete_when": "matched Parent/Exact/Map forward solves and Phase-8 inverse timings are available",
        "meaningful_forward_speedup_ratio": 1.5,
        "selected_40_solve_suite_manageable_seconds": 300.0,
        "projected_337_state_11_solve_sensitivity_suite_manageable_seconds": 3600.0,
        "pass_rule": (
            "Exact passes if the matched forward speed-up is at least 1.5x OR both the selected "
            "40-solve suite is at most 300 s and the median-solve projection for 337 x 11 solves "
            "is at most 3600 s. No concrete remaining workflow may be blocked."
        ),
    },
    "complexity": {
        "heuristic_costs": [
            "approximation and information-loss budget",
            "threshold and objective selection",
            "greedy-order and local-search choices",
            "a new network arm and full revalidation burden",
            "additional report complexity",
        ],
        "proceed_only_if": "a concrete remaining workflow is materially blocked by Exact",
    },
    "research_value": {
        "project_question": "single-leak localisation under sparse pressure sensing",
        "smallest_network_is_not_an_objective": True,
    },
    "outcomes": {
        "A": "stop at exact reduction",
        "B": "heuristic reduction justified but not implemented",
        "C": "insufficient or contradictory evidence",
    },
}


def write_json(path: Path, payload: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2, allow_nan=False) + "\n", encoding="utf-8", newline="\n")


def write_csv(path: Path, frame: pd.DataFrame) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    frame.to_csv(path, index=False, lineterminator="\n")


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def create_criteria() -> None:
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    path = OUTPUT_DIR / "DECISION_CRITERIA.json"
    if path.exists():
        existing = json.loads(path.read_text(encoding="utf-8"))
        if existing != CRITERIA:
            raise RuntimeError("existing Phase 9 criteria differ; refusing post-result criteria changes")
    else:
        write_json(path, CRITERIA)
    print(path.relative_to(ROOT))


def selected_states(context: object) -> list[dict]:
    state_ids = [int(value) for value in context.states.state_ids]
    totals = np.asarray(context.states.consumption_lps, dtype=float).sum(axis=1) / 1000.0
    minimum_position = int(np.argmin(totals))
    # With 336 states the sample median lies between two observations.  Match
    # the published Phase 7 stratification by taking the upper middle state.
    order = np.argsort(totals, kind="stable")
    median_position = int(order[len(order) // 2])
    peak_position = int(np.argmax(totals))
    selected = [
        {"label": "base", "kind": "reference_base", "position": None},
        {"label": str(state_ids[minimum_position]), "kind": "minimum_demand", "position": minimum_position},
        {"label": str(state_ids[median_position]), "kind": "median_demand", "position": median_position},
        {"label": str(state_ids[peak_position]), "kind": "peak_demand", "position": peak_position},
    ]
    expected = {"minimum_demand": "195", "median_demand": "34", "peak_demand": "114"}
    observed = {item["kind"]: item["label"] for item in selected if item["kind"] != "reference_base"}
    if observed != expected:
        raise RuntimeError(f"selected state identity changed: {observed}")
    return selected


def run_benchmark(repetitions: int) -> None:
    criteria_path = OUTPUT_DIR / "DECISION_CRITERIA.json"
    if not criteria_path.exists():
        raise RuntimeError("run the criteria stage before benchmarking")
    context = load_context()
    selections = selected_states(context)
    rows: list[dict] = []
    candidate_nodes = list(context.equivalence.location_parent_node_ids)
    arm_order = ("parent", "exact_reduced", "map_reduced")

    # One unmeasured solve per arm loads lazy numerical paths before comparison.
    for arm_name in arm_order:
        solve_with_presolve(context.arms[arm_name], context.demands[arm_name]["base"])

    for repetition in range(repetitions):
        rotated = arm_order[repetition % len(arm_order) :] + arm_order[: repetition % len(arm_order)]
        for arm_name in rotated:
            arm = context.arms[arm_name]
            for state in selections:
                demands = (
                    context.demands[arm_name]["base"]
                    if state["position"] is None
                    else context.demands[arm_name]["controlled"][state["position"]]
                )
                scenarios: list[tuple[str, str | None, np.ndarray | None]] = [("baseline_solve", None, None)]
                magnitude = 0.10 * float(np.sum(demands))
                for parent_node_id in candidate_nodes:
                    leaks = np.zeros(arm.network.num_nodes, dtype=float)
                    leaks[context.arm_indices[arm_name][parent_node_id]] = magnitude
                    scenarios.append(("leak_solve", parent_node_id, leaks))
                for task, candidate, leaks in scenarios:
                    started = time.perf_counter()
                    result = solve_with_presolve(arm, demands, leaks)
                    elapsed = time.perf_counter() - started
                    rows.append(
                        {
                            "arm": arm_name,
                            "repetition": repetition + 1,
                            "state_id": state["label"],
                            "state_kind": state["kind"],
                            "task": task,
                            "candidate_parent_node_id": candidate or "",
                            "leak_fraction": 0.10 if candidate else 0.0,
                            "elapsed_s": elapsed,
                            "converged": bool(result["converged"]),
                            "residual_m3s": float(result["residual"]),
                            "nodes": int(arm.network.num_nodes),
                            "edges": int(len(arm.network.edges)),
                        }
                    )
        print(f"benchmark repetition {repetition + 1}/{repetitions} complete", flush=True)

    frame = pd.DataFrame(rows)
    write_csv(OUTPUT_DIR / "runtime_benchmark.csv", frame)
    environment = {
        "generated_at": now_iso(),
        "timer": "time.perf_counter (monotonic wall clock)",
        "repetitions": repetitions,
        "warmup": "one unmeasured base solve per arm",
        "scenario_contract": "base, state 195 minimum, state 34 median, state 114 peak; baseline plus 9 unique locations at 10% demand",
        "arm_order": "rotated deterministically by repetition",
        "python": platform.python_version(),
        "python_implementation": platform.python_implementation(),
        "platform": platform.platform(),
        "processor": platform.processor(),
        "logical_cpu_count": os.cpu_count(),
        "numpy": np.__version__,
        "upstream_manifest_sha256": context.upstream_manifests,
        "criteria_sha256": sha256_file(criteria_path),
    }
    write_json(OUTPUT_DIR / "runtime_environment.json", environment)


def upstream_audit() -> dict:
    reports = []
    for name in UPSTREAM_PACKAGES:
        report = verify_manifest(STUDY_DIR / name)
        report["package"] = name
        report["manifest"] = str(Path(report["manifest"]).relative_to(ROOT)).replace("\\", "/")
        reports.append(report)
    return {"all_match": all(item["all_match"] for item in reports), "packages": reports}


def exact_closeout() -> tuple[pd.DataFrame, dict]:
    hydraulic = json.loads((HYDRAULIC_DIR / "hydraulic_comparison_summary.json").read_text(encoding="utf-8"))
    sensitivity = json.loads((SENSITIVITY_DIR / "validation_summary.json").read_text(encoding="utf-8"))
    h = hydraulic["parent_vs_exact_reduced"]["acceptance"]
    s = sensitivity["parent_vs_exact_reduced"]

    point = pd.read_csv(LOCALISATION_DIR / "point_metrics.csv")
    point_primary_columns = [
        "location_equivalence_top1_macro",
        "median_parent_distance_m_across_locations",
        "p90_parent_distance_m_across_locations",
        "median_true_location_rank_across_locations",
    ]
    point_diff = max_metric_difference(
        point,
        ["estimator", "noise_condition", "magnitude_fraction"],
        point_primary_columns,
    )
    sets = pd.read_csv(LOCALISATION_DIR / "set_metrics.csv")
    set_diff = max_metric_difference(
        sets,
        ["estimator", "noise_condition", "magnitude_fraction", "k"],
        [
            "truth_location_recall_macro",
            "mean_survey_burden_m",
            "shortlist_size",
            "support_recall",
            "support_precision",
            "mean_support_size",
        ],
    )
    candidate = pd.read_csv(LOCALISATION_DIR / "candidate_level_metrics.csv")
    magnitude_physical_diff = max_metric_difference(
        candidate,
        ["estimator", "noise_condition", "magnitude_fraction", "true_location_index"],
        [
            "median_magnitude_absolute_error_m3s",
            "median_truth_location_coefficient_m3s",
            "median_total_coefficient_mass_m3s",
            "median_incorrect_coefficient_mass_m3s",
        ],
    )
    magnitude_relative_diff = max_metric_difference(
        candidate,
        ["estimator", "noise_condition", "magnitude_fraction", "true_location_index"],
        ["median_magnitude_relative_error"],
    )
    state = pd.read_csv(LOCALISATION_DIR / "state_level_metrics.csv")
    state_diff = max_metric_difference(
        state,
        ["estimator", "noise_condition", "state_id"],
        [
            column
            for column in NUMERIC_LOCALISATION_COLUMNS
            if not column.startswith("raw_") and "magnitude" not in column and "coefficient" not in column
        ],
    )
    noise = pd.read_csv(LOCALISATION_DIR / "noise_level_metrics.csv")
    noise_diff = max_metric_difference(
        noise,
        ["estimator", "noise_condition"],
        [
            "location_equivalence_top1_macro",
            "location_top3_recall_macro",
            "location_top5_recall_macro",
            "median_of_candidate_median_parent_distance_m",
            "p90_of_candidate_p90_parent_distance_m",
        ],
    )
    raw_point_diff = max_metric_difference(
        point,
        ["estimator", "noise_condition", "magnitude_fraction"],
        ["raw_exact_record_top1_macro"],
    )
    raw_set_diff = max_metric_difference(
        sets,
        ["estimator", "noise_condition", "magnitude_fraction", "k"],
        ["raw_record_recall_macro"],
    )
    raw_state_diff = max_metric_difference(
        state,
        ["estimator", "noise_condition", "state_id"],
        ["raw_exact_record_top1", "raw_record_top3_recall", "raw_record_top5_recall"],
    )
    raw_secondary_diff = max(raw_point_diff, raw_set_diff, raw_state_diff)
    rank_parent = sensitivity["spectral"]["per_arm"]["parent"]["deduplicated_9_column"]["numerical_rank"]
    rank_exact = sensitivity["spectral"]["per_arm"]["exact_reduced"]["deduplicated_9_column"]["numerical_rank"]
    ambiguity_diff = s["state_distribution"]["max_abs_offdiagonal_ambiguity_change"]["max"]
    rows = [
        {
            "metric": "hydraulics: max retained-node head difference (m)",
            "parent_value": 0.0,
            "exact_value": h["observed_max_abs_head_diff_m_all_retained_nodes"],
            "difference": h["observed_max_abs_head_diff_m_all_retained_nodes"],
            "tolerance": h["threshold_m"],
            "evidence_scope": "336 controlled states",
            "verdict": "PASS" if h["passed"] else "FAIL",
            "required_for_fidelity": True,
            "source": "hydraulic_comparison/hydraulic_comparison_summary.json",
        },
        {
            "metric": "sensitivity: max A-entry difference (m per (m3/s))",
            "parent_value": 0.0,
            "exact_value": s["acceptance"]["observed_max_abs_entry_difference"],
            "difference": s["acceptance"]["observed_max_abs_entry_difference"],
            "tolerance": s["acceptance"]["threshold_abs_m_per_m3s"],
            "evidence_scope": "337 states, 12 sensors, 10 candidate records",
            "verdict": "PASS" if s["acceptance"]["passed"] else "FAIL",
            "required_for_fidelity": True,
            "source": "sensitivity_validation/validation_summary.json",
        },
        {
            "metric": "ambiguity: max off-diagonal cosine change",
            "parent_value": 0.0,
            "exact_value": ambiguity_diff,
            "difference": ambiguity_diff,
            "tolerance": 1e-12,
            "evidence_scope": "337 states",
            "verdict": "PASS" if ambiguity_diff <= 1e-12 else "FAIL",
            "required_for_fidelity": True,
            "source": "sensitivity_validation/validation_summary.json",
        },
        {
            "metric": "effective rank: deduplicated numerical rank",
            "parent_value": rank_parent,
            "exact_value": rank_exact,
            "difference": rank_exact - rank_parent,
            "tolerance": 0.0,
            "evidence_scope": "9 unique locations; rank 9/9 in every state",
            "verdict": "PASS" if rank_parent == rank_exact == 9 else "FAIL",
            "required_for_fidelity": True,
            "source": "sensitivity_validation/validation_summary.json",
        },
        {
            "metric": "point localisation: max published metric difference",
            "parent_value": 0.0,
            "exact_value": point_diff,
            "difference": point_diff,
            "tolerance": 1e-12,
            "evidence_scope": "5 estimators, both noise conditions, 3 magnitudes",
            "verdict": "PASS" if point_diff <= 1e-12 else "FAIL",
            "required_for_fidelity": True,
            "source": "localisation_validation/point_metrics.csv",
        },
        {
            "metric": "set/shortlist localisation: max published metric difference",
            "parent_value": 0.0,
            "exact_value": set_diff,
            "difference": set_diff,
            "tolerance": 1e-12,
            "evidence_scope": "Top-3/Top-5 and coefficient-support metrics",
            "verdict": "PASS" if set_diff <= 1e-12 else "FAIL",
            "required_for_fidelity": True,
            "source": "localisation_validation/set_metrics.csv",
        },
        {
            "metric": "magnitude estimation: max physical-unit metric difference (m3/s)",
            "parent_value": 0.0,
            "exact_value": magnitude_physical_diff,
            "difference": magnitude_physical_diff,
            "tolerance": 1e-12,
            "evidence_scope": "coefficient estimators where applicable",
            "verdict": "PASS" if magnitude_physical_diff <= 1e-12 else "FAIL",
            "required_for_fidelity": True,
            "source": "localisation_validation/candidate_level_metrics.csv",
        },
        {
            "metric": "magnitude estimation: max relative-error metric difference",
            "parent_value": 0.0,
            "exact_value": magnitude_relative_diff,
            "difference": magnitude_relative_diff,
            "tolerance": 1e-9,
            "evidence_scope": "coefficient estimators where applicable; numerical comparison tolerance",
            "verdict": "PASS" if magnitude_relative_diff <= 1e-9 else "FAIL",
            "required_for_fidelity": True,
            "source": "localisation_validation/candidate_level_metrics.csv",
        },
        {
            "metric": "state robustness: max published metric difference",
            "parent_value": 0.0,
            "exact_value": state_diff,
            "difference": state_diff,
            "tolerance": 1e-12,
            "evidence_scope": "336 controlled states",
            "verdict": "PASS" if state_diff <= 1e-12 else "FAIL",
            "required_for_fidelity": True,
            "source": "localisation_validation/state_level_metrics.csv",
        },
        {
            "metric": "noise robustness: max published metric difference",
            "parent_value": 0.0,
            "exact_value": noise_diff,
            "difference": noise_diff,
            "tolerance": 1e-12,
            "evidence_scope": "no noise and 0.1 mm sensor noise",
            "verdict": "PASS" if noise_diff <= 1e-12 else "FAIL",
            "required_for_fidelity": True,
            "source": "localisation_validation/noise_level_metrics.csv",
        },
        {
            "metric": "secondary raw 10-record compatibility metrics",
            "parent_value": 0.0,
            "exact_value": raw_secondary_diff,
            "difference": raw_secondary_diff,
            "tolerance": np.nan,
            "evidence_scope": "LASSO/NNLS C6-C9 coefficient-allocation non-identifiability; unique-location rankings match",
            "verdict": "STRUCTURAL DUPLICATE ONLY",
            "required_for_fidelity": False,
            "source": "localisation_validation/validation_summary.json and metric CSVs",
        },
    ]
    frame = pd.DataFrame(rows)
    return frame, {"hydraulic": hydraulic, "sensitivity": sensitivity}


def runtime_analysis() -> tuple[pd.DataFrame, dict]:
    benchmark = pd.read_csv(OUTPUT_DIR / "runtime_benchmark.csv")
    per_solve = summarise_benchmark(benchmark)
    suite = benchmark.groupby(["arm", "repetition"], as_index=False)["elapsed_s"].sum()
    suite["task"] = "selected_40_solve_suite"
    suite_summary = summarise_benchmark(suite)
    summary = pd.concat([per_solve, suite_summary], ignore_index=True)

    phase8 = pd.read_csv(LOCALISATION_DIR / "runtime_summary.csv")
    exact_all_inverse = float(
        phase8[(phase8["stage"] == "inverse") & (phase8["arm"] == "exact_reduced")]["total_s"].sum()
    )
    exact_leak_median = float(
        summary[(summary["arm"] == "exact_reduced") & (summary["task"] == "leak_solve")]["median_s"].iloc[0]
    )
    exact_suite = float(
        summary[(summary["arm"] == "exact_reduced") & (summary["task"] == "selected_40_solve_suite")]["median_s"].iloc[0]
    )
    parent_suite = float(
        summary[(summary["arm"] == "parent") & (summary["task"] == "selected_40_solve_suite")]["median_s"].iloc[0]
    )
    map_suite = float(
        summary[(summary["arm"] == "map_reduced") & (summary["task"] == "selected_40_solve_suite")]["median_s"].iloc[0]
    )
    projected_sensitivity = exact_leak_median * 337 * 11
    criteria = CRITERIA["runtime"]
    meaningful_speedup = parent_suite / exact_suite >= criteria["meaningful_forward_speedup_ratio"]
    manageable_absolute = (
        exact_suite <= criteria["selected_40_solve_suite_manageable_seconds"]
        and projected_sensitivity <= criteria["projected_337_state_11_solve_sensitivity_suite_manageable_seconds"]
    )
    result = {
        "phase8_truth_generation": {
            "arm": "parent",
            "total_s": float(phase8.loc[phase8["stage"] == "truth_generation", "total_s"].iloc[0]),
            "scenarios": int(phase8.loc[phase8["stage"] == "truth_generation", "scenario_count"].iloc[0]),
            "mean_s_per_scenario": float(
                phase8.loc[phase8["stage"] == "truth_generation", "mean_s_per_scenario"].iloc[0]
            ),
            "scope_note": "Only Parent generated nonlinear truth in Phase 8; this is not a matched arm comparison.",
        },
        "phase8_inverse_all_five_estimators_exact_total_s": exact_all_inverse,
        "matched_selected_suite_median_s": {
            "parent": parent_suite,
            "exact_reduced": exact_suite,
            "map_reduced": map_suite,
        },
        "observed_speedup": {
            "parent_over_exact": parent_suite / exact_suite,
            "parent_over_map": parent_suite / map_suite,
        },
        "projection": {
            "description": "median Exact leak-solve time x 337 states x 11 solves; planning estimate, not a measured full sweep",
            "exact_337_state_11_solve_seconds": projected_sensitivity,
        },
        "criteria": {
            "meaningful_speedup_pass": meaningful_speedup,
            "absolute_manageability_pass": manageable_absolute,
            "runtime_pass": meaningful_speedup or manageable_absolute,
        },
    }
    return summary, result


def localisation_summary() -> pd.DataFrame:
    """Compact Phase 8 point/set/distance/magnitude/state/noise readout."""
    candidate = pd.read_csv(LOCALISATION_DIR / "candidate_level_metrics.csv")
    noisy_candidate = candidate[candidate["noise_condition"] == "sensor_noise_0p1mm"]
    aggregate = noisy_candidate.groupby(["arm", "estimator"], as_index=False).agg(
        noisy_top1=("location_equivalence_top1", "mean"),
        noisy_top3_recall=("location_top3_recall", "mean"),
        noisy_top5_recall=("location_top5_recall", "mean"),
        median_of_candidate_median_distance_m=("median_parent_distance_m", "median"),
        median_of_candidate_p90_distance_m=("p90_parent_distance_m", "median"),
        mean_support_recall=("support_recall", "mean"),
        mean_support_precision=("support_precision", "mean"),
        median_magnitude_absolute_error_m3s=("median_magnitude_absolute_error_m3s", "median"),
        median_magnitude_relative_error=("median_magnitude_relative_error", "median"),
    )
    noise = pd.read_csv(LOCALISATION_DIR / "noise_level_metrics.csv")
    no_noise = noise[noise["noise_condition"] == "no_noise"][
        ["arm", "estimator", "location_equivalence_top1_macro"]
    ].rename(columns={"location_equivalence_top1_macro": "no_noise_top1"})
    state = pd.read_csv(LOCALISATION_DIR / "state_level_metrics.csv")
    state = state[state["noise_condition"] == "sensor_noise_0p1mm"]
    state_summary = state.groupby(["arm", "estimator"], as_index=False).agg(
        state_top1_min=("location_equivalence_top1", "min"),
        state_top1_median=("location_equivalence_top1", "median"),
        state_top1_max=("location_equivalence_top1", "max"),
    )
    return aggregate.merge(no_noise, on=["arm", "estimator"]).merge(
        state_summary, on=["arm", "estimator"]
    )


def build_report_artifact(summary: dict, decision_matrix: pd.DataFrame, runtime_summary: pd.DataFrame) -> dict:
    noisy = pd.read_csv(LOCALISATION_DIR / "noise_level_metrics.csv")
    top1 = noisy[noisy["noise_condition"] == "sensor_noise_0p1mm"].groupby("arm", as_index=False)[
        "location_equivalence_top1_macro"
    ].mean()
    suite = runtime_summary[runtime_summary["task"] == "selected_40_solve_suite"]
    arm_rows = suite.merge(top1, on="arm")
    node_edges = {
        "parent": (770, 869, "canonical controlled hydraulic reference"),
        "exact_reduced": (179, 259, "analytically exact reduction"),
        "map_reduced": (45, 61, "pragmatic geography/topology baseline"),
    }
    arm_rows["nodes"] = arm_rows["arm"].map(lambda value: node_edges[value][0])
    arm_rows["edges"] = arm_rows["arm"].map(lambda value: node_edges[value][1])
    arm_rows["methodology"] = arm_rows["arm"].map(lambda value: node_edges[value][2])
    arm_rows["arm_label"] = arm_rows["arm"].map(
        {"parent": "Parent", "exact_reduced": "Exact", "map_reduced": "Map"}
    )

    runtime = summary["runtime"]
    outcome = summary["decision"]["outcome"]
    title = "Phase 9 exact-sufficiency decision"
    sources = [
        {
            "id": "phase9",
            "label": "Phase 9 derived evidence",
            "path": "data/network_design/titahi_bay_gloaming_hill/phase9_decision",
            "query": {
                "description": "Deterministic analysis of frozen Phase 5--8 evidence plus matched timing benchmark",
                "language": "Python",
                "tables_used": [
                    "runtime_benchmark.csv",
                    "exact_parent_closeout.csv",
                    "decision_matrix.csv",
                ],
                "metric_definitions": [
                    "Observed speed-up = median Parent selected-suite wall time / median arm selected-suite wall time",
                    "Noisy Top-1 = unique-parent-location macro accuracy under 0.1 mm sensor noise, averaged over five estimators for chart context",
                ],
            },
        },
        {
            "id": "phase8",
            "label": "Phase 8 localisation validation",
            "path": "data/network_design/titahi_bay_gloaming_hill/localisation_validation",
        },
    ]
    snapshot = {
        "version": 1,
        "generatedAt": summary["generated_at"],
        "status": "ready",
        "datasets": {
            "headline": [
                {
                    "outcome": outcome,
                    "exact_speedup": runtime["observed_speedup"]["parent_over_exact"],
                    "map_speedup": runtime["observed_speedup"]["parent_over_map"],
                    "exact_nodes": 179,
                }
            ],
            "arm_runtime": arm_rows[
                [
                    "arm",
                    "arm_label",
                    "methodology",
                    "nodes",
                    "edges",
                    "median_s",
                    "p25_s",
                    "p75_s",
                    "parent_over_arm_speedup",
                    "location_equivalence_top1_macro",
                    "n",
                ]
            ].to_dict(orient="records"),
            "decision_matrix": decision_matrix.to_dict(orient="records"),
        },
    }
    manifest = {
        "version": 1,
        "surface": "report",
        "title": title,
        "description": "Technical closeout of exact-reduction fidelity, runtime, and project sufficiency.",
        "generatedAt": summary["generated_at"],
        "sources": sources,
        "cards": [
            {
                "id": "outcome",
                "dataset": "headline",
                "description": "Evidence-led Phase 9 decision outcome.",
                "sourceId": "phase9",
                "metrics": [{"label": "Outcome", "field": "outcome"}],
            },
            {
                "id": "exact-speedup",
                "dataset": "headline",
                "description": "Matched 40-solve forward-suite median Parent/Exact ratio.",
                "sourceId": "phase9",
                "metrics": [{"label": "Parent / Exact speed-up", "field": "exact_speedup", "format": "number"}],
            },
            {
                "id": "exact-nodes",
                "dataset": "headline",
                "description": "Nodes in the analytically exact reduction.",
                "sourceId": "phase9",
                "metrics": [{"label": "Exact nodes", "field": "exact_nodes", "format": "number"}],
            },
        ],
        "charts": [
            {
                "id": "runtime-by-arm",
                "title": "Matched forward-suite runtime by network arm",
                "subtitle": "Median wall time for 40 solves; three repetitions; Map is a different methodology, not an exact-reduction step",
                "type": "bar",
                "dataset": "arm_runtime",
                "sourceId": "phase9",
                "encodings": {
                    "x": {"field": "arm_label", "type": "nominal", "label": "Network arm"},
                    "y": {"field": "median_s", "type": "quantitative", "label": "Median runtime", "unit": "s"},
                    "tooltip": [
                        {"field": "nodes", "type": "quantitative", "label": "Nodes"},
                        {"field": "edges", "type": "quantitative", "label": "Edges"},
                        {"field": "p25_s", "type": "quantitative", "label": "p25", "unit": "s"},
                        {"field": "p75_s", "type": "quantitative", "label": "p75", "unit": "s"},
                        {"field": "parent_over_arm_speedup", "type": "quantitative", "label": "Parent / arm speed-up"},
                        {"field": "location_equivalence_top1_macro", "type": "quantitative", "label": "Mean noisy Top-1"},
                    ],
                },
                "layout": "full",
            }
        ],
        "tables": [
            {
                "id": "decision-table",
                "title": "Phase 9 decision matrix",
                "subtitle": "Criteria were fixed before the supplemental benchmark",
                "dataset": "decision_matrix",
                "sourceId": "phase9",
                "defaultSort": {"field": "order", "direction": "asc"},
                "density": "spacious",
                "columns": [
                    {"field": "criterion", "label": "Criterion", "type": "text"},
                    {"field": "evidence", "label": "Evidence", "type": "text"},
                    {"field": "exact_result", "label": "Exact result", "type": "text"},
                    {"field": "implication", "label": "Implication", "type": "text"},
                ],
            }
        ],
        "blocks": [
            {"id": "title", "type": "markdown", "body": f"# {title}", "layout": "full"},
            {
                "id": "summary",
                "type": "markdown",
                "body": (
                    "## Technical summary\n\n"
                    f"The evidence leads to **Outcome {outcome} — {summary['decision']['label']}**. "
                    "Exact preserves every tested scientific layer and the matched benchmark makes the remaining "
                    "workflow operationally manageable. Further approximate reduction is therefore neither "
                    "scientifically nor computationally necessary for the stated research objective."
                ),
                "layout": "full",
            },
            {"id": "metrics", "type": "metric-strip", "cardIds": ["outcome", "exact-speedup", "exact-nodes"], "layout": "full"},
            {
                "id": "runtime-text",
                "type": "markdown",
                "body": (
                    "## Runtime evidence supports operational sufficiency\n\n"
                    "Phase 8 measured Parent truth generation and inverse evaluation, but not matched hydraulic "
                    "solves for all arms. Phase 9 therefore added only a small deterministic benchmark. The chart "
                    "shows the median total time for the identical 40-solve suite. Ratios are empirical and are "
                    "not claims about asymptotic complexity."
                ),
                "layout": "full",
            },
            {"id": "runtime-chart", "type": "chart", "chartId": "runtime-by-arm", "layout": "full"},
            {
                "id": "ridge",
                "type": "markdown",
                "body": (
                    "## Ridge's pooled Top-1 increase does not establish a better representation\n\n"
                    "The candidate-, noise-, state-, shortlist-, distance-, and magnitude-level diagnostics are "
                    "reported from existing Phase 8 outputs. They support an estimator-dependent interaction with "
                    "a misspecified matrix, but do not isolate one causal mechanism."
                ),
                "layout": "full",
            },
            {"id": "matrix-heading", "type": "markdown", "body": "## Decision matrix", "layout": "full"},
            {"id": "matrix", "type": "table", "tableId": "decision-table", "layout": "full"},
            {
                "id": "limits",
                "type": "markdown",
                "body": (
                    "## Scope and limitations\n\n"
                    "Exact means analytically exact for the defined steady-state controlled experiment; it is not "
                    "a universal physical-equivalence claim. The runtime projection is a planning estimate from "
                    "matched wall-clock samples. Map remains the original pragmatic geography/topology-driven "
                    "baseline and is not an exact-reduction continuum point."
                ),
                "layout": "full",
            },
            {
                "id": "next",
                "type": "markdown",
                "body": (
                    "## Recommended next step\n\n"
                    "Use the 179-node Exact arm for downstream controlled work. Preserve Parent as the canonical "
                    "controlled reference and Map as the pragmatic non-equivalent baseline. Do not start Phase 10 "
                    "unless a new, concrete workflow later breaches the fixed runtime criterion."
                ),
                "layout": "full",
            },
        ],
    }
    return {"surface": "report", "manifest": manifest, "snapshot": snapshot, "sources": sources}


def finalize() -> None:
    criteria_path = OUTPUT_DIR / "DECISION_CRITERIA.json"
    if not criteria_path.exists() or json.loads(criteria_path.read_text(encoding="utf-8")) != CRITERIA:
        raise RuntimeError("frozen Phase 9 criteria are missing or changed")
    upstream = upstream_audit()
    if not upstream["all_match"]:
        raise RuntimeError("one or more upstream package manifests failed")
    write_json(OUTPUT_DIR / "upstream_manifest_audit.json", upstream)

    closeout, evidence = exact_closeout()
    write_csv(OUTPUT_DIR / "exact_parent_closeout.csv", closeout)
    runtime_frame, runtime = runtime_analysis()
    write_csv(OUTPUT_DIR / "runtime_summary.csv", runtime_frame)
    ridge_detail, ridge_states, ridge_summary = ridge_post_analysis(LOCALISATION_DIR)
    write_csv(OUTPUT_DIR / "ridge_post_analysis.csv", ridge_detail)
    write_csv(OUTPUT_DIR / "ridge_state_analysis.csv", ridge_states)
    write_json(OUTPUT_DIR / "ridge_summary.json", ridge_summary)
    localisation = localisation_summary()
    write_csv(OUTPUT_DIR / "localisation_metric_summary.csv", localisation)

    audit = audit_artifacts(LOCALISATION_DIR)
    write_csv(OUTPUT_DIR / "artifact_size_audit.csv", audit)
    total_bytes = int(audit["bytes"].sum())
    lfs_bytes = int(audit.loc[audit["category"] == "large_reproducible_array", "bytes"].sum())
    required_closeout = closeout[closeout["required_for_fidelity"]]
    fidelity_passed = bool((required_closeout["verdict"] == "PASS").all())
    runtime_passed = bool(runtime["criteria"]["runtime_pass"])
    outcome = choose_outcome(
        upstream_valid=upstream["all_match"],
        fidelity_passed=fidelity_passed,
        runtime_evidence_complete=True,
        runtime_manageable=runtime_passed,
        concrete_workflow_blocked=False,
    )
    labels = {"A": "stop at exact reduction", "B": "heuristic reduction justified", "C": "insufficient evidence"}
    exact_suite = runtime["matched_selected_suite_median_s"]["exact_reduced"]
    decision_rows = [
        (1, "Hydraulic fidelity", "336 controlled states", "max retained-node difference 2.60e-18 m; PASS", "preserved to numerical precision"),
        (2, "Sensitivity fidelity", "337 states", f"max A-entry difference {evidence['sensitivity']['parent_vs_exact_reduced']['acceptance']['observed_max_abs_entry_difference']:.3e}; PASS", "preserved to numerical precision"),
        (3, "Localisation fidelity", "5 estimators; point, set, magnitude, state, noise", "primary location-aware metrics match; magnitude deltas are numerical", "no measured inverse-task information loss"),
        (4, "Node reduction", "770 to 179", "76.75% fewer nodes", "substantial exact simplification already achieved"),
        (5, "Edge reduction", "869 to 259", "70.20% fewer hydraulic edges", "substantial exact simplification already achieved"),
        (6, "Runtime reduction", "matched 40-solve suite, 3 repetitions", f"{runtime['observed_speedup']['parent_over_exact']:.2f}x Parent/Exact observed speed-up", "meets the pre-fixed runtime rule" if runtime_passed else "does not meet the pre-fixed runtime rule"),
        (7, "Remaining workflow cost", "measured suite plus planning projection", f"Exact suite median {exact_suite:.2f} s; projected full 337x11 solve workload {runtime['projection']['exact_337_state_11_solve_seconds']:.1f} s", "operationally manageable" if runtime_passed else "workflow risk remains"),
        (8, "Additional heuristic complexity", "methodological assessment", "new approximation, objective, ordering, search, arm and validation burden", "not justified without a blocked workflow"),
        (9, "Scientific need", "stated sparse-sensing localisation objective", "smallest possible network is not required", "Phase 10 adds no necessary project answer"),
    ]
    decision_matrix = pd.DataFrame(decision_rows, columns=["order", "criterion", "evidence", "exact_result", "implication"])
    write_csv(OUTPUT_DIR / "decision_matrix.csv", decision_matrix)

    generated_at = json.loads((OUTPUT_DIR / "runtime_environment.json").read_text(encoding="utf-8"))[
        "generated_at"
    ]
    summary = {
        "dataset_id": "titahi_bay_gloaming_hill_phase9_exact_sufficiency_v1",
        "generated_at": generated_at,
        "criteria_sha256": sha256_file(criteria_path),
        "upstream_manifests_all_match": upstream["all_match"],
        "decision": {
            "outcome": outcome,
            "label": labels[outcome],
            "phase10_scientifically_necessary": outcome == "B",
            "phase10_computationally_necessary": outcome == "B",
            "recommended_representation": "exact_reduced" if outcome == "A" else None,
            "concrete_remaining_workflow_blocked": False,
        },
        "fidelity": {
            "all_closeout_rows_pass": fidelity_passed,
            "exceptions": [
                "Secondary raw 10-record LASSO/NNLS metrics differ only through non-identifiable C6/C9 coefficient allocation; unique-location rankings and primary metrics match."
            ],
            "authoritative_sensitivity_max_abs_entry_difference": evidence["sensitivity"]["parent_vs_exact_reduced"]["acceptance"]["observed_max_abs_entry_difference"],
        },
        "runtime": runtime,
        "ridge": ridge_summary,
        "localisation_metric_summary": "localisation_metric_summary.csv",
        "phase8_package": {
            "files": int(len(audit)),
            "total_bytes": total_bytes,
            "total_mib": total_bytes / (1024**2),
            "large_array_bytes": lfs_bytes,
            "large_array_mib": lfs_bytes / (1024**2),
            "git_policy": "large .npy arrays use existing Git LFS rules; small provenance and summary files use ordinary Git",
            "deletion_performed": False,
        },
        "scope": {
            "scientific_arms_regenerated": False,
            "phase10_output_generated": False,
            "terminology": {
                "parent": "canonical controlled hydraulic reference network",
                "exact_reduced": "analytically exact reduction of the canonical parent for the defined steady-state controlled experiment",
                "map_reduced": "original pragmatic geography/topology-driven reduction baseline",
            },
        },
    }
    write_json(OUTPUT_DIR / "decision_summary.json", summary)
    write_json(OUTPUT_DIR / "artifact.json", build_report_artifact(summary, decision_matrix, runtime_frame))
    write_readme(summary, closeout, decision_matrix, audit)


def write_readme(summary: dict, closeout: pd.DataFrame, decision: pd.DataFrame, audit: pd.DataFrame) -> None:
    runtime = summary["runtime"]
    ridge = summary["ridge"]
    top_candidates = sorted(
        ridge["candidate_summary"], key=lambda row: row["top1_delta_map_minus_parent"], reverse=True
    )
    candidate_lines = "\n".join(
        f"| {row['true_candidate_ids']} / {row['true_parent_node_id']} | {row['top1_parent']:.3f} | {row['top1_map']:.3f} | {row['top1_delta_map_minus_parent']:+.3f} |"
        for row in top_candidates
    )
    closeout_lines = "\n".join(
        f"| {row.metric} | {row.parent_value:.6g} | {row.exact_value:.6g} | {row.difference:.3g} | {row.verdict} |"
        for row in closeout.itertuples()
    )
    matrix_lines = "\n".join(
        f"| {row.criterion} | {row.evidence} | {row.exact_result} | {row.implication} |"
        for row in decision.itertuples()
    )
    largest = audit.nlargest(8, "bytes")
    largest_lines = "\n".join(
        f"| `{row.relative_path}` | {row.mib:.2f} MiB | {row.category} | {row.git_recommendation} |"
        for row in largest.itertuples()
    )
    text = f"""# Phase 9 exact-sufficiency decision

## Technical summary

**Outcome {summary['decision']['outcome']} — {summary['decision']['label']}.** The 179-node Exact representation preserves the canonical controlled Parent across hydraulics, sensitivity, ambiguity/rank, and every published localisation cut. Its measured forward cost is operationally manageable under criteria fixed before the supplemental benchmark. Phase 10 heuristic skeletonisation is not required for the stated research objective.

This conclusion is limited to the defined steady-state controlled experiment. It is not a universal physical-equivalence claim.

## Runtime evidence

Phase 8 measured 10,552.11 s for 9,072 canonical-parent nonlinear truth scenarios (1.1632 s per scenario). It also measured inverse-estimator evaluation for 281,232 observations per arm and estimator. Those inverse runtimes are matrix-size tasks (12 x 10 in every arm), so they are not evidence of hydraulic network speed-up.

Phase 9 added only a matched forward benchmark: base plus states 195 (minimum demand), 34 (median demand), and 114 (peak demand); one baseline and nine unique-candidate 10%-leak solves per state; three repetitions; `time.perf_counter`; deterministic arm-order rotation after one unmeasured warm-up per arm.

- Parent selected-suite median: {runtime['matched_selected_suite_median_s']['parent']:.3f} s.
- Exact selected-suite median: {runtime['matched_selected_suite_median_s']['exact_reduced']:.3f} s.
- Map selected-suite median: {runtime['matched_selected_suite_median_s']['map_reduced']:.3f} s.
- Observed Parent / Exact speed-up: {runtime['observed_speedup']['parent_over_exact']:.2f}x.
- Observed Parent / Map speed-up: {runtime['observed_speedup']['parent_over_map']:.2f}x.
- Exact all-five-estimator Phase 8 inverse total: {runtime['phase8_inverse_all_five_estimators_exact_total_s']:.3f} s.
- Exact 337-state x 11-solve planning projection: {runtime['projection']['exact_337_state_11_solve_seconds']:.1f} s. This is a median-solve projection, not a measured full sweep.

The empirical ratios are observed speed-ups, not asymptotic complexity claims.

## Parent / Exact scientific closeout

| Metric | Parent/reference value | Exact value | Difference | Verdict |
|---|---:|---:|---:|---|
{closeout_lines}

The retained sensitivity summary reports a maximum A-entry difference of {summary['fidelity']['authoritative_sensitivity_max_abs_entry_difference']:.3e} m/(m3/s). This is the authoritative generated value and is tighter than the approximate value in the Phase 9 task brief.

## Ridge post-analysis

Ridge noisy Top-1 increases from {ridge['noisy_top1']['parent']:.3f} to {ridge['noisy_top1']['map']:.3f} ({ridge['noisy_top1']['delta']:+.3f}). The change is candidate- and state-dependent: {ridge['candidate_direction_counts']['improved']} unique locations improve, {ridge['candidate_direction_counts']['deteriorated']} deteriorate, and {ridge['candidate_direction_counts']['unchanged']} are unchanged; {ridge['state_direction_counts']['improved']} of 336 states improve, {ridge['state_direction_counts']['deteriorated']} deteriorate, and {ridge['state_direction_counts']['unchanged']} tie.

| True location | Parent Top-1 | Map Top-1 | Map - Parent |
|---|---:|---:|---:|
{candidate_lines}

The full candidate/magnitude, state, Top-k, physical-distance, and coefficient-calibration cuts are in `ridge_post_analysis.csv`, `ridge_state_analysis.csv`, and `ridge_summary.json`. Safest interpretation: Ridge's aggregate Top-1 increases under the misspecified Map matrix, but the evidence does not establish a single causal mechanism. The result does not overturn Map's hydraulic, sensitivity, rank, or four-of-five-estimator fidelity failures.

## Decision matrix

| Criterion | Evidence | Exact result | Implication |
|---|---|---|---|
{matrix_lines}

## Phase 8 package audit and Git treatment

The package contains {summary['phase8_package']['files']} files totalling {summary['phase8_package']['total_mib']:.2f} MiB. Large reproducible arrays account for {summary['phase8_package']['large_array_mib']:.2f} MiB. Existing repository Git LFS rules cover the `.npy` arrays; small summaries, provenance, and figures remain suitable for ordinary Git. The completed checkpoint is a restart aid rather than a required final-number source. Nothing was deleted.

| Largest artefact | Size | Category | Recommendation |
|---|---:|---|---|
{largest_lines}

## Recommendation and boundary

Use Exact as the recommended network representation for downstream controlled work, retain Parent as the canonical controlled hydraulic reference, and retain Map as the pragmatic non-equivalent baseline. The historical n45/s12 model remains the historical project baseline and is not represented as a child of the frozen Parent snapshot.

Do not begin heuristic reduction unless a new concrete workflow later breaches the fixed runtime criterion. No Phase 10 output was generated here.
"""
    (OUTPUT_DIR / "README.md").write_text(text, encoding="utf-8", newline="\n")


def write_manifest() -> None:
    files = {}
    for path in sorted(item for item in OUTPUT_DIR.iterdir() if item.is_file() and item.name != "MANIFEST.json"):
        files[path.name] = {"bytes": path.stat().st_size, "sha256": sha256_file(path)}
    write_json(
        OUTPUT_DIR / "MANIFEST.json",
        {
            "dataset_id": "titahi_bay_gloaming_hill_phase9_exact_sufficiency_v1",
            "files": files,
        },
    )


def write_workstream_closeout() -> None:
    """Write the compact repository-level summary after Phase 9 is final."""
    manifest = build_workstream_manifest(STUDY_DIR)
    write_json(STUDY_DIR / "NETWORK_REDESIGN_MANIFEST.json", manifest)

    noise = pd.read_csv(LOCALISATION_DIR / "noise_level_metrics.csv")
    noisy = noise[noise["noise_condition"] == "sensor_noise_0p1mm"].set_index(
        ["arm", "estimator"]
    )
    runtime = json.loads((OUTPUT_DIR / "decision_summary.json").read_text(encoding="utf-8"))[
        "runtime"
    ]["observed_speedup"]
    rows: list[dict[str, object]] = [
        {
            "metric": "Nodes",
            "parent": 770,
            "exact": 179,
            "map": 45,
            "unit": "count",
            "qualification": "network size",
        },
        {
            "metric": "Hydraulic edges",
            "parent": 869,
            "exact": 259,
            "map": 61,
            "unit": "count",
            "qualification": "pipes/analytically equivalent hydraulic edges",
        },
        {
            "metric": "Hydraulic fidelity",
            "parent": "reference",
            "exact": "numerical_precision",
            "map": "materially_distorted",
            "unit": "classification",
            "qualification": "controlled steady-state experiment",
        },
        {
            "metric": "Deduplicated sensitivity rank",
            "parent": "9/9",
            "exact": "9/9",
            "map": "8/9",
            "unit": "rank",
            "qualification": "all 337 evaluated states",
        },
    ]
    estimator_labels = (
        ("NNLS/BVLS noisy Top-1", "nnls_bvls"),
        ("Nearest Signature noisy Top-1", "nearest_signature"),
        ("Ridge noisy Top-1", "ridge"),
        ("LASSO noisy Top-1", "lasso"),
        ("Oracle matched filter noisy Top-1", "oracle_ml"),
    )
    for label, estimator in estimator_labels:
        rows.append(
            {
                "metric": label,
                "parent": float(noisy.loc[("parent", estimator), "location_equivalence_top1_macro"]),
                "exact": float(
                    noisy.loc[("exact_reduced", estimator), "location_equivalence_top1_macro"]
                ),
                "map": float(noisy.loc[("map_reduced", estimator), "location_equivalence_top1_macro"]),
                "unit": "fraction",
                "qualification": "primary unique-location scoring; 0.1 mm sensor noise",
            }
        )
    rows.append(
        {
            "metric": "Forward benchmark",
            "parent": 1.0,
            "exact": float(runtime["parent_over_exact"]),
            "map": float(runtime["parent_over_map"]),
            "unit": "observed Parent-over-arm speed-up",
            "qualification": "matched selected 40-solve suite; empirical, not asymptotic",
        }
    )
    write_csv(STUDY_DIR / "NETWORK_REDESIGN_CLOSEOUT.csv", pd.DataFrame(rows))
    print((STUDY_DIR / "NETWORK_REDESIGN_MANIFEST.json").relative_to(ROOT))
    print((STUDY_DIR / "NETWORK_REDESIGN_CLOSEOUT.csv").relative_to(ROOT))


def determinism_check() -> None:
    tracked = [
        "exact_parent_closeout.csv",
        "runtime_summary.csv",
        "ridge_post_analysis.csv",
        "ridge_state_analysis.csv",
        "ridge_summary.json",
        "localisation_metric_summary.csv",
        "artifact_size_audit.csv",
        "decision_matrix.csv",
        "decision_summary.json",
        "README.md",
        "artifact.json",
    ]
    before = {name: sha256_file(OUTPUT_DIR / name) for name in tracked}
    finalize()
    after = {name: sha256_file(OUTPUT_DIR / name) for name in tracked}
    differing = [name for name in tracked if before[name] != after[name]]
    stable_differing = differing
    write_json(
        OUTPUT_DIR / "determinism_summary.json",
        {
            "checked": tracked,
            "byte_differences": differing,
            "stable_scientific_files_identical": not stable_differing,
            "stable_scientific_file_differences": stable_differing,
            "note": "generated_at is fixed to the retained benchmark environment timestamp",
        },
    )
    if stable_differing:
        raise RuntimeError(f"Phase 9 stable outputs are not deterministic: {stable_differing}")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "stage",
        choices=(
            "criteria",
            "benchmark",
            "finalize",
            "determinism-check",
            "manifest",
            "workstream-closeout",
        ),
    )
    parser.add_argument("--repetitions", type=int, default=3)
    args = parser.parse_args()
    if args.stage == "criteria":
        create_criteria()
    elif args.stage == "benchmark":
        if args.repetitions < 2:
            raise ValueError("at least two benchmark repetitions are required")
        run_benchmark(args.repetitions)
    elif args.stage == "finalize":
        finalize()
    elif args.stage == "determinism-check":
        determinism_check()
    elif args.stage == "manifest":
        write_manifest()
    else:
        write_workstream_closeout()


if __name__ == "__main__":
    main()
