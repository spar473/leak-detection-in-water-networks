"""Stage 1F-b, parallelized: run all remaining trials concurrently instead of
one at a time.

Same worker, same per-trial semantics, same output files as
build_e5_1f_nonlinear.py (resumable, 45-min per-trial cap, retained failures
recorded with elapsed time and n_hydraulic_evaluations reached) - this script
only changes the ORCHESTRATION from sequential to concurrent, so it can be
run instead of, or after interrupting, the sequential runner without losing
any already-completed trial.

Each trial is single-threaded Python/scipy on a small network, so the real
lever is running many trials at once across CPU cores, not per-trial
speed. BLAS thread counts are pinned to 1 per worker up front so N concurrent
workers don't oversubscribe the machine's cores fighting each other.
"""
import os

for _var in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS"):
    os.environ[_var] = "1"

import multiprocessing as mp  # noqa: E402
import sys  # noqa: E402
import time  # noqa: E402
from pathlib import Path  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parent))
import build_e5_1f_nonlinear as base  # noqa: E402

MAX_CONCURRENT = 24  # 28 cores available; leave headroom for the OS/orchestrator
POLL_SECONDS = 5


def build_pending():
    candidate_ids_9 = base._load_candidate_ids_9()
    pending = []
    for rung in base.RUNGS:
        k, target = rung["k"], rung["target"]
        out_path = base.OUTPUT_DIR / f"k{k}_trials.jsonl"
        done = base.load_completed(out_path)
        for location in candidate_ids_9:
            if location not in done:
                pending.append({"k": k, "target": target, "location": location, "out_path": out_path})
    return pending


def main() -> None:
    base.OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    pending = build_pending()
    print(f"{len(pending)} trials remaining across all rungs; running up to {MAX_CONCURRENT} concurrently", flush=True)
    if not pending:
        print("nothing to do", flush=True)
        return

    ctx = mp.get_context("spawn")
    pending_iter = iter(pending)
    active: dict = {}

    def launch_next() -> bool:
        task = next(pending_iter, None)
        if task is None:
            return False
        shared_counter = ctx.Value("i", 0)
        result_queue = ctx.Queue()
        process = ctx.Process(target=base._worker, args=(task["k"], task["location"], shared_counter, result_queue))
        process.start()
        active[process] = {**task, "counter": shared_counter, "queue": result_queue, "start": time.perf_counter()}
        print(f"  launched k={task['k']} (target {task['target']}) {task['location']}", flush=True)
        return True

    for _ in range(MAX_CONCURRENT):
        if not launch_next():
            break

    while active:
        time.sleep(POLL_SECONDS)
        finished = []
        for process, info in list(active.items()):
            elapsed = time.perf_counter() - info["start"]
            if not process.is_alive():
                finished.append((process, info, elapsed, False))
            elif elapsed > base.TRIAL_TIMEOUT_SECONDS:
                process.terminate()
                process.join(10)
                finished.append((process, info, elapsed, True))

        for process, info, elapsed, timed_out in finished:
            del active[process]
            if timed_out:
                result = {
                    "location": info["location"], "status": "retained_failure_timeout",
                    "elapsed_seconds": elapsed,
                    "n_hydraulic_evaluations_reached": int(info["counter"].value),
                    "timeout_seconds": base.TRIAL_TIMEOUT_SECONDS,
                }
            else:
                try:
                    result = info["queue"].get(timeout=5)
                    result["location"] = info["location"]
                    result["elapsed_seconds_wallclock"] = elapsed
                except Exception:  # noqa: BLE001 - process ended without a usable result
                    result = {
                        "location": info["location"], "status": "retained_failure_no_result",
                        "elapsed_seconds": elapsed,
                        "n_hydraulic_evaluations_reached": int(info["counter"].value),
                        "exit_code": process.exitcode,
                    }
            base.append_result(info["out_path"], result)
            print(f"  -> k={info['k']} {info['location']}: status={result.get('status')} elapsed={elapsed:.1f}s "
                  f"n_hyd_eval={result.get('n_hydraulic_evaluations', result.get('n_hydraulic_evaluations_reached'))} "
                  f"(active={len(active)}, remaining_to_launch>=0)", flush=True)
            launch_next()

    print("all remaining trials finished", flush=True)

    all_summaries = []
    for rung in base.RUNGS:
        k, target = rung["k"], rung["target"]
        out_path = base.OUTPUT_DIR / f"k{k}_trials.jsonl"
        if not out_path.exists():
            continue
        import json
        import numpy as np
        rows = [json.loads(line) for line in out_path.read_text(encoding="utf-8").splitlines() if line.strip()]
        completed = [r for r in rows if r.get("status") == "completed"]
        timed_out = [r for r in rows if r.get("status", "").startswith("retained_failure")]
        summary = {
            "target": target, "k": k,
            "trials_completed": len(completed), "trials_timed_out_or_failed": len(timed_out),
            "mean_wall_clock_completed_seconds": float(np.mean([r["elapsed_seconds"] for r in completed])) if completed else None,
            "total_wall_clock_seconds": float(sum(r.get("elapsed_seconds", r.get("elapsed_seconds_wallclock", 0)) for r in rows)),
            "mean_n_hydraulic_evaluations_completed": float(np.mean([r["n_hydraulic_evaluations"] for r in completed])) if completed else None,
            "location_equivalence_top1_over_completed": float(np.mean([r["exact_location_correct"] for r in completed])) if completed else None,
            "top3_recall_over_completed": float(np.mean([r["top3_correct"] for r in completed])) if completed else None,
            "denominator_note": "9 declared trials; timed-out/failed trials are visible in trials_timed_out_or_failed and are NOT imputed into the accuracy metrics above, which are computed over completed trials only",
        }
        all_summaries.append(summary)
        print(f"  rung k={k} summary: {summary}", flush=True)

    import json
    (base.OUTPUT_DIR / "1F_nonlinear_summary.json").write_text(
        json.dumps({"rungs": all_summaries}, indent=2, sort_keys=False) + "\n", encoding="utf-8", newline="\n"
    )


if __name__ == "__main__":
    main()
