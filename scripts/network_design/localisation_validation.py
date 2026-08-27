"""Pure evaluation helpers for controlled Phase-8 localisation validation.

The hydraulic runner lives in :mod:`build_localisation_validation`.  This
module deliberately contains only identity aggregation, deterministic ranking,
canonical-parent distance, estimator adaptation, and metric helpers so those
scientific definitions can be tested without running a hydraulic solve.
"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass
from pathlib import Path

import networkx as nx
import numpy as np
from research_pipeline import point_set_estimation as pse

ARMS: tuple[str, ...] = ("parent", "exact_reduced", "map_reduced")
METHODS: tuple[str, ...] = pse.SCORE_METHODS
COEFFICIENT_METHODS: frozenset[str] = pse.MASS_LIKE_METHODS
FIT_SCORE_METHODS: frozenset[str] = frozenset(set(METHODS) - set(COEFFICIENT_METHODS))
TOP_K: tuple[int, ...] = (1, 3, 5)

RANK_RTOL: float = 1e-9
RANK_ATOL: float = 1e-12
SUPPORT_TOL: float = 1e-12


def sha256_of(path: Path) -> str:
    """Return the SHA-256 digest of *path* without loading it all at once."""
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


@dataclass(frozen=True)
class CandidateEquivalence:
    """The raw candidate-record and unique parent-location coordinate systems."""

    candidate_ids: tuple[str, ...]
    parent_node_ids: tuple[str, ...]
    location_parent_node_ids: tuple[str, ...]
    record_to_location: np.ndarray
    location_to_records: tuple[tuple[int, ...], ...]

    @classmethod
    def from_records(cls, candidate_ids: list[str], parent_node_ids: list[str]) -> CandidateEquivalence:
        if len(candidate_ids) != len(parent_node_ids):
            raise ValueError("candidate id and parent-node lists differ in length")
        if len(set(candidate_ids)) != len(candidate_ids):
            raise ValueError("candidate ids must be unique")

        locations: list[str] = []
        records_by_location: list[list[int]] = []
        position: dict[str, int] = {}
        record_to_location = np.empty(len(candidate_ids), dtype=np.int8)
        for record, parent_node_id in enumerate(parent_node_ids):
            if parent_node_id not in position:
                position[parent_node_id] = len(locations)
                locations.append(parent_node_id)
                records_by_location.append([])
            location = position[parent_node_id]
            records_by_location[location].append(record)
            record_to_location[record] = location
        return cls(
            candidate_ids=tuple(candidate_ids),
            parent_node_ids=tuple(parent_node_ids),
            location_parent_node_ids=tuple(locations),
            record_to_location=record_to_location,
            location_to_records=tuple(tuple(records) for records in records_by_location),
        )

    @property
    def n_records(self) -> int:
        return len(self.candidate_ids)

    @property
    def n_locations(self) -> int:
        return len(self.location_parent_node_ids)

    def aggregate_scores(self, scores: np.ndarray, method: str) -> np.ndarray:
        """Aggregate raw record scores into physical parent-location scores.

        Coefficient/mass estimators sum duplicate-column mass.  Similarity and
        fit-score methods keep the most favourable score, matching the existing
        score direction (higher is always better).
        """
        values = np.asarray(scores, dtype=float)
        if values.shape[-1] != self.n_records:
            raise ValueError(f"last score dimension must be {self.n_records}; got {values.shape}")
        if method not in METHODS:
            raise ValueError(f"unknown estimator: {method}")
        blocks = []
        for records in self.location_to_records:
            block = values[..., list(records)]
            blocks.append(np.sum(block, axis=-1) if method in COEFFICIENT_METHODS else np.max(block, axis=-1))
        return np.stack(blocks, axis=-1)

    def raw_exact_credit(self, predicted_record: np.ndarray, true_location: np.ndarray) -> np.ndarray:
        """Secondary raw-record Top-1 credit without double-generating PN0466 truth.

        A unique-location observation represents every raw record attached to
        that node.  Expanding it to those records gives credit ``1 / class_size``
        when the prediction is one of them and zero otherwise.
        """
        predicted = np.asarray(predicted_record, dtype=int)
        truth = np.asarray(true_location, dtype=int)
        predicted_location = self.record_to_location[predicted]
        class_size = np.asarray([len(self.location_to_records[int(i)]) for i in truth], dtype=float)
        return np.where(predicted_location == truth, 1.0 / class_size, 0.0)

    def raw_topk_credit(self, record_order: np.ndarray, true_location: np.ndarray, k: int) -> np.ndarray:
        """Secondary raw-record Top-k recall, averaged over records at a location."""
        order = np.atleast_2d(np.asarray(record_order, dtype=int))
        truth = np.asarray(true_location, dtype=int)
        values = np.zeros(len(truth), dtype=float)
        for row, location in enumerate(truth):
            records = np.asarray(self.location_to_records[int(location)], dtype=int)
            values[row] = float(np.mean(np.isin(records, order[row, : int(k)])))
        return values


def tie_priorities(keys: np.ndarray, width: int, seed: int) -> np.ndarray:
    """Deterministic uniform tie priorities derived from scenario keys.

    Priorities are independent of arm and estimator loop order, so Parent and
    Exact receive identical tie resolution for an identical score block.
    """
    keys = np.asarray(keys, dtype=np.uint64).reshape(-1)
    priorities = np.empty((len(keys), int(width)), dtype=np.uint64)
    for row, key in enumerate(keys):
        payload = f"{int(seed)}:{int(key)}".encode("ascii")
        digest = hashlib.sha256(payload).digest()
        row_seed = int.from_bytes(digest[:8], "little", signed=False)
        priorities[row] = np.random.default_rng(row_seed).permutation(width)
    return priorities


def tolerance_rank_order(
    scores: np.ndarray,
    priorities: np.ndarray,
    *,
    rtol: float = RANK_RTOL,
    atol: float = RANK_ATOL,
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Rank descending scores with tolerance blocks and seeded uniform ties.

    This is the existing point-vs-set seeded tie policy extended to its already
    reported ``near_tie_rtol``.  Values within ``atol + rtol * row_max`` form a
    block; the shared priority vector orders that block without candidate-index
    or dictionary-order bias.
    """
    values = np.atleast_2d(np.asarray(scores, dtype=float))
    priority = np.asarray(priorities, dtype=np.uint64)
    if priority.shape != values.shape:
        raise ValueError(f"priority shape {priority.shape} != score shape {values.shape}")
    order = np.empty(values.shape, dtype=np.uint8)
    exact_ties = np.empty(values.shape[0], dtype=np.uint8)
    near_ties = np.empty(values.shape[0], dtype=np.uint8)
    for row, score in enumerate(values):
        preliminary = np.argsort(-score, kind="stable")
        sorted_score = score[preliminary]
        row_scale = max(float(np.max(np.abs(score))), 1.0)
        tolerance = float(atol) + float(rtol) * row_scale
        start = 0
        ranked: list[int] = []
        while start < len(preliminary):
            stop = start + 1
            anchor = sorted_score[start]
            while stop < len(preliminary) and abs(float(sorted_score[stop] - anchor)) <= tolerance:
                stop += 1
            block = preliminary[start:stop]
            ranked.extend(block[np.argsort(priority[row, block], kind="stable")].tolist())
            start = stop
        order[row] = np.asarray(ranked, dtype=np.uint8)
        top = float(np.max(score))
        exact_ties[row] = np.count_nonzero(score == top)
        near_ties[row] = np.count_nonzero(np.abs(score - top) <= tolerance)
    return order, exact_ties, near_ties


def score_estimator(
    method: str,
    matrix: np.ndarray,
    observations: np.ndarray,
    config: pse.ScoreConfig,
    magnitudes: np.ndarray,
) -> tuple[np.ndarray, dict]:
    """Adapter to the authoritative point-vs-set estimator implementation."""
    oracle_magnitudes = magnitudes if method == "oracle_ml" else None
    return pse.score_vectors_with_diagnostics(
        method,
        np.asarray(matrix, dtype=float),
        np.asarray(observations, dtype=float),
        config,
        magnitudes=oracle_magnitudes,
    )


def build_parent_graph(parent_pipes: list[dict]) -> nx.Graph:
    """Build the canonical-parent weighted graph used by every inverse arm."""
    graph = nx.Graph()
    for row in parent_pipes:
        source = row["from_parent_node_id"]
        target = row["to_parent_node_id"]
        length = float(row["length_m"])
        if graph.has_edge(source, target):
            graph[source][target]["weight"] = min(float(graph[source][target]["weight"]), length)
        else:
            graph.add_edge(source, target, weight=length)
    if not nx.is_connected(graph):
        raise ValueError("canonical parent graph is disconnected")
    return graph


def location_distance_matrices(graph: nx.Graph, location_ids: tuple[str, ...]) -> tuple[np.ndarray, np.ndarray]:
    """Return canonical-parent hop and pipe-length distances over candidate locations."""
    count = len(location_ids)
    hop = np.zeros((count, count), dtype=float)
    length = np.zeros((count, count), dtype=float)
    for i, source in enumerate(location_ids):
        hops = nx.single_source_shortest_path_length(graph, source)
        lengths = nx.single_source_dijkstra_path_length(graph, source, weight="weight")
        for j, target in enumerate(location_ids):
            hop[i, j] = float(hops[target])
            length[i, j] = float(lengths[target])
    return hop, length


def survey_length_m(graph: nx.Graph, locations: tuple[str, ...], selected: np.ndarray) -> np.ndarray:
    """Existing incident-pipe survey burden, evaluated on the parent graph."""
    mask = np.atleast_2d(np.asarray(selected, dtype=bool))
    result = np.zeros(mask.shape[0], dtype=float)
    for row in range(mask.shape[0]):
        chosen = {locations[i] for i in np.flatnonzero(mask[row])}
        result[row] = sum(
            float(data.get("weight", 1.0)) for source, target, data in graph.edges(data=True) if source in chosen or target in chosen
        )
    return result


def location_set_mask(order: np.ndarray, k: int) -> np.ndarray:
    """Reuse the established fixed-size shortlist rule."""
    return pse.fixed_size_sets(np.asarray(order, dtype=int), int(k))


def estimator_definition(config: pse.ScoreConfig) -> dict[str, dict]:
    """Machine-readable source/function and mathematical definition ledger."""
    return {
        "nearest_signature": {
            "source": "scripts/research_pipeline/pilot_evaluation.py::localise_nearest_signature",
            "adapter": "scripts/research_pipeline/point_set_estimation.py::score_vectors_with_diagnostics",
            "definition": "max(alpha>=0) variance explained by each whitened candidate signature",
            "point_score": "profiled-amplitude signature score; higher is better",
            "magnitude_estimate": None,
        },
        "ridge": {
            "source": "scripts/research_pipeline/point_set_estimation.py::_score_ridge",
            "adapter": "scripts/research_pipeline/point_set_estimation.py::score_vectors_with_diagnostics",
            "definition": "min ||A x-y||_2^2 + alpha ||x||_2^2; score=|x|",
            "hyperparameter": {"ridge_alpha_relative": config.ridge_alpha_relative},
            "magnitude_estimate": "absolute coefficient; duplicate-location coefficients summed",
        },
        "lasso": {
            "source": "scripts/research_pipeline/point_set_estimation.py::_score_lasso_repaired",
            "adapter": "scripts/research_pipeline/point_set_estimation.py::score_vectors_with_diagnostics",
            "definition": "min (1/(2m))||A x-y||_2^2 + alpha 1^T x subject to x>=0",
            "hyperparameter": {"lasso_alpha": config.lasso_alpha, "solver_variant": config.solver_variant},
            "magnitude_estimate": "non-negative coefficient; duplicate-location coefficients summed",
        },
        "nnls_bvls": {
            "source": "scripts/research_pipeline/point_set_estimation.py::_score_nnls_bvls_exact",
            "adapter": "scripts/research_pipeline/point_set_estimation.py::score_vectors_with_diagnostics",
            "definition": "min ||A x-y||_2 subject to x>=0, solved by BVLS",
            "magnitude_estimate": "non-negative coefficient; duplicate-location coefficients summed",
        },
        "oracle_ml": {
            "source": "scripts/research_pipeline/point_set_estimation.py::_score_oracle_ml",
            "adapter": "scripts/research_pipeline/point_set_estimation.py::score_vectors_with_diagnostics",
            "definition": "known-magnitude argmin_j ||y-q a_j||_2^2",
            "interpretation": "non-deployable reference, not a guaranteed upper bound",
            "magnitude_estimate": None,
        },
    }
