#!/usr/bin/env python3
# ruff: noqa: E501
"""Build Phase 8 controlled leak-localisation estimator validation.

Stages are deliberately gated::

    preregister -> gates -> full -> finalize

The primary truth is generated once by nonlinear canonical-parent hydraulic
solves and the identical sensor residual/noise is consumed by Parent,
Exact-reduced, and Map-reduced inverse matrices.  Upstream network and
sensitivity packages are verified by manifest before use.
"""

from __future__ import annotations

import argparse
import json
import os
import platform
import sys
import time
import zlib
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor, as_completed
from dataclasses import dataclass
from pathlib import Path

import matplotlib.pyplot as plt
import networkx as nx
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
for _path in (ROOT / "scripts", ROOT / "forward-model-refined", ROOT / "inverse-model"):
    if str(_path) not in sys.path:
        sys.path.insert(0, str(_path))

from research_pipeline import point_set_estimation as pse  # noqa: E402

from network_design import localisation_validation as lv  # noqa: E402
from network_design.build_sensitivity_validation import (  # noqa: E402
    EXACT_DIR,
    build_json_arm,
    build_parent_arm,
    demand_vectors,
    exact_reduced_crosswalk,
    load_identities,
    make_presolve,
    map_reduced_crosswalk,
)
from network_design.parent_hydraulics import (  # noqa: E402
    EXPERIMENT_DIR,
    MAP_REDUCED_DIR,
    PARENT_DIR,
    STUDY_DIR,
    load_demand_states,
    load_parent_case,
    read_csv,
    verify_manifest,
)

OUTPUT_DIR = STUDY_DIR / "localisation_validation"
SENSITIVITY_DIR = STUDY_DIR / "sensitivity_validation"
PARENT_HYDRAULIC_DIR = STUDY_DIR / "parent_hydraulic"

DATASET_ID = "titahi_bay_gloaming_hill_localisation_validation_v1"
MAGNITUDE_FRACTIONS: tuple[float, ...] = (0.05, 0.10, 0.20)
NOISE_SD_M: float = 1e-4
N_NOISE_REPLICATES: int = 30
STUDY_SEED: int = 20260814
TIEBREAK_SEED: int = 20260815
NOISE_CASES: tuple[str, ...] = ("no_noise", "sensor_noise_0p1mm")
NOISE_CASE_REPLICATES: tuple[int, ...] = (1, N_NOISE_REPLICATES)

SCORE_CONFIG = pse.ScoreConfig(
    noise_sd=NOISE_SD_M,
    ridge_alpha_relative=1e-4,
    lasso_alpha=1e-6,
    lasso_max_iter=50000,
    lasso_tol=1e-7,
    column_scaling="raw",
    solver_variant="repaired",
    lasso_active_set_rounds=200,
    lasso_rcond=1e-12,
)

GATE_STATE_IDS: tuple[int, ...] = (195, 34, 46, 126, 114)
GATE_SCORE_RTOL: float = 2e-8
GATE_SCORE_ATOL: float = 2e-10

PREREGISTRATION_NAME = "PREREGISTRATION.json"
GATE_RESULTS_NAME = "gate_results.json"
GATE_TRUTH_NAME = "gate_truth_observations.npz"
TRUTH_NAME = "truth_observations.npz"
TRUTH_CHECKPOINT_NAME = "truth_observations_checkpoint.npz"
NOISE_NAME = "noise_realizations.npy"
RAW_SCORES_NAME = "raw_estimator_scores.npy"
RAW_ORDER_NAME = "raw_record_order.npy"
LOCATION_ORDER_NAME = "unique_location_order.npy"


def write_json(path: Path, payload: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2, allow_nan=False) + "\n", encoding="utf-8")


def write_csv(path: Path, rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    frame = pd.DataFrame(rows)
    frame.to_csv(path, index=False)


def now_iso() -> str:
    from datetime import datetime, timezone

    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def state_seed(state_id: str, salt: int) -> int:
    digest = zlib.crc32(state_id.encode("utf-8"))
    return int((digest ^ (int(salt) & 0xFFFFFFFF)) % (2**32))


def preregistration_payload() -> dict:
    """Protocol fixed before any Phase-8 estimator result is generated."""
    return {
        "dataset_id": DATASET_ID,
        "phase": 8,
        "status": "preregistered_before_localisation_results",
        "scientific_question": "Do controlled network-representation differences materially change actual leak localisation?",
        "primary_truth": {
            "generator": "canonical parent nonlinear HydraulicSolver solves",
            "observation": "leak-state sensor heads minus no-leak sensor heads",
            "inverse_arms": list(lv.ARMS),
            "same_observation_across_arms": True,
            "same_noise_vector_across_arms": True,
        },
        "scope": {
            "controlled_states": 336,
            "reference_state": "base (gates/reporting only, excluded from full-state aggregates)",
            "unique_candidate_locations": 9,
            "raw_candidate_records": 10,
            "sensors": 12,
            "single_leak_only": True,
            "magnitude_fractions_of_state_total_consumption": list(MAGNITUDE_FRACTIONS),
            "noise_conditions": [
                {"id": "no_noise", "sd_m": 0.0, "replicates": 1},
                {"id": "sensor_noise_0p1mm", "sd_m": NOISE_SD_M, "replicates": N_NOISE_REPLICATES},
            ],
            "study_seed": STUDY_SEED,
            "tiebreak_seed": TIEBREAK_SEED,
        },
        "estimators": lv.estimator_definition(SCORE_CONFIG),
        "score_config": SCORE_CONFIG.as_dict(),
        "hyperparameter_policy": (
            "Reuse the repaired raw-column settings frozen by the established point-vs-set workstream; "
            "no Phase-8 truth is used for tuning and the same parameter values apply to all inverse arms."
        ),
        "candidate_equivalence": {
            "raw_records_retained": True,
            "primary_key": "parent_node_id",
            "duplicate_class": {"PN0466": ["C6", "C9"]},
            "coefficient_aggregation": "sum scores/coefficients at the same parent node",
            "fit_score_aggregation": "maximum (most favourable) higher-is-better score at the same parent node",
            "primary_macro_average": "equal weight over 9 unique parent locations",
            "raw_exact_record": "secondary compatibility metric; PN0466 observation expanded analytically over C6/C9",
        },
        "ranking_and_sets": {
            "ranking": (
                "existing seeded-uniform point-vs-set tie policy extended to its declared near-tie rtol; "
                "ties are never resolved by candidate index, lexical id, or dictionary order"
            ),
            "rank_rtol": lv.RANK_RTOL,
            "rank_atol": lv.RANK_ATOL,
            "fixed_top_k": list(lv.TOP_K),
            "support_threshold": lv.SUPPORT_TOL,
        },
        "distance": {
            "graph": "canonical parent",
            "primary": "shortest parent pipe-path length in metres",
            "secondary": "canonical parent hop count",
        },
        "gates": {
            "A": "reference-state exact-linear estimator/alignment sanity",
            "B": "reference-state nonlinear parent truth, no noise, every unique location and magnitude",
            "C": {"description": "stratified controlled-state Parent/Exact regression", "state_ids": list(GATE_STATE_IDS)},
            "stop_policy": "do not run the full sweep if A-C do not pass",
            "continuous_score_rtol": GATE_SCORE_RTOL,
            "continuous_score_atol": GATE_SCORE_ATOL,
        },
        "hypotheses": {
            "H1": "Parent and Exact-reduced localisation should be identical or numerically equivalent.",
            "H2": "Nearest Signature may degrade less on Map-reduced than amplitude-sensitive estimators.",
            "H3": "Ridge, LASSO, NNLS and known-magnitude Oracle MF may be more affected by Map norm distortion.",
            "H4": "Map-reduced C1 / PN0399 should be particularly difficult because its signature is near-unobservable.",
            "H5": "Map reduction should introduce substantial C2 / C8 confusion.",
            "H6": "Any Map localisation degradation should persist across the operating range, not only state 114.",
        },
        "not_in_scope": [
            "heuristic skeletonisation",
            "sensor optimisation",
            "candidate or demand redesign",
            "multi-leak localisation",
            "column-normalised inverse variants",
            "new estimator families",
        ],
    }


def write_preregistration() -> Path:
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    path = OUTPUT_DIR / PREREGISTRATION_NAME
    payload = preregistration_payload()
    if path.exists():
        existing = json.loads(path.read_text(encoding="utf-8"))
        if existing != payload:
            raise RuntimeError("existing Phase-8 preregistration differs from the implemented protocol")
    else:
        write_json(path, payload)
    return path


@dataclass
class Context:
    case: object
    states: object
    identities: dict
    equivalence: lv.CandidateEquivalence
    arms: dict[str, object]
    arm_indices: dict[str, dict[str, int]]
    demands: dict[str, dict[str, np.ndarray]]
    sensitivities: dict[str, np.ndarray]
    parent_graph: nx.Graph
    hop: np.ndarray
    length: np.ndarray
    upstream_manifests: dict[str, str]


_TRUTH_WORKER_CONTEXT: Context | None = None


def initialise_truth_worker() -> None:
    """Load immutable network inputs once per independent state worker."""
    global _TRUTH_WORKER_CONTEXT
    _TRUTH_WORKER_CONTEXT = load_context()


def generate_truth_state_worker(position: int) -> tuple[int, dict]:
    """Process-pool adapter preserving the canonical state-position key."""
    if _TRUTH_WORKER_CONTEXT is None:  # pragma: no cover - executor contract
        raise RuntimeError("truth worker context was not initialised")
    context = _TRUTH_WORKER_CONTEXT
    state_id = context.states.state_ids[int(position)]
    truth = generate_truth_state(
        context,
        str(state_id),
        context.demands["parent"]["controlled"][int(position)],
    )
    return int(position), truth


def load_context() -> Context:
    packages = {
        "parent": PARENT_DIR,
        "parent_experiment": EXPERIMENT_DIR,
        "parent_hydraulic": PARENT_HYDRAULIC_DIR,
        "exact_reduced": EXACT_DIR,
        "map_reduced": MAP_REDUCED_DIR,
        "sensitivity_validation": SENSITIVITY_DIR,
    }
    manifests: dict[str, str] = {}
    for label, directory in packages.items():
        report = verify_manifest(directory)
        if not report["all_match"]:
            raise RuntimeError(f"{label} upstream manifest failed: {report['problems']}")
        manifests[label] = report["manifest_sha256"]

    case = load_parent_case()
    states = load_demand_states(case)
    identities = load_identities(case)
    equivalence = lv.CandidateEquivalence.from_records(identities["candidate_ids"], identities["candidate_parent_node_ids"])
    if equivalence.n_records != 10 or equivalence.n_locations != 9:
        raise RuntimeError("candidate identity contract is not 10 records / 9 locations")
    duplicate = [
        equivalence.candidate_ids[i] for i in equivalence.location_to_records[equivalence.location_parent_node_ids.index("PN0466")]
    ]
    if duplicate != ["C6", "C9"]:
        raise RuntimeError(f"PN0466 equivalence class is wrong: {duplicate}")

    parent_arm, parent_index = build_parent_arm(case)
    exact_arm, exact_index = build_json_arm("exact_reduced", EXACT_DIR / "exact_reduced_network.json", exact_reduced_crosswalk())
    map_arm, map_index = build_json_arm("map_reduced", MAP_REDUCED_DIR / "network.json", map_reduced_crosswalk())
    arms = {"parent": parent_arm, "exact_reduced": exact_arm, "map_reduced": map_arm}
    arm_indices = {"parent": parent_index, "exact_reduced": exact_index, "map_reduced": map_index}
    demands = {name: demand_vectors(case, states, identities, arm_indices[name], arm.network.num_nodes) for name, arm in arms.items()}

    sensitivity_state_index = pd.read_csv(SENSITIVITY_DIR / "state_index.csv")
    expected_labels = ["base"] + [str(value) for value in states.state_ids]
    if sensitivity_state_index["state"].astype(str).tolist() != expected_labels:
        raise RuntimeError("Phase-7 sensitivity state ordering does not match controlled demand states")
    sensitivities = {
        "parent": np.load(SENSITIVITY_DIR / "A_parent.npy", mmap_mode="r"),
        "exact_reduced": np.load(SENSITIVITY_DIR / "A_exact_reduced.npy", mmap_mode="r"),
        "map_reduced": np.load(SENSITIVITY_DIR / "A_map_reduced.npy", mmap_mode="r"),
    }
    for name, tensor in sensitivities.items():
        if tensor.shape != (337, 12, 10):
            raise RuntimeError(f"{name} sensitivity tensor shape is {tensor.shape}, expected (337, 12, 10)")

    parent_graph = lv.build_parent_graph(read_csv(PARENT_DIR / "parent_pipes.csv"))
    hop, length = lv.location_distance_matrices(parent_graph, equivalence.location_parent_node_ids)
    return Context(
        case=case,
        states=states,
        identities=identities,
        equivalence=equivalence,
        arms=arms,
        arm_indices=arm_indices,
        demands=demands,
        sensitivities=sensitivities,
        parent_graph=parent_graph,
        hop=hop,
        length=length,
        upstream_manifests=manifests,
    )


def solve_with_presolve(arm: object, demands: np.ndarray, leaks: np.ndarray | None = None) -> dict:
    initial_heads = make_presolve(arm)(demands, leaks, None)
    result = arm.solver.solve(demands, leaks=leaks, initial_heads=initial_heads)
    if not result["converged"]:
        raise RuntimeError(f"{arm.name} nonlinear solve failed: residual={result['residual']:.3e}")
    return result


def generate_truth_state(context: Context, label: str, demands: np.ndarray) -> dict:
    """Generate one parent baseline and all 9 x 3 nonlinear leak observations."""
    started = time.perf_counter()
    arm = context.arms["parent"]
    sensors = [context.arm_indices["parent"][node] for node in context.identities["sensor_parent_node_ids"]]
    baseline = solve_with_presolve(arm, demands)
    baseline_sensor = np.asarray(baseline["heads"], dtype=float)[sensors]
    total = float(np.sum(demands))
    clean: list[np.ndarray] = []
    leak_heads: list[np.ndarray] = []
    magnitudes: list[float] = []
    true_locations: list[int] = []
    solver_seconds = 0.0
    for location, parent_node_id in enumerate(context.equivalence.location_parent_node_ids):
        node_index = context.arm_indices["parent"][parent_node_id]
        for fraction in MAGNITUDE_FRACTIONS:
            magnitude = total * float(fraction)
            leaks = np.zeros(arm.network.num_nodes, dtype=float)
            leaks[node_index] = magnitude
            solve_started = time.perf_counter()
            result = solve_with_presolve(arm, demands, leaks)
            solver_seconds += time.perf_counter() - solve_started
            sensor_heads = np.asarray(result["heads"], dtype=float)[sensors]
            leak_heads.append(sensor_heads)
            clean.append(sensor_heads - baseline_sensor)
            magnitudes.append(magnitude)
            true_locations.append(location)
    return {
        "state": label,
        "baseline_sensor_heads": baseline_sensor,
        "leak_sensor_heads": np.vstack(leak_heads),
        "clean_residuals": np.vstack(clean),
        "magnitudes": np.asarray(magnitudes),
        "magnitude_fractions": np.tile(np.asarray(MAGNITUDE_FRACTIONS), context.equivalence.n_locations),
        "true_locations": np.asarray(true_locations, dtype=np.uint8),
        "total_consumption_m3s": total,
        "elapsed_s": time.perf_counter() - started,
        "leak_solver_s": solver_seconds,
    }


def save_truth_cache(path: Path, truth: dict[str, dict]) -> None:
    labels = list(truth)
    np.savez_compressed(
        path,
        state_labels=np.asarray(labels),
        baseline_sensor_heads=np.stack([truth[label]["baseline_sensor_heads"] for label in labels]),
        leak_sensor_heads=np.stack([truth[label]["leak_sensor_heads"] for label in labels]),
        clean_residuals=np.stack([truth[label]["clean_residuals"] for label in labels]),
        magnitudes=np.stack([truth[label]["magnitudes"] for label in labels]),
        magnitude_fractions=np.stack([truth[label]["magnitude_fractions"] for label in labels]),
        true_locations=np.stack([truth[label]["true_locations"] for label in labels]),
        total_consumption_m3s=np.asarray([truth[label]["total_consumption_m3s"] for label in labels]),
        elapsed_s=np.asarray([truth[label]["elapsed_s"] for label in labels]),
        leak_solver_s=np.asarray([truth[label]["leak_solver_s"] for label in labels]),
    )


def load_truth_cache(path: Path) -> dict[str, dict]:
    with np.load(path, allow_pickle=False) as data:
        labels = data["state_labels"].astype(str).tolist()
        return {
            label: {
                key: np.asarray(data[key][position])
                for key in (
                    "baseline_sensor_heads",
                    "leak_sensor_heads",
                    "clean_residuals",
                    "magnitudes",
                    "magnitude_fractions",
                    "true_locations",
                    "total_consumption_m3s",
                    "elapsed_s",
                    "leak_solver_s",
                )
            }
            for position, label in enumerate(labels)
        }


def scenario_keys(label: str, count: int, salt: int = 0) -> np.ndarray:
    base = state_seed(label, STUDY_SEED + salt)
    return np.asarray([np.uint64(base) * np.uint64(100000) + np.uint64(i) for i in range(count)], dtype=np.uint64)


def compare_parent_exact(
    context: Context,
    parent_matrix: np.ndarray,
    exact_matrix: np.ndarray,
    observations: np.ndarray,
    magnitudes: np.ndarray,
    true_locations: np.ndarray,
    label: str,
) -> list[dict]:
    rows: list[dict] = []
    keys = scenario_keys(label, len(observations))
    record_priority = lv.tie_priorities(keys, context.equivalence.n_records, TIEBREAK_SEED)
    location_priority = lv.tie_priorities(keys, context.equivalence.n_locations, TIEBREAK_SEED)
    for method in lv.METHODS:
        parent_scores, parent_diag = lv.score_estimator(method, parent_matrix, observations, SCORE_CONFIG, magnitudes)
        exact_scores, exact_diag = lv.score_estimator(method, exact_matrix, observations, SCORE_CONFIG, magnitudes)
        parent_record_order, _, _ = lv.tolerance_rank_order(parent_scores, record_priority)
        exact_record_order, _, _ = lv.tolerance_rank_order(exact_scores, record_priority)
        parent_location_scores = context.equivalence.aggregate_scores(parent_scores, method)
        exact_location_scores = context.equivalence.aggregate_scores(exact_scores, method)
        parent_location_order, _, _ = lv.tolerance_rank_order(parent_location_scores, location_priority)
        exact_location_order, _, _ = lv.tolerance_rank_order(exact_location_scores, location_priority)
        scale = max(float(np.max(np.abs(parent_scores))), 1.0)
        score_delta = float(np.max(np.abs(parent_scores - exact_scores)))
        location_score_delta = float(np.max(np.abs(parent_location_scores - exact_location_scores)))
        singleton_records = np.asarray(
            [records[0] for records in context.equivalence.location_to_records if len(records) == 1],
            dtype=int,
        )
        singleton_score_delta = float(np.max(np.abs(parent_scores[:, singleton_records] - exact_scores[:, singleton_records])))
        singleton_scores_close = bool(
            np.allclose(
                parent_scores[:, singleton_records],
                exact_scores[:, singleton_records],
                rtol=GATE_SCORE_RTOL,
                atol=GATE_SCORE_ATOL,
            )
        )
        location_scores_close = bool(
            np.allclose(
                parent_location_scores,
                exact_location_scores,
                rtol=GATE_SCORE_RTOL,
                atol=GATE_SCORE_ATOL,
            )
        )
        coefficient = method in lv.COEFFICIENT_METHODS
        parent_support = parent_location_scores > lv.SUPPORT_TOL
        exact_support = exact_location_scores > lv.SUPPORT_TOL
        row = {
            "gate_case": label,
            "method": method,
            "n_observations": int(len(observations)),
            "same_raw_point_prediction": bool(np.array_equal(parent_record_order[:, 0], exact_record_order[:, 0])),
            "same_unique_location_point_prediction": bool(np.array_equal(parent_location_order[:, 0], exact_location_order[:, 0])),
            "same_raw_record_ranking": bool(np.array_equal(parent_record_order, exact_record_order)),
            "same_unique_location_ranking": bool(np.array_equal(parent_location_order, exact_location_order)),
            "same_location_support": bool(np.array_equal(parent_support, exact_support)) if coefficient else None,
            "max_abs_raw_score_difference": score_delta,
            "max_abs_singleton_record_score_difference": singleton_score_delta,
            "max_abs_location_score_difference": location_score_delta,
            "max_raw_score_difference_relative_to_parent_scale": score_delta / scale,
            "parent_fallbacks": int(parent_diag["n_fallback"]),
            "exact_fallbacks": int(exact_diag["n_fallback"]),
            "parent_unconverged": int(parent_diag["n_unconverged"]),
            "exact_unconverged": int(exact_diag["n_unconverged"]),
            "duplicate_allocation_nonidentifiability_observed": bool(
                coefficient and (not np.array_equal(parent_record_order, exact_record_order)) and location_scores_close
            ),
            "equivalence_aware_continuous_scores_passed": bool(singleton_scores_close and location_scores_close),
        }
        row["passed"] = bool(
            row["same_unique_location_point_prediction"]
            and row["same_unique_location_ranking"]
            and (row["same_location_support"] in (None, True))
            and row["equivalence_aware_continuous_scores_passed"]
        )
        rows.append(row)
    return rows


def run_gates(context: Context) -> dict:
    preregistration = write_preregistration()
    base_demands = context.demands["parent"]["base"]
    base_total = float(np.sum(base_demands))
    gate_rows: list[dict] = []

    # Gate A: direct exact-linear observations, including both raw C6/C9 rows.
    base_parent = np.asarray(context.sensitivities["parent"][0], dtype=float)
    base_exact = np.asarray(context.sensitivities["exact_reduced"][0], dtype=float)
    algebraic_magnitude = base_total * MAGNITUDE_FRACTIONS[1]
    algebraic_observations = algebraic_magnitude * base_parent.T
    algebraic_truth_locations = context.equivalence.record_to_location.copy()
    gate_rows.extend(
        compare_parent_exact(
            context,
            base_parent,
            base_exact,
            algebraic_observations,
            np.full(context.equivalence.n_records, algebraic_magnitude),
            algebraic_truth_locations,
            "gate_A_algebraic_reference",
        )
    )

    # Gates B/C share and retain nonlinear parent truth so the full stage can
    # reuse every selected controlled state without recomputation.
    gate_truth_path = OUTPUT_DIR / GATE_TRUTH_NAME
    expected_truth_labels = ["base", *map(str, GATE_STATE_IDS)]
    if gate_truth_path.exists():
        truth = load_truth_cache(gate_truth_path)
        if list(truth) != expected_truth_labels:
            raise RuntimeError("existing gate truth cache does not match the preregistered state set")
    else:
        truth = {"base": generate_truth_state(context, "base", base_demands)}
        for state_id in GATE_STATE_IDS:
            position = context.states.state_ids.index(state_id)
            truth[str(state_id)] = generate_truth_state(
                context,
                str(state_id),
                context.demands["parent"]["controlled"][position],
            )
        save_truth_cache(gate_truth_path, truth)

    gate_rows.extend(
        compare_parent_exact(
            context,
            base_parent,
            base_exact,
            truth["base"]["clean_residuals"],
            truth["base"]["magnitudes"],
            truth["base"]["true_locations"],
            "gate_B_nonlinear_reference",
        )
    )
    for state_id in GATE_STATE_IDS:
        tensor_position = context.states.state_ids.index(state_id) + 1
        gate_rows.extend(
            compare_parent_exact(
                context,
                np.asarray(context.sensitivities["parent"][tensor_position]),
                np.asarray(context.sensitivities["exact_reduced"][tensor_position]),
                truth[str(state_id)]["clean_residuals"],
                truth[str(state_id)]["magnitudes"],
                truth[str(state_id)]["true_locations"],
                f"gate_C_state_{state_id}",
            )
        )
    gates = {
        "dataset_id": DATASET_ID,
        "generated_at": now_iso(),
        "preregistration_sha256": lv.sha256_of(preregistration),
        "gate_A_passed": all(row["passed"] for row in gate_rows if row["gate_case"].startswith("gate_A")),
        "gate_B_passed": all(row["passed"] for row in gate_rows if row["gate_case"].startswith("gate_B")),
        "gate_C_passed": all(row["passed"] for row in gate_rows if row["gate_case"].startswith("gate_C")),
        "rows": gate_rows,
        "truth_cache": GATE_TRUTH_NAME,
        "truth_cache_sha256": lv.sha256_of(OUTPUT_DIR / GATE_TRUTH_NAME),
    }
    gates["all_passed"] = bool(gates["gate_A_passed"] and gates["gate_B_passed"] and gates["gate_C_passed"])
    write_json(OUTPUT_DIR / GATE_RESULTS_NAME, gates)
    write_csv(OUTPUT_DIR / "parent_exact_equivalence_check.csv", gate_rows)
    if not gates["all_passed"]:
        raise RuntimeError("Phase-8 Gates A-C did not all pass; full sweep is blocked")
    return gates


class TrialAccumulator:
    """Compact row-value store keyed by the 9-location reporting grain."""

    def __init__(self) -> None:
        self.values: dict[tuple, dict[str, list[np.ndarray]]] = defaultdict(lambda: defaultdict(list))

    def add(self, key: tuple, **values: np.ndarray) -> None:
        for name, value in values.items():
            self.values[key][name].append(np.asarray(value))

    def array(self, key: tuple, name: str) -> np.ndarray:
        blocks = self.values[key].get(name, [])
        return np.concatenate(blocks) if blocks else np.asarray([], dtype=float)


def _percentile(values: np.ndarray, percentile: float) -> float:
    finite = np.asarray(values, dtype=float)
    finite = finite[np.isfinite(finite)]
    return float(np.percentile(finite, percentile)) if finite.size else float("nan")


def summarise_accumulator(accumulator: TrialAccumulator, key: tuple) -> dict:
    top1 = accumulator.array(key, "top1").astype(float)
    raw = accumulator.array(key, "raw_top1").astype(float)
    distance = accumulator.array(key, "distance_m").astype(float)
    hop = accumulator.array(key, "hop").astype(float)
    rank = accumulator.array(key, "rank").astype(float)
    top3 = accumulator.array(key, "top3").astype(float)
    top5 = accumulator.array(key, "top5").astype(float)
    raw_top3 = accumulator.array(key, "raw_top3").astype(float)
    raw_top5 = accumulator.array(key, "raw_top5").astype(float)
    burden3 = accumulator.array(key, "burden3_m").astype(float)
    burden5 = accumulator.array(key, "burden5_m").astype(float)
    support_recall = accumulator.array(key, "support_recall").astype(float)
    support_precision = accumulator.array(key, "support_precision").astype(float)
    support_size = accumulator.array(key, "support_size").astype(float)
    magnitude_abs = accumulator.array(key, "magnitude_abs_error").astype(float)
    magnitude_rel = accumulator.array(key, "magnitude_relative_error").astype(float)
    truth_coefficient = accumulator.array(key, "truth_location_coefficient").astype(float)
    total_mass = accumulator.array(key, "total_coefficient_mass").astype(float)
    incorrect_mass = accumulator.array(key, "incorrect_coefficient_mass").astype(float)

    def mean_or_nan(values: np.ndarray) -> float:
        finite = values[np.isfinite(values)]
        return float(np.mean(finite)) if finite.size else float("nan")

    return {
        "n_trials": int(len(top1)),
        "location_equivalence_top1": mean_or_nan(top1),
        "raw_exact_record_top1": mean_or_nan(raw),
        "location_top3_recall": mean_or_nan(top3),
        "location_top5_recall": mean_or_nan(top5),
        "raw_record_top3_recall": mean_or_nan(raw_top3),
        "raw_record_top5_recall": mean_or_nan(raw_top5),
        "mean_parent_distance_m": mean_or_nan(distance),
        "median_parent_distance_m": _percentile(distance, 50),
        "p90_parent_distance_m": _percentile(distance, 90),
        "maximum_parent_distance_m": float(np.max(distance)) if distance.size else float("nan"),
        "median_parent_hop": _percentile(hop, 50),
        "p90_parent_hop": _percentile(hop, 90),
        "median_true_location_rank": _percentile(rank, 50),
        "p90_true_location_rank": _percentile(rank, 90),
        "mean_top3_survey_burden_m": mean_or_nan(burden3),
        "mean_top5_survey_burden_m": mean_or_nan(burden5),
        "support_recall": mean_or_nan(support_recall),
        "support_precision": mean_or_nan(support_precision),
        "mean_support_size": mean_or_nan(support_size),
        "median_magnitude_absolute_error_m3s": _percentile(magnitude_abs, 50),
        "median_magnitude_relative_error": _percentile(magnitude_rel, 50),
        "median_truth_location_coefficient_m3s": _percentile(truth_coefficient, 50),
        "median_total_coefficient_mass_m3s": _percentile(total_mass, 50),
        "median_incorrect_coefficient_mass_m3s": _percentile(incorrect_mass, 50),
    }


def burden_from_orders(
    graph: nx.Graph,
    locations: tuple[str, ...],
    order: np.ndarray,
    k: int,
    cache: dict[tuple[int, ...], float],
) -> np.ndarray:
    values = np.zeros(order.shape[0], dtype=np.float32)
    for row, members in enumerate(order[:, : int(k)]):
        key = tuple(sorted(int(member) for member in members))
        if key not in cache:
            chosen = {locations[index] for index in key}
            cache[key] = float(
                sum(
                    float(data.get("weight", 1.0))
                    for source, target, data in graph.edges(data=True)
                    if source in chosen or target in chosen
                )
            )
        values[row] = cache[key]
    return values


def _gate_required() -> dict:
    path = OUTPUT_DIR / GATE_RESULTS_NAME
    if not path.exists():
        raise RuntimeError("gates have not been run")
    gates = json.loads(path.read_text(encoding="utf-8"))
    if not gates.get("all_passed"):
        raise RuntimeError("gates did not pass; full sweep is blocked")
    if gates.get("preregistration_sha256") != lv.sha256_of(OUTPUT_DIR / PREREGISTRATION_NAME):
        raise RuntimeError("preregistration changed after gates")
    return gates


def build_full_truth(context: Context) -> tuple[dict[str, np.ndarray], dict]:
    """Generate/reuse the 336-state canonical-parent nonlinear truth cache."""
    gates = _gate_required()
    gate_truth = load_truth_cache(OUTPUT_DIR / GATE_TRUTH_NAME)
    scenarios = context.equivalence.n_locations * len(MAGNITUDE_FRACTIONS)
    baseline = np.empty((context.states.num_states, 12), dtype=float)
    leak_heads = np.empty((context.states.num_states, scenarios, 12), dtype=float)
    clean = np.empty_like(leak_heads)
    magnitudes = np.empty((context.states.num_states, scenarios), dtype=float)
    fractions = np.empty_like(magnitudes)
    true_locations = np.empty((context.states.num_states, scenarios), dtype=np.uint8)
    elapsed = np.empty(context.states.num_states, dtype=float)
    completed = np.zeros(context.states.num_states, dtype=bool)
    reused = len(set(map(str, context.states.state_ids)).intersection(gate_truth))
    stage_started = time.perf_counter()
    checkpoint_path = OUTPUT_DIR / TRUTH_CHECKPOINT_NAME
    checkpoint_states_restored = 0
    if checkpoint_path.exists():
        with np.load(checkpoint_path, allow_pickle=False) as checkpoint:
            if np.array_equal(checkpoint["state_ids"], np.asarray(context.states.state_ids, dtype=np.int16)):
                baseline[:] = checkpoint["baseline_sensor_heads"]
                leak_heads[:] = checkpoint["leak_sensor_heads"]
                clean[:] = checkpoint["clean_residuals"]
                magnitudes[:] = checkpoint["magnitudes"]
                fractions[:] = checkpoint["magnitude_fractions"]
                true_locations[:] = checkpoint["true_locations"]
                elapsed[:] = checkpoint["state_elapsed_s"]
                completed[:] = checkpoint["completed"]
                checkpoint_states_restored = int(completed.sum())
                print(f"    restored {int(completed.sum())} parent-truth states from checkpoint", flush=True)

    def store_state(position: int, state_truth: dict) -> None:
        baseline[position] = state_truth["baseline_sensor_heads"]
        leak_heads[position] = state_truth["leak_sensor_heads"]
        clean[position] = state_truth["clean_residuals"]
        magnitudes[position] = state_truth["magnitudes"]
        fractions[position] = state_truth["magnitude_fractions"]
        true_locations[position] = state_truth["true_locations"]
        elapsed[position] = float(state_truth["elapsed_s"])
        completed[position] = True

    def save_checkpoint() -> None:
        np.savez_compressed(
            checkpoint_path,
            state_ids=np.asarray(context.states.state_ids, dtype=np.int16),
            completed=completed,
            baseline_sensor_heads=baseline,
            leak_sensor_heads=leak_heads,
            clean_residuals=clean,
            magnitudes=magnitudes,
            magnitude_fractions=fractions,
            true_locations=true_locations,
            state_elapsed_s=elapsed,
        )
        print(
            f"    parent truth: {int(completed.sum())}/{context.states.num_states} states; "
            f"elapsed {time.perf_counter() - stage_started:.1f}s",
            flush=True,
        )

    pending: list[int] = []
    for position, state_id in enumerate(context.states.state_ids):
        label = str(state_id)
        if completed[position]:
            continue
        if label in gate_truth:
            store_state(position, gate_truth[label])
        else:
            pending.append(position)

    if reused:
        save_checkpoint()
    requested_workers = int(os.environ.get("P4P_TRUTH_WORKERS", "1"))
    worker_count = min(max(1, requested_workers), max(1, os.cpu_count() or 1), len(pending))
    if pending:
        print(f"    dispatching {len(pending)} independent states to {worker_count} workers", flush=True)
        completions_since_checkpoint = 0
        with ProcessPoolExecutor(max_workers=worker_count, initializer=initialise_truth_worker) as executor:
            futures = {executor.submit(generate_truth_state_worker, position): position for position in pending}
            for future in as_completed(futures):
                position, state_truth = future.result()
                store_state(position, state_truth)
                completions_since_checkpoint += 1
                if completions_since_checkpoint >= 6 or bool(np.all(completed)):
                    save_checkpoint()
                    completions_since_checkpoint = 0
        if completions_since_checkpoint:
            save_checkpoint()
    if not bool(np.all(completed)):
        raise RuntimeError(f"parent truth incomplete after worker pool: {int(completed.sum())}/{len(completed)}")
    np.savez_compressed(
        OUTPUT_DIR / TRUTH_NAME,
        state_ids=np.asarray(context.states.state_ids, dtype=np.int16),
        baseline_sensor_heads=baseline,
        leak_sensor_heads=leak_heads,
        clean_residuals=clean,
        magnitudes=magnitudes,
        magnitude_fractions=fractions,
        true_locations=true_locations,
        state_elapsed_s=elapsed,
    )
    summary = {
        "states": context.states.num_states,
        "scenarios_per_state": scenarios,
        "nonlinear_leak_scenarios": context.states.num_states * scenarios,
        "gate_states_reused": reused,
        "checkpoint_states_restored": checkpoint_states_restored,
        "truth_worker_count": worker_count,
        "incremental_stage_wall_s": time.perf_counter() - stage_started,
        "measured_truth_generation_s": float(np.sum(elapsed)),
        "gate_result_sha256": lv.sha256_of(OUTPUT_DIR / GATE_RESULTS_NAME),
        "gate_truth_sha256": gates["truth_cache_sha256"],
    }
    return {
        "baseline_sensor_heads": baseline,
        "leak_sensor_heads": leak_heads,
        "clean_residuals": clean,
        "magnitudes": magnitudes,
        "magnitude_fractions": fractions,
        "true_locations": true_locations,
        "state_elapsed_s": elapsed,
    }, summary


def build_noise(context: Context, scenarios: int) -> np.ndarray:
    path = OUTPUT_DIR / NOISE_NAME
    noise = np.lib.format.open_memmap(
        path,
        mode="w+",
        dtype=np.float32,
        shape=(context.states.num_states, N_NOISE_REPLICATES, scenarios, 12),
    )
    for position, state_id in enumerate(context.states.state_ids):
        rng = np.random.default_rng(state_seed(str(state_id), STUDY_SEED))
        noise[position] = rng.normal(0.0, NOISE_SD_M, size=(N_NOISE_REPLICATES, scenarios, 12)).astype(np.float32)
    noise.flush()
    return noise


def observation_case_rows() -> list[dict]:
    rows = [{"observation_case_index": 0, "noise_condition": "no_noise", "replicate": 0, "noise_sd_m": 0.0}]
    rows.extend(
        {
            "observation_case_index": replicate + 1,
            "noise_condition": "sensor_noise_0p1mm",
            "replicate": replicate,
            "noise_sd_m": NOISE_SD_M,
        }
        for replicate in range(N_NOISE_REPLICATES)
    )
    return rows


def run_full(context: Context) -> dict:
    _gate_required()
    truth, truth_runtime = build_full_truth(context)
    scenarios = truth["clean_residuals"].shape[1]
    observation_cases = 1 + N_NOISE_REPLICATES
    noise = build_noise(context, scenarios)

    shape_scores = (
        len(lv.ARMS),
        len(lv.METHODS),
        context.states.num_states,
        observation_cases,
        scenarios,
        context.equivalence.n_records,
    )
    shape_record_order = shape_scores
    shape_location_order = shape_scores[:-1] + (context.equivalence.n_locations,)
    scores_store = np.lib.format.open_memmap(OUTPUT_DIR / RAW_SCORES_NAME, mode="w+", dtype=np.float32, shape=shape_scores)
    record_order_store = np.lib.format.open_memmap(OUTPUT_DIR / RAW_ORDER_NAME, mode="w+", dtype=np.uint8, shape=shape_record_order)
    location_order_store = np.lib.format.open_memmap(
        OUTPUT_DIR / LOCATION_ORDER_NAME, mode="w+", dtype=np.uint8, shape=shape_location_order
    )

    accumulator = TrialAccumulator()
    confusion = np.zeros(
        (
            len(lv.ARMS),
            len(lv.METHODS),
            len(NOISE_CASES),
            context.equivalence.n_locations,
            context.equivalence.n_locations,
        ),
        dtype=np.int64,
    )
    state_rows: list[dict] = []
    solver_rows: list[dict] = []
    burden_cache: dict[tuple[int, ...], float] = {}
    inverse_seconds = np.zeros((len(lv.ARMS), len(lv.METHODS)), dtype=float)
    full_started = time.perf_counter()

    for state_position, state_id in enumerate(context.states.state_ids):
        clean = truth["clean_residuals"][state_position]
        observations = np.concatenate([clean[None, :, :], clean[None, :, :] + np.asarray(noise[state_position], dtype=float)], axis=0)
        flat_observations = observations.reshape(observation_cases * scenarios, 12)
        flat_magnitudes = np.tile(truth["magnitudes"][state_position], observation_cases)
        flat_truth = np.tile(truth["true_locations"][state_position], observation_cases).astype(int)
        flat_fractions = np.tile(truth["magnitude_fractions"][state_position], observation_cases)
        flat_case = np.repeat(np.arange(observation_cases), scenarios)
        keys = scenario_keys(str(state_id), len(flat_observations), salt=9)
        record_priority = lv.tie_priorities(keys, context.equivalence.n_records, TIEBREAK_SEED)
        location_priority = lv.tie_priorities(keys, context.equivalence.n_locations, TIEBREAK_SEED)

        for arm_position, arm_name in enumerate(lv.ARMS):
            matrix = np.asarray(context.sensitivities[arm_name][state_position + 1], dtype=float)
            for method_position, method in enumerate(lv.METHODS):
                started = time.perf_counter()
                scores, diagnostics = lv.score_estimator(method, matrix, flat_observations, SCORE_CONFIG, flat_magnitudes)
                inverse_seconds[arm_position, method_position] += time.perf_counter() - started
                record_order, exact_ties, near_ties = lv.tolerance_rank_order(scores, record_priority)
                location_scores = context.equivalence.aggregate_scores(scores, method)
                location_order, _, _ = lv.tolerance_rank_order(location_scores, location_priority)

                scores_store[arm_position, method_position, state_position] = scores.reshape(
                    observation_cases, scenarios, context.equivalence.n_records
                ).astype(np.float32)
                record_order_store[arm_position, method_position, state_position] = record_order.reshape(
                    observation_cases, scenarios, context.equivalence.n_records
                )
                location_order_store[arm_position, method_position, state_position] = location_order.reshape(
                    observation_cases, scenarios, context.equivalence.n_locations
                )

                predicted_record = record_order[:, 0].astype(int)
                predicted_location = location_order[:, 0].astype(int)
                rows = np.arange(len(flat_truth))
                top1 = predicted_location == flat_truth
                distance_m = context.length[flat_truth, predicted_location]
                hop = context.hop[flat_truth, predicted_location]
                rank = np.argmax(location_order == flat_truth[:, None], axis=1) + 1
                raw_top1 = context.equivalence.raw_exact_credit(predicted_record, flat_truth)
                raw_top3 = context.equivalence.raw_topk_credit(record_order, flat_truth, 3)
                raw_top5 = context.equivalence.raw_topk_credit(record_order, flat_truth, 5)
                top3 = np.any(location_order[:, :3] == flat_truth[:, None], axis=1)
                top5 = np.any(location_order[:, :5] == flat_truth[:, None], axis=1)
                burden3 = burden_from_orders(
                    context.parent_graph, context.equivalence.location_parent_node_ids, location_order, 3, burden_cache
                )
                burden5 = burden_from_orders(
                    context.parent_graph, context.equivalence.location_parent_node_ids, location_order, 5, burden_cache
                )

                if method in lv.COEFFICIENT_METHODS:
                    truth_coefficient = location_scores[rows, flat_truth]
                    total_mass = np.sum(location_scores, axis=1)
                    incorrect_mass = total_mass - truth_coefficient
                    magnitude_abs_error = np.abs(truth_coefficient - flat_magnitudes)
                    magnitude_relative_error = magnitude_abs_error / np.maximum(flat_magnitudes, np.finfo(float).tiny)
                    support = location_scores > lv.SUPPORT_TOL
                    support_size = np.sum(support, axis=1)
                    support_recall = support[rows, flat_truth]
                    support_precision = np.where(support_recall, 1.0 / np.maximum(support_size, 1), 0.0)
                else:
                    nan = np.full(len(flat_truth), np.nan)
                    truth_coefficient = total_mass = incorrect_mass = nan
                    magnitude_abs_error = magnitude_relative_error = nan
                    support_size = support_recall = support_precision = nan

                for noise_position, (noise_name, case_selector) in enumerate(
                    (("no_noise", flat_case == 0), ("sensor_noise_0p1mm", flat_case > 0))
                ):
                    for fraction in MAGNITUDE_FRACTIONS:
                        selected_fraction = case_selector & np.isclose(flat_fractions, fraction, rtol=0.0, atol=0.0)
                        for location in range(context.equivalence.n_locations):
                            selected = selected_fraction & (flat_truth == location)
                            key = (arm_name, method, noise_name, float(fraction), int(location))
                            accumulator.add(
                                key,
                                top1=top1[selected],
                                raw_top1=raw_top1[selected],
                                raw_top3=raw_top3[selected],
                                raw_top5=raw_top5[selected],
                                distance_m=distance_m[selected].astype(np.float32),
                                hop=hop[selected].astype(np.float32),
                                rank=rank[selected].astype(np.uint8),
                                top3=top3[selected],
                                top5=top5[selected],
                                burden3_m=burden3[selected],
                                burden5_m=burden5[selected],
                                support_recall=support_recall[selected],
                                support_precision=support_precision[selected],
                                support_size=support_size[selected],
                                magnitude_abs_error=magnitude_abs_error[selected],
                                magnitude_relative_error=magnitude_relative_error[selected],
                                truth_location_coefficient=truth_coefficient[selected],
                                total_coefficient_mass=total_mass[selected],
                                incorrect_coefficient_mass=incorrect_mass[selected],
                            )
                    selected_noise = case_selector
                    state_key = (arm_name, method, noise_name, int(state_id))
                    state_acc = TrialAccumulator()
                    state_acc.add(
                        state_key,
                        top1=top1[selected_noise],
                        raw_top1=raw_top1[selected_noise],
                        raw_top3=raw_top3[selected_noise],
                        raw_top5=raw_top5[selected_noise],
                        distance_m=distance_m[selected_noise],
                        hop=hop[selected_noise],
                        rank=rank[selected_noise],
                        top3=top3[selected_noise],
                        top5=top5[selected_noise],
                        burden3_m=burden3[selected_noise],
                        burden5_m=burden5[selected_noise],
                        support_recall=support_recall[selected_noise],
                        support_precision=support_precision[selected_noise],
                        support_size=support_size[selected_noise],
                        magnitude_abs_error=magnitude_abs_error[selected_noise],
                        magnitude_relative_error=magnitude_relative_error[selected_noise],
                        truth_location_coefficient=truth_coefficient[selected_noise],
                        total_coefficient_mass=total_mass[selected_noise],
                        incorrect_coefficient_mass=incorrect_mass[selected_noise],
                    )
                    state_rows.append(
                        {
                            "arm": arm_name,
                            "estimator": method,
                            "noise_condition": noise_name,
                            "state_id": int(state_id),
                            **summarise_accumulator(state_acc, state_key),
                        }
                    )
                    for truth_location, predicted in zip(flat_truth[selected_noise], predicted_location[selected_noise]):
                        confusion[arm_position, method_position, noise_position, truth_location, predicted] += 1

                solver_rows.append(
                    {
                        "arm": arm_name,
                        "estimator": method,
                        "state_id": int(state_id),
                        "n_rows": int(len(flat_observations)),
                        "solver": diagnostics["solver"],
                        "n_fallback": int(diagnostics["n_fallback"]),
                        "n_unconverged": int(diagnostics["n_unconverged"]),
                        "max_kkt_violation": diagnostics["max_kkt_violation"],
                        "exact_top_ties": int(np.sum(exact_ties > 1)),
                        "near_top_ties": int(np.sum(near_ties > 1)),
                    }
                )
        if (state_position + 1) % 12 == 0:
            print(
                f"    estimators: {state_position + 1}/{context.states.num_states} states; "
                f"elapsed {time.perf_counter() - full_started:.1f}s",
                flush=True,
            )

    scores_store.flush()
    record_order_store.flush()
    location_order_store.flush()
    noise.flush()

    candidate_rows: list[dict] = []
    for key in sorted(accumulator.values):
        arm_name, method, noise_name, fraction, location = key
        candidate_rows.append(
            {
                "arm": arm_name,
                "estimator": method,
                "noise_condition": noise_name,
                "magnitude_fraction": fraction,
                "true_location_index": location,
                "true_parent_node_id": context.equivalence.location_parent_node_ids[location],
                "true_candidate_ids": ";".join(
                    context.equivalence.candidate_ids[index] for index in context.equivalence.location_to_records[location]
                ),
                **summarise_accumulator(accumulator, key),
            }
        )
    candidate_frame = pd.DataFrame(candidate_rows)
    candidate_frame.to_csv(OUTPUT_DIR / "candidate_level_metrics.csv", index=False)
    pd.DataFrame(state_rows).to_csv(OUTPUT_DIR / "state_level_metrics.csv", index=False)
    pd.DataFrame(solver_rows).to_csv(OUTPUT_DIR / "solver_diagnostics.csv", index=False)

    point_rows: list[dict] = []
    noise_rows: list[dict] = []
    set_rows: list[dict] = []
    for arm_name in lv.ARMS:
        for method in lv.METHODS:
            for noise_name in NOISE_CASES:
                noise_subset = candidate_frame[
                    (candidate_frame["arm"] == arm_name)
                    & (candidate_frame["estimator"] == method)
                    & (candidate_frame["noise_condition"] == noise_name)
                ]
                noise_rows.append(
                    {
                        "arm": arm_name,
                        "estimator": method,
                        "noise_condition": noise_name,
                        "location_equivalence_top1_macro": float(noise_subset["location_equivalence_top1"].mean()),
                        "raw_exact_record_top1_macro": float(noise_subset["raw_exact_record_top1"].mean()),
                        "location_top3_recall_macro": float(noise_subset["location_top3_recall"].mean()),
                        "location_top5_recall_macro": float(noise_subset["location_top5_recall"].mean()),
                        "median_of_candidate_median_parent_distance_m": float(noise_subset["median_parent_distance_m"].median()),
                        "p90_of_candidate_p90_parent_distance_m": float(noise_subset["p90_parent_distance_m"].quantile(0.9)),
                    }
                )
                for fraction in MAGNITUDE_FRACTIONS:
                    subset = noise_subset[np.isclose(noise_subset["magnitude_fraction"], fraction)]
                    point_rows.append(
                        {
                            "arm": arm_name,
                            "estimator": method,
                            "noise_condition": noise_name,
                            "magnitude_fraction": fraction,
                            "location_equivalence_top1_macro": float(subset["location_equivalence_top1"].mean()),
                            "raw_exact_record_top1_macro": float(subset["raw_exact_record_top1"].mean()),
                            "median_parent_distance_m_across_locations": float(subset["median_parent_distance_m"].median()),
                            "p90_parent_distance_m_across_locations": float(subset["p90_parent_distance_m"].quantile(0.9)),
                            "median_true_location_rank_across_locations": float(subset["median_true_location_rank"].median()),
                        }
                    )
                    for k in (3, 5):
                        set_rows.append(
                            {
                                "arm": arm_name,
                                "estimator": method,
                                "noise_condition": noise_name,
                                "magnitude_fraction": fraction,
                                "k": k,
                                "truth_location_recall_macro": float(subset[f"location_top{k}_recall"].mean()),
                                "raw_record_recall_macro": float(subset[f"raw_record_top{k}_recall"].mean()),
                                "mean_survey_burden_m": float(subset[f"mean_top{k}_survey_burden_m"].mean()),
                                "shortlist_size": k,
                                "support_recall": float(subset["support_recall"].mean()),
                                "support_precision": float(subset["support_precision"].mean()),
                                "mean_support_size": float(subset["mean_support_size"].mean()),
                            }
                        )

    pd.DataFrame(point_rows).to_csv(OUTPUT_DIR / "point_metrics.csv", index=False)
    pd.DataFrame(set_rows).to_csv(OUTPUT_DIR / "set_metrics.csv", index=False)
    pd.DataFrame(noise_rows).to_csv(OUTPUT_DIR / "noise_level_metrics.csv", index=False)
    pd.DataFrame(observation_case_rows()).to_csv(OUTPUT_DIR / "observation_case_index.csv", index=False)

    observation_rows: list[dict] = []
    for state_position, state_id in enumerate(context.states.state_ids):
        for scenario in range(scenarios):
            location = int(truth["true_locations"][state_position, scenario])
            observation_rows.append(
                {
                    "state_index": state_position,
                    "state_id": int(state_id),
                    "scenario_index": scenario,
                    "true_location_index": location,
                    "true_parent_node_id": context.equivalence.location_parent_node_ids[location],
                    "true_candidate_ids": ";".join(
                        context.equivalence.candidate_ids[index] for index in context.equivalence.location_to_records[location]
                    ),
                    "true_leak_magnitude_m3s": truth["magnitudes"][state_position, scenario],
                    "magnitude_fraction_of_state_total_consumption": truth["magnitude_fractions"][state_position, scenario],
                }
            )
    pd.DataFrame(observation_rows).to_csv(OUTPUT_DIR / "observation_index.csv", index=False)

    location_rows = [
        {
            "location_index": location,
            "parent_node_id": parent_node_id,
            "candidate_ids": ";".join(
                context.equivalence.candidate_ids[index] for index in context.equivalence.location_to_records[location]
            ),
        }
        for location, parent_node_id in enumerate(context.equivalence.location_parent_node_ids)
    ]
    pd.DataFrame(location_rows).to_csv(OUTPUT_DIR / "unique_location_index.csv", index=False)

    confusion_rows: list[dict] = []
    for arm_position, arm_name in enumerate(lv.ARMS):
        for method_position, method in enumerate(lv.METHODS):
            for noise_position, noise_name in enumerate(NOISE_CASES):
                for truth_location in range(context.equivalence.n_locations):
                    for predicted_location in range(context.equivalence.n_locations):
                        confusion_rows.append(
                            {
                                "arm": arm_name,
                                "estimator": method,
                                "noise_condition": noise_name,
                                "true_location_index": truth_location,
                                "true_parent_node_id": context.equivalence.location_parent_node_ids[truth_location],
                                "predicted_location_index": predicted_location,
                                "predicted_parent_node_id": context.equivalence.location_parent_node_ids[predicted_location],
                                "count": int(confusion[arm_position, method_position, noise_position, truth_location, predicted_location]),
                            }
                        )
    pd.DataFrame(confusion_rows).to_csv(OUTPUT_DIR / "unique_location_confusion.csv", index=False)

    runtime_rows = [
        {
            "stage": "truth_generation",
            "arm": "parent",
            "estimator": "",
            "total_s": truth_runtime["measured_truth_generation_s"],
            "scenario_count": truth_runtime["nonlinear_leak_scenarios"],
            "median_s_per_state": float(np.median(truth["state_elapsed_s"])),
            "mean_s_per_scenario": truth_runtime["measured_truth_generation_s"] / truth_runtime["nonlinear_leak_scenarios"],
        }
    ]
    for arm_position, arm_name in enumerate(lv.ARMS):
        for method_position, method in enumerate(lv.METHODS):
            runtime_rows.append(
                {
                    "stage": "inverse",
                    "arm": arm_name,
                    "estimator": method,
                    "total_s": inverse_seconds[arm_position, method_position],
                    "scenario_count": context.states.num_states * observation_cases * scenarios,
                    "median_s_per_state": float("nan"),
                    "mean_s_per_scenario": inverse_seconds[arm_position, method_position]
                    / (context.states.num_states * observation_cases * scenarios),
                }
            )
    pd.DataFrame(runtime_rows).to_csv(OUTPUT_DIR / "runtime_summary.csv", index=False)

    full_summary = {
        "dataset_id": DATASET_ID,
        "generated_at": now_iso(),
        "states": context.states.num_states,
        "unique_locations": context.equivalence.n_locations,
        "raw_candidate_records": context.equivalence.n_records,
        "magnitudes": len(MAGNITUDE_FRACTIONS),
        "observation_cases": observation_cases,
        "primary_unique_observations": context.states.num_states * scenarios * observation_cases,
        "raw_estimator_rows": int(np.prod(shape_scores[:-1])),
        "truth_runtime": truth_runtime,
        "inverse_stage_wall_s": time.perf_counter() - full_started,
        "array_shapes": {
            RAW_SCORES_NAME: list(shape_scores),
            RAW_ORDER_NAME: list(shape_record_order),
            LOCATION_ORDER_NAME: list(shape_location_order),
            NOISE_NAME: list(noise.shape),
        },
    }
    write_json(OUTPUT_DIR / "full_run_summary.json", full_summary)
    return full_summary


def parent_exact_full_check(context: Context) -> dict:
    scores = np.load(OUTPUT_DIR / RAW_SCORES_NAME, mmap_mode="r")
    record_order = np.load(OUTPUT_DIR / RAW_ORDER_NAME, mmap_mode="r")
    location_order = np.load(OUTPUT_DIR / LOCATION_ORDER_NAME, mmap_mode="r")
    rows: list[dict] = []
    parent_position = lv.ARMS.index("parent")
    exact_position = lv.ARMS.index("exact_reduced")

    def storage_close(left_values: np.ndarray, right_values: np.ndarray) -> bool:
        """Compare retained float32 scores at a row-relative resolution floor."""
        left_rows = np.asarray(left_values, dtype=float).reshape(-1, left_values.shape[-1])
        right_rows = np.asarray(right_values, dtype=float).reshape(-1, right_values.shape[-1])
        row_scale = np.maximum(
            np.maximum(np.max(np.abs(left_rows), axis=1), np.max(np.abs(right_rows), axis=1)),
            1.0,
        )[:, None]
        storage_rtol = max(GATE_SCORE_RTOL, 4.0 * float(np.finfo(np.float32).eps))
        return bool(np.all(np.abs(left_rows - right_rows) <= GATE_SCORE_ATOL + storage_rtol * row_scale))

    for method_position, method in enumerate(lv.METHODS):
        left = scores[parent_position, method_position]
        right = scores[exact_position, method_position]
        max_abs = 0.0
        max_relative = 0.0
        max_singleton_abs = 0.0
        max_location_abs = 0.0
        singleton_close = True
        location_close = True
        singleton_records = np.asarray(
            [records[0] for records in context.equivalence.location_to_records if len(records) == 1],
            dtype=int,
        )
        for state in range(left.shape[0]):
            left_state = np.asarray(left[state], dtype=float)
            right_state = np.asarray(right[state], dtype=float)
            delta = float(np.max(np.abs(left_state - right_state)))
            scale = max(float(np.max(np.abs(left_state))), 1.0)
            max_abs = max(max_abs, delta)
            max_relative = max(max_relative, delta / scale)
            singleton_delta = float(np.max(np.abs(left_state[..., singleton_records] - right_state[..., singleton_records])))
            max_singleton_abs = max(max_singleton_abs, singleton_delta)
            singleton_close = singleton_close and storage_close(
                left_state[..., singleton_records],
                right_state[..., singleton_records],
            )
            left_location = context.equivalence.aggregate_scores(left_state, method)
            right_location = context.equivalence.aggregate_scores(right_state, method)
            max_location_abs = max(max_location_abs, float(np.max(np.abs(left_location - right_location))))
            location_close = location_close and storage_close(left_location, right_location)
        same_raw_order = bool(np.array_equal(record_order[parent_position, method_position], record_order[exact_position, method_position]))
        same_location_order = bool(
            np.array_equal(location_order[parent_position, method_position], location_order[exact_position, method_position])
        )
        rows.append(
            {
                "estimator": method,
                "same_raw_record_ranking": same_raw_order,
                "same_unique_location_ranking": same_location_order,
                "max_abs_score_difference_float32_storage": max_abs,
                "max_relative_score_difference_float32_storage": max_relative,
                "max_abs_singleton_record_score_difference_float32_storage": max_singleton_abs,
                "max_abs_location_score_difference_float32_storage": max_location_abs,
                "duplicate_allocation_nonidentifiability_observed": bool(
                    method in lv.COEFFICIENT_METHODS and not same_raw_order and same_location_order
                ),
                "equivalence_aware_continuous_scores_passed": bool(singleton_close and location_close),
                "stored_score_tolerance": (
                    "atol=2e-10 plus row_scale * max(rtol=2e-8, four float32 eps); gate-time float64 tolerances unchanged"
                ),
                "passed": bool(same_location_order and singleton_close and location_close),
            }
        )
    write_csv(OUTPUT_DIR / "parent_exact_full_equivalence_check.csv", rows)
    return {"all_passed": all(row["passed"] for row in rows), "rows": rows}


def structural_diagnostics(context: Context) -> dict:
    candidate = pd.read_csv(OUTPUT_DIR / "candidate_level_metrics.csv")
    confusion = pd.read_csv(OUTPUT_DIR / "unique_location_confusion.csv")
    states = pd.read_csv(OUTPUT_DIR / "state_level_metrics.csv")
    noise = pd.read_csv(OUTPUT_DIR / "noise_level_metrics.csv")

    c1 = candidate[candidate["true_parent_node_id"] == "PN0399"].copy()
    c1.to_csv(OUTPUT_DIR / "c1_diagnostic.csv", index=False)

    c2c8 = confusion[
        confusion["true_parent_node_id"].isin(["PN0048", "PN0019"]) & confusion["predicted_parent_node_id"].isin(["PN0048", "PN0019"])
    ].copy()
    totals = (
        confusion.groupby(["arm", "estimator", "noise_condition", "true_parent_node_id"], as_index=False)["count"]
        .sum()
        .rename(columns={"count": "truth_total"})
    )
    c2c8 = c2c8.merge(totals, on=["arm", "estimator", "noise_condition", "true_parent_node_id"], how="left")
    c2c8["confusion_rate"] = c2c8["count"] / c2c8["truth_total"].clip(lower=1)
    c2c8.to_csv(OUTPUT_DIR / "c2_c8_confusion.csv", index=False)

    principal = noise[noise["noise_condition"] == "sensor_noise_0p1mm"].copy()
    pivot = principal.pivot(index="estimator", columns="arm", values="location_equivalence_top1_macro")
    gaps = (pivot["map_reduced"] - pivot["parent"]).to_dict()
    exact_gaps = (pivot["exact_reduced"] - pivot["parent"]).to_dict()
    nearest_gap = float(gaps["nearest_signature"])
    amplitude_methods = ["ridge", "lasso", "nnls_bvls", "oracle_ml"]
    h2_supported = all(nearest_gap >= float(gaps[method]) for method in amplitude_methods)

    map_c1 = c1[(c1["arm"] == "map_reduced") & (c1["noise_condition"] == "sensor_noise_0p1mm")]
    map_other = candidate[
        (candidate["arm"] == "map_reduced")
        & (candidate["noise_condition"] == "sensor_noise_0p1mm")
        & (candidate["true_parent_node_id"] != "PN0399")
    ]
    c1_top1 = float(map_c1["location_equivalence_top1"].mean())
    other_top1 = float(map_other["location_equivalence_top1"].mean())

    cross_pair = c2c8[c2c8["true_parent_node_id"] != c2c8["predicted_parent_node_id"]]
    map_pair_rate = float(
        cross_pair[(cross_pair["arm"] == "map_reduced") & (cross_pair["noise_condition"] == "sensor_noise_0p1mm")]["confusion_rate"].mean()
    )
    parent_pair_rate = float(
        cross_pair[(cross_pair["arm"] == "parent") & (cross_pair["noise_condition"] == "sensor_noise_0p1mm")]["confusion_rate"].mean()
    )

    noisy_states = states[states["noise_condition"] == "sensor_noise_0p1mm"]
    state_pivot = noisy_states.pivot_table(index=["estimator", "state_id"], columns="arm", values="location_equivalence_top1").reset_index()
    state_pivot["map_minus_parent"] = state_pivot["map_reduced"] - state_pivot["parent"]
    state_pivot.to_csv(OUTPUT_DIR / "state_level_parent_map_gap.csv", index=False)
    worst_state_rows = (
        state_pivot.sort_values("map_minus_parent")
        .groupby("estimator", as_index=False)
        .first()[["estimator", "state_id", "map_minus_parent"]]
        .to_dict(orient="records")
    )
    selected_state_rows = state_pivot[state_pivot["state_id"].isin([9, 114, 195])].to_dict(orient="records")

    return {
        "parent_map_top1_gap_noisy": {method: float(value) for method, value in gaps.items()},
        "parent_exact_top1_gap_noisy": {method: float(value) for method, value in exact_gaps.items()},
        "H2_nearest_signature_robustness": {
            "supported": h2_supported,
            "nearest_signature_map_minus_parent": nearest_gap,
            "amplitude_sensitive_map_minus_parent": {method: float(gaps[method]) for method in amplitude_methods},
        },
        "H3_amplitude_sensitive_degradation": {
            "supported": all(float(gaps[method]) < 0.0 for method in amplitude_methods),
            "gaps": {method: float(gaps[method]) for method in amplitude_methods},
        },
        "H4_C1_near_unobservability": {
            "map_c1_top1": c1_top1,
            "map_other_locations_top1": other_top1,
            "supported": c1_top1 < other_top1,
        },
        "H5_C2_C8_confusion": {
            "map_cross_confusion_rate": map_pair_rate,
            "parent_cross_confusion_rate": parent_pair_rate,
            "supported": map_pair_rate > parent_pair_rate,
        },
        "H6_state_robustness": {
            "states_with_map_below_parent": int(np.sum(state_pivot["map_minus_parent"] < 0.0)),
            "state_estimator_rows": int(len(state_pivot)),
            "supported": bool(np.mean(state_pivot["map_minus_parent"] < 0.0) > 0.75),
            "worst_states_by_estimator": worst_state_rows,
            "preidentified_states": selected_state_rows,
        },
    }


def make_plots(context: Context) -> list[str]:
    figures = OUTPUT_DIR / "figures"
    figures.mkdir(exist_ok=True)
    noise = pd.read_csv(OUTPUT_DIR / "noise_level_metrics.csv")
    candidate = pd.read_csv(OUTPUT_DIR / "candidate_level_metrics.csv")
    set_metrics = pd.read_csv(OUTPUT_DIR / "set_metrics.csv")
    c2c8 = pd.read_csv(OUTPUT_DIR / "c2_c8_confusion.csv")
    runtime = pd.read_csv(OUTPUT_DIR / "runtime_summary.csv")
    palette = {"parent": "#315A7D", "exact_reduced": "#D3A13B", "map_reduced": "#C56B4E"}
    labels = {"parent": "Parent", "exact_reduced": "Exact reduced", "map_reduced": "Map reduced"}
    method_labels = {
        "nearest_signature": "Nearest signature",
        "ridge": "Ridge",
        "lasso": "LASSO",
        "nnls_bvls": "NNLS (BVLS)",
        "oracle_ml": "Oracle MF",
    }
    method_order = list(lv.METHODS)
    generated: list[str] = []

    def save(name: str) -> None:
        plt.tight_layout()
        for suffix in ("png", "pdf"):
            path = figures / f"{name}.{suffix}"
            plt.savefig(path, dpi=180, bbox_inches="tight")
            generated.append(f"figures/{path.name}")
        plt.close()

    # A: Top-1 by noise and arm, faceted by estimator.
    fig, axes = plt.subplots(1, 5, figsize=(15, 3.4), sharey=True)
    x = np.arange(len(NOISE_CASES))
    for axis, method in zip(axes, method_order):
        for arm in lv.ARMS:
            subset = noise[(noise["estimator"] == method) & (noise["arm"] == arm)].set_index("noise_condition")
            axis.plot(
                x,
                [subset.loc[condition, "location_equivalence_top1_macro"] for condition in NOISE_CASES],
                marker="o" if arm != "exact_reduced" else "s",
                linestyle="-" if arm != "exact_reduced" else "--",
                color=palette[arm],
                label=labels[arm],
            )
        axis.set_title(method_labels[method])
        axis.set_xticks(x, ["NN0", "0.1 mm"])
        axis.set_ylim(0, 1)
        axis.grid(axis="y", color="#D9D9D9", linewidth=0.6)
    axes[0].set_ylabel("Unique-location Top-1")
    axes[-1].legend(frameon=False, fontsize=8, loc="best")
    fig.suptitle("Estimator performance by inverse network")
    save("A_estimator_performance_by_network")

    # B: Top-5 recall versus survey burden at the principal noise condition.
    fig, axis = plt.subplots(figsize=(8, 5))
    subset = (
        set_metrics[(set_metrics["noise_condition"] == "sensor_noise_0p1mm") & (set_metrics["k"] == 5)]
        .groupby(["arm", "estimator"], as_index=False)
        .mean(numeric_only=True)
    )
    parent_exact = subset[subset["arm"].isin(["parent", "exact_reduced"])].groupby("estimator", as_index=False).mean(numeric_only=True)
    map_rows = subset[subset["arm"] == "map_reduced"]
    axis.scatter(
        parent_exact["mean_survey_burden_m"],
        parent_exact["truth_location_recall_macro"],
        color=palette["exact_reduced"],
        edgecolor=palette["parent"],
        linewidth=1.5,
        marker="s",
        label="Parent / Exact (overlap)",
        s=60,
    )
    axis.scatter(
        map_rows["mean_survey_burden_m"],
        map_rows["truth_location_recall_macro"],
        color=palette["map_reduced"],
        label=labels["map_reduced"],
        s=55,
    )
    label_offsets = {
        "nnls_bvls": (5, 6),
        "nearest_signature": (5, 5),
        "ridge": (5, 4),
        "lasso": (5, -12),
        "oracle_ml": (5, -11),
    }
    for _, row in parent_exact.iterrows():
        axis.annotate(
            method_labels[row["estimator"]],
            (row["mean_survey_burden_m"], row["truth_location_recall_macro"]),
            fontsize=7,
            xytext=label_offsets[row["estimator"]],
            textcoords="offset points",
        )
    for _, row in map_rows.iterrows():
        dx, dy = label_offsets[row["estimator"]]
        axis.annotate(
            method_labels[row["estimator"]],
            (row["mean_survey_burden_m"], row["truth_location_recall_macro"]),
            fontsize=7,
            xytext=(dx, -dy if dy != 0 else -8),
            textcoords="offset points",
        )
    axis.set_xlabel("Mean parent-network survey burden for Top-5 (m)")
    axis.set_ylabel("Unique-location Top-5 recall")
    axis.set_ylim(0, 1.02)
    axis.grid(color="#D9D9D9", linewidth=0.6)
    axis.legend(frameon=False)
    axis.set_title("Ranked shortlist recall and inspection burden (0.1 mm noise)")
    save("B_ranked_set_performance")

    # C: candidate-level distance distribution summaries.
    fig, axis = plt.subplots(figsize=(10, 5))
    subset = (
        candidate[candidate["noise_condition"] == "sensor_noise_0p1mm"]
        .groupby(["arm", "estimator"], as_index=False)
        .agg(median_distance=("median_parent_distance_m", "median"), p90_distance=("p90_parent_distance_m", "median"))
    )
    width = 0.24
    for arm_index, arm in enumerate(lv.ARMS):
        arm_rows = subset[subset["arm"] == arm].set_index("estimator").loc[method_order]
        positions = np.arange(len(method_order)) + (arm_index - 1) * width
        axis.bar(positions, arm_rows["median_distance"], width=width, color=palette[arm], label=labels[arm])
        axis.vlines(positions, arm_rows["median_distance"], arm_rows["p90_distance"], color="#333333", linewidth=1)
    axis.set_xticks(np.arange(len(method_order)), [method_labels[m] for m in method_order], rotation=20, ha="right")
    axis.set_ylabel("Canonical-parent pipe distance (m)")
    axis.set_title("Physical localisation distance (median bars; p90 stems, 0.1 mm noise)")
    axis.grid(axis="y", color="#D9D9D9", linewidth=0.6)
    axis.legend(frameon=False)
    save("C_physical_localisation_distance")

    # D: C1 Top-1 by estimator, arm, and noise.
    c1 = (
        candidate[candidate["true_parent_node_id"] == "PN0399"]
        .groupby(["arm", "estimator", "noise_condition"], as_index=False)
        .mean(numeric_only=True)
    )
    fig, axes = plt.subplots(1, 2, figsize=(11, 4), sharey=True)
    for axis, noise_name in zip(axes, NOISE_CASES):
        panel = c1[c1["noise_condition"] == noise_name]
        for arm_index, arm in enumerate(lv.ARMS):
            values = panel[panel["arm"] == arm].set_index("estimator").loc[method_order]
            axis.bar(
                np.arange(len(method_order)) + (arm_index - 1) * width,
                values["location_equivalence_top1"],
                width=width,
                color=palette[arm],
                label=labels[arm],
            )
        axis.set_title("NN0" if noise_name == "no_noise" else "0.1 mm noise")
        axis.set_xticks(np.arange(len(method_order)), [method_labels[m] for m in method_order], rotation=25, ha="right")
        axis.grid(axis="y", color="#D9D9D9", linewidth=0.6)
    axes[0].set_ylabel("C1 / PN0399 Top-1")
    axes[-1].legend(frameon=False, fontsize=8)
    fig.suptitle("C1 near-observability diagnostic")
    save("D_c1_diagnostic")

    # E: C2/C8 cross-confusion rate.
    cross = c2c8[c2c8["true_parent_node_id"] != c2c8["predicted_parent_node_id"]]
    cross = cross[cross["noise_condition"] == "sensor_noise_0p1mm"].groupby(["arm", "estimator"], as_index=False)["confusion_rate"].mean()
    fig, axis = plt.subplots(figsize=(10, 4.8))
    for arm_index, arm in enumerate(lv.ARMS):
        values = cross[cross["arm"] == arm].set_index("estimator").loc[method_order]
        axis.bar(
            np.arange(len(method_order)) + (arm_index - 1) * width,
            values["confusion_rate"],
            width=width,
            color=palette[arm],
            label=labels[arm],
        )
    axis.set_xticks(np.arange(len(method_order)), [method_labels[m] for m in method_order], rotation=20, ha="right")
    axis.set_ylabel("Mean C2/C8 cross-confusion rate")
    axis.set_ylim(0, max(0.02, float(cross["confusion_rate"].max()) * 1.25))
    axis.set_title("C2 / C8 confusion (0.1 mm noise)")
    axis.grid(axis="y", color="#D9D9D9", linewidth=0.6)
    axis.legend(frameon=False)
    save("E_c2_c8_confusion")

    # F: measured inverse runtime versus noisy Top-1.
    inverse = runtime[runtime["stage"] == "inverse"].merge(
        noise[noise["noise_condition"] == "sensor_noise_0p1mm"],
        left_on=["arm", "estimator"],
        right_on=["arm", "estimator"],
    )
    fig, axis = plt.subplots(figsize=(8, 5))
    parent_exact = inverse[inverse["arm"].isin(["parent", "exact_reduced"])].groupby("estimator", as_index=False).mean(numeric_only=True)
    map_rows = inverse[inverse["arm"] == "map_reduced"]
    axis.scatter(
        parent_exact["total_s"],
        parent_exact["location_equivalence_top1_macro"],
        color=palette["exact_reduced"],
        edgecolor=palette["parent"],
        linewidth=1.5,
        marker="s",
        s=60,
        label="Parent / Exact (overlap)",
    )
    axis.scatter(
        map_rows["total_s"],
        map_rows["location_equivalence_top1_macro"],
        color=palette["map_reduced"],
        s=55,
        label=labels["map_reduced"],
    )
    for panel in (parent_exact, map_rows):
        for _, row in panel.iterrows():
            axis.annotate(
                method_labels[row["estimator"]],
                (row["total_s"], row["location_equivalence_top1_macro"]),
                fontsize=7,
                xytext=label_offsets[row["estimator"]],
                textcoords="offset points",
            )
    axis.set_xlabel("Measured inverse runtime (s)")
    axis.set_ylabel("Unique-location Top-1 (0.1 mm noise)")
    axis.set_title("Inverse runtime versus localisation fidelity")
    axis.grid(color="#D9D9D9", linewidth=0.6)
    axis.legend(frameon=False)
    save("F_runtime_versus_fidelity")
    return generated


def report_markdown(summary: dict, context: Context) -> str:
    gates = summary["gates"]
    full_equivalence = summary["parent_exact_full_equivalence"]
    diagnostics = summary["structural_diagnostics"]
    noisy = pd.read_csv(OUTPUT_DIR / "noise_level_metrics.csv")
    noisy = noisy[noisy["noise_condition"] == "sensor_noise_0p1mm"]
    table = noisy.pivot(index="estimator", columns="arm", values="location_equivalence_top1_macro").loc[list(lv.METHODS)]
    table_lines = ["| Estimator | Parent | Exact | Map |", "|---|---:|---:|---:|"]
    for method, row in table.iterrows():
        table_lines.append(f"| {method} | {row['parent']:.3f} | {row['exact_reduced']:.3f} | {row['map_reduced']:.3f} |")
    settings = SCORE_CONFIG.as_dict()
    return f"""# Phase 8 controlled leak-localisation estimator validation

## Technical summary

The primary experiment sends one canonical-parent nonlinear observation and one shared noise vector to all three inverse representations. Gates A-C {"passed" if gates["all_passed"] else "did not pass"}, and the full Parent/Exact estimator check {"passed" if full_equivalence["all_passed"] else "did not pass"}.

The table below is unique-parent-location Top-1 under the established 0.1 mm sensor-noise condition, macro-averaged over nine physical candidate locations.

{chr(10).join(table_lines)}

Exact reduction is assessed relative to the canonical controlled parent, not as a claim about a field-calibrated real network. Map results test representation fidelity; they do not invalidate the historical n45/s12 estimator work.

## Scope, truth, and scoring

- Primary truth: nonlinear `HydraulicSolver` simulations on the 770-node canonical parent.
- Controlled states: 336. The base/reference state is reported through Gates A/B and is not double-weighted in full-state aggregates.
- Scenarios: one leak at each of 9 unique parent locations, at 5%, 10%, and 20% of that state's total controlled consumption.
- Noise: NN0 (one deterministic observation) and independent Gaussian sensor noise with 0.0001 m standard deviation (30 replicates). Each noise vector is generated once and shared by Parent, Exact, and Map.
- Primary scoring: exact `parent_node_id`; physical distance is shortest pipe length on the canonical parent.
- Secondary scoring: raw candidate record. C6/C9 stay as two columns but one PN0466 location; coefficient mass is summed and fit/similarity scores take the best higher-is-better score.

## Established estimator implementations

| Method | Authoritative implementation | Frozen setting / readout |
|---|---|---|
| Nearest Signature | `pilot_evaluation.localise_nearest_signature` via `point_set_estimation.score_vectors_with_diagnostics` | profiled-amplitude whitened signature score; no magnitude estimate |
| Ridge | `point_set_estimation._score_ridge` | relative alpha {settings["ridge_alpha_relative"]}; absolute coefficient score |
| LASSO | `point_set_estimation._score_lasso_repaired` | alpha {settings["lasso_alpha"]}; repaired non-negative active-set route |
| NNLS | `point_set_estimation._score_nnls_bvls_exact` | BVLS on `[0, inf)`; no tunable hyperparameter |
| Oracle MF | `point_set_estimation._score_oracle_ml` | consumes true magnitude; non-deployable reference, not an upper bound |

All coefficient-based methods use raw physical columns. No column normalisation was introduced. The location shortlist is the established fixed Top-k rule at k=3 and k=5; support uses the established `1e-12` threshold.

## Parent / Exact gates and numerical equivalence

- Gate A (exact-linear reference): {"PASS" if gates["gate_A_passed"] else "FAIL"}.
- Gate B (nonlinear parent truth, base state, NN0): {"PASS" if gates["gate_B_passed"] else "FAIL"}.
- Gate C (states {", ".join(map(str, GATE_STATE_IDS))}, NN0): {"PASS" if gates["gate_C_passed"] else "FAIL"}.
- Full stored-score/ranking equivalence: {"PASS" if full_equivalence["all_passed"] else "FAIL"}.

See `parent_exact_equivalence_check.csv` and `parent_exact_full_equivalence_check.csv` for estimator-level score, point, ranking, support, and tie evidence.

## Structural diagnostics

- H2 Nearest Signature robustness: {"supported" if diagnostics["H2_nearest_signature_robustness"]["supported"] else "not supported as preregistered"}.
- H3 magnitude-sensitive degradation: {"supported" if diagnostics["H3_amplitude_sensitive_degradation"]["supported"] else "not uniformly supported"}.
- H4 C1 near-unobservability: {"supported" if diagnostics["H4_C1_near_unobservability"]["supported"] else "not supported"}; Map C1 Top-1 is {diagnostics["H4_C1_near_unobservability"]["map_c1_top1"]:.3f} versus {diagnostics["H4_C1_near_unobservability"]["map_other_locations_top1"]:.3f} over other locations.
- H5 C2/C8 artificial ambiguity: {"supported" if diagnostics["H5_C2_C8_confusion"]["supported"] else "not supported"}; Map cross-confusion is {diagnostics["H5_C2_C8_confusion"]["map_cross_confusion_rate"]:.3f} versus Parent {diagnostics["H5_C2_C8_confusion"]["parent_cross_confusion_rate"]:.3f}.
- H6 state robustness: {"supported" if diagnostics["H6_state_robustness"]["supported"] else "not supported under the preregistered descriptive rule"}.

Candidate-, state-, noise-, C1-, and C2/C8-level tables are retained as CSV rather than inferred from figures.

## Runtime and Phase-9 inputs

`runtime_summary.csv` records nonlinear parent truth generation and each inverse arm/estimator runtime. The inverse matrices all have the same 12x10 shape, so inverse-stage runtime is not a proxy for full-network hydraulic runtime. The optional within-arm nonlinear diagnostic was not run in the primary stage; therefore this package answers localisation fidelity but does not by itself supply a full 770-vs-179-vs-45 nonlinear runtime benchmark.

The evidence may inform Phase 9, but this phase makes no heuristic-reduction go/no-go decision.

## Limitations and interpretation boundary

- Demands, sensors, leaks, magnitudes, and noise are controlled synthetic assumptions.
- The parent is the canonical controlled hydraulic reference, not a field-calibrated real network.
- Sensitivities are finite-difference secants at epsilon `1e-5 m3/s`; nonlinear truth uses larger evaluation leaks.
- Oracle MF uses unavailable true magnitude and is not guaranteed to upper-bound deployable estimators.
- C6/C9 raw-record accuracy is secondary because the node-leak model cannot distinguish those two records.
- No heuristic skeletonisation, sensor/candidate/demand optimisation, multi-leak extension, or new estimator was performed.

## Machine-readable evidence

`validation_summary.json` is the headline index. Raw score/ranking arrays are dimensioned by `array_schema.json`; observation/noise caches are indexed by `observation_index.csv` and `observation_case_index.csv`. `MANIFEST.json` hashes every retained Phase-8 artifact.
"""


def finalize(context: Context) -> dict:
    _gate_required()
    required = [
        TRUTH_NAME,
        NOISE_NAME,
        RAW_SCORES_NAME,
        RAW_ORDER_NAME,
        LOCATION_ORDER_NAME,
        "candidate_level_metrics.csv",
        "state_level_metrics.csv",
        "noise_level_metrics.csv",
        "runtime_summary.csv",
    ]
    missing = [name for name in required if not (OUTPUT_DIR / name).exists()]
    if missing:
        raise RuntimeError(f"full stage is incomplete; missing {missing}")

    gates = json.loads((OUTPUT_DIR / GATE_RESULTS_NAME).read_text(encoding="utf-8"))
    full_equivalence = parent_exact_full_check(context)
    if not full_equivalence["all_passed"]:
        raise RuntimeError("full Parent/Exact estimator equivalence check failed")
    diagnostics = structural_diagnostics(context)
    figures = make_plots(context)
    full_run = json.loads((OUTPUT_DIR / "full_run_summary.json").read_text(encoding="utf-8"))
    summary = {
        "dataset_id": DATASET_ID,
        "generated_at": now_iso(),
        "scientific_question": preregistration_payload()["scientific_question"],
        "gates": {key: gates[key] for key in ("gate_A_passed", "gate_B_passed", "gate_C_passed", "all_passed")},
        "parent_exact_full_equivalence": full_equivalence,
        "structural_diagnostics": diagnostics,
        "scope": preregistration_payload()["scope"],
        "full_run": full_run,
        "figures": figures,
        "within_arm_self_consistency": {
            "run": False,
            "reason": (
                "Secondary diagnostic deferred to avoid adding 18,144 non-primary nonlinear leak solves before "
                "the mandatory parent-truth comparison and its gates were validated."
            ),
        },
        "phase_9_boundary": "inputs only; no heuristic-reduction go/no-go decision made",
    }
    write_json(OUTPUT_DIR / "validation_summary.json", summary)
    (OUTPUT_DIR / "README.md").write_text(report_markdown(summary, context), encoding="utf-8")

    array_schema = {
        RAW_SCORES_NAME: {
            "shape": full_run["array_shapes"][RAW_SCORES_NAME],
            "axes": ["arm", "estimator", "state", "observation_case", "scenario", "candidate_record"],
            "dtype": "float32",
            "arm_order": list(lv.ARMS),
            "estimator_order": list(lv.METHODS),
            "candidate_record_order": context.identities["candidate_ids"],
        },
        RAW_ORDER_NAME: {
            "shape": full_run["array_shapes"][RAW_ORDER_NAME],
            "axes": ["arm", "estimator", "state", "observation_case", "scenario", "rank"],
            "dtype": "uint8",
        },
        LOCATION_ORDER_NAME: {
            "shape": full_run["array_shapes"][LOCATION_ORDER_NAME],
            "axes": ["arm", "estimator", "state", "observation_case", "scenario", "rank"],
            "dtype": "uint8",
            "location_order": list(context.equivalence.location_parent_node_ids),
        },
        NOISE_NAME: {
            "shape": full_run["array_shapes"][NOISE_NAME],
            "axes": ["state", "noise_replicate", "scenario", "sensor"],
            "dtype": "float32",
            "note": "identical noise tensor consumed by every inverse arm",
        },
    }
    write_json(OUTPUT_DIR / "array_schema.json", array_schema)

    metadata = {
        "dataset_id": DATASET_ID,
        "generated_at": now_iso(),
        "generator": "scripts/network_design/build_localisation_validation.py",
        "python": platform.python_version(),
        "numpy": np.__version__,
        "derives_from": context.upstream_manifests,
        "preregistration_sha256": lv.sha256_of(OUTPUT_DIR / PREREGISTRATION_NAME),
        "truth_generator": "canonical parent nonlinear hydraulic simulation",
        "inverse_arms": list(lv.ARMS),
        "estimators": lv.estimator_definition(SCORE_CONFIG),
        "score_config": SCORE_CONFIG.as_dict(),
        "candidate_equivalence": preregistration_payload()["candidate_equivalence"],
        "noise": preregistration_payload()["scope"]["noise_conditions"],
        "seeds": {"study": STUDY_SEED, "tiebreak": TIEBREAK_SEED},
        "upstream_sensitivity_tensors_reused": True,
        "historical_data_current_package_modified": False,
    }
    write_json(OUTPUT_DIR / "metadata.json", metadata)

    manifest_files = sorted(
        path.relative_to(OUTPUT_DIR).as_posix() for path in OUTPUT_DIR.rglob("*") if path.is_file() and path.name != "MANIFEST.json"
    )
    manifest = {
        "dataset_id": DATASET_ID,
        "files": {
            name: {"sha256": lv.sha256_of(OUTPUT_DIR / name), "bytes": (OUTPUT_DIR / name).stat().st_size} for name in manifest_files
        },
    }
    write_json(OUTPUT_DIR / "MANIFEST.json", manifest)
    return summary


def determinism_check(context: Context) -> dict:
    manifest_report = verify_manifest(OUTPUT_DIR)
    if not manifest_report["all_match"]:
        raise RuntimeError(f"Phase-8 manifest verification failed: {manifest_report['problems']}")
    stored_noise = np.load(OUTPUT_DIR / NOISE_NAME, mmap_mode="r")
    noise_bitwise = True
    for position, state_id in enumerate(context.states.state_ids):
        rng = np.random.default_rng(state_seed(str(state_id), STUDY_SEED))
        regenerated = rng.normal(
            0.0,
            NOISE_SD_M,
            size=(N_NOISE_REPLICATES, stored_noise.shape[2], stored_noise.shape[3]),
        ).astype(np.float32)
        if not np.array_equal(regenerated, stored_noise[position]):
            noise_bitwise = False
            break

    gate_truth = load_truth_cache(OUTPUT_DIR / GATE_TRUTH_NAME)
    recomputed_truth: dict[str, dict] = {"base": generate_truth_state(context, "base", context.demands["parent"]["base"])}
    for state_id in GATE_STATE_IDS:
        position = context.states.state_ids.index(state_id)
        recomputed_truth[str(state_id)] = generate_truth_state(context, str(state_id), context.demands["parent"]["controlled"][position])
    truth_equal = {
        label: bool(
            np.array_equal(recomputed_truth[label]["clean_residuals"], gate_truth[label]["clean_residuals"])
            and np.array_equal(recomputed_truth[label]["baseline_sensor_heads"], gate_truth[label]["baseline_sensor_heads"])
        )
        for label in recomputed_truth
    }

    result = {
        "generated_at": now_iso(),
        "manifest_all_match": manifest_report["all_match"],
        "cached_noise_recomputed_in_full": True,
        "noise_bitwise_identical": noise_bitwise,
        "parent_truth_recomputed_states": list(recomputed_truth),
        "parent_truth_bitwise_identical": truth_equal,
        "parent_truth_scope": "reference plus min/p25/median/p75/max controlled states",
        "full_parent_truth_recomputed": False,
        "estimator_determinism": "covered by Gates A-C and full stored Parent/Exact ranking equivalence",
    }
    result["passed"] = bool(noise_bitwise and all(truth_equal.values()) and manifest_report["all_match"])
    write_json(OUTPUT_DIR / "determinism_check.json", result)
    # Refresh the manifest because the determinism record is a new package file.
    manifest_files = sorted(
        path.relative_to(OUTPUT_DIR).as_posix() for path in OUTPUT_DIR.rglob("*") if path.is_file() and path.name != "MANIFEST.json"
    )
    write_json(
        OUTPUT_DIR / "MANIFEST.json",
        {
            "dataset_id": DATASET_ID,
            "files": {
                name: {"sha256": lv.sha256_of(OUTPUT_DIR / name), "bytes": (OUTPUT_DIR / name).stat().st_size} for name in manifest_files
            },
        },
    )
    if not result["passed"]:
        raise RuntimeError("determinism check failed")
    return result


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--stage",
        choices=("preregister", "gates", "full", "finalize", "determinism-check", "all"),
        default="all",
    )
    args = parser.parse_args()
    if args.stage == "preregister":
        print(write_preregistration())
        return 0

    write_preregistration()
    context = load_context()
    if args.stage in ("gates", "all"):
        print("Running Gates A-C", flush=True)
        run_gates(context)
    if args.stage in ("full", "all"):
        print("Running full 336-state controlled benchmark", flush=True)
        run_full(context)
    if args.stage in ("finalize", "all"):
        print("Building metrics, diagnostics, figures, report, and manifest", flush=True)
        finalize(context)
    if args.stage == "determinism-check":
        print("Running documented stratified determinism check", flush=True)
        determinism_check(context)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
