"""Ideal-model leak detection power from large magnitudes downward."""

from __future__ import annotations

import argparse
import json

import numpy as np
from scipy.stats import chi2, ncx2

from .additional_testing import predict_heads
from .forward import HydraulicSolver
from .titahi_bay import SENSOR_NODES, build_titahi_bay_network

DEFAULT_MAGNITUDES_LPS = (
    0.20,
    0.14,
    0.10,
    0.08,
    0.06,
    0.04,
    0.03,
    0.02,
    0.015,
    0.010,
    0.0075,
    0.005,
    0.003,
    0.002,
    0.001,
)


def _smallest_passing(rows, key, threshold):
    passing = [row["leak_lps"] for row in rows if row[key] >= threshold]
    return min(passing) if passing else None


def run_detection_limit(
    *,
    magnitudes_lps=DEFAULT_MAGNITUDES_LPS,
    noise_std_m=0.001,
    false_alarm_probability=0.01,
    nodes=None,
):
    """Compute Gaussian detection power for an exact known no-leak baseline.

    The statistic is the sum of squared, noise-standardised pressure residuals.
    Under the ideal no-leak model it is chi-square distributed.  Under a fixed
    synthetic leak it is noncentral chi-square, allowing detection power to be
    evaluated without Monte Carlo noise.
    """
    magnitudes_lps = tuple(float(value) for value in magnitudes_lps)
    if not magnitudes_lps or any(not np.isfinite(value) or value <= 0 for value in magnitudes_lps):
        raise ValueError("magnitudes_lps must contain finite positive values")
    if any(a <= b for a, b in zip(magnitudes_lps, magnitudes_lps[1:], strict=False)):
        raise ValueError("magnitudes_lps must be strictly descending")
    if not np.isfinite(noise_std_m) or noise_std_m <= 0:
        raise ValueError("noise_std_m must be finite and positive")
    if not np.isfinite(false_alarm_probability) or not 0 < false_alarm_probability < 1:
        raise ValueError("false_alarm_probability must be between zero and one")

    network = build_titahi_bay_network()
    solver = HydraulicSolver(network, tolerance=1e-8)
    all_nodes = list(range(1, network.num_nodes))
    nodes = all_nodes if nodes is None else list(nodes)
    if not nodes or len(set(nodes)) != len(nodes) or any(node not in all_nodes for node in nodes):
        raise ValueError("nodes must be unique valid non-source indices")
    sensors = list(SENSOR_NODES)
    baseline = solver.solve(network.demands)
    if not baseline["converged"] and baseline["residual"] >= solver.tolerance:
        raise RuntimeError("Detection-limit baseline hydraulic solve failed")
    baseline_sensed = baseline["heads"][sensors]
    degrees_of_freedom = len(sensors)
    threshold = float(chi2.ppf(1.0 - false_alarm_probability, degrees_of_freedom))
    rows = []
    node_rows = {}

    for magnitude_lps in magnitudes_lps:
        hypotheses = [(node, magnitude_lps / 1000.0) for node in nodes]
        leak_heads = predict_heads(solver, network.demands, hypotheses)[:, sensors]
        standardized_signals = (leak_heads - baseline_sensed) / noise_std_m
        noncentrality = np.sum(standardized_signals**2, axis=1)
        powers = ncx2.sf(threshold, degrees_of_freedom, noncentrality)
        hardest_index = int(np.argmin(powers))
        easiest_index = int(np.argmax(powers))
        row = {
            "leak_lps": magnitude_lps,
            "leak_as_pct_of_nominal_dma_demand": float(
                100 * magnitude_lps / (1000 * np.sum(network.demands[1:]))
            ),
            "minimum_node_detection_power_pct": float(100 * powers[hardest_index]),
            "median_node_detection_power_pct": float(100 * np.median(powers)),
            "mean_node_detection_power_pct": float(100 * np.mean(powers)),
            "maximum_node_detection_power_pct": float(100 * powers[easiest_index]),
            "nodes_with_at_least_95pct_power_pct": float(100 * np.mean(powers >= 0.95)),
            "hardest_node": int(nodes[hardest_index]),
            "easiest_node": int(nodes[easiest_index]),
            "minimum_signal_noise_l2": float(np.sqrt(noncentrality[hardest_index])),
            "median_signal_noise_l2": float(np.median(np.sqrt(noncentrality))),
        }
        rows.append(row)
        node_rows[str(magnitude_lps)] = {
            str(node): {
                "detection_power_pct": float(100 * power),
                "signal_noise_l2": float(np.sqrt(signal)),
            }
            for node, power, signal in zip(nodes, powers, noncentrality, strict=True)
        }

    return {
        "experiment": "ideal-model descending leak detection-power sweep",
        "conditions": {
            "synthetic_only": True,
            "exact_known_no_leak_baseline": True,
            "fixed_nominal_nodal_demands": True,
            "demand_or_model_error_included": False,
            "sensor_nodes": sensors,
            "noise_distribution": "independent Gaussian",
            "noise_std_m": noise_std_m,
            "false_alarm_probability": false_alarm_probability,
            "test_statistic": "sum of squared pressure residuals divided by noise variance",
            "null_distribution": f"chi-square with {degrees_of_freedom} degrees of freedom",
            "decision_threshold": threshold,
            "nominal_dma_demand_lps": float(1000 * np.sum(network.demands[1:])),
            "truth_nodes": nodes,
        },
        "by_magnitude_descending": rows,
        "tested_grid_thresholds": {
            "smallest_magnitude_with_95pct_median_node_power_lps": _smallest_passing(
                rows, "median_node_detection_power_pct", 95.0
            ),
            "smallest_magnitude_with_95pct_power_at_every_node_lps": _smallest_passing(
                rows, "minimum_node_detection_power_pct", 95.0
            ),
            "smallest_magnitude_with_half_of_nodes_at_95pct_power_lps": _smallest_passing(
                rows, "nodes_with_at_least_95pct_power_pct", 50.0
            ),
        },
        "by_node_and_magnitude": node_rows,
        "interpretation_limits": [
            "Detection means rejecting an exact no-leak model at the declared false-alarm probability.",
            "This is detection power, not exact leak localisation accuracy.",
            "The chi-square calibration is optimistic when demand, boundary, pipe, or sensor-bias errors are present.",
            "Threshold magnitudes are limited to the tested descending grid and are not field limits.",
        ],
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--noise-std-m", type=float, default=0.001)
    parser.add_argument("--false-alarm-probability", type=float, default=0.01)
    args = vars(parser.parse_args())
    try:
        result = run_detection_limit(**args)
    except ValueError as exc:
        parser.error(str(exc))
    print(json.dumps(result, indent=2, sort_keys=True, allow_nan=False))
