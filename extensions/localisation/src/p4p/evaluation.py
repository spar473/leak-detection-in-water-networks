"""Compact leak-location estimates, network metrics, and set calibration."""

from __future__ import annotations

import heapq
import math
from dataclasses import dataclass

import numpy as np
import pandas as pd


def rank_candidates(scores, candidate_nodes=None, absolute=False):
    """Return candidate nodes from strongest to weakest with stable ties."""
    scores = np.asarray(scores, dtype=float)
    if scores.ndim != 1 or not np.all(np.isfinite(scores)):
        raise ValueError("scores must be a finite one-dimensional array")
    candidate_nodes = list(range(len(scores))) if candidate_nodes is None else [int(node) for node in candidate_nodes]
    if len(candidate_nodes) != len(scores) or len(set(candidate_nodes)) != len(candidate_nodes):
        raise ValueError("candidate_nodes must be unique and aligned with scores")
    values = np.abs(scores) if absolute else scores
    order = np.argsort(-values, kind="stable")
    return [candidate_nodes[index] for index in order]


def point_estimate(scores, candidate_nodes=None, absolute=False):
    """Return the strongest candidate node."""
    return rank_candidates(scores, candidate_nodes, absolute=absolute)[0]


def top_k_candidates(scores, k, candidate_nodes=None, absolute=False):
    """Return the strongest ``k`` candidate nodes."""
    ranked = rank_candidates(scores, candidate_nodes, absolute=absolute)
    if not 1 <= int(k) <= len(ranked):
        raise ValueError("k must be between 1 and the number of candidates")
    return ranked[: int(k)]


def network_distance(network, first_node, second_node):
    """Shortest pipe-length distance between two positional node indices."""
    first_node = int(first_node)
    second_node = int(second_node)
    if not 0 <= first_node < network.num_nodes or not 0 <= second_node < network.num_nodes:
        raise ValueError("node indices must belong to the network")
    if first_node == second_node:
        return 0.0

    adjacency = [[] for _ in range(network.num_nodes)]
    for (source_id, target_id), length in zip(network.edges, network.params["length"], strict=True):
        source = network._node_to_index[int(source_id)]
        target = network._node_to_index[int(target_id)]
        adjacency[source].append((target, float(length)))
        adjacency[target].append((source, float(length)))

    distances = [math.inf] * network.num_nodes
    distances[first_node] = 0.0
    queue = [(0.0, first_node)]
    while queue:
        distance, node = heapq.heappop(queue)
        if distance != distances[node]:
            continue
        if node == second_node:
            return distance
        for neighbor, length in adjacency[node]:
            proposal = distance + length
            if proposal < distances[neighbor]:
                distances[neighbor] = proposal
                heapq.heappush(queue, (proposal, neighbor))
    return math.inf


def calibrate_top_k(score_matrix, true_nodes, candidate_nodes=None, coverage=0.9, absolute=False):
    """Calibrate the smallest global top-k set using held-out truth ranks.

    The finite-sample ``(n + 1)`` quantile correction is conservative under the
    usual exchangeability assumption.  Calibration and later evaluation data
    must be kept separate by the caller.
    """
    score_matrix = np.asarray(score_matrix, dtype=float)
    true_nodes = np.asarray(true_nodes, dtype=int)
    if score_matrix.ndim != 2 or true_nodes.shape != (score_matrix.shape[0],):
        raise ValueError("score_matrix rows must align with true_nodes")
    if not 0.0 < coverage < 1.0:
        raise ValueError("coverage must be in (0, 1)")
    candidate_nodes = (
        list(range(score_matrix.shape[1])) if candidate_nodes is None else [int(node) for node in candidate_nodes]
    )
    if len(candidate_nodes) != score_matrix.shape[1]:
        raise ValueError("candidate_nodes must align with score_matrix columns")

    ranks = []
    for scores, truth in zip(score_matrix, true_nodes, strict=True):
        ranked = rank_candidates(scores, candidate_nodes, absolute=absolute)
        if int(truth) not in ranked:
            raise ValueError(f"true node {int(truth)} is not a candidate")
        ranks.append(ranked.index(int(truth)) + 1)

    sorted_ranks = np.sort(ranks)
    quantile_index = min(int(np.ceil((len(ranks) + 1) * coverage)) - 1, len(ranks) - 1)
    k = int(sorted_ranks[max(quantile_index, 0)])
    return {
        "k": k,
        "target_coverage": float(coverage),
        "calibration_coverage": float(np.mean(np.asarray(ranks) <= k)),
        "ranks": np.asarray(ranks, dtype=int),
        "num_calibration_scenarios": int(len(ranks)),
        "finite_sample_correction": True,
    }


def calibrated_candidate_set(scores, calibration, candidate_nodes=None, absolute=False):
    """Apply a top-k calibration result to one new score vector."""
    return top_k_candidates(scores, calibration["k"], candidate_nodes, absolute=absolute)


def linearised_update(inverse_solver, A, observed, operating_measurement, operating_leaks):
    """Estimate a leak vector by updating from an explicit operating point."""
    A = np.asarray(A, dtype=float)
    observed = np.asarray(observed, dtype=float)
    operating_measurement = np.asarray(operating_measurement, dtype=float)
    operating_leaks = np.asarray(operating_leaks, dtype=float)
    if observed.shape != operating_measurement.shape or A.shape[0] != len(observed):
        raise ValueError("observed, operating_measurement, and A must align")
    if operating_leaks.shape != (A.shape[1],):
        raise ValueError("operating_leaks must align with A columns")
    correction = np.asarray(inverse_solver.solve(A, observed - operating_measurement), dtype=float)
    return operating_leaks + correction


@dataclass(frozen=True)
class TruthLeakEvent:
    pipe: str
    start: pd.Timestamp
    end: pd.Timestamp
    max_flow_m3h: float


def extract_truth_leak_events(leakages_m3h, *, positive_threshold=0.0):
    """Convert BattLeDIM pipe-flow columns into contiguous truth events."""
    frame = pd.DataFrame(leakages_m3h)
    if not isinstance(frame.index, pd.DatetimeIndex):
        raise TypeError("leakages_m3h must use a DatetimeIndex")
    events = []
    for pipe in frame.columns:
        values = frame[pipe].fillna(0.0)
        active = values > float(positive_threshold)
        groups = active.ne(active.shift(fill_value=False)).cumsum()
        for _, positions in values[active].groupby(groups[active]):
            events.append(
                TruthLeakEvent(
                    pipe=str(pipe),
                    start=pd.Timestamp(positions.index[0]),
                    end=pd.Timestamp(positions.index[-1]),
                    max_flow_m3h=float(positions.max()),
                )
            )
    return sorted(events, key=lambda event: event.start)


def _link_length(link):
    return float(getattr(link, "length", 0.0))


def node_distance_wntr(network, first_node, second_node):
    """Shortest pipe-length distance between two WNTR nodes."""
    first_node = str(first_node)
    second_node = str(second_node)
    if first_node == second_node:
        return 0.0
    if first_node not in network.node_name_list or second_node not in network.node_name_list:
        raise ValueError("node IDs must belong to the network")

    adjacency = {name: [] for name in network.node_name_list}
    for _, link in network.links():
        source = link.start_node_name
        target = link.end_node_name
        length = _link_length(link)
        adjacency[source].append((target, length))
        adjacency[target].append((source, length))

    distances = {name: math.inf for name in adjacency}
    distances[first_node] = 0.0
    queue = [(0.0, first_node)]
    while queue:
        distance, node = heapq.heappop(queue)
        if distance != distances[node]:
            continue
        if node == second_node:
            return float(distance)
        for neighbor, length in adjacency[node]:
            proposal = distance + length
            if proposal < distances[neighbor]:
                distances[neighbor] = proposal
                heapq.heappush(queue, (proposal, neighbor))
    return math.inf


def evaluate_node_localization(ranked_nodes, true_node, network, *, candidate_set_size=10):
    """Evaluate a nodal point estimate and its fixed-size ranked candidate set."""
    ranked_nodes = [str(node) for node in ranked_nodes]
    true_node = str(true_node)
    if not ranked_nodes or true_node not in ranked_nodes:
        raise ValueError("ranked_nodes must be non-empty and contain true_node")
    if not 1 <= int(candidate_set_size) <= len(ranked_nodes):
        raise ValueError("candidate_set_size must fit within ranked_nodes")
    predicted_node = ranked_nodes[0]
    rank = ranked_nodes.index(true_node) + 1
    return {
        "predicted_node": predicted_node,
        "true_node": true_node,
        "exact_node": predicted_node == true_node,
        "distance_m": node_distance_wntr(network, predicted_node, true_node),
        "true_node_rank": rank,
        "candidate_set": ranked_nodes[: int(candidate_set_size)],
        "candidate_contains_truth": rank <= int(candidate_set_size),
        "candidate_set_calibrated": False,
    }
