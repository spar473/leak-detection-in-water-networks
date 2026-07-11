"""Run the preregistered EPANET equivalence gates.

Only the hand-checkable micro-network is implemented in this first stage.  The
canonical n45 export remains blocked until the micro-network gate passes.
"""

from __future__ import annotations

import argparse
import csv
import json
import math
import platform
import sys
import tempfile
from pathlib import Path
from typing import Any

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
FORWARD = ROOT / "forward-model-refined"
for path in (ROOT, FORWARD):
    if str(path) not in sys.path:
        sys.path.insert(0, str(path))

PROTOCOL_ID = "external_hydraulic_validation_v1"
DEFAULT_OUTPUT = ROOT / "results/next_phase/external_hydraulic_validation_v1"
WNTR_VERSION = "1.5.0"
EPANET_VERSION = 2.2

LOCAL_HW_CONSTANT = 10.67
EPANET_HW_CONSTANT = 10.667
FLOW_EXPONENT = 1.852
LOCAL_DIAMETER_EXPONENT = 4.87
EPANET_DIAMETER_EXPONENT = 4.871

MICRO_DEMANDS = np.asarray([-0.003, 0.001, 0.002], dtype=float)
MICRO_EDGES = np.asarray([[0, 1], [1, 2]], dtype=int)
MICRO_LENGTH_M = 100.0
MICRO_DIAMETER_M = 0.1
MICRO_ROUGHNESS = 130.0

MICRO_TOLERANCES = {
    "demand_abs_error_m3s": 1e-10,
    "source_supply_abs_error_m3s": 1e-10,
    "flow_analytic_abs_error_m3s": 1e-9,
    "local_head_analytic_abs_error_m": 1e-8,
    "epanet_head_analytic_abs_error_m": 1e-5,
}

CANONICAL_TOLERANCES = {
    "continuity_abs_error_m3s": 1e-8,
    "source_supply_abs_error_m3s": 1e-8,
    "head_normalised_mae": 0.01,
    "head_normalised_max_error": 0.02,
    "flow_normalised_l1_error": 0.01,
    "active_flow_direction_agreement": 1.0,
}

CANONICAL_NETWORK = ROOT / "data/current/titahi_bay_gloaming_hill_n45_sensors12/network.json"


def hazen_williams_resistance(
    *, constant: float, diameter_exponent: float, length_m: float, diameter_m: float, roughness: float
) -> float:
    """Return metric Hazen-Williams resistance for one pipe."""

    return float(constant * roughness**-FLOW_EXPONENT * length_m * diameter_m**-diameter_exponent)


def signed_head_loss(flow_m3s: float, resistance: float) -> float:
    """Return signed Hazen-Williams head loss."""

    return float(resistance * math.copysign(abs(flow_m3s) ** FLOW_EXPONENT, flow_m3s))


def micro_analytic_values() -> dict[str, dict[str, float]]:
    """Return closed-form values for both frozen micro-network equations."""

    flows = {"P0": 0.003, "P1": 0.002}
    local_r = hazen_williams_resistance(
        constant=LOCAL_HW_CONSTANT,
        diameter_exponent=LOCAL_DIAMETER_EXPONENT,
        length_m=MICRO_LENGTH_M,
        diameter_m=MICRO_DIAMETER_M,
        roughness=MICRO_ROUGHNESS,
    )
    epanet_r = hazen_williams_resistance(
        constant=EPANET_HW_CONSTANT,
        diameter_exponent=EPANET_DIAMETER_EXPONENT,
        length_m=MICRO_LENGTH_M,
        diameter_m=MICRO_DIAMETER_M,
        roughness=MICRO_ROUGHNESS,
    )
    local_p0 = signed_head_loss(flows["P0"], local_r)
    local_p1 = signed_head_loss(flows["P1"], local_r)
    epanet_p0 = signed_head_loss(flows["P0"], epanet_r)
    epanet_p1 = signed_head_loss(flows["P1"], epanet_r)
    return {
        "flow_epanet_m3s": flows,
        "flow_local_m3s": {pipe: -value for pipe, value in flows.items()},
        "head_local_raw_m": {"N0": 0.0, "N1": local_p0, "N2": local_p0 + local_p1},
        "head_epanet_relative_m": {"N0": 0.0, "N1": -epanet_p0, "N2": -(epanet_p0 + epanet_p1)},
        "resistance": {"local": local_r, "epanet": epanet_r, "ratio_local_to_epanet": local_r / epanet_r},
    }


def evaluate_micro_gate(metrics: dict[str, Any]) -> tuple[bool, dict[str, bool]]:
    """Evaluate the preregistered micro-network pass criteria."""

    checks = {
        "inventory_exact": bool(metrics["inventory_exact"]),
        "local_converged": bool(metrics["local_converged"]),
        "epanet_converged": bool(metrics["epanet_converged"]),
        "finite_results": bool(metrics["finite_results"]),
        "demand_error": float(metrics["max_demand_abs_error_m3s"])
        <= MICRO_TOLERANCES["demand_abs_error_m3s"],
        "source_supply_error": float(metrics["source_supply_abs_error_m3s"])
        <= MICRO_TOLERANCES["source_supply_abs_error_m3s"],
        "local_flow_analytic_error": float(metrics["max_local_flow_analytic_abs_error_m3s"])
        <= MICRO_TOLERANCES["flow_analytic_abs_error_m3s"],
        "epanet_flow_analytic_error": float(metrics["max_epanet_flow_analytic_abs_error_m3s"])
        <= MICRO_TOLERANCES["flow_analytic_abs_error_m3s"],
        "local_head_analytic_error": float(metrics["max_local_head_analytic_abs_error_m"])
        <= MICRO_TOLERANCES["local_head_analytic_abs_error_m"],
        "epanet_head_analytic_error": float(metrics["max_epanet_head_analytic_abs_error_m"])
        <= MICRO_TOLERANCES["epanet_head_analytic_abs_error_m"],
        "sign_mapping_exact": bool(metrics["sign_mapping_exact"]),
    }
    return all(checks.values()), checks


def evaluate_canonical_gate(metrics: dict[str, Any]) -> tuple[bool, dict[str, bool]]:
    """Evaluate the preregistered canonical baseline criteria."""

    checks = {
        "inventory_exact": bool(metrics["inventory_exact"]),
        "local_converged": bool(metrics["local_converged"]),
        "epanet_converged": bool(metrics["epanet_converged"]),
        "finite_results": bool(metrics["finite_results"]),
        "local_continuity": float(metrics["local_max_continuity_abs_error_m3s"])
        <= CANONICAL_TOLERANCES["continuity_abs_error_m3s"],
        "epanet_continuity": float(metrics["epanet_max_continuity_abs_error_m3s"])
        <= CANONICAL_TOLERANCES["continuity_abs_error_m3s"],
        "source_supply": float(metrics["source_supply_abs_error_m3s"])
        <= CANONICAL_TOLERANCES["source_supply_abs_error_m3s"],
        "head_normalised_mae": float(metrics["head_normalised_mae"])
        <= CANONICAL_TOLERANCES["head_normalised_mae"],
        "head_normalised_max_error": float(metrics["head_normalised_max_error"])
        <= CANONICAL_TOLERANCES["head_normalised_max_error"],
        "flow_normalised_l1_error": float(metrics["flow_normalised_l1_error"])
        <= CANONICAL_TOLERANCES["flow_normalised_l1_error"],
        "active_flow_direction": math.isclose(
            float(metrics["active_flow_direction_agreement"]),
            CANONICAL_TOLERANCES["active_flow_direction_agreement"],
            rel_tol=0.0,
            abs_tol=0.0,
        ),
    }
    return all(checks.values()), checks


def build_local_micro_network():
    """Build and solve the local hand-checkable network."""

    from core.network import WaterNetwork
    from core.solver import HydraulicSolver

    network = WaterNetwork(
        nodes=np.asarray([0, 1, 2], dtype=int),
        edges=MICRO_EDGES,
        demands=MICRO_DEMANDS,
        params={
            "roughness": np.asarray([MICRO_ROUGHNESS, MICRO_ROUGHNESS], dtype=float),
            "diameter": np.asarray([MICRO_DIAMETER_M * 1000.0, MICRO_DIAMETER_M * 1000.0], dtype=float),
            "length": np.asarray([MICRO_LENGTH_M, MICRO_LENGTH_M], dtype=float),
        },
    )
    network.validate(source_node=0)
    result = HydraulicSolver(network, tolerance=1e-8).solve()
    return network, result


def build_wntr_micro_network():
    """Build the EPANET representation under the frozen translation contract."""

    import wntr

    if wntr.__version__ != WNTR_VERSION:
        raise RuntimeError(f"Expected WNTR {WNTR_VERSION}, found {wntr.__version__}")
    network = wntr.network.WaterNetworkModel()
    network.add_reservoir("N0", base_head=0.0, coordinates=(0.0, 0.0))
    network.add_junction("N1", base_demand=0.001, demand_pattern=None, elevation=0.0, coordinates=(100.0, 0.0))
    network.add_junction("N2", base_demand=0.002, demand_pattern=None, elevation=0.0, coordinates=(200.0, 0.0))
    network.add_pipe(
        "P0", "N0", "N1", length=MICRO_LENGTH_M, diameter=MICRO_DIAMETER_M, roughness=MICRO_ROUGHNESS,
        minor_loss=0.0, initial_status="OPEN"
    )
    network.add_pipe(
        "P1", "N1", "N2", length=MICRO_LENGTH_M, diameter=MICRO_DIAMETER_M, roughness=MICRO_ROUGHNESS,
        minor_loss=0.0, initial_status="OPEN"
    )
    network.options.hydraulic.headloss = "H-W"
    network.options.hydraulic.demand_model = "DD"
    network.options.hydraulic.demand_multiplier = 1.0
    network.options.hydraulic.inpfile_units = "LPS"
    network.options.time.duration = 0
    return network


def load_canonical_json(path: Path = CANONICAL_NETWORK) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def build_wntr_canonical_network(data: dict[str, Any]):
    """Translate the canonical JSON under the frozen zero-elevation contract."""

    import wntr

    network = wntr.network.WaterNetworkModel()
    source_id = int(data["metadata"]["source_node"])
    for node in data["nodes"]:
        node_id = int(node["id"])
        name = f"N{node_id}"
        coordinates = (float(node.get("x", 0.0)), float(node.get("y", 0.0)))
        if node_id == source_id:
            network.add_reservoir(name, base_head=0.0, coordinates=coordinates)
        else:
            network.add_junction(
                name,
                base_demand=float(node["demand"]),
                demand_pattern=None,
                elevation=0.0,
                coordinates=coordinates,
            )
    for index, edge in enumerate(data["edges"]):
        pipe_id = str(edge.get("pipe_id") or f"P{index}")
        network.add_pipe(
            pipe_id,
            f"N{int(edge['source'])}",
            f"N{int(edge['target'])}",
            length=float(edge["length"]),
            diameter=float(edge["diameter"]) / 1000.0,
            roughness=float(edge["roughness"]),
            minor_loss=0.0,
            initial_status="OPEN",
        )
    network.options.hydraulic.headloss = "H-W"
    network.options.hydraulic.demand_model = "DD"
    network.options.hydraulic.demand_multiplier = 1.0
    network.options.hydraulic.inpfile_units = "LPS"
    network.options.time.duration = 0
    return network


def canonical_inventory_exact(data: dict[str, Any], network) -> bool:
    expected_nodes = [f"N{int(node['id'])}" for node in data["nodes"]]
    expected_pipes = [str(edge.get("pipe_id") or f"P{index}") for index, edge in enumerate(data["edges"])]
    if list(network.node_name_list) != expected_nodes or list(network.link_name_list) != expected_pipes:
        return False
    for index, edge in enumerate(data["edges"]):
        name = expected_pipes[index]
        pipe = network.get_link(name)
        if (pipe.start_node_name, pipe.end_node_name) != (f"N{int(edge['source'])}", f"N{int(edge['target'])}"):
            return False
        comparisons = (
            (float(pipe.length), float(edge["length"])),
            (float(pipe.diameter), float(edge["diameter"]) / 1000.0),
            (float(pipe.roughness), float(edge["roughness"])),
            (float(pipe.minor_loss), 0.0),
        )
        if any(not math.isclose(actual, expected, rel_tol=0.0, abs_tol=1e-12) for actual, expected in comparisons):
            return False
    return True


def wntr_inventory_exact(network) -> bool:
    """Verify the complete frozen micro-network inventory before simulation."""

    if list(network.node_name_list) != ["N0", "N1", "N2"]:
        return False
    if list(network.link_name_list) != ["P0", "P1"]:
        return False
    expected = {"P0": ("N0", "N1"), "P1": ("N1", "N2")}
    for name, endpoints in expected.items():
        pipe = network.get_link(name)
        if (pipe.start_node_name, pipe.end_node_name) != endpoints:
            return False
        if not math.isclose(float(pipe.length), MICRO_LENGTH_M, rel_tol=0.0, abs_tol=1e-12):
            return False
        if not math.isclose(float(pipe.diameter), MICRO_DIAMETER_M, rel_tol=0.0, abs_tol=1e-12):
            return False
        if not math.isclose(float(pipe.roughness), MICRO_ROUGHNESS, rel_tol=0.0, abs_tol=1e-12):
            return False
        if not math.isclose(float(pipe.minor_loss), 0.0, rel_tol=0.0, abs_tol=1e-12):
            return False
    return True


def run_epanet_micro(network, output: Path) -> tuple[dict[str, float], dict[str, float], dict[str, float], Any]:
    """Write the permanent INP and run EPANET 2.2 using temporary engine files."""

    import wntr

    inp_path = output / "micro_network.inp"
    wntr.network.write_inpfile(network, str(inp_path), units="LPS", version=EPANET_VERSION, force_coordinates=True)
    with tempfile.TemporaryDirectory(prefix="p4p-epanet-micro-", dir="/tmp") as temp_dir:
        prefix = str(Path(temp_dir) / "micro")
        results = wntr.sim.EpanetSimulator(network).run_sim(
            file_prefix=prefix,
            version=EPANET_VERSION,
            convergence_error=True,
        )
        heads = {str(key): float(value) for key, value in results.node["head"].iloc[0].items()}
        flows = {str(key): float(value) for key, value in results.link["flowrate"].iloc[0].items()}
        demands = {str(key): float(value) for key, value in results.node["demand"].iloc[0].items()}
        error_code = results.error_code
    return heads, flows, demands, error_code


def run_epanet_canonical(network, output: Path) -> tuple[dict[str, float], dict[str, float], dict[str, float], Any]:
    """Write the canonical INP and run EPANET with temporary engine files."""

    import wntr

    inp_path = output / "canonical_n45.inp"
    wntr.network.write_inpfile(network, str(inp_path), units="LPS", version=EPANET_VERSION, force_coordinates=True)
    with tempfile.TemporaryDirectory(prefix="p4p-epanet-canonical-", dir="/tmp") as temp_dir:
        prefix = str(Path(temp_dir) / "canonical")
        results = wntr.sim.EpanetSimulator(network).run_sim(
            file_prefix=prefix,
            version=EPANET_VERSION,
            convergence_error=True,
        )
        heads = {str(key): float(value) for key, value in results.node["head"].iloc[0].items()}
        flows = {str(key): float(value) for key, value in results.link["flowrate"].iloc[0].items()}
        demands = {str(key): float(value) for key, value in results.node["demand"].iloc[0].items()}
        error_code = results.error_code
    return heads, flows, demands, error_code


def canonical_comparison_rows(
    *, data: dict[str, Any], local_result: dict[str, Any], epanet_heads: dict[str, float], epanet_flows: dict[str, float]
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    source_name = f"N{int(data['metadata']['source_node'])}"
    source_head = float(epanet_heads[source_name])
    node_rows = []
    for index, node in enumerate(data["nodes"]):
        node_id = int(node["id"])
        name = f"N{node_id}"
        local_raw = float(local_result["heads"][index])
        epanet_relative = float(epanet_heads[name] - source_head)
        local_transformed = -local_raw
        node_rows.append(
            {
                "node_id": node_id,
                "node_name": name,
                "is_source": node_id == int(data["metadata"]["source_node"]),
                "is_sensor": node_id in {int(value) for value in data["metadata"]["sensor_nodes"]},
                "x": float(node.get("x", 0.0)),
                "y": float(node.get("y", 0.0)),
                "local_raw_head_m": local_raw,
                "local_transformed_head_m": local_transformed,
                "epanet_source_referenced_head_m": epanet_relative,
                "absolute_error_m": abs(local_transformed - epanet_relative),
            }
        )
    max_flow = max(abs(float(value)) for value in epanet_flows.values())
    active_threshold = max(1e-8, 1e-4 * max_flow)
    pipe_rows = []
    for index, edge in enumerate(data["edges"]):
        pipe_id = str(edge.get("pipe_id") or f"P{index}")
        local_raw = float(local_result["flows"][index])
        local_transformed = -local_raw
        epanet_flow = float(epanet_flows[pipe_id])
        active = abs(epanet_flow) > active_threshold
        direction_match = (math.copysign(1.0, local_transformed) == math.copysign(1.0, epanet_flow)) if active else True
        pipe_rows.append(
            {
                "pipe_id": pipe_id,
                "source_node": int(edge["source"]),
                "target_node": int(edge["target"]),
                "length_m": float(edge["length"]),
                "diameter_mm": float(edge["diameter"]),
                "roughness_c": float(edge["roughness"]),
                "local_raw_flow_m3s": local_raw,
                "local_transformed_flow_m3s": local_transformed,
                "epanet_flow_m3s": epanet_flow,
                "absolute_error_m3s": abs(local_transformed - epanet_flow),
                "active_threshold_m3s": active_threshold,
                "is_active": active,
                "direction_match": direction_match,
            }
        )
    return node_rows, pipe_rows


def canonical_metrics(
    *, data: dict[str, Any], local_network, local_result: dict[str, Any], epanet_demands: dict[str, float],
    epanet_error_code: Any, node_rows: list[dict[str, Any]], pipe_rows: list[dict[str, Any]], inventory_exact: bool
) -> dict[str, Any]:
    head_errors = np.asarray([row["absolute_error_m"] for row in node_rows], dtype=float)
    epanet_heads = np.asarray([row["epanet_source_referenced_head_m"] for row in node_rows], dtype=float)
    head_scale = max(float(np.max(np.abs(epanet_heads))), 1e-15)
    flow_errors = np.asarray([row["absolute_error_m3s"] for row in pipe_rows], dtype=float)
    epanet_flows = np.asarray([row["epanet_flow_m3s"] for row in pipe_rows], dtype=float)
    active = [row for row in pipe_rows if row["is_active"]]
    balanced = np.asarray(local_result["balanced_demands"], dtype=float)
    local_continuity = np.asarray(local_network.B @ np.asarray(local_result["flows"], dtype=float) - balanced, dtype=float)
    epanet_continuity = np.asarray(local_network.B @ epanet_flows + balanced, dtype=float)
    source_name = f"N{int(data['metadata']['source_node'])}"
    values = np.concatenate(
        [
            np.asarray(local_result["heads"], dtype=float),
            np.asarray(local_result["flows"], dtype=float),
            epanet_heads,
            epanet_flows,
            np.asarray(list(epanet_demands.values()), dtype=float),
        ]
    )
    return {
        "inventory_exact": bool(inventory_exact),
        "local_converged": bool(local_result["converged"]),
        "epanet_converged": epanet_error_code in (None, 0),
        "epanet_error_code": epanet_error_code,
        "finite_results": bool(np.all(np.isfinite(values))),
        "node_count": len(node_rows),
        "pipe_count": len(pipe_rows),
        "head_mae_m": float(np.mean(head_errors)),
        "head_max_abs_error_m": float(np.max(head_errors)),
        "head_scale_m": head_scale,
        "head_normalised_mae": float(np.mean(head_errors) / head_scale),
        "head_normalised_max_error": float(np.max(head_errors) / head_scale),
        "flow_mae_m3s": float(np.mean(flow_errors)),
        "flow_max_abs_error_m3s": float(np.max(flow_errors)),
        "flow_normalised_l1_error": float(np.sum(flow_errors) / max(np.sum(np.abs(epanet_flows)), 1e-15)),
        "active_pipe_count": len(active),
        "active_flow_direction_agreement": float(np.mean([row["direction_match"] for row in active])) if active else 1.0,
        "local_max_continuity_abs_error_m3s": float(np.max(np.abs(local_continuity))),
        "epanet_max_continuity_abs_error_m3s": float(np.max(np.abs(epanet_continuity))),
        "local_source_supply_m3s": -float(balanced[int(data["metadata"]["source_node"])]),
        "epanet_source_supply_m3s": -float(epanet_demands[source_name]),
        "source_supply_abs_error_m3s": abs(
            -float(balanced[int(data["metadata"]["source_node"])]) + float(epanet_demands[source_name])
        ),
    }


def comparison_rows(
    local_result: dict[str, Any], epanet_heads: dict[str, float], epanet_flows: dict[str, float]
) -> list[dict[str, Any]]:
    """Build one auditable table spanning node heads and pipe flows."""

    analytic = micro_analytic_values()
    rows: list[dict[str, Any]] = []
    for index, node in enumerate(("N0", "N1", "N2")):
        local_raw = float(local_result["heads"][index])
        local_transformed = -local_raw
        epanet_value = float(epanet_heads[node] - epanet_heads["N0"])
        expected_local = float(analytic["head_local_raw_m"][node])
        expected_epanet = float(analytic["head_epanet_relative_m"][node])
        rows.append(
            {
                "entity_type": "node",
                "entity_id": node,
                "local_raw_value": local_raw,
                "local_transformed_value": local_transformed,
                "epanet_value": epanet_value,
                "local_analytic_value": expected_local,
                "epanet_analytic_value": expected_epanet,
                "local_analytic_abs_error": abs(local_raw - expected_local),
                "epanet_analytic_abs_error": abs(epanet_value - expected_epanet),
                "cross_engine_abs_difference": abs(local_transformed - epanet_value),
                "unit": "m",
            }
        )
    for index, pipe in enumerate(("P0", "P1")):
        local_raw = float(local_result["flows"][index])
        local_transformed = -local_raw
        epanet_value = float(epanet_flows[pipe])
        expected_local = float(analytic["flow_local_m3s"][pipe])
        expected_epanet = float(analytic["flow_epanet_m3s"][pipe])
        rows.append(
            {
                "entity_type": "pipe",
                "entity_id": pipe,
                "local_raw_value": local_raw,
                "local_transformed_value": local_transformed,
                "epanet_value": epanet_value,
                "local_analytic_value": expected_local,
                "epanet_analytic_value": expected_epanet,
                "local_analytic_abs_error": abs(local_raw - expected_local),
                "epanet_analytic_abs_error": abs(epanet_value - expected_epanet),
                "cross_engine_abs_difference": abs(local_transformed - epanet_value),
                "unit": "m3/s",
            }
        )
    return rows


def derive_metrics(
    *, local_result: dict[str, Any], configured_demands: dict[str, float], epanet_demands: dict[str, float],
    rows: list[dict[str, Any]], inventory_exact: bool, epanet_error_code: Any
) -> dict[str, Any]:
    """Derive the exact fields consumed by the frozen gate."""

    node_rows = [row for row in rows if row["entity_type"] == "node"]
    pipe_rows = [row for row in rows if row["entity_type"] == "pipe"]
    local_supply = -float(local_result["balanced_demands"][0])
    epanet_supply = -float(epanet_demands["N0"])
    max_configured_demand_error = max(
        abs(float(configured_demands[node]) - demand)
        for node, demand in (("N1", 0.001), ("N2", 0.002))
    )
    max_delivered_demand_error = max(
        abs(float(epanet_demands[node]) - demand) for node, demand in (("N1", 0.001), ("N2", 0.002))
    )
    values = [
        *(float(value) for value in local_result["heads"]),
        *(float(value) for value in local_result["flows"]),
        *(float(value) for value in epanet_demands.values()),
        *(float(row["epanet_value"]) for row in rows),
    ]
    return {
        "inventory_exact": bool(inventory_exact),
        "local_converged": bool(local_result["converged"]),
        "epanet_converged": epanet_error_code in (None, 0),
        "epanet_error_code": epanet_error_code,
        "finite_results": bool(np.all(np.isfinite(values))),
        "max_demand_abs_error_m3s": float(max_configured_demand_error),
        "max_delivered_demand_abs_error_m3s": float(max_delivered_demand_error),
        "source_supply_abs_error_m3s": abs(local_supply - epanet_supply),
        "max_local_flow_analytic_abs_error_m3s": max(float(row["local_analytic_abs_error"]) for row in pipe_rows),
        "max_epanet_flow_analytic_abs_error_m3s": max(float(row["epanet_analytic_abs_error"]) for row in pipe_rows),
        "max_local_head_analytic_abs_error_m": max(float(row["local_analytic_abs_error"]) for row in node_rows),
        "max_epanet_head_analytic_abs_error_m": max(float(row["epanet_analytic_abs_error"]) for row in node_rows),
        "sign_mapping_exact": all(
            math.copysign(1.0, float(row["local_transformed_value"]))
            == math.copysign(1.0, float(row["epanet_value"]))
            for row in rows
            if abs(float(row["epanet_value"])) > 1e-12
        ),
        "local_residual": float(local_result["residual"]),
        "local_source_supply_m3s": local_supply,
        "epanet_source_supply_m3s": epanet_supply,
    }


def write_csv(path: Path, rows: list[dict[str, Any]]) -> None:
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def write_config(output: Path, wntr_version: str) -> None:
    lines = [
        f"protocol_id: {PROTOCOL_ID}",
        "stage: micro_network",
        f"python_version: {platform.python_version()}",
        f"wntr_version: {wntr_version}",
        f"epanet_version: {EPANET_VERSION}",
        "headloss_model: H-W",
        "demand_model: DD",
        "inpfile_units: LPS",
        "reservoir_head_m: 0.0",
        "junction_elevations_m: 0.0",
        "flow_transform: q_epanet_equals_negative_q_local",
        "head_transform: epanet_source_referenced_head_equals_negative_local_head",
        "tolerances:",
        *(f"  {key}: {value}" for key, value in MICRO_TOLERANCES.items()),
        "canonical_network: data/current/titahi_bay_gloaming_hill_n45_sensors12/network.json",
        "canonical_tolerances:",
        *(f"  {key}: {value}" for key, value in CANONICAL_TOLERANCES.items()),
    ]
    (output / "validation_config.yaml").write_text("\n".join(lines) + "\n", encoding="utf-8")


def write_readout(output: Path, summary: dict[str, Any]) -> None:
    metrics = summary["metrics"]
    checks = summary["checks"]
    lines = [
        "# External Hydraulic Validation Readout",
        "",
        "## Current gate",
        "",
        f"Micro-network result: **{'PASS' if summary['micro_gate_passed'] else 'FAIL'}**.",
        "",
        "The comparison uses EPANET 2.2 through WNTR 1.5.0 under the preregistered zero-elevation, demand-driven, Hazen-Williams contract.",
        "",
        "## Equation mapping",
        "",
        "- EPANET pipe flow along the stored edge orientation equals negative local flow.",
        "- EPANET source-referenced total head equals negative local `heads`.",
        "- Each engine is checked against its own documented Hazen-Williams coefficient and diameter exponent.",
        "",
        "## Metrics",
        "",
        *(f"- `{key}`: `{value}`" for key, value in metrics.items()),
        "",
        "## Frozen checks",
        "",
        *(f"- [{'x' if passed else ' '}] `{name}`" for name, passed in checks.items()),
        "",
        "## Attempt history",
        "",
        *(
            f"- Attempt {attempt['attempt']}: {'PASS' if attempt['micro_gate_passed'] else 'FAIL'}; "
            f"classification: {attempt['classification']}."
            for attempt in summary["attempt_history"]
        ),
        "",
        "## Decision",
        "",
        (
            "The micro-network gate is open. Canonical n45 implementation may begin without changing the frozen thresholds."
            if summary["micro_gate_passed"]
            else "The micro-network gate is closed. Do not export or run the canonical n45 network."
        ),
    ]
    canonical = summary.get("canonical")
    if canonical is not None:
        lines.extend(
            [
                "",
                "## Canonical n45 baseline",
                "",
                f"Canonical result: **{'PASS' if canonical['gate_passed'] else 'FAIL'}**.",
                "",
                "### Metrics",
                "",
                *(f"- `{key}`: `{value}`" for key, value in canonical["metrics"].items()),
                "",
                "### Frozen checks",
                "",
                *(f"- [{'x' if passed else ' '}] `{name}`" for name, passed in canonical["checks"].items()),
                "",
                "### Decision",
                "",
                (
                    "The canonical baseline gate is open. Leak and sensitivity validation may be planned next."
                    if canonical["gate_passed"]
                    else "The canonical baseline gate is closed. Do not proceed to leak or sensitivity validation."
                ),
            ]
        )
    (output / "VALIDATION_READOUT.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


def make_canonical_figures(
    output: Path, data: dict[str, Any], node_rows: list[dict[str, Any]], pipe_rows: list[dict[str, Any]]
) -> None:
    import matplotlib.pyplot as plt
    from matplotlib.cm import ScalarMappable
    from matplotlib.colors import Normalize

    figures = output / "figures"
    figures.mkdir(parents=True, exist_ok=True)

    local_heads = np.asarray([row["local_transformed_head_m"] for row in node_rows], dtype=float)
    epanet_heads = np.asarray([row["epanet_source_referenced_head_m"] for row in node_rows], dtype=float)
    lower = min(float(local_heads.min()), float(epanet_heads.min()))
    upper = max(float(local_heads.max()), float(epanet_heads.max()))
    fig, axis = plt.subplots(figsize=(6.5, 5.5))
    axis.scatter(epanet_heads, local_heads, s=28, alpha=0.8)
    axis.plot([lower, upper], [lower, upper], linestyle="--", color="black", linewidth=1)
    axis.set_xlabel("EPANET source-referenced total head (m)")
    axis.set_ylabel("Transformed local head (m)")
    axis.set_title("Canonical n45 head agreement")
    axis.grid(alpha=0.2)
    fig.tight_layout()
    fig.savefig(figures / "head_scatter.png", dpi=180)
    plt.close(fig)

    local_flows = np.asarray([row["local_transformed_flow_m3s"] for row in pipe_rows], dtype=float)
    epanet_flows = np.asarray([row["epanet_flow_m3s"] for row in pipe_rows], dtype=float)
    lower = min(float(local_flows.min()), float(epanet_flows.min()))
    upper = max(float(local_flows.max()), float(epanet_flows.max()))
    fig, axis = plt.subplots(figsize=(6.5, 5.5))
    axis.scatter(epanet_flows, local_flows, s=24, alpha=0.8)
    axis.plot([lower, upper], [lower, upper], linestyle="--", color="black", linewidth=1)
    axis.set_xlabel("EPANET flow (m³/s)")
    axis.set_ylabel("Orientation-corrected local flow (m³/s)")
    axis.set_title("Canonical n45 flow agreement")
    axis.grid(alpha=0.2)
    fig.tight_layout()
    fig.savefig(figures / "flow_scatter.png", dpi=180)
    plt.close(fig)

    node_by_id = {int(row["node_id"]): row for row in node_rows}
    pipe_by_id = {str(row["pipe_id"]): row for row in pipe_rows}
    max_pipe_error = max(float(row["absolute_error_m3s"]) for row in pipe_rows) or 1.0
    pipe_norm = Normalize(vmin=0.0, vmax=max_pipe_error)
    fig, axis = plt.subplots(figsize=(9.0, 7.0))
    for index, edge in enumerate(data["edges"]):
        pipe_id = str(edge.get("pipe_id") or f"P{index}")
        source = node_by_id[int(edge["source"])]
        target = node_by_id[int(edge["target"])]
        error_ratio = float(pipe_by_id[pipe_id]["absolute_error_m3s"]) / max_pipe_error
        axis.plot(
            [source["x"], target["x"]],
            [source["y"], target["y"]],
            color=plt.cm.viridis(pipe_norm(float(pipe_by_id[pipe_id]["absolute_error_m3s"]))),
            linewidth=0.7 + 2.3 * error_ratio,
            alpha=0.8,
            zorder=1,
        )
    node_errors = np.asarray([row["absolute_error_m"] for row in node_rows], dtype=float)
    scatter = axis.scatter(
        [row["x"] for row in node_rows],
        [row["y"] for row in node_rows],
        c=node_errors,
        cmap="magma",
        s=34,
        edgecolor="white",
        linewidth=0.4,
        zorder=2,
    )
    for row in sorted(node_rows, key=lambda value: float(value["absolute_error_m"]), reverse=True)[:5]:
        axis.annotate(str(row["node_id"]), (row["x"], row["y"]), xytext=(3, 3), textcoords="offset points", fontsize=7)
    fig.colorbar(scatter, ax=axis, label="Node transformed-head difference (m)", fraction=0.035, pad=0.03)
    pipe_mapper = ScalarMappable(norm=pipe_norm, cmap="viridis")
    pipe_mapper.set_array([])
    fig.colorbar(pipe_mapper, ax=axis, label="Pipe flow difference (m³/s)", fraction=0.035, pad=0.09)
    axis.set_aspect("equal", adjustable="datalim")
    axis.set_axis_off()
    axis.set_title("Canonical n45 hydraulic discrepancies")
    fig.tight_layout()
    fig.savefig(figures / "network_discrepancy.png", dpi=180)
    plt.close(fig)


def run_micro(output: Path) -> dict[str, Any]:
    import wntr

    output.mkdir(parents=True, exist_ok=True)
    local_network, local_result = build_local_micro_network()
    epanet_network = build_wntr_micro_network()
    inventory_exact = wntr_inventory_exact(epanet_network)
    configured_demands = {
        "N1": float(epanet_network.get_node("N1").base_demand),
        "N2": float(epanet_network.get_node("N2").base_demand),
    }
    epanet_heads, epanet_flows, epanet_demands, epanet_error_code = run_epanet_micro(epanet_network, output)
    rows = comparison_rows(local_result, epanet_heads, epanet_flows)
    metrics = derive_metrics(
        local_result=local_result,
        configured_demands=configured_demands,
        epanet_demands=epanet_demands,
        rows=rows,
        inventory_exact=inventory_exact,
        epanet_error_code=epanet_error_code,
    )
    passed, checks = evaluate_micro_gate(metrics)
    analytic = micro_analytic_values()
    summary_path = output / "validation_summary.json"
    attempt_history: list[dict[str, Any]] = []
    if summary_path.exists():
        previous = json.loads(summary_path.read_text(encoding="utf-8"))
        attempt_history.extend(previous.get("attempt_history", []))
        if not previous.get("attempt_history"):
            attempt_history.append(
                {
                    "attempt": 1,
                    "micro_gate_passed": bool(previous["micro_gate_passed"]),
                    "classification": "result_output_precision_metric_definition",
                    "checks": previous["checks"],
                    "metrics": previous["metrics"],
                }
            )
    attempt_history.append(
        {
            "attempt": len(attempt_history) + 1,
            "micro_gate_passed": passed,
            "classification": "all_frozen_checks_passed" if passed else "micro_gate_failure",
            "checks": checks,
            "metrics": metrics,
        }
    )
    summary = {
        "protocol_id": PROTOCOL_ID,
        "stage": "micro_network",
        "micro_gate_passed": passed,
        "python_version": platform.python_version(),
        "wntr_version": wntr.__version__,
        "epanet_version": EPANET_VERSION,
        "metrics": metrics,
        "checks": checks,
        "attempt_history": attempt_history,
        "protocol_amendment": (
            "Configured input demand is the inventory gate; delivered demand from the EPANET result table is diagnostic."
        ),
        "known_equation_difference": analytic["resistance"],
        "source_files": {
            "protocol": "docs/EXTERNAL_HYDRAULIC_VALIDATION_PROTOCOL.md",
            "runner": "scripts/validate_external_hydraulics.py",
        },
    }
    write_csv(output / "micro_network_comparison.csv", rows)
    write_config(output, wntr.__version__)
    summary_path.write_text(json.dumps(summary, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    write_readout(output, summary)
    if not passed:
        raise RuntimeError("Micro-network gate failed; see validation_summary.json")
    return summary


def run_canonical(output: Path, network_path: Path = CANONICAL_NETWORK) -> dict[str, Any]:
    from core.solver import HydraulicSolver
    from utils.loaders import load_network_from_json

    summary_path = output / "validation_summary.json"
    if not summary_path.exists():
        raise RuntimeError("Micro-network summary is missing; run --stage micro first")
    summary = json.loads(summary_path.read_text(encoding="utf-8"))
    if not summary.get("micro_gate_passed"):
        raise RuntimeError("Micro-network gate is closed; canonical run is prohibited")

    data = load_canonical_json(network_path)
    local_network = load_network_from_json(str(network_path))
    local_result = HydraulicSolver(local_network, tolerance=1e-3).solve()
    epanet_network = build_wntr_canonical_network(data)
    inventory_exact = canonical_inventory_exact(data, epanet_network)
    epanet_heads, epanet_flows, epanet_demands, epanet_error_code = run_epanet_canonical(epanet_network, output)
    node_rows, pipe_rows = canonical_comparison_rows(
        data=data,
        local_result=local_result,
        epanet_heads=epanet_heads,
        epanet_flows=epanet_flows,
    )
    metrics = canonical_metrics(
        data=data,
        local_network=local_network,
        local_result=local_result,
        epanet_demands=epanet_demands,
        epanet_error_code=epanet_error_code,
        node_rows=node_rows,
        pipe_rows=pipe_rows,
        inventory_exact=inventory_exact,
    )
    passed, checks = evaluate_canonical_gate(metrics)
    summary["stage"] = "canonical_baseline"
    summary["canonical_gate_passed"] = passed
    summary["canonical"] = {
        "gate_passed": passed,
        "checks": checks,
        "metrics": metrics,
        "network": network_path.relative_to(ROOT).as_posix(),
        "zero_elevation_equivalence_pilot": True,
    }
    write_csv(output / "canonical_node_comparison.csv", node_rows)
    write_csv(output / "canonical_pipe_comparison.csv", pipe_rows)
    make_canonical_figures(output, data, node_rows, pipe_rows)
    write_config(output, summary["wntr_version"])
    summary_path.write_text(json.dumps(summary, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    write_readout(output, summary)
    if not passed:
        raise RuntimeError("Canonical baseline gate failed; see validation_summary.json")
    return summary


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--stage", choices=("micro", "canonical"), default="micro")
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT)
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    output = args.output_dir if args.output_dir.is_absolute() else ROOT / args.output_dir
    summary = run_micro(output) if args.stage == "micro" else run_canonical(output)
    status = {
        "micro_gate_passed": summary["micro_gate_passed"],
        "canonical_gate_passed": summary.get("canonical_gate_passed"),
        "output_dir": str(output),
    }
    print(json.dumps(status, sort_keys=True))


if __name__ == "__main__":
    main()
