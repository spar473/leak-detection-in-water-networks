"""Approved SNR execution: the signal-convergence gate precedes inference."""
from __future__ import annotations

import argparse
import time
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pandas as pd
from core.solver import HydraulicSolver
from research_pipeline.packed_probes import ExactPackedProbe
from threadpoolctl import threadpool_limits

from representation_study.arms import arm_layout, consumer_total, study_context
from representation_study.candidate_density.gates import environment_gate
from representation_study.candidate_density.wrapup_density import json_safe, provenance, rel, sha256, write_json
from representation_study.config import CONFIG, ROOT

DECLARATION = ROOT / "docs/CANDIDATE_DENSITY_SNR_PREDECLARATION_V2.md"
OUT = ROOT / "results/candidate_density/snr_detectability_20260926_v2"
TIGHTENING = 1000


def probe_at_tolerances(arm, demands, sensors, *, factor):
    profile = CONFIG.operational
    solver = HydraulicSolver(arm.network, max_iterations=arm.solver.max_iterations,
                             tolerance=profile.tolerance / factor, root_tolerance=profile.root_tolerance / factor,
                             relax=arm.solver.relax, source_index=arm.solver.source_index)
    isolated = SimpleNamespace(name=arm.name, network=arm.network, edges=arm.edges, r=solver.r, solver=solver)
    return ExactPackedProbe(isolated, demands.copy(), sensors)


def diagnostic(probe, leak_record):
    return {"tolerance": probe.solver.tolerance, "root_tolerance": probe.solver.root_tolerance,
            "baseline_residual": float(probe.baseline_record["residual"]),
            "baseline_backend_success": bool(probe.baseline_record["converged"]),
            "baseline_evaluations": probe.baseline_record["iterations"],
            "leak_residual": float(leak_record["residual"]), "leak_backend_success": bool(leak_record["converged"]),
            "leak_evaluations": leak_record["iterations"], "leak_message": leak_record.get("message")}


def run_head(out, expected_hash):
    actual = sha256(DECLARATION)
    if actual != expected_hash:
        raise RuntimeError(f"Approved declaration hash mismatch: {actual}")
    if out.exists():
        raise FileExistsError(f"New result package required: {out}")
    out.mkdir(parents=True)
    head_dir = out / "01_g_head"
    head_dir.mkdir()
    plan = {"approval": "Kevin's revised G-head and authority to continue, 2026-09-26",
            "predeclaration_sha256": actual, "magnitude_fraction": .001,
            "arms": ["parent", "exact_reduced"], "states": list(CONFIG.states),
            "truths": list(CONFIG.candidate_ids), "sensors": list(CONFIG.sensor_ids),
            "production": {"tolerance": CONFIG.operational.tolerance, "root_tolerance": CONFIG.operational.root_tolerance},
            "tightening": TIGHTENING, "rule": "max(abs(prod-tight)) <= 0.01*min(abs(tight)) over12 sensors",
            "zero_minimum": "include zeros without flooring", "stop": "first failing comparison, no pilot",
            "larger_magnitudes": "covered by approved smallest-magnitude worst-case assumption",
            "runtime_citable": False}
    write_json(out / "analysis_plan.json", plan)
    inputs = [DECLARATION, ROOT / "docs/CANDIDATE_DENSITY_SNR_PREDECLARATION.md",
              ROOT / "forward-model-refined/core/solver.py", ROOT / "scripts/representation_study/config.py",
              ROOT / "scripts/research_pipeline/packed_probes.py"]
    manifest = provenance(inputs, out / "analysis_plan.json")
    manifest.update(status="G-head running", evidence_status="approved prospective descriptive SNR characterisation",
                    predeclaration_sha256=actual, solver_tightening=TIGHTENING,
                    source_sha256={rel(Path(__file__)): sha256(Path(__file__))},
                    workload_isolation={"workers": 1, "BLAS_threads": 1, "runtime_citable": False})
    write_json(out / "manifest.json", manifest)
    (out / "README.md").write_text(
        "# SNR detectability execution\n\nApproved V2 pre-declaration is pinned in the manifest. "
        "Execution order: G-head, pilot, then full grid only after passing gates. "
        "No existing anchor inference is rerun. `01_g_head/` retains both signal vectors, "
        "physical-unit differences and all diagnostics/verdicts. A failure stops inference. "
        "Production and tight solver instances are isolated. Runtime is not citable.\n", encoding="utf-8")
    comparisons, signals = [], []
    started = time.perf_counter()
    try:
        environment = environment_gate()
        context = study_context()
        manifest["environment_gate"] = environment
        manifest["upstream_verified_manifest_sha256"] = context.upstream_manifests
        states = [int(value) for value in context.states.state_ids]
        with threadpool_limits(limits=1):
            for state in CONFIG.states:
                position = states.index(state)
                q = .001 * consumer_total(context.demands["parent"]["controlled"][position])
                for name in ("parent", "exact_reduced"):
                    arm = context.arms[name]
                    demand = context.demands[name]["controlled"][position]
                    sensors, _ = arm_layout(context, name)
                    production = probe_at_tolerances(arm, demand, sensors, factor=1)
                    tight = probe_at_tolerances(arm, demand, sensors, factor=TIGHTENING)
                    for truth in CONFIG.candidate_ids:
                        node = context.arm_indices[name][truth]
                        prod_delta, prod_record = production.full_heads(node, q)
                        tight_delta, tight_record = tight.full_heads(node, q)
                        prod_sensor = np.asarray(prod_delta[sensors], dtype=float)
                        tight_sensor = np.asarray(tight_delta[sensors], dtype=float)
                        differences = np.abs(prod_sensor - tight_sensor)
                        maximum, minimum = float(differences.max()), float(np.abs(tight_sensor).min())
                        budget = .01 * minimum
                        finite = np.all(np.isfinite(prod_sensor)) and np.all(np.isfinite(tight_sensor))
                        scale = consumer_total(demand)
                        # Preserve the inherited strict forward residual rule; raw backend flags are diagnostic.
                        residual_passed = all(np.isfinite(r["residual"]) and r["residual"] / scale < 1e-9
                                              for r in (production.baseline_record, tight.baseline_record,
                                                        prod_record, tight_record))
                        passed = bool(finite and residual_passed and maximum <= budget)
                        record = {"state_id": state, "truth": truth, "arm": name, "magnitude_fraction": .001,
                                  "magnitude_m3s": q, "max_signal_difference_m": maximum,
                                  "min_abs_tight_signal_m": minimum, "allowed_difference_m": budget,
                                  "ratio_to_allowed_difference": maximum / budget if budget else None,
                                  "finite": bool(finite), "inherited_forward_residual_passed": bool(residual_passed),
                                  "passed": passed}
                        comparisons.append(record)
                        signals.append({**record, "production_signal_m": prod_sensor.tolist(),
                                        "tight_signal_m": tight_sensor.tolist(), "absolute_differences_m": differences.tolist(),
                                        "production": diagnostic(production, prod_record), "tight": diagnostic(tight, tight_record)})
                        pd.DataFrame(comparisons).to_csv(head_dir / "comparisons.csv", index=False)
                        write_json(head_dir / "signals_and_diagnostics.json", json_safe(signals))
                        print(f"G-head {state} {name} {truth}: {'PASS' if passed else 'FAIL'} "
                              f"difference={maximum:.9g} m, allowed={budget:.9g} m", flush=True)
                        if not passed:
                            verdict = {"gate": "G-head", "passed": False, "completed_comparisons": len(comparisons),
                                       "declared_comparisons": 54, "failed_comparison": record,
                                       "pilot_started": False, "full_grid_started": False}
                            write_json(head_dir / "verdict.json", json_safe(verdict))
                            manifest.update(status="stopped: G-head failed", gates={"G-head": verdict})
                            return False
        verdict = {"gate": "G-head", "passed": True, "completed_comparisons": len(comparisons),
                   "declared_comparisons": 54, "maximum_ratio_to_allowed_difference":
                   max(r["ratio_to_allowed_difference"] or 0 for r in comparisons),
                   "pilot_started": False, "full_grid_started": False}
        write_json(head_dir / "verdict.json", verdict)
        manifest.update(status="G-head passed; pilot pending", gates={"G-head": verdict})
        return True
    except Exception as error:
        manifest.update(status="stopped: execution/forward prerequisite failure", error_type=type(error).__name__, error=str(error),
                        pilot_started=False, full_grid_started=False)
        write_json(head_dir / "execution_error.json", {"type": type(error).__name__, "error": str(error)})
        raise
    finally:
        manifest["G_head_wall_seconds_non_citable"] = time.perf_counter() - started
        manifest["output_sha256"] = {rel(p): sha256(p) for p in out.rglob("*") if p.is_file() and p.name != "manifest.json"}
        write_json(out / "manifest.json", json_safe(manifest))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=OUT)
    parser.add_argument("--declaration-sha256", required=True)
    args = parser.parse_args()
    success = run_head(args.out.resolve(), args.declaration_sha256)
    if not success:
        raise SystemExit(2)
