"""Durable pilot/full execution of the approved SNR V2 design."""
from __future__ import annotations

import argparse
import json
import os
import time
from concurrent.futures import FIRST_COMPLETED, ProcessPoolExecutor, wait
from contextlib import contextmanager
from dataclasses import asdict, dataclass
from pathlib import Path

import networkx as nx
import numpy as np
import pandas as pd
from research_pipeline.packed_comparison import stable_rng
from threadpoolctl import threadpool_info, threadpool_limits

from representation_study.arms import Case, arm_layout, consumer_total, study_context
from representation_study.candidate_density import stage1
from representation_study.candidate_density.config import canonical_pool
from representation_study.candidate_density.snr_detectability import DECLARATION, OUT
from representation_study.candidate_density.stage1 import candidate_records_for_trial, select_payload
from representation_study.candidate_density.wrapup_density import (
    METHODS,
    METRICS,
    blocks_for,
    deterministic_values,
    interval_for,
    json_safe,
    payloads,
    provenance,
    rel,
    sha256,
    write_json,
)
from representation_study.config import CONFIG, ROOT
from representation_study.gates import require
from representation_study.noise import EVIDENCE, NoiseBank, array_hash
from representation_study.probes import exact_probe

BASE = ROOT / "results/candidate_density"
ANCHOR = BASE / "candidate_density_followup_20260923/02_gf1_anchor"
TENSOR = BASE / "candidate_density_20260921/01_sensitivity_pool178/A_pool178.npy"
TENSOR_HASH = "28bd19c11bbfe0dd60d7818a66a5356243374ef64a524cb9430165ef0a6aaf4b"
FRACTIONS = (.001, .002, .005, .01, .02, .05, .10, .20)
SIGMAS = (0., .01, .02, .05, .1, .2, .5, 1.)
RETAINED = (.05, .1, .2)
_CONTEXT = _BANK = _MATRIX = _POOL = None
_TRUTHS = {}


def solve_diagnostics(record):
    return {k: record.get(k) for k in ("residual", "iterations", "converged", "message")}


class DiagnosticProbe:
    """Observe existing independent re-solves without changing their results."""

    def __init__(self, probe):
        self.probe = probe
        self.records = []

    def __getattr__(self, name):
        return getattr(self.probe, name)

    def full_heads(self, node, magnitude):
        try:
            delta, result = self.probe.full_heads(node, magnitude)
            self.records.append({"node_index": int(node), "magnitude_m3s": magnitude,
                                 **solve_diagnostics(result), "error": None})
            return delta, result
        except Exception as error:
            self.records.append({"node_index": int(node), "magnitude_m3s": magnitude,
                                 "error_type": type(error).__name__, "error": str(error)})
            raise


@contextmanager
def capture_optimizer_diagnostics():
    """Record returned CandidateFit fields around the unchanged fitter call."""
    original = stage1.nle.exhaustive_nonlinear_estimate
    fits = []

    def observe(*args, **kwargs):
        result = original(*args, **kwargs)
        fits.extend(asdict(fit) for fit in result.fits)
        return result

    # Each process evaluates one trial at a time; restore even on a gate error.
    stage1.nle.exhaustive_nonlinear_estimate = observe
    try:
        yield fits
    finally:
        stage1.nle.exhaustive_nonlinear_estimate = original


@dataclass(frozen=True)
class GridCase(Case):
    @property
    def case_id(self):
        digits = 2 if self.fraction in RETAINED else 4
        return f"s{self.state}_{self.location}_f{self.fraction:.{digits}f}"


def grid(context, pilot=False):
    positions = [int(s) for s in context.states.state_ids]
    result = []
    for state in CONFIG.states:
        for slot, node in enumerate(CONFIG.candidate_ids):
            if pilot and node not in ("PN0048", "PN0061", "PN0609"):
                continue
            for fraction in FRACTIONS:
                if pilot and fraction not in (.001, .2):
                    continue
                source = slot * 3 + (RETAINED.index(fraction) if fraction in RETAINED else 0)
                case = GridCase(state, positions.index(state), node, slot, fraction, source)
                for sigma in SIGMAS:
                    if pilot and sigma not in (0., .1, 1.):
                        continue
                    for repeat in ((-1,) if sigma == 0 else ((0,) if pilot else (0, 1, 2))):
                        result.append((case, sigma, repeat))
    return result


def key(trial):
    case, sigma, repeat = trial
    return case.case_id, float(sigma), int(repeat)


def is_anchor(trial):
    case, sigma, repeat = trial
    return case.fraction in RETAINED and (sigma == 0 or (sigma == .1 and repeat == 0))


def initialize():
    global _CONTEXT, _BANK, _MATRIX, _POOL, _TRUTHS
    _CONTEXT = study_context()
    _BANK = np.load(EVIDENCE / "noise_realizations.npy", mmap_mode="r", allow_pickle=False)
    _MATRIX = np.load(TENSOR, mmap_mode="r", allow_pickle=False)
    _POOL = canonical_pool(_CONTEXT)
    _TRUTHS = {}


def signal(case, sigma, repeat):
    profile = "verification" if sigma == 0 else "operational"
    cache_key = case.case_id, profile
    if cache_key not in _TRUTHS:
        sensors, _ = arm_layout(_CONTEXT, "parent")
        demand = _CONTEXT.demands["parent"]["controlled"][case.state_position]
        probe = exact_probe(_CONTEXT.arms["parent"], demand, sensors, profile=profile, role="truth")
        magnitude = case.fraction * consumer_total(demand)
        delta, record = probe.full_heads(_CONTEXT.arm_indices["parent"][case.location], magnitude)
        record = {**record, "baseline_diagnostics": solve_diagnostics(probe.baseline_record)}
        _TRUTHS[cache_key] = np.asarray(delta[sensors], dtype=float), magnitude, record
    clean, magnitude, truth_record = _TRUTHS[cache_key]
    vector = (np.zeros(12) if sigma == 0 else
              np.asarray(_BANK[case.state_position, repeat, case.source_scenario], dtype=float) * (sigma / .1))
    return clean.copy(), vector, magnitude, truth_record, profile


def describe(payload, clean, vector, truth_record, profile, origin):
    case = payload["case_id"]
    pool = _POOL
    distance = nx.single_source_dijkstra_path_length(_CONTEXT.parent_graph,
                                                   payload["true_parent_node_id"], weight="weight")
    selection = select_payload(payload, pool)
    values, passed, low, high = deterministic_values(payload, list(pool), distance)
    records = payload["candidate_records"]
    _, labels = blocks_for(records, payload["estimator"])
    ranks = {node: i + 1 for i, node in enumerate(selection.order_node_ids)}
    # Enrich a copy of anchor records; original GF1 bytes remain unchanged.
    for i, record in enumerate(records):
        start, end = interval_for(labels, [i])
        record.update(raw_rank=ranks[record["node_id"]], tie_block_id=int(labels[i]),
                      tie_block_start=start, tie_block_end=end)
    sigma = payload["sigma_mm"]
    q = payload["true_magnitude_m3s"]
    row = {"case_id": case, "state_id": payload["state_id"], "sigma_mm": sigma,
           "replicate": payload["replicate"], "magnitude_fraction": payload["magnitude_fraction"],
           "estimator": payload["estimator"], "true_parent_node_id": payload["true_parent_node_id"],
           "origin": origin, "true_magnitude_m3s": q, "predicted_parent_node_id": selection.winner_node_id,
           "winner_gate_passed": bool(passed), "truth_rank_low": low, "truth_rank_high": high,
           "raw_truth_rank": selection.true_location_rank, "tie_set_size": len(selection.tie_set_node_ids),
           "winner_relative_continuity": selection.gate_relative_residual,
           "graph_distance_m": distance[selection.winner_node_id] if passed else None,
           "q_hat": selection.q_hat, "relative_magnitude_error": abs(selection.q_hat - q) / q if passed else None,
           "clean_norm_m": float(np.linalg.norm(clean)), "noise_sha256": array_hash(vector),
           "snr": float(np.linalg.norm(clean)) / (sigma * .001 * np.sqrt(12)) if sigma else None,
           "noiseless": sigma == 0, "solver_profile": profile,
           "truth_solve_residual": float(truth_record["residual"]),
           "n_unacceptable_fits": sum(not r["hydraulically_acceptable"] for r in records),
           "n_candidate_verification_failures": sum(not r["verified_gate_passed"] for r in records),
           "bounded_fallbacks": payload["evaluation_counts"]["bounded_fallbacks"],
           "candidate_function_evaluations": payload["evaluation_counts"]["candidate_function_evaluations"],
           "worker_method_seconds_non_citable": payload["wall_clock_seconds"],
           "winner_gate_disposition": "ok" if passed else "winning_fit_gate_failed"}
    for j, metric in enumerate(METRICS):
        for i, suffix in enumerate(("", "_low", "_high")):
            row[metric + suffix] = float(values[j, i])
    payload.update(clean_signal_m=clean.tolist(), noise_m=vector.tolist(),
                   observation_sha256=array_hash(clean + vector), clean_signal_sha256=array_hash(clean),
                   truth_solver_diagnostics={**solve_diagnostics(truth_record),
                                             "baseline_diagnostics": truth_record.get("baseline_diagnostics")},
                   solver_profile=profile, origin=origin,
                   sensor_parent_node_ids=list(CONFIG.sensor_ids))
    return {"payload": payload, "row": row}


def evaluate(trial):
    case, sigma, repeat = trial
    bundles = []
    try:
        with threadpool_limits(limits=1):
            clean, vector, magnitude, truth_record, profile = signal(case, sigma, repeat)
            sensors, _ = arm_layout(_CONTEXT, "exact_reduced")
            demand = _CONTEXT.demands["exact_reduced"]["controlled"][case.state_position]
            matrix = np.asarray(_MATRIX[CONFIG.states.index(case.state)], dtype=float)
            candidates = [_CONTEXT.arm_indices["exact_reduced"][node] for node in _POOL]
            for method in METHODS:
                search = exact_probe(_CONTEXT.arms["exact_reduced"], demand, sensors, profile=profile, role="search")
                verifier = DiagnosticProbe(exact_probe(_CONTEXT.arms["exact_reduced"], demand, sensors,
                                                       profile=profile, role="truth"))
                with capture_optimizer_diagnostics() as fit_diagnostics:
                    records, meta = candidate_records_for_trial(
                        method=method, case=case, sigma=sigma, replicate=repeat, observation=clean + vector,
                        matrix=matrix, pool_ids=_POOL, candidate_indices=candidates, search=search,
                        verifier=verifier, continuity_scale=consumer_total(demand))
                if method == METHODS[0] and case.fraction not in RETAINED:
                    meta["tie_priority_key"] = int(stable_rng("snr", case.case_id, sigma, repeat,
                        method, CONFIG.linear_tie_seed).integers(0, 2**63 - 1, dtype=np.int64))
                if method == METHODS[1] and case.fraction not in RETAINED:
                    meta["stable_rng_keys"] = ["snr", case.case_id, sigma, repeat, method, CONFIG.packed_seed]
                payload = {"trial_key": [*key(trial), method], "case_id": case.case_id,
                           "state_id": case.state, "scenario_index": case.source_scenario,
                           "bank_state_position": case.state_position, "sigma_mm": sigma,
                           "replicate": repeat, "estimator": method, "true_parent_node_id": case.location,
                           "magnitude_fraction": case.fraction, "true_magnitude_m3s": magnitude,
                           "noise_sha256": array_hash(vector), "candidate_pool_size": 178,
                           "candidate_fit_diagnostics": fit_diagnostics,
                           "candidate_verification_diagnostics": verifier.records,
                           "search_baseline_diagnostics": solve_diagnostics(search.baseline_record),
                           "verifier_baseline_diagnostics": solve_diagnostics(verifier.baseline_record),
                           "candidate_records": records, **meta}
                bundles.append(describe(payload, clean, vector, truth_record, profile, "new"))
                if not bundles[-1]["row"]["winner_gate_passed"]:
                    return {"key": key(trial), "bundles": bundles, "passed": False, "gate": "G-winner"}
        return {"key": key(trial), "bundles": bundles, "passed": True, "worker_pid": os.getpid(),
                "blas": [{"internal_api": p["internal_api"], "num_threads": p["num_threads"]}
                         for p in threadpool_info()]}
    except Exception as error:
        return {"key": key(trial), "bundles": bundles, "passed": False,
                "gate": "execution/forward prerequisite", "error_type": type(error).__name__, "error": str(error)}


def check_anchor(task):
    trial, original, old_rows = task
    case, sigma, repeat = trial
    bundles = []
    try:
        with threadpool_limits(limits=1):
            clean, vector, magnitude, truth_record, profile = signal(case, sigma, repeat)
            for retained in original:
                require(retained["noise_sha256"] == array_hash(vector), "G-anchor-noise")
                require([r["node_id"] for r in retained["candidate_records"]] == list(_POOL), "G-anchor-pool")
                require(np.isclose(magnitude, retained["true_magnitude_m3s"], rtol=1e-12, atol=0), "G-anchor-magnitude")
                bundle = describe(retained, clean, vector, truth_record, profile, "GF1-reused")
                old = old_rows[retained["estimator"]]
                require(np.isclose(np.linalg.norm(clean), float(old["clean_norm_m"]),
                                   rtol=CONFIG.continuity_rtol, atol=0), "G-anchor-clean-observation")
                require(np.isclose(np.linalg.norm(clean + vector), float(old["observation_norm_m"]),
                                   rtol=CONFIG.continuity_rtol, atol=0), "G-anchor-noisy-observation")
                require(bundle["row"]["predicted_parent_node_id"] == old["predicted_parent_node_id"],
                        "G-anchor-point-prediction")
                rank = int(old["true_location_rank"])
                if retained["estimator"] == METHODS[0]:
                    require(bundle["row"]["raw_truth_rank"] == rank, "G-anchor-linear-rank")
                else:
                    require(bundle["row"]["truth_rank_low"] <= rank <= bundle["row"]["truth_rank_high"],
                            "G-anchor-nonlinear-rank-interval")
                bundles.append(bundle)
        return {"key": key(trial), "bundles": bundles, "passed": all(b["row"]["winner_gate_passed"] for b in bundles)}
    except Exception as error:
        return {"key": key(trial), "bundles": bundles, "passed": False,
                "gate": "G-anchor", "error_type": type(error).__name__, "error": str(error)}


def resolve_old(path):
    source = ROOT / path
    if source.exists():
        return source
    if path.startswith("results/candidate_density_"):
        return ROOT / path.replace("results/", "results/candidate_density/", 1)
    return source


def integrity():
    require(sha256(TENSOR) == TENSOR_HASH, "G-anchor-tensor")
    bank = NoiseBank()
    old_manifest = json.loads((ANCHOR / "manifest.json").read_text(encoding="utf-8"))
    checked = []
    for kind in ("input_sha256", "output_sha256"):
        for path, expected in old_manifest[kind].items():
            resolved = ANCHOR / path if kind == "output_sha256" else resolve_old(path)
            actual = sha256(resolved)
            require(actual == expected, "G-anchor-source-hash", path=path, expected=expected, actual=actual)
            checked.append({"kind": kind, "recorded_path": path, "resolved_path": rel(resolved),
                            "sha256": actual, "passed": True})
    addendum = json.loads((ANCHOR / "gf1_addendum02_summary.json").read_text(encoding="utf-8"))
    require(addendum["passed"], "G-anchor-approved-addendum")
    return {"passed": True, "hash_checks": checked, "noise_input_hashes": bank.inputs,
            "approved_addendum_sha256": sha256(ANCHOR / "gf1_addendum02_summary.json"),
            "original_failed_verdict_preserved": True}


def run_jobs(tasks, function, path, workers, phase):
    path.parent.mkdir(parents=True, exist_ok=True)
    existing = []
    if path.exists():
        with path.open(encoding="utf-8") as handle:
            for line in handle:
                require(line.endswith("\n"), "checkpoint_complete_line", path=str(path))
                existing.append(json.loads(line))
    require(all(r["passed"] for r in existing), "failed_gate_cannot_resume")
    keys = {tuple(r["key"]) for r in existing}
    require(len(keys) == len(existing), "checkpoint_unique")
    pending = [task for task in tasks if key(task[0] if function is check_anchor else task) not in keys]
    started = time.perf_counter()
    executor = ProcessPoolExecutor(max_workers=workers, initializer=initialize)
    failed = None
    with path.open("a", encoding="utf-8", newline="\n") as handle:
        try:
            iterator = iter(pending)
            futures = {}
            for _ in range(min(workers, len(pending))):
                task = next(iterator)
                futures[executor.submit(function, task)] = task
            while futures:
                ready, _ = wait(futures, timeout=30, return_when=FIRST_COMPLETED)
                if not ready:
                    print(f"{phase}: {len(existing)}/{len(tasks)} paired trials committed", flush=True)
                for future in ready:
                    task = futures.pop(future)
                    result = future.result()
                    handle.write(json.dumps(json_safe(result), allow_nan=False, separators=(",", ":")) + "\n")
                    handle.flush()
                    os.fsync(handle.fileno())
                    existing.append(result)
                    print(f"{phase}: {len(existing)}/{len(tasks)} {result['key']} "
                          f"{'PASS' if result['passed'] else 'FAIL'}", flush=True)
                    if not result["passed"] and failed is None:
                        failed = result
                    # Stop scheduling on the first failure, preserving every
                    # already-started attempt as it completes.
                    next_task = next(iterator, None) if failed is None else None
                    if next_task is not None:
                        futures[executor.submit(function, next_task)] = next_task
        finally:
            executor.shutdown(wait=True, cancel_futures=True)
    return existing, failed, time.perf_counter() - started


def replay_pilot_keys(out):
    """Correct only new-magnitude selection keys; reuse all stored fitted values."""
    destination = out / "03_pilot/key_replay"
    if (destination / "verdict.json").exists():
        verdict = json.loads((destination / "verdict.json").read_text(encoding="utf-8"))
        require(verdict["passed"], "corrected-pilot-winner-gate")
        return verdict
    destination.mkdir()
    source = out / "03_pilot/trial_bundles.jsonl"
    write_json(destination / "plan.json", {"source_sha256": sha256(source), "inference_rerun": False,
               "reason": "inherited nonlinear helper omitted unique new-magnitude IDs",
               "correct_keys": "snr, unique case ID, sigma, repeat, estimator, existing packed seed",
               "unchanged": "all178 fitted candidate values and independent hydraulic verification records; GF1 anchors",
               "stop": "first corrected winner failing the unchanged strict residual gate"})
    initialize()
    results, changes = [], []
    with source.open(encoding="utf-8") as handle, (destination / "trial_bundles.jsonl").open(
            "w", encoding="utf-8", newline="\n") as writer:
        for line in handle:
            result = json.loads(line)
            for bundle in result["bundles"]:
                d, before = bundle["payload"], bundle["row"]
                if d["estimator"] != METHODS[1] or d["magnitude_fraction"] in RETAINED:
                    continue
                old_keys = d["stable_rng_keys"]
                d["stable_rng_keys"] = ["snr", d["case_id"], d["sigma_mm"], d["replicate"], METHODS[1], CONFIG.packed_seed]
                d["original_pilot_stable_rng_keys"] = old_keys
                fitted_before = [{k: v for k, v in r.items() if k not in
                                  ("raw_rank", "tie_block_id", "tie_block_start", "tie_block_end")}
                                 for r in d["candidate_records"]]
                revised = describe(d, np.asarray(d["clean_signal_m"]), np.asarray(d["noise_m"]),
                                   d["truth_solver_diagnostics"], d["solver_profile"], "new")
                fitted_after = [{k: v for k, v in r.items() if k not in
                                 ("raw_rank", "tie_block_id", "tie_block_start", "tie_block_end")}
                                for r in revised["payload"]["candidate_records"]]
                require(fitted_before == fitted_after, "stored-fit-replay-identity")
                changes.append({"case_id": d["case_id"], "sigma_mm": d["sigma_mm"], "replicate": d["replicate"],
                                "old_keys": old_keys, "new_keys": d["stable_rng_keys"],
                                "old_winner": before["predicted_parent_node_id"],
                                "new_winner": revised["row"]["predicted_parent_node_id"],
                                "winner_changed": before["predicted_parent_node_id"] != revised["row"]["predicted_parent_node_id"],
                                "winner_gate_passed": revised["row"]["winner_gate_passed"], "fits_unchanged": True})
                bundle.update(revised)
            result["passed"] = all(b["row"]["winner_gate_passed"] for b in result["bundles"])
            results.append(result)
            writer.write(json.dumps(json_safe(result), allow_nan=False, separators=(",", ":")) + "\n")
            writer.flush()
            os.fsync(writer.fileno())
            if not result["passed"]:
                break
    verdict = {"passed": len(results) == 36 and all(r["passed"] for r in results), "paired_trials": len(results),
               "new_magnitude_nonlinear_key_rows": len(changes), "changed_winners": sum(r["winner_changed"] for r in changes),
               "inference_rerun": False, "fits_unchanged": True, "changes": changes,
               "source_sha256": sha256(source), "replay_generator_sha256": sha256(Path(__file__))}
    pd.DataFrame([b["row"] for r in results for b in r["bundles"]]).to_csv(destination / "new_trial_rows.csv", index=False)
    write_json(destination / "verdict.json", json_safe(verdict))
    require(verdict["passed"], "corrected-pilot-winner-gate")
    return verdict


def main(out, expected_hash, stage):
    require(sha256(DECLARATION) == expected_hash, "approved_SNR_declaration_hash")
    head = json.loads((out / "01_g_head/verdict.json").read_text(encoding="utf-8"))
    require(head["passed"] and head["completed_comparisons"] == 54, "G-head-before-pilot")
    plan_path = out / "inference_plan.json"
    if not plan_path.exists():
        write_json(plan_path, {"predeclaration_sha256": expected_hash, "fractions": FRACTIONS, "sigma_mm": SIGMAS,
                   "repeats": "one sigma0 (-1); three positive (0,1,2)", "pilot_workers": 6, "full_workers": 22,
                   "expected_paired_trials": 4752, "GF1_reused": 162, "new": 4590,
                   "noiseless_numerical_profiles": "verification at sigma0; operational at positive sigma",
                   "checkpoint": "one atomic paired-trial bundle per JSONL line; fsync before progress",
                   "pilot_fit_reuse": True, "runtime_citable": False})
    inputs = [DECLARATION, TENSOR, EVIDENCE / "noise_realizations.npy", ANCHOR / "candidate_records.jsonl",
              ANCHOR / "trial_rows.csv", ANCHOR / "manifest.json", ANCHOR / "gf1_addendum02_summary.json"]
    manifest_path = out / "inference_manifest.json"
    manifest = (json.loads(manifest_path.read_text(encoding="utf-8")) if manifest_path.exists()
                else provenance(inputs, plan_path))
    manifest.update(predeclaration_sha256=expected_hash, evidence_status="approved prospective descriptive",
                    source_sha256={rel(Path(__file__)): sha256(Path(__file__))}, status=f"{stage} running")
    for path, expected in manifest["input_sha256"].items():
        require(sha256(ROOT / path) == expected, "G-anchor-input-hash-still-current", path=path)
    for path in ("scripts/representation_study/candidate_density/stage1.py",
                 "scripts/representation_study/candidate_density/selection.py",
                 "scripts/research_pipeline/nonlinear_estimation.py", "scripts/research_pipeline/packed_comparison.py",
                 "scripts/representation_study/config.py", "scripts/representation_study/probes.py",
                 "scripts/representation_study/arms.py", "scripts/representation_study/noise.py",
                 "forward-model-refined/core/solver.py"):
        manifest["source_sha256"][path] = sha256(ROOT / path)
    write_json(manifest_path, manifest)
    context = study_context()
    all_trials, pilot = grid(context), grid(context, pilot=True)
    require(len(all_trials) == 4752 and len(pilot) == 54, "declared_grid_accounting")
    try:
        if not (out / "02_g_anchor/verdict.json").exists():
            gate = integrity()
            originals = {}
            for d in payloads(ANCHOR / "candidate_records.jsonl"):
                originals.setdefault((d["case_id"], float(d["sigma_mm"]), int(d["replicate"])), []).append(d)
            anchors = [trial for trial in all_trials if is_anchor(trial)]
            require(len(anchors) == len(originals) == 162, "G-anchor-accounting")
            retained_rows = {}
            for row in pd.read_csv(ANCHOR / "trial_rows.csv").to_dict("records"):
                retained_rows.setdefault((row["case_id"], float(row["sigma_mm"]), int(row["replicate"])), {})[row["estimator"]] = row
            anchor_jobs = [(trial, originals[key(trial)], retained_rows[key(trial)]) for trial in anchors]
            results, failed, seconds = run_jobs(anchor_jobs, check_anchor, out / "02_g_anchor/trial_bundles.jsonl", 6, "G-anchor")
            gate.update(passed=failed is None, completed_paired_trials=len(results), failed_trial=failed,
                        wall_seconds_non_citable=seconds)
            write_json(out / "02_g_anchor/verdict.json", json_safe(gate))
            require(gate["passed"], "G-anchor")
        else:
            require(json.loads((out / "02_g_anchor/verdict.json").read_text())["passed"], "G-anchor")
        if stage == "pilot":
            tasks = [trial for trial in pilot if not is_anchor(trial)]
            results, failed, seconds = run_jobs(tasks, evaluate, out / "03_pilot/trial_bundles.jsonl", 6, "pilot")
            rows = pd.DataFrame([b["row"] for result in results for b in result["bundles"]])
            rows.to_csv(out / "03_pilot/new_trial_rows.csv", index=False)
            nonlinear = rows[rows.estimator.eq(METHODS[1])]
            diagnostics = {column: nonlinear[column].describe().to_dict() for column in (
                "worker_method_seconds_non_citable", "candidate_function_evaluations", "bounded_fallbacks",
                "winner_relative_continuity", "n_unacceptable_fits", "n_candidate_verification_failures")}
            verdict = {"passed": failed is None and len(results) == 36 and len(rows) == 72,
                       "new_paired_trials": len(results), "GF1_reused_pilot_paired_trials": 18,
                       "wall_seconds_non_citable": seconds, "nonlinear_diagnostics": diagnostics,
                       "failed_trial": failed, "G-head": head, "workers": 6, "BLAS_threads": 1,
                       "projection_remaining_full_seconds_non_citable":
                       float(nonlinear.worker_method_seconds_non_citable.mean()) * 4554 / 22 if len(nonlinear) else None,
                       "runtime_citable": False}
            write_json(out / "03_pilot/verdict.json", json_safe(verdict))
            require(verdict["passed"], "pilot")
            manifest.update(status="pilot passed; full grid authorised", pilot_verdict=verdict)
        else:
            verdict = json.loads((out / "03_pilot/verdict.json").read_text(encoding="utf-8"))
            require(verdict["passed"], "pilot-before-full")
            manifest["corrected_pilot_key_verdict"] = replay_pilot_keys(out)
            pilot_keys = {key(t) for t in pilot if not is_anchor(t)}
            tasks = [t for t in all_trials if not is_anchor(t) and key(t) not in pilot_keys]
            require(len(tasks) == 4554, "full_incremental_accounting")
            results, failed, seconds = run_jobs(tasks, evaluate, out / "04_full/trial_bundles.jsonl", 22, "full")
            write_json(out / "04_full/verdict.json", json_safe({"passed": failed is None and len(results) == 4554,
                       "completed_new_paired_trials": len(results), "failed_trial": failed,
                       "wall_seconds_non_citable": seconds, "workers": 22, "runtime_citable": False}))
            require(failed is None and len(results) == 4554, "full-grid")
            manifest.update(status="full inference passed; derivation pending")
    except Exception as error:
        manifest.update(status="stopped: gate or execution failure", error_type=type(error).__name__, error=str(error))
        raise
    finally:
        manifest["output_sha256"] = {rel(p): sha256(p) for p in out.rglob("*") if p.is_file()
                                     and p.name not in ("manifest.json", "inference_manifest.json")}
        write_json(manifest_path, json_safe(manifest))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage", choices=("pilot", "full"))
    parser.add_argument("--out", type=Path, default=OUT)
    parser.add_argument("--declaration-sha256", required=True)
    args = parser.parse_args()
    main(args.out.resolve(), args.declaration_sha256, args.stage)
