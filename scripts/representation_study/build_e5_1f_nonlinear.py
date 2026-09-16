"""Stage 1F-b — E5 nonlinear spot-check, all six rungs, run unattended.

9 declared trials per rung: noiseless, 9 locations x magnitude 0.10 x
state 114. Operational tolerance (1e-6 / 1e-12), unchanged from production.

Runs rungs in ascending node-count order (cheapest first) so a partial run
still yields most of the ladder. Each trial runs in its own subprocess with
a hard 45-minute wall-clock cap; on timeout the subprocess is terminated and
the trial is recorded as a RETAINED FAILURE with elapsed time and the
n_hydraulic_evaluations reached (sampled via a shared counter updated after
every solver call, so a killed trial still reports a real progress number,
not a guess). No retry, no tolerance change, no case substitution.

Resumable: each rung's trials are appended to a .jsonl file as they finish;
on restart, any trial already present (success or retained failure) for a
given (k, location) is skipped.

Read-only against locked evidence. Writes only under
results/representation/e5_20260915/1F_nonlinear/.
"""
from __future__ import annotations

import json
import multiprocessing as mp
import sys
import time
from argparse import ArgumentParser
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
for extra in (ROOT / "scripts", ROOT / "forward-model-refined"):
    if str(extra) not in sys.path:
        sys.path.insert(0, str(extra))

OUTPUT_DIR = ROOT / "results" / "representation" / "e5_20260915" / "1F_nonlinear"
EPSILON = 1e-5
FD_METHOD = "forward"
CANDIDATE_RECORDS_PATH = ROOT / "data/network_design/titahi_bay_gloaming_hill/exact_reduced/leak_candidate_records.csv"
TRIAL_TIMEOUT_SECONDS = 45 * 60

# Ascending node-count order.
RUNGS = [
    {"target": 179, "k": 610},
    {"target": 275, "k": 512},
    {"target": 370, "k": 413},
    {"target": 466, "k": 312},
    {"target": 561, "k": 209},
    {"target": 770, "k": 0},
]

STATE = 114
FRACTION = 0.10


def summarize_rows(rows: list[dict], *, target: int, k: int) -> dict:
    completed = [r for r in rows if r.get("status") == "completed"]
    timed_out = [
        r for r in rows if r.get("status", "").startswith("retained_failure")
    ]
    return {
        "target": target,
        "k": k,
        "trials_completed": len(completed),
        "trials_timed_out_or_failed": len(timed_out),
        "mean_estimator_internal_seconds_completed": (
            float(np.mean([r["elapsed_seconds"] for r in completed]))
            if completed
            else None
        ),
        "total_wall_clock_seconds": float(
            sum(
                r.get("elapsed_seconds", r.get("elapsed_seconds_wallclock", 0))
                for r in rows
            )
        ),
        "mean_n_hydraulic_evaluations_completed": (
            float(np.mean([r["n_hydraulic_evaluations"] for r in completed]))
            if completed
            else None
        ),
        "location_equivalence_top1_over_completed": (
            float(np.mean([r["exact_location_correct"] for r in completed]))
            if completed
            else None
        ),
        "top3_recall_over_completed": (
            float(np.mean([r["top3_correct"] for r in completed]))
            if completed
            else None
        ),
        "denominator_note": (
            "9 declared trials; timed-out/failed trials are visible in "
            "trials_timed_out_or_failed and are NOT imputed into the accuracy "
            "metrics above, which are computed over completed trials only"
        ),
    }


def write_summary(input_dir: Path, output_path: Path) -> dict:
    summaries = []
    for rung in RUNGS:
        path = input_dir / f"k{rung['k']}_trials.jsonl"
        rows = [
            json.loads(line)
            for line in path.read_text(encoding="utf-8").splitlines()
            if line.strip()
        ]
        summaries.append(summarize_rows(rows, target=rung["target"], k=rung["k"]))
    payload = {"rungs": summaries}
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(
        json.dumps(payload, indent=2, sort_keys=False) + "\n",
        encoding="utf-8",
        newline="\n",
    )
    return payload


def _rung_arm(k: int):
    from network_design import exact_reduction as xr
    from network_design.parent_hydraulics import LPS_TO_M3S, build_arm, load_demand_states, load_parent_case

    case = load_parent_case()
    states = load_demand_states(case)
    demand_m3s = {
        node_id: float(states.consumption_lps[:, position].max() * LPS_TO_M3S)
        for position, node_id in enumerate(states.demand_node_ids)
    }
    reducer = xr.ExactReducer(
        node_ids=case.node_ids, pipes=case.pipe_records(), protected=case.protected, demand_m3s=demand_m3s,
    )
    result = reducer.run(stop_after_operations=k)
    node_ids = result.nodes
    index_of = {node_id: i for i, node_id in enumerate(node_ids)}
    edges = np.array([[index_of[e.a], index_of[e.b]] for e in result.edges], dtype=int)
    r_eq = np.array([e.prov.r for e in result.edges], dtype=float)
    arm = build_arm(
        name=f"rung_k{k}", node_ids=node_ids, edges=edges,
        length_m=np.ones(len(edges)), diameter_mm=np.ones(len(edges)), roughness_c=np.ones(len(edges)),
        explicit_r=r_eq,
    )
    return arm, index_of, len(node_ids), len(result.edges), case, states


def _load_candidate_ids_9():
    from network_design.parent_hydraulics import read_csv

    from representation_study.config import CONFIG
    rows = read_csv(CANDIDATE_RECORDS_PATH)
    rows.sort(key=lambda r: int(r["leak_candidate_id"][1:]))
    seen = []
    for r in rows:
        if r["parent_node_id"] not in seen:
            seen.append(r["parent_node_id"])
    assert tuple(seen) == CONFIG.candidate_ids
    return list(CONFIG.candidate_ids)


def _worker(k: int, location: str, shared_counter, result_queue) -> None:
    """Runs in a subprocess. Builds the rung fresh, fits every candidate for
    one true location, and reports progress via shared_counter as it goes."""
    try:
        from core.sensitivity import SensitivityAnalyzer
        from network_design.build_sensitivity_validation import make_presolve
        from research_pipeline import nonlinear_estimation as nle

        from representation_study.config import CONFIG
        from representation_study.probes import exact_probe

        arm, index_of, n_nodes, n_edges, case, states = _rung_arm(k)
        candidate_ids_9 = _load_candidate_ids_9()
        sensor_positions = [index_of[s] for s in CONFIG.sensor_ids]
        candidate_positions = [index_of[loc] for loc in candidate_ids_9]

        state_position = states.state_ids.index(STATE)
        from network_design.parent_hydraulics import LPS_TO_M3S
        demand = np.zeros(n_nodes)
        for position, node_id in enumerate(states.demand_node_ids):
            demand[index_of[node_id]] = states.consumption_lps[state_position, position] * LPS_TO_M3S
        total_consumption = float(np.sum(demand))
        magnitude = FRACTION * total_consumption

        analyzer = SensitivityAnalyzer(arm.solver, epsilon=EPSILON, method=FD_METHOD, presolve=make_presolve(arm))
        a_result = analyzer.compute_A(demand, sensor_nodes=sensor_positions, leak_nodes=candidate_positions)
        A_S = a_result["A"]

        truth_probe = exact_probe(arm, demand, sensor_positions, profile="operational", role="truth")
        loc_index = index_of[location]
        delta, _ = truth_probe.full_heads(loc_index, magnitude)
        observation = delta[sensor_positions]

        search_probe = exact_probe(arm, demand, sensor_positions, profile="operational", role="search")
        real_solve = search_probe.solver.solve

        def counting_solve(*a, **kw):
            out = real_solve(*a, **kw)
            shared_counter.value = search_probe.solver.n_solver_calls_total
            return out

        search_probe.solver.solve = counting_solve

        t0 = time.perf_counter()
        estimate = nle.exhaustive_nonlinear_estimate(
            search_probe, candidate_positions, observation, A_S=A_S,
            max_magnitude=CONFIG.max_magnitude_fraction * total_consumption,
            continuity_scale=total_consumption, tie_tolerance=CONFIG.nonlinear_tie_tolerance,
        )
        elapsed = time.perf_counter() - t0
        true_index = candidate_ids_9.index(location)
        prediction_index = int(estimate.order[0])
        result_queue.put({
            "status": "completed",
            "elapsed_seconds": elapsed,
            "n_hydraulic_evaluations": estimate.total_function_evaluations(),
            "predicted_location": candidate_ids_9[prediction_index],
            "true_location_index": true_index,
            "prediction_index": prediction_index,
            "exact_location_correct": prediction_index == true_index,
            "top3_correct": true_index in estimate.order[:3].tolist(),
            "q_hat": float(estimate.fits[prediction_index].q_hat),
            "true_magnitude_m3s": magnitude,
            "n_unacceptable_fits": estimate.n_unacceptable_fits(),
        })
    except Exception as error:  # noqa: BLE001 - report, don't crash the parent
        result_queue.put({"status": "error", "error": f"{type(error).__name__}: {error}"})


def load_completed(path: Path) -> set[str]:
    if not path.exists():
        return set()
    done = set()
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.strip():
            row = json.loads(line)
            done.add(row["location"])
    return done


def append_result(path: Path, row: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "a", encoding="utf-8", newline="\n") as handle:
        handle.write(json.dumps(row, sort_keys=False) + "\n")


def run_trial(k: int, location: str) -> dict:
    ctx = mp.get_context("spawn")
    shared_counter = ctx.Value("i", 0)
    result_queue = ctx.Queue()
    process = ctx.Process(target=_worker, args=(k, location, shared_counter, result_queue))
    started = time.perf_counter()
    process.start()
    process.join(TRIAL_TIMEOUT_SECONDS)
    elapsed = time.perf_counter() - started

    if process.is_alive():
        process.terminate()
        process.join(10)
        return {
            "location": location, "status": "retained_failure_timeout",
            "elapsed_seconds": elapsed,
            "n_hydraulic_evaluations_reached": int(shared_counter.value),
            "timeout_seconds": TRIAL_TIMEOUT_SECONDS,
        }
    try:
        result = result_queue.get_nowait()
    except Exception:  # noqa: BLE001 - process died without a result
        return {
            "location": location, "status": "retained_failure_no_result",
            "elapsed_seconds": elapsed,
            "n_hydraulic_evaluations_reached": int(shared_counter.value),
            "exit_code": process.exitcode,
        }
    result["location"] = location
    result["elapsed_seconds_wallclock"] = elapsed
    return result


def run_trials() -> None:
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    candidate_ids_9 = _load_candidate_ids_9()

    all_summaries = []
    for rung in RUNGS:
        k, target = rung["k"], rung["target"]
        out_path = OUTPUT_DIR / f"k{k}_trials.jsonl"
        done = load_completed(out_path)
        print(f"1F-b: rung k={k} (target {target}) - {len(done)}/9 already done", flush=True)
        for location in candidate_ids_9:
            if location in done:
                print(f"  skip {location} (already recorded)", flush=True)
                continue
            print(f"  running {location} ...", flush=True)
            t0 = time.perf_counter()
            row = run_trial(k, location)
            dt = time.perf_counter() - t0
            append_result(out_path, row)
            print(f"  -> {location}: status={row.get('status')} elapsed={dt:.1f}s "
                  f"n_hyd_eval={row.get('n_hydraulic_evaluations', row.get('n_hydraulic_evaluations_reached'))}",
                  flush=True)

        rows = [json.loads(line) for line in out_path.read_text(encoding="utf-8").splitlines() if line.strip()]
        summary = summarize_rows(rows, target=target, k=k)
        all_summaries.append(summary)
        print(f"  rung k={k} summary: {summary}", flush=True)

    (OUTPUT_DIR / "1F_nonlinear_summary.json").write_text(
        json.dumps({"rungs": all_summaries}, indent=2, sort_keys=False) + "\n", encoding="utf-8", newline="\n"
    )


def main() -> None:
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--summary-only", action="store_true")
    parser.add_argument("--input-dir", type=Path, default=OUTPUT_DIR)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    if args.summary_only:
        output = args.output or (args.input_dir / "1F_nonlinear_summary.json")
        payload = write_summary(args.input_dir, output)
        print(json.dumps(payload, indent=2))
        return
    run_trials()


if __name__ == "__main__":
    main()
