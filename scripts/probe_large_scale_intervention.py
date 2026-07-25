#!/usr/bin/env python3
"""Diagnostic probe: candidate interventions for the deferred large-scale tier.

This is NOT part of the frozen node_sensor_density_scaling_v1 protocol. It is
a small, explicitly separate design study, grounded in the pilot's n400
failure diagnostics (results/next_phase/node_sensor_density_scaling_v1_pilot/),
to inform whether/how a redesigned contract could let the large-scale tier
(150-700 node) proceed. It reuses the already-generated n400/seed20260801
network read-only and writes new evidence only to
results/next_phase/node_sensor_density_scaling_v1_large_scale_intervention_probe/.

Candidates tested (all still starting from flow_derived heads, since
zero_start's failures at n400 are genuine fixed-point stagnations at a
constant nfev=811, not budget-limited):

- higher_maxfev: same hybr backend, 5x the frozen maxfev (20000 vs 4000).
- continuation_homotopy: ramp the full balanced demand+leak vector over 10
  steps from t=0.1 to t=1.0, warm-starting each step from the previous
  step's converged heads (t=0 solves trivially to zero heads).
- krylov_backend: same flow_derived x0, scipy.optimize.root(method="krylov")
  instead of "hybr", since hybr's dense Jacobian approach may condition
  poorly at this size.

Convergence is judged by the identical 5-condition definition Protocol A
uses (MINPACK/backend success, finite state, continuity/energy/balance
residual tolerances), for direct comparability with the frozen contract's
0/11 flow_derived result at n400.
"""

from __future__ import annotations

import json
import sys
import time
import warnings
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
from scipy.optimize import root

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from scripts import run_node_sensor_density_scaling_pilot as lib  # noqa: E402
from core.hydraulics import HeadLossModel  # noqa: E402
from core.solver import HydraulicSolver  # noqa: E402

PILOT_OUTPUT = ROOT / "results" / "next_phase" / "node_sensor_density_scaling_v1_pilot"
NETWORK_PATH = PILOT_OUTPUT / "generated_networks" / "n400_s20260801" / "network.json"
OUTPUT = ROOT / "results" / "next_phase" / "node_sensor_density_scaling_v1_large_scale_intervention_probe"

HIGHER_MAXFEV = 20000
CONTINUATION_STEPS = 10
KRYLOV_MAXITER = 4000


def evaluate_state(solver: HydraulicSolver, balanced: np.ndarray, x_unknown: np.ndarray, flow_scale: float) -> dict[str, Any]:
    heads = np.zeros(solver.num_nodes, dtype=float)
    heads[solver.unknown_indices] = x_unknown
    flows = solver._flows_from_heads(heads)
    continuity = np.asarray(solver.B @ flows - balanced, dtype=float)
    head_diff = heads[solver.edge_src_idx] - heads[solver.edge_tgt_idx]
    energy = np.asarray(head_diff - HeadLossModel.head_loss(flows, solver.r), dtype=float)
    raw_linf = float(np.max(np.abs(continuity)))
    energy_linf = float(np.max(np.abs(energy))) if energy.size else 0.0
    source_balance = abs(float(-balanced[solver.source_index] - np.sum(balanced[solver.unknown_indices])))
    finite_state = bool(np.all(np.isfinite(heads)) and np.all(np.isfinite(flows)) and np.all(np.isfinite(continuity)))
    return {
        "heads": heads, "flows": flows,
        "finite_state": finite_state,
        "continuity_ok": bool(raw_linf <= lib.PROJECT_TOLERANCE_M3S),
        "energy_ok": bool(energy_linf <= lib.ENERGY_TOLERANCE_M),
        "balance_ok": bool(source_balance <= lib.BALANCE_TOLERANCE_M3S),
        "raw_linf": raw_linf, "raw_l2": float(np.linalg.norm(continuity)),
        "energy_linf": energy_linf, "source_balance": source_balance,
    }


def balanced_demands(solver: HydraulicSolver, demands: np.ndarray, leaks: np.ndarray) -> np.ndarray:
    balanced = (np.asarray(demands, dtype=float) + np.asarray(leaks, dtype=float)).astype(float, copy=True)
    imbalance = float(np.sum(balanced))
    if abs(imbalance) > 1e-12:
        balanced[solver.source_index] -= imbalance
    return balanced


def solve_higher_maxfev(network, demands: np.ndarray, leaks: np.ndarray) -> dict[str, Any]:
    solver = HydraulicSolver(network, max_iterations=lib.MAX_ITERATIONS, tolerance=lib.PROJECT_TOLERANCE_M3S, root_tolerance=lib.ROOT_TOLERANCE, source_index=0)
    balanced = balanced_demands(solver, demands, leaks)
    flow_scale = max(float(np.sum(np.abs(balanced[solver.unknown_indices]))), 1e-12)
    reference_flows = solver._init_flows(balanced)
    x0 = solver._heads_from_flows(reference_flows)[solver.unknown_indices]

    def residual(h_unknown):
        heads = np.zeros(solver.num_nodes, dtype=float)
        heads[solver.unknown_indices] = h_unknown
        flows = solver._flows_from_heads(heads)
        return (solver.B @ flows - balanced)[solver.unknown_indices] / flow_scale

    started = time.perf_counter()
    with warnings.catch_warnings(record=True):
        warnings.simplefilter("ignore")
        result = root(residual, x0, method="hybr", tol=lib.ROOT_TOLERANCE, options={"maxfev": HIGHER_MAXFEV})
    elapsed = time.perf_counter() - started
    state = evaluate_state(solver, balanced, np.asarray(result.x, dtype=float), flow_scale)
    backend_success = bool(result.success)
    status = int(getattr(result, "status", -1))
    primary_converged = bool(backend_success and state["finite_state"] and state["continuity_ok"] and state["energy_ok"] and state["balance_ok"])
    classification = lib.classify_failure(
        status=status, backend_success=backend_success, finite_state=state["finite_state"],
        continuity_ok=state["continuity_ok"], energy_ok=state["energy_ok"], balance_ok=state["balance_ok"],
    )
    residual_passed = bool(state["finite_state"] and state["continuity_ok"] and state["energy_ok"] and state["balance_ok"])
    return {
        "intervention": "higher_maxfev", "primary_converged": primary_converged, "failure_category": classification,
        "backend_status": status, "nfev": int(getattr(result, "nfev", -1)),
        "final_raw_continuity_linf": state["raw_linf"], "final_energy_linf": state["energy_linf"],
        "elapsed_seconds": elapsed, "termination_message": str(result.message).replace("\n", " "),
        "residual_passed": residual_passed, "backend_self_report_blocked": bool(residual_passed and not primary_converged),
    }


def solve_continuation(network, demands: np.ndarray, leaks: np.ndarray) -> dict[str, Any]:
    solver = HydraulicSolver(network, max_iterations=lib.MAX_ITERATIONS, tolerance=lib.PROJECT_TOLERANCE_M3S, root_tolerance=lib.ROOT_TOLERANCE, source_index=0)
    balanced_full = balanced_demands(solver, demands, leaks)
    flow_scale = max(float(np.sum(np.abs(balanced_full[solver.unknown_indices]))), 1e-12)
    x_unknown = np.zeros(solver.num_nodes - 1, dtype=float)  # t=0 trivially solves to zero heads
    step_results = []
    total_nfev = 0
    started = time.perf_counter()
    for step in range(1, CONTINUATION_STEPS + 1):
        t = step / CONTINUATION_STEPS
        balanced_t = t * balanced_full

        def residual(h_unknown, balanced_t=balanced_t):
            heads = np.zeros(solver.num_nodes, dtype=float)
            heads[solver.unknown_indices] = h_unknown
            flows = solver._flows_from_heads(heads)
            return (solver.B @ flows - balanced_t)[solver.unknown_indices] / flow_scale

        with warnings.catch_warnings(record=True):
            warnings.simplefilter("ignore")
            result = root(residual, x_unknown, method="hybr", tol=lib.ROOT_TOLERANCE, options={"maxfev": lib.MAXFEV})
        total_nfev += int(getattr(result, "nfev", 0))
        step_state = evaluate_state(solver, balanced_t, np.asarray(result.x, dtype=float), flow_scale)
        step_results.append(
            {"t": t, "backend_success": bool(result.success), "raw_linf": step_state["raw_linf"], "status": int(getattr(result, "status", -1))}
        )
        x_unknown = np.asarray(result.x, dtype=float)
    elapsed = time.perf_counter() - started

    final_state = evaluate_state(solver, balanced_full, x_unknown, flow_scale)
    final_backend_success = bool(step_results[-1]["backend_success"])
    final_status = step_results[-1]["status"]
    primary_converged = bool(final_backend_success and final_state["finite_state"] and final_state["continuity_ok"] and final_state["energy_ok"] and final_state["balance_ok"])
    classification = lib.classify_failure(
        status=final_status, backend_success=final_backend_success, finite_state=final_state["finite_state"],
        continuity_ok=final_state["continuity_ok"], energy_ok=final_state["energy_ok"], balance_ok=final_state["balance_ok"],
    )
    steps_converged = sum(1 for step_result in step_results if step_result["raw_linf"] <= lib.PROJECT_TOLERANCE_M3S)
    residual_passed = bool(final_state["finite_state"] and final_state["continuity_ok"] and final_state["energy_ok"] and final_state["balance_ok"])
    return {
        "intervention": "continuation_homotopy", "primary_converged": primary_converged, "failure_category": classification,
        "backend_status": final_status, "nfev": total_nfev,
        "final_raw_continuity_linf": final_state["raw_linf"], "final_energy_linf": final_state["energy_linf"],
        "elapsed_seconds": elapsed, "termination_message": f"{steps_converged}/{CONTINUATION_STEPS} ramp steps individually converged",
        "steps_converged": steps_converged, "steps_total": CONTINUATION_STEPS,
        "residual_passed": residual_passed, "backend_self_report_blocked": bool(residual_passed and not primary_converged),
    }


def solve_krylov(network, demands: np.ndarray, leaks: np.ndarray) -> dict[str, Any]:
    solver = HydraulicSolver(network, max_iterations=lib.MAX_ITERATIONS, tolerance=lib.PROJECT_TOLERANCE_M3S, root_tolerance=lib.ROOT_TOLERANCE, source_index=0)
    balanced = balanced_demands(solver, demands, leaks)
    flow_scale = max(float(np.sum(np.abs(balanced[solver.unknown_indices]))), 1e-12)
    reference_flows = solver._init_flows(balanced)
    x0 = solver._heads_from_flows(reference_flows)[solver.unknown_indices]

    def residual(h_unknown):
        heads = np.zeros(solver.num_nodes, dtype=float)
        heads[solver.unknown_indices] = h_unknown
        flows = solver._flows_from_heads(heads)
        return (solver.B @ flows - balanced)[solver.unknown_indices] / flow_scale

    started = time.perf_counter()
    with warnings.catch_warnings(record=True):
        warnings.simplefilter("ignore")
        try:
            result = root(residual, x0, method="krylov", tol=lib.ROOT_TOLERANCE, options={"maxiter": KRYLOV_MAXITER, "fatol": lib.ROOT_TOLERANCE})
            exception_text = ""
        except Exception as exc:  # krylov can raise on singular Jacobian-free operator
            elapsed = time.perf_counter() - started
            return {
                "intervention": "krylov_backend", "primary_converged": False, "failure_category": "exception",
                "backend_status": -1, "nfev": -1, "final_raw_continuity_linf": float("nan"),
                "final_energy_linf": float("nan"), "elapsed_seconds": elapsed,
                "termination_message": f"{type(exc).__name__}: {exc}",
            }
    elapsed = time.perf_counter() - started
    state = evaluate_state(solver, balanced, np.asarray(result.x, dtype=float), flow_scale)
    backend_success = bool(result.success)
    status = int(getattr(result, "status", -1)) if hasattr(result, "status") else (0 if backend_success else -1)
    primary_converged = bool(backend_success and state["finite_state"] and state["continuity_ok"] and state["energy_ok"] and state["balance_ok"])
    classification = "success" if primary_converged else ("nonfinite_state" if not state["finite_state"] else ("continuity_residual_failed" if not state["continuity_ok"] else "unresolved_backend_failure"))
    residual_passed = bool(state["finite_state"] and state["continuity_ok"] and state["energy_ok"] and state["balance_ok"])
    return {
        "intervention": "krylov_backend", "primary_converged": primary_converged, "failure_category": classification,
        "backend_status": status, "nfev": int(getattr(result, "nfev", -1)),
        "final_raw_continuity_linf": state["raw_linf"], "final_energy_linf": state["energy_linf"],
        "elapsed_seconds": elapsed, "termination_message": str(result.message).replace("\n", " ") if hasattr(result, "message") else "",
        "residual_passed": residual_passed, "backend_self_report_blocked": bool(residual_passed and not primary_converged),
    }


def solve_two_stage_ladder(network, demands: np.ndarray, leaks: np.ndarray) -> dict[str, Any]:
    """Stage 1: flow_derived + higher_maxfev (cheap). Stage 2 (only on stage-1
    failure): krylov warm-started from stage 1's near-converged heads, not
    from scratch, so stage 2 builds on stage 1's progress instead of
    repeating it."""
    solver = HydraulicSolver(network, max_iterations=lib.MAX_ITERATIONS, tolerance=lib.PROJECT_TOLERANCE_M3S, root_tolerance=lib.ROOT_TOLERANCE, source_index=0)
    balanced = balanced_demands(solver, demands, leaks)
    flow_scale = max(float(np.sum(np.abs(balanced[solver.unknown_indices]))), 1e-12)
    reference_flows = solver._init_flows(balanced)
    x0 = solver._heads_from_flows(reference_flows)[solver.unknown_indices]

    def residual(h_unknown):
        heads = np.zeros(solver.num_nodes, dtype=float)
        heads[solver.unknown_indices] = h_unknown
        flows = solver._flows_from_heads(heads)
        return (solver.B @ flows - balanced)[solver.unknown_indices] / flow_scale

    started = time.perf_counter()
    with warnings.catch_warnings(record=True):
        warnings.simplefilter("ignore")
        stage1 = root(residual, x0, method="hybr", tol=lib.ROOT_TOLERANCE, options={"maxfev": HIGHER_MAXFEV})
    stage1_elapsed = time.perf_counter() - started
    stage1_state = evaluate_state(solver, balanced, np.asarray(stage1.x, dtype=float), flow_scale)
    stage1_status = int(getattr(stage1, "status", -1))
    stage1_converged = bool(stage1.success and stage1_state["finite_state"] and stage1_state["continuity_ok"] and stage1_state["energy_ok"] and stage1_state["balance_ok"])

    if stage1_converged:
        classification = lib.classify_failure(
            status=stage1_status, backend_success=bool(stage1.success), finite_state=stage1_state["finite_state"],
            continuity_ok=stage1_state["continuity_ok"], energy_ok=stage1_state["energy_ok"], balance_ok=stage1_state["balance_ok"],
        )
        return {
            "intervention": "two_stage_ladder", "primary_converged": True, "failure_category": classification,
            "backend_status": stage1_status, "nfev": int(getattr(stage1, "nfev", -1)),
            "final_raw_continuity_linf": stage1_state["raw_linf"], "final_energy_linf": stage1_state["energy_linf"],
            "elapsed_seconds": stage1_elapsed, "termination_message": "stage1_higher_maxfev_converged",
            "stage_used": "stage1_only",
        }

    started2 = time.perf_counter()
    with warnings.catch_warnings(record=True):
        warnings.simplefilter("ignore")
        try:
            stage2 = root(
                residual, np.asarray(stage1.x, dtype=float), method="krylov",
                tol=lib.ROOT_TOLERANCE, options={"maxiter": KRYLOV_MAXITER, "fatol": lib.ROOT_TOLERANCE},
            )
            stage2_exception = None
        except Exception as exc:
            stage2 = None
            stage2_exception = exc
    stage2_elapsed = time.perf_counter() - started2
    total_elapsed = stage1_elapsed + stage2_elapsed
    total_nfev = int(getattr(stage1, "nfev", 0)) + (int(getattr(stage2, "nfev", 0)) if stage2 is not None else 0)

    if stage2_exception is not None:
        return {
            "intervention": "two_stage_ladder", "primary_converged": False, "failure_category": "exception",
            "backend_status": -1, "nfev": total_nfev, "final_raw_continuity_linf": stage1_state["raw_linf"],
            "final_energy_linf": stage1_state["energy_linf"], "elapsed_seconds": total_elapsed,
            "termination_message": f"stage2_krylov_exception: {type(stage2_exception).__name__}: {stage2_exception}",
            "stage_used": "stage1_then_stage2_exception",
        }

    stage2_state = evaluate_state(solver, balanced, np.asarray(stage2.x, dtype=float), flow_scale)
    stage2_backend_success = bool(stage2.success)
    stage2_status = int(getattr(stage2, "status", -1)) if hasattr(stage2, "status") else (0 if stage2_backend_success else -1)
    stage2_converged = bool(stage2_backend_success and stage2_state["finite_state"] and stage2_state["continuity_ok"] and stage2_state["energy_ok"] and stage2_state["balance_ok"])
    classification = "success" if stage2_converged else ("nonfinite_state" if not stage2_state["finite_state"] else ("continuity_residual_failed" if not stage2_state["continuity_ok"] else "unresolved_backend_failure"))
    residual_passed = bool(stage2_state["finite_state"] and stage2_state["continuity_ok"] and stage2_state["energy_ok"] and stage2_state["balance_ok"])
    return {
        "intervention": "two_stage_ladder", "primary_converged": stage2_converged, "failure_category": classification,
        "backend_status": stage2_status, "nfev": total_nfev,
        "final_raw_continuity_linf": stage2_state["raw_linf"], "final_energy_linf": stage2_state["energy_linf"],
        "elapsed_seconds": total_elapsed, "termination_message": "stage1_failed_stage2_krylov_from_stage1_heads",
        "stage_used": "stage1_then_stage2",
        "residual_passed": residual_passed, "backend_self_report_blocked": bool(residual_passed and not stage2_converged),
    }


def solve_three_stage_polish(network, demands: np.ndarray, leaks: np.ndarray) -> dict[str, Any]:
    """Stage 1 (higher_maxfev) -> stage 2 (krylov warm start) -> stage 3: a
    tight-tolerance hybr polish from stage 2's heads. Skips a stage as soon
    as an earlier one converges."""
    solver = HydraulicSolver(network, max_iterations=lib.MAX_ITERATIONS, tolerance=lib.PROJECT_TOLERANCE_M3S, root_tolerance=lib.ROOT_TOLERANCE, source_index=0)
    balanced = balanced_demands(solver, demands, leaks)
    flow_scale = max(float(np.sum(np.abs(balanced[solver.unknown_indices]))), 1e-12)
    reference_flows = solver._init_flows(balanced)
    x0 = solver._heads_from_flows(reference_flows)[solver.unknown_indices]

    def residual(h_unknown):
        heads = np.zeros(solver.num_nodes, dtype=float)
        heads[solver.unknown_indices] = h_unknown
        flows = solver._flows_from_heads(heads)
        return (solver.B @ flows - balanced)[solver.unknown_indices] / flow_scale

    total_elapsed = 0.0
    total_nfev = 0

    started = time.perf_counter()
    with warnings.catch_warnings(record=True):
        warnings.simplefilter("ignore")
        stage1 = root(residual, x0, method="hybr", tol=lib.ROOT_TOLERANCE, options={"maxfev": HIGHER_MAXFEV})
    total_elapsed += time.perf_counter() - started
    total_nfev += int(getattr(stage1, "nfev", 0))
    state = evaluate_state(solver, balanced, np.asarray(stage1.x, dtype=float), flow_scale)
    converged = bool(stage1.success and state["finite_state"] and state["continuity_ok"] and state["energy_ok"] and state["balance_ok"])
    status = int(getattr(stage1, "status", -1))
    backend_success = bool(stage1.success)
    current_x = np.asarray(stage1.x, dtype=float)
    stage_used = "stage1_only"

    if not converged:
        started = time.perf_counter()
        with warnings.catch_warnings(record=True):
            warnings.simplefilter("ignore")
            try:
                stage2 = root(residual, current_x, method="krylov", tol=lib.ROOT_TOLERANCE, options={"maxiter": KRYLOV_MAXITER, "fatol": lib.ROOT_TOLERANCE})
                stage2_exception = None
            except Exception as exc:
                stage2 = None
                stage2_exception = exc
        total_elapsed += time.perf_counter() - started
        if stage2_exception is not None:
            return {
                "intervention": "three_stage_polish", "primary_converged": False, "failure_category": "exception",
                "backend_status": -1, "nfev": total_nfev, "final_raw_continuity_linf": state["raw_linf"],
                "final_energy_linf": state["energy_linf"], "elapsed_seconds": total_elapsed,
                "termination_message": f"stage2_krylov_exception: {type(stage2_exception).__name__}: {stage2_exception}",
                "stage_used": "stage1_then_stage2_exception",
            }
        total_nfev += int(getattr(stage2, "nfev", 0))
        state = evaluate_state(solver, balanced, np.asarray(stage2.x, dtype=float), flow_scale)
        backend_success = bool(stage2.success)
        status = int(getattr(stage2, "status", -1)) if hasattr(stage2, "status") else (0 if backend_success else -1)
        converged = bool(backend_success and state["finite_state"] and state["continuity_ok"] and state["energy_ok"] and state["balance_ok"])
        current_x = np.asarray(stage2.x, dtype=float)
        stage_used = "stage1_then_stage2"

        if not converged:
            started = time.perf_counter()
            with warnings.catch_warnings(record=True):
                warnings.simplefilter("ignore")
                stage3 = root(residual, current_x, method="hybr", tol=1e-13, options={"maxfev": HIGHER_MAXFEV})
            total_elapsed += time.perf_counter() - started
            total_nfev += int(getattr(stage3, "nfev", 0))
            state = evaluate_state(solver, balanced, np.asarray(stage3.x, dtype=float), flow_scale)
            backend_success = bool(stage3.success)
            status = int(getattr(stage3, "status", -1))
            converged = bool(backend_success and state["finite_state"] and state["continuity_ok"] and state["energy_ok"] and state["balance_ok"])
            stage_used = "stage1_stage2_stage3_polish"

    classification = "success" if converged else (
        "nonfinite_state" if not state["finite_state"] else (
            "continuity_residual_failed" if not state["continuity_ok"] else "unresolved_backend_failure"
        )
    )
    residual_passed = bool(state["finite_state"] and state["continuity_ok"] and state["energy_ok"] and state["balance_ok"])
    return {
        "intervention": "three_stage_polish", "primary_converged": converged, "failure_category": classification,
        "backend_status": status, "nfev": total_nfev, "final_raw_continuity_linf": state["raw_linf"],
        "final_energy_linf": state["energy_linf"], "elapsed_seconds": total_elapsed,
        "termination_message": stage_used, "stage_used": stage_used,
        "residual_passed": residual_passed,
        "backend_self_report_blocked": bool(residual_passed and not converged),
    }


def main() -> None:
    import argparse

    parser = argparse.ArgumentParser()
    parser.add_argument("--variants", nargs="+", default=["higher_maxfev", "continuation_homotopy", "krylov_backend"])
    parser.add_argument("--append", action="store_true")
    args = parser.parse_args()

    if not NETWORK_PATH.exists():
        raise FileNotFoundError(f"Pilot n400 network not found at {NETWORK_PATH}; run the pilot first")
    OUTPUT.mkdir(parents=True, exist_ok=True)

    cases = pd.read_csv(PILOT_OUTPUT / "case_manifest.csv", keep_default_na=False)
    cases = cases[(cases["network_size"] == 400) & (cases["network_seed"] == 20260801)].sort_values("case_order")
    network = lib.load_network_from_json(str(NETWORK_PATH))
    demands = np.asarray(network.demands, dtype=float)

    rows: list[dict[str, Any]] = []
    all_variants = {
        "higher_maxfev": solve_higher_maxfev,
        "continuation_homotopy": solve_continuation,
        "krylov_backend": solve_krylov,
        "two_stage_ladder": solve_two_stage_ladder,
        "three_stage_polish": solve_three_stage_polish,
    }
    variants = {name: all_variants[name] for name in args.variants}
    for name, fn in variants.items():
        for case in cases.itertuples(index=False):
            leaks = lib.leak_vector_from_case(network, case)
            result = fn(network, demands, leaks)
            result.update({"case_id": case.case_id, "case_order": case.case_order, "network_size": 400, "network_seed": 20260801})
            rows.append(result)
            print(f"{name:22s} {case.case_id:16s} converged={result['primary_converged']} "
                  f"nfev={result['nfev']:6d} raw_linf={result['final_raw_continuity_linf']:.3e} "
                  f"t={result['elapsed_seconds']:.2f}s", flush=True)

    attempts = pd.DataFrame(rows)
    attempts_path = OUTPUT / "intervention_probe_attempts.csv"
    if args.append and attempts_path.exists():
        existing = pd.read_csv(attempts_path)
        existing = existing[~existing["intervention"].isin(args.variants)]
        attempts = pd.concat([existing, attempts], ignore_index=True)
    attempts.to_csv(attempts_path, index=False, lineterminator="\n")

    summary_rows = []
    for name, group in attempts.groupby("intervention"):
        summary_rows.append(
            {
                "intervention": name,
                "converged": int(group["primary_converged"].sum()),
                "attempted": len(group),
                "convergence_rate": float(group["primary_converged"].mean()),
                "residual_passed": int(group["residual_passed"].sum()) if "residual_passed" in group else None,
                "backend_self_report_blocked": int(group["backend_self_report_blocked"].sum()) if "backend_self_report_blocked" in group else None,
                "median_nfev": float(group["nfev"].median()),
                "total_elapsed_seconds": float(group["elapsed_seconds"].sum()),
                "median_final_raw_continuity_linf": float(group["final_raw_continuity_linf"].median()),
            }
        )
    baseline_rows = [
        {"intervention": "zero_start (frozen contract, pilot)", "converged": 0, "attempted": 11, "convergence_rate": 0.0, "median_nfev": 811.0, "total_elapsed_seconds": float("nan"), "median_final_raw_continuity_linf": 0.001064},
        {"intervention": "flow_derived (frozen contract, pilot)", "converged": 0, "attempted": 11, "convergence_rate": 0.0, "median_nfev": 4059.0, "total_elapsed_seconds": float("nan"), "median_final_raw_continuity_linf": 0.000132},
    ]
    summary = pd.DataFrame(baseline_rows + summary_rows)
    summary.to_csv(OUTPUT / "intervention_probe_summary.csv", index=False, lineterminator="\n")
    print()
    print(summary.to_string(index=False))

    (OUTPUT / "PROBE_NOTE.md").write_text(
        "# Large-scale tier intervention probe (n400, seed 20260801)\n\n"
        "Diagnostic only, NOT part of the frozen node_sensor_density_scaling_v1 "
        "protocol. Reuses the pilot's already-generated n400/seed20260801 network "
        "read-only. Compares three candidate redesigns for the deferred large-scale "
        "tier against the frozen contract's 0/11 flow_derived and 0/11 zero_start "
        "results, using the identical 5-condition convergence definition.\n\n"
        "See intervention_probe_summary.csv and intervention_probe_attempts.csv.\n",
        encoding="utf-8",
    )


if __name__ == "__main__":
    main()
