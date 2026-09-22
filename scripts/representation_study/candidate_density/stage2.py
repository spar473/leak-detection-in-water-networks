"""Candidate-density Stage 2 Part A: the full P = 178 inference run.

Stage 1 built the 178-column tensor, proved the gates, and ran the pilot. This
module runs the declared grid once, at P = 178, and stores a record for every
candidate of every trial. Every smaller pool is derived from these records in
Part B; nothing here slices, averages, or reports a metric.

Everything numerical is imported from Stage 1. This module is orchestration:
task partitioning, durable checkpointing, resume, BLAS verification inside the
workers, and the manifest. The single authorised behaviour change is that a
winning fit which fails its strict hydraulic re-solve is recorded as a failed
trial instead of aborting the run (agent brief, 2026-09-22, section A2).
"""
from __future__ import annotations

import argparse
import csv
import importlib
import json
import multiprocessing
import os
import platform
import sys
import time
import traceback
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
from network_design.localisation_validation import sha256_of
from threadpoolctl import threadpool_limits

from representation_study.arms import Case, cases, consumer_total, study_context
from representation_study.candidate_density.chains import build_chains, chain_gate
from representation_study.candidate_density.config import CD_CONFIG, canonical_pool
from representation_study.candidate_density.gates import (
    addendum_02_gate,
    addendum_gate,
    environment_gate,
    pool_gate,
    predeclaration_gate,
    trial_count_gate,
    truth_gate,
)
from representation_study.candidate_density.stage1 import (
    ADDENDUM_01,
    ADDENDUM_02,
    ANCHOR_CSV,
    BASE_COMMIT,
    BLAS_ENV,
    CHAINS_PATH,
    OUTPUT_ROOT,
    PILOT_CONDITIONS,
    POOL_A,
    PREDECLARATION,
    SELECTION_OUTPUT,
    SENSITIVITY_OUTPUT,
    JsonlWriter,
    apply_winner_gate,
    candidate_records_for_trial,
    code_provenance,
    direct_inputs,
    file_hashes,
    flatten_candidate_records,
    git,
    make_trial_result,
    package_versions,
    pilot_trial_key,
    read_csv,
    select_payload,
    utc_now,
    write_json,
)
from representation_study.config import CONFIG, ROOT
from representation_study.estimators import METHODS
from representation_study.gates import GateFailure, require
from representation_study.noise import NoiseBank, array_hash
from representation_study.probes import exact_probe
from representation_study.results import COLUMNS

#: The commit that contains the pre-declaration and both addenda.
STAGE2_COMMIT = "02aab4c4f9f35db3434530b3897cc3b7a3f7f16c"
STAGE2_OUTPUT = OUTPUT_ROOT / "04_inference_pool178"
STAGE2_EXPERIMENT = "candidate_density_p178_full"
PILOT_DIR = OUTPUT_ROOT / "03_pilot"
POOL_SIZE = 178
EXPECTED_TRIALS = 1728
EXPECTED_ROWS = 3456
POOL_A_SHA256 = "28bd19c11bbfe0dd60d7818a66a5356243374ef64a524cb9430165ef0a6aaf4b"
BLAS_PROBE_TIMEOUT_SECONDS = 300.0

#: The two pre-existing frozen-source failures recorded in preflight item A1.4.
FROZEN_SOURCE_TESTS = (
    "tests/test_phase2_numerical_stability.py::test_frozen_phase2_sources_match_preregistration",
    "tests/test_phase3_cross_seed_validation.py::test_phase3_sources_and_protocol_are_frozen",
)
FROZEN_SOURCE_MODULES = (
    ("phase2", "run_phase2_numerical_stability"),
    ("phase3", "run_phase3_cross_seed_validation"),
)
FROZEN_SOURCE_FILES = (
    "forward-model-refined/core/solver.py",
    "forward-model-refined/core/sensitivity.py",
)
CORE_PATH = "forward-model-refined/core"

#: Stage 1's schema plus the four columns the authorised change needs. Stage 1's
#: own column tuple is imported, never restated, so the two cannot drift apart.
STAGE2_EXTRA_COLUMNS = (
    "disposition",
    "gate_failed_winner_id",
    "gate_failed_verified_residual",
    "gate_failed_relative_residual",
)
STAGE2_COLUMNS = COLUMNS + STAGE2_EXTRA_COLUMNS

_CONTEXT = None
_NOISE = None
_MATRIX = None
_POOL = None
_ANCHOR = None
_BARRIER = None


# --------------------------------------------------------------------------
# the declared grid
# --------------------------------------------------------------------------
def full_conditions() -> list[tuple[float, int]]:
    """The declared 16 noise conditions: clean plus 5 levels x 3 replicates."""
    return [(0.0, -1)] + [
        (sigma, replicate)
        for sigma in CONFIG.noise_mm
        if sigma > 0
        for replicate in range(CONFIG.replicates)
    ]


def full_tasks(context) -> list[tuple[Case, float, int]]:
    """One task per (case, condition). Both estimators score the same task.

    Stage 1's pilot used one task per case. A finer task is the same
    computation: truth, noise and probes are all rebuilt per condition inside
    the pilot's own loop, so the partition changes neither the numbers nor the
    seeds. It buys per-condition checkpoint durability and better load balance
    across 24 workers on a 3 to 5 hour run. The smoke test proves equivalence
    against the retained pilot rows before the full run is launched.
    """
    return [
        (case, sigma, replicate)
        for case in cases(context)
        for sigma, replicate in full_conditions()
    ]


def expected_keys(tasks: list[tuple[Case, float, int]]) -> set[tuple]:
    return {
        tuple(pilot_trial_key(case, sigma, replicate, method))
        for case, sigma, replicate in tasks
        for method in METHODS
    }


# --------------------------------------------------------------------------
# preflight (A1)
# --------------------------------------------------------------------------
def _frozen_source_module(name: str):
    """Import a Phase 2/3 runner under whichever spelling is importable."""
    for candidate in (f"scripts.{name}", name):
        try:
            return importlib.import_module(candidate)
        except ImportError:
            continue
    raise ImportError(f"cannot import {name} under either spelling")


def frozen_source_evidence() -> dict:
    """Record the two pre-existing frozen-source failures and why they stand."""
    findings = {}
    for label, module_name in FROZEN_SOURCE_MODULES:
        module = _frozen_source_module(module_name)
        try:
            module.verify_frozen_sources()
            findings[label] = {"failing": False, "detail": None}
        except RuntimeError as error:
            findings[label] = {"failing": True, "detail": str(error).splitlines()}
    core_diff = git("diff", "--stat", BASE_COMMIT, "HEAD", "--", CORE_PATH)
    return {
        "checked_at": utc_now(),
        "tests": list(FROZEN_SOURCE_TESTS),
        "files_referenced": list(FROZEN_SOURCE_FILES),
        "current_sha256": {name: sha256_of(ROOT / name) for name in FROZEN_SOURCE_FILES},
        "findings": findings,
        "core_unchanged_since_base_commit": {
            "base_commit": BASE_COMMIT,
            "head": git("rev-parse", "HEAD"),
            "git_diff_stat": core_diff,
            "unchanged": core_diff == "",
        },
        "last_commit_touching_core_files": git(
            "log", "-1", "--format=%H %s", "--", *FROZEN_SOURCE_FILES
        ),
        "pilot_g1_reproduced_anchor": _pilot_g1_summary(),
        "conclusion": (
            "The two frozen-source tests fail against the historical Phase 2 and "
            "Phase 3 freeze hashes. The drift is pre-existing: core/ is unchanged "
            "from the study base commit afbf25c5, the last commit touching "
            "core/solver.py or core/sensitivity.py predates it, and the Stage 1 "
            "pilot reproduced E2_matched_20260912 with 0 hard mismatches under "
            "these same sources. The failures therefore do not affect this study."
        ),
    }


def _pilot_g1_summary() -> dict:
    path = PILOT_DIR / "g1_summary.json"
    if not path.exists():
        return {"available": False}
    summary = json.loads(path.read_text(encoding="utf-8"))
    return {
        "available": True,
        "passed": summary.get("passed"),
        "hard_untied_mismatches": summary.get("hard_untied_mismatches"),
        "comparisons": summary.get("comparisons"),
    }


def protocol_commit_gate() -> dict:
    """The three protocol documents are tracked, at this HEAD, and unmodified."""
    documents = {
        "predeclaration": PREDECLARATION,
        "addendum_01": ADDENDUM_01,
        "addendum_02": ADDENDUM_02,
    }
    state = {}
    for label, path in documents.items():
        relative = path.relative_to(ROOT).as_posix()
        require(git("ls-files", relative) != "", "protocol_document_tracked", document=relative)
        require(
            git("status", "--porcelain", "--", relative) == "",
            "protocol_document_modified",
            document=relative,
        )
        state[label] = {"path": relative, "tracked": True, "clean": True}
    return state


def chains_gate(context) -> dict:
    """Chains rebuild identically from the declared seed and match Stage 1."""
    require(CHAINS_PATH.exists(), "chains_present", path=str(CHAINS_PATH))
    rebuilt, _ = build_chains(context)
    gate = chain_gate(rebuilt, canonical_order=canonical_pool(context))
    stored = json.loads(CHAINS_PATH.read_text(encoding="utf-8"))
    stored_pools = {
        int(entry["chain_index"]): {
            int(size): tuple(members) for size, members in entry["ordered_pools"].items()
        }
        for entry in stored["chains"]
    }
    require(
        set(stored_pools) == set(rebuilt),
        "chains_inventory",
        stored=len(stored_pools),
        rebuilt=len(rebuilt),
    )
    for index, pools in rebuilt.items():
        for size, members in pools.items():
            require(
                stored_pools[index][size] == tuple(members),
                "chains_identical",
                chain=index,
                P=size,
            )
    return {**gate, "matches_stage1_chains_json": True, "seed": CD_CONFIG.chain_seed}


def stage2_preconditions() -> tuple[object, tuple[str, ...], dict]:
    """A1 items 1-3 and 5. Any failure stops before anything is written."""
    head = git("rev-parse", "HEAD")
    require(head == STAGE2_COMMIT, "stage2_head_commit", expected=STAGE2_COMMIT, actual=head)

    declaration_hash = predeclaration_gate()
    addendum_hash = addendum_gate()
    addendum_02_hash = addendum_02_gate()
    documents = protocol_commit_gate()
    environment = environment_gate()

    core_diff = git("diff", "--stat", BASE_COMMIT, "HEAD", "--", CORE_PATH)
    require(core_diff == "", "core_unchanged_since_base", base=BASE_COMMIT, diff=core_diff)

    require(POOL_A.exists(), "tensor_present", path=str(POOL_A))
    tensor_hash = sha256_of(POOL_A)
    require(
        tensor_hash == POOL_A_SHA256,
        "tensor_sha256",
        expected=POOL_A_SHA256,
        actual=tensor_hash,
    )

    context = study_context()
    truth = truth_gate(context)
    pool = canonical_pool(context)
    pool_result = pool_gate(context, pool, POOL_SIZE)
    conditions = full_conditions()
    count = trial_count_gate(cases(context), conditions, METHODS)
    require(
        count["rows"] == EXPECTED_ROWS,
        "stage2_row_count",
        expected=EXPECTED_ROWS,
        actual=count["rows"],
    )

    return context, pool, {
        "head": head,
        "declaration_hash": declaration_hash,
        "addendum_01_hash": addendum_hash,
        "addendum_02_hash": addendum_02_hash,
        "protocol_documents": documents,
        "environment": environment,
        "core_unchanged_since_base": True,
        "tensor_sha256": tensor_hash,
        "truth": truth,
        "pool": pool_result,
        "trial_count": count,
        "chains": chains_gate(context),
        "conditions": len(conditions),
    }


# --------------------------------------------------------------------------
# BLAS verification, inside the workers
# --------------------------------------------------------------------------
def blas_observation() -> dict:
    """What this process actually has, not what the launch command asked for."""
    environment = {name: os.environ.get(name) for name in BLAS_ENV}
    observation = {
        "pid": os.getpid(),
        "environment": environment,
        "pools": None,
        "max_threads": None,
        "mechanism": None,
        "error": None,
    }
    try:
        from threadpoolctl import threadpool_info

        pools = [
            {
                "user_api": entry.get("user_api"),
                "internal_api": entry.get("internal_api"),
                "prefix": entry.get("prefix"),
                "num_threads": int(entry["num_threads"]),
            }
            for entry in threadpool_info()
        ]
        observation["pools"] = pools
        observation["mechanism"] = "threadpoolctl"
        observation["max_threads"] = max((p["num_threads"] for p in pools), default=None)
    except Exception as error:
        # Declared fallback: threadpoolctl absent or unable to introspect.
        observation["error"] = f"{type(error).__name__}: {error}"
        observation["mechanism"] = "numpy.show_config+environment"
        observation["numpy_config"] = str(np.show_config(mode="dicts"))
        values = [int(v) for v in environment.values() if v is not None and v.isdigit()]
        observation["max_threads"] = max(values) if len(values) == len(BLAS_ENV) else None
    return observation


def worker_blas_report(_index: int) -> dict:
    """One report per worker process. The barrier makes that exactly true."""
    if _BARRIER is not None:
        _BARRIER.wait(timeout=BLAS_PROBE_TIMEOUT_SECONDS)
    return blas_observation()


def gate_blas_observations(observations: list[dict], workers: int) -> dict:
    distinct = sorted({entry["pid"] for entry in observations})
    require(
        len(distinct) == workers,
        "blas_distinct_workers",
        expected=workers,
        actual=len(distinct),
        pids=distinct,
    )
    for entry in observations:
        require(
            entry["max_threads"] is not None,
            "blas_unobservable",
            pid=entry["pid"],
            error=entry["error"],
        )
        require(
            entry["max_threads"] <= 1,
            "blas_threads_per_worker",
            pid=entry["pid"],
            observed=entry["max_threads"],
            pools=entry["pools"],
        )
    return {
        "requested": "pinned_1",
        "mechanism": "env_vars",
        "verified_in": "worker processes, before any trial ran",
        "workers_reporting": len(distinct),
        "observed_per_worker": observations,
    }


# --------------------------------------------------------------------------
# workers
# --------------------------------------------------------------------------
def initialize_worker(matrix_path: str, barrier) -> None:
    global _CONTEXT, _NOISE, _MATRIX, _POOL, _ANCHOR, _BARRIER
    _CONTEXT = study_context()
    _NOISE = NoiseBank()
    _MATRIX = np.load(matrix_path, mmap_mode="r", allow_pickle=False)
    _POOL = canonical_pool(_CONTEXT)
    _ANCHOR = {
        (row["case_id"], float(row["sigma_mm"]), int(row["replicate"]), row["estimator"]): row
        for row in read_csv(ANCHOR_CSV)
    }
    _BARRIER = barrier


def evaluate_task(task: tuple[Case, float, int]) -> list[dict]:
    """One (case, condition) at P = 178, scored by both estimators.

    The body is Stage 1's pilot body with the P = 20 direct search removed and
    the authorised ``record`` disposition applied to the winner gate.
    """
    case, sigma, replicate = task
    context = _CONTEXT
    pool = _POOL
    matrix = np.asarray(_MATRIX[CONFIG.states.index(case.state)], dtype=float)
    candidates = [context.arm_indices[CD_CONFIG.arm][node_id] for node_id in pool]
    sensors = [context.arm_indices[CD_CONFIG.arm][node_id] for node_id in CONFIG.sensor_ids]
    truth_candidates = [
        context.arm_indices[CD_CONFIG.arm][node_id] for node_id in CONFIG.candidate_ids
    ]
    demands = context.demands[CD_CONFIG.arm]["controlled"][case.state_position]
    bundles = []
    with threadpool_limits(limits=1):
        profile = "verification" if sigma == 0 else "operational"
        truth = exact_probe(
            context.arms[CD_CONFIG.arm], demands, sensors, profile=profile, role="truth"
        )
        magnitude = case.fraction * consumer_total(truth.demands)
        difference, _ = truth.full_heads(truth_candidates[case.location_index], magnitude)
        clean = difference[truth.sensor_nodes]
        vector = _NOISE.vector(case, sigma, replicate)
        observation = np.asarray(clean) + vector
        continuity_scale = consumer_total(truth.demands)
        for method in METHODS:
            search = exact_probe(
                context.arms[CD_CONFIG.arm], demands, sensors, profile=profile, role="search"
            )
            verifier = exact_probe(
                context.arms[CD_CONFIG.arm], demands, sensors, profile=profile, role="truth"
            )
            records, meta = candidate_records_for_trial(
                method=method,
                case=case,
                sigma=sigma,
                replicate=replicate,
                observation=observation,
                matrix=matrix,
                pool_ids=pool,
                candidate_indices=candidates,
                search=search,
                verifier=verifier,
                continuity_scale=continuity_scale,
            )
            payload = {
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
                "candidate_pool_size": len(pool),
                "candidate_records": records,
                **meta,
            }
            selection = select_payload(payload, pool)
            disposition = apply_winner_gate(
                selection,
                "winning_fit_hydraulics",
                on_winner_gate_failure="record",
                case_id=case.case_id,
                sigma=sigma,
                replicate=replicate,
                estimator=method,
                winner=selection.winner_node_id,
                relative=selection.gate_relative_residual,
            )
            result = make_trial_result(
                context=context,
                case=case,
                sigma=sigma,
                replicate=replicate,
                method=method,
                selection=selection,
                payload=payload,
                magnitude=magnitude,
                observation=observation,
                clean=clean,
                anchor=_ANCHOR.get((case.case_id, sigma, replicate, method)),
            )
            bundles.append(
                {
                    "payload": payload,
                    "row": stage2_row(result, selection, payload, disposition),
                    "disposition": disposition,
                }
            )
    return bundles


def stage2_row(result, selection, payload: dict, disposition: str) -> dict:
    """Stage 1's trial row, relabelled for Stage 2, plus the disposition fields.

    A recorded gate failure has no accepted prediction, so
    ``predicted_parent_node_id`` is emptied and the rejected winner is kept in
    ``gate_failed_winner_id``. The two distance columns are emptied with it: a
    distance measured to a winner the gate rejected is not a prediction error,
    and leaving it would put it silently into the Part B distance medians. The
    trial still occupies its row in every denominator, and counts as incorrect.
    """
    row = result.as_dict()
    row["experiment"] = STAGE2_EXPERIMENT
    row["disposition"] = disposition
    row["gate_failed_winner_id"] = ""
    row["gate_failed_verified_residual"] = ""
    row["gate_failed_relative_residual"] = ""
    if disposition != "ok":
        winner = next(
            record
            for record in payload["candidate_records"]
            if record["node_id"] == selection.winner_node_id
        )
        row["gate_failed_winner_id"] = selection.winner_node_id
        row["gate_failed_verified_residual"] = winner["verified_residual"]
        row["gate_failed_relative_residual"] = selection.gate_relative_residual
        row["predicted_parent_node_id"] = ""
        row["exact_location_correct"] = False
        row["within_1_hop_correct"] = False
        row["top3_correct"] = False
        row["graph_distance_hops"] = ""
        row["graph_distance_m"] = ""
    return row


# --------------------------------------------------------------------------
# durable trial rows
# --------------------------------------------------------------------------
def stage2_trial_key(row: dict) -> tuple:
    return (row["case_id"], float(row["sigma_mm"]), int(row["replicate"]), row["estimator"])


def open_exclusive(lock: Path):
    """Exclusive writer lock, with a usable message when one is left behind."""
    try:
        return lock.open("x")
    except FileExistsError as error:
        raise RuntimeError(
            f"{lock} already exists. Either a run is live, or a previous run was "
            "killed without releasing it. Check run.pid against the running "
            "processes; if nothing is running, delete the lock file and resume. "
            "The lock is never removed automatically: two runs appending to one "
            "results file would corrupt it."
        ) from error


def read_case_results(path: Path) -> list[dict]:
    """Read Stage 2 trial rows, asserting the extended schema."""
    if not path.exists():
        return []
    with path.open(newline="", encoding="utf-8") as handle:
        reader = csv.DictReader(handle)
        require(
            tuple(reader.fieldnames or ()) == STAGE2_COLUMNS,
            "case_results_schema",
            path=str(path),
            actual=list(reader.fieldnames or ()),
        )
        rows = list(reader)
    require(
        all(None not in row and all(v is not None for v in row.values()) for row in rows),
        "case_results_truncated",
        path=str(path),
    )
    return rows


class Stage2ResultWriter:
    """Stage 1's durable writer contract on the extended Stage 2 schema.

    ``representation_study.results.ResultWriter`` pins its fieldnames to Stage
    1's exact column tuple and rejects any row carrying another key, so the
    disposition columns cannot go through it. The schema here is Stage 1's,
    imported, plus the four new columns.
    """

    def __init__(self, path: Path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.lock = self.path.with_suffix(".lock")
        self.lock_handle = open_exclusive(self.lock)
        try:
            self.rows = read_case_results(self.path)
            self.keys = {stage2_trial_key(row) for row in self.rows}
            require(
                len(self.keys) == len(self.rows),
                "case_results_duplicate_startup",
                rows=len(self.rows),
                unique=len(self.keys),
            )
            self.handle = self.path.open("a", newline="", encoding="utf-8")
            self.writer = csv.DictWriter(
                self.handle, fieldnames=STAGE2_COLUMNS, lineterminator="\n"
            )
            if self.path.stat().st_size == 0:
                self.writer.writeheader()
                self.handle.flush()
                os.fsync(self.handle.fileno())
        except BaseException:
            self.lock_handle.close()
            self.lock.unlink(missing_ok=True)
            raise

    def append(self, row: dict) -> None:
        key = stage2_trial_key(row)
        require(key not in self.keys, "case_results_duplicate", key=key)
        require(
            set(row) == set(STAGE2_COLUMNS),
            "case_results_schema",
            key=key,
            missing=sorted(set(STAGE2_COLUMNS) - set(row)),
            unexpected=sorted(set(row) - set(STAGE2_COLUMNS)),
        )
        self.writer.writerow(row)
        self.handle.flush()
        os.fsync(self.handle.fileno())
        self.keys.add(key)
        self.rows.append(row)

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.handle.close()
        self.lock_handle.close()
        self.lock.unlink(missing_ok=True)


def reconcile_orphans(jsonl_path: Path, completed: set[tuple], out_dir: Path) -> dict:
    """Drop candidate records whose trial never committed a case_results row.

    The commit marker for a trial is its ``case_results`` row, written last.
    Anything in the JSONL without one is an interrupted trial, and the final
    line may itself be half written. Both are dropped here, before the writers
    open, and both are recorded.
    """
    event = {
        "at": utc_now(),
        "dropped_keys": [],
        "dropped_truncated_line": False,
        "kept_rows": 0,
    }
    history_path = out_dir / "orphans_dropped.json"
    history = (
        json.loads(history_path.read_text(encoding="utf-8"))
        if history_path.exists()
        else {"events": []}
    )
    if not jsonl_path.exists():
        history["events"].append(event)
        write_json(history_path, history)
        return event

    kept: list[str] = []
    seen: set[tuple] = set()
    with jsonl_path.open(encoding="utf-8") as handle:
        lines = handle.readlines()
    for index, line in enumerate(lines):
        if not line.endswith("\n"):
            require(index == len(lines) - 1, "jsonl_truncated_midfile", line=index + 1)
            event["dropped_truncated_line"] = True
            continue
        row = json.loads(line)
        key = tuple(row["trial_key"])
        require(key not in seen, "candidate_records_duplicate_startup", key=key)
        seen.add(key)
        if key in completed:
            kept.append(line)
        else:
            event["dropped_keys"].append(list(key))
    event["kept_rows"] = len(kept)
    if event["dropped_keys"] or event["dropped_truncated_line"]:
        temporary = jsonl_path.with_suffix(jsonl_path.suffix + ".reconciled")
        with temporary.open("w", encoding="utf-8", newline="\n") as handle:
            handle.writelines(kept)
            handle.flush()
            os.fsync(handle.fileno())
        temporary.replace(jsonl_path)
    history["events"].append(event)
    write_json(history_path, history)
    return event


# --------------------------------------------------------------------------
# manifest
# --------------------------------------------------------------------------
def manifest_inputs() -> list[Path]:
    return direct_inputs(include_pool=True) + [
        SENSITIVITY_OUTPUT / "manifest.json",
        SELECTION_OUTPUT / "manifest.json",
        PILOT_DIR / "manifest.json",
    ]


def manifest_base(
    prerequisites: dict, workers: int, out_dir: Path, command: str, expected_rows: int
) -> dict:
    return {
        "schema_version": 1,
        "purpose": "Candidate-density Stage 2 Part A: full P = 178 inference run",
        "status": "running",
        "experiment": STAGE2_EXPERIMENT,
        "created_at": utc_now(),
        "predeclaration_commit": STAGE2_COMMIT,
        "predeclaration_sha256": CD_CONFIG.predeclaration_sha256,
        "addendum_01_commit": STAGE2_COMMIT,
        "addendum_01_sha256": CD_CONFIG.addendum_01_sha256,
        "addendum_02_commit": STAGE2_COMMIT,
        "addendum_02_sha256": CD_CONFIG.addendum_02_sha256,
        "protocol_documents_committed_at_run": {
            "predeclaration": True,
            "addendum_01": True,
            "addendum_02": True,
        },
        "predeclaration_commit_gate": {
            "passed": True,
            "waived_by_user": False,
            "note": (
                "The Stage 1 waiver is discharged: all three protocol documents "
                f"are committed in {STAGE2_COMMIT}, which is this run's HEAD."
            ),
            "base_commit": BASE_COMMIT,
        },
        "governing_addendum": "CANDIDATE_DENSITY_ADDENDUM_02.md",
        "authorised_orchestration_change": {
            "source": "agent brief, 2026-09-22, section A2",
            "change": (
                "A winning fit that fails its strict hydraulic re-solve is "
                "recorded as disposition='winning_fit_gate_failed' instead of "
                "aborting the run. The check and its tolerance are unchanged."
            ),
            "mode": "record",
            "stage1_default": "raise",
            "counting": (
                "Stays in every denominator; counts as incorrect for point "
                "metrics and as not covered at any k for set metrics."
            ),
            "emptied_columns_on_failure": [
                "predicted_parent_node_id",
                "graph_distance_hops",
                "graph_distance_m",
            ],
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
        "python_executable": str(Path(sys.executable).resolve()),
        "blas_policy": {
            "requested": "pinned_1",
            "mechanism": "env_vars",
            "observed_per_worker": None,
        },
        "blas_environment_at_launch": {name: os.environ.get(name) for name in BLAS_ENV},
        "input_sha256": file_hashes(manifest_inputs()),
        "pool_size": POOL_SIZE,
        "expected_trial_rows": expected_rows,
        "expected_candidate_rows": expected_rows * POOL_SIZE,
        "worker_count": workers,
        "launch_command": command,
        "output_directory": (
            out_dir.relative_to(ROOT).as_posix()
            if out_dir.is_relative_to(ROOT)
            else str(out_dir)
        ),
        "commit_size_note": (
            "candidate_records.jsonl is roughly 250 MB, over GitHub's 100 MB "
            "limit. Only the consolidated candidate_records.csv.gz is suitable "
            "for git."
        ),
        "run_segments": [],
        "gate_results": {"preconditions": prerequisites},
    }


def load_or_create_manifest(
    path: Path, prerequisites: dict, workers: int, out_dir: Path, command: str,
    expected_rows: int,
) -> dict:
    current = manifest_base(prerequisites, workers, out_dir, command, expected_rows)
    if not path.exists():
        return current
    previous = json.loads(path.read_text(encoding="utf-8"))
    for field in ("predeclaration_sha256", "addendum_01_sha256", "addendum_02_sha256"):
        require(previous[field] == current[field], f"resume_{field}")
    require(previous["input_sha256"] == current["input_sha256"], "resume_inputs")
    require(
        previous["code_provenance"]["source_sha256"]
        == current["code_provenance"]["source_sha256"],
        "resume_source",
    )
    require(previous["package_versions"] == current["package_versions"], "resume_packages")
    require(previous["expected_trial_rows"] == current["expected_trial_rows"], "resume_scope")
    previous["status"] = "running"
    previous["worker_count"] = workers
    previous["launch_command"] = command
    previous["blas_environment_at_launch"] = current["blas_environment_at_launch"]
    previous["gate_results"]["preconditions"] = prerequisites
    return previous


# --------------------------------------------------------------------------
# the run
# --------------------------------------------------------------------------
def run_inference(
    *, out_dir: Path, workers: int, tasks: list, finalize: bool, command: str
) -> dict:
    started = time.perf_counter()
    out_dir.mkdir(parents=True, exist_ok=True)
    _, pool, prerequisites = stage2_preconditions()
    require(len(pool) == POOL_SIZE, "pool_size_at_run", actual=len(pool))
    expected = expected_keys(tasks)

    write_json(out_dir / "frozen_source_note.json", frozen_source_evidence())

    manifest_path = out_dir / "manifest.json"
    manifest = load_or_create_manifest(
        manifest_path, prerequisites, workers, out_dir, command, len(expected)
    )
    segment = {
        "started_at": utc_now(),
        "ended_at": None,
        "wall_clock_seconds": None,
        "status": "running",
        "workers": workers,
        "pid": os.getpid(),
        "dirty_tree": git("status", "--porcelain", "--untracked-files=normal").splitlines(),
    }
    manifest["run_segments"].append(segment)
    write_json(manifest_path, manifest)
    (out_dir / "run.pid").write_text(f"{os.getpid()}\n", encoding="utf-8")

    jsonl_path = out_dir / "candidate_records.jsonl"
    results_path = out_dir / "case_results.csv"
    progress_path = out_dir / "progress.json"

    committed = {stage2_trial_key(row) for row in read_case_results(results_path)}
    orphans = reconcile_orphans(jsonl_path, committed, out_dir)
    print(
        f"stage2: resume inventory: {len(committed)} committed rows, "
        f"{len(orphans['dropped_keys'])} orphan candidate records dropped",
        flush=True,
    )

    gate_failures = 0
    try:
        with JsonlWriter(jsonl_path) as records, Stage2ResultWriter(results_path) as rows:
            require(
                records.keys <= rows.keys,
                "records_without_result_row",
                extra=sorted(records.keys - rows.keys)[:10],
            )
            done = rows.keys & records.keys
            gate_failures = sum(1 for row in rows.rows if row["disposition"] != "ok")
            pending = [
                task
                for task in tasks
                if any(
                    tuple(pilot_trial_key(task[0], task[1], task[2], method)) not in done
                    for method in METHODS
                )
            ]
            print(
                f"stage2: {len(done)}/{len(expected)} rows already committed; "
                f"{len(pending)} tasks pending; {workers} workers",
                flush=True,
            )
            blas = None
            if pending:
                with multiprocessing.Manager() as manager:
                    barrier = manager.Barrier(workers)
                    with ProcessPoolExecutor(
                        max_workers=workers,
                        initializer=initialize_worker,
                        initargs=(str(POOL_A), barrier),
                    ) as executor:
                        blas = gate_blas_observations(
                            list(executor.map(worker_blas_report, range(workers))), workers
                        )
                        manifest["blas_policy"] = blas
                        write_json(manifest_path, manifest)
                        print(
                            "stage2: BLAS verified inside "
                            f"{blas['workers_reporting']} workers, max 1 thread each",
                            flush=True,
                        )
                        for index, bundles in enumerate(
                            executor.map(evaluate_task, pending, chunksize=1), start=1
                        ):
                            for bundle in bundles:
                                key = tuple(bundle["payload"]["trial_key"])
                                if key in rows.keys:
                                    continue
                                # Candidate records first, the trial row last:
                                # the row is this trial's commit marker.
                                if key not in records.keys:
                                    records.append(bundle["payload"])
                                rows.append(bundle["row"])
                                if bundle["disposition"] != "ok":
                                    gate_failures += 1
                                write_json(
                                    progress_path,
                                    {
                                        "completed_rows": len(rows.keys),
                                        "expected_rows": len(expected),
                                        "winning_fit_gate_failed": gate_failures,
                                        "tasks_done_this_segment": index,
                                        "tasks_pending_this_segment": len(pending),
                                        "updated_at": utc_now(),
                                        "elapsed_seconds": time.perf_counter() - started,
                                    },
                                )
                            print(
                                f"stage2: {index}/{len(pending)} tasks; "
                                f"{len(rows.keys)}/{len(expected)} rows; "
                                f"gate failures {gate_failures}",
                                flush=True,
                            )
            require(len(rows.keys) == len(rows.rows), "case_results_duplicate_final")
            require(len(records.keys) == len(records.rows), "candidate_records_duplicate_final")
            complete = rows.keys == expected and records.keys == expected
            segment["new_tasks"] = len(pending)
            segment["completed_rows"] = len(rows.keys)
            segment["winning_fit_gate_failed"] = gate_failures
            if blas is not None:
                segment["blas_policy"] = blas

        segment["ended_at"] = utc_now()
        segment["wall_clock_seconds"] = time.perf_counter() - started
        write_json(
            progress_path,
            {
                "completed_rows": segment["completed_rows"],
                "expected_rows": len(expected),
                "winning_fit_gate_failed": gate_failures,
                "tasks_done_this_segment": segment["new_tasks"],
                "tasks_pending_this_segment": segment["new_tasks"],
                "updated_at": utc_now(),
                "elapsed_seconds": segment["wall_clock_seconds"],
            },
        )
        if not complete:
            segment["status"] = "interrupted"
            manifest["status"] = "interrupted"
            write_json(manifest_path, manifest)
            return manifest
        segment["status"] = "complete"
        if finalize:
            finalize_run(out_dir, manifest, jsonl_path, results_path, gate_failures, expected)
        manifest["status"] = "complete"
        write_json(manifest_path, manifest)
        return manifest
    except GateFailure as failure:
        segment.update(
            ended_at=utc_now(),
            wall_clock_seconds=time.perf_counter() - started,
            status="gate_failed",
        )
        manifest["status"] = "gate_failed"
        manifest["gate_results"][failure.gate] = failure.payload()
        write_json(manifest_path, manifest)
        traceback.print_exc()
        raise
    except BaseException:
        segment.update(
            ended_at=utc_now(),
            wall_clock_seconds=time.perf_counter() - started,
            status="aborted",
        )
        manifest["status"] = "aborted"
        write_json(manifest_path, manifest)
        traceback.print_exc()
        raise


def finalize_run(
    out_dir: Path, manifest: dict, jsonl_path: Path, results_path: Path,
    gate_failures: int, expected: set,
) -> None:
    """Consolidate, hash, and write the completion sentinel last."""
    consolidated = out_dir / "candidate_records.csv.gz"
    flatten_candidate_records(jsonl_path, consolidated)
    dispositions: dict[str, int] = {}
    for row in read_case_results(results_path):
        dispositions[row["disposition"]] = dispositions.get(row["disposition"], 0) + 1
    payload = {
        "finished_at": utc_now(),
        "experiment": STAGE2_EXPERIMENT,
        "pool_size": POOL_SIZE,
        "trial_rows": len(expected),
        "candidate_rows": len(expected) * POOL_SIZE,
        "winning_fit_gate_failed": gate_failures,
        "disposition_counts": dispositions,
        "consolidated_candidate_records": {
            "path": consolidated.name,
            "sha256": sha256_of(consolidated),
            "bytes": consolidated.stat().st_size,
        },
        "candidate_records_jsonl": {
            "path": jsonl_path.name,
            "sha256": sha256_of(jsonl_path),
            "bytes": jsonl_path.stat().st_size,
            "commit_note": "Over GitHub's 100 MB limit; commit the .csv.gz only.",
        },
        "case_results": {"path": results_path.name, "sha256": sha256_of(results_path)},
    }
    manifest["disposition_counts"] = dispositions
    manifest["winning_fit_gate_failed"] = gate_failures
    manifest["completed_at"] = payload["finished_at"]
    manifest["output_sha256"] = {
        path.name: sha256_of(path)
        for path in sorted(out_dir.iterdir())
        if path.is_file()
        and path.name not in ("manifest.json", "run.log")
        and not path.name.endswith((".lock", ".tmp"))
    }
    write_json(out_dir / "RUN_COMPLETE.json", payload)
    manifest["output_sha256"]["RUN_COMPLETE.json"] = sha256_of(out_dir / "RUN_COMPLETE.json")


# --------------------------------------------------------------------------
# smoke test (A2)
# --------------------------------------------------------------------------
SMOKE_ROW_EXCLUSIONS = ("experiment", "runtime_seconds", *STAGE2_EXTRA_COLUMNS)
SMOKE_PAYLOAD_EXCLUSIONS = ("wall_clock_seconds",)


def smoke_tasks(context, trials: int) -> list:
    """The first pilot (case, condition) tasks, which Stage 1 already recorded."""
    require(trials % len(METHODS) == 0, "smoke_trial_parity", trials=trials)
    pilot_cases = [case for case in cases(context) if case.state == 114]
    tasks = [
        (case, sigma, replicate)
        for case in pilot_cases
        for sigma, replicate in PILOT_CONDITIONS
    ]
    return tasks[: trials // len(METHODS)]


def compare_with_pilot(out_dir: Path) -> dict:
    """Stage 2's rows must equal Stage 1's pilot rows for the same trials."""
    pilot_rows = {
        stage2_trial_key(row): row for row in read_csv(PILOT_DIR / "case_results.csv")
    }
    smoke_rows = read_case_results(out_dir / "case_results.csv")
    row_diffs = []
    for row in smoke_rows:
        key = stage2_trial_key(row)
        require(key in pilot_rows, "smoke_key_absent_from_pilot", key=key)
        reference = pilot_rows[key]
        for column in COLUMNS:
            if column in SMOKE_ROW_EXCLUSIONS:
                continue
            if row[column] != reference[column]:
                row_diffs.append(
                    {
                        "key": list(key),
                        "column": column,
                        "stage2": row[column],
                        "pilot": reference[column],
                    }
                )

    pilot_payloads = {}
    with (PILOT_DIR / "candidate_records.jsonl").open(encoding="utf-8") as handle:
        for line in handle:
            payload = json.loads(line)
            pilot_payloads[tuple(payload["trial_key"])] = payload
    record_diffs = []
    compared_records = 0
    with (out_dir / "candidate_records.jsonl").open(encoding="utf-8") as handle:
        for line in handle:
            payload = json.loads(line)
            key = tuple(payload["trial_key"])
            require(key in pilot_payloads, "smoke_records_absent_from_pilot", key=key)
            reference = pilot_payloads[key]
            left = {k: v for k, v in payload.items() if k not in SMOKE_PAYLOAD_EXCLUSIONS}
            right = {k: v for k, v in reference.items() if k not in SMOKE_PAYLOAD_EXCLUSIONS}
            compared_records += len(payload["candidate_records"])
            if left != right:
                record_diffs.append(
                    {
                        "key": list(key),
                        "differing_fields": sorted(k for k in left if left[k] != right.get(k)),
                    }
                )
    summary = {
        "passed": not row_diffs and not record_diffs,
        "trial_rows_compared": len(smoke_rows),
        "candidate_records_compared": compared_records,
        "row_excluded_columns": list(SMOKE_ROW_EXCLUSIONS),
        "payload_excluded_fields": list(SMOKE_PAYLOAD_EXCLUSIONS),
        "row_differences": row_diffs[:20],
        "record_differences": record_diffs[:20],
        "checked_at": utc_now(),
    }
    write_json(out_dir / "smoke_vs_pilot.json", summary)
    require(
        summary["passed"], "smoke_matches_pilot",
        rows=row_diffs[:5], records=record_diffs[:5],
    )
    return summary


# --------------------------------------------------------------------------
# CLI
# --------------------------------------------------------------------------
def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)

    run_parser = sub.add_parser("run", help="the full P = 178 grid; rerun to resume")
    run_parser.add_argument("--out", type=Path, default=STAGE2_OUTPUT)
    run_parser.add_argument("--workers", type=int, default=24)

    smoke_parser = sub.add_parser("smoke", help="replay pilot trials and compare")
    smoke_parser.add_argument("--out", type=Path, required=True)
    smoke_parser.add_argument("--workers", type=int, default=2)
    smoke_parser.add_argument("--trials", type=int, default=2)

    sub.add_parser("preflight", help="A1 gates only; writes nothing")

    derive_parser = sub.add_parser(
        "derive", help="Part B: integrity, full G1, rung slices, and tables"
    )
    derive_parser.add_argument("--run", type=Path, default=STAGE2_OUTPUT)

    args = parser.parse_args()
    command = " ".join(sys.argv)

    if args.command == "derive":
        # Part B's implementation lives in its own module; this is its entry
        # point, as the brief places the subcommand here.
        from representation_study.candidate_density.derive import run_derivation

        result = run_derivation(args.run)
        print(json.dumps({
            "integrity_trial_rows": result["integrity"]["trial_rows"]["actual"],
            "integrity_candidate_rows": result["integrity"]["candidate_rows"]["actual"],
            "g1_passed": result["g1"]["passed"],
            "long_rows": result["slices"]["long_rows_written"],
            "slice_gate_failures": result["slices"]["slice_winning_fit_gate_failed"],
            "wall_clock_seconds": result["wall_clock_seconds"],
        }, indent=2))
        return

    if args.command == "preflight":
        _, pool, checks = stage2_preconditions()
        print(
            json.dumps(
                {**checks, "pool_size": len(pool), "frozen_source": frozen_source_evidence()},
                indent=2,
                default=str,
            )
        )
        return

    if args.command == "smoke":
        tasks = smoke_tasks(study_context(), args.trials)
        run_inference(
            out_dir=args.out, workers=args.workers, tasks=tasks, finalize=False,
            command=command,
        )
        print(json.dumps(compare_with_pilot(args.out), indent=2))
        return

    tasks = full_tasks(study_context())
    require(
        len(tasks) == EXPECTED_TRIALS,
        "stage2_task_count",
        expected=EXPECTED_TRIALS,
        actual=len(tasks),
    )
    manifest = run_inference(
        out_dir=args.out, workers=args.workers, tasks=tasks, finalize=True, command=command
    )
    print(
        json.dumps(
            {
                "status": manifest["status"],
                "rows": manifest["run_segments"][-1].get("completed_rows"),
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
