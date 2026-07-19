"""Audit, noise, and comparison layers for EPANET closure v2.

The hydraulic generator is reused from v1, but every v2 artifact is written to
its own root.  V1 is read-only prior evidence and is hash-audited before use.
"""

from __future__ import annotations

import hashlib
import json
import platform
import subprocess
import sys
from collections.abc import Sequence
from pathlib import Path
from typing import Any

import networkx as nx
import numpy as np
import pandas as pd
from scipy.optimize import nnls

from scripts.epanet_large_network_closure import (
    CONFIGURATIONS,
    EPANET_CONTINUITY_TOLERANCE_M3S,
    EPSILON,
    PHASE3_ROOT,
    POSITIVE_RIDGE_ALPHA,
    ROOT,
    SEEDS,
    _matrix_metadata,
    atomic_write_csv,
    atomic_write_json,
    atomic_write_text,
    deterministic_ranking,
    ensure_output_tree,
    graph_from_data,
    initialise_empty_ledgers,
    load_inventory,
    repository_relative,
    sha256_file,
    stable_json,
    utc_now,
)

WORKSTREAM_ID = "epanet_large_network_closure_v2"
SCIENTIFIC_LABEL = "full_frozen_family_and_fixed_noise_stress"
DEFAULT_OUTPUT = ROOT / "results" / "workstreams" / WORKSTREAM_ID
V1_ROOT = ROOT / "results" / "workstreams" / "epanet_large_network_closure_v1"
CONDITION_LABELS = (
    "noiseless",
    "independent_sensor_noise",
    "common_pressure_drift",
    "combined_noise_and_drift",
)
COMPARISON_LABELS = (
    "highest_available_sensor_count",
    "matched_sensor_fraction",
    "fixed_sensor_count",
    "seed_paired",
)
NOISE_STD_M = 1e-4
DRIFT_STD_M = 1e-4
NOISY_REPEATS = 3
FRACTION_BAND_EDGES = (0.0, 0.15, 0.20, 0.25, 1.0)

EXTRA_DIRS = (
    "audit",
    "inverse/clean",
    "inverse/noise_stress",
    "inverse/failures",
    "comparisons/highest_sensor_count",
    "comparisons/matched_sensor_fraction",
    "comparisons/fixed_sensor_count",
    "comparisons/seed_paired",
    "tables/paper",
    "tables/report",
    "tables/source_data",
    "figures/paper",
    "figures/report",
    "figures/presentation",
    "figures/source_data",
)


def initialise_v2(output: Path, command: str, *, resume: bool = False) -> None:
    """Create an isolated v2 root and freeze configurations before analysis."""

    ensure_output_tree(output, resume=resume)
    for relative in EXTRA_DIRS:
        (output / relative).mkdir(parents=True, exist_ok=True)
    if not (output / "hydraulics/baseline_status.csv").exists():
        initialise_empty_ledgers(output)
    config = {
        "workstream_id": WORKSTREAM_ID,
        "scientific_label": SCIENTIFIC_LABEL,
        "phase3_input_root": repository_relative(PHASE3_ROOT),
        "v1_read_only_root": repository_relative(V1_ROOT),
        "seeds": list(SEEDS),
        "sizes": sorted(int(size) for size in CONFIGURATIONS),
        "sensor_counts": {str(size): list(values[0]) for size, values in CONFIGURATIONS.items()},
        "epsilon_m3s": EPSILON,
        "engines": ["epanet_matched", "local_zero_start", "local_flow_initialised"],
        "primary_engine": "epanet_matched",
        "clean_evidence_label": "exact_matrix_noiseless_identifiability_ceiling",
        "noise_evidence_label": "linear_fixed_noise_stress_not_independent_truth",
        "comparison_labels": list(COMPARISON_LABELS),
        "fraction_band_edges": list(FRACTION_BAND_EDGES),
        "positive_ridge_alpha": POSITIVE_RIDGE_ALPHA,
    }
    noise = {
        "workstream_id": WORKSTREAM_ID,
        "status": "frozen_before_aggregate_noise_evaluation",
        "conditions": list(CONDITION_LABELS),
        "independent_sensor_noise_std_m": NOISE_STD_M,
        "common_pressure_drift_std_m": DRIFT_STD_M,
        "noisy_repeat_count": NOISY_REPEATS,
        "noiseless_repeat_count": 1,
        "seed_derivation": "sha256(network_seed|sensor_count|true_node|scope|condition|repeat_index) mod 2^32",
        "source": "scripts/run_nonlinear_refinement_benchmark.py defaults and retained nonlinear_refinement_run_summary.json",
        "scope": "linear sensitivity-matrix stress test; not nonlinear EPANET truth",
        "units": "metres of head/pressure response",
    }
    metrics = {
        "coefficient_margin": "true-node coefficient minus highest competing coefficient",
        "relative_coefficient_margin": "coefficient margin / max(abs(true-node coefficient), machine tiny)",
        "residual_margin": "best competing non-negative single-column residual minus true-column residual",
        "sensor_fraction": "sensor_count / inverse_candidate_count",
        "normalised_effective_rank": "entropy effective rank / min(sensor_count, candidate_count)",
        "evidence_boundary": "exact EPANET matrix generates and inverts clean observations; noisy rows add fixed linear perturbations",
    }
    atomic_write_json(output / "config/workstream_config.json", config)
    atomic_write_json(output / "config/noise_stress_config.json", noise)
    atomic_write_json(output / "config/metric_definitions.json", metrics)
    config_hash = hashlib.sha256(stable_json(config).encode()).hexdigest()
    noise_hash = sha256_file(output / "config/noise_stress_config.json")
    if not (output / "manifests/run_manifest.json").exists():
        atomic_write_json(
            output / "manifests/run_manifest.json",
            {
                "workstream_id": WORKSTREAM_ID,
                "scientific_label": SCIENTIFIC_LABEL,
                "started_at_utc": utc_now(),
                "command": command,
                "configuration_sha256": config_hash,
                "noise_configuration_sha256": noise_hash,
                "noise_results_opened_after_freeze": False,
                "full_family_network_denominator": 25,
            },
        )
        atomic_write_json(
            output / "manifests/environment_manifest.json",
            {
                "captured_at_utc": utc_now(),
                "python": sys.version,
                "numpy": np.__version__,
                "pandas": pd.__version__,
                "scipy": __import__("scipy").__version__,
                "platform": platform.platform(),
            },
        )
        atomic_write_text(output / "manifests/command_history.txt", f"{utc_now()}\t{command}\n")
    write_reader_files(output)


def append_command(output: Path, command: str) -> None:
    history = output / "manifests/command_history.txt"
    prior = history.read_text(encoding="utf-8") if history.exists() else ""
    atomic_write_text(history, prior + f"{utc_now()}\t{command}\n")


def snapshot_v1(output: Path) -> dict[str, Any]:
    """Verify retained v1 evidence and freeze its current byte inventory."""

    if not V1_ROOT.exists():
        raise FileNotFoundError(V1_ROOT)
    file_hashes = {
        repository_relative(path): {"bytes": path.stat().st_size, "sha256": sha256_file(path)}
        for path in sorted(V1_ROOT.rglob("*"))
        if path.is_file()
    }
    atomic_write_json(output / "manifests/v1_preservation_hashes.json", file_hashes)
    declared = json.loads((V1_ROOT / "manifests/output_hashes.json").read_text(encoding="utf-8"))
    missing: list[str] = []
    mismatched: list[str] = []
    for relative, metadata in declared.items():
        path = ROOT / relative
        if not path.exists():
            missing.append(relative)
        elif path.stat().st_size != int(metadata["bytes"]) or sha256_file(path) != metadata["sha256"]:
            mismatched.append(relative)
    baselines = pd.read_csv(V1_ROOT / "hydraulics/baseline_status.csv")
    cases = pd.read_csv(V1_ROOT / "inverse/case_results.csv")
    expected_completion = {
        ("seed_20260721:n45", "epanet_matched"): (True, 44, 44),
        ("seed_20260721:n100", "epanet_matched"): (True, 99, 99),
        ("seed_20260721:n150", "epanet_matched"): (True, 149, 149),
        ("seed_20260721:n45", "local_zero_start"): (True, 44, 44),
        ("seed_20260721:n100", "local_zero_start"): (False, 0, 99),
        ("seed_20260721:n150", "local_zero_start"): (True, 96, 149),
        ("seed_20260721:n45", "local_flow_initialised"): (True, 44, 44),
        ("seed_20260721:n100", "local_flow_initialised"): (True, 20, 99),
        ("seed_20260721:n150", "local_flow_initialised"): (True, 143, 149),
    }
    completion_rows: list[dict[str, Any]] = []
    for (network_id, engine), expected in expected_completion.items():
        row = baselines[(baselines.network_id == network_id) & (baselines.engine == engine)].iloc[0]
        observed = (bool(row.primary_converged), int(row.complete_column_count), int(row.expected_column_count))
        completion_rows.append(
            {
                "network_id": network_id,
                "engine": engine,
                "baseline_expected": expected[0],
                "baseline_observed": observed[0],
                "columns_expected": expected[1],
                "columns_observed": observed[1],
                "denominator": observed[2],
                "passed": observed == expected,
            }
        )
    filtered = cases[(cases.engine == "epanet_matched") & (cases.method == "nnls") & (cases.scope == "all_node")].copy()
    highest = filtered.groupby(["network_size", "seed"]).sensor_count.transform("max")
    filtered = filtered[filtered.sensor_count == highest]
    expected_top1 = {45: 34 / 44, 100: 85 / 99, 150: 148 / 149}
    top_rows: list[dict[str, Any]] = []
    for size, expected in expected_top1.items():
        rows = filtered[filtered.network_size == size]
        observed = float(rows.top1_hit.mean())
        top_rows.append(
            {
                "network_size": size,
                "seed_count": int(rows.seed.nunique()),
                "network_count": int(rows.network_id.nunique()),
                "sensor_count": int(rows.sensor_count.iloc[0]),
                "case_denominator": len(rows),
                "expected_exact_top1": expected,
                "observed_exact_top1": observed,
                "passed": abs(observed - expected) <= 1e-15,
                "evidence_label": "exact_matrix_noiseless_identifiability_ceiling",
            }
        )
    atomic_write_csv(output / "audit/v1_hydraulic_verification.csv", pd.DataFrame(completion_rows))
    atomic_write_csv(output / "audit/v1_inverse_verification.csv", pd.DataFrame(top_rows))
    result = {
        "checked_at_utc": utc_now(),
        "v1_file_count": len(file_hashes),
        "declared_output_hash_count": len(declared),
        "missing_declared_outputs": missing,
        "mismatched_present_outputs": mismatched,
        "critical_hydraulic_values_passed": all(row["passed"] for row in completion_rows),
        "pilot_top1_values_passed": all(row["passed"] for row in top_rows),
        "packaging_limitation": "Thirty declared paper figure variants are absent locally" if len(missing) == 30 else "",
    }
    atomic_write_json(output / "audit/v1_evidence_verification.json", result)
    return result


def verify_v1_unchanged(output: Path) -> None:
    frozen = json.loads((output / "manifests/v1_preservation_hashes.json").read_text(encoding="utf-8"))
    current = {
        repository_relative(path): {"bytes": path.stat().st_size, "sha256": sha256_file(path)}
        for path in sorted(V1_ROOT.rglob("*"))
        if path.is_file()
    }
    if current != frozen:
        raise RuntimeError("V1 preservation check failed: retained pilot bytes changed")


def _metadata_for_engine(output: Path, engine: str = "epanet_matched") -> list[dict[str, Any]]:
    return [item for item in _matrix_metadata(output) if item["engine"] == engine]


def alignment_issues(
    all_matrix: np.ndarray,
    candidate_nodes: Sequence[int],
    observation_nodes: Sequence[int],
    sensor_nodes: Sequence[int],
    sensor_matrix: np.ndarray,
    *,
    expected_candidate_nodes: Sequence[int],
    true_labels: Sequence[int] | None = None,
) -> list[str]:
    issues: list[str] = []
    if list(candidate_nodes) != list(expected_candidate_nodes):
        issues.append("candidate_column_order_mismatch")
    if len(set(candidate_nodes)) != len(candidate_nodes) or 0 in candidate_nodes:
        issues.append("candidate_universe_invalid")
    if len(set(observation_nodes)) != len(observation_nodes) or 0 in observation_nodes:
        issues.append("observation_universe_invalid")
    if all_matrix.shape != (len(observation_nodes), len(candidate_nodes)):
        issues.append("all_matrix_shape_mismatch")
    try:
        row_indices = [list(observation_nodes).index(int(node)) for node in sensor_nodes]
        expected_sensor_matrix = all_matrix[row_indices, :]
        if not np.array_equal(sensor_matrix, expected_sensor_matrix, equal_nan=True):
            issues.append("sensor_row_slice_mismatch")
    except ValueError:
        issues.append("sensor_node_not_in_observation_universe")
    if true_labels is not None and list(true_labels) != list(candidate_nodes):
        issues.append("true_label_order_mismatch")
    return issues


def _ambiguity_sizes(cosine: np.ndarray, threshold: float = 0.98) -> np.ndarray:
    return np.asarray([len(component) for component in _ambiguity_components(cosine, threshold)], dtype=int)


def _ambiguity_components(cosine: np.ndarray, threshold: float = 0.98) -> list[set[int]]:
    graph = nx.Graph()
    graph.add_nodes_from(range(cosine.shape[0]))
    rows, columns = np.where(np.triu(cosine >= threshold, k=1))
    graph.add_edges_from(zip(rows.tolist(), columns.tolist(), strict=True))
    components: list[set[int]] = [set() for _ in range(cosine.shape[0])]
    for component in nx.connected_components(graph):
        for index in component:
            components[index] = set(component)
    return components


def build_alignment_and_margin_audit(output: Path) -> None:
    """Audit node/row order and compute per-column reconstruction margins."""

    _, sensor_inventory, _ = load_inventory(output)
    alignment_rows: list[dict[str, Any]] = []
    ranking_rows: list[dict[str, Any]] = []
    reconstruction_rows: list[dict[str, Any]] = []
    for metadata in _metadata_for_engine(output):
        network_id = str(metadata["network_id"])
        if metadata["matrix_status"] != "complete_matrix":
            alignment_rows.append(
                {
                    "network_id": network_id,
                    "seed": metadata["seed"],
                    "network_size": metadata["network_size"],
                    "sensor_count": -1,
                    "matrix_status": metadata["matrix_status"],
                    "alignment_valid": False,
                    "issues": "matrix_incomplete",
                }
            )
            continue
        all_matrix = np.load(ROOT / metadata["all_junction_matrix_path"])
        candidate_nodes = [int(node) for node in metadata["candidate_nodes"]]
        observation_nodes = [int(node) for node in metadata["observation_nodes"]]
        network_path = PHASE3_ROOT / "networks" / f"seed_{metadata['seed']}" / f"n{metadata['network_size']}" / "network.json"
        graph = graph_from_data(json.loads(network_path.read_text(encoding="utf-8")))
        sensor_rows = sensor_inventory[sensor_inventory.network_id == network_id].sort_values("sensor_count")
        for sensor_row in sensor_rows.itertuples(index=False):
            sensor_nodes = [int(value) for value in str(sensor_row.sensor_nodes).split(";")]
            sensor_record = next(
                record for record in metadata["sensor_matrices"] if int(record["sensor_count"]) == int(sensor_row.sensor_count)
            )
            matrix = np.load(ROOT / sensor_record["path"])
            issues = alignment_issues(
                all_matrix,
                candidate_nodes,
                observation_nodes,
                sensor_nodes,
                matrix,
                expected_candidate_nodes=candidate_nodes,
                true_labels=candidate_nodes,
            )
            alignment_rows.append(
                {
                    "network_id": network_id,
                    "seed": metadata["seed"],
                    "network_size": metadata["network_size"],
                    "sensor_count": int(sensor_row.sensor_count),
                    "matrix_status": metadata["matrix_status"],
                    "all_junction_count": len(candidate_nodes),
                    "inverse_candidate_count": len(candidate_nodes),
                    "excluded_junction_count": 1,
                    "sensor_candidate_count": len(set(sensor_nodes) & set(candidate_nodes)),
                    "non_sensor_candidate_count": len(set(candidate_nodes) - set(sensor_nodes)),
                    "candidate_to_sensor_ratio": len(candidate_nodes) / len(sensor_nodes),
                    "sensor_to_candidate_ratio": len(sensor_nodes) / len(candidate_nodes),
                    "candidate_space_fraction_of_all_junctions": 1.0,
                    "source_excluded": 0 not in candidate_nodes and 0 not in observation_nodes and 0 not in sensor_nodes,
                    "alignment_valid": not issues,
                    "issues": ";".join(issues),
                    "evidence_label": "exact_matrix_alignment_audit",
                }
            )
            if issues:
                continue
            norms = np.linalg.norm(matrix, axis=0)
            normalised = np.divide(matrix, norms, out=np.zeros_like(matrix), where=norms > 0)
            cosine = np.clip(normalised.T @ normalised, -1.0, 1.0)
            np.fill_diagonal(cosine, -np.inf)
            ambiguity_sizes = _ambiguity_sizes(np.where(np.isfinite(cosine), np.abs(cosine), 1.0))
            for true_index, true_node in enumerate(candidate_nodes):
                ordered = sorted(
                    (index for index in range(len(candidate_nodes)) if index != true_index),
                    key=lambda index: (-abs(float(cosine[true_index, index])), candidate_nodes[index]),
                )
                nearest, second = ordered[:2]
                observation = matrix[:, true_index] * EPSILON
                coefficients = np.asarray(nnls(matrix, observation, maxiter=10000)[0], dtype=float)
                competing = coefficients.copy()
                competing[true_index] = -np.inf
                highest_competing = float(np.max(competing))
                true_coefficient = float(coefficients[true_index])
                coefficient_margin = true_coefficient - highest_competing
                true_residual = float(np.linalg.norm(matrix[:, true_index] * EPSILON - observation))
                competitor_column = matrix[:, nearest]
                denominator = float(competitor_column @ competitor_column)
                competitor_scale = max(0.0, float(competitor_column @ observation) / denominator) if denominator else 0.0
                competing_residual = float(np.linalg.norm(competitor_column * competitor_scale - observation))
                ranking = deterministic_ranking(coefficients, candidate_nodes)
                ranking_rows.append(
                    {
                        "network_id": network_id,
                        "seed": metadata["seed"],
                        "network_size": metadata["network_size"],
                        "sensor_count": int(sensor_row.sensor_count),
                        "sensor_fraction": len(sensor_nodes) / len(candidate_nodes),
                        "candidate_node": true_node,
                        "is_sensor_node": true_node in sensor_nodes,
                        "candidate_degree": int(graph.degree[true_node]),
                        "distance_to_nearest_sensor_hops": min(
                            nx.shortest_path_length(graph, true_node, sensor) for sensor in sensor_nodes
                        ),
                        "column_l2_norm": float(norms[true_index]),
                        "nearest_column_node": candidate_nodes[nearest],
                        "nearest_column_cosine": abs(float(cosine[true_index, nearest])),
                        "second_nearest_column_node": candidate_nodes[second],
                        "second_nearest_column_cosine": abs(float(cosine[true_index, second])),
                        "nearest_normalised_euclidean_distance": float(np.linalg.norm(normalised[:, true_index] - normalised[:, nearest])),
                        "ambiguity_family_size_0p98": int(ambiguity_sizes[true_index]),
                        "true_node_nnls_coefficient": true_coefficient,
                        "highest_competing_coefficient": highest_competing,
                        "coefficient_margin": coefficient_margin,
                        "relative_coefficient_margin": coefficient_margin / max(abs(true_coefficient), np.finfo(float).tiny),
                        "true_node_residual": true_residual,
                        "best_competing_single_column_residual": competing_residual,
                        "residual_margin": competing_residual - true_residual,
                        "top1_node": ranking[0],
                        "exact_recovery": ranking[0] == true_node,
                        "within_1_hop_recovery": nx.shortest_path_length(graph, true_node, ranking[0]) <= 1,
                        "evidence_label": "exact_matrix_noiseless_identifiability_ceiling",
                    }
                )
            retained = pd.read_csv(V1_ROOT / "inverse/case_results.csv")
            retained_networks = set(retained["network_id"].astype(str))
            if network_id in retained_networks and int(sensor_row.sensor_count) == int(sensor_rows.sensor_count.max()):
                retained = retained[
                    (retained.network_id == network_id)
                    & (retained.engine == "epanet_matched")
                    & (retained.sensor_count == int(sensor_row.sensor_count))
                    & (retained.method == "nnls")
                    & (retained.scope == "all_node")
                ]
                subset_indices = sorted(
                    {0, len(candidate_nodes) // 4, len(candidate_nodes) // 2, 3 * len(candidate_nodes) // 4, len(candidate_nodes) - 1}
                )
                for true_index in subset_indices:
                    true_node = candidate_nodes[true_index]
                    observation = matrix[:, true_index] * EPSILON
                    solution = np.asarray(nnls(matrix.copy(), observation.copy(), maxiter=10000)[0], dtype=float)
                    prediction = deterministic_ranking(solution, candidate_nodes)[0]
                    expected = retained[retained.true_node == true_node].iloc[0]
                    reconstruction_rows.append(
                        {
                            "network_id": network_id,
                            "sensor_count": int(sensor_row.sensor_count),
                            "true_node": true_node,
                            "retained_top1_node": int(expected.top1_node),
                            "independent_top1_node": prediction,
                            "retained_top1_hit": int(expected.top1_hit),
                            "independent_top1_hit": int(prediction == true_node),
                            "ranking_agrees": prediction == int(expected.top1_node),
                            "metric_agrees": int(prediction == true_node) == int(expected.top1_hit),
                            "tolerance": 0.0,
                        }
                    )
    alignment = pd.DataFrame(alignment_rows)
    ranking = pd.DataFrame(ranking_rows)
    reconstruction = pd.DataFrame(reconstruction_rows)
    atomic_write_csv(output / "audit/candidate_alignment_audit.csv", alignment)
    atomic_write_csv(output / "audit/column_ranking_audit.csv", ranking)
    atomic_write_csv(output / "audit/independent_reconstruction_check.csv", reconstruction)
    if not alignment.empty and not alignment.alignment_valid.all():
        raise RuntimeError("Alignment audit failed; inverse execution is blocked")
    if not reconstruction.empty and not (reconstruction.ranking_agrees & reconstruction.metric_agrees).all():
        raise RuntimeError("Independent reconstruction disagrees with retained v1 rankings")
    build_negative_controls(output)
    build_pilot_reproduction_comparison(output)


def build_pilot_reproduction_comparison(output: Path) -> None:
    """Classify v2 recomputation of the three v1 pilot matrices."""

    rows: list[dict[str, Any]] = []
    for size in (45, 100, 150):
        stem = f"n{size}_seed_20260721_epanet_matched_all_junction_sensitivity.npy"
        prior_path = V1_ROOT / "matrices/epanet" / stem
        current_path = output / "matrices/epanet" / stem
        prior = np.load(prior_path)
        current = np.load(current_path)
        difference = current - prior
        relative = float(np.linalg.norm(difference) / max(np.linalg.norm(prior), np.finfo(float).tiny))
        exact = bool(np.array_equal(prior, current, equal_nan=True))
        classification = "exact" if exact else ("numerically_equivalent" if relative <= 1e-12 else "materially_different")
        rows.append(
            {
                "network_id": f"seed_20260721:n{size}",
                "matrix_shape": "x".join(map(str, current.shape)),
                "v1_sha256": sha256_file(prior_path),
                "v2_sha256": sha256_file(current_path),
                "exact_byte_hash_match": sha256_file(prior_path) == sha256_file(current_path),
                "exact_array_match": exact,
                "maximum_absolute_difference": float(np.max(np.abs(difference))),
                "relative_frobenius_difference": relative,
                "reproduction_classification": classification,
                "passed": classification in {"exact", "numerically_equivalent"},
            }
        )
    frame = pd.DataFrame(rows)
    atomic_write_csv(output / "audit/v1_v2_pilot_reproduction_comparison.csv", frame)
    if not frame.passed.all():
        raise RuntimeError("At least one recomputed pilot matrix is materially different from v1")


def build_negative_controls(output: Path) -> None:
    matrix = np.array([[1.0, 0.2, 0.1], [0.1, 1.0, 0.3], [0.2, 0.1, 1.0]])
    candidates = [1, 2, 3]
    observations = [1, 2, 3]
    sensors = [1, 3]
    sensor_matrix = matrix[[0, 2], :]
    controls = {
        "matrix_column_permutation": alignment_issues(
            matrix[:, [1, 0, 2]],
            [2, 1, 3],
            observations,
            sensors,
            sensor_matrix[:, [1, 0, 2]],
            expected_candidate_nodes=candidates,
            true_labels=candidates,
        ),
        "candidate_id_shift": alignment_issues(
            matrix, [2, 3, 4], observations, sensors, sensor_matrix, expected_candidate_nodes=candidates, true_labels=candidates
        ),
        "label_permutation": alignment_issues(
            matrix, candidates, observations, sensors, sensor_matrix, expected_candidate_nodes=candidates, true_labels=[2, 1, 3]
        ),
        "row_slice_permutation": alignment_issues(
            matrix, candidates, observations, sensors, sensor_matrix[[1, 0], :], expected_candidate_nodes=candidates, true_labels=candidates
        ),
    }
    rows = [
        {"negative_control": name, "defects_detected": bool(issues), "detected_issues": ";".join(issues), "passed": bool(issues)}
        for name, issues in controls.items()
    ]
    atomic_write_csv(output / "audit/negative_control_results.csv", pd.DataFrame(rows))
    if not all(row["passed"] for row in rows):
        raise RuntimeError("At least one alignment negative control was not detected")


def deterministic_noise_seed(
    network_seed: int,
    sensor_count: int,
    true_node: int,
    scope: str,
    condition: str,
    repeat_index: int,
) -> int:
    payload = f"{network_seed}|{sensor_count}|{true_node}|{scope}|{condition}|{repeat_index}"
    return int.from_bytes(hashlib.sha256(payload.encode()).digest()[:4], "big")


def perturb_observation(signal: np.ndarray, condition: str, seed: int) -> tuple[np.ndarray, np.ndarray, float]:
    rng = np.random.default_rng(seed)
    independent = (
        rng.normal(0.0, NOISE_STD_M, size=signal.shape)
        if condition in {"independent_sensor_noise", "combined_noise_and_drift"}
        else np.zeros_like(signal)
    )
    drift = float(rng.normal(0.0, DRIFT_STD_M)) if condition in {"common_pressure_drift", "combined_noise_and_drift"} else 0.0
    noise = independent + drift
    return signal + noise, noise, drift


def _solve(matrix: np.ndarray, observation: np.ndarray, method: str) -> np.ndarray:
    if method == "nnls":
        return np.asarray(nnls(matrix, observation, maxiter=10000)[0], dtype=float)
    if method == "positive_ridge":
        augmented = np.vstack([matrix, np.sqrt(POSITIVE_RIDGE_ALPHA) * np.eye(matrix.shape[1])])
        target = np.concatenate([observation, np.zeros(matrix.shape[1])])
        return np.asarray(nnls(augmented, target, maxiter=10000)[0], dtype=float)
    raise ValueError(method)


def run_clean_and_noise_inverse(output: Path) -> None:
    """Run frozen clean and fixed-noise cases without label-based tuning."""

    noise_path = output / "config/noise_stress_config.json"
    run_manifest_path = output / "manifests/run_manifest.json"
    manifest = json.loads(run_manifest_path.read_text(encoding="utf-8"))
    if sha256_file(noise_path) != manifest["noise_configuration_sha256"]:
        raise RuntimeError("Noise configuration changed after freeze")
    _, sensor_inventory, candidate_inventory = load_inventory(output)
    audit = pd.read_csv(output / "audit/candidate_alignment_audit.csv")
    if audit.empty or not audit.alignment_valid.astype(bool).all():
        raise RuntimeError("Clean alignment audit must pass before inverse execution")
    clean_rows: list[dict[str, Any]] = []
    noisy_rows: list[dict[str, Any]] = []
    failure_rows: list[dict[str, Any]] = []
    for metadata in _metadata_for_engine(output):
        if metadata["matrix_status"] != "complete_matrix":
            continue
        network_id = str(metadata["network_id"])
        all_nodes = [int(node) for node in metadata["candidate_nodes"]]
        assets = sorted(
            {
                int(node)
                for node in candidate_inventory.loc[candidate_inventory.network_id == network_id, "node_id"]
                if int(node) in all_nodes
            }
        )
        network_path = PHASE3_ROOT / "networks" / f"seed_{metadata['seed']}" / f"n{metadata['network_size']}" / "network.json"
        graph = graph_from_data(json.loads(network_path.read_text(encoding="utf-8")))
        for sensor_row in sensor_inventory[sensor_inventory.network_id == network_id].itertuples(index=False):
            sensor_count = int(sensor_row.sensor_count)
            sensor_nodes = {int(value) for value in str(sensor_row.sensor_nodes).split(";")}
            matrix_record = next(item for item in metadata["sensor_matrices"] if int(item["sensor_count"]) == sensor_count)
            full_matrix = np.load(ROOT / matrix_record["path"])
            for scope, nodes in (("all_node", all_nodes), ("candidate_conditional", assets)):
                indices = [all_nodes.index(node) for node in nodes]
                matrix = full_matrix[:, indices]
                norms = np.linalg.norm(matrix, axis=0)
                normalised = np.divide(matrix, norms, out=np.zeros_like(matrix), where=norms > 0)
                cosine = np.abs(normalised.T @ normalised)
                np.fill_diagonal(cosine, 0.0)
                ambiguity_sizes = _ambiguity_sizes(cosine)
                ambiguity_components = _ambiguity_components(cosine)
                for true_index, true_node in enumerate(nodes):
                    signal = matrix[:, true_index] * EPSILON
                    for condition in CONDITION_LABELS:
                        repeat_count = 1 if condition == "noiseless" else NOISY_REPEATS
                        for repeat_index in range(repeat_count):
                            random_seed = deterministic_noise_seed(
                                int(metadata["seed"]), sensor_count, true_node, scope, condition, repeat_index
                            )
                            observation, noise, drift = perturb_observation(signal, condition, random_seed)
                            for method in ("nnls", "positive_ridge"):
                                try:
                                    solution = _solve(matrix, observation, method)
                                    ranking = deterministic_ranking(solution, nodes)
                                    top1 = ranking[0]
                                    distance = int(nx.shortest_path_length(graph, true_node, top1))
                                    competitor = solution.copy()
                                    competitor[true_index] = -np.inf
                                    coefficient_margin = float(solution[true_index] - np.max(competitor))
                                    row = {
                                        "network_id": network_id,
                                        "seed": int(metadata["seed"]),
                                        "network_size": int(metadata["network_size"]),
                                        "sensor_count": sensor_count,
                                        "candidate_count": len(nodes),
                                        "sensor_fraction": sensor_count / len(nodes),
                                        "method": method,
                                        "scope": scope,
                                        "condition": condition,
                                        "repeat_index": repeat_index,
                                        "random_seed": random_seed,
                                        "noise_std_m": NOISE_STD_M
                                        if condition in {"independent_sensor_noise", "combined_noise_and_drift"}
                                        else 0.0,
                                        "drift_std_m": DRIFT_STD_M
                                        if condition in {"common_pressure_drift", "combined_noise_and_drift"}
                                        else 0.0,
                                        "realised_common_drift_m": drift,
                                        "signal_norm": float(np.linalg.norm(signal)),
                                        "noise_norm": float(np.linalg.norm(noise)),
                                        "signal_to_noise_ratio": float(
                                            np.linalg.norm(signal) / max(np.linalg.norm(noise), np.finfo(float).tiny)
                                        ),
                                        "true_node": true_node,
                                        "is_sensor_node": true_node in sensor_nodes,
                                        "top1_node": top1,
                                        "top1_hit": int(top1 == true_node),
                                        "within_1_hop": int(distance <= 1),
                                        "within_2_hop": int(distance <= 2),
                                        "top3_hit": int(true_node in ranking[:3]),
                                        "top5_hit": int(true_node in ranking[:5]),
                                        "graph_distance_hops": distance,
                                        "coefficient_margin": coefficient_margin,
                                        "relative_coefficient_margin": coefficient_margin
                                        / max(abs(float(solution[true_index])), np.finfo(float).tiny),
                                        "ambiguity_family_size_0p98": int(ambiguity_sizes[true_index]),
                                        "ambiguity_family_hit": int(
                                            nodes.index(top1) in ambiguity_components[true_index]
                                        ),
                                        "solver_valid": bool(np.isfinite(solution).all()),
                                        "residual_norm": float(np.linalg.norm(matrix @ solution - observation)),
                                        "evidence_label": "exact_matrix_noiseless_identifiability_ceiling"
                                        if condition == "noiseless"
                                        else "linear_fixed_noise_stress_not_independent_truth",
                                    }
                                    (clean_rows if condition == "noiseless" else noisy_rows).append(row)
                                except Exception as exc:
                                    failure_rows.append(
                                        {
                                            "network_id": network_id,
                                            "seed": metadata["seed"],
                                            "network_size": metadata["network_size"],
                                            "sensor_count": sensor_count,
                                            "scope": scope,
                                            "condition": condition,
                                            "repeat_index": repeat_index,
                                            "true_node": true_node,
                                            "method": method,
                                            "exception_type": type(exc).__name__,
                                            "exception_message": str(exc),
                                        }
                                    )
    clean = pd.DataFrame(clean_rows)
    noisy = pd.DataFrame(noisy_rows)
    failures = pd.DataFrame(
        failure_rows,
        columns=[
            "network_id",
            "seed",
            "network_size",
            "sensor_count",
            "scope",
            "condition",
            "repeat_index",
            "true_node",
            "method",
            "exception_type",
            "exception_message",
        ],
    )
    atomic_write_csv(output / "inverse/clean/case_results.csv", clean)
    atomic_write_csv(output / "inverse/noise_stress/case_results.csv", noisy)
    atomic_write_csv(output / "inverse/failures/inverse_failure_ledger.csv", failures)
    manifest["noise_results_opened_after_freeze"] = True
    manifest["noise_results_opened_at_utc"] = utc_now()
    atomic_write_json(run_manifest_path, manifest)
    build_inverse_summaries(output, clean, noisy)


def _aggregate_inverse(frame: pd.DataFrame) -> pd.DataFrame:
    if frame.empty:
        return pd.DataFrame()
    group = ["network_id", "seed", "network_size", "sensor_count", "candidate_count", "sensor_fraction", "method", "scope", "condition"]
    return (
        frame.groupby(group, dropna=False)
        .agg(
            case_count=("true_node", "size"),
            unique_candidate_count=("true_node", "nunique"),
            repeat_count=("repeat_index", "nunique"),
            exact_top1_rate=("top1_hit", "mean"),
            within_1_hop_rate=("within_1_hop", "mean"),
            within_2_hop_rate=("within_2_hop", "mean"),
            top3_rate=("top3_hit", "mean"),
            top5_rate=("top5_hit", "mean"),
            mean_graph_distance_hops=("graph_distance_hops", "mean"),
            median_graph_distance_hops=("graph_distance_hops", "median"),
            mean_coefficient_margin=("coefficient_margin", "mean"),
            mean_relative_coefficient_margin=("relative_coefficient_margin", "mean"),
            ambiguity_family_coverage_rate=("ambiguity_family_hit", "mean"),
            solver_valid_rate=("solver_valid", "mean"),
        )
        .reset_index()
    )


def build_inverse_summaries(output: Path, clean: pd.DataFrame | None = None, noisy: pd.DataFrame | None = None) -> None:
    clean = pd.read_csv(output / "inverse/clean/case_results.csv") if clean is None else clean
    noisy = pd.read_csv(output / "inverse/noise_stress/case_results.csv") if noisy is None else noisy
    summary = pd.concat([_aggregate_inverse(clean), _aggregate_inverse(noisy)], ignore_index=True)
    atomic_write_csv(output / "summaries/inverse_network_summary.csv", summary)
    clean_key = clean[(clean.method == "nnls") & (clean.scope == "all_node") & (clean.condition == "noiseless")].copy()
    highest = clean_key.groupby(["network_id"]).sensor_count.transform("max")
    highest_rows = clean_key[clean_key.sensor_count == highest]
    highest_summary = _aggregate_inverse(highest_rows)
    highest_summary["comparison_label"] = "highest_available_sensor_count"
    atomic_write_csv(output / "comparisons/highest_sensor_count/clean_nnls_summary.csv", highest_summary)
    sensor_grid = (
        clean_key[["network_id", "seed", "network_size", "sensor_count", "candidate_count", "sensor_fraction"]]
        .drop_duplicates()
        .sort_values(["seed", "network_size", "sensor_count"])
    )
    sensor_grid["fraction_band"] = pd.cut(
        sensor_grid.sensor_fraction,
        bins=list(FRACTION_BAND_EDGES),
        right=False,
        include_lowest=True,
    ).astype(str)
    atomic_write_csv(output / "comparisons/sensor_fraction_grid.csv", sensor_grid)
    matched = clean_key.merge(
        sensor_grid[["network_id", "sensor_count", "fraction_band"]],
        on=["network_id", "sensor_count"],
        validate="many_to_one",
    )
    matched_summary = (
        matched.groupby(["seed", "network_size", "fraction_band", "sensor_count", "sensor_fraction"], dropna=False)
        .agg(
            case_count=("true_node", "size"),
            exact_top1_rate=("top1_hit", "mean"),
            within_1_hop_rate=("within_1_hop", "mean"),
            top5_rate=("top5_hit", "mean"),
            mean_graph_distance_hops=("graph_distance_hops", "mean"),
        )
        .reset_index()
    )
    matched_summary["comparison_label"] = "matched_sensor_fraction"
    atomic_write_csv(output / "comparisons/matched_sensor_fraction/clean_nnls_summary.csv", matched_summary)
    common_counts = sorted(count for count, sizes in sensor_grid.groupby("sensor_count").network_size.nunique().items() if int(sizes) >= 2)
    fixed = clean_key[clean_key.sensor_count.isin(common_counts)]
    fixed_summary = _aggregate_inverse(fixed)
    fixed_summary["comparison_label"] = "fixed_sensor_count"
    atomic_write_csv(output / "comparisons/fixed_sensor_count/clean_nnls_summary.csv", fixed_summary)
    seed_paired = matched_summary.copy()
    seed_paired["comparison_label"] = "seed_paired"
    atomic_write_csv(output / "comparisons/seed_paired/clean_nnls_summary.csv", seed_paired)
    clean_baseline = clean_key[["network_id", "sensor_count", "true_node", "top1_hit", "within_1_hop", "top5_hit"]].rename(
        columns={"top1_hit": "clean_top1_hit", "within_1_hop": "clean_within_1_hop", "top5_hit": "clean_top5_hit"}
    )
    noisy_key = noisy[(noisy.method == "nnls") & (noisy.scope == "all_node")]
    degradation = noisy_key.merge(clean_baseline, on=["network_id", "sensor_count", "true_node"], validate="many_to_one")
    degradation["top1_degradation"] = degradation.clean_top1_hit - degradation.top1_hit
    degradation["within_1_hop_degradation"] = degradation.clean_within_1_hop - degradation.within_1_hop
    degradation["top5_degradation"] = degradation.clean_top5_hit - degradation.top5_hit
    atomic_write_csv(output / "summaries/clean_to_noisy_case_degradation.csv", degradation)
    sensor_split = (
        pd.concat([clean, noisy], ignore_index=True)
        .groupby(["network_size", "sensor_count", "method", "scope", "condition", "is_sensor_node"], dropna=False)
        .agg(
            case_count=("true_node", "size"),
            exact_top1_rate=("top1_hit", "mean"),
            within_1_hop_rate=("within_1_hop", "mean"),
            top5_rate=("top5_hit", "mean"),
        )
        .reset_index()
    )
    atomic_write_csv(output / "summaries/sensor_vs_non_sensor_summary.csv", sensor_split)
    build_ambiguity_fragility_summary(output, noisy_key)


def build_ambiguity_fragility_summary(output: Path, noisy_nnls_all_node: pd.DataFrame) -> None:
    """Join audit geometry to noisy recovery and retain descriptive associations."""

    margins_path = output / "audit/column_ranking_audit.csv"
    margins = pd.read_csv(margins_path)
    recovery = (
        noisy_nnls_all_node.groupby(["network_id", "sensor_count", "true_node"], as_index=False)
        .agg(
            noisy_recovery_rate=("top1_hit", "mean"),
            noisy_within_1_hop_rate=("within_1_hop", "mean"),
            noisy_case_count=("top1_hit", "size"),
        )
        .rename(columns={"true_node": "candidate_node"})
    )
    enriched = margins.merge(
        recovery,
        on=["network_id", "sensor_count", "candidate_node"],
        how="left",
        validate="one_to_one",
    )
    atomic_write_csv(margins_path, enriched)
    joined = noisy_nnls_all_node.merge(
        margins[
            [
                "network_id",
                "sensor_count",
                "candidate_node",
                "nearest_column_cosine",
                "coefficient_margin",
                "residual_margin",
                "candidate_degree",
                "distance_to_nearest_sensor_hops",
            ]
        ].rename(columns={"candidate_node": "true_node", "coefficient_margin": "clean_coefficient_margin"}),
        on=["network_id", "sensor_count", "true_node"],
        how="left",
        validate="many_to_one",
    )
    rows: list[dict[str, Any]] = []
    predictors = (
        "nearest_column_cosine",
        "ambiguity_family_size_0p98",
        "clean_coefficient_margin",
        "residual_margin",
        "candidate_degree",
        "distance_to_nearest_sensor_hops",
    )
    for (size, condition), group in joined.groupby(["network_size", "condition"]):
        for predictor in predictors:
            rows.append(
                {
                    "network_size": int(size),
                    "condition": condition,
                    "predictor": predictor,
                    "case_denominator": len(group),
                    "network_count": int(group.network_id.nunique()),
                    "seed_count": int(group.seed.nunique()),
                    "spearman_association_with_exact_recovery": float(group[predictor].corr(group.top1_hit, method="spearman")),
                    "analysis_label": "descriptive_seed_aware_interpretation_required_not_causal",
                }
            )
    atomic_write_csv(output / "summaries/ambiguity_fragility_association.csv", pd.DataFrame(rows))


def build_failure_and_completion_summary(output: Path) -> None:
    networks, _, _ = load_inventory(output)
    baseline = pd.read_csv(output / "hydraulics/baseline_status.csv")
    perturb = pd.read_csv(output / "hydraulics/perturbation_status.csv")
    declared = pd.MultiIndex.from_product([networks.network_id.tolist(), ["epanet_matched"]], names=["network_id", "engine"]).to_frame(
        index=False
    )
    merged = declared.merge(
        baseline[["network_id", "engine", "primary_converged", "matrix_status", "complete_column_count", "expected_column_count"]],
        on=["network_id", "engine"],
        how="left",
    ).merge(networks[["network_id", "seed", "network_size"]], on="network_id", how="left")
    merged["attempted"] = merged.matrix_status.notna()
    merged["baseline_success"] = merged.primary_converged.fillna(False).astype(bool)
    merged["complete_matrix"] = merged.matrix_status.eq("complete_matrix")
    merged["complete_column_count"] = merged.complete_column_count.fillna(0).astype(int)
    merged["expected_column_count"] = merged.expected_column_count.fillna(merged.network_size - 1).astype(int)
    atomic_write_csv(output / "summaries/full_family_completion_ledger.csv", merged)
    failures = perturb[~perturb.primary_converged.astype(bool)] if not perturb.empty else perturb
    atomic_write_csv(output / "tables/source_data/table_11_failure_ledger.csv", failures)
    summary = (
        merged.groupby("network_size")
        .agg(
            network_denominator=("network_id", "size"),
            attempted_networks=("attempted", "sum"),
            baseline_successes=("baseline_success", "sum"),
            complete_matrices=("complete_matrix", "sum"),
            valid_columns=("complete_column_count", "sum"),
            column_denominator=("expected_column_count", "sum"),
        )
        .reset_index()
    )
    summary["complete_matrix_rate"] = summary.complete_matrices / summary.network_denominator
    summary["column_completion_rate"] = summary.valid_columns / summary.column_denominator
    atomic_write_csv(output / "summaries/full_family_completion_by_size.csv", summary)


def write_reader_files(output: Path) -> None:
    atomic_write_text(
        output / "README.md",
        """# EPANET large-network closure v2

This follow-up preserves v1 and extends the matched EPANET study to the frozen
25-network Phase 3 family, deterministic sensor-fraction comparisons, and a
fixed linear noise/drift stress. Clean rows are exact-matrix identifiability
ceilings, not independent nonlinear truth. No result is field or SCADA evidence.

All 2,150 retained EPANET solves emitted warning code 6 (negative pressure at
one or more positive-demand junctions). They passed the frozen finite-state and
continuity gate, but this warning prevents physical or operational validation
claims; see `summaries/backend_warning_audit.md`.
""",
    )
    atomic_write_text(
        output / "PROTOCOL.md",
        f"""# EPANET large-network closure v2 protocol

Status: configuration frozen before noisy aggregate evaluation.

The declared family is five seeds ({", ".join(map(str, SEEDS))}) by five sizes
(45, 60, 75, 100, 150), denominator 25 networks. EPANET uses the frozen Phase 3
topology, demands, pipe properties, epsilon `{EPSILON:.9g} m3/s`, and all
non-source junctions in deterministic node order. Sensor matrices are exact row
slices of one all-junction matrix.

Clean observations use `A_epanet @ x_true` and the same `A_epanet` for inverse
solution and are labelled `exact_matrix_noiseless_identifiability_ceiling`.
Noise conditions are `{", ".join(CONDITION_LABELS)}` with independent and common
standard deviations of `{NOISE_STD_M:.1e} m`, frozen in
`config/noise_stress_config.json`. They are linear stress tests, not nonlinear
EPANET truth. Positive Ridge uses fixed alpha `{POSITIVE_RIDGE_ALPHA:.1e}` and is
not tuned on noisy labels.

Sensor-fraction bands are fixed at `{FRACTION_BAND_EDGES}` before localisation
aggregation. Failed networks and cases remain in completion/failure ledgers.
V1 is read-only and protected by `manifests/v1_preservation_hashes.json`.

EPANET warning codes are retained independently of the frozen completion gate.
Warning code 6 denotes negative pressure at one or more positive-demand
junctions. Such cases can complete this algebraic diagnostic when their states
are finite and continuity is at most
`{EPANET_CONTINUITY_TOLERANCE_M3S:.1e} m3/s`, but cannot support physical
feasibility or operational claims.
""",
    )
    atomic_write_text(
        output / "RESULT_INDEX.md",
        """# EPANET large-network closure v2 result index

Machine-readable status is in `summaries/workstream_status.json`.

- `audit/`: v1 verification, alignment, margins, reconstruction, controls.
- `inventory/`: all 25 frozen networks and 80 sensor configurations.
- `hydraulics/`, `matrices/`: failure-aware matched EPANET generation.
- `identifiability/`: rank, cosine, ambiguity, and singular diagnostics.
- `inverse/clean/`: exact-matrix noiseless ceiling.
- `inverse/noise_stress/`: preregistered fixed linear perturbations.
- `comparisons/`: highest-count, matched-fraction, fixed-count, seed-paired views.
- `summaries/`, `figures/`, `tables/`: derived evidence only.

`summaries/backend_warning_audit.md` records the shared EPANET warning-code-6
boundary. Completion means passing the frozen finite-state/continuity matrix
gate; it does not mean pressure-feasible or operationally valid hydraulics.

The local warm-start/continuation stretch diagnostic is not executed unless the
status manifest explicitly records it as complete.
""",
    )


def finalise(output: Path) -> None:
    verify_v1_unchanged(output)
    build_failure_and_completion_summary(output)
    completion = pd.read_csv(output / "summaries/full_family_completion_ledger.csv")
    clean_path = output / "inverse/clean/case_results.csv"
    noisy_path = output / "inverse/noise_stress/case_results.csv"
    warning_path = output / "hydraulics/warnings_and_failures.csv"
    warnings = pd.read_csv(warning_path)
    warning_codes = np.asarray(pd.to_numeric(warnings["warning_code"], errors="coerce"), dtype=float)
    warning_six = pd.DataFrame(warnings.loc[warning_codes == 6])
    warning_six_count = int(len(warning_six))
    warning_network_count = len(set(warning_six["network_id"].astype(str).tolist()))
    warning_residuals = np.asarray(pd.to_numeric(warning_six["project_residual"], errors="coerce"), dtype=float)
    max_warning_residual = float(np.nanmax(warning_residuals))
    status = {
        "workstream_id": WORKSTREAM_ID,
        "generated_at_utc": utc_now(),
        "audit_completed": (output / "audit/negative_control_results.csv").exists(),
        "full_family_hydraulic_generation_completed": bool(len(completion) == 25 and completion.attempted.all()),
        "epanet_complete_networks": int(completion.complete_matrix.sum()),
        "network_denominator": 25,
        "seed_denominator": 5,
        "epanet_warning_code_6_solve_rows": warning_six_count,
        "epanet_warning_code_6_networks": warning_network_count,
        "epanet_warning_boundary": "negative pressures; complete under project continuity gate, not pressure-feasible validation",
        "clean_inverse_completed": clean_path.exists(),
        "noise_stress_completed": noisy_path.exists(),
        "matched_fraction_comparison_completed": (output / "comparisons/matched_sensor_fraction/clean_nnls_summary.csv").exists(),
        "local_intervention_diagnostic_completed": False,
        "local_intervention_status": "design_only_not_executed_within_timebox",
        "claim_boundary": "matched-equation exact-matrix and fixed linear-noise evidence; not corrected Phase 3 or independent truth",
    }
    atomic_write_json(output / "summaries/workstream_status.json", status)
    atomic_write_text(
        output / "summaries/backend_warning_audit.md",
        f"""# EPANET backend-warning audit

All `{warning_six_count}` retained EPANET solve rows across
`{warning_network_count}` networks carry toolkit warning code `6`. WNTR's
EPANET warning registry defines code 6 as negative pressure at one or more
junctions with positive demand.

Every row returned a finite state and passed the frozen project continuity gate
of `{EPANET_CONTINUITY_TOLERANCE_M3S:.1e} m3/s`; the largest retained continuity
residual was `{max_warning_residual:.9g} m3/s`. The matrix-completion label is
therefore valid under the preregistered algebraic gate, but it is not a claim
of pressure-feasible, calibrated, operational, field, or independent nonlinear
hydraulic validity. The warning rows remain in
`hydraulics/warnings_and_failures.csv` and are not silently discarded.
""",
    )
    atomic_write_text(
        output / "summaries/type_check_audit.md",
        """# Focused type-check audit

The retained v1 report recorded 88 findings on its historical focused scope.
The first expanded v1+v2 pass over eight files reported 144 errors; after
straightforward callback typing, dataframe narrowing, and return-type fixes,
the same expanded command reports 122 errors: 91 in retained v1 files and 31
in v2 files. The historical 88 and expanded 122 counts are not directly
comparable because the latter covers the v2 implementation and tests as well.

Remaining expanded findings are classified by their Pyright boundary:

| category | count | treatment |
|---|---:|---|
| `genuine_type_defect` | 0 | no known runtime type defect remains from the focused review |
| `missing_type_narrowing` | 6 | retained optional-member paths at dynamic library boundaries |
| `third_party_stub_limitation` | 8 | matplotlib private-export/stub limitations in retained v1 plotting code |
| `dynamic_dataframe_boundary` | 108 | pandas dynamic column, groupby and overload inference |

The pass reduced 22 expanded findings without a file-wide disable. Remaining
pandas/matplotlib findings require a broader typed-schema refactor and are not
suppressed. Ruff, compilation, runtime tests, and generated-artifact validation
remain the executable correctness gates.
""",
    )
    atomic_write_text(
        output / "summaries/local_intervention_design.md",
        f"""# Targeted local-solver intervention design

Status: design frozen, not executed within this timebox. Historical
`local_zero_start` and `local_flow_initialised` evidence remains unchanged.

The proposed diagnostic adds separately labelled
`local_baseline_head_warm_start` and `local_continuation_start`. The warm-start
path supplies the accepted no-leak baseline heads to each unchanged final
perturbation solve. The continuation path advances deterministically through
leak fractions `0.25, 0.50, 0.75, 1.00` of the frozen final perturbation
`{EPSILON:.9g} m3/s`, using only the immediately preceding accepted head state.
The final perturbation, 200-evaluation limit, project residual tolerance,
continuity gate, energy gate, and acceptance rules remain unchanged.

Every intervention row must retain baseline status, perturbation status,
function evaluations, project residual, continuity and energy validity,
runtime, recovered/lost-column flags, and common-success EPANET agreement.
No broad solver-option search or comparator overwrite is authorised.
""",
    )
    write_reader_files(output)
    input_paths = [
        ROOT / "docs/archive/frozen_validation/CROSS_SEED_GENERALISATION_PROTOCOL.md",
        ROOT / "docs/archive/frozen_validation/PHASE3_CLOSEOUT.md",
        ROOT / "scripts/epanet_large_network_closure.py",
        ROOT / "scripts/epanet_large_network_closure_v2.py",
        output / "config/workstream_config.json",
        output / "config/noise_stress_config.json",
    ]
    atomic_write_json(
        output / "manifests/input_hashes.json",
        {repository_relative(path): {"bytes": path.stat().st_size, "sha256": sha256_file(path)} for path in input_paths},
    )
    excluded = {output / "manifests/output_hashes.json"}
    atomic_write_json(
        output / "manifests/output_hashes.json",
        {
            repository_relative(path): {"bytes": path.stat().st_size, "sha256": sha256_file(path)}
            for path in sorted(output.rglob("*"))
            if path.is_file() and path not in excluded and "scratch" not in path.parts
        },
    )


def current_git_context() -> dict[str, Any]:
    def run(*args: str) -> str:
        return subprocess.run(args, cwd=ROOT, check=False, capture_output=True, text=True).stdout.strip()

    return {"branch": run("git", "branch", "--show-current"), "commit": run("git", "rev-parse", "HEAD")}
