"""Parent-truth E3/E4 grids; source evidence stays read-only.

Use a new output directory. E3 first runs replicate 0 and the approved
equivalence gate, then extends to replicates 1/2 without repeating trial keys.
E4 consumes the same saved Parent observations and noise bank.
"""
import argparse
import os
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
from threadpoolctl import threadpool_limits

from representation_study.arms import arm_layout, cases, consumer_total, study_context
from representation_study.config import CONFIG, ROOT, verify_predeclaration
from representation_study.estimators import METHODS, estimate_trial
from representation_study.experiments.e2_same_network import require_e1
from representation_study.gates import GateFailure, e3_equivalence
from representation_study.manifest import RunManifest, input_hashes
from representation_study.noise import NoiseBank, sha256_of
from representation_study.probes import exact_probe
from representation_study.results import ResultWriter, read_rows

_CONTEXT = None
_NOISE = None
_TRUTH = None


def initialize_worker(truth_path=None):
    global _CONTEXT, _NOISE, _TRUTH
    _CONTEXT, _NOISE = study_context(), NoiseBank()
    if truth_path is not None:
        with np.load(truth_path, allow_pickle=False) as data:
            _TRUTH = {name: data[name] for name in data.files}


def truth_case(case):
    context = _CONTEXT
    arrays, accounting = {}, {"case_id": case.case_id}
    with threadpool_limits(limits=1):
        for arm_name, profile in (("parent", "operational"), ("parent", "verification"),
                                  ("exact_reduced", "verification")):
            sensors, candidates = arm_layout(context, arm_name)
            demand = context.demands[arm_name]["controlled"][case.state_position]
            probe = exact_probe(context.arms[arm_name], demand, sensors, profile=profile)
            difference, record = probe.full_heads(candidates[case.location_index], case.fraction * consumer_total(demand))
            name = f"{arm_name}_{profile}"
            arrays[name] = difference[sensors]
            accounting[name] = {"calls": probe.solver.n_solver_calls_total,
                                "baseline_residual": float(probe.baseline_record["residual"]),
                                "leak_residual": float(record["residual"])}
    return arrays, accounting


def prepare_truth(output, workers):
    verify_predeclaration()
    context = study_context()
    selected = cases(context)
    manifest = RunManifest(output, "E3_truth", "parent", "none", workers=workers,
                           inputs=input_hashes(context), extra={"purpose": "Fresh truth plus verification-only E2/E3 forward check"})
    try:
        arrays = {name: [] for name in ("parent_operational", "parent_verification", "exact_reduced_verification")}
        with ProcessPoolExecutor(max_workers=workers, initializer=initialize_worker) as pool:
            for index, (values, accounting) in enumerate(pool.map(truth_case, selected), 1):
                for name, value in values.items():
                    arrays[name].append(value)
                manifest.segment.setdefault("solver_calls", []).append(accounting)
                print(f"Parent truth: {index}/{len(selected)}", flush=True)
        np.savez_compressed(output / "observations.npz", case_ids=np.asarray([c.case_id for c in selected]),
                            sensor_ids=np.asarray(CONFIG.sensor_ids), **{name: np.stack(value) for name, value in arrays.items()})
        manifest.data["observation_sha256"] = sha256_of(output / "observations.npz")
        manifest.finish()
    except GateFailure as failure:
        manifest.finish("gate_failed", failure)
        raise
    except BaseException:
        manifest.finish("interrupted")
        raise


def inverse_case(task):
    case, inversion_arm, conditions, completed = task
    context, noise = _CONTEXT, _NOISE
    experiment = {"exact_reduced": "E3", "map_reduced": "E4"}[inversion_arm]
    sensors, candidates = arm_layout(context, inversion_arm)
    demand = context.demands[inversion_arm]["controlled"][case.state_position]
    raw = np.asarray(context.sensitivities[inversion_arm][case.state_position + 1])
    columns = [records[0] for records in context.equivalence.location_to_records]
    position = _TRUTH["case_ids"].tolist().index(case.case_id)
    magnitude = case.fraction * consumer_total(context.demands["parent"]["controlled"][case.state_position])
    rows, accounting = [], {"case_id": case.case_id, "profiles": {}}
    with threadpool_limits(limits=1):
        for profile in ("verification", "operational"):
            subset = [(s, r) for s, r in conditions if (s == 0) == (profile == "verification")]
            if not subset:
                continue
            search = exact_probe(context.arms[inversion_arm], demand, sensors, profile=profile, role="search")
            # Verification uses the inversion arm's node indices and hydraulics.
            verifier = exact_probe(context.arms[inversion_arm], demand, sensors, profile=profile, role="truth")
            clean = _TRUTH[f"parent_{profile}"][position]
            for sigma, replicate in subset:
                vector = noise.vector(case, sigma, replicate)
                for method in METHODS:
                    if (experiment, case.case_id, sigma, replicate, method) in completed:
                        continue
                    rows.append(estimate_trial(
                        method=method, probe=search, candidates=candidates, candidate_ids=CONFIG.candidate_ids,
                        matrix=raw[:, columns], raw_matrix=raw, equivalence=context.equivalence, case=case,
                        clean=clean, noise_vector=vector, sigma=sigma, replicate=replicate, magnitude=magnitude,
                        experiment=experiment, truth_arm="parent", inversion_arm=inversion_arm,
                        solver_tolerance_profile=profile, precision_ratio=None, below_numerical_resolution=False,
                        hop=context.hop, distance=context.length, verify_probe=verifier))
            accounting["profiles"][profile] = {"search_calls": search.solver.n_solver_calls_total,
                                                 "verification_calls": verifier.solver.n_solver_calls_total}
    return rows, accounting


def conditions(replicates):
    return [(0.0, -1)] + [(s, r) for s in CONFIG.noise_mm if s > 0 for r in range(replicates)]


def run(output, inversion_arm, e2_output, truth_output, workers):
    verify_predeclaration()
    context, noise = study_context(), NoiseBank()
    selected = cases(context)
    experiment = {"exact_reduced": "E3", "map_reduced": "E4"}[inversion_arm]
    truth_path = truth_output / "observations.npz"
    inputs = {**input_hashes(context), **noise.inputs, **require_e1(e2_output)}
    for path in (truth_path, truth_output / "manifest.json", e2_output / "case_results.csv", e2_output / "manifest.json"):
        inputs[path.relative_to(ROOT).as_posix()] = sha256_of(path)
    manifest = RunManifest(output, experiment, "parent", inversion_arm, workers=workers,
                           replicates=list(range(CONFIG.replicates)), inputs=inputs,
                           extra={"noise_continuity": noise.continuity,
                                  "precision_status_note": "E2 precision floor is not transferred to Parent/Map; no cases excluded.",
                                  "map_role": "approximation cost counterfactual" if experiment == "E4" else None})
    try:
        with np.load(truth_path, allow_pickle=False) as truth:
            e2_clean, e3_clean = truth["exact_reduced_verification"], truth["parent_verification"]
        e2_rows = read_rows(e2_output / "case_results.csv")
        for case in selected:
            for sigma, replicate in conditions(CONFIG.replicates):
                noise.vector(case, sigma, replicate)
        manifest.data["noise_arrays"] = noise.hashes
        with ResultWriter(output / "case_results.csv") as writer:
            with ProcessPoolExecutor(max_workers=workers, initializer=initialize_worker, initargs=(truth_path,)) as pool:
                for replicates in (1, CONFIG.replicates):
                    grid = conditions(replicates)
                    tasks = []
                    for case in selected:
                        keys = {(experiment, case.case_id, s, r, m) for s, r in grid for m in METHODS}
                        if keys - writer.keys:
                            tasks.append((case, inversion_arm, grid, frozenset(keys & writer.keys)))
                    for index, (rows, accounting) in enumerate(pool.map(inverse_case, tasks), 1):
                        for row in rows:
                            writer.append(row)
                        manifest.segment.setdefault("case_solver_calls", []).append(accounting)
                        manifest.save()
                        print(f"{experiment} R={replicates}: {index}/{len(tasks)} cases; {len(writer.rows)} rows", flush=True)
                    if experiment == "E3":
                        expected = {(c.case_id, s, r, m) for c in selected for s, r in grid for m in METHODS}
                        subset = [r for r in e2_rows if int(r["replicate"]) < replicates]
                        current = [r for r in writer.rows if int(r["replicate"]) < replicates]
                        manifest.data["gate_results"][f"e3_equivalence_R{replicates}"] = e3_equivalence(
                            subset, current, e2_clean, e3_clean, expected)
                    # Descriptive inventory; Map exact recovery is not an acceptance gate.
                    manifest.data.setdefault("inventory", {})[str(replicates)] = {
                        "expected": len(selected) * len(grid) * len(METHODS), "actual": len(writer.rows)}
                    manifest.save()
        manifest.finish()
        return manifest.data
    except GateFailure as failure:
        manifest.finish("gate_failed", failure)
        raise
    except BaseException:
        manifest.finish("interrupted")
        raise


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage", choices=("truth", "e3", "e4"))
    parser.add_argument("--output-root", type=Path, required=True)
    parser.add_argument("--e2-output", type=Path, required=True)
    parser.add_argument("--workers", type=int, default=24)
    args = parser.parse_args()
    output = args.output_root.resolve()
    os.environ.setdefault("MPLCONFIGDIR", str(ROOT / ".pytest_cache/matplotlib"))
    truth = output / "Parent_truth"
    if args.stage == "truth":
        prepare_truth(truth, args.workers)
    else:
        arm = {"e3": "exact_reduced", "e4": "map_reduced"}[args.stage]
        run(output / args.stage.upper(), arm, args.e2_output.resolve(), truth, args.workers)


if __name__ == "__main__":
    main()
