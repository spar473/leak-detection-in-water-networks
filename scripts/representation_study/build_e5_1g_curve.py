"""Stage 1G — E5 continuous curve: all 611 prefixes of the exact reduction.

For every prefix k=0..610: node count, edge count (from the same reducer
build used for the solve, matching the operation log with no separate re-run
just for counts), max retained-node head error vs Parent at demand states 0
and 114, and forward-solve runtime. map_reduced is plotted as an off-staircase
point using the existing locked hydraulic_comparison evidence (read-only, not
recomputed).

k=0's own baseline solve IS the Parent reference (at k=0 no reduction has
been applied yet, so every edge's r_eq equals its single parent pipe's r):
reused directly rather than building a second, redundant Parent arm.

Read-only against locked evidence. Writes only under
results/representation/e5_20260915/1G_continuous_curve/.
"""
from __future__ import annotations

import csv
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
    LPS_TO_M3S, MAP_REDUCED_DIR, STUDY_DIR, build_arm, load_demand_states, load_parent_case,
)
from representation_study.probes import exact_probe  # noqa: E402

OUTPUT_DIR = ROOT / "results" / "representation" / "e5_20260915" / "1G_continuous_curve"
STATES = [0, 114]


def build_reducer(case, demand_m3s) -> xr.ExactReducer:
    return xr.ExactReducer(
        node_ids=case.node_ids, pipes=case.pipe_records(), protected=case.protected, demand_m3s=demand_m3s,
    )


def rung_demand_vector(states, state_position, num_nodes, index_of):
    vector = np.zeros(num_nodes, dtype=float)
    for position, node_id in enumerate(states.demand_node_ids):
        vector[index_of[node_id]] = states.consumption_lps[state_position, position] * LPS_TO_M3S
    return vector


def main() -> None:
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    t_run_start = time.perf_counter()

    case = load_parent_case()
    states = load_demand_states(case)
    demand_m3s = {
        node_id: float(states.consumption_lps[:, position].max() * LPS_TO_M3S)
        for position, node_id in enumerate(states.demand_node_ids)
    }
    state_positions = {s: states.state_ids.index(s) for s in STATES}

    parent_heads = {}  # state -> {parent_node_id: head}
    rows = []

    for k in range(611):
        reducer = build_reducer(case, demand_m3s)
        result = reducer.run(stop_after_operations=k)
        node_ids = result.nodes
        index_of = {n: i for i, n in enumerate(node_ids)}
        edges = np.array([[index_of[e.a], index_of[e.b]] for e in result.edges], dtype=int)
        r_eq = np.array([e.prov.r for e in result.edges], dtype=float)
        arm = build_arm(
            name=f"prefix_k{k}", node_ids=node_ids, edges=edges,
            length_m=np.ones(len(edges)), diameter_mm=np.ones(len(edges)), roughness_c=np.ones(len(edges)),
            explicit_r=r_eq,
        )

        row = {"prefix": k, "node_count": len(node_ids), "edge_count": len(result.edges)}
        for state in STATES:
            demand = rung_demand_vector(states, state_positions[state], len(node_ids), index_of)
            t0 = time.perf_counter()
            probe = exact_probe(arm, demand, [0], profile="operational", role="truth")
            runtime = time.perf_counter() - t0
            heads = {node_ids[i]: float(probe.baseline_heads[i]) for i in range(len(node_ids))}

            if k == 0:
                parent_heads[state] = heads  # k=0 IS the Parent: no reduction applied yet
                max_error = 0.0
            else:
                max_error = max(abs(heads[n] - parent_heads[state][n]) for n in node_ids)

            row[f"max_head_error_state{state}_m"] = max_error
            row[f"runtime_seconds_state{state}"] = runtime
        rows.append(row)

        if k % 61 == 0 or k == 610:
            print(f"prefix {k}/610: nodes={row['node_count']} "
                  f"err0={row['max_head_error_state0_m']:.3e} err114={row['max_head_error_state114_m']:.3e}",
                  flush=True)

    fieldnames = ["prefix", "node_count", "edge_count",
                  "max_head_error_state0_m", "runtime_seconds_state0",
                  "max_head_error_state114_m", "runtime_seconds_state114"]
    with open(OUTPUT_DIR / "prefix_curve.csv", "w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames, lineterminator="\n")
        writer.writeheader()
        for row in rows:
            writer.writerow(row)

    # map_reduced off-staircase point: existing locked evidence, read-only, not recomputed.
    map_hydraulic = json.loads((MAP_REDUCED_DIR / "hydraulic_validation.json").read_text(encoding="utf-8"))
    comparison = json.loads((STUDY_DIR / "hydraulic_comparison" / "hydraulic_comparison_summary.json").read_text(encoding="utf-8"))
    map_point = {
        "num_nodes": map_hydraulic["num_nodes"],
        "num_edges": map_hydraulic["num_edges"],
        "worst_state_max_abs_head_error_m": comparison["parent_vs_map_reduced"]["worst_state_max_abs_head_error_m"],
        "source": "existing locked hydraulic_comparison/hydraulic_comparison_summary.json and map_reduced/hydraulic_validation.json; not recomputed here",
    }
    (OUTPUT_DIR / "map_reduced_point.json").write_text(
        json.dumps(map_point, indent=2) + "\n", encoding="utf-8", newline="\n"
    )

    errors0 = [r["max_head_error_state0_m"] for r in rows]
    errors114 = [r["max_head_error_state114_m"] for r in rows]
    runtimes = [r["runtime_seconds_state0"] + r["runtime_seconds_state114"] for r in rows]
    summary = {
        "n_prefixes": len(rows),
        "wall_clock_seconds": time.perf_counter() - t_run_start,
        "max_head_error_state0_m_over_all_prefixes": max(errors0),
        "max_head_error_state114_m_over_all_prefixes": max(errors114),
        "total_solve_runtime_seconds": sum(runtimes),
        "mean_solve_runtime_seconds_per_prefix": float(np.mean(runtimes)),
        "map_reduced_point": map_point,
    }
    (OUTPUT_DIR / "1G_summary.json").write_text(
        json.dumps(summary, indent=2) + "\n", encoding="utf-8", newline="\n"
    )
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
