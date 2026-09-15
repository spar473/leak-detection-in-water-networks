"""Stage 1C — E5 rung packages: intermediate checkpoints of the exact reduction.

Constructs a fresh ExactReducer per rung, stops it at the rung's operation-log
prefix k via ExactReducer.run(stop_after_operations=k), and writes the
resulting nodes/edges/crosswalk for that snapshot. Each reducer instance is
used once and never resumed: _canonical_edges() and final_node_status() are
called exactly once, inside that single run() call.

This does not re-run or touch the existing exact_reduced/ evidence package;
it reads the same parent inputs (parent/, parent_experiment/) that
build_exact_reduced.py reads, and writes only to
results/representation/e5_20260915/rungs/.
"""
from __future__ import annotations

import csv
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
for extra in (ROOT / "scripts", ROOT / "forward-model-refined"):
    if str(extra) not in sys.path:
        sys.path.insert(0, str(extra))

from network_design import exact_reduction as xr  # noqa: E402
from network_design.parent_hydraulics import (  # noqa: E402
    LPS_TO_M3S,
    SOURCE_PARENT_NODE_ID,
    load_demand_states,
    load_parent_case,
    read_csv,
)
from representation_study.config import CONFIG  # noqa: E402
from representation_study.gates import require  # noqa: E402

OUTPUT_ROOT = ROOT / "results" / "representation" / "e5_20260915" / "rungs"

# Resolved in Stage 1A from the 770->179 operation log, by prefix k.
RUNGS = [
    {"target": 770, "k": 0},
    {"target": 561, "k": 209},
    {"target": 466, "k": 312},
    {"target": 370, "k": 413},
    {"target": 275, "k": 512},
    {"target": 179, "k": 610},
]


def build_reducer(case, demand_m3s) -> xr.ExactReducer:
    return xr.ExactReducer(
        node_ids=case.node_ids,
        pipes=case.pipe_records(),
        protected=case.protected,
        demand_m3s=demand_m3s,
    )


def write_json(path: Path, payload) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2, sort_keys=False) + "\n", encoding="utf-8", newline="\n")


def write_csv(path: Path, fieldnames: list[str], rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames, lineterminator="\n")
        writer.writeheader()
        for row in rows:
            writer.writerow(row)


def build_rung(rung: dict, case, demand_m3s, parent_index: dict[str, int]) -> dict:
    target, k = rung["target"], rung["k"]
    reducer = build_reducer(case, demand_m3s)
    result = reducer.run(stop_after_operations=k)
    # Do not resume `reducer` past this point.

    node_ids = result.nodes
    index_of = {node_id: i for i, node_id in enumerate(sorted(node_ids))}
    if node_ids != sorted(node_ids):
        # ExactReductionResult.nodes is already sorted(alive_nodes); this is
        # a defence-in-depth check, not expected to fire.
        raise AssertionError(f"k={k}: result.nodes is not sorted")

    out_dir = OUTPUT_ROOT / f"k{k}"

    # -- node list ------------------------------------------------------
    node_rows = [
        {"rung_node_index": index_of[node_id], "parent_node_id": node_id}
        for node_id in node_ids
    ]
    write_csv(out_dir / "nodes.csv", ["rung_node_index", "parent_node_id"], node_rows)

    # -- edge list --------------------------------------------------------
    edge_rows = []
    for position, edge in enumerate(result.edges):
        prov = edge.prov
        edge_rows.append(
            {
                "rung_pipe_id": f"RK{k:04d}-{position + 1:04d}",
                "from_parent_node_id": edge.a,
                "to_parent_node_id": edge.b,
                "from_index": index_of[edge.a],
                "to_index": index_of[edge.b],
                "r_eq": repr(float(prov.r)),
                "operation_types": "|".join(prov.operations()) or "none_single_parent_pipe",
                "contributing_parent_pipe_ids": "|".join(sorted(prov.parent_pipe_ids())),
                "contributing_parent_pipe_structure": prov.expression(),
            }
        )
    write_csv(
        out_dir / "edges.csv",
        [
            "rung_pipe_id", "from_parent_node_id", "to_parent_node_id", "from_index", "to_index",
            "r_eq", "operation_types", "contributing_parent_pipe_ids", "contributing_parent_pipe_structure",
        ],
        edge_rows,
    )

    # -- full 770-row parent-to-rung crosswalk -----------------------------
    # Column shape mirrors the existing parent_to_reduced_nodes.csv
    # (parent_node_id, parent_node_index, <target>_node_index, final_status,
    # sensor, candidate), with exact_reduced/map_reduced_node_index replaced
    # by a single rung_node_index since this crosswalk targets one rung, not
    # both fully-reduced arms.
    status = result.final_node_status
    crosswalk_rows = []
    for node_id in case.node_ids:
        crosswalk_rows.append(
            {
                "parent_node_id": node_id,
                "parent_node_index": parent_index[node_id],
                "rung_node_index": index_of[node_id] if node_id in index_of else "",
                "final_status": status[node_id],
                "sensor": node_id in CONFIG.sensor_ids,
                "candidate": node_id in CONFIG.candidate_ids,
            }
        )
    write_csv(
        out_dir / "parent_to_rung_crosswalk.csv",
        ["parent_node_id", "parent_node_index", "rung_node_index", "final_status", "sensor", "candidate"],
        crosswalk_rows,
    )

    # -- assertions (fail loudly) ------------------------------------------
    alive = set(node_ids)
    checks = [
        require(
            all(c in alive for c in CONFIG.candidate_ids),
            "rung_candidates_alive", k=k,
            missing=sorted(set(CONFIG.candidate_ids) - alive),
        ),
        require(
            all(s in alive for s in CONFIG.sensor_ids),
            "rung_sensors_alive", k=k,
            missing=sorted(set(CONFIG.sensor_ids) - alive),
        ),
        require(
            SOURCE_PARENT_NODE_ID in alive,
            "rung_source_alive", k=k,
        ),
        require(
            len(crosswalk_rows) == 770,
            "rung_crosswalk_row_count", k=k, actual=len(crosswalk_rows),
        ),
        require(
            len({row["parent_node_id"] for row in crosswalk_rows}) == len(crosswalk_rows),
            "rung_crosswalk_no_duplicates", k=k,
        ),
    ]

    summary = {
        "target": target,
        "k": k,
        "node_count": len(node_ids),
        "edge_count": len(result.edges),
        "operations_applied": len(result.operations),
        "checks": checks,
        "all_checks_passed": all(c["passed"] for c in checks),
        "outputs": ["nodes.csv", "edges.csv", "parent_to_rung_crosswalk.csv"],
    }
    write_json(out_dir / "rung_manifest.json", summary)
    return summary


def main() -> None:
    case = load_parent_case()
    states = load_demand_states(case)
    demand_m3s = {
        node_id: float(states.consumption_lps[:, position].max() * LPS_TO_M3S)
        for position, node_id in enumerate(states.demand_node_ids)
    }
    parent_nodes = read_csv(ROOT / "data/network_design/titahi_bay_gloaming_hill/parent/parent_nodes.csv")
    parent_index = {row["parent_node_id"]: int(row["node_index"]) for row in parent_nodes}

    results = []
    for rung in RUNGS:
        print(f"rung target={rung['target']} k={rung['k']} ...", flush=True)
        summary = build_rung(rung, case, demand_m3s, parent_index)
        print(f"  -> nodes={summary['node_count']} edges={summary['edge_count']} "
              f"all_checks_passed={summary['all_checks_passed']}", flush=True)
        results.append(summary)

    write_json(OUTPUT_ROOT / "rungs_summary.json", results)


if __name__ == "__main__":
    main()
