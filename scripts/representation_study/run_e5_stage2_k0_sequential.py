"""Remeasure the first three E5 k=0 nonlinear trials sequentially.

This is an additive Stage 2 orchestration wrapper around the unchanged Stage 1
worker. It preserves the 45-minute cap and estimator settings while recording
wall-clock timestamps, system CPU samples, and competing experiment processes.
"""
from __future__ import annotations

import json
import multiprocessing as mp
import os
import sys
import time
from datetime import datetime
from pathlib import Path

import psutil

ROOT = Path(__file__).resolve().parents[2]
SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

import build_e5_1f_nonlinear as stage1  # noqa: E402

OUTPUT_DIR = ROOT / "results" / "representation" / "e5_stage2_20260916"
SOURCE_TRIALS = (
    ROOT
    / "results"
    / "representation"
    / "e5_20260915"
    / "1F_nonlinear"
    / "k0_trials.jsonl"
)
TRIALS_PATH = OUTPUT_DIR / "k0_nonlinear_sequential.jsonl"
SUMMARY_PATH = OUTPUT_DIR / "k0_nonlinear_sequential_summary.json"
RUN_LOG_PATH = OUTPUT_DIR / "k0_nonlinear_sequential_run.log"
POLL_SECONDS = 60.0
EXTERNAL_LOAD_THRESHOLD_PERCENT = 25.0


def now_local() -> str:
    return datetime.now().astimezone().isoformat(timespec="microseconds")


def read_first_three_locations() -> list[str]:
    rows = [
        json.loads(line)
        for line in SOURCE_TRIALS.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    locations = [str(row["location"]) for row in rows[:3]]
    if locations != ["PN0399", "PN0048", "PN0609"]:
        raise RuntimeError(f"Unexpected original k=0 trial order: {locations}")
    return locations


def ancestor_pids() -> set[int]:
    pids = {os.getpid()}
    process = psutil.Process()
    while process.ppid():
        pids.add(process.ppid())
        try:
            process = process.parent()
        except (psutil.NoSuchProcess, psutil.AccessDenied):
            break
        if process is None:
            break
    return pids


def process_record(process: psutil.Process) -> dict:
    try:
        return {
            "pid": process.pid,
            "ppid": process.ppid(),
            "name": process.name(),
            "command_line": process.cmdline(),
        }
    except (psutil.NoSuchProcess, psutil.AccessDenied, psutil.ZombieProcess):
        return {"pid": process.pid, "unavailable": True}


def is_python_experiment(record: dict) -> bool:
    name = str(record.get("name", "")).lower()
    command = " ".join(str(part) for part in record.get("command_line", [])).lower()
    if "python" not in name:
        return False
    experiment_markers = (
        "representation_study",
        "run_e5",
        "build_e5",
        "run_point_estimation",
        "run_phase",
        "benchmark",
    )
    return "p4p" in command and any(marker in command for marker in experiment_markers)


def python_process_inventory(excluded_pids: set[int]) -> tuple[list[dict], list[dict]]:
    inventory = []
    experiments = []
    for process in psutil.process_iter():
        record = process_record(process)
        if "python" not in str(record.get("name", "")).lower():
            continue
        inventory.append(record)
        if process.pid not in excluded_pids and is_python_experiment(record):
            experiments.append(record)
    return inventory, experiments


def append_jsonl(path: Path, row: dict) -> None:
    with path.open("a", encoding="utf-8", newline="\n") as handle:
        handle.write(json.dumps(row, sort_keys=False) + "\n")


def write_log(message: str) -> None:
    line = f"{now_local()} {message}"
    print(line, flush=True)
    with RUN_LOG_PATH.open("a", encoding="utf-8", newline="\n") as handle:
        handle.write(line + "\n")


def sample_cpu(excluded_pids: set[int]) -> dict:
    inventory, experiments = python_process_inventory(excluded_pids)
    return {
        "timestamp": now_local(),
        "system_cpu_percent": float(psutil.cpu_percent(interval=0.2)),
        "logical_cpu_count": psutil.cpu_count(logical=True),
        "external_python_experiment_processes": experiments,
        "python_process_count": len(inventory),
    }


def run_trial(location: str) -> dict:
    context = mp.get_context("spawn")
    shared_counter = context.Value("i", 0)
    result_queue = context.Queue()
    process = context.Process(
        target=stage1._worker,
        args=(0, location, shared_counter, result_queue),
    )
    start_timestamp = now_local()
    started = time.perf_counter()
    process.start()
    write_log(f"started location={location} worker_pid={process.pid}")

    allowed_pids = ancestor_pids() | {process.pid}
    cpu_samples = [sample_cpu(allowed_pids)]
    timed_out = False
    while process.is_alive():
        elapsed = time.perf_counter() - started
        remaining = stage1.TRIAL_TIMEOUT_SECONDS - elapsed
        if remaining <= 0:
            timed_out = True
            break
        process.join(min(POLL_SECONDS, remaining))
        if process.is_alive():
            cpu_samples.append(sample_cpu(allowed_pids))

    elapsed = time.perf_counter() - started
    if timed_out or process.is_alive():
        process.terminate()
        process.join(10)
        result = {
            "location": location,
            "status": "retained_failure_timeout",
            "elapsed_seconds": elapsed,
            "n_hydraulic_evaluations_reached": int(shared_counter.value),
            "timeout_seconds": stage1.TRIAL_TIMEOUT_SECONDS,
        }
    else:
        try:
            result = result_queue.get(timeout=5)
        except Exception as error:  # noqa: BLE001 - preserve failure evidence
            result = {
                "location": location,
                "status": "retained_failure_no_result",
                "elapsed_seconds": elapsed,
                "n_hydraulic_evaluations_reached": int(shared_counter.value),
                "exit_code": process.exitcode,
                "error": f"{type(error).__name__}: {error}",
            }
        else:
            result["location"] = location
            result["elapsed_seconds_wallclock"] = elapsed

    cpu_samples.append(sample_cpu(allowed_pids))
    result["trial_started_at"] = start_timestamp
    result["trial_ended_at"] = now_local()
    result["worker_exit_code"] = process.exitcode
    result["cpu_samples"] = cpu_samples
    write_log(
        f"finished location={location} status={result['status']} "
        f"wall_seconds={elapsed:.3f} evaluations="
        f"{result.get('n_hydraulic_evaluations', result.get('n_hydraulic_evaluations_reached'))}"
    )
    return result


def classify_outcome(rows: list[dict], precheck: dict) -> tuple[str, dict]:
    samples = [sample for row in rows for sample in row["cpu_samples"]]
    competing = [
        process
        for sample in samples
        for process in sample["external_python_experiment_processes"]
    ]
    high_load_samples = [
        sample
        for sample in samples
        if sample["system_cpu_percent"] >= EXTERNAL_LOAD_THRESHOLD_PERCENT
    ]
    clean = not precheck["other_python_experiment_processes"] and not competing
    clean = clean and len(high_load_samples) < 2
    statuses = [row["status"] for row in rows]
    if any(status in {"error", "retained_failure_no_result"} for status in statuses):
        outcome = "ABORTED_CRASH"
    elif not clean:
        outcome = "NOT_CLEAN"
    elif all(status == "retained_failure_timeout" for status in statuses):
        outcome = "ALL_TIMEOUT_CLEAN"
    else:
        outcome = "SOME_COMPLETE_CLEAN"
    return outcome, {
        "clean_conditions": clean,
        "external_experiment_process_observations": competing,
        "external_load_threshold_percent": EXTERNAL_LOAD_THRESHOLD_PERCENT,
        "high_load_sample_count": len(high_load_samples),
        "high_load_rule": (
            "Two or more one-minute samples at or above 25% total CPU are "
            "treated as external load; one isolated sample is retained but not decisive."
        ),
    }


def repair_summary_labels() -> None:
    """Refresh derived timing labels without rerunning any measurement."""
    summary = json.loads(SUMMARY_PATH.read_text(encoding="utf-8"))
    rows = [
        json.loads(line)
        for line in TRIALS_PATH.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    by_location = {row["location"]: row for row in rows}
    for trial in summary["trials"]:
        row = by_location[trial["location"]]
        trial["estimator_internal_seconds"] = (
            row.get("elapsed_seconds") if row["status"] == "completed" else None
        )
        trial["wall_seconds"] = row.get(
            "elapsed_seconds_wallclock",
            row.get("elapsed_seconds"),
        )
    summary["summary_label_correction"] = (
        "Postprocessed from the retained JSONL only: estimator-internal time is "
        "unavailable for a killed timeout and is therefore null; wall time remains "
        "the parent-observed elapsed value. No trial was rerun."
    )
    SUMMARY_PATH.write_text(
        json.dumps(summary, indent=2) + "\n",
        encoding="utf-8",
        newline="\n",
    )


def main() -> None:
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    for path in (TRIALS_PATH, SUMMARY_PATH, RUN_LOG_PATH):
        if path.exists():
            raise FileExistsError(f"Refusing to rerun over existing Stage 2 output: {path}")

    locations = read_first_three_locations()
    excluded = ancestor_pids()
    inventory, experiments = python_process_inventory(excluded)
    precheck = {
        "timestamp": now_local(),
        "python_processes": inventory,
        "other_python_experiment_processes": experiments,
        "confirmed_no_other_python_experiment_processes": not experiments,
    }
    if experiments:
        payload = {
            "outcome_classification": "NOT_CLEAN",
            "reason": "Another Python experiment process was present before measurement.",
            "precheck": precheck,
            "trials": [],
        }
        SUMMARY_PATH.write_text(
            json.dumps(payload, indent=2) + "\n",
            encoding="utf-8",
            newline="\n",
        )
        raise RuntimeError(payload["reason"])

    write_log(f"precheck passed; selected_locations={locations}")
    rows = []
    for location in locations:
        row = run_trial(location)
        append_jsonl(TRIALS_PATH, row)
        rows.append(row)
        if row["status"] in {"error", "retained_failure_no_result"}:
            write_log("crash/no-result abort rule fired; stopping remaining trials")
            break

    outcome, cleanliness = classify_outcome(rows, precheck)
    summary = {
        "source_stage1_trials": str(SOURCE_TRIALS.relative_to(ROOT)).replace("\\", "/"),
        "selection_rule": "First 3 k=0 trials in original 1F-b manifest order.",
        "selected_locations": locations,
        "execution": "Strictly sequential, one trial subprocess at a time.",
        "timeout_seconds_per_trial": stage1.TRIAL_TIMEOUT_SECONDS,
        "estimator_configuration": {
            "k": 0,
            "noise_sigma": 0.0,
            "state": stage1.STATE,
            "magnitude_fraction": stage1.FRACTION,
            "epsilon": stage1.EPSILON,
            "finite_difference_method": stage1.FD_METHOD,
            "worker": "build_e5_1f_nonlinear._worker (unchanged)",
        },
        "precheck": precheck,
        "cleanliness": cleanliness,
        "outcome_classification": outcome,
        "outcome_definitions": {
            "ALL_TIMEOUT_CLEAN": (
                "All 3 time out under clean conditions; Claim 3 evidence at k=0 is "
                "confirmed on uncontended measurement."
            ),
            "SOME_COMPLETE_CLEAN": (
                "At least one completes under clean conditions; Claim 3 must be "
                "reworded from intractability to relative cost."
            ),
            "NOT_CLEAN": "External workload appeared or CPU samples show external load.",
        },
        "trials": [
            {
                "location": row["location"],
                "status": row["status"],
                "estimator_internal_seconds": (
                    row.get("elapsed_seconds")
                    if row["status"] == "completed"
                    else None
                ),
                "wall_seconds": row.get(
                    "elapsed_seconds_wallclock",
                    row.get("elapsed_seconds"),
                ),
                "hydraulic_evaluations": row.get(
                    "n_hydraulic_evaluations",
                    row.get("n_hydraulic_evaluations_reached"),
                ),
                "predicted_location": row.get("predicted_location"),
                "q_hat": row.get("q_hat"),
                "true_magnitude_m3s": row.get("true_magnitude_m3s"),
                "trial_started_at": row["trial_started_at"],
                "trial_ended_at": row["trial_ended_at"],
                "cpu_sample_count": len(row["cpu_samples"]),
            }
            for row in rows
        ],
    }
    SUMMARY_PATH.write_text(
        json.dumps(summary, indent=2) + "\n",
        encoding="utf-8",
        newline="\n",
    )
    write_log(f"outcome_classification={outcome}")


if __name__ == "__main__":
    if "--repair-summary-labels" in sys.argv:
        repair_summary_labels()
    else:
        main()
