"""Candidate-density follow-up: truth diversity and off-network truth.

Implements ``docs/CANDIDATE_DENSITY_FOLLOWUP_PREDECLARATION.md``. Truth is solved
on the 770-node Parent (as in E3) at 36 newly drawn truth nodes in three strata:
retained nodes (R), pruned dead ends (D) and series interiors (S). Inversion is
unchanged from Stage 2: ``exact_reduced`` at the declared P = 178 pool, with
every candidate record stored.

Estimator numerics, the tensor, the pool, the noise bank and the winner rule
are imported from Stage 1/2 unchanged. This module adds the truth strata,
Parent truth at arbitrary nodes, boundary-set scoring, the GF gates and the
declared tables.

Stages: ``design`` -> ``gf1`` -> ``run`` -> ``derive``.
"""
from __future__ import annotations

import argparse
import csv
import json
import multiprocessing
import os
import sys
import time
import traceback
from collections import deque
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass
from pathlib import Path

import networkx as nx
import numpy as np
import pandas as pd
from network_design.localisation_validation import sha256_of
from threadpoolctl import threadpool_limits

from representation_study.arms import Case, arm_layout, cases, consumer_total, study_context
from representation_study.candidate_density.config import CD_CONFIG, canonical_pool
from representation_study.candidate_density.gates import environment_gate
from representation_study.candidate_density.stage1 import (
    BLAS_ENV,
    POOL_A,
    JsonlWriter,
    apply_winner_gate,
    candidate_records_for_trial,
    code_provenance,
    flatten_candidate_records,
    git,
    package_versions,
    read_csv,
    select_payload,
    utc_now,
    write_csv,
    write_json,
)
from representation_study.candidate_density.stage2 import (
    BASE_COMMIT,
    CORE_PATH,
    POOL_A_SHA256,
    STAGE2_OUTPUT,
    blas_observation,
    gate_blas_observations,
)
from representation_study.config import CONFIG, ROOT
from representation_study.estimators import METHODS
from representation_study.gates import GateFailure, require
from representation_study.noise import NoiseBank, array_hash
from representation_study.probes import exact_probe

PREDECLARATION = ROOT / "docs/CANDIDATE_DENSITY_FOLLOWUP_PREDECLARATION.md"
PREDECLARATION_SHA256 = "636ee0b36406f8595f77408a3ff205ea579b035825932237b05100bf53224091"
#: Addendum 2 revises GF1's nonlinear rank test to the truth's tie-block interval.
ADDENDUM_02 = ROOT / "docs/CANDIDATE_DENSITY_FOLLOWUP_ADDENDUM_02.md"
ADDENDUM_02_SHA256 = "e02095d8e0d9a7f0bf483fed6a45b3e8f7780522c497b4515d768c3f8616b60d"
OUTPUT = ROOT / "results/candidate_density/candidate_density_followup_20260923"
DESIGN_DIR = OUTPUT / "01_design"
GF1_DIR = OUTPUT / "02_gf1_anchor"
RUN_DIR = OUTPUT / "03_inference"
TABLES_DIR = OUTPUT / "04_tables"
ELIGIBILITY = ROOT / "data/network_design/titahi_bay_gloaming_hill/exact_reduced/exact_reduction_eligibility.csv"
STAGE2_CASE_RESULTS = STAGE2_OUTPUT / "case_results.csv"
STAGE2_SLICES = CD_CONFIG.results_root / "05_rung_slices/slices_long.csv.gz"

STRATUM_SEED = 20260923
PER_STRATUM = 12
STRATA = (
    ("R", None),
    ("D", "removed_by_prune_dead_end"),
    ("S", "removed_by_contract_series"),
)
MAGNITUDES = (0.05, 0.10, 0.20)
CONDITIONS = ((0.0, -1), (0.05, 0), (0.1, 0), (0.2, 0), (0.5, 0), (1.0, 0))
GF1_CONDITIONS = ((0.0, -1), (0.1, 0))
TOP_K = (1, 3, 5, 10)
BOOTSTRAP_B = 2000
EQUIVALENCE_MARGIN = 0.05
H4_ATOL = CONFIG.equivalence_head_atol
PARENT_NODE_SHARES = {"R": 178 / 769, "D": 230 / 769, "S": 361 / 769}

_CONTEXT = None
_NOISE = None
_MATRIX = None
_POOL = None
_BARRIER = None


# --------------------------------------------------------------------------
# design: strata and boundary sets
# --------------------------------------------------------------------------
def retained_nodes(context) -> set[str]:
    return set(context.arm_indices[CD_CONFIG.arm])


def boundary_set(graph: nx.Graph, node: str, retained: set[str]) -> tuple[str, ...]:
    """Retained nodes reachable from ``node`` through removed nodes only."""
    if node in retained:
        return (node,)
    seen, found, queue = {node}, set(), deque([node])
    while queue:
        current = queue.popleft()
        for neighbour in graph.neighbors(current):
            if neighbour in seen:
                continue
            seen.add(neighbour)
            if neighbour in retained:
                found.add(neighbour)
            else:
                queue.append(neighbour)
    return tuple(sorted(found))


def draw_strata(context) -> list[dict]:
    """§3: 12 nodes per stratum, one generator, strata drawn in order R, D, S."""
    status = {row["parent_node_id"]: row["final_status"] for row in read_csv(ELIGIBILITY)}
    pool = canonical_pool(context)
    truth = set(CD_CONFIG.truth_ids)
    eligible = {
        "R": sorted(node for node in pool if node not in truth),
        "D": sorted(node for node, value in status.items() if value == STRATA[1][1]),
        "S": sorted(node for node, value in status.items() if value == STRATA[2][1]),
    }
    require(len(eligible["R"]) == 169, "stratum_R_eligible", actual=len(eligible["R"]))
    require(len(eligible["D"]) == 230, "stratum_D_eligible", actual=len(eligible["D"]))
    require(len(eligible["S"]) == 361, "stratum_S_eligible", actual=len(eligible["S"]))
    rng = np.random.default_rng(STRATUM_SEED)
    retained = retained_nodes(context)
    sensors = set(CONFIG.sensor_ids)
    graph = context.parent_graph
    rows = []
    for stratum, _ in STRATA:
        members = eligible[stratum]
        drawn = rng.choice(len(members), size=PER_STRATUM, replace=False)
        for member_index, position in enumerate(drawn):
            node = members[int(position)]
            boundary = boundary_set(graph, node, retained)
            floor = min(
                nx.shortest_path_length(graph, node, b, weight="weight") for b in boundary
            )
            rows.append({
                "stratum": stratum,
                "member_index": member_index,
                "parent_node_id": node,
                "slot": member_index % 9,
                "slot_original_truth": CONFIG.candidate_ids[member_index % 9],
                "final_status": status[node],
                "is_sensor": node in sensors,
                "boundary_set": json.dumps(list(boundary), separators=(",", ":")),
                "boundary_size": len(boundary),
                "floor_distance_m": float(floor),
                "eligible_count": len(members),
            })
    return rows


def gf3_sampling(rows: list[dict], context) -> dict:
    nodes = [row["parent_node_id"] for row in rows]
    require(len(set(nodes)) == len(nodes), "gf3_disjoint")
    for stratum, _ in STRATA:
        count = sum(row["stratum"] == stratum for row in rows)
        require(count == PER_STRATUM, "gf3_stratum_size", stratum=stratum, actual=count)
    overlap = set(nodes) & (set(CD_CONFIG.truth_ids) | {CD_CONFIG.source_id})
    require(not overlap, "gf3_no_original_truth_or_source", overlap=sorted(overlap))
    redraw = draw_strata(context)
    require([row["parent_node_id"] for row in redraw] == nodes, "gf3_reproducible")
    retained = retained_nodes(context)
    for row in rows:
        in_retained = row["parent_node_id"] in retained
        require(in_retained == (row["stratum"] == "R"), "gf3_stratum_membership",
                node=row["parent_node_id"], stratum=row["stratum"])
    return {
        "passed": True,
        "seed": STRATUM_SEED,
        "per_stratum": PER_STRATUM,
        "reproducible": True,
        "boundary_size_counts": {
            stratum: {
                str(size): sum(1 for row in rows if row["stratum"] == stratum
                               and row["boundary_size"] == size)
                for size in sorted({row["boundary_size"] for row in rows})
            }
            for stratum, _ in STRATA
        },
    }


def load_strata() -> list[dict]:
    rows = read_csv(DESIGN_DIR / "strata.csv")
    for row in rows:
        row["member_index"] = int(row["member_index"])
        row["slot"] = int(row["slot"])
        row["boundary_size"] = int(row["boundary_size"])
        row["floor_distance_m"] = float(row["floor_distance_m"])
        row["is_sensor"] = row["is_sensor"] == "True"
    return rows


# --------------------------------------------------------------------------
# trials
# --------------------------------------------------------------------------
@dataclass(frozen=True)
class Trial:
    role: str               # "gf1" or "main"
    stratum: str            # "O" (original nine), R, D or S
    node: str
    case: Case
    sigma: float
    replicate: int
    boundary: tuple[str, ...]
    floor_m: float

    @property
    def key(self) -> tuple:
        return (self.role, self.case.case_id, float(self.sigma), int(self.replicate))


def slot_case(context, state: int, node: str, slot: int, fraction: float) -> Case:
    """A case whose noise vectors and tie keys are those of original slot ``slot``."""
    state_ids = [int(value) for value in context.states.state_ids]
    return Case(
        state,
        state_ids.index(state),
        node,
        slot,
        fraction,
        slot * len(CONFIG.retained_magnitudes) + CONFIG.retained_magnitudes.index(fraction),
    )


def gf1_trials(context) -> list[Trial]:
    selected = [case for case in cases(context) if case.fraction in MAGNITUDES]
    return [
        Trial("gf1", "O", case.location, case, sigma, replicate, (case.location,), 0.0)
        for case in selected
        for sigma, replicate in GF1_CONDITIONS
    ]


def main_trials(context, strata: list[dict]) -> list[Trial]:
    trials = []
    for row in strata:
        boundary = tuple(json.loads(row["boundary_set"]))
        for state in CONFIG.states:
            for fraction in MAGNITUDES:
                case = slot_case(context, state, row["parent_node_id"], row["slot"], fraction)
                for sigma, replicate in CONDITIONS:
                    trials.append(Trial("main", row["stratum"], row["parent_node_id"], case,
                                        sigma, replicate, boundary, row["floor_distance_m"]))
    return trials


def initialize_worker(matrix_path: str, barrier) -> None:
    global _CONTEXT, _NOISE, _MATRIX, _POOL, _BARRIER
    _CONTEXT = study_context()
    _NOISE = NoiseBank()
    _MATRIX = np.load(matrix_path, mmap_mode="r", allow_pickle=False)
    _POOL = canonical_pool(_CONTEXT)
    _BARRIER = barrier


def worker_blas_report(_index: int) -> dict:
    """One report per worker: this module's barrier, not Stage 2's."""
    if _BARRIER is not None:
        _BARRIER.wait(timeout=300.0)
    return blas_observation()


def parent_truth(context, trial: Trial, profile: str):
    """Parent-network truth for a leak at any Parent node (E3 arrangement)."""
    sensors, _ = arm_layout(context, "parent")
    demand = context.demands["parent"]["controlled"][trial.case.state_position]
    probe = exact_probe(context.arms["parent"], demand, sensors, profile=profile, role="truth")
    magnitude = trial.case.fraction * consumer_total(demand)
    difference, record = probe.full_heads(context.arm_indices["parent"][trial.node], magnitude)
    return np.asarray(difference[sensors], dtype=float), magnitude, float(record["residual"])


def h4_difference(context, trial: Trial, clean: np.ndarray, magnitude: float) -> float | None:
    """GF4/H4: removed truth with one boundary member versus a leak at that member."""
    if trial.stratum not in ("D", "S") or len(trial.boundary) != 1 or trial.sigma != 0.0:
        return None
    sensors, _ = arm_layout(context, CD_CONFIG.arm)
    demand = context.demands[CD_CONFIG.arm]["controlled"][trial.case.state_position]
    probe = exact_probe(context.arms[CD_CONFIG.arm], demand, sensors, profile="verification", role="truth")
    difference, _ = probe.full_heads(context.arm_indices[CD_CONFIG.arm][trial.boundary[0]], magnitude)
    return float(np.max(np.abs(np.asarray(difference[sensors], dtype=float) - clean)))


def score_row(trial: Trial, method: str, selection, payload: dict, disposition: str,
              magnitude: float, clean: np.ndarray, observation: np.ndarray,
              truth_residual: float, h4: float | None) -> dict:
    graph = _CONTEXT.parent_graph
    failed = disposition != "ok"
    order = selection.order_node_ids
    boundary = set(trial.boundary)
    in_pool = [order.index(b) + 1 for b in trial.boundary if b in order]
    representative_rank = min(in_pool) if in_pool else len(order) + 1
    predicted = selection.winner_node_id
    distance = float(nx.shortest_path_length(graph, trial.node, predicted, weight="weight"))
    hops = float(nx.shortest_path_length(graph, trial.node, predicted))
    records = payload["candidate_records"]
    row = {
        "role": trial.role,
        "stratum": trial.stratum,
        "case_id": trial.case.case_id,
        "state_id": trial.case.state,
        "slot": trial.case.location_index,
        "source_scenario": trial.case.source_scenario,
        "sigma_mm": trial.sigma,
        "replicate": trial.replicate,
        "magnitude_fraction": trial.case.fraction,
        "estimator": method,
        "true_parent_node_id": trial.node,
        "boundary_set": json.dumps(list(trial.boundary), separators=(",", ":")),
        "boundary_size": len(trial.boundary),
        "true_magnitude_m3s": magnitude,
        "truth_solve_residual": truth_residual,
        "disposition": disposition,
        "predicted_parent_node_id": "" if failed else predicted,
        "rejected_winner_id": predicted if failed else "",
        "tie_set_size": len(selection.tie_set_node_ids),
        "true_location_rank": selection.true_location_rank,
        "representative_rank": representative_rank,
        "representative_hit": (not failed) and predicted in boundary,
        "graph_distance_m": "" if failed else distance,
        "graph_distance_hops": "" if failed else hops,
        "floor_distance_m": trial.floor_m,
        "excess_distance_m": "" if failed else distance - trial.floor_m,
        "winner_q_hat": selection.q_hat,
        "relative_magnitude_error": "" if failed else abs(selection.q_hat - magnitude) / magnitude,
        "objective": selection.objective,
        "clean_norm_m": float(np.linalg.norm(clean)),
        "observation_norm_m": float(np.linalg.norm(observation)),
        "noise_sha256": payload["noise_sha256"],
        "n_unacceptable_fits": sum(not record["hydraulically_acceptable"] for record in records),
        "h4_max_abs_difference_m": "" if h4 is None else h4,
        "top10": json.dumps(order[:10], separators=(",", ":")),
    }
    for k in TOP_K:
        row[f"covered_k{k}"] = (not failed) and representative_rank <= k
    return row


def evaluate_trial(trial: Trial) -> list[dict]:
    context, pool = _CONTEXT, _POOL
    matrix = np.asarray(_MATRIX[CONFIG.states.index(trial.case.state)], dtype=float)
    candidates = [context.arm_indices[CD_CONFIG.arm][node] for node in pool]
    sensors = [context.arm_indices[CD_CONFIG.arm][node] for node in CONFIG.sensor_ids]
    demands = context.demands[CD_CONFIG.arm]["controlled"][trial.case.state_position]
    profile = "verification" if trial.sigma == 0 else "operational"
    bundles = []
    with threadpool_limits(limits=1):
        clean, magnitude, truth_residual = parent_truth(context, trial, profile)
        h4 = h4_difference(context, trial, clean, magnitude)
        vector = _NOISE.vector(trial.case, trial.sigma, trial.replicate)
        observation = clean + vector
        continuity_scale = consumer_total(demands)
        for method in METHODS:
            search = exact_probe(context.arms[CD_CONFIG.arm], demands, sensors, profile=profile, role="search")
            verifier = exact_probe(context.arms[CD_CONFIG.arm], demands, sensors, profile=profile, role="truth")
            records, meta = candidate_records_for_trial(
                method=method, case=trial.case, sigma=trial.sigma, replicate=trial.replicate,
                observation=observation, matrix=matrix, pool_ids=pool, candidate_indices=candidates,
                search=search, verifier=verifier, continuity_scale=continuity_scale,
            )
            payload = {
                "trial_key": [*trial.key, method],
                "role": trial.role,
                "stratum": trial.stratum,
                "case_id": trial.case.case_id,
                "state_id": trial.case.state,
                "scenario_index": trial.case.source_scenario,
                "sigma_mm": trial.sigma,
                "replicate": trial.replicate,
                "estimator": method,
                "true_parent_node_id": trial.node,
                "magnitude_fraction": trial.case.fraction,
                "true_magnitude_m3s": magnitude,
                "noise_sha256": array_hash(vector),
                "candidate_pool_size": len(pool),
                "candidate_records": records,
                **meta,
            }
            selection = select_payload(payload, pool)
            disposition = apply_winner_gate(
                selection, "winning_fit_hydraulics", on_winner_gate_failure="record",
                case_id=trial.case.case_id, sigma=trial.sigma, replicate=trial.replicate,
                estimator=method, winner=selection.winner_node_id,
                relative=selection.gate_relative_residual,
            )
            row = score_row(trial, method, selection, payload, disposition, magnitude,
                            clean, observation, truth_residual, h4)
            bundles.append({"payload": payload, "row": row})
    return bundles


# --------------------------------------------------------------------------
# preconditions, gates and manifest
# --------------------------------------------------------------------------
def preconditions() -> dict:
    require(PREDECLARATION.exists(), "followup_predeclaration_missing")
    declaration = sha256_of(PREDECLARATION)
    require(declaration == PREDECLARATION_SHA256, "followup_predeclaration",
            expected=PREDECLARATION_SHA256, actual=declaration)
    environment = environment_gate()
    core_diff = git("diff", "--stat", BASE_COMMIT, "HEAD", "--", CORE_PATH)
    core_dirty = git("status", "--porcelain", "--", CORE_PATH)
    require(core_diff == "" and core_dirty == "", "core_unchanged_since_base",
            base=BASE_COMMIT, diff=core_diff, dirty=core_dirty)
    tensor = sha256_of(POOL_A)
    require(tensor == POOL_A_SHA256, "tensor_sha256", expected=POOL_A_SHA256, actual=tensor)
    tracked = git("ls-files", PREDECLARATION.relative_to(ROOT).as_posix()) != ""
    clean = git("status", "--porcelain", "--", PREDECLARATION.relative_to(ROOT).as_posix()) == ""
    return {
        "GF0": {
            "passed": True,
            "predeclaration_sha256": declaration,
            "predeclaration_committed_at_run": tracked and clean,
            "commit_gate_note": (
                "Follows the 2026-09-22 precedent: the user decides when protocol "
                "documents are committed; the hash and dirty tree are recorded here."
            ),
            "environment": environment,
            "core_unchanged_since": BASE_COMMIT,
            "tensor_sha256": tensor,
        }
    }


def manifest_base(purpose: str, gates: dict, extra: dict | None = None) -> dict:
    inputs = [PREDECLARATION, POOL_A, ELIGIBILITY, STAGE2_CASE_RESULTS]
    payload = {
        "schema_version": 1,
        "purpose": purpose,
        "status": "running",
        "created_at": utc_now(),
        "predeclaration": PREDECLARATION.relative_to(ROOT).as_posix(),
        "predeclaration_sha256": PREDECLARATION_SHA256,
        "code_commit": git("rev-parse", "HEAD"),
        "code_provenance": code_provenance(),
        "package_versions": package_versions(),
        "python_executable": str(Path(sys.executable).resolve()),
        "blas_environment_at_launch": {name: os.environ.get(name) for name in BLAS_ENV},
        "seeds": {"strata": STRATUM_SEED, "study": CONFIG.study_seed,
                  "linear_ties": CONFIG.linear_tie_seed, "packed": CONFIG.packed_seed},
        "input_sha256": {path.relative_to(ROOT).as_posix(): sha256_of(path) for path in inputs},
        "runtime_citable": False,
        "gate_results": gates,
    }
    if extra:
        payload.update(extra)
    return payload


class RowWriter:
    def __init__(self, path: Path):
        self.path = path
        self.rows = read_csv(path) if path.exists() else []
        self.keys = {row_key(row) for row in self.rows}
        self.handle = path.open("a", newline="", encoding="utf-8")
        self.writer = None
        if self.rows:
            self.writer = csv.DictWriter(self.handle, fieldnames=list(self.rows[0]), lineterminator="\n")

    def append(self, row: dict) -> None:
        if self.writer is None:
            self.writer = csv.DictWriter(self.handle, fieldnames=list(row), lineterminator="\n")
            self.writer.writeheader()
        require(row_key(row) not in self.keys, "followup_duplicate_row", key=row_key(row))
        self.writer.writerow(row)
        self.handle.flush()
        os.fsync(self.handle.fileno())
        self.keys.add(row_key(row))
        self.rows.append(row)

    def close(self) -> None:
        self.handle.close()


def row_key(row: dict) -> tuple:
    return (row["role"], row["case_id"], float(row["sigma_mm"]), int(row["replicate"]), row["estimator"])


def run_trials(trials: list[Trial], out_dir: Path, workers: int, purpose: str, gates: dict) -> list[dict]:
    """Durable, resumable execution; the trial row is each trial's commit marker."""
    started = time.perf_counter()
    out_dir.mkdir(parents=True, exist_ok=True)
    manifest_path = out_dir / "manifest.json"
    manifest = (json.loads(manifest_path.read_text(encoding="utf-8")) if manifest_path.exists()
                else manifest_base(purpose, gates, {"run_segments": [], "expected_rows": len(trials) * len(METHODS)}))
    require(manifest["predeclaration_sha256"] == PREDECLARATION_SHA256, "resume_predeclaration")
    segment = {"started_at": utc_now(), "workers": workers, "pid": os.getpid(), "status": "running",
               "dirty_tree": git("status", "--porcelain", "--untracked-files=normal").splitlines()}
    manifest["run_segments"].append(segment)
    manifest["status"] = "running"
    write_json(manifest_path, manifest)
    rows_path = out_dir / "trial_rows.csv"
    jsonl_path = out_dir / "candidate_records.jsonl"
    writer = RowWriter(rows_path)
    committed = {key[:4] for key in writer.keys}
    # Drop candidate records whose trial row was never written.
    if jsonl_path.exists():
        kept = [line for line in jsonl_path.read_text(encoding="utf-8").splitlines(keepends=True)
                if line.endswith("\n") and tuple(json.loads(line)["trial_key"][:4]) in committed
                and (*json.loads(line)["trial_key"][:4], json.loads(line)["trial_key"][4]) in writer.keys]
        jsonl_path.write_text("".join(kept), encoding="utf-8", newline="\n")
    pending = [trial for trial in trials
               if any((*trial.key, method) not in writer.keys for method in METHODS)]
    print(f"followup[{out_dir.name}]: {len(writer.keys)} rows committed, {len(pending)} trials pending",
          flush=True)
    try:
        with JsonlWriter(jsonl_path) as records:
            if pending:
                with multiprocessing.Manager() as manager:
                    barrier = manager.Barrier(workers)
                    with ProcessPoolExecutor(max_workers=workers, initializer=initialize_worker,
                                             initargs=(str(POOL_A), barrier)) as executor:
                        blas = gate_blas_observations(
                            list(executor.map(worker_blas_report, range(workers))), workers)
                        segment["blas_policy"] = {k: v for k, v in blas.items() if k != "observed_per_worker"}
                        write_json(manifest_path, manifest)
                        for index, bundles in enumerate(executor.map(evaluate_trial, pending, chunksize=1), 1):
                            for bundle in bundles:
                                key = tuple(bundle["payload"]["trial_key"])
                                if key in writer.keys:
                                    continue
                                if key not in records.keys:
                                    records.append(bundle["payload"])
                                writer.append(bundle["row"])
                            write_json(out_dir / "progress.json", {
                                "completed_rows": len(writer.keys),
                                "expected_rows": len(trials) * len(METHODS),
                                "trials_done_this_segment": index,
                                "trials_pending_this_segment": len(pending),
                                "elapsed_seconds": time.perf_counter() - started,
                                "updated_at": utc_now(),
                            })
                            print(f"followup[{out_dir.name}]: {index}/{len(pending)} trials", flush=True)
        writer.close()
        expected = {(*trial.key, method) for trial in trials for method in METHODS}
        complete = writer.keys == expected
        segment.update(ended_at=utc_now(), wall_clock_seconds=time.perf_counter() - started,
                       status="complete" if complete else "interrupted")
        manifest["status"] = "inference_complete" if complete else "interrupted"
        manifest["completed_rows"] = len(writer.keys)
        if complete:
            flatten_candidate_records(jsonl_path, out_dir / "candidate_records.csv.gz")
            manifest["output_sha256"] = {
                name: sha256_of(out_dir / name)
                for name in ("trial_rows.csv", "candidate_records.csv.gz")
            }
        write_json(manifest_path, manifest)
        return writer.rows
    except BaseException as error:
        writer.close()
        segment.update(ended_at=utc_now(), status="failed", error=f"{type(error).__name__}: {error}")
        manifest["status"] = "gate_failed" if isinstance(error, GateFailure) else "interrupted"
        if isinstance(error, GateFailure):
            manifest["gate_results"][error.gate] = error.payload()
        write_json(manifest_path, manifest)
        traceback.print_exc()
        raise


def stage2_rows() -> dict[tuple, dict]:
    return {
        (row["case_id"], float(row["sigma_mm"]), int(row["replicate"]), row["estimator"]): row
        for row in read_csv(STAGE2_CASE_RESULTS)
    }


def gf1_summary(rows: list[dict]) -> dict:
    anchor = stage2_rows()
    comparisons = []
    for row in rows:
        reference = anchor[(row["case_id"], float(row["sigma_mm"]), int(row["replicate"]), row["estimator"])]
        untied = int(row["tie_set_size"]) == 1 and int(reference["tie_set_size"]) == 1
        prediction = row["predicted_parent_node_id"] == reference["predicted_parent_node_id"]
        rank = int(row["true_location_rank"]) == int(reference["true_location_rank"])
        comparisons.append({
            "case_id": row["case_id"], "sigma_mm": row["sigma_mm"], "replicate": row["replicate"],
            "estimator": row["estimator"], "untied_in_both": untied,
            "prediction_agrees": prediction, "rank_agrees": rank,
            "objective_difference": abs(float(row["objective"]) - float(reference["objective"])),
            "true_magnitude_difference_m3s": abs(float(row["true_magnitude_m3s"])
                                                 - float(reference["true_magnitude_m3s"])),
            "noise_sha256_agrees": row["noise_sha256"] == reference["noise_sha256"],
        })
    hard = [c for c in comparisons if c["untied_in_both"]]
    mismatches = [c for c in hard if not (c["prediction_agrees"] and c["rank_agrees"])]
    tied = [c for c in comparisons if not c["untied_in_both"]]
    write_csv(GF1_DIR / "gf1_comparisons.csv", comparisons)
    return {
        "passed": not mismatches and all(c["noise_sha256_agrees"] for c in comparisons),
        "comparisons": len(comparisons),
        "hard_untied_comparisons": len(hard),
        "hard_untied_mismatches": mismatches,
        "tied_in_either": len(tied),
        "tied_prediction_agreement": sum(c["prediction_agrees"] for c in tied),
        "noise_sha256_mismatches": sum(not c["noise_sha256_agrees"] for c in comparisons),
        "max_objective_difference": max(c["objective_difference"] for c in comparisons),
        "max_true_magnitude_difference_m3s": max(c["true_magnitude_difference_m3s"] for c in comparisons),
    }


def gf2_noise_pairing(rows: list[dict]) -> dict:
    anchor = stage2_rows()
    mismatches = []
    for row in rows:
        original = CONFIG.candidate_ids[int(row["slot"])]
        key = (f"s{row['state_id']}_{original}_f{float(row['magnitude_fraction']):.2f}",
               float(row["sigma_mm"]), int(row["replicate"]), row["estimator"])
        if anchor[key]["noise_sha256"] != row["noise_sha256"]:
            mismatches.append({"row": row_key(row), "slot_case": key[0]})
    return {"passed": not mismatches, "rows_checked": len(rows), "mismatches": mismatches[:20]}


# --------------------------------------------------------------------------
# derive: the declared tables
# --------------------------------------------------------------------------
def truthy(series: pd.Series) -> pd.Series:
    return series.astype(str).str.strip().eq("True")


def original_nine_frame() -> pd.DataFrame:
    """The comparator: Stage 2 P = 178 rows at the same 6 conditions."""
    slices = pd.read_csv(STAGE2_SLICES, usecols=[
        "pool_size", "chain", "estimator", "case_id", "state_id", "sigma_mm", "replicate",
        "magnitude_fraction", "true_parent_node_id", "predicted_parent_node_id", "correct",
        "true_location_rank", "graph_distance_m", "relative_magnitude_error",
        *[f"covered_k{k}" for k in TOP_K]])
    slices = slices[(slices["pool_size"] == 178) & (slices["magnitude_fraction"].isin(MAGNITUDES))]
    keep = pd.Series(False, index=slices.index)
    for sigma, replicate in CONDITIONS:
        keep |= (slices["sigma_mm"] == sigma) & (slices["replicate"] == replicate)
    frame = slices[keep].copy()
    frame["stratum"] = "O"
    frame["representative_hit"] = truthy(frame["correct"])
    frame["representative_rank"] = frame["true_location_rank"]
    frame["floor_distance_m"] = 0.0
    frame["excess_distance_m"] = frame["graph_distance_m"]
    for k in TOP_K:
        frame[f"covered_k{k}"] = truthy(frame[f"covered_k{k}"])
    frame["disposition"] = "ok"
    return frame


def new_frame() -> pd.DataFrame:
    frame = pd.read_csv(RUN_DIR / "trial_rows.csv")
    frame["representative_hit"] = truthy(frame["representative_hit"])
    for k in TOP_K:
        frame[f"covered_k{k}"] = truthy(frame[f"covered_k{k}"])
    return frame


def location_means(frame: pd.DataFrame, value: str) -> pd.Series:
    return frame.groupby("true_parent_node_id")[value].mean()


def bootstrap_mean(values: np.ndarray, rng: np.random.Generator) -> tuple[float, float]:
    draws = rng.choice(values, size=(BOOTSTRAP_B, len(values)), replace=True).mean(axis=1)
    return float(np.quantile(draws, 0.025)), float(np.quantile(draws, 0.975))


def c1_claim(original: pd.DataFrame, new: pd.DataFrame) -> dict:
    results = {}
    for estimator in METHODS:
        rng = np.random.default_rng(STRATUM_SEED)
        o = location_means(original[original["estimator"] == estimator], "representative_hit").to_numpy(float)
        r = location_means(new[(new["estimator"] == estimator) & (new["stratum"] == "R")],
                           "representative_hit").to_numpy(float)
        draws = (rng.choice(r, size=(BOOTSTRAP_B, len(r))).mean(axis=1)
                 - rng.choice(o, size=(BOOTSTRAP_B, len(o))).mean(axis=1))
        low, high = float(np.quantile(draws, 0.025)), float(np.quantile(draws, 0.975))
        verdict = ("supported" if high < -EQUIVALENCE_MARGIN else
                   "equivalent" if low >= -EQUIVALENCE_MARGIN and high <= EQUIVALENCE_MARGIN else
                   "inconclusive")
        results[estimator] = {"top1_original_nine": float(o.mean()), "top1_stratum_R": float(r.mean()),
                              "difference": float(r.mean() - o.mean()), "ci_low": low, "ci_high": high,
                              "n_locations_original": len(o), "n_locations_R": len(r), "verdict": verdict}
    return {
        "claim": "C1: stratum R minus original nine, top-1 at P = 178, headline magnitudes, 6 conditions",
        "unit": "truth location (mean over its 54 trials)",
        "bootstrap": {"B": BOOTSTRAP_B, "seed": STRATUM_SEED, "method": "percentile, locations resampled within group"},
        "decision_rule": "supported if upper < -0.05; equivalent if CI within +/-0.05; else inconclusive",
        "limitation": "three demand states; state variation is inside each location mean",
        "per_estimator": results,
    }


def c2_h4(new: pd.DataFrame) -> dict:
    checked = new[new["h4_max_abs_difference_m"].notna()
                  & (new["h4_max_abs_difference_m"].astype(str) != "")]
    values = checked["h4_max_abs_difference_m"].astype(float)
    eligible = new[(new["stratum"].isin(["D", "S"])) & (new["boundary_size"] == 1) & (new["sigma_mm"] == 0)]
    return {
        "claim": "C2/H4: single-boundary removed truth equals a leak at its boundary node",
        "tolerance_m": H4_ATOL,
        "eligible_rows": int(len(eligible)),
        "checked_rows": int(len(checked)),
        "maximum_abs_difference_m": float(values.max()) if len(values) else None,
        "passed": bool(len(values) == len(eligible) and len(values) > 0 and (values <= H4_ATOL).all()),
        "per_stratum_max": {stratum: float(values[checked["stratum"] == stratum].max())
                            for stratum in sorted(checked["stratum"].unique())},
    }


def descriptive(frame: pd.DataFrame) -> list[dict]:
    rows = []
    rng = np.random.default_rng(STRATUM_SEED + 1)
    frame = frame.copy()
    frame["within_250m"] = frame["graph_distance_m"].astype(float) <= 250.0
    frame["within_500m"] = frame["graph_distance_m"].astype(float) <= 500.0
    for (stratum, estimator), group in frame.groupby(["stratum", "estimator"]):
        entry = {"stratum": stratum, "estimator": estimator,
                 "n_locations": int(group["true_parent_node_id"].nunique()), "n_trials": int(len(group))}
        for value in ["representative_hit", *[f"covered_k{k}" for k in TOP_K], "within_250m", "within_500m"]:
            means = location_means(group, value).to_numpy(float)
            low, high = bootstrap_mean(means, rng)
            entry[value] = float(means.mean())
            entry[f"{value}_ci_low"], entry[f"{value}_ci_high"] = low, high
        distance = group["graph_distance_m"].astype(float)
        excess = group["excess_distance_m"].astype(float)
        entry.update({
            "distance_median_m": float(distance.median()), "distance_p90_m": float(distance.quantile(0.9)),
            "floor_median_m": float(group["floor_distance_m"].astype(float).median()),
            "excess_median_m": float(excess.median()), "excess_p90_m": float(excess.quantile(0.9)),
            "representative_rank_median": float(group["representative_rank"].astype(float).median()),
            "relative_magnitude_error_median": float(group["relative_magnitude_error"].astype(float).median()),
            "winner_gate_failed": int((group["disposition"] != "ok").sum()),
        })
        rows.append(entry)
    return rows


def by_condition(frame: pd.DataFrame) -> list[dict]:
    grouped = frame.groupby(["stratum", "estimator", "sigma_mm"])
    out = grouped.agg(representative_hit=("representative_hit", "mean"),
                      covered_k5=("covered_k5", "mean"),
                      distance_median_m=("graph_distance_m", "median"),
                      excess_median_m=("excess_distance_m", "median"),
                      n=("representative_hit", "size")).reset_index()
    return out.to_dict("records")


def weighted_summary(desc: list[dict]) -> list[dict]:
    rows = []
    for estimator in METHODS:
        entry = {"estimator": estimator, "weights": json.dumps(PARENT_NODE_SHARES)}
        for value in ("representative_hit", "covered_k5", "within_250m", "within_500m"):
            entry[value] = sum(PARENT_NODE_SHARES[d["stratum"]] * d[value] for d in desc
                               if d["estimator"] == estimator and d["stratum"] in PARENT_NODE_SHARES)
        rows.append(entry)
    return rows


def derive() -> dict:
    TABLES_DIR.mkdir(parents=True, exist_ok=True)
    started = time.perf_counter()
    new = new_frame()
    original = original_nine_frame()
    require(len(original) == 9 * 3 * 3 * len(CONDITIONS) * 2, "comparator_rows", actual=len(original))
    require(len(new) == 36 * 3 * 3 * len(CONDITIONS) * 2, "followup_rows", actual=len(new))
    strata = pd.DataFrame(load_strata())
    sensor_nodes = set(CONFIG.sensor_ids)
    columns = ["stratum", "estimator", "true_parent_node_id", "sigma_mm", "representative_hit",
               "representative_rank", "graph_distance_m", "floor_distance_m", "excess_distance_m",
               "relative_magnitude_error", "disposition", *[f"covered_k{k}" for k in TOP_K]]
    combined = pd.concat([original[columns], new[columns]], ignore_index=True)
    combined["is_sensor"] = combined["true_parent_node_id"].isin(sensor_nodes)
    c1 = c1_claim(original, new)
    c2 = c2_h4(new)
    desc = descriptive(combined)
    sensor_split = descriptive(combined.assign(stratum=combined["stratum"] + "_"
                                               + np.where(combined["is_sensor"], "sensor", "nonsensor")))
    per_location = (combined.groupby(["stratum", "estimator", "true_parent_node_id"])
                    .agg(representative_hit=("representative_hit", "mean"),
                         covered_k5=("covered_k5", "mean"),
                         distance_median_m=("graph_distance_m", "median"),
                         floor_distance_m=("floor_distance_m", "first"),
                         excess_median_m=("excess_distance_m", "median")).reset_index())
    write_json(TABLES_DIR / "c1_truth_diversity_claim.json", c1)
    write_json(TABLES_DIR / "c2_h4_dead_end_exactness.json", c2)
    write_csv(TABLES_DIR / "stratum_summary.csv", desc)
    write_csv(TABLES_DIR / "stratum_summary_by_sensor.csv", sensor_split)
    write_csv(TABLES_DIR / "stratum_by_noise.csv", by_condition(combined))
    write_csv(TABLES_DIR / "per_location.csv", per_location.to_dict("records"))
    write_csv(TABLES_DIR / "parent_uniform_weighted.csv", weighted_summary(desc))
    manifest = manifest_base("Follow-up derived tables (read-only over 03_inference and Stage 2 slices)",
                             {"C2_H4": {"passed": c2["passed"]}},
                             {"status": "complete", "wall_clock_seconds": time.perf_counter() - started,
                              "strata_rows": len(strata)})
    manifest["input_sha256"].update({
        (RUN_DIR / "trial_rows.csv").relative_to(ROOT).as_posix(): sha256_of(RUN_DIR / "trial_rows.csv"),
        STAGE2_SLICES.relative_to(ROOT).as_posix(): sha256_of(STAGE2_SLICES),
    })
    manifest["output_sha256"] = {p.name: sha256_of(p) for p in sorted(TABLES_DIR.glob("*")) if p.name != "manifest.json"}
    write_json(TABLES_DIR / "manifest.json", manifest)
    return {"C1": c1, "C2": c2}


# --------------------------------------------------------------------------
# CLI
# --------------------------------------------------------------------------
def stage_design() -> dict:
    gates = preconditions()
    context = study_context()
    rows = draw_strata(context)
    DESIGN_DIR.mkdir(parents=True, exist_ok=True)
    write_csv(DESIGN_DIR / "strata.csv", rows)
    gates["GF3"] = gf3_sampling(rows, context)
    manifest = manifest_base("Follow-up design: strata and boundary sets", gates, {"status": "complete"})
    manifest["output_sha256"] = {"strata.csv": sha256_of(DESIGN_DIR / "strata.csv")}
    write_json(DESIGN_DIR / "manifest.json", manifest)
    return gates


def stage_gf1(workers: int) -> dict:
    gates = preconditions()
    context = study_context()
    rows = run_trials(gf1_trials(context), GF1_DIR, workers, "Follow-up GF1 anchor", gates)
    summary = gf1_summary(rows)
    write_json(GF1_DIR / "gf1_summary.json", summary)
    manifest = json.loads((GF1_DIR / "manifest.json").read_text(encoding="utf-8"))
    manifest["gate_results"]["GF1"] = {k: v for k, v in summary.items() if k != "hard_untied_mismatches"}
    manifest["status"] = "complete" if summary["passed"] else "gate_failed"
    write_json(GF1_DIR / "manifest.json", manifest)
    require(summary["passed"], "GF1", mismatches=summary["hard_untied_mismatches"][:10])
    return summary


def truth_block_interval(payload: dict) -> tuple[int, int]:
    """Lowest and highest rank of the truth's nonlinear tie block (Addendum 2)."""
    from research_pipeline import nonlinear_estimation as nle

    records = payload["candidate_records"]
    ids = [record["node_id"] for record in records]
    residuals = np.array([record["relative_residual"] for record in records], dtype=float)
    order, blocks = nle.rank_with_tie_blocks(residuals, CONFIG.nonlinear_tie_tolerance)
    position = {int(index): rank for rank, index in enumerate(order, start=1)}
    truth = ids.index(payload["true_parent_node_id"])
    ranks = [position[int(member)] for member in np.flatnonzero(blocks == blocks[truth])]
    return min(ranks), max(ranks)


def gf1_addendum02() -> dict:
    """Re-evaluate GF1 from stored records under Addendum 2. Nothing is re-run."""
    require(sha256_of(ADDENDUM_02) == ADDENDUM_02_SHA256, "followup_addendum_02",
            actual=sha256_of(ADDENDUM_02))
    wanted = {}
    with (GF1_DIR / "candidate_records.jsonl").open(encoding="utf-8") as handle:
        for line in handle:
            payload = json.loads(line)
            wanted[(payload["case_id"], float(payload["sigma_mm"]), int(payload["replicate"]),
                    payload["estimator"])] = payload
    reference = {}
    with (STAGE2_OUTPUT / "candidate_records.jsonl").open(encoding="utf-8") as handle:
        for line in handle:
            if '"PN0' not in line:
                continue
            payload = json.loads(line)
            key = (payload["case_id"], float(payload["sigma_mm"]), int(payload["replicate"]),
                   payload["estimator"])
            if key in wanted:
                reference[key] = payload
    require(set(reference) == set(wanted), "gf1_addendum02_coverage", missing=len(set(wanted) - set(reference)))
    anchor = stage2_rows()
    rows = read_csv(GF1_DIR / "trial_rows.csv")
    mismatches, hard = [], 0
    for row in rows:
        key = (row["case_id"], float(row["sigma_mm"]), int(row["replicate"]), row["estimator"])
        stage2 = anchor[key]
        if int(row["tie_set_size"]) != 1 or int(stage2["tie_set_size"]) != 1:
            continue
        hard += 1
        prediction = row["predicted_parent_node_id"] == stage2["predicted_parent_node_id"]
        noise = row["noise_sha256"] == stage2["noise_sha256"]
        if row["estimator"] == "nonlinear_one_sparse":
            rank = truth_block_interval(wanted[key]) == truth_block_interval(reference[key])
        else:
            rank = int(row["true_location_rank"]) == int(stage2["true_location_rank"])
        if not (prediction and rank and noise):
            mismatches.append({"key": list(key), "prediction": prediction, "rank": rank, "noise": noise})
    original = json.loads((GF1_DIR / "gf1_summary.json").read_text(encoding="utf-8"))
    summary = {
        "authority": ADDENDUM_02.relative_to(ROOT).as_posix(),
        "addendum_02_sha256": ADDENDUM_02_SHA256,
        "passed": not mismatches,
        "hard_untied_comparisons": hard,
        "mismatches": mismatches,
        "original_section5_verdict": {"passed": original["passed"],
                                      "hard_untied_mismatches": original["hard_untied_mismatches"]},
        "rerun": False,
    }
    write_json(GF1_DIR / "gf1_addendum02_summary.json", summary)
    return summary


def stage_run(workers: int) -> dict:
    gates = preconditions()
    gf1 = gf1_addendum02()
    require(gf1["passed"], "GF1_required_before_run", mismatches=gf1["mismatches"][:10])
    gates["GF1"] = {"passed": True, "authority": "Addendum 2 (tie-block rank interval)",
                    "original_section5_passed": gf1["original_section5_verdict"]["passed"],
                    "summary": str((GF1_DIR / "gf1_addendum02_summary.json").relative_to(ROOT))}
    design = json.loads((DESIGN_DIR / "manifest.json").read_text(encoding="utf-8"))
    gates["GF3"] = design["gate_results"]["GF3"]
    context = study_context()
    rows = run_trials(main_trials(context, load_strata()), RUN_DIR, workers, "Follow-up main inference", gates)
    gf2 = gf2_noise_pairing(rows)
    write_json(RUN_DIR / "gf2_noise_pairing.json", gf2)
    manifest = json.loads((RUN_DIR / "manifest.json").read_text(encoding="utf-8"))
    manifest["gate_results"]["GF2"] = {k: v for k, v in gf2.items() if k != "mismatches"}
    if manifest["status"] == "inference_complete":
        manifest["status"] = "complete" if gf2["passed"] else "gate_failed"
    write_json(RUN_DIR / "manifest.json", manifest)
    require(gf2["passed"], "GF2", mismatches=gf2["mismatches"])
    return gf2


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage", choices=("design", "gf1", "gf1-reeval", "run", "derive"))
    parser.add_argument("--workers", type=int, default=22)
    args = parser.parse_args()
    for name in BLAS_ENV:
        os.environ[name] = "1"
    result = {"design": stage_design, "derive": derive, "gf1-reeval": gf1_addendum02}.get(args.stage)
    if result is not None:
        print(json.dumps(result(), indent=2, default=str)[:4000])
    elif args.stage == "gf1":
        print(json.dumps(stage_gf1(args.workers), indent=2, default=str)[:4000])
    else:
        print(json.dumps(stage_run(args.workers), indent=2, default=str)[:4000])


if __name__ == "__main__":
    main()
