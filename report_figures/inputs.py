"""Hash-checked paths for every retained input; no scientific code imports."""

import hashlib
import json
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
LOCK = json.loads((HERE / "input_lock.json").read_text(encoding="utf-8"))

# Paths and SHA-256 values for these groups are in the same immutable runtime lock.
ADDITIONAL_FIGURE_INPUTS = {
    "f12_reduction_sequence": (
        "reduction_operations",
        "reduction_statistics",
        "reduction_curve",
        "reduction_gate",
        "hydraulic_summary",
        "exact_nodes",
        "exact_pipes",
    ),
    "f13_forward_verification": (
        "epanet_heads",
        "epanet_pipes",
        "epanet_summary",
        "epanet_columns",
        "epanet_sensitivity_summary",
        "epanet_inverse",
    ),
    "f14_leak_size": ("leak_accuracy", "leak_signals", "leak_trials", "signature_tensor", "signature_states", "signature_columns"),
    "f15_lit_evaluation_design": ("literature_design",),
}


class FigureStopped(RuntimeError):
    """A declared data or numerical stop condition prevents this figure."""


def path(key):
    item = LOCK[key]
    p = ROOT / item["path"]
    if not p.is_file():
        raise FigureStopped(f"Missing input: {p}")
    actual = hashlib.sha256(p.read_bytes()).hexdigest()
    if actual != item["sha256"] or item["register_status"] == "MISMATCH":
        raise FigureStopped(f"Input hash mismatch: {p}; expected {item['sha256']}; actual {actual}")
    return p


def frame(key):
    data = pd.read_csv(path(key))
    data["_source_row"] = data.index + 2
    return data


def read_json(key):
    return json.loads(path(key).read_text(encoding="utf-8"))


def verify_all():
    return {key: str(path(key)) for key in LOCK}


def signature_inputs():
    """Read the explicitly authorised top-level retained NPY/CSV/JSON inputs."""
    tensor_path = path("signature_tensor")
    gate = read_json("signature_gate")
    if hashlib.sha256(tensor_path.read_bytes()).hexdigest() != gate["tensor_sha256"] or not gate["passed"]:
        raise FigureStopped("Retained sensitivity tensor does not pass its G0 hash/gate contract")
    tensor = np.load(tensor_path, allow_pickle=False)
    states, columns, sensors, diagnostics = [frame("signature_" + k) for k in ["states", "columns", "sensors", "diagnostics"]]
    if tensor.shape != (3, 12, 178) or not np.isfinite(tensor).all():
        raise FigureStopped("Expected finite retained sensitivity shape (3, 12, 178)")
    if list(states.tensor_position) != [0, 1, 2] or list(states.state) != [195, 34, 114]:
        raise FigureStopped("Retained demand-state order differs from the supplied contract")
    if list(columns.candidate_position) != list(range(178)) or not columns.parent_node_id.is_unique:
        raise FigureStopped("Candidate columns are not the 178 ordered unique locations")
    if list(sensors.sensor_position) != list(range(12)) or not sensors.parent_node_id.is_unique:
        raise FigureStopped("Sensor rows are not the 12 ordered unique locations")
    if (
        not diagnostics.baseline_converged.all()
        or not diagnostics.columns_converged.eq(178).all()
        or not diagnostics.failed_columns.eq(0).all()
    ):
        raise FigureStopped("Retained sensitivity convergence diagnostics do not pass")
    if list(diagnostics.state) != list(states.state):
        raise FigureStopped("Diagnostic states do not match tensor positions")
    sensor_mask = columns.parent_node_id.isin(sensors.parent_node_id).to_numpy()
    truth_mask = columns.truth_location.to_numpy(dtype=bool)
    if sensor_mask.sum() != 12 or truth_mask.sum() != 9:
        raise FigureStopped("Expected 12 sensor-node candidates and nine truth sites")
    return tensor, states, columns, sensors, sensor_mask, truth_mask
