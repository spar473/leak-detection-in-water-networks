"""Candidate-density Stage 1: declarations, gates, pilot, and resume evidence.

This module implements only the Stage 1 work authorised in the handover.  It
does not run the full 1,728-trial study or produce Stage 2 tables/figures.
Retained representation evidence is opened read-only; every new artifact is
written below ``results/candidate_density/candidate_density_20260921``.
"""
from __future__ import annotations

import argparse
import csv
import gzip
import importlib.metadata
import io
import json
import math
import os
import platform
import subprocess
import time
from concurrent.futures import ProcessPoolExecutor
from datetime import datetime, timezone
from pathlib import Path

import networkx as nx
import numpy as np
from network_design import localisation_validation as lv
from network_design.build_localisation_validation import SCORE_CONFIG
from network_design.build_sensitivity_validation import compute_arm_matrices
from network_design.localisation_validation import sha256_of
from research_pipeline import nonlinear_estimation as nle
from threadpoolctl import threadpool_limits

from representation_study.arms import Case, cases, consumer_total, study_context
from representation_study.candidate_density.chains import build_chains, chain_gate
from representation_study.candidate_density.config import (
    ADDENDUM_01,
    ADDENDUM_02,
    CD_CONFIG,
    POOL_SIZES,
    canonical_pool,
)
from representation_study.candidate_density.gates import (
    addendum_02_gate,
    addendum_gate,
    environment_gate,
    pool_gate,
    predeclaration_gate,
    trial_count_gate,
    truth_gate,
)
from representation_study.candidate_density.replay_check import build_records, trial_keys_for
from representation_study.candidate_density.selection import select_from_records
from representation_study.config import CONFIG, ROOT
from representation_study.estimators import METHODS, linear_priority_key
from representation_study.gates import GateFailure, require
from representation_study.noise import NoiseBank, array_hash
from representation_study.probes import exact_probe
from representation_study.results import ResultWriter, TrialResult

BASE_COMMIT = "afbf25c56071c32d4cc5fb0e793854851c1316d7"
PREDECLARATION = ROOT / "docs/CANDIDATE_DENSITY_PREDECLARATION.md"
ANCHOR_DIR = ROOT / "results/representation/E2_matched_20260912"
ANCHOR_CSV = ANCHOR_DIR / "case_results.csv"
ANCHOR_MANIFEST = ANCHOR_DIR / "manifest.json"
SENSITIVITY_DIR = ROOT / "data/network_design/titahi_bay_gloaming_hill/sensitivity_validation"
RETAINED_A = SENSITIVITY_DIR / "A_exact_reduced.npy"
OUTPUT_ROOT = CD_CONFIG.results_root
SENSITIVITY_OUTPUT = OUTPUT_ROOT / "01_sensitivity_pool178"
SELECTION_OUTPUT = OUTPUT_ROOT / "02_selection_logic_check"
PILOT_OUTPUT = OUTPUT_ROOT / "03_pilot"
POOL_A = SENSITIVITY_OUTPUT / "A_pool178.npy"
ATTEMPT_01 = SENSITIVITY_OUTPUT / "attempt_01_system_python_g0_fail"
ATTEMPT_01_A = ATTEMPT_01 / "A_pool178.npy"
CHAINS_PATH = PILOT_OUTPUT / "chains.json"
BLAS_ENV = ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS")
PILOT_CONDITIONS = ((0.0, -1), (0.1, 0), (1.0, 0))
PILOT_EXPERIMENT = "candidate_density_p178_pilot"
DIRECT_EXPERIMENT = "candidate_density_p20_direct_pilot"

_PILOT_CONTEXT = None
_PILOT_NOISE = None
_PILOT_MATRIX = None
_PILOT_POOL = None
_PILOT_POOL20 = None
_PILOT_ANCHOR = None


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def git(*args: str) -> str:
    return subprocess.check_output(
        ["git", *args], cwd=ROOT, text=True, encoding="utf-8", errors="replace"
    ).strip()


def write_json(path: Path, payload: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(
        json.dumps(payload, indent=2, sort_keys=True, allow_nan=False) + "\n",
        encoding="utf-8",
        newline="\n",
    )
    temporary.replace(path)


def write_csv(path: Path, rows: list[dict], columns: list[str] | None = None) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if columns is None:
        columns = list(rows[0]) if rows else []
    temporary = path.with_suffix(path.suffix + ".tmp")
    with temporary.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=columns, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    temporary.replace(path)


def read_csv(path: Path) -> list[dict[str, str]]:
    with path.open(newline="", encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


def file_hashes(paths: list[Path]) -> dict[str, str]:
    return {path.relative_to(ROOT).as_posix(): sha256_of(path) for path in paths}


def code_provenance() -> dict:
    source_paths = sorted((ROOT / "scripts/representation_study/candidate_density").glob("*.py"))
    return {
        "commit": git("rev-parse", "HEAD"),
        "dirty": bool(git("status", "--porcelain", "--untracked-files=normal")),
        "dirty_tree": git("status", "--porcelain", "--untracked-files=normal").splitlines(),
        "source_sha256": {
            path.relative_to(ROOT).as_posix(): sha256_of(path)
            for path in source_paths
            if path.name != "__pycache__"
        },
    }


def package_versions() -> dict[str, str]:
    names = ("numpy", "scipy", "pandas", "networkx", "threadpoolctl")
    return {name: importlib.metadata.version(name) for name in names}


def direct_inputs(include_pool: bool = False) -> list[Path]:
    paths = [
        PREDECLARATION,
        ADDENDUM_01,
        ADDENDUM_02,
        ANCHOR_CSV,
        ANCHOR_MANIFEST,
        RETAINED_A,
    ]
    if include_pool:
        paths.extend([POOL_A, CHAINS_PATH])
    return paths


def manifest_payload(
    *,
    purpose: str,
    started: float,
    inputs: list[Path],
    outputs: list[Path],
    gates: dict,
    status: str = "complete",
    extra: dict | None = None,
) -> dict:
    payload = {
        "schema_version": 1,
        "purpose": purpose,
        "status": status,
        "generated_at": utc_now(),
        "wall_clock_seconds": time.perf_counter() - started,
        "predeclaration_commit": None,
        "predeclaration_sha256": CD_CONFIG.predeclaration_sha256,
        "addendum_01_commit": None,
        "addendum_01_sha256": CD_CONFIG.addendum_01_sha256,
        "addendum_02_commit": None,
        "addendum_02_sha256": CD_CONFIG.addendum_02_sha256,
        "protocol_documents_committed_at_run": {
            "predeclaration": False,
            "addendum_01": False,
            "addendum_02": False,
        },
        "predeclaration_commit_gate": {
            "passed": False,
            "waived_by_user": True,
            "waiver_date": "2026-09-22",
            "reason": "User explicitly deferred committing the pre-declaration and both addenda until results exist.",
            "base_commit": BASE_COMMIT,
        },
        "code_commit": git("rev-parse", "HEAD"),
        "code_provenance": code_provenance(),
        "seeds": {
            "chain": CD_CONFIG.chain_seed,
            "study": CONFIG.study_seed,
            "linear_ties": CONFIG.linear_tie_seed,
            "packed": CONFIG.packed_seed,
        },
        "package_versions": package_versions(),
        "python_version": platform.python_version(),
        "python_executable": str(Path(os.sys.executable).resolve()),
        "blas_environment": {name: os.environ.get(name) for name in BLAS_ENV},
        "input_sha256": file_hashes(inputs),
        "output_sha256": {
            path.relative_to(Path(outputs[0]).parent).as_posix(): sha256_of(path)
            for path in outputs
            if path.exists() and path.name != "manifest.json"
        } if outputs else {},
        "gate_results": gates,
    }
    if extra:
        payload.update(extra)
    return payload


def preconditions() -> tuple[object, tuple[str, ...], dict]:
    """Run every non-commit Stage 1 precondition and record the explicit waiver."""
    head = git("rev-parse", "HEAD")
    require(head == BASE_COMMIT, "base_commit", expected=BASE_COMMIT, actual=head)
    required = [
        PREDECLARATION,
        ADDENDUM_01,
        ADDENDUM_02,
        ANCHOR_CSV,
        ANCHOR_MANIFEST,
        RETAINED_A,
    ]
    missing = [str(path) for path in required if not path.exists()]
    require(not missing, "retained_inputs_present", missing=missing)
    declaration_hash = predeclaration_gate()
    addendum_hash = addendum_gate()
    addendum_02_hash = addendum_02_gate()
    environment = environment_gate()
    context = study_context()
    truth = truth_gate(context)
    pool = canonical_pool(context)
    pool_result = pool_gate(context, pool, 178)
    selected = cases(context)
    conditions = [(0.0, -1)] + [
        (sigma, replicate)
        for sigma in CONFIG.noise_mm
        if sigma > 0
        for replicate in range(CONFIG.replicates)
    ]
    count = trial_count_gate(selected, conditions, METHODS)
    tracked = subprocess.run(
        ["git", "ls-files", "--error-unmatch", PREDECLARATION.relative_to(ROOT).as_posix()],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=False,
    ).returncode == 0
    checks = {
        "declaration_hash": declaration_hash,
        "addendum_01_hash": addendum_hash,
        "addendum_02_hash": addendum_02_hash,
        "environment": environment,
        "truth": truth,
        "pool": pool_result,
        "trial_count": count,
        "head": head,
        "declaration_tracked": tracked,
        "addendum_01_tracked": False,
        "addendum_02_tracked": False,
        "protocol_documents_committed_at_run": False,
        "commit_gate_waived": True,
    }
    return context, pool, checks


def select_replay_sample(anchor_rows: list[dict[str, str]]) -> list[dict]:
    """Choose a deterministic 20-row replay covering the recorded edge cases."""
    keyed: dict[tuple, dict] = {}

    def key(row: dict) -> tuple:
        return (
            row["case_id"],
            float(row["sigma_mm"]),
            int(row["replicate"]),
            row["estimator"],
        )

    def add(rows: list[dict], reason: str, limit: int | None = None) -> None:
        ordered = sorted(rows, key=key)
        if limit is not None:
            ordered = ordered[:limit]
        for row in ordered:
            keyed.setdefault(key(row), {"row": row, "reason": reason})

    add(
        [
            row
            for row in anchor_rows
            if row["estimator"] == "nonlinear_one_sparse"
            and int(row["n_unacceptable_fits"]) > 0
        ],
        "all_retained_unacceptable_fit_trials",
    )
    for estimator in METHODS:
        add(
            [
                row
                for row in anchor_rows
                if row["estimator"] == estimator and int(row["tie_set_size"]) == 9
            ],
            f"all_tied_{estimator}",
            2,
        )
        add(
            [
                row
                for row in anchor_rows
                if row["estimator"] == estimator
                and float(row["sigma_mm"]) == 0.0
                and float(row["magnitude_fraction"]) == 0.05
            ],
            f"noiseless_verification_{estimator}",
            2,
        )
        add(
            [
                row
                for row in anchor_rows
                if row["estimator"] == estimator
                and float(row["sigma_mm"]) == CONFIG.retained_noise_mm
                and int(row["replicate"]) == 0
            ],
            f"retained_noise_{estimator}",
            1,
        )
        add(
            [
                row
                for row in anchor_rows
                if row["estimator"] == estimator
                and float(row["sigma_mm"]) == 1.0
                and int(row["replicate"]) == 0
            ],
            f"high_noise_{estimator}",
            1,
        )
    if len(keyed) < 20:
        for row in sorted(anchor_rows, key=key):
            keyed.setdefault(key(row), {"row": row, "reason": "deterministic_coverage_fill"})
            if len(keyed) == 20:
                break
    require(len(keyed) >= 20, "replay_sample_inventory", actual=len(keyed))
    return list(keyed.values())[:20]


def replay_selection_evidence() -> dict:
    started = time.perf_counter()
    context, pool, prerequisites = preconditions()
    output = SELECTION_OUTPUT
    output.mkdir(parents=True, exist_ok=True)
    anchor_rows = read_csv(ANCHOR_CSV)
    sample = select_replay_sample(anchor_rows)
    case_map = {case.case_id: case for case in cases(context)}
    noise = NoiseBank()
    replay_rows = []
    selection_rows = []
    for item in sample:
        anchor = item["row"]
        case = case_map[anchor["case_id"]]
        sigma = float(anchor["sigma_mm"])
        replicate = int(anchor["replicate"])
        method = anchor["estimator"]
        records, meta = build_records(
            context,
            case,
            sigma,
            replicate,
            method,
            noise,
            profile=anchor["solver_tolerance_profile"],
            verified=True,
        )
        kwargs = {"true_node_id": case.location}
        if method == "linear_nearest_signature":
            kwargs["tie_priority_key"] = meta["tie_priority_key"]
        else:
            kwargs["trial_keys"] = meta["trial_keys"]
            kwargs["continuity_scale"] = meta["continuity_scale"]
        selected = select_from_records(
            records,
            CONFIG.candidate_ids,
            estimator=method,
            **kwargs,
        )
        objective_difference = abs(selected.objective - float(anchor["objective"]))
        row = {
            "case_id": case.case_id,
            "sigma_mm": sigma,
            "replicate": replicate,
            "estimator": method,
            "selection_reason": item["reason"],
            "anchor_prediction": anchor["predicted_parent_node_id"],
            "replay_prediction": selected.winner_node_id,
            "anchor_rank": int(anchor["true_location_rank"]),
            "replay_rank": selected.true_location_rank,
            "anchor_tie_set_size": int(anchor["tie_set_size"]),
            "replay_tie_set_size": len(selected.tie_set_node_ids),
            "objective_difference": objective_difference,
            "prediction_match": anchor["predicted_parent_node_id"] == selected.winner_node_id,
            "rank_match": int(anchor["true_location_rank"]) == selected.true_location_rank,
            "tie_match": int(anchor["tie_set_size"]) == len(selected.tie_set_node_ids),
            "gate_passed": selected.gate_passed,
        }
        replay_rows.append(row)
        selection_rows.append(
            {
                "case_id": case.case_id,
                "sigma_mm": sigma,
                "replicate": replicate,
                "estimator": method,
                "reason": item["reason"],
            }
        )

    replay_passed = all(
        row["prediction_match"]
        and row["rank_match"]
        and row["tie_match"]
        and row["objective_difference"] <= 1e-9
        and row["gate_passed"]
        for row in replay_rows
    )
    write_csv(output / "replay_rows.csv", replay_rows)
    write_json(output / "trial_selection.json", selection_rows)

    retained = np.load(RETAINED_A, mmap_mode="r", allow_pickle=False)
    duplicate_indices = context.equivalence.location_to_records[
        context.equivalence.location_parent_node_ids.index("PN0466")
    ]
    c6_c9_rows = []
    for state in CONFIG.states:
        position = context.states.state_ids.index(state) + 1
        left = np.asarray(retained[position, :, duplicate_indices[0]])
        right = np.asarray(retained[position, :, duplicate_indices[1]])
        c6_c9_rows.append(
            {
                "state": state,
                "record_left": context.equivalence.candidate_ids[duplicate_indices[0]],
                "record_right": context.equivalence.candidate_ids[duplicate_indices[1]],
                "bit_identical": bool(np.array_equal(left, right)),
                "max_abs_difference": float(np.max(np.abs(left - right))),
            }
        )
    write_csv(output / "c6_c9_identity.csv", c6_c9_rows)

    all_tied = [
        row
        for row in anchor_rows
        if row["estimator"] == "linear_nearest_signature" and int(row["tie_set_size"]) == 9
    ]
    tie_rows = []
    for row in sorted(
        all_tied,
        key=lambda value: (value["case_id"], float(value["sigma_mm"]), int(value["replicate"])),
    ):
        case = case_map[row["case_id"]]
        sigma = float(row["sigma_mm"])
        replicate = int(row["replicate"])
        key = linear_priority_key(case, sigma, replicate)
        priorities9 = lv.tie_priorities(key, 9, CONFIG.linear_tie_seed)[0].astype(int)
        priorities178 = lv.tie_priorities(key, 178, CONFIG.linear_tie_seed)[0, :9].astype(int)
        flips = 0
        for left in range(9):
            for right in range(left + 1, 9):
                flips += int(
                    (priorities9[left] < priorities9[right])
                    != (priorities178[left] < priorities178[right])
                )
        tie_rows.append(
            {
                "case_id": case.case_id,
                "sigma_mm": sigma,
                "replicate": replicate,
                "tie_priority_key": int(key[0]),
                "priorities_width9": json.dumps(priorities9.tolist(), separators=(",", ":")),
                "truth_priorities_width178": json.dumps(priorities178.tolist(), separators=(",", ":")),
                "pairwise_contests": 36,
                "contest_flips": flips,
            }
        )
    focus = next((row for row in tie_rows if row["contest_flips"] == 17), None)
    require(focus is not None, "tie_defect_17_of_36", observed=sorted({row["contest_flips"] for row in tie_rows}))
    write_csv(output / "tie_defect_rows.csv", tie_rows)
    write_json(
        output / "tie_defect_measurement.json",
        {
            "known_defect": "linear priority permutation depends on pool width",
            "focus": focus,
            "all_tied_anchor_rows": len(tie_rows),
            "contest_flip_min": min(row["contest_flips"] for row in tie_rows),
            "contest_flip_max": max(row["contest_flips"] for row in tie_rows),
        },
    )

    gates = {
        "preconditions": prerequisites,
        "canonical_order": {
            "passed": pool[:9] == CONFIG.candidate_ids
            and list(pool[9:]) == sorted(pool[9:])
            and len(pool[9:]) == 169
            and CD_CONFIG.source_id not in pool,
            "truth_prefix": list(pool[:9]),
            "non_truth_count": len(pool[9:]),
        },
        "replay": {
            "passed": replay_passed,
            "rows": len(replay_rows),
            "maximum_objective_difference": max(row["objective_difference"] for row in replay_rows),
        },
        "c6_c9": {"passed": all(row["bit_identical"] for row in c6_c9_rows), "rows": c6_c9_rows},
        "tie_defect": {"passed": True, "focus_17_of_36": focus},
    }
    require(gates["canonical_order"]["passed"], "canonical_order", result=gates["canonical_order"])
    require(gates["replay"]["passed"], "selection_replay", rows=replay_rows)
    require(gates["c6_c9"]["passed"], "retained_duplicate_identity", rows=c6_c9_rows)
    outputs = [
        output / "replay_rows.csv",
        output / "trial_selection.json",
        output / "c6_c9_identity.csv",
        output / "tie_defect_rows.csv",
        output / "tie_defect_measurement.json",
    ]
    manifest = manifest_payload(
        purpose="Stage 1 selection-purity replay and declared-order evidence",
        started=started,
        inputs=direct_inputs(),
        outputs=outputs,
        gates=gates,
        extra={"canonical_pool": list(pool), "noise_input_sha256": noise.inputs},
    )
    write_json(output / "manifest.json", manifest)
    return manifest


def build_sensitivity_pool() -> dict:
    started = time.perf_counter()
    context, pool, prerequisites = preconditions()
    output = SENSITIVITY_OUTPUT
    output.mkdir(parents=True, exist_ok=True)
    require(ATTEMPT_01_A.exists(), "g0a_attempt_01_tensor_present", path=str(ATTEMPT_01_A))
    attempt_columns = read_csv(ATTEMPT_01 / "candidate_columns.csv")
    require(
        tuple(row["parent_node_id"] for row in attempt_columns) == pool,
        "g0a_attempt_01_canonical_order",
    )
    positions = [context.states.state_ids.index(state) for state in CONFIG.states]
    demands = np.stack(
        [context.demands[CD_CONFIG.arm]["controlled"][position] for position in positions]
    )
    identities = {
        "sensor_parent_node_ids": list(CONFIG.sensor_ids),
        "candidate_parent_node_ids": list(pool),
    }
    matrices = compute_arm_matrices(
        context.arms[CD_CONFIG.arm],
        context.arm_indices[CD_CONFIG.arm],
        identities,
        demands,
        [str(state) for state in CONFIG.states],
    )
    tensor = np.asarray(matrices["A"], dtype=float)
    require(tensor.shape == (3, 12, 178), "pool_sensitivity_shape", actual=tensor.shape)
    np.save(POOL_A, tensor, allow_pickle=False)
    candidate_rows = [
        {
            "candidate_position": position,
            "parent_node_id": node_id,
            "exact_reduced_node_index": context.arm_indices[CD_CONFIG.arm][node_id],
            "truth_location": node_id in set(CONFIG.candidate_ids),
        }
        for position, node_id in enumerate(pool)
    ]
    sensor_rows = [
        {
            "sensor_position": position,
            "parent_node_id": node_id,
            "exact_reduced_node_index": context.arm_indices[CD_CONFIG.arm][node_id],
        }
        for position, node_id in enumerate(CONFIG.sensor_ids)
    ]
    write_csv(output / "candidate_columns.csv", candidate_rows)
    write_csv(output / "sensor_rows.csv", sensor_rows)
    write_csv(output / "sensitivity_diagnostics.csv", matrices["diagnostics"])
    write_csv(
        output / "state_index.csv",
        [{"tensor_position": position, "state": state} for position, state in enumerate(CONFIG.states)],
    )

    attempt = np.load(ATTEMPT_01_A, mmap_mode="r", allow_pickle=False)
    require(attempt.shape == tensor.shape, "g0a_tensor_shape", fresh=tensor.shape, attempt=attempt.shape)
    g0a_rows = []
    for tensor_position, state in enumerate(CONFIG.states):
        for candidate_position, node_id in enumerate(pool):
            attempt_column = np.asarray(attempt[tensor_position, :, candidate_position])
            fresh_column = tensor[tensor_position, :, candidate_position]
            g0a_rows.append(
                {
                    "state": state,
                    "candidate_position": candidate_position,
                    "parent_node_id": node_id,
                    "bit_identical": bool(np.array_equal(attempt_column, fresh_column)),
                    "max_abs_difference": float(np.max(np.abs(attempt_column - fresh_column))),
                }
            )
    write_csv(output / "g0a_system_determinism.csv", g0a_rows)
    g0a = {
        "passed": all(row["bit_identical"] for row in g0a_rows),
        "comparisons": len(g0a_rows),
        "maximum_absolute_difference": max(row["max_abs_difference"] for row in g0a_rows),
        "attempt_01_tensor_sha256": sha256_of(ATTEMPT_01_A),
        "fresh_tensor_sha256": sha256_of(POOL_A),
    }

    retained = np.load(RETAINED_A, mmap_mode="r", allow_pickle=False)
    g0b_rows = []
    threshold = 1e-10
    for tensor_position, state in enumerate(CONFIG.states):
        retained_position = context.states.state_ids.index(state) + 1
        for location_position, node_id in enumerate(context.equivalence.location_parent_node_ids):
            record_position = context.equivalence.location_to_records[location_position][0]
            candidate_id = context.equivalence.candidate_ids[record_position]
            new_position = pool.index(node_id)
            retained_column = np.asarray(retained[retained_position, :, record_position])
            fresh_column = tensor[tensor_position, :, new_position]
            max_abs_difference = float(np.max(np.abs(retained_column - fresh_column)))
            retained_scale = float(np.max(np.abs(retained_column)))
            relative_max_abs_difference = (
                max_abs_difference / retained_scale
                if retained_scale > 0.0
                else (0.0 if max_abs_difference == 0.0 else math.inf)
            )
            g0b_rows.append(
                {
                    "state": state,
                    "candidate_record": candidate_id,
                    "parent_node_id": node_id,
                    "fresh_candidate_position": new_position,
                    "max_abs_difference": max_abs_difference,
                    "retained_max_abs_value": retained_scale,
                    "relative_max_abs_difference": relative_max_abs_difference,
                    "threshold": threshold,
                    "passed": relative_max_abs_difference <= threshold,
                }
            )
    write_csv(output / "g0b_retained_truth_consistency.csv", g0b_rows)
    g0b = {
        "passed": all(row["passed"] for row in g0b_rows),
        "comparisons": len(g0b_rows),
        "threshold": threshold,
        "maximum_relative_max_abs_difference": max(
            row["relative_max_abs_difference"] for row in g0b_rows
        ),
        "maximum_absolute_difference": max(row["max_abs_difference"] for row in g0b_rows),
    }
    g0 = {
        "passed": g0a["passed"] and g0b["passed"],
        "G0a": g0a,
        "G0b": g0b,
        "tensor_shape": list(tensor.shape),
        "tensor_sha256": sha256_of(POOL_A),
    }
    write_json(output / "g0_summary.json", g0)
    outputs = [
        POOL_A,
        output / "candidate_columns.csv",
        output / "sensor_rows.csv",
        output / "sensitivity_diagnostics.csv",
        output / "state_index.csv",
        output / "g0a_system_determinism.csv",
        output / "g0b_retained_truth_consistency.csv",
        output / "g0_summary.json",
    ]
    manifest = manifest_payload(
        purpose="Stage 1 178-column sensitivity tensor and G0",
        started=started,
        inputs=direct_inputs() + [ATTEMPT_01_A, ATTEMPT_01 / "candidate_columns.csv"],
        outputs=outputs,
        gates={"preconditions": prerequisites, "G0a": g0a, "G0b": g0b},
        status="complete" if g0["passed"] else "gate_failed",
        extra={
            "candidate_order": list(pool),
            "finite_difference": {"method": CONFIG.finite_difference_method, "epsilon": CONFIG.epsilon},
            "g0_authority": "docs/CANDIDATE_DENSITY_ADDENDUM_02.md",
            "attempt_01_disposition": "g0_fail_environment_drift",
        },
    )
    write_json(output / "manifest.json", manifest)
    require(g0a["passed"], "g0a_system_determinism", rows=[row for row in g0a_rows if not row["bit_identical"]])
    require(g0b["passed"], "g0b_retained_truth_consistency", rows=[row for row in g0b_rows if not row["passed"]])
    return manifest


def emit_chains() -> dict:
    context, pool, prerequisites = preconditions()
    require(POOL_A.exists(), "pool_sensitivity_required", path=str(POOL_A))
    PILOT_OUTPUT.mkdir(parents=True, exist_ok=True)
    chains, permutations = build_chains(context)
    gate = chain_gate(chains, pool)
    payload = {
        "seed": CD_CONFIG.chain_seed,
        "n_chains": CD_CONFIG.n_chains,
        "canonical_order": list(pool),
        "chains": [
            {
                "chain_index": index,
                "non_truth_permutation": permutations[index],
                "membership": {
                    str(size): [node_id for node_id in pools[size] if node_id not in set(CONFIG.candidate_ids)]
                    for size in POOL_SIZES
                },
                "ordered_pools": {str(size): list(pools[size]) for size in POOL_SIZES},
            }
            for index, pools in chains.items()
        ],
        "gate": gate,
        "preconditions": prerequisites,
    }
    write_json(CHAINS_PATH, payload)
    return payload


class JsonlWriter:
    """Durable, de-duplicating per-trial JSONL writer."""

    def __init__(self, path: Path):
        self.path = path
        path.parent.mkdir(parents=True, exist_ok=True)
        self.lock = path.with_suffix(path.suffix + ".lock")
        self.lock_handle = self.lock.open("x")
        self.rows = []
        self.keys = set()
        try:
            if path.exists():
                with path.open(encoding="utf-8") as handle:
                    for line_number, line in enumerate(handle, start=1):
                        require(line.endswith("\n"), "jsonl_truncated", path=str(path), line=line_number)
                        row = json.loads(line)
                        key = tuple(row["trial_key"])
                        require(key not in self.keys, "jsonl_duplicate", path=str(path), key=key)
                        self.rows.append(row)
                        self.keys.add(key)
            self.handle = path.open("a", encoding="utf-8", newline="\n")
        except BaseException:
            self.lock_handle.close()
            self.lock.unlink(missing_ok=True)
            raise

    def append(self, row: dict) -> None:
        key = tuple(row["trial_key"])
        require(key not in self.keys, "jsonl_duplicate", path=str(self.path), key=key)
        self.handle.write(json.dumps(row, sort_keys=True, allow_nan=False, separators=(",", ":")) + "\n")
        self.handle.flush()
        os.fsync(self.handle.fileno())
        self.rows.append(row)
        self.keys.add(key)

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.handle.close()
        self.lock_handle.close()
        self.lock.unlink(missing_ok=True)


def pilot_trial_key(case: Case, sigma: float, replicate: int, estimator: str) -> list:
    return [case.case_id, float(sigma), int(replicate), estimator]


def _normalise_record(record: dict, position: int) -> dict:
    def finite_or_none(value):
        if value is None:
            return None
        number = float(value)
        return number if math.isfinite(number) else None

    return {
        "candidate_position": position,
        "node_id": record["node_id"],
        "objective": finite_or_none(record.get("objective")),
        "q_hat": finite_or_none(record.get("q_hat")),
        "relative_residual": finite_or_none(record.get("relative_residual")),
        "score": finite_or_none(record.get("score")),
        "hydraulically_acceptable": bool(record.get("hydraulically_acceptable", False)),
        "verified_residual": finite_or_none(record.get("verified_residual")),
        "verified_gate_passed": bool(record.get("verified_gate_passed", True)),
        "verification_error": record.get("verification_error"),
        "n_function_evaluations": int(record.get("n_function_evaluations", 0)),
        "used_bounded_fallback": bool(record.get("used_bounded_fallback", False)),
        "refit_attempted": bool(record.get("refit_attempted", False)),
        "max_relative_continuity": finite_or_none(record.get("max_relative_continuity")),
    }


def candidate_records_for_trial(
    *,
    method: str,
    case: Case,
    sigma: float,
    replicate: int,
    observation: np.ndarray,
    matrix: np.ndarray,
    pool_ids: tuple[str, ...],
    candidate_indices: list[int],
    search,
    verifier,
    continuity_scale: float,
) -> tuple[list[dict], dict]:
    started = time.perf_counter()
    search_before = search.solver.n_solver_calls_total
    verifier_before = verifier.solver.n_solver_calls_total
    if method == "linear_nearest_signature":
        scores, _ = lv.score_estimator(
            "nearest_signature",
            matrix,
            np.asarray(observation, dtype=float)[None, :],
            SCORE_CONFIG,
            None,
        )
        starts = nle.linear_start_magnitudes(matrix, observation)
        records = []
        for position, node_id in enumerate(pool_ids):
            q_hat = float(starts[position])
            residual = observation - matrix[:, position] * q_hat
            records.append(
                {
                    "node_id": node_id,
                    "objective": float(residual @ residual),
                    "q_hat": q_hat,
                    "relative_residual": None,
                    "score": float(scores[0, position]),
                    "hydraulically_acceptable": True,
                    "verified_residual": 0.0,
                    "verified_gate_passed": True,
                    "verification_error": None,
                    "n_function_evaluations": 0,
                    "used_bounded_fallback": False,
                    "refit_attempted": False,
                    "max_relative_continuity": None,
                }
            )
        tie_key = int(linear_priority_key(case, sigma, replicate)[0])
        stable_keys = None
    else:
        estimate = nle.exhaustive_nonlinear_estimate(
            search,
            candidate_indices,
            observation,
            A_S=matrix,
            max_magnitude=CONFIG.max_magnitude_fraction * continuity_scale,
            continuity_scale=continuity_scale,
            tie_tolerance=CONFIG.nonlinear_tie_tolerance,
        )
        records = []
        for position, fit in enumerate(estimate.fits):
            verified_residual = None
            verification_error = None
            verified_gate_passed = False
            try:
                _, solution = verifier.full_heads(
                    int(candidate_indices[position]), max(float(fit.q_hat), 0.0)
                )
                verified_residual = float(solution.get("residual", np.inf))
                verified_gate_passed = bool(
                    np.isfinite(verified_residual)
                    and verified_residual / continuity_scale < nle.RELATIVE_CONTINUITY_TOLERANCE
                )
            except GateFailure as error:
                verification_error = str(error)
            records.append(
                {
                    "node_id": pool_ids[position],
                    "objective": float(fit.objective),
                    "q_hat": float(fit.q_hat),
                    "relative_residual": float(fit.relative_residual),
                    "score": None,
                    "hydraulically_acceptable": bool(fit.hydraulically_acceptable),
                    "verified_residual": verified_residual,
                    "verified_gate_passed": verified_gate_passed,
                    "verification_error": verification_error,
                    "n_function_evaluations": int(fit.n_function_evaluations),
                    "used_bounded_fallback": bool(fit.used_bounded_fallback),
                    "refit_attempted": bool(fit.refit_attempted),
                    "max_relative_continuity": float(fit.max_relative_continuity),
                }
            )
        tie_key = None
        stable_keys = list(trial_keys_for(case, sigma, replicate))
    meta = {
        "stable_rng_keys": stable_keys,
        "tie_priority_key": tie_key,
        "continuity_scale": continuity_scale,
        "evaluation_counts": {
            "candidate_function_evaluations": sum(row["n_function_evaluations"] for row in records),
            "search_solver_calls": search.solver.n_solver_calls_total - search_before,
            "verification_solver_calls": verifier.solver.n_solver_calls_total - verifier_before,
            "bounded_fallbacks": sum(int(row["used_bounded_fallback"]) for row in records),
        },
        "wall_clock_seconds": time.perf_counter() - started,
    }
    return [_normalise_record(record, position) for position, record in enumerate(records)], meta


def selection_kwargs(payload: dict, true_node_id: str) -> dict:
    kwargs = {"true_node_id": true_node_id}
    if payload["estimator"] == "linear_nearest_signature":
        kwargs["tie_priority_key"] = payload["tie_priority_key"]
    else:
        kwargs["trial_keys"] = tuple(payload["stable_rng_keys"])
        kwargs["continuity_scale"] = payload["continuity_scale"]
    return kwargs


def select_payload(payload: dict, pool_ids: tuple[str, ...]):
    return select_from_records(
        payload["candidate_records"],
        pool_ids,
        estimator=payload["estimator"],
        **selection_kwargs(payload, payload["true_parent_node_id"]),
    )


def apply_winner_gate(
    selection,
    gate: str,
    *,
    on_winner_gate_failure: str = "raise",
    **context,
) -> str:
    """Apply the winning-fit hydraulic re-solve gate and return the disposition.

    ``raise`` is the Stage 1 behaviour and the default: a winner whose strict
    re-solve fails aborts the run through the same ``require`` failure, with the
    same gate name and payload, that this call replaced.

    ``record`` is authorised for the Stage 2 full run only (agent brief,
    2026-09-22, section A2). The check and its tolerance are unchanged; the
    trial is recorded as ``winning_fit_gate_failed`` instead of aborting, so one
    rejected winner cannot discard a night of completed trials. A recorded
    failure stays in every denominator and counts as incorrect.
    """
    require(
        on_winner_gate_failure in ("raise", "record"),
        "winner_gate_mode",
        actual=on_winner_gate_failure,
    )
    if selection.gate_passed:
        return "ok"
    require(on_winner_gate_failure == "record", gate, **context)
    return "winning_fit_gate_failed"


def make_trial_result(
    *,
    context,
    case: Case,
    sigma: float,
    replicate: int,
    method: str,
    selection,
    payload: dict,
    magnitude: float,
    observation: np.ndarray,
    clean: np.ndarray,
    anchor: dict | None,
) -> TrialResult:
    graph = context.parent_graph
    predicted = selection.winner_node_id
    hops = nx.shortest_path_length(graph, case.location, predicted)
    distance = nx.shortest_path_length(graph, case.location, predicted, weight="weight")
    q_hat = selection.q_hat
    error = abs(q_hat - magnitude)
    records = payload["candidate_records"]
    true_record = next(row for row in records if row["node_id"] == case.location)
    max_continuity = [
        row["max_relative_continuity"]
        for row in records
        if row["max_relative_continuity"] is not None
    ]
    return TrialResult(
        experiment=PILOT_EXPERIMENT,
        truth_arm=CD_CONFIG.arm,
        inversion_arm=CD_CONFIG.arm,
        case_id=case.case_id,
        state_id=case.state,
        state_position=case.state_position,
        scenario_index=case.source_scenario,
        noise_condition="clean" if sigma == 0 else f"sigma_{sigma:g}mm",
        noise_replicate=replicate,
        noise_sd_mm=sigma,
        magnitude_fraction=case.fraction,
        true_parent_node_id=case.location,
        predicted_parent_node_id=predicted,
        method=method,
        method_label="Linear nearest signature" if method == METHODS[0] else "Nonlinear one-sparse",
        true_magnitude_m3s=magnitude,
        estimated_magnitude_m3s=q_hat,
        absolute_magnitude_error_m3s=error,
        relative_magnitude_error=error / magnitude,
        exact_location_correct=predicted == case.location,
        within_1_hop_correct=bool(hops <= 1),
        graph_distance_hops=float(hops),
        true_location_rank=selection.true_location_rank,
        observation_norm_m=float(np.linalg.norm(observation)),
        runtime_seconds=float(payload["wall_clock_seconds"]),
        tie_set_size=len(selection.tie_set_node_ids),
        n_hydraulic_evaluations=int(payload["evaluation_counts"]["candidate_function_evaluations"]),
        n_unacceptable_fits=sum(not row["hydraulically_acceptable"] for row in records),
        max_relative_continuity=max(max_continuity) if max_continuity else None,
        estimator=method,
        sigma_mm=sigma,
        replicate=replicate,
        magnitude_label="exploratory" if case.fraction == 0.01 else "retained",
        noise_label="none" if sigma == 0 else (
            "retained" if sigma == CONFIG.retained_noise_mm else "exploratory"
        ),
        snr=None if sigma == 0 else float(
            np.linalg.norm(clean) / ((sigma / 1000.0) * np.sqrt(len(clean)))
        ),
        solver_tolerance_profile="verification" if sigma == 0 else "operational",
        precision_ratio=None if anchor is None or not anchor.get("precision_ratio") else float(anchor["precision_ratio"]),
        below_numerical_resolution=False if anchor is None else anchor["below_numerical_resolution"].lower() == "true",
        precision_status="scorable" if anchor is None else anchor["precision_status"],
        tie_block_ids=json.dumps(selection.tie_set_node_ids, separators=(",", ":")),
        unacceptable_candidate_ids=json.dumps(
            [row["node_id"] for row in records if not row["hydraulically_acceptable"]],
            separators=(",", ":"),
        ),
        true_candidate_unacceptable=not true_record["hydraulically_acceptable"],
        n_bounded_fallbacks=int(payload["evaluation_counts"]["bounded_fallbacks"]),
        n_solver_calls_total=int(payload["evaluation_counts"]["search_solver_calls"]),
        objective=selection.objective,
        graph_distance_m=float(distance),
        top3_correct=case.location in selection.order_node_ids[:3],
        noise_sha256=payload["noise_sha256"],
    )


def initialize_pilot_worker(matrix_path: str, chains_path: str) -> None:
    global _PILOT_CONTEXT, _PILOT_NOISE, _PILOT_MATRIX, _PILOT_POOL, _PILOT_POOL20, _PILOT_ANCHOR
    _PILOT_CONTEXT = study_context()
    _PILOT_NOISE = NoiseBank()
    _PILOT_MATRIX = np.load(matrix_path, mmap_mode="r", allow_pickle=False)
    _PILOT_POOL = canonical_pool(_PILOT_CONTEXT)
    chain_data = json.loads(Path(chains_path).read_text(encoding="utf-8"))
    _PILOT_POOL20 = tuple(chain_data["chains"][0]["ordered_pools"]["20"])
    _PILOT_ANCHOR = {
        (row["case_id"], float(row["sigma_mm"]), int(row["replicate"]), row["estimator"]): row
        for row in read_csv(ANCHOR_CSV)
    }


def evaluate_pilot_case(case: Case, on_winner_gate_failure: str = "raise") -> list[dict]:
    context = _PILOT_CONTEXT
    noise = _PILOT_NOISE
    full_pool = _PILOT_POOL
    pool20 = _PILOT_POOL20
    state_tensor_position = CONFIG.states.index(case.state)
    full_matrix = np.asarray(_PILOT_MATRIX[state_tensor_position], dtype=float)
    full_candidates = [context.arm_indices[CD_CONFIG.arm][node_id] for node_id in full_pool]
    pool20_positions = [full_pool.index(node_id) for node_id in pool20]
    pool20_matrix = full_matrix[:, pool20_positions]
    pool20_candidates = [context.arm_indices[CD_CONFIG.arm][node_id] for node_id in pool20]
    sensors = [context.arm_indices[CD_CONFIG.arm][node_id] for node_id in CONFIG.sensor_ids]
    truth_candidates = [context.arm_indices[CD_CONFIG.arm][node_id] for node_id in CONFIG.candidate_ids]
    demands = context.demands[CD_CONFIG.arm]["controlled"][case.state_position]
    bundles = []
    with threadpool_limits(limits=1):
        for sigma, replicate in PILOT_CONDITIONS:
            profile = "verification" if sigma == 0 else "operational"
            truth = exact_probe(context.arms[CD_CONFIG.arm], demands, sensors, profile=profile, role="truth")
            magnitude = case.fraction * consumer_total(truth.demands)
            difference, _ = truth.full_heads(truth_candidates[case.location_index], magnitude)
            clean = difference[truth.sensor_nodes]
            vector = noise.vector(case, sigma, replicate)
            observation = np.asarray(clean) + vector
            continuity_scale = consumer_total(truth.demands)
            for method in METHODS:
                search = exact_probe(context.arms[CD_CONFIG.arm], demands, sensors, profile=profile, role="search")
                verifier = exact_probe(context.arms[CD_CONFIG.arm], demands, sensors, profile=profile, role="truth")
                full_records, full_meta = candidate_records_for_trial(
                    method=method,
                    case=case,
                    sigma=sigma,
                    replicate=replicate,
                    observation=observation,
                    matrix=full_matrix,
                    pool_ids=full_pool,
                    candidate_indices=full_candidates,
                    search=search,
                    verifier=verifier,
                    continuity_scale=continuity_scale,
                )
                full_payload = {
                    "trial_key": pilot_trial_key(case, sigma, replicate, method),
                    "case_id": case.case_id,
                    "state_id": case.state,
                    "scenario_index": case.source_scenario,
                    "sigma_mm": sigma,
                    "replicate": replicate,
                    "estimator": method,
                    "true_parent_node_id": case.location,
                    "magnitude_fraction": case.fraction,
                    "true_magnitude_m3s": magnitude,
                    "noise_sha256": array_hash(vector),
                    "candidate_pool_size": len(full_pool),
                    "candidate_records": full_records,
                    **full_meta,
                }
                full_selection = select_payload(full_payload, full_pool)
                apply_winner_gate(
                    full_selection,
                    "winning_fit_hydraulics",
                    on_winner_gate_failure=on_winner_gate_failure,
                    case_id=case.case_id,
                    sigma=sigma,
                    replicate=replicate,
                    estimator=method,
                    winner=full_selection.winner_node_id,
                    relative=full_selection.gate_relative_residual,
                )

                direct_search = exact_probe(
                    context.arms[CD_CONFIG.arm], demands, sensors, profile=profile, role="search"
                )
                direct_verifier = exact_probe(
                    context.arms[CD_CONFIG.arm], demands, sensors, profile=profile, role="truth"
                )
                direct_records, direct_meta = candidate_records_for_trial(
                    method=method,
                    case=case,
                    sigma=sigma,
                    replicate=replicate,
                    observation=observation,
                    matrix=pool20_matrix,
                    pool_ids=pool20,
                    candidate_indices=pool20_candidates,
                    search=direct_search,
                    verifier=direct_verifier,
                    continuity_scale=continuity_scale,
                )
                direct_payload = {
                    "trial_key": pilot_trial_key(case, sigma, replicate, method),
                    "case_id": case.case_id,
                    "state_id": case.state,
                    "scenario_index": case.source_scenario,
                    "sigma_mm": sigma,
                    "replicate": replicate,
                    "estimator": method,
                    "true_parent_node_id": case.location,
                    "magnitude_fraction": case.fraction,
                    "true_magnitude_m3s": magnitude,
                    "noise_sha256": array_hash(vector),
                    "candidate_pool_size": len(pool20),
                    "candidate_records": direct_records,
                    **direct_meta,
                }
                direct_selection = select_payload(direct_payload, pool20)
                apply_winner_gate(
                    direct_selection,
                    "winning_fit_hydraulics_direct_p20",
                    on_winner_gate_failure=on_winner_gate_failure,
                    case_id=case.case_id,
                    sigma=sigma,
                    replicate=replicate,
                    estimator=method,
                    winner=direct_selection.winner_node_id,
                    relative=direct_selection.gate_relative_residual,
                )
                anchor = _PILOT_ANCHOR.get((case.case_id, sigma, replicate, method))
                result = make_trial_result(
                    context=context,
                    case=case,
                    sigma=sigma,
                    replicate=replicate,
                    method=method,
                    selection=full_selection,
                    payload=full_payload,
                    magnitude=magnitude,
                    observation=observation,
                    clean=clean,
                    anchor=anchor,
                )
                bundles.append(
                    {"full": full_payload, "direct": direct_payload, "result": result.as_dict()}
                )
    return bundles


def expected_pilot_keys(selected_cases: list[Case]) -> set[tuple]:
    return {
        tuple(pilot_trial_key(case, sigma, replicate, method))
        for case in selected_cases
        for sigma, replicate in PILOT_CONDITIONS
        for method in METHODS
    }


def flatten_candidate_records(jsonl_path: Path, output: Path) -> None:
    columns = [
        "case_id", "state_id", "scenario_index", "sigma_mm", "replicate", "estimator",
        "true_parent_node_id", "magnitude_fraction", "candidate_pool_size", "candidate_position",
        "node_id", "objective", "q_hat", "relative_residual", "score",
        "hydraulically_acceptable", "verified_residual", "verified_gate_passed",
        "verification_error", "n_function_evaluations", "used_bounded_fallback",
        "refit_attempted", "max_relative_continuity", "stable_rng_keys", "tie_priority_key",
        "continuity_scale", "search_solver_calls", "verification_solver_calls",
    ]
    temporary = output.with_suffix(output.suffix + ".tmp")
    with jsonl_path.open(encoding="utf-8") as source, temporary.open("wb") as raw:
        with gzip.GzipFile(filename="", mode="wb", fileobj=raw, mtime=0) as compressed:
            with io.TextIOWrapper(compressed, encoding="utf-8", newline="") as text_handle:
                writer = csv.DictWriter(text_handle, fieldnames=columns, lineterminator="\n")
                writer.writeheader()
                for line in source:
                    payload = json.loads(line)
                    for record in payload["candidate_records"]:
                        writer.writerow(
                            {
                                **{name: payload.get(name) for name in columns if name in payload},
                                **record,
                                "stable_rng_keys": json.dumps(payload.get("stable_rng_keys"), separators=(",", ":")),
                                "tie_priority_key": payload.get("tie_priority_key"),
                                "search_solver_calls": payload["evaluation_counts"]["search_solver_calls"],
                                "verification_solver_calls": payload["evaluation_counts"]["verification_solver_calls"],
                            }
                        )
    temporary.replace(output)


def anchor_map() -> dict[tuple, dict]:
    return {
        (row["case_id"], float(row["sigma_mm"]), int(row["replicate"]), row["estimator"]): row
        for row in read_csv(ANCHOR_CSV)
    }


def g1_comparison_row(payload: dict, anchor: dict) -> dict:
    """One Addendum 2 G1 comparison: this study's 9-slice against the anchor.

    Extracted from ``gate_rows`` unchanged so Stage 2's full-grid G1 applies the
    identical rule to the identical fields rather than restating it.
    """
    key = tuple(payload["trial_key"])
    p9 = select_payload(payload, tuple(CONFIG.candidate_ids))
    objective_difference = abs(p9.objective - float(anchor["objective"]))
    anchor_tie_size = int(anchor["tie_set_size"])
    slice_tie_size = len(p9.tie_set_node_ids)
    hard_gate_applies = anchor_tie_size == 1 and slice_tie_size == 1
    prediction_agrees = anchor["predicted_parent_node_id"] == p9.winner_node_id
    rank_agrees = int(anchor["true_location_rank"]) == p9.true_location_rank
    return {
        "case_id": key[0],
        "sigma_mm": key[1],
        "replicate": key[2],
        "estimator": key[3],
        "anchor_prediction": anchor["predicted_parent_node_id"],
        "slice_prediction": p9.winner_node_id,
        "anchor_rank": int(anchor["true_location_rank"]),
        "slice_rank": p9.true_location_rank,
        "anchor_tie_set_size": anchor_tie_size,
        "slice_tie_set_size": slice_tie_size,
        "tie_status": (
            "untied_in_both"
            if hard_gate_applies
            else "tied_in_both"
            if anchor_tie_size > 1 and slice_tie_size > 1
            else "anchor_tied_only"
            if anchor_tie_size > 1
            else "slice_tied_only"
        ),
        "objective_difference": objective_difference,
        "prediction_agrees": prediction_agrees,
        "rank_agrees": rank_agrees,
        "hard_gate_applies": hard_gate_applies,
        "hard_gate_passed": not hard_gate_applies or (prediction_agrees and rank_agrees),
    }


def gate_rows(full_rows: list[dict], direct_rows: list[dict], pool: tuple[str, ...], pool20: tuple[str, ...]):
    anchors = anchor_map()
    g1_rows, g2_rows = [], []
    direct_by_key = {tuple(row["trial_key"]): row for row in direct_rows}
    for payload in full_rows:
        key = tuple(payload["trial_key"])
        g1_rows.append(g1_comparison_row(payload, anchors[key]))
        sliced20 = select_payload(payload, pool20)
        direct = select_payload(direct_by_key[key], pool20)
        direct_difference = abs(sliced20.objective - direct.objective)
        g2_rows.append(
            {
                "case_id": key[0],
                "sigma_mm": key[1],
                "replicate": key[2],
                "estimator": key[3],
                "slice_prediction": sliced20.winner_node_id,
                "direct_prediction": direct.winner_node_id,
                "slice_rank": sliced20.true_location_rank,
                "direct_rank": direct.true_location_rank,
                "slice_tie_set_size": len(sliced20.tie_set_node_ids),
                "direct_tie_set_size": len(direct.tie_set_node_ids),
                "tie_status": "all_tied" if len(sliced20.tie_set_node_ids) == len(pool20) else "unique_or_partial",
                "objective_difference": direct_difference,
                "passed": sliced20.winner_node_id == direct.winner_node_id
                and sliced20.true_location_rank == direct.true_location_rank
                and len(sliced20.tie_set_node_ids) == len(direct.tie_set_node_ids)
                and direct_difference <= 1e-9,
            }
        )
    return g1_rows, g2_rows


def summarize_g1(rows: list[dict]) -> dict:
    """Summarise Addendum 2 G1 without gating ties or objective drift."""
    per_estimator = {}
    for estimator in METHODS:
        selected = [row for row in rows if row["estimator"] == estimator]
        hard = [row for row in selected if row["hard_gate_applies"]]
        tied = [row for row in selected if not row["hard_gate_applies"]]
        differences = np.asarray([row["objective_difference"] for row in selected], dtype=float)
        per_estimator[estimator] = {
            "hard_untied_comparisons": len(hard),
            "hard_untied_mismatches": [row for row in hard if not row["hard_gate_passed"]],
            "tied_in_either_count": len(tied),
            "tied_prediction_agreement_count": sum(row["prediction_agrees"] for row in tied),
            "tied_prediction_agreement_rate": (
                sum(row["prediction_agrees"] for row in tied) / len(tied) if tied else None
            ),
            "tied_rank_agreement_count": sum(row["rank_agrees"] for row in tied),
            "tied_rank_agreement_rate": sum(row["rank_agrees"] for row in tied) / len(tied) if tied else None,
            "objective_absolute_difference": {
                "count": len(differences),
                "minimum": float(np.min(differences)),
                "median": float(np.median(differences)),
                "mean": float(np.mean(differences)),
                "p90": float(np.quantile(differences, 0.90)),
                "p95": float(np.quantile(differences, 0.95)),
                "maximum": float(np.max(differences)),
            },
        }
    hard_rows = [row for row in rows if row["hard_gate_applies"]]
    mismatches = [row for row in hard_rows if not row["hard_gate_passed"]]
    return {
        "passed": not mismatches,
        "comparisons": len(rows),
        "hard_untied_comparisons": len(hard_rows),
        "hard_untied_mismatches": mismatches,
        "tied_in_either_comparisons": len(rows) - len(hard_rows),
        "objective_differences_are_report_only": True,
        "ties_are_report_only": True,
        "per_estimator": per_estimator,
    }


def pilot_manifest_base(inputs: list[Path], prerequisites: dict, workers: int) -> dict:
    return {
        "schema_version": 1,
        "purpose": "Candidate-density Stage 1 pilot, G1/G2, and resume evidence",
        "status": "running",
        "created_at": utc_now(),
        "predeclaration_commit": None,
        "predeclaration_sha256": CD_CONFIG.predeclaration_sha256,
        "addendum_01_commit": None,
        "addendum_01_sha256": CD_CONFIG.addendum_01_sha256,
        "addendum_02_commit": None,
        "addendum_02_sha256": CD_CONFIG.addendum_02_sha256,
        "protocol_documents_committed_at_run": {
            "predeclaration": False,
            "addendum_01": False,
            "addendum_02": False,
        },
        "predeclaration_commit_gate": {
            "passed": False,
            "waived_by_user": True,
            "waiver_date": "2026-09-22",
            "base_commit": BASE_COMMIT,
        },
        "code_commit": git("rev-parse", "HEAD"),
        "code_provenance": code_provenance(),
        "seeds": {
            "chain": CD_CONFIG.chain_seed,
            "study": CONFIG.study_seed,
            "linear_ties": CONFIG.linear_tie_seed,
            "packed": CONFIG.packed_seed,
        },
        "package_versions": package_versions(),
        "python_version": platform.python_version(),
        "python_executable": str(Path(os.sys.executable).resolve()),
        "blas_environment": {name: os.environ.get(name) for name in BLAS_ENV},
        "input_sha256": file_hashes(inputs),
        "worker_count": workers,
        "pilot_conditions": [list(value) for value in PILOT_CONDITIONS],
        "run_segments": [],
        "gate_results": {"preconditions": prerequisites},
    }


def load_or_create_pilot_manifest(inputs: list[Path], prerequisites: dict, workers: int) -> dict:
    path = PILOT_OUTPUT / "manifest.json"
    current = pilot_manifest_base(inputs, prerequisites, workers)
    if not path.exists():
        return current
    previous = json.loads(path.read_text(encoding="utf-8"))
    require(previous["predeclaration_sha256"] == current["predeclaration_sha256"], "resume_predeclaration")
    require(previous["addendum_01_sha256"] == current["addendum_01_sha256"], "resume_addendum_01")
    require(previous["addendum_02_sha256"] == current["addendum_02_sha256"], "resume_addendum_02")
    require(previous["input_sha256"] == current["input_sha256"], "resume_inputs")
    require(
        previous["code_provenance"]["source_sha256"] == current["code_provenance"]["source_sha256"],
        "resume_source",
    )
    require(previous["package_versions"] == current["package_versions"], "resume_packages")
    previous["status"] = "running"
    previous["worker_count"] = workers
    previous["blas_environment"] = current["blas_environment"]
    return previous


def low_demand_stratum(context, pool: tuple[str, ...]) -> tuple[set[str], dict]:
    position = context.states.state_ids.index(114)
    demands = context.demands[CD_CONFIG.arm]["controlled"][position]
    ranked = sorted(
        ((float(demands[context.arm_indices[CD_CONFIG.arm][node_id]]), node_id) for node_id in pool),
        key=lambda item: (item[0], item[1]),
    )
    count = math.ceil(len(pool) / 4)
    chosen = {node_id for _, node_id in ranked[:count]}
    return chosen, {
        "definition": "lowest ceil(P/4) candidates by (state-114 demand, node ID)",
        "count": count,
        "maximum_selected_demand_m3s": max(value for value, node_id in ranked if node_id in chosen),
        "selected_node_ids": sorted(chosen),
    }


def diagnostics_from_records(context, pool: tuple[str, ...], rows: list[dict], segment_seconds: float) -> tuple[dict, dict]:
    low, low_definition = low_demand_stratum(context, pool)
    counts = {
        "all": {"fits": 0, "unacceptable": 0},
        "low_demand": {"fits": 0, "unacceptable": 0},
        "other": {"fits": 0, "unacceptable": 0},
    }
    nonlinear_trial_seconds = []
    for payload in rows:
        if payload["estimator"] != "nonlinear_one_sparse":
            continue
        nonlinear_trial_seconds.append(float(payload["wall_clock_seconds"]))
        for record in payload["candidate_records"]:
            stratum = "low_demand" if record["node_id"] in low else "other"
            counts["all"]["fits"] += 1
            counts[stratum]["fits"] += 1
            if not record["hydraulically_acceptable"]:
                counts["all"]["unacceptable"] += 1
                counts[stratum]["unacceptable"] += 1
    for value in counts.values():
        value["rate"] = value["unacceptable"] / value["fits"] if value["fits"] else None
    values = np.asarray(nonlinear_trial_seconds, dtype=float)
    full_trials = CD_CONFIG.expected_trials
    workers = 24
    estimates = {
        "basis": "P=178 nonlinear per-trial worker time; planning only, runtime is non-citable",
        "pilot_parallel_wall_clock_seconds": segment_seconds,
        "pilot_nonlinear_trials": len(values),
        "full_trial_count": full_trials,
        "workers": workers,
        "low_hours": float(np.quantile(values, 0.25) * full_trials / workers / 3600.0),
        "central_hours": float(np.mean(values) * full_trials / workers / 3600.0),
        "high_hours": float(np.quantile(values, 0.75) * full_trials / workers / 3600.0),
        "risk_note": (
            "Projection excludes host-load surprises and Windows process-start overhead. "
            "Resume is case-durable; an unattended run should retain power and disable sleep."
        ),
    }
    return {"low_demand_definition": low_definition, "counts": counts}, estimates


def run_pilot(*, workers: int = 24, stop_after_cases: int | None = None) -> dict:
    started = time.perf_counter()
    context, pool, prerequisites = preconditions()
    require(POOL_A.exists() and CHAINS_PATH.exists(), "pilot_inputs", matrix=str(POOL_A), chains=str(CHAINS_PATH))
    if workers > 1:
        require(
            all(os.environ.get(name) == "1" for name in BLAS_ENV),
            "blas_pinned",
            actual={name: os.environ.get(name) for name in BLAS_ENV},
        )
    chains_data = json.loads(CHAINS_PATH.read_text(encoding="utf-8"))
    pool20 = tuple(chains_data["chains"][0]["ordered_pools"]["20"])
    pilot_cases = [case for case in cases(context) if case.state == 114]
    expected = expected_pilot_keys(pilot_cases)
    inputs = direct_inputs(include_pool=True) + [
        SENSITIVITY_OUTPUT / "manifest.json",
        SELECTION_OUTPUT / "manifest.json",
    ]
    manifest = load_or_create_pilot_manifest(inputs, prerequisites, workers)
    segment = {
        "started_at": utc_now(),
        "ended_at": None,
        "wall_clock_seconds": None,
        "status": "running",
        "workers": workers,
        "stop_after_cases": stop_after_cases,
        "dirty_tree": git("status", "--porcelain", "--untracked-files=normal").splitlines(),
    }
    manifest["run_segments"].append(segment)
    write_json(PILOT_OUTPUT / "manifest.json", manifest)
    full_path = PILOT_OUTPUT / "candidate_records.jsonl"
    direct_path = PILOT_OUTPUT / "direct_p20_candidate_records.jsonl"
    result_path = PILOT_OUTPUT / "case_results.csv"
    try:
        with JsonlWriter(full_path) as full_writer, JsonlWriter(direct_path) as direct_writer, ResultWriter(result_path) as result_writer:
            completed = full_writer.keys & direct_writer.keys
            result_keys = {
                (row["case_id"], float(row["sigma_mm"]), int(row["replicate"]), row["estimator"])
                for row in result_writer.rows
            }
            completed &= result_keys
            tasks = [
                case
                for case in pilot_cases
                if any(
                    tuple(pilot_trial_key(case, sigma, replicate, method)) not in completed
                    for sigma, replicate in PILOT_CONDITIONS
                    for method in METHODS
                )
            ]
            if stop_after_cases is not None:
                tasks = tasks[:stop_after_cases]
            if tasks:
                if workers > 1:
                    with ProcessPoolExecutor(
                        max_workers=workers,
                        initializer=initialize_pilot_worker,
                        initargs=(str(POOL_A), str(CHAINS_PATH)),
                    ) as executor:
                        outputs = executor.map(evaluate_pilot_case, tasks, chunksize=1)
                        for index, bundles in enumerate(outputs, start=1):
                            for bundle in bundles:
                                key = tuple(bundle["full"]["trial_key"])
                                if key not in full_writer.keys:
                                    full_writer.append(bundle["full"])
                                if key not in direct_writer.keys:
                                    direct_writer.append(bundle["direct"])
                                result_key = (
                                    bundle["result"]["experiment"],
                                    bundle["result"]["case_id"],
                                    float(bundle["result"]["sigma_mm"]),
                                    int(bundle["result"]["replicate"]),
                                    bundle["result"]["estimator"],
                                )
                                if result_key not in result_writer.keys:
                                    result_writer.append(bundle["result"])
                            manifest["progress"] = {
                                "completed_trial_rows": len(full_writer.keys),
                                "expected_trial_rows": len(expected),
                                "completed_cases_this_segment": index,
                            }
                            write_json(PILOT_OUTPUT / "manifest.json", manifest)
                            print(f"pilot: {index}/{len(tasks)} cases; {len(full_writer.keys)}/{len(expected)} trial rows", flush=True)
            complete = full_writer.keys == expected and direct_writer.keys == expected and len(result_writer.rows) == len(expected)
            segment["new_case_tasks"] = len(tasks)
            segment["completed_trial_rows"] = len(full_writer.keys)
        segment["ended_at"] = utc_now()
        segment["wall_clock_seconds"] = time.perf_counter() - started
        if not complete:
            segment["status"] = "interrupted_after_declared_case_boundary"
            manifest["status"] = "interrupted"
            write_json(PILOT_OUTPUT / "manifest.json", manifest)
            return manifest

        full_rows = []
        with full_path.open(encoding="utf-8") as handle:
            full_rows = [json.loads(line) for line in handle]
        direct_rows = []
        with direct_path.open(encoding="utf-8") as handle:
            direct_rows = [json.loads(line) for line in handle]
        require({tuple(row["trial_key"]) for row in full_rows} == expected, "pilot_full_inventory")
        require({tuple(row["trial_key"]) for row in direct_rows} == expected, "pilot_direct_inventory")
        g1_rows, g2_rows = gate_rows(full_rows, direct_rows, pool, pool20)
        write_csv(PILOT_OUTPUT / "g1_anchor_reproduction.csv", g1_rows)
        write_csv(PILOT_OUTPUT / "g2_slice_vs_direct.csv", g2_rows)
        g1 = summarize_g1(g1_rows)
        g2 = {
            "passed": all(row["passed"] for row in g2_rows),
            "comparisons": len(g2_rows),
            "mismatches": [row for row in g2_rows if not row["passed"]],
            "maximum_objective_difference": max(row["objective_difference"] for row in g2_rows),
        }
        write_json(PILOT_OUTPUT / "g1_summary.json", g1)
        write_json(PILOT_OUTPUT / "g2_summary.json", g2)
        require(
            g1["passed"],
            "g1_anchor_consistency_untied",
            mismatches=g1["hard_untied_mismatches"],
        )
        require(g2["passed"], "g2_slice_equals_direct", mismatches=g2["mismatches"])
        candidate_csv = PILOT_OUTPUT / "candidate_records.csv.gz"
        direct_csv = PILOT_OUTPUT / "direct_p20_candidate_records.csv.gz"
        flatten_candidate_records(full_path, candidate_csv)
        flatten_candidate_records(direct_path, direct_csv)
        unacceptable, projection = diagnostics_from_records(
            context, pool, full_rows, float(segment["wall_clock_seconds"])
        )
        write_json(PILOT_OUTPUT / "unacceptable_fit_summary.json", unacceptable)
        write_json(PILOT_OUTPUT / "full_run_projection.json", projection)
        segment["status"] = "complete"
        manifest["status"] = "complete"
        manifest["gate_results"].update({"G1": g1, "G2": g2})
        manifest["unacceptable_fits"] = unacceptable
        manifest["full_run_projection"] = projection
        output_paths = [
            CHAINS_PATH,
            full_path,
            direct_path,
            result_path,
            candidate_csv,
            direct_csv,
            PILOT_OUTPUT / "g1_anchor_reproduction.csv",
            PILOT_OUTPUT / "g2_slice_vs_direct.csv",
            PILOT_OUTPUT / "g1_summary.json",
            PILOT_OUTPUT / "g2_summary.json",
            PILOT_OUTPUT / "unacceptable_fit_summary.json",
            PILOT_OUTPUT / "full_run_projection.json",
        ]
        manifest["output_sha256"] = {
            path.relative_to(PILOT_OUTPUT).as_posix(): sha256_of(path) for path in output_paths
        }
        write_json(PILOT_OUTPUT / "manifest.json", manifest)
        return manifest
    except GateFailure as failure:
        segment.update(
            ended_at=utc_now(),
            wall_clock_seconds=time.perf_counter() - started,
            status="gate_failed",
        )
        manifest["status"] = "gate_failed"
        manifest["gate_results"][failure.gate] = failure.payload()
        write_json(PILOT_OUTPUT / "manifest.json", manifest)
        raise
    except BaseException:
        segment.update(
            ended_at=utc_now(),
            wall_clock_seconds=time.perf_counter() - started,
            status="interrupted",
        )
        manifest["status"] = "interrupted"
        write_json(PILOT_OUTPUT / "manifest.json", manifest)
        raise


def resume_check(workers: int = 24) -> dict:
    tracked = [
        PILOT_OUTPUT / "candidate_records.jsonl",
        PILOT_OUTPUT / "direct_p20_candidate_records.jsonl",
        PILOT_OUTPUT / "case_results.csv",
        PILOT_OUTPUT / "candidate_records.csv.gz",
        PILOT_OUTPUT / "direct_p20_candidate_records.csv.gz",
        PILOT_OUTPUT / "g1_anchor_reproduction.csv",
        PILOT_OUTPUT / "g2_slice_vs_direct.csv",
    ]
    before = {path.name: sha256_of(path) for path in tracked}
    run_pilot(workers=workers)
    after = {path.name: sha256_of(path) for path in tracked}
    full_rows = []
    with (PILOT_OUTPUT / "candidate_records.jsonl").open(encoding="utf-8") as handle:
        full_rows = [json.loads(line) for line in handle]
    result = {
        "passed": before == after,
        "before_sha256": before,
        "after_sha256": after,
        "candidate_record_rows": len(full_rows),
        "unique_trial_keys": len({tuple(row["trial_key"]) for row in full_rows}),
        "expected_trial_keys": 36 * len(PILOT_CONDITIONS) * len(METHODS),
        "no_missing_or_duplicate_rows": len(full_rows)
        == len({tuple(row["trial_key"]) for row in full_rows})
        == 36 * len(PILOT_CONDITIONS) * len(METHODS),
    }
    require(result["passed"] and result["no_missing_or_duplicate_rows"], "resume_idempotence", result=result)
    write_json(PILOT_OUTPUT / "resume_demo.json", result)
    manifest = json.loads((PILOT_OUTPUT / "manifest.json").read_text(encoding="utf-8"))
    manifest["gate_results"]["resume_demo"] = result
    manifest["output_sha256"]["resume_demo.json"] = sha256_of(PILOT_OUTPUT / "resume_demo.json")
    write_json(PILOT_OUTPUT / "manifest.json", manifest)
    return result


def run_all(workers: int, stop_after_cases: int | None) -> dict:
    selection = replay_selection_evidence()
    sensitivity = build_sensitivity_pool()
    emit_chains()
    pilot = run_pilot(workers=workers, stop_after_cases=stop_after_cases)
    return {
        "selection_status": selection["status"],
        "sensitivity_status": sensitivity["status"],
        "pilot_status": pilot["status"],
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "stage",
        choices=("preconditions", "selection", "sensitivity", "chains", "pilot", "resume-check", "all"),
    )
    parser.add_argument("--workers", type=int, default=24)
    parser.add_argument("--stop-after-cases", type=int)
    args = parser.parse_args()
    if args.stage == "preconditions":
        _, pool, result = preconditions()
        print(json.dumps({**result, "canonical_pool": pool}, indent=2, default=str))
    elif args.stage == "selection":
        print(json.dumps(replay_selection_evidence()["gate_results"], indent=2))
    elif args.stage == "sensitivity":
        print(json.dumps(build_sensitivity_pool()["gate_results"], indent=2))
    elif args.stage == "chains":
        print(json.dumps(emit_chains()["gate"], indent=2))
    elif args.stage == "pilot":
        result = run_pilot(workers=args.workers, stop_after_cases=args.stop_after_cases)
        print(json.dumps({"status": result["status"], "progress": result.get("progress")}, indent=2))
    elif args.stage == "resume-check":
        print(json.dumps(resume_check(args.workers), indent=2))
    else:
        print(json.dumps(run_all(args.workers, args.stop_after_cases), indent=2))


if __name__ == "__main__":
    main()
