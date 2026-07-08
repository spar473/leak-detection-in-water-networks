"""PCA and full-space ambiguity diagnostics for hydraulic leak signatures."""

from __future__ import annotations

import itertools

import numpy as np
import pandas as pd


def unit_norm_rows(values: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Return row-normalised values and their original Euclidean norms."""
    values = np.asarray(values, dtype=float)
    norms = np.linalg.norm(values, axis=1)
    safe = np.where(norms > 1e-15, norms, 1.0)
    normalised = values / safe[:, None]
    normalised[norms <= 1e-15] = 0.0
    return normalised, norms


def pca_projection(values: np.ndarray, components: int = 2) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Project row observations with centred PCA implemented through SVD."""
    values = np.asarray(values, dtype=float)
    if values.ndim != 2 or values.shape[0] < 2:
        raise ValueError("PCA requires a two-dimensional array with at least two observations")
    centred = values - np.mean(values, axis=0, keepdims=True)
    _, singular_values, axes = np.linalg.svd(centred, full_matrices=False)
    count = min(max(1, int(components)), axes.shape[0])
    scores = centred @ axes[:count].T
    variance = singular_values**2
    explained = variance / (np.sum(variance) + 1e-30)
    return scores, explained[:count], axes[:count]


def build_equal_rate_configurations(
    sensitivity: np.ndarray,
    candidate_nodes: list[int],
    reference_rate_m3s: float,
) -> tuple[np.ndarray, list[tuple[int, ...]]]:
    """Build sensor signatures for every candidate single and unordered pair."""
    sensitivity = np.asarray(sensitivity, dtype=float)
    nodes = sorted(set(int(node) for node in candidate_nodes))
    if not nodes:
        raise ValueError("At least one candidate node is required")
    if min(nodes) < 0 or max(nodes) >= sensitivity.shape[1]:
        raise ValueError("Candidate node is outside the sensitivity matrix")

    configurations: list[tuple[int, ...]] = [(node,) for node in nodes]
    configurations.extend(itertools.combinations(nodes, 2))
    signatures = np.vstack(
        [reference_rate_m3s * np.sum(sensitivity[:, list(configuration)], axis=1) for configuration in configurations]
    )
    return signatures, configurations


def configuration_label(configuration: tuple[int, ...]) -> str:
    return "+".join(f"N{node}" for node in configuration)


def pairwise_ambiguity_table(
    signatures: np.ndarray,
    configurations: list[tuple[int, ...]],
    noise_sigma: float,
) -> pd.DataFrame:
    """Rank distinct configurations by full sensor-space signature distance."""
    signatures = np.asarray(signatures, dtype=float)
    if signatures.shape[0] != len(configurations):
        raise ValueError("One configuration is required per signature row")
    shapes, norms = unit_norm_rows(signatures)
    rows: list[dict[str, object]] = []
    sigma = max(float(noise_sigma), 1e-30)
    for left, right in itertools.combinations(range(len(configurations)), 2):
        difference = signatures[left] - signatures[right]
        shape_distance = float(np.linalg.norm(shapes[left] - shapes[right]))
        cosine = float(np.clip(shapes[left] @ shapes[right], -1.0, 1.0))
        raw_distance = float(np.linalg.norm(difference))
        left_nodes = set(configurations[left])
        right_nodes = set(configurations[right])
        rows.append(
            {
                "configuration_a": configuration_label(configurations[left]),
                "configuration_b": configuration_label(configurations[right]),
                "nodes_a": ";".join(map(str, configurations[left])),
                "nodes_b": ";".join(map(str, configurations[right])),
                "leak_count_a": len(configurations[left]),
                "leak_count_b": len(configurations[right]),
                "shared_node": bool(left_nodes.intersection(right_nodes)),
                "cosine_similarity": cosine,
                "shape_distance": shape_distance,
                "response_distance_m": raw_distance,
                "response_separation_sigma": raw_distance / sigma,
                "response_norm_a_m": float(norms[left]),
                "response_norm_b_m": float(norms[right]),
                "index_a": left,
                "index_b": right,
            }
        )
    return pd.DataFrame(rows).sort_values(
        ["response_separation_sigma", "shape_distance"], kind="stable"
    ).reset_index(drop=True)
