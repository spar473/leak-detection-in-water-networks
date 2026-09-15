"""Stage 1D — E5 forward-map identity gate.

For each of the six E5 rungs, rebuild the rung's network (same construction
as build_e5_rungs.py: a fresh ExactReducer stopped at that rung's k), solve
all 108 sec.2-grid cases at verification tolerance (tolerance=1e-8,
root_tolerance=1e-14), and compare sensor delta-H against the k=610 rung.

Interpretation fixed by the requester, since E5 itself does not specify an
aggregation: max absolute difference over all 12 sensors x 108 cases (1296
values) per rung. This is a gate: every value must be <= 1e-9 m.

Read-only against locked evidence: only reads parent/ and parent_experiment/
inputs (same as build_exact_reduced.py). Writes only under
results/representation/e5_20260915/.
"""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
for extra in (ROOT / "scripts", ROOT / "forward-model-refined"):
    if str(extra) not in sys.path:
        sys.path.insert(0, str(extra))

from network_design import exact_reduction as xr  # noqa: E402
from network_design.parent_hydraulics import (  # noqa: E402
    LPS_TO_M3S,
    SOURCE_PARENT_NODE_ID,
    build_arm,
    load_demand_states,
    load_parent_case,
)
from representation_study.config import CONFIG  # noqa: E402
from representation_study.probes import exact_probe  # noqa: E402

OUTPUT_DIR = ROOT / "results" / "representation" / "e5_20260915"

RUNGS = [
    {"target": 770, "k": 0},
    {"target": 561, "k": 209},
    {"target": 466, "k": 312},
    {"target": 370, "k": 413},
    {"target": 275, "k": 512},
    {"target": 179, "k": 610},
]

TOLERANCE_M = 1e-9  # E5 forward-map identity gate threshold


def build_reducer(case, demand_m3s) -> xr.ExactReducer:
    return xr.ExactReducer(
        node_ids=case.node_ids,
        pipes=case.pipe_records(),
        protected=case.protected,
        demand_m3s=demand_m3s,
    )


def build_rung_arm(case, demand_m3s, k: int):
    reducer = build_reducer(case, demand_m3s)
    result = reducer.run(stop_after_operations=k)
    node_ids = result.nodes  # already sorted(alive_nodes)
    index_of = {node_id: i for i, node_id in enumerate(node_ids)}
    edges = np.array([[index_of[e.a], index_of[e.b]] for e in result.edges], dtype=int)
    r_eq = np.array([e.prov.r for e in result.edges], dtype=float)
    n = len(node_ids)
    arm = build_arm(
        name=f"rung_k{k}",
        node_ids=node_ids,
        edges=edges,
        length_m=np.ones(len(edges)),
        diameter_mm=np.ones(len(edges)),
        roughness_c=np.ones(len(edges)),
        explicit_r=r_eq,
    )
    return arm, index_of


def rung_demand_vector(states, state_position: int, num_nodes: int, index_of: dict[str, int]) -> np.ndarray:
    vector = np.zeros(num_nodes, dtype=float)
    for position, node_id in enumerate(states.demand_node_ids):
        vector[index_of[node_id]] = states.consumption_lps[state_position, position] * LPS_TO_M3S
    return vector


def sensor_delta_h_for_rung(arm, index_of, case, states) -> dict[str, np.ndarray]:
    """case_id -> sensor delta-H vector (ordered by CONFIG.sensor_ids), at verification tolerance."""
    sensor_positions = [index_of[s] for s in CONFIG.sensor_ids]
    out: dict[str, np.ndarray] = {}
    for state in CONFIG.states:
        state_position = states.state_ids.index(state)
        demand = rung_demand_vector(states, state_position, len(arm.node_ids), index_of)
        probe = exact_probe(arm, demand, sensor_positions, profile="verification", role="truth")
        total_consumption = float(np.sum(demand))
        for location in CONFIG.candidate_ids:
            loc_index = index_of[location]
            for fraction in CONFIG.magnitudes:
                magnitude = fraction * total_consumption
                delta, _record = probe.full_heads(loc_index, magnitude)
                case_id = f"s{state}_{location}_f{fraction:.2f}"
                out[case_id] = delta[sensor_positions]
    return out


def main() -> None:
    t0 = time.time()
    case = load_parent_case()
    states = load_demand_states(case)
    demand_m3s = {
        node_id: float(states.consumption_lps[:, position].max() * LPS_TO_M3S)
        for position, node_id in enumerate(states.demand_node_ids)
    }

    per_rung_deltas = {}
    for rung in RUNGS:
        k = rung["k"]
        print(f"solving rung k={k} (target {rung['target']}) at verification tolerance ...", flush=True)
        arm, index_of = build_rung_arm(case, demand_m3s, k)
        assert index_of[SOURCE_PARENT_NODE_ID] == 0, "source must sit at index 0 for validate(source_node=0)"
        per_rung_deltas[k] = sensor_delta_h_for_rung(arm, index_of, case, states)
        print(f"  -> {len(per_rung_deltas[k])} cases solved", flush=True)

    reference = per_rung_deltas[610]
    case_ids = sorted(reference)
    assert len(case_ids) == 108, f"expected 108 cases, got {len(case_ids)}"

    report = []
    overall_max = 0.0
    overall_detail = None
    for rung in RUNGS:
        k = rung["k"]
        rung_deltas = per_rung_deltas[k]
        worst = {"abs_diff_m": -1.0}
        for case_id in case_ids:
            diff = np.abs(rung_deltas[case_id] - reference[case_id])
            for sensor_position, sensor_id in enumerate(CONFIG.sensor_ids):
                value = float(diff[sensor_position])
                if value > worst["abs_diff_m"]:
                    worst = {"abs_diff_m": value, "case_id": case_id, "sensor_id": sensor_id}
        passed = worst["abs_diff_m"] <= TOLERANCE_M
        report.append({
            "target": rung["target"], "k": k,
            "max_abs_diff_m": worst["abs_diff_m"],
            "worst_case_id": worst.get("case_id"),
            "worst_sensor_id": worst.get("sensor_id"),
            "n_values_checked": len(case_ids) * len(CONFIG.sensor_ids),
            "tolerance_m": TOLERANCE_M,
            "passed": bool(passed),
        })
        if worst["abs_diff_m"] > overall_max:
            overall_max = worst["abs_diff_m"]
            overall_detail = {"k": k, **worst}
        print(f"rung k={k}: max_abs_diff_m={worst['abs_diff_m']:.3e} "
              f"(case={worst.get('case_id')}, sensor={worst.get('sensor_id')}) "
              f"passed={passed}", flush=True)

    all_passed = all(r["passed"] for r in report)
    payload = {
        "gate": "e5_forward_map_identity",
        "interpretation": (
            "max absolute difference over all 12 sensors x 108 cases (1296 values) per rung, "
            "against the k=610 rung, at verification tolerance (tolerance=1e-8, root_tolerance=1e-14)"
        ),
        "tolerance_m": TOLERANCE_M,
        "per_rung": report,
        "overall_max_abs_diff_m": overall_max,
        "overall_max_detail": overall_detail,
        "all_rungs_passed": all_passed,
        "wall_clock_seconds": time.time() - t0,
    }
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    (OUTPUT_DIR / "e5_forward_map_gate.json").write_text(
        json.dumps(payload, indent=2, sort_keys=False) + "\n", encoding="utf-8", newline="\n"
    )
    print(json.dumps(payload, indent=2))
    if not all_passed:
        raise SystemExit("E5 forward-map identity gate FAILED — see e5_forward_map_gate.json")


if __name__ == "__main__":
    main()
