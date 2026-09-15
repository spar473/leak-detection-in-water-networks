"""E2 configuration, process scheduling and staged gates over the shared grid."""
import importlib.metadata
import json
import platform
from concurrent.futures import ProcessPoolExecutor

import numpy as np
from network_design.localisation_validation import sha256_of
from threadpoolctl import threadpool_limits

from representation_study import precision as precision_check
from representation_study.arms import arm_layout, cases, study_context
from representation_study.config import CONFIG, ROOT, verify_predeclaration
from representation_study.estimators import METHODS
from representation_study.gates import GateFailure, e2_noiseless, require
from representation_study.grid import run_grid
from representation_study.manifest import RunManifest, input_hashes
from representation_study.noise import NoiseBank
from representation_study.probes import exact_probe
from representation_study.results import ResultWriter, read_rows, trial_key

_CONTEXT = None
_NOISE = None


def initialize_worker():
    global _CONTEXT, _NOISE
    _CONTEXT = study_context()
    _NOISE = NoiseBank()


def evaluate_case(task, context=None, noise=None):
    case, profile_conditions, completed, precision = task
    context = _CONTEXT if context is None else context
    noise = _NOISE if noise is None else noise
    with threadpool_limits(limits=1):
        sensors, candidates = arm_layout(context, "exact_reduced")
        demands = context.demands["exact_reduced"]["controlled"][case.state_position]
        raw = np.asarray(context.sensitivities["exact_reduced"][case.state_position + 1])
        columns = [records[0] for records in context.equivalence.location_to_records]
        # Accept the pre-profile task shape in deterministic worker tests.
        if isinstance(profile_conditions, list):
            profile_conditions = {"operational": profile_conditions}
        rows, accounting = [], {"case_id": case.case_id, "profiles": {}}
        for profile, conditions in profile_conditions.items():
            truth = exact_probe(context.arms["exact_reduced"], demands, sensors, profile=profile, role="truth")
            inverse = exact_probe(context.arms["exact_reduced"], demands, sensors, profile=profile, role="search")
            rows.extend(run_grid(
                truth, inverse, [case], noise, truth_candidates=candidates, candidates=candidates,
                candidate_ids=CONFIG.candidate_ids, matrix=raw[:, columns], raw_matrix=raw,
                equivalence=context.equivalence, conditions=conditions, experiment="E2",
                truth_arm="exact_reduced", inversion_arm="exact_reduced", hop=context.hop,
                distance=context.length, solver_tolerance_profile=profile, precision=precision,
                completed=completed, verify_probe=truth,
            ))
            accounting["profiles"][profile] = {
                "conditions": conditions,
                "truth_calls_including_baseline": truth.solver.n_solver_calls_total,
                "inversion_calls_including_baseline": inverse.solver.n_solver_calls_total,
            }
        return rows, accounting


def require_e1(output):
    directory = output.parent / "E1_toy_verification"
    path = directory / "manifest.json"
    require(path.exists(), "e1_required", path=str(path))
    evidence = json.loads(path.read_text(encoding="utf-8"))
    require(evidence["predeclaration_sha256"] == CONFIG.predeclaration_sha256
            and evidence["gate_results"].get("e1_method", {}).get("passed", False), "e1_required")
    require(sha256_of(directory / "case_results.csv") == evidence["output_sha256"]["case_results.csv"], "e1_checksum")
    return {str(path.relative_to(ROOT)) if path.is_relative_to(ROOT) else str(path): sha256_of(path),
            str(directory / "case_results.csv"): sha256_of(directory / "case_results.csv")}


def run(output, *, replicates=1, workers=1, precision_only=False, precision_output=None, seed_source=None):
    verify_predeclaration()
    require(1 <= replicates <= CONFIG.replicates and workers >= 1, "run_settings")
    e1_inputs = require_e1(output)
    context, noise = study_context(), NoiseBank()
    precision_output = output.parent / "E2" if precision_output is None else precision_output
    precision = precision_check.read_precision(precision_output)
    precision_path = precision_output / "precision_check.csv"
    inputs = {**input_hashes(context), **noise.inputs, **e1_inputs,
              str(precision_path.relative_to(ROOT)): sha256_of(precision_path)}
    seed_rows, imported = [], None
    if seed_source is not None:
        seed_manifest_path = seed_source / "manifest.json"
        seed_csv = seed_source / "case_results.csv"
        inherited = json.loads(seed_manifest_path.read_text(encoding="utf-8"))
        versions = {p: importlib.metadata.version(p) for p in inherited["package_versions"]}
        require(inherited["package_versions"] == versions and inherited["python_version"] == platform.python_version(),
                "resume_environment_changed", expected_packages=inherited["package_versions"], actual_packages=versions)
        require(sha256_of(seed_csv) == inherited["output_sha256"]["case_results.csv"], "resume_output_changed", path=str(seed_csv))
        require(inherited["predeclaration_sha256"] == CONFIG.predeclaration_sha256, "resume_predeclaration")
        require(inherited["experiment"] == "E2" and inherited["truth_arm"] == "exact_reduced"
                and inherited["inversion_arm"] == "exact_reduced", "resume_identity")
        seed_rows = read_rows(seed_csv)
        e2_noiseless(seed_rows)
        inputs.update({str(p.relative_to(ROOT)): sha256_of(p) for p in (seed_manifest_path, seed_csv)})
        imported = {"source": str(seed_source.relative_to(ROOT)), "rows": len(seed_rows),
                    "code_provenance": inherited["code_provenance"], "package_versions": versions,
                    "policy": "New child run imports verified original rows; no inherited trial is recomputed."}
    manifest = RunManifest(output, "E2", "exact_reduced", "exact_reduced", workers=workers,
                           replicates=[] if precision_only else list(range(replicates)), inputs=inputs,
                           extra={"imported_pilot": imported, "noise_continuity": noise.continuity,
                                  "precision_diagnostic": {"path": str(precision_path.relative_to(ROOT)),
                                                           "sha256": sha256_of(precision_path),
                                                           "non_blocking": True}})
    try:
        if precision_only:
            manifest.finish("precision_complete")
            return manifest.data
        selected_cases = cases(context)
        all_conditions = [(0.0, -1)] + [(s, r) for s in CONFIG.noise_mm if s > 0 for r in range(replicates)]
        for case in selected_cases:
            for sigma, replicate in all_conditions:
                noise.vector(case, sigma, replicate)
        manifest.data["noise_arrays"].update(noise.hashes)
        manifest.save()
        with ResultWriter(output / "case_results.csv") as writer:
            for row in seed_rows:
                if trial_key(row) not in writer.keys:
                    writer.append(row)
            pool = ProcessPoolExecutor(max_workers=workers, initializer=initialize_worker) if workers > 1 else None
            try:
                phases = (("noiseless", "verification", [(0.0, -1)]),
                          ("pilot_noise", "operational", all_conditions[1:]))
                for phase, profile, conditions in phases:
                    tasks = []
                    for case in selected_cases:
                        keys = {("E2", case.case_id, float(s), int(r), m) for s, r in conditions for m in METHODS}
                        if keys - writer.keys:
                            tasks.append((case, {profile: conditions}, frozenset(keys & writer.keys), precision))
                    outputs = pool.map(evaluate_case, tasks, chunksize=1) if pool else (
                        evaluate_case(task, context, noise) for task in tasks)
                    for index, (rows, accounting) in enumerate(outputs, start=1):
                        for row in rows:
                            writer.append(row)
                        manifest.segment.setdefault("case_solver_calls", []).append(accounting)
                        manifest.save()
                        print(f"{phase}: {index}/{len(tasks)} cases; {len(writer.rows)} stored estimator rows", flush=True)
                    if phase == "noiseless":
                        manifest.data["gate_results"]["e2_noiseless"] = e2_noiseless(writer.rows)
                        manifest.save()
                expected = len(selected_cases) * len(all_conditions) * len(METHODS)
                require(len(writer.rows) == expected, "pilot_inventory", expected=expected, actual=len(writer.rows))
            finally:
                if pool:
                    pool.shutdown(wait=True, cancel_futures=True)
        manifest.finish()
        return manifest.data
    except GateFailure as failure:
        manifest.finish("gate_failed", failure)
        raise
    except BaseException:
        manifest.finish("interrupted")
        raise
