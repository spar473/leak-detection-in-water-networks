"""Clean, unattended, no-timeout run of all 9 nonlinear one-sparse trials at
ONE declared rung, selected with --k.

Rung-generalised sibling of ``run_k0_parent_clean.py``, which is left byte-for-
byte unchanged because its sha256 is recorded in the retained k=0 manifest.
The ONLY differences are orchestration: rung targeting (--k), per-rung output
directory and JSONL naming, and a manifest that records the OBSERVED BLAS
thread environment instead of the value of the defective --pin-blas flag.
No solver, optimiser or estimator code is touched, and neither deferred defect
(--pin-blas being a no-op, the pre-registration gate counting its own output
directory) is fixed here.

This is an ORCHESTRATION wrapper only. It imports
``build_e5_1f_nonlinear._worker`` unchanged and does not touch the hydraulic
solver, the optimiser, or the estimator. The point of this run is to measure the
current implementation honestly, not a faster one.

Differences from ``run_e5_stage2_k0_sequential.py``:

* **No timeout.** The Stage 1 diagnostic showed the 45-minute cap was the only
  thing standing between these trials and completion; there is no cap here and
  no wall-clock kill path. Progress is logged every ``POLL_SECONDS`` instead.
* **All 9 locations**, in declared manifest order, not the first 3.
* **Per-trial cleanliness**, not one pooled verdict for the whole run. The
  Stage 2 (2026-09-16) classifier pooled CPU samples across all three trials and
  stamped NOT_CLEAN on the run, which made two demonstrably clean measurements
  (PN0399 at ~1 core, PN0048 at ~1 core) inherit PN0609's external-load
  contamination. Each trial is now judged on its own samples.
* **New timestamped output directory.** Never writes into
  ``e5_20260915/``, ``e5_stage2_20260916/``, or any retained evidence package.
* **Resumable.** A trial already present in the JSONL is skipped, so an
  interrupted run keeps everything that completed.

Run (BLAS must be pinned in the launching shell; --pin-blas does NOT do it):
    .venv/Scripts/python.exe scripts/representation_study/run_rung_nonlinear_clean.py --k 209

Environment: the benchmark-reproduction environment (``requirements-lock.txt``:
numpy 2.0.0 / scipy 1.14.0 on CPython 3.12.x). The repo's ``.venv`` matches this
lock exactly; the system Python on PATH does NOT (numpy 2.5.1 / scipy 1.18.1)
and must not be used for a runtime claim. The runner refuses to start if the
pinned numerical packages do not match.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import multiprocessing as mp
import os
import platform
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

import numpy as np
import psutil
import scipy

ROOT = Path(__file__).resolve().parents[2]
SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))
for _extra in (ROOT / "scripts", ROOT / "forward-model-refined"):
    if str(_extra) not in sys.path:
        sys.path.insert(0, str(_extra))

import build_e5_1f_nonlinear as stage1  # noqa: E402

from representation_study.config import CONFIG  # noqa: E402

# Rung targeting. Populated by main() from --k; the node counts are the
# declared RUNGS of build_e5_rungs.RUNGS and are not recomputed here.
RUNGS = {0: 770, 209: 561, 312: 466, 413: 370, 512: 275, 610: 179}
K: int | None = None
TARGET_NODES: int | None = None
POLL_SECONDS = 60.0
EXTERNAL_LOAD_THRESHOLD_PERCENT = 25.0

# Pinned numerical stack required for a runtime claim (requirements-lock.txt).
REQUIRED_NUMPY = "2.0.0"
REQUIRED_SCIPY = "1.14.0"

PREDECLARATION_PATH = ROOT / "docs" / "STAGE1_PREDECLARATION.md"
CANDIDATE_RECORDS_PATH = stage1.CANDIDATE_RECORDS_PATH


def now_local() -> str:
    return datetime.now().astimezone().isoformat(timespec="microseconds")


def sha256_file(path: Path) -> str | None:
    if not path.exists():
        return None
    return hashlib.sha256(path.read_bytes()).hexdigest()


def git(*args: str) -> str | None:
    try:
        return subprocess.run(
            ["git", *args], cwd=ROOT, capture_output=True, text=True, check=True
        ).stdout.strip()
    except Exception:  # noqa: BLE001 - provenance is best-effort, never fatal
        return None


# ---------------------------------------------------------------------------
# process / load observation
# ---------------------------------------------------------------------------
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
    markers = (
        "representation_study", "run_e5", "build_e5", "run_k0_parent_clean",
        "run_point_estimation", "run_phase", "benchmark",
    )
    return "p4p" in command and any(marker in command for marker in markers)


def python_process_inventory(excluded: set[int]) -> tuple[list[dict], list[dict]]:
    inventory, experiments = [], []
    for process in psutil.process_iter():
        record = process_record(process)
        if "python" not in str(record.get("name", "")).lower():
            continue
        inventory.append(record)
        if process.pid not in excluded and is_python_experiment(record):
            experiments.append(record)
    return inventory, experiments


def sample_cpu(excluded: set[int]) -> dict:
    inventory, experiments = python_process_inventory(excluded)
    return {
        "timestamp": now_local(),
        "system_cpu_percent": float(psutil.cpu_percent(interval=0.2)),
        "logical_cpu_count": psutil.cpu_count(logical=True),
        "external_python_experiment_processes": experiments,
        "python_process_count": len(inventory),
    }


def classify_trial(samples: list[dict]) -> dict:
    """Judge ONE trial on its own samples. No pooling across trials."""
    competing = [
        process
        for sample in samples
        for process in sample["external_python_experiment_processes"]
    ]
    high = [
        sample for sample in samples
        if sample["system_cpu_percent"] >= EXTERNAL_LOAD_THRESHOLD_PERCENT
    ]
    clean = not competing and len(high) < 2
    return {
        "clean": bool(clean),
        "external_experiment_process_observations": competing,
        "high_load_sample_count": len(high),
        "sample_count": len(samples),
        "max_system_cpu_percent": max(
            (s["system_cpu_percent"] for s in samples), default=None
        ),
        "threshold_percent": EXTERNAL_LOAD_THRESHOLD_PERCENT,
        "rule": (
            "Two or more samples at or above 25% total CPU are treated as external "
            "load for THIS trial; one isolated sample is retained but not decisive. "
            "A single-threaded worker on this 28-core machine sits near 3.6%."
        ),
    }


# ---------------------------------------------------------------------------
# one trial, no timeout
# ---------------------------------------------------------------------------
def run_trial(location: str, log) -> dict:
    context = mp.get_context("spawn")
    shared_counter = context.Value("i", 0)
    result_queue = context.Queue()
    process = context.Process(
        target=stage1._worker, args=(K, location, shared_counter, result_queue)
    )
    started_at = now_local()
    started = time.perf_counter()
    process.start()
    log(f"started location={location} worker_pid={process.pid} (NO TIMEOUT)")

    allowed = ancestor_pids() | {process.pid}
    samples = [sample_cpu(allowed)]
    last_counter = 0
    while process.is_alive():
        process.join(POLL_SECONDS)
        if process.is_alive():
            samples.append(sample_cpu(allowed))
            current = int(shared_counter.value)
            elapsed = time.perf_counter() - started
            log(
                f"  progress location={location} elapsed={elapsed:.0f}s "
                f"solver_calls={current} (+{current - last_counter} since last poll)"
            )
            last_counter = current

    elapsed = time.perf_counter() - started
    try:
        result = result_queue.get(timeout=10)
    except Exception as error:  # noqa: BLE001 - preserve failure evidence
        result = {
            "status": "retained_failure_no_result",
            "error": f"{type(error).__name__}: {error}",
            "exit_code": process.exitcode,
        }
    result["location"] = location
    result["elapsed_seconds_wallclock"] = elapsed
    result["solver_calls_total_reached"] = int(shared_counter.value)
    samples.append(sample_cpu(allowed))
    result["trial_started_at"] = started_at
    result["trial_ended_at"] = now_local()
    result["worker_exit_code"] = process.exitcode
    result["cpu_samples"] = samples
    result["cleanliness"] = classify_trial(samples)
    result["timeout_seconds"] = None
    result["counter_semantics"] = (
        "solver_calls_total_reached counts EVERY HydraulicSolver.solve call "
        "(including full_heads' presolve retry, the per-fit final verification "
        "solve, and discarded refit attempts). n_hydraulic_evaluations counts "
        "residual() calls over KEPT fits only. They are different quantities and "
        "must not be compared to each other."
    )
    log(
        f"finished location={location} status={result.get('status')} "
        f"wall={elapsed:.1f}s evals={result.get('n_hydraulic_evaluations')} "
        f"solver_calls={result['solver_calls_total_reached']} "
        f"clean={result['cleanliness']['clean']}"
    )
    return result


# ---------------------------------------------------------------------------
def build_provenance(output_dir: Path, pinned_blas: bool) -> dict:
    return {
        "generated_at": now_local(),
        "run_scope": {
            "cell": (
                f"E5 Stage 1F-b nonlinear spot-check, k={K} "
                f"({TARGET_NODES}-node) rung ONLY"
            ),
            "k": K,
            "target_nodes": TARGET_NODES,
            "locations": list(CONFIG.candidate_ids),
            "n_trials": len(CONFIG.candidate_ids),
            "state": stage1.STATE,
            "magnitude_fraction": stage1.FRACTION,
            "noise_sigma": 0.0,
            "not_in_scope": (
                "The 243-trial locked evaluation partition is untouched. This is a "
                f"one-off diagnostic/production run for the k={K} cell only."
            ),
        },
        "execution": {
            "mode": "strictly sequential, one trial subprocess at a time",
            "timeout_seconds_per_trial": None,
            "timeout_note": (
                "No cap. The 45-minute cap in build_e5_1f_nonlinear."
                "TRIAL_TIMEOUT_SECONDS is deliberately not applied here."
            ),
            "poll_seconds": POLL_SECONDS,
            "blas_threads_pinned": observed_blas_pinned(),
            "blas_thread_env_observed": blas_env_observed(),
            "pin_blas_flag_passed": pinned_blas,
            "blas_note": (
                "blas_threads_pinned reports the ACTUAL thread environment of this "
                "process, read from os.environ at manifest time - not the --pin-blas "
                "flag. The flag is a known no-op (it registers in argparse but never "
                "sets the thread variables); it is recorded separately as "
                "pin_blas_flag_passed and must not be used to infer thread policy. "
                "This run pins BLAS to 1 thread via shell environment variables, "
                "matching the clean k=0 parent run of 2026-09-19."
            ),
        },
        "estimator_configuration": {
            "worker": "build_e5_1f_nonlinear._worker (unchanged, imported)",
            "epsilon": stage1.EPSILON,
            "finite_difference_method": stage1.FD_METHOD,
            "solver_profile": "operational",
            "tolerance": CONFIG.operational.tolerance,
            "root_tolerance": CONFIG.operational.root_tolerance,
            "max_magnitude_fraction": CONFIG.max_magnitude_fraction,
            "nonlinear_tie_tolerance": CONFIG.nonlinear_tie_tolerance,
        },
        "seeds": {
            "study_seed": CONFIG.study_seed,
            "linear_tie_seed": CONFIG.linear_tie_seed,
            "packed_seed": CONFIG.packed_seed,
            "note": (
                "This cell is noiseless and the estimator is deterministic given the "
                "network and observation; seeds are recorded for completeness."
            ),
        },
        "source": {
            "head": git("rev-parse", "HEAD"),
            "branch": git("rev-parse", "--abbrev-ref", "HEAD"),
            "status_porcelain": git("status", "--porcelain"),
        },
        "environment": {
            "python": platform.python_version(),
            "python_implementation": platform.python_implementation(),
            "executable": sys.executable,
            "numpy": np.__version__,
            "scipy": scipy.__version__,
            "platform": platform.platform(),
            "logical_cpu_count": psutil.cpu_count(logical=True),
            "physical_cpu_count": psutil.cpu_count(logical=False),
            "lock_file": "requirements-lock.txt",
        },
        "predeclaration": {
            "path": str(PREDECLARATION_PATH.relative_to(ROOT)).replace("\\", "/"),
            "sha256": sha256_file(PREDECLARATION_PATH),
            "config_declared_sha256": CONFIG.predeclaration_sha256,
        },
        "input_artefacts": {
            "leak_candidate_records.csv": sha256_file(CANDIDATE_RECORDS_PATH),
        },
        "script_sha256": sha256_file(Path(__file__)),
        "worker_script_sha256": sha256_file(
            SCRIPT_DIR / "build_e5_1f_nonlinear.py"
        ),
        "denominator_rule": (
            "All 9 declared trials are retained. A non-converging or failed trial "
            "stays in the denominator and is never dropped or imputed."
        ),
    }


BLAS_THREAD_VARS = (
    "OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS",
    "NUMEXPR_NUM_THREADS", "VECLIB_MAXIMUM_THREADS",
)


def blas_env_observed() -> dict:
    """The thread variables as they actually are in this process."""
    return {var: os.environ.get(var) for var in BLAS_THREAD_VARS}


def observed_blas_pinned() -> bool:
    """True only if every thread variable is explicitly set to 1."""
    return all(os.environ.get(var) == "1" for var in BLAS_THREAD_VARS)


def check_environment(force: bool) -> None:
    problems = []
    if np.__version__ != REQUIRED_NUMPY:
        problems.append(f"numpy {np.__version__} != {REQUIRED_NUMPY}")
    if scipy.__version__ != REQUIRED_SCIPY:
        problems.append(f"scipy {scipy.__version__} != {REQUIRED_SCIPY}")
    if not problems:
        return
    message = (
        "Environment does not match requirements-lock.txt: "
        + "; ".join(problems)
        + ". This is a runtime claim; use .venv/Scripts/python.exe. "
        "Pass --force-environment only if you intend to record the mismatch."
    )
    if force:
        print(f"WARNING: {message}", flush=True)
    else:
        raise SystemExit(message)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--k", type=int, required=True, choices=sorted(RUNGS),
        help="Exact-reduction prefix length identifying the rung (see RUNGS).",
    )
    parser.add_argument(
        "--output-dir", type=Path, default=None,
        help="Defaults to results/representation/rung<nodes>_nonlinear_clean_<date>/",
    )
    parser.add_argument("--pin-blas", action="store_true",
                        help="Compatibility no-op; set BLAS thread variables in the launching shell.")
    parser.add_argument("--force-environment", action="store_true")
    parser.add_argument("--allow-dirty", action="store_true",
                        help="Proceed without a clean pre-registration commit.")
    args = parser.parse_args()

    global K, TARGET_NODES
    K = int(args.k)
    TARGET_NODES = RUNGS[K]

    check_environment(args.force_environment)

    output_dir = args.output_dir or (
        ROOT / "results" / "representation"
        / f"rung{TARGET_NODES}_nonlinear_clean_{datetime.now().astimezone():%Y%m%d}"
    )
    output_dir.mkdir(parents=True, exist_ok=True)
    trials_path = output_dir / f"k{K}_trials.jsonl"
    manifest_path = output_dir / "manifest.json"
    summary_path = output_dir / "summary.json"
    log_path = output_dir / "run.log"

    def log(message: str) -> None:
        line = f"{now_local()} {message}"
        print(line, flush=True)
        with log_path.open("a", encoding="utf-8", newline="\n") as handle:
            handle.write(line + "\n")

    # --- pre-registration gate -------------------------------------------
    dirty = git("status", "--porcelain")
    if dirty and not args.allow_dirty:
        raise SystemExit(
            "Working tree is not clean. The run config must be committed as the "
            "pre-registration record BEFORE this run starts.\n"
            f"Uncommitted:\n{dirty}\n"
            "Commit, then re-run. (--allow-dirty records the dirty state instead.)"
        )

    manifest = build_provenance(output_dir, pinned_blas=args.pin_blas)
    manifest_path.write_text(
        json.dumps(manifest, indent=2) + "\n", encoding="utf-8", newline="\n"
    )

    # --- isolation precheck ----------------------------------------------
    excluded = ancestor_pids()
    inventory, experiments = python_process_inventory(excluded)
    if experiments:
        raise SystemExit(
            "Another Python experiment process is running; refusing to start a "
            f"runtime measurement. Found: {experiments}"
        )
    log(f"precheck passed; {len(inventory)} python processes, none experimental")
    log(f"output_dir={output_dir}")
    log(f"env python={platform.python_version()} numpy={np.__version__} "
        f"scipy={scipy.__version__} blas_pinned={observed_blas_pinned()} "
        f"(observed env, not the --pin-blas flag) k={K} nodes={TARGET_NODES}")

    done = stage1.load_completed(trials_path)
    if done:
        log(f"resuming; {len(done)}/9 already recorded: {sorted(done)}")

    for location in CONFIG.candidate_ids:
        if location in done:
            log(f"skip {location} (already recorded)")
            continue
        row = run_trial(location, log)
        stage1.append_result(trials_path, row)

    # --- summary ----------------------------------------------------------
    rows = [
        json.loads(line)
        for line in trials_path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    completed = [r for r in rows if r.get("status") == "completed"]
    summary = {
        "manifest": "manifest.json",
        "n_declared": len(CONFIG.candidate_ids),
        "n_recorded": len(rows),
        "n_completed": len(completed),
        "n_failed_retained": len(rows) - len(completed),
        "all_trials_clean": all(r["cleanliness"]["clean"] for r in rows),
        "mean_estimator_internal_seconds_completed": (
            float(np.mean([r["elapsed_seconds"] for r in completed]))
            if completed else None
        ),
        "mean_wallclock_seconds_completed": (
            float(np.mean([r["elapsed_seconds_wallclock"] for r in completed]))
            if completed else None
        ),
        "total_wallclock_seconds": float(
            sum(r.get("elapsed_seconds_wallclock", 0.0) for r in rows)
        ),
        "location_equivalence_top1_over_completed": (
            float(np.mean([r["exact_location_correct"] for r in completed]))
            if completed else None
        ),
        "top3_recall_over_completed": (
            float(np.mean([r["top3_correct"] for r in completed]))
            if completed else None
        ),
        "denominator_note": manifest["denominator_rule"],
        "trials": [
            {
                "location": r["location"],
                "status": r.get("status"),
                "estimator_internal_seconds": r.get("elapsed_seconds"),
                "wallclock_seconds": r.get("elapsed_seconds_wallclock"),
                "n_hydraulic_evaluations_kept_fits": r.get("n_hydraulic_evaluations"),
                "solver_calls_total_reached": r.get("solver_calls_total_reached"),
                "n_unacceptable_fits": r.get("n_unacceptable_fits"),
                "predicted_location": r.get("predicted_location"),
                "exact_location_correct": r.get("exact_location_correct"),
                "q_hat": r.get("q_hat"),
                "true_magnitude_m3s": r.get("true_magnitude_m3s"),
                "clean": r["cleanliness"]["clean"],
                "max_system_cpu_percent": r["cleanliness"]["max_system_cpu_percent"],
                "trial_started_at": r["trial_started_at"],
                "trial_ended_at": r["trial_ended_at"],
            }
            for r in rows
        ],
    }
    summary_path.write_text(
        json.dumps(summary, indent=2) + "\n", encoding="utf-8", newline="\n"
    )
    log(f"wrote summary: {len(completed)}/{len(rows)} completed, "
        f"all_clean={summary['all_trials_clean']}")


if __name__ == "__main__":
    main()
