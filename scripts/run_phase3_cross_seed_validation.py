#!/usr/bin/env python3
"""Run the preregistered Phase 3 cross-seed generalisation study."""

from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import sys
import tempfile
import time
from pathlib import Path
from typing import Any

import networkx as nx
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
FORWARD = ROOT / "forward-model-refined"
for path in (ROOT, FORWARD):
    if str(path) not in sys.path:
        sys.path.insert(0, str(path))

from core.solver import HydraulicSolver  # noqa: E402
from utils.loaders import load_network_from_json  # noqa: E402

from scripts import generate_realistic_map_network as network_generator  # noqa: E402
from scripts.build_evaluation_protocol import (  # noqa: E402
    aggregate_candidate_metrics,
    aggregate_parameter_metrics,
    parameter_choice,
    per_sample_candidate_metrics,
    per_sample_parameter_metrics,
    prediction_path,
    select_candidate_rule,
)
from scripts.build_methodology_deep_dive import column_metrics, l_curve_corner  # noqa: E402

PROTOCOL_ID = "cross_seed_generalisation_v1"
PROTOCOL_PATH = (
    ROOT
    / "docs"
    / "archive"
    / "frozen_validation"
    / "CROSS_SEED_GENERALISATION_PROTOCOL.md"
)
PROTOCOL_SHA256 = "df009238a49f28e6ccb14b26b7572b8306610adddbdc063c18bd57cbd4cfe0e3"
DEFAULT_OUTPUT = ROOT / "results/next_phase/cross_seed_generalisation_v1"
GIS_SNAPSHOT = ROOT / "data/previous_generated/map_backed_titahi_bay_20260613/raw_gis"
SEEDS = (20260721, 20260722, 20260723, 20260724, 20260725)
CONFIGURATIONS = {
    45: ((6, 8, 12, 15), 15),
    60: ((8, 12, 16), 16),
    75: ((10, 15, 20), 20),
    100: ((12, 20, 25), 25),
    150: ((18, 30, 36), 36),
}
CALIBRATION_COUNT = 13
TEST_COUNT = 12
EPSILON = 1e-5
NOISE_SCALE = 1e-3
SOURCE_HASHES = {
    "scripts/generate_realistic_map_network.py": "925ddcfb943a753d5d5af7bceb7f238f89816444396ce68eb4fe3959147558e0",
    "data/real_life_like/generate_scenario_from_real.py": "5d2046bd9ec6ff3c954af0e6ba304d9a9ce8f2f83ae477e245f2a074e0cd45f5",
    "scripts/build_evaluation_protocol.py": "c4c1943cc4f2aa635530631d851253dd88777fcbbe89ea6c7cbca803136ca8d4",
    "scripts/build_methodology_deep_dive.py": "73e2f79584b34f4f872c2f471d025a2b68cbac26e3e35737ff30597e62c805ee",
    "scripts/research_pipeline/research_analysis.py": "ec3d6927e7f37a928681f54d02307574e2ad73a8be894d463d67a07c8294b5b9",
    "forward-model-refined/core/solver.py": "bb863322df76d3c4e4b829c72608e61aa048ce5e863f2bca2a4b79525cb1a73f",
    "forward-model-refined/core/hydraulics.py": "55caaebfbab6f0b61d31e0e02a4b070dd90632995c6e8c3921fa623d28b9931d",
    "forward-model-refined/core/sensitivity.py": "e464561b6edb95dbb6c2504fc0008d785f75ba04a4d92cfadd10d085e2b24837",
}
GIS_HASHES = {
    "water_fittings_nodes.geojson": "8fcf500853257f9221840fb0e784425cd37f6aa4f16e138078de702765a3e35e",
    "water_hydrants.geojson": "c3f959b9c8b6cde48d5a42382934f445ff5179f543094051192eb5c00b5a39a0",
    "water_pipes.geojson": "a73a8df25d5a3b43f1d6a86b1cfeffa72f20c1cf540f39e7de1b8ea9787b0e2d",
    "water_reservoirs_tanks.geojson": "56e089f65c72394fdad5da1a5514b4167a4ee72c09b01dcf2fed938065d25e25",
    "water_valves.geojson": "9556e4014197e6042f3999b91c087f7f9ab1404702b3f8825fbd092aaea76160",
}
COMPACT_NETWORK_FILES = (
    "network.json",
    "metadata.json",
    "nodes.csv",
    "pipes.csv",
    "demand_timeseries.csv",
    "leak_candidates.csv",
    "leak_events.csv",
    "asset_markers.csv",
    "valves_hydrants.csv",
    "validation_summary.json",
)


class SensitivityGenerationError(RuntimeError):
    """Retain partial diagnostics when the frozen sensitivity contract fails."""

    def __init__(self, message: str, diagnostics: list[dict[str, Any]]):
        super().__init__(message)
        self.diagnostics = diagnostics


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def stable_seed(*parts: object) -> int:
    payload = "|".join(str(part) for part in parts).encode("utf-8")
    return int.from_bytes(hashlib.sha256(payload).digest()[:8], "big") % (2**32 - 1)


def verify_frozen_sources() -> None:
    mismatches = []
    if sha256_file(PROTOCOL_PATH) != PROTOCOL_SHA256:
        mismatches.append("Phase 3 protocol hash mismatch")
    for relative, expected in SOURCE_HASHES.items():
        actual = sha256_file(ROOT / relative)
        if actual != expected:
            mismatches.append(f"{relative}: expected {expected}, found {actual}")
    for name, expected in GIS_HASHES.items():
        actual = sha256_file(GIS_SNAPSHOT / name)
        if actual != expected:
            mismatches.append(f"GIS {name}: expected {expected}, found {actual}")
    if mismatches:
        raise RuntimeError("Frozen Phase 3 source mismatch:\n" + "\n".join(mismatches))


def write_protocol_snapshot(output: Path) -> None:
    payload = {
        "protocol_id": PROTOCOL_ID,
        "status": "frozen_before_generation",
        "parent_commit": "4dcb9acf52f769b55a61ffd2b5972b4ed7fa753c",
        "protocol_sha256": PROTOCOL_SHA256,
        "seeds": list(SEEDS),
        "network_sizes": list(CONFIGURATIONS),
        "sensor_counts": {str(size): list(values[0]) for size, values in CONFIGURATIONS.items()},
        "calibration_scenarios_per_configuration": CALIBRATION_COUNT,
        "test_scenarios_per_configuration": TEST_COUNT,
        "finite_difference_epsilon_m3s": EPSILON,
        "noise_scale": NOISE_SCALE,
        "source_hashes": SOURCE_HASHES,
        "gis_hashes": GIS_HASHES,
    }
    (output / "protocol_snapshot.json").write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def graph_from_network_json(data: dict[str, Any]) -> nx.Graph:
    graph = nx.Graph()
    for node in data["nodes"]:
        graph.add_node(int(node["id"]), x_web=float(node["x"]), y_web=float(node["y"]))
    for edge in data["edges"]:
        graph.add_edge(int(edge["source"]), int(edge["target"]), length=float(edge["length"]))
    return graph


def balanced_demands(solver: HydraulicSolver, demands: np.ndarray, leaks: np.ndarray) -> np.ndarray:
    balanced = (np.asarray(demands, dtype=float) + np.asarray(leaks, dtype=float)).copy()
    imbalance = float(np.sum(balanced))
    if abs(imbalance) > 1e-12:
        balanced[solver.source_index] -= imbalance
    return balanced


def flow_initial_heads(solver: HydraulicSolver, demands: np.ndarray, leaks: np.ndarray) -> np.ndarray:
    balanced = balanced_demands(solver, demands, leaks)
    return np.asarray(solver._heads_from_flows(solver._init_flows(balanced)), dtype=float)


def compute_full_sensitivity(network_path: Path) -> tuple[np.ndarray, np.ndarray, list[dict[str, Any]]]:
    network = load_network_from_json(str(network_path))
    solver = HydraulicSolver(network, max_iterations=200, tolerance=1e-6, root_tolerance=1e-9, source_index=0)
    demands = np.asarray(network.demands, dtype=float)
    zeros = np.zeros(network.num_nodes, dtype=float)
    diagnostics: list[dict[str, Any]] = []

    started = time.perf_counter()
    zero_result = solver.solve(demands, leaks=zeros)
    diagnostics.append(
        {
            "attempt": "baseline_zero_start",
            "column_node": -1,
            "converged": bool(zero_result["converged"]),
            "iterations": int(zero_result["iterations"]),
            "residual": float(zero_result["residual"]),
            "elapsed_seconds": time.perf_counter() - started,
            "message": str(zero_result["message"]),
        }
    )

    initial_heads = flow_initial_heads(solver, demands, zeros)
    started = time.perf_counter()
    baseline = solver.solve(demands, leaks=zeros, initial_heads=initial_heads)
    diagnostics.append(
        {
            "attempt": "baseline_flow_derived_start",
            "column_node": -1,
            "converged": bool(baseline["converged"]),
            "iterations": int(baseline["iterations"]),
            "residual": float(baseline["residual"]),
            "elapsed_seconds": time.perf_counter() - started,
            "message": str(baseline["message"]),
        }
    )
    if not baseline["converged"]:
        raise SensitivityGenerationError("Flow-derived baseline failed", diagnostics)

    baseline_heads = np.asarray(baseline["heads"], dtype=float)
    matrix = np.zeros((network.num_nodes, network.num_nodes), dtype=float)
    for node in range(network.num_nodes):
        leaks = np.zeros(network.num_nodes, dtype=float)
        leaks[node] = EPSILON
        started = time.perf_counter()
        result = solver.solve(demands, leaks=leaks, initial_heads=baseline_heads)
        diagnostics.append(
            {
                "attempt": "sensitivity_column",
                "column_node": node,
                "converged": bool(result["converged"]),
                "iterations": int(result["iterations"]),
                "residual": float(result["residual"]),
                "elapsed_seconds": time.perf_counter() - started,
                "message": str(result["message"]),
            }
        )
        if not result["converged"]:
            raise SensitivityGenerationError(f"Sensitivity column {node} failed", diagnostics)
        matrix[:, node] = (np.asarray(result["heads"], dtype=float) - baseline_heads) / EPSILON
    return matrix, baseline_heads, diagnostics


def generate_sample_frame(
    matrix: np.ndarray,
    sensor_nodes: list[int],
    candidate_table: pd.DataFrame,
    count: int,
    seed: int,
) -> pd.DataFrame:
    grouped = (
        candidate_table.assign(node_index=candidate_table["node_index"].astype(int))
        .groupby("node_index", as_index=False)["nominal_leak_rate_m3s"]
        .median()
    )
    grouped = grouped[grouped["node_index"].ne(0)].reset_index(drop=True)
    if len(grouped) < 2:
        raise RuntimeError("At least two distinct non-source leak candidates are required")
    rng = np.random.default_rng(seed)
    rows = []
    sensor_matrix = matrix[np.asarray(sensor_nodes, dtype=int), :]
    for _ in range(count):
        indices = rng.choice(len(grouped), size=2, replace=False)
        truth = np.zeros(matrix.shape[1], dtype=float)
        for index in indices:
            item = grouped.iloc[int(index)]
            rate = max(0.0, float(item["nominal_leak_rate_m3s"]) * float(rng.normal(1.0, 0.08)))
            truth[int(item["node_index"])] += rate
        clean = sensor_matrix @ truth
        scale = max(1e-12, NOISE_SCALE * max(float(np.std(clean)), 1e-12))
        noisy = clean + rng.normal(0.0, scale, size=len(clean))
        row = {f"leak_{node}": float(truth[node]) for node in range(len(truth))}
        row.update({f"head_{node}": float(clean[i]) for i, node in enumerate(sensor_nodes)})
        row.update({f"head_noisy_{node}": float(noisy[i]) for i, node in enumerate(sensor_nodes)})
        rows.append(row)
    return pd.DataFrame(rows)


def generate_network(seed: int, size: int, candidate_count: int, output: Path) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    retained = output / "networks" / f"seed_{seed}" / f"n{size}"
    retained.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=f"p4p-phase3-{seed}-n{size}-", dir="/tmp") as temp:
        temp_output = Path(temp) / "generated"
        args = network_generator.build_parser().parse_args(
            [
                "--data-source", "local-gis-snapshot",
                "--gis-snapshot-dir", str(GIS_SNAPSHOT),
                "--target-nodes", str(size),
                "--sensor-count", str(max(CONFIGURATIONS[size][0])),
                "--seed", str(seed),
                "--population", "270",
                "--leak-candidate-count", str(candidate_count),
                "--true-leak-count", "2",
                "--target-leakage-fraction", "0.08",
                "--candidate-leak-rate-min-lps", "0.002",
                "--candidate-leak-rate-median-lps", "0.018",
                "--candidate-leak-rate-max-lps", "0.08",
                "--no-allow-fallback",
                "--output-dir", str(temp_output),
            ]
        )
        original_fetch = network_generator.fetch_osm_tile
        network_generator.fetch_osm_tile = lambda *_args, **_kwargs: None
        try:
            network_generator.generate_map_network(args)
        finally:
            network_generator.fetch_osm_tile = original_fetch
        for name in COMPACT_NETWORK_FILES:
            shutil.copy2(temp_output / name, retained / name)

    matrix, baseline_heads, diagnostics = compute_full_sensitivity(retained / "network.json")
    np.save(retained / "full_sensitivity.npy", matrix)
    pd.DataFrame({"node": np.arange(len(baseline_heads)), "baseline_head": baseline_heads}).to_csv(
        retained / "baseline_heads.csv", index=False
    )
    return json.loads((retained / "network.json").read_text(encoding="utf-8")), diagnostics


def run_generation(output: Path) -> None:
    if output.exists() and any(output.iterdir()):
        raise FileExistsError(f"Refusing to overwrite non-empty Phase 3 output: {output}")
    output.mkdir(parents=True, exist_ok=True)
    write_protocol_snapshot(output)
    network_rows: list[dict[str, Any]] = []
    dataset_rows: list[dict[str, Any]] = []
    scenario_rows: list[dict[str, Any]] = []
    diagnostic_rows: list[dict[str, Any]] = []
    failures: list[dict[str, Any]] = []

    for seed in SEEDS:
        for size, (sensor_counts, candidate_count) in CONFIGURATIONS.items():
            network_id = f"seed_{seed}:n{size}"
            network_dir = output / "networks" / f"seed_{seed}" / f"n{size}"
            try:
                data, diagnostics = generate_network(seed, size, candidate_count, output)
                graph = graph_from_network_json(data)
                for row in diagnostics:
                    diagnostic_rows.append({"network_id": network_id, "seed": seed, "network_size": size, **row})
                network_rows.append(
                    {
                        "network_id": network_id,
                        "seed": seed,
                        "network_size": size,
                        "nodes": len(data["nodes"]),
                        "edges": len(data["edges"]),
                        "connected": nx.is_connected(graph),
                        "network_sha256": sha256_file(network_dir / "network.json"),
                        "hydraulic_projection_status": "generated",
                    }
                )
                matrix = np.load(network_dir / "full_sensitivity.npy")
                candidates = pd.read_csv(network_dir / "leak_candidates.csv")
            except Exception as exc:
                network_rows.append(
                    {
                        "network_id": network_id,
                        "seed": seed,
                        "network_size": size,
                        "nodes": size,
                        "edges": np.nan,
                        "connected": False,
                        "network_sha256": "",
                        "hydraulic_projection_status": "hydraulic_generation_failed",
                    }
                )
                failures.append(
                    {
                        "stage": "hydraulic_generation",
                        "seed": seed,
                        "network_size": size,
                        "sensor_count": np.nan,
                        "exception_type": type(exc).__name__,
                        "exception_message": str(exc),
                    }
                )
                continue

            for sensor_count in sensor_counts:
                dataset_id = f"seed_{seed}:n{size}:s{sensor_count}"
                dataset_dir = output / "datasets" / f"seed_{seed}" / f"n{size}_sensors{sensor_count}"
                dataset_dir.mkdir(parents=True, exist_ok=True)
                sensor_nodes = network_generator.choose_sensor_nodes(graph, sensor_count, seed)
                selected = matrix[np.asarray(sensor_nodes, dtype=int), :]
                np.save(dataset_dir / "sensitivity_A.npy", selected)
                pd.DataFrame({"sensor_node": sensor_nodes}).to_csv(dataset_dir / "sensor_nodes.csv", index=False)
                calibration_seed = stable_seed(PROTOCOL_ID, seed, size, sensor_count, "calibration")
                test_seed = stable_seed(PROTOCOL_ID, seed, size, sensor_count, "test")
                calibration = generate_sample_frame(matrix, sensor_nodes, candidates, CALIBRATION_COUNT, calibration_seed)
                test = generate_sample_frame(matrix, sensor_nodes, candidates, TEST_COUNT, test_seed)
                calibration.to_csv(dataset_dir / "calibration.csv", index=False)
                test.to_csv(dataset_dir / "test.csv", index=False)
                metadata = {
                    "protocol_id": PROTOCOL_ID,
                    "dataset_id": dataset_id,
                    "network_id": network_id,
                    "network_seed": seed,
                    "network_size": size,
                    "sensor_count": sensor_count,
                    "sensor_nodes": sensor_nodes,
                    "calibration_seed": calibration_seed,
                    "test_seed": test_seed,
                    "calibration_count": CALIBRATION_COUNT,
                    "test_count": TEST_COUNT,
                    "measurement_modes": ["clean", "scenario_noisy"],
                    "noise_scale": NOISE_SCALE,
                    "epsilon_m3s": EPSILON,
                }
                (dataset_dir / "metadata.json").write_text(json.dumps(metadata, indent=2, sort_keys=True) + "\n", encoding="utf-8")
                dataset_rows.append(
                    {
                        "dataset_id": dataset_id,
                        "network_id": network_id,
                        "seed": seed,
                        "network_size": size,
                        "sensor_count": sensor_count,
                        "calibration_count": CALIBRATION_COUNT,
                        "test_count": TEST_COUNT,
                        "sensor_nodes": ";".join(map(str, sensor_nodes)),
                        "status": "generated",
                        "dataset_dir": dataset_dir.relative_to(output).as_posix(),
                    }
                )
                for role, frame in (("calibration", calibration), ("test", test)):
                    for scenario_index, row in frame.iterrows():
                        leak_nodes = [int(col.split("_", 1)[1]) for col in frame.columns if col.startswith("leak_") and float(row[col]) > 0]
                        scenario_rows.append(
                            {
                                "group_id": f"{dataset_id}:{role}:{scenario_index}",
                                "dataset_id": dataset_id,
                                "seed": seed,
                                "network_size": size,
                                "sensor_count": sensor_count,
                                "role": role,
                                "scenario_index": scenario_index,
                                "leak_nodes": ";".join(map(str, leak_nodes)),
                                "leak_count": len(leak_nodes),
                                "measurement_modes": "clean;scenario_noisy",
                            }
                        )

    pd.DataFrame(network_rows).to_csv(output / "network_manifest.csv", index=False)
    pd.DataFrame(dataset_rows).to_csv(output / "dataset_manifest.csv", index=False)
    pd.DataFrame(scenario_rows).to_csv(output / "scenario_manifest.csv", index=False)
    pd.DataFrame(diagnostic_rows).to_csv(output / "hydraulic_generation_diagnostics.csv", index=False)
    pd.DataFrame(failures).to_csv(output / "failure_manifest.csv", index=False)
    source_manifest = {
        "protocol_id": PROTOCOL_ID,
        "protocol_sha256": PROTOCOL_SHA256,
        "runner_sha256": sha256_file(Path(__file__)),
        "source_hashes": SOURCE_HASHES,
        "gis_hashes": GIS_HASHES,
        "expected_networks": len(SEEDS) * len(CONFIGURATIONS),
        "expected_datasets": len(SEEDS) * sum(len(value[0]) for value in CONFIGURATIONS.values()),
    }
    (output / "source_manifest.json").write_text(json.dumps(source_manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(
        json.dumps(
            {
                "networks": len(network_rows),
                "datasets_generated": len(dataset_rows),
                "scenarios": len(scenario_rows),
                "failures": len(failures),
                "output": str(output),
            },
            sort_keys=True,
        )
    )


def audit_generation_failures(output: Path) -> None:
    """Rerun failed frozen attempts only to persist diagnostics omitted by attempt 1."""

    failures = pd.read_csv(output / "failure_manifest.csv")
    rows: list[dict[str, Any]] = []
    confirmations: list[dict[str, Any]] = []
    for failure in failures.itertuples(index=False):
        seed = int(failure.seed)
        size = int(failure.network_size)
        network_id = f"seed_{seed}:n{size}"
        network_path = output / "networks" / f"seed_{seed}" / f"n{size}" / "network.json"
        try:
            _, _, diagnostics = compute_full_sensitivity(network_path)
            observed = "unexpected_success_on_diagnostic_rerun"
        except SensitivityGenerationError as exc:
            diagnostics = exc.diagnostics
            observed = str(exc)
        except Exception as exc:
            diagnostics = []
            observed = f"{type(exc).__name__}: {exc}"
        for diagnostic in diagnostics:
            rows.append({"network_id": network_id, "seed": seed, "network_size": size, **diagnostic})
        confirmations.append(
            {
                "network_id": network_id,
                "seed": seed,
                "network_size": size,
                "original_failure": str(failure.exception_message),
                "diagnostic_rerun_outcome": observed,
                "outcome_matches": observed == str(failure.exception_message),
            }
        )
    pd.DataFrame(rows).to_csv(output / "failed_hydraulic_generation_diagnostics.csv", index=False)
    pd.DataFrame(confirmations).to_csv(output / "failed_generation_confirmation.csv", index=False)
    amendment = {
        "protocol_id": PROTOCOL_ID,
        "status": "diagnostic_persistence_amendment_complete",
        "scientific_settings_changed": False,
        "denominators_changed": False,
        "failed_outcomes_replaced": False,
        "reason": (
            "Generation attempt 1 recorded each exception but discarded partial baseline/column diagnostics when "
            "compute_full_sensitivity raised. Failed frozen cases were rerun only to persist the unavailable rows."
        ),
        "generation_runner_sha256": "107ed2aaa5dfaad13fae6d6d430c0662f6a4e37571ffd5419a6e353e2bd988c2",
        "amended_runner_sha256": sha256_file(Path(__file__)),
        "failed_networks": int(len(failures)),
        "matching_failure_outcomes": int(pd.DataFrame(confirmations)["outcome_matches"].sum()),
    }
    (output / "generation_diagnostic_amendment.json").write_text(
        json.dumps(amendment, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    print(json.dumps(amendment, sort_keys=True))


def load_partition(dataset_dir: Path, role: str, mode: str) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    matrix = np.load(dataset_dir / "sensitivity_A.npy")
    frame = pd.read_csv(dataset_dir / f"{role}.csv")
    leak_columns = sorted(
        (column for column in frame.columns if column.startswith("leak_")),
        key=lambda value: int(value.split("_", 1)[1]),
    )
    prefix = "head_noisy_" if mode == "scenario_noisy" else "head_"
    sensors = pd.read_csv(dataset_dir / "sensor_nodes.csv")["sensor_node"].astype(int).tolist()
    measurement_columns = [f"{prefix}{node}" for node in sensors]
    return matrix, frame[leak_columns].to_numpy(dtype=float), frame[measurement_columns].to_numpy(dtype=float)


def distance_context(network_path: Path) -> tuple[np.ndarray, np.ndarray]:
    data = json.loads(network_path.read_text(encoding="utf-8"))
    graph = graph_from_network_json(data)
    node_count = len(data["nodes"])
    graph_distances = np.full((node_count, node_count), np.inf, dtype=float)
    for source, distances in nx.all_pairs_shortest_path_length(graph):
        for target, value in distances.items():
            graph_distances[int(source), int(target)] = float(value)
    coordinates = np.asarray([[float(node["x"]), float(node["y"])] for node in data["nodes"]], dtype=float)
    geographic = np.linalg.norm(coordinates[:, None, :] - coordinates[None, :, :], axis=2)
    return graph_distances, geographic


def calibration_table(
    matrix: np.ndarray,
    truth: np.ndarray,
    measurement: np.ndarray,
    model: str,
    graph_distances: np.ndarray,
    geographic: np.ndarray,
    lambdas: np.ndarray,
) -> tuple[pd.DataFrame, list[pd.DataFrame]]:
    predictions = prediction_path(matrix, measurement, model, lambdas)
    per_sample = []
    rows = []
    for order, (alpha, prediction) in enumerate(zip(lambdas, predictions, strict=True)):
        metrics = per_sample_parameter_metrics(truth, prediction, measurement, matrix, graph_distances, geographic)
        per_sample.append(metrics)
        rows.append({"lambda": float(alpha), "parameter_order": order, **aggregate_parameter_metrics(metrics)})
    return pd.DataFrame(rows), per_sample


def run_calibration(output: Path) -> None:
    datasets = pd.read_csv(output / "dataset_manifest.csv")
    lambdas = np.logspace(-10, 3, 80)
    rows: list[dict[str, Any]] = []
    for dataset in datasets.itertuples(index=False):
        dataset_dir = output / str(dataset.dataset_dir)
        network_path = output / "networks" / f"seed_{int(dataset.seed)}" / f"n{int(dataset.network_size)}" / "network.json"
        graph_distances, geographic = distance_context(network_path)
        for mode in ("clean", "scenario_noisy"):
            matrix, truth, measurement = load_partition(dataset_dir, "calibration", mode)
            for model in ("ridge", "lasso", "elastic_net"):
                table, _ = calibration_table(
                    matrix, truth, measurement, model, graph_distances, geographic, lambdas
                )
                residual = parameter_choice(table, "residual_minimum")
                graph = parameter_choice(table, "graph_primary")
                coverage = parameter_choice(table, "coverage_burden_primary", 0.80)
                lcurve_value = l_curve_corner(table[["lambda", "solution_norm", "residual_norm"]])
                lcurve = table.iloc[int(np.argmin(np.abs(table["lambda"].to_numpy() - lcurve_value)))]
                selections = (
                    ("residual_minimum", residual),
                    ("l_curve", lcurve),
                    ("graph_primary", graph),
                    ("coverage_burden_primary", coverage),
                )
                for method, selected in selections:
                    base = {
                        "dataset_id": dataset.dataset_id,
                        "seed": int(dataset.seed),
                        "network_size": int(dataset.network_size),
                        "sensor_count": int(dataset.sensor_count),
                        "model": model,
                        "measurement_mode": mode,
                        "selection_method": method,
                        "selection_role": "calibration_only",
                        "calibration_count": CALIBRATION_COUNT,
                    }
                    if selected is None:
                        rows.append({**base, "status": "calibration_infeasible", "selected_lambda": np.nan})
                    else:
                        rows.append(
                            {
                                **base,
                                "status": "selected",
                                "selected_lambda": float(selected["lambda"]),
                                "parameter_order": int(selected["parameter_order"]),
                                "mean_graph_distance": float(selected["mean_graph_distance"]),
                                "within_2_hop_success": float(selected["within_2_hop_success"]),
                                "top_5_complete_support": float(selected["top_5_complete_support"]),
                                "mean_candidate_burden": float(selected["mean_candidate_burden"]),
                                "residual_norm": float(selected["residual_norm"]),
                            }
                        )
    result = pd.DataFrame(rows).sort_values(
        ["seed", "network_size", "sensor_count", "model", "measurement_mode", "selection_method"]
    )
    selection_path = output / "calibration_selections.csv"
    result.to_csv(selection_path, index=False)
    snapshot = {
        "protocol_id": PROTOCOL_ID,
        "status": "frozen_before_test_read",
        "selection_sha256": sha256_file(selection_path),
        "rows": len(result),
        "expected_successful_datasets": len(datasets),
        "test_files_read": False,
    }
    (output / "calibration_selection_snapshot.json").write_text(
        json.dumps(snapshot, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    print(json.dumps(snapshot, sort_keys=True))


def run_test_evaluation(output: Path) -> None:
    selections_path = output / "calibration_selections.csv"
    selections = pd.read_csv(selections_path)
    snapshot = json.loads((output / "calibration_selection_snapshot.json").read_text(encoding="utf-8"))
    if sha256_file(selections_path) != snapshot["selection_sha256"]:
        raise RuntimeError("Calibration selections changed after freezing")
    lambdas = np.logspace(-10, 3, 80)
    test_rows: list[dict[str, Any]] = []
    oracle_rows: list[dict[str, Any]] = []
    for dataset_id, dataset_selections in selections.groupby("dataset_id", sort=True):
        first = dataset_selections.iloc[0]
        seed = int(first["seed"])
        size = int(first["network_size"])
        sensor_count = int(first["sensor_count"])
        dataset_dir = output / "datasets" / f"seed_{seed}" / f"n{size}_sensors{sensor_count}"
        network_path = output / "networks" / f"seed_{seed}" / f"n{size}" / "network.json"
        graph_distances, geographic = distance_context(network_path)
        for mode in ("clean", "scenario_noisy"):
            matrix, truth, measurement = load_partition(dataset_dir, "test", mode)
            for model in ("ridge", "lasso", "elastic_net"):
                subset = dataset_selections[
                    dataset_selections["model"].eq(model) & dataset_selections["measurement_mode"].eq(mode)
                ]
                evaluation_table, evaluation_metrics = calibration_table(
                    matrix, truth, measurement, model, graph_distances, geographic, lambdas
                )
                for selection in subset.itertuples(index=False):
                    base = {
                        "dataset_id": dataset_id,
                        "seed": seed,
                        "network_size": size,
                        "sensor_count": sensor_count,
                        "model": model,
                        "measurement_mode": mode,
                        "selection_method": selection.selection_method,
                        "evaluation_role": "untouched_test",
                        "test_count": TEST_COUNT,
                    }
                    if selection.status != "selected" or not np.isfinite(selection.selected_lambda):
                        test_rows.append({**base, "status": "not_evaluated_calibration_infeasible"})
                        continue
                    alpha = float(selection.selected_lambda)
                    order = int(selection.parameter_order)
                    test_rows.append(
                        {
                            **base,
                            "status": "evaluated",
                            "selected_lambda": alpha,
                            "parameter_order": order,
                            **aggregate_parameter_metrics(evaluation_metrics[order]),
                        }
                    )

                oracle = parameter_choice(evaluation_table, "graph_primary")
                assert oracle is not None
                order = int(oracle["parameter_order"])
                oracle_rows.append(
                    {
                        "dataset_id": dataset_id,
                        "seed": seed,
                        "network_size": size,
                        "sensor_count": sensor_count,
                        "model": model,
                        "measurement_mode": mode,
                        "evaluation_role": "oracle_diagnostic",
                        "is_deployable": False,
                        "selected_lambda": float(oracle["lambda"]),
                        **aggregate_parameter_metrics(evaluation_metrics[order]),
                    }
                )
    pd.DataFrame(test_rows).to_csv(output / "test_results.csv", index=False)
    pd.DataFrame(oracle_rows).to_csv(output / "oracle_diagnostics.csv", index=False)
    print(json.dumps({"test_rows": len(test_rows), "oracle_rows": len(oracle_rows)}, sort_keys=True))


def candidate_specs() -> tuple[tuple[str, float], ...]:
    return tuple(
        [("topk", float(value)) for value in (1, 3, 5, 10, 15, 20)]
        + [("score_mass", float(value)) for value in (0.80, 0.90, 0.95)]
        + [("ambiguity_family", float(value)) for value in (1, 3, 5)]
    )


def candidate_grid(
    matrix: np.ndarray,
    truth: np.ndarray,
    prediction: np.ndarray,
    graph_distances: np.ndarray,
) -> tuple[pd.DataFrame, list[pd.DataFrame]]:
    _, corr = column_metrics(matrix)
    rows = []
    metrics = []
    for order, (rule, value) in enumerate(candidate_specs()):
        per_sample = per_sample_candidate_metrics(truth, prediction, graph_distances, corr, rule, value)
        metrics.append(per_sample)
        rows.append(
            {
                "rule_type": rule,
                "rule_parameter": value,
                "rule_order": order,
                "parameter_order": order,
                **aggregate_candidate_metrics(per_sample),
            }
        )
    return pd.DataFrame(rows), metrics


def run_candidate_calibration(output: Path) -> None:
    selections_path = output / "calibration_selections.csv"
    snapshot = json.loads((output / "calibration_selection_snapshot.json").read_text(encoding="utf-8"))
    if sha256_file(selections_path) != snapshot["selection_sha256"]:
        raise RuntimeError("Parameter selections changed before candidate calibration")
    graph_selections = pd.read_csv(selections_path)
    graph_selections = graph_selections[
        graph_selections["selection_method"].eq("graph_primary") & graph_selections["status"].eq("selected")
    ]
    lambdas = np.logspace(-10, 3, 80)
    rows: list[dict[str, Any]] = []
    for selection in graph_selections.itertuples(index=False):
        dataset_dir = output / "datasets" / f"seed_{int(selection.seed)}" / (
            f"n{int(selection.network_size)}_sensors{int(selection.sensor_count)}"
        )
        network_path = output / "networks" / f"seed_{int(selection.seed)}" / f"n{int(selection.network_size)}" / "network.json"
        graph_distances, _ = distance_context(network_path)
        matrix, truth, measurement = load_partition(dataset_dir, "calibration", selection.measurement_mode)
        prediction = prediction_path(matrix, measurement, selection.model, lambdas)[int(selection.parameter_order)]
        table, _ = candidate_grid(matrix, truth, prediction, graph_distances)
        for target in (0.80, 0.90):
            selected, status = select_candidate_rule(table, target)
            base = {
                "dataset_id": selection.dataset_id,
                "seed": int(selection.seed),
                "network_size": int(selection.network_size),
                "sensor_count": int(selection.sensor_count),
                "model": selection.model,
                "measurement_mode": selection.measurement_mode,
                "selected_lambda": float(selection.selected_lambda),
                "lambda_parameter_order": int(selection.parameter_order),
                "target_coverage": target,
                "selection_role": "calibration_only",
            }
            if selected is None:
                rows.append({**base, "status": status, "rule_type": "", "rule_parameter": np.nan})
            else:
                rows.append(
                    {
                        **base,
                        "status": status,
                        "rule_type": str(selected["rule_type"]),
                        "rule_parameter": float(selected["rule_parameter"]),
                        "rule_order": int(selected["rule_order"]),
                        **aggregate_candidate_metrics(
                            candidate_grid(matrix, truth, prediction, graph_distances)[1][int(selected["rule_order"])]
                        ),
                    }
                )
    result = pd.DataFrame(rows).sort_values(
        ["seed", "network_size", "sensor_count", "model", "measurement_mode", "target_coverage"]
    )
    path = output / "candidate_calibration_selections.csv"
    result.to_csv(path, index=False)
    candidate_snapshot = {
        "protocol_id": PROTOCOL_ID,
        "status": "candidate_rules_frozen_before_candidate_test_read",
        "selection_sha256": sha256_file(path),
        "rows": len(result),
        "test_files_read_by_candidate_stage": False,
    }
    (output / "candidate_selection_snapshot.json").write_text(
        json.dumps(candidate_snapshot, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    print(json.dumps(candidate_snapshot, sort_keys=True))


def run_candidate_test(output: Path) -> None:
    path = output / "candidate_calibration_selections.csv"
    snapshot = json.loads((output / "candidate_selection_snapshot.json").read_text(encoding="utf-8"))
    if sha256_file(path) != snapshot["selection_sha256"]:
        raise RuntimeError("Candidate selections changed after freezing")
    selections = pd.read_csv(path, keep_default_na=False)
    lambdas = np.logspace(-10, 3, 80)
    test_rows: list[dict[str, Any]] = []
    oracle_rows: list[dict[str, Any]] = []
    group_columns = ["dataset_id", "seed", "network_size", "sensor_count", "model", "measurement_mode"]
    for group_key, group in selections.groupby(group_columns, sort=True):
        dataset_id, seed, size, sensor_count, model, mode = group_key
        dataset_dir = output / "datasets" / f"seed_{int(seed)}" / f"n{int(size)}_sensors{int(sensor_count)}"
        network_path = output / "networks" / f"seed_{int(seed)}" / f"n{int(size)}" / "network.json"
        graph_distances, _ = distance_context(network_path)
        matrix, truth, measurement = load_partition(dataset_dir, "test", mode)
        parameter_order = int(group.iloc[0]["lambda_parameter_order"])
        prediction = prediction_path(matrix, measurement, model, lambdas)[parameter_order]
        table, metric_grid = candidate_grid(matrix, truth, prediction, graph_distances)
        for selection in group.itertuples(index=False):
            base = {
                "dataset_id": dataset_id,
                "seed": int(seed),
                "network_size": int(size),
                "sensor_count": int(sensor_count),
                "model": model,
                "measurement_mode": mode,
                "target_coverage": float(selection.target_coverage),
                "evaluation_role": "untouched_test",
            }
            if selection.status != "target_achieved":
                test_rows.append({**base, "status": "not_evaluated_calibration_infeasible"})
            else:
                metrics = metric_grid[int(float(selection.rule_order))]
                aggregate = aggregate_candidate_metrics(metrics)
                test_rows.append(
                    {
                        **base,
                        "status": "evaluated",
                        "rule_type": selection.rule_type,
                        "rule_parameter": float(selection.rule_parameter),
                        **aggregate,
                        "target_status": (
                            "target_achieved"
                            if float(aggregate["complete_support_coverage"]) >= float(selection.target_coverage)
                            else "target_not_achieved_on_test"
                        ),
                    }
                )
            oracle, oracle_status = select_candidate_rule(table, float(selection.target_coverage))
            if oracle is None:
                oracle_rows.append({**base, "evaluation_role": "oracle_diagnostic", "status": oracle_status})
            else:
                oracle_rows.append(
                    {
                        **base,
                        "evaluation_role": "oracle_diagnostic",
                        "status": oracle_status,
                        "is_deployable": False,
                        "rule_type": str(oracle["rule_type"]),
                        "rule_parameter": float(oracle["rule_parameter"]),
                        **aggregate_candidate_metrics(metric_grid[int(oracle["rule_order"])]),
                    }
                )
    pd.DataFrame(test_rows).to_csv(output / "candidate_results.csv", index=False)
    pd.DataFrame(oracle_rows).to_csv(output / "candidate_oracle_diagnostics.csv", index=False)
    print(json.dumps({"candidate_test_rows": len(test_rows), "candidate_oracle_rows": len(oracle_rows)}, sort_keys=True))


def run_ambiguity(output: Path) -> None:
    datasets = pd.read_csv(output / "dataset_manifest.csv")
    rows: list[dict[str, Any]] = []
    for dataset in datasets.itertuples(index=False):
        dataset_dir = output / str(dataset.dataset_dir)
        matrix = np.load(dataset_dir / "sensitivity_A.npy")
        _, corr = column_metrics(matrix)
        active = np.arange(1, matrix.shape[1], dtype=int)
        active_corr = np.abs(corr[np.ix_(active, active)])
        upper = active_corr[np.triu_indices_from(active_corr, k=1)]
        family_sizes = [int(np.sum(active_corr[index] >= 0.98)) for index in range(len(active))]
        candidates = pd.read_csv(
            output / "networks" / f"seed_{int(dataset.seed)}" / f"n{int(dataset.network_size)}" / "leak_candidates.csv"
        )["node_index"].astype(int)
        candidate_indices = sorted({int(node) for node in candidates if int(node) != 0})
        candidate_positions = [int(np.where(active == node)[0][0]) for node in candidate_indices if node in set(active)]
        rows.append(
            {
                "dataset_id": dataset.dataset_id,
                "seed": int(dataset.seed),
                "network_size": int(dataset.network_size),
                "sensor_count": int(dataset.sensor_count),
                "rank": int(np.linalg.matrix_rank(matrix)),
                "matrix_rows": int(matrix.shape[0]),
                "matrix_columns": int(matrix.shape[1]),
                "condition_number": float(np.linalg.cond(matrix)),
                "median_abs_column_correlation": float(np.median(upper)),
                "p95_abs_column_correlation": float(np.quantile(upper, 0.95)),
                "max_abs_column_correlation": float(np.max(upper)),
                "mean_ambiguity_family_size_098": float(np.mean(family_sizes)),
                "max_ambiguity_family_size_098": int(np.max(family_sizes)),
                "candidate_mean_ambiguity_family_size_098": (
                    float(np.mean([family_sizes[index] for index in candidate_positions]))
                    if candidate_positions
                    else np.nan
                ),
            }
        )
    pd.DataFrame(rows).to_csv(output / "ambiguity_diagnostics.csv", index=False)
    print(json.dumps({"ambiguity_rows": len(rows)}, sort_keys=True))


def seed_cluster_interval(values: pd.Series, key: str, resamples: int = 5000) -> tuple[float, float]:
    clean = values.dropna().to_numpy(dtype=float)
    if len(clean) == 0:
        return np.nan, np.nan
    rng = np.random.default_rng(stable_seed(PROTOCOL_ID, "seed_cluster_bootstrap", key))
    indices = rng.integers(0, len(clean), size=(resamples, len(clean)))
    means = clean[indices].mean(axis=1)
    return float(np.quantile(means, 0.025)), float(np.quantile(means, 0.975))


def pooled_row(evidence: str, group: str, metric: str, seed_values: pd.Series) -> dict[str, Any]:
    low, high = seed_cluster_interval(seed_values, f"{evidence}|{group}|{metric}")
    return {
        "evidence_type": evidence,
        "group": group,
        "metric": metric,
        "seed_count": int(seed_values.notna().sum()),
        "estimate": float(seed_values.mean()),
        "ci_low": low,
        "ci_high": high,
        "between_seed_variance": float(seed_values.var(ddof=1)) if seed_values.notna().sum() > 1 else 0.0,
        "between_seed_std": float(seed_values.std(ddof=1)) if seed_values.notna().sum() > 1 else 0.0,
        "confidence_interval_method": "5000-resample deterministic complete-seed percentile bootstrap",
    }


def run_synthesis(output: Path) -> None:
    test = pd.read_csv(output / "test_results.csv")
    oracle = pd.read_csv(output / "oracle_diagnostics.csv")
    candidate = pd.read_csv(output / "candidate_results.csv")
    ambiguity = pd.read_csv(output / "ambiguity_diagnostics.csv")
    networks = pd.read_csv(output / "network_manifest.csv")
    evaluated = test[test["status"].eq("evaluated")].copy()
    candidate_evaluated = candidate[candidate["status"].eq("evaluated")].copy()

    seed_rows: list[dict[str, Any]] = []
    method_metrics = (
        "mean_graph_distance",
        "within_1_hop_success",
        "within_2_hop_success",
        "top_1_complete_support",
        "top_3_complete_support",
        "top_5_complete_support",
        "mean_candidate_burden",
        "residual_norm",
    )
    for (seed, method), group in evaluated.groupby(["seed", "selection_method"], sort=True):
        row = {
            "evidence_type": "parameter_policy",
            "seed": int(seed),
            "group": str(method),
            "evaluated_rows": len(group),
        }
        row.update({metric: float(group[metric].mean()) for metric in method_metrics})
        seed_rows.append(row)
    for (seed, model), group in evaluated[evaluated["selection_method"].eq("graph_primary")].groupby(
        ["seed", "model"], sort=True
    ):
        seed_rows.append(
            {
                "evidence_type": "solver_ranking",
                "seed": int(seed),
                "group": str(model),
                "evaluated_rows": len(group),
                **{metric: float(group[metric].mean()) for metric in method_metrics},
            }
        )
    for (seed, target), group in candidate_evaluated.groupby(["seed", "target_coverage"], sort=True):
        seed_rows.append(
            {
                "evidence_type": "candidate_policy",
                "seed": int(seed),
                "group": f"target_{float(target):.1f}",
                "evaluated_rows": len(group),
                "complete_support_coverage": float(group["complete_support_coverage"].mean()),
                "any_hit_coverage": float(group["any_hit_coverage"].mean()),
                "mean_candidate_count": float(group["mean_candidate_count"].mean()),
                "p90_candidate_count": float(group["p90_candidate_count"].mean()),
                "target_transfer_rate": float(group["target_status"].eq("target_achieved").mean()),
            }
        )
    for seed, group in ambiguity.groupby("seed", sort=True):
        seed_rows.append(
            {
                "evidence_type": "ambiguity",
                "seed": int(seed),
                "group": "all_generated_configurations",
                "evaluated_rows": len(group),
                "median_abs_column_correlation": float(group["median_abs_column_correlation"].mean()),
                "mean_ambiguity_family_size_098": float(group["mean_ambiguity_family_size_098"].mean()),
                "rank_fraction": float((group["rank"] / group["matrix_columns"]).mean()),
            }
        )
    seed_level = pd.DataFrame(seed_rows)
    seed_level.to_csv(output / "seed_level_summary.csv", index=False)

    parameter_keys = ["dataset_id", "seed", "network_size", "sensor_count", "model", "measurement_mode"]
    graph = evaluated[evaluated["selection_method"].eq("graph_primary")]
    residual = evaluated[evaluated["selection_method"].eq("residual_minimum")]
    contrast = residual.merge(graph, on=parameter_keys, suffixes=("_residual", "_graph"))
    contrast["residual_minus_graph_mean_distance"] = (
        contrast["mean_graph_distance_residual"] - contrast["mean_graph_distance_graph"]
    )
    graph_oracle = graph.merge(oracle, on=parameter_keys, suffixes=("_test", "_oracle"))
    graph_oracle["test_to_oracle_gap"] = (
        graph_oracle["mean_graph_distance_test"] - graph_oracle["mean_graph_distance_oracle"]
    )
    contrast_rows = []
    for seed in sorted(set(seed_level["seed"])):
        seed_contrast = contrast[contrast["seed"].eq(seed)]
        seed_oracle = graph_oracle[graph_oracle["seed"].eq(seed)]
        seed_eval = evaluated[evaluated["seed"].eq(seed)]
        contrast_rows.append(
            {
                "seed": int(seed),
                "residual_minus_graph_mean_distance": float(
                    seed_contrast["residual_minus_graph_mean_distance"].mean()
                ),
                "test_to_oracle_gap": float(seed_oracle["test_to_oracle_gap"].mean()),
                "residual_localisation_spearman": float(
                    seed_eval[["residual_norm", "mean_graph_distance"]].corr(method="spearman").iloc[0, 1]
                ),
                "generated_networks": int(
                    networks[
                        networks["seed"].eq(seed) & networks["hydraulic_projection_status"].eq("generated")
                    ].shape[0]
                ),
                "expected_networks": len(CONFIGURATIONS),
            }
        )
    contrasts = pd.DataFrame(contrast_rows)
    contrasts.to_csv(output / "cross_seed_contrasts.csv", index=False)

    pooled_rows: list[dict[str, Any]] = []
    for evidence in ("parameter_policy", "solver_ranking"):
        part = seed_level[seed_level["evidence_type"].eq(evidence)]
        for group_name, group in part.groupby("group", sort=True):
            for metric in method_metrics:
                if metric in group and group[metric].notna().any():
                    pooled_rows.append(pooled_row(evidence, str(group_name), metric, group.set_index("seed")[metric]))
    part = seed_level[seed_level["evidence_type"].eq("candidate_policy")]
    for group_name, group in part.groupby("group", sort=True):
        for metric in (
            "complete_support_coverage",
            "any_hit_coverage",
            "mean_candidate_count",
            "p90_candidate_count",
            "target_transfer_rate",
        ):
            pooled_rows.append(pooled_row("candidate_policy", str(group_name), metric, group.set_index("seed")[metric]))
    for metric in (
        "residual_minus_graph_mean_distance",
        "test_to_oracle_gap",
        "residual_localisation_spearman",
    ):
        pooled_rows.append(pooled_row("cross_seed_contrast", "all", metric, contrasts.set_index("seed")[metric]))
    pooled = pd.DataFrame(pooled_rows)
    pooled.to_csv(output / "pooled_summary.csv", index=False)

    direction_count = int((contrasts["residual_minus_graph_mean_distance"] > 0).sum())
    contrast_summary = pooled[
        pooled["evidence_type"].eq("cross_seed_contrast")
        & pooled["metric"].eq("residual_minus_graph_mean_distance")
    ].iloc[0]
    if direction_count >= 4 and float(contrast_summary["ci_low"]) > 0:
        transfer = "strong_consistent_transfer"
    elif direction_count >= 3:
        transfer = "directionally_consistent_uncertain"
    else:
        transfer = "not_consistent"
    summary = {
        "protocol_id": PROTOCOL_ID,
        "completion_status": "phase3_analysis_complete_pending_reproduction_and_review",
        "expected_networks": 25,
        "generated_networks": int(networks["hydraulic_projection_status"].eq("generated").sum()),
        "failed_networks": int(networks["hydraulic_projection_status"].ne("generated").sum()),
        "expected_datasets": 80,
        "generated_datasets": int(pd.read_csv(output / "dataset_manifest.csv").shape[0]),
        "parameter_test_rows": len(test),
        "parameter_test_rows_evaluated": len(evaluated),
        "candidate_test_rows": len(candidate),
        "candidate_test_rows_evaluated": len(candidate_evaluated),
        "residual_vs_graph_transfer_classification": transfer,
        "graph_favouring_seed_count": direction_count,
        "test_to_oracle_gap_positive_all_seeds": bool((contrasts["test_to_oracle_gap"] >= -1e-12).all()),
        "claim_boundary": (
            "Partial cross-seed evidence conditional on successful n45-n75 hydraulic generation; no n100/n150 "
            "cross-seed inverse generalisation claim and no field or operational validity."
        ),
    }
    (output / "phase3_summary.json").write_text(json.dumps(summary, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps(summary, sort_keys=True))


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--stage",
        choices=(
            "generate",
            "audit-failures",
            "calibrate",
            "test",
            "candidate-calibrate",
            "candidate-test",
            "ambiguity",
            "synthesize",
        ),
        default="generate",
    )
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT)
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    verify_frozen_sources()
    output = args.output_dir if args.output_dir.is_absolute() else ROOT / args.output_dir
    if args.stage == "generate":
        run_generation(output)
    elif args.stage == "audit-failures":
        audit_generation_failures(output)
    elif args.stage == "calibrate":
        run_calibration(output)
    elif args.stage == "test":
        run_test_evaluation(output)
    elif args.stage == "candidate-calibrate":
        run_candidate_calibration(output)
    elif args.stage == "candidate-test":
        run_candidate_test(output)
    elif args.stage == "ambiguity":
        run_ambiguity(output)
    else:
        run_synthesis(output)


if __name__ == "__main__":
    main()
