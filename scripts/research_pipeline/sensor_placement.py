"""Sensor-placement sweep helpers for research analysis runs."""

from __future__ import annotations

import os
import re
from pathlib import Path

os.environ.setdefault("MPLCONFIGDIR", "/tmp/p4p-matplotlib-cache")
os.environ.setdefault("XDG_CACHE_HOME", "/tmp/p4p-cache")

import matplotlib.pyplot as plt
import networkx as nx
import numpy as np
import pandas as pd
from metrics.ambiguity import ambiguity_metrics_for_predictions

from research_pipeline.common import compute_or_load_full_sensitivity
from research_pipeline.pilot_objectives import (
    averaged_coherence_statistics,
    averaged_logdet_information,
    averaged_signature_energy,
    averaged_soft_min_separation,
    default_separation_scale,
)
from research_pipeline.research_analysis import (
    column_metrics,
    ensure_output_dir,
    load_network_graph,
    load_scenario_arrays,
    read_json_optional,
    sensor_nodes_from_metadata_or_network,
    singular_diagnostics,
    solve_lasso,
    solve_nnls_batch,
    solve_pinv,
    solve_positive_ridge,
    solve_ridge,
    solve_truncated_svd,
    solver_metadata_from_name,
)

NODE56_AMBIGUITY_FAMILY = (43, 17, 10, 21, 19, 58, 8, 55, 35)
FIXED_SOURCE_REFERENCE_NODE = 0
CURRENT_REFERENCE_PLACEMENTS = {"current"}
DEPLOYABLE_GENERATED_PLACEMENTS = {
    "random",
    "degree",
    "greedy_condition",
    "greedy_rank",
    "spread",
    "topology_spread",
    # Rejection-pilot design objectives. All four are design-time only: they use
    # the nominal model and the candidate masks, never the true leak locations,
    # so they are deployable rather than oracle strategies.
    "min_mean_coherence",
    "min_max_coherence",
    "d_optimal",
    "nearest_competitor",
}
DIAGNOSTIC_AMBIGUITY_PLACEMENTS = {"ambiguity", "ambiguity_node56", "node56_ambiguity"}
ORACLE_DIAGNOSTIC_PLACEMENTS = {"ambiguity_family_cover", "node56_family_cover"}


def sensor_placement_candidates(full_count: int, fixed_reference_node: int = FIXED_SOURCE_REFERENCE_NODE) -> list[int]:
    """Candidate sensor rows, excluding the fixed source/reference node."""
    return [node for node in range(max(0, int(full_count))) if node != int(fixed_reference_node)]


def eligible_sensor_candidates(candidates: list[int], fixed_reference_node: int = FIXED_SOURCE_REFERENCE_NODE) -> list[int]:
    """Normalize an explicit candidate list while preserving the node-0 exclusion policy."""
    seen: set[int] = set()
    out: list[int] = []
    for node in candidates:
        node = int(node)
        if node == int(fixed_reference_node) or node in seen:
            continue
        seen.add(node)
        out.append(node)
    return out


def placement_evidence_class(placement: str) -> str:
    """Classify placement rows so deployable and diagnostic evidence are not mixed."""
    name = str(placement).strip().lower()
    if name in CURRENT_REFERENCE_PLACEMENTS:
        return "current_reference"
    if name in DEPLOYABLE_GENERATED_PLACEMENTS:
        return "deployable_generated"
    if name in DIAGNOSTIC_AMBIGUITY_PLACEMENTS or re.fullmatch(r"ambiguity_node\d+", name) or re.fullmatch(r"node\d+_ambiguity", name):
        return "diagnostic_ambiguity_targeted"
    if name in ORACLE_DIAGNOSTIC_PLACEMENTS:
        return "diagnostic_oracle"
    return "unknown"


def placement_ambiguity_target(placement: str, default: int = 56) -> int:
    """Extract a target node from diagnostic placement names such as ambiguity_node56."""
    name = str(placement).strip().lower()
    match = re.fullmatch(r"ambiguity_node(\d+)", name)
    if not match:
        match = re.fullmatch(r"node(\d+)_ambiguity", name)
    return int(match.group(1)) if match else int(default)


def condition_score(A: np.ndarray) -> tuple[int, float, float]:
    s = np.linalg.svd(A, compute_uv=False)
    rank = int(np.linalg.matrix_rank(A))
    smallest = float(s[-1]) if s.size else 0.0
    cond = float(s[0] / s[-1]) if s.size and s[-1] > 1e-15 else float("inf")
    return rank, smallest, cond


def energy_rank(cumulative_energy: np.ndarray, threshold: float) -> int:
    if cumulative_energy.size == 0:
        return 0
    return int(np.searchsorted(cumulative_energy, float(threshold)) + 1)


def choose_greedy(A_all: np.ndarray, candidates: list[int], count: int, mode: str) -> list[int]:
    selected: list[int] = []
    remaining = eligible_sensor_candidates(candidates)
    count = max(0, min(int(count), len(remaining)))
    while len(selected) < count and remaining:
        best_node = None
        best_key = None
        for node in remaining:
            trial = selected + [node]
            rank, smallest, cond = condition_score(A_all[trial, :])
            key = (rank, smallest, -cond, -node) if mode == "greedy_rank" else (smallest, rank, -cond, -node)
            if best_key is None or key > best_key:
                best_key = key
                best_node = node
        if best_node is None:
            break
        selected.append(int(best_node))
        remaining.remove(int(best_node))
    return sorted(selected)


# --- Rejection-pilot design objectives ---------------------------------------
#
# The four strategies below share one greedy forward-selection loop and differ
# only in their scoring key. Every one of them is evaluated across the whole
# six-state design partition (see research_pipeline.pilot_objectives): selecting
# on a single hydraulic state would tune the layout to one operating point and
# would not support any claim about the objective in general.


def _as_state_list(A_states) -> list[np.ndarray]:
    """Accept either one design-state matrix or a sequence of them."""
    if isinstance(A_states, np.ndarray):
        return [np.asarray(A_states, dtype=float)]
    states = [np.asarray(state, dtype=float) for state in A_states]
    if not states:
        raise ValueError("at least one design state is required")
    return states


def _greedy_forward_selection(candidates: list[int], count: int, score_key) -> list[int]:
    """Greedy forward selection shared by the pilot objectives.

    ``score_key(trial_selection, node)`` returns a tuple in which larger is
    better. Node 0 is filtered by ``eligible_sensor_candidates`` before the loop
    starts, so no objective can select the fixed source/reference node.
    """
    selected: list[int] = []
    remaining = eligible_sensor_candidates(candidates)
    count = max(0, min(int(count), len(remaining)))
    while len(selected) < count and remaining:
        best_node = None
        best_key = None
        for node in remaining:
            key = score_key(selected + [node], node)
            if best_key is None or key > best_key:
                best_key = key
                best_node = node
        if best_node is None:
            break
        selected.append(int(best_node))
        remaining.remove(int(best_node))
    return sorted(selected)


def _coherence_score_key(states: list[np.ndarray], noise_covariance, leak_columns, statistic: str):
    """Lexicographic key for the two coherence objectives (larger is better).

    Unobservable candidate columns are penalised ahead of coherence itself.
    Without that term, blinding a candidate entirely would remove it from the
    coherence average and register as an improvement, which would make the
    objective actively prefer worse placements. Signature energy breaks the exact
    tie at one sensor, where every pair of one-dimensional signatures has
    coherence 1 and the coherence term carries no information at all.
    """

    def score_key(trial: list[int], node: int) -> tuple:
        stats = averaged_coherence_statistics(states, trial, noise_covariance, leak_columns)
        value = float(stats[statistic])
        if not np.isfinite(value):
            value = float("inf")
        energy = averaged_signature_energy(states, trial, noise_covariance, leak_columns)
        return (-int(stats["n_unobservable_columns"]), -value, energy, -int(node))

    return score_key


def choose_min_mean_coherence(
    A_states,
    candidates: list[int],
    count: int,
    noise_covariance,
    leak_columns: list[int] | None = None,
) -> list[int]:
    """Greedily minimise mean absolute coherence across the design partition.

    This is the objective the earlier plan called "mutual coherence"; it is
    renamed here because the textbook mutual coherence is the *maximum* pairwise
    value, implemented separately as :func:`choose_min_max_coherence`. A mean can
    look healthy while a single pair of candidates remains inseparable, so the
    two are tracked as distinct methods rather than one.
    """
    states = _as_state_list(A_states)
    key = _coherence_score_key(states, noise_covariance, leak_columns, "mean_absolute_coherence")
    return _greedy_forward_selection(candidates, count, key)


def choose_min_max_coherence(
    A_states,
    candidates: list[int],
    count: int,
    noise_covariance,
    leak_columns: list[int] | None = None,
) -> list[int]:
    """Greedily minimise the worst pairwise coherence (textbook mutual coherence)."""
    states = _as_state_list(A_states)
    key = _coherence_score_key(states, noise_covariance, leak_columns, "max_pairwise_coherence")
    return _greedy_forward_selection(candidates, count, key)


def choose_d_optimal(
    A_states,
    candidates: list[int],
    count: int,
    noise_covariance,
    prior_variance,
    leak_columns: list[int] | None = None,
) -> list[int]:
    """Greedily maximise the six-state averaged log-det information objective.

    Literal D-optimality maximises ``det(A^T A)`` over the candidate space, which
    is identically zero here because the pilot budgets 12 sensors against 44 leak
    candidates. The regularised form in
    ``pilot_objectives.averaged_logdet_information`` is finite for every subset and
    is the standard Gaussian mutual-information objective, so greedy forward
    selection carries the usual near-optimality argument for a monotone
    submodular objective.
    """
    states = _as_state_list(A_states)

    def score_key(trial: list[int], node: int) -> tuple:
        score = averaged_logdet_information(states, trial, noise_covariance, prior_variance, leak_columns)
        return (score, -int(node))

    return _greedy_forward_selection(candidates, count, score_key)


def choose_nearest_competitor(
    A_states,
    candidates: list[int],
    count: int,
    noise_covariance,
    tau: float,
    leak_columns: list[int] | None = None,
    separation_scale: float | None = None,
) -> list[int]:
    """Greedily maximise the soft-min amplitude-adjusted nearest-competitor separation.

    Each candidate's score is its distance to the competitor it is easiest to
    confuse with, after optimising over the competitor's amplitude; the soft-min
    aggregates those per-candidate scores so the objective improves the whole
    weak tail rather than only the single worst candidate.

    ``separation_scale`` defaults to the placement-independent reference from
    :func:`pilot_objectives.default_separation_scale`. Supplying ``1.0`` instead
    leaves the whitened separations in raw ``(signal / noise)^2`` units, where they
    are of order ``1e14`` and every practical ``tau`` collapses to a hard minimum.
    """
    states = _as_state_list(A_states)
    eligible = eligible_sensor_candidates(candidates)
    if separation_scale is None:
        separation_scale = default_separation_scale(states, eligible, noise_covariance, leak_columns)

    def score_key(trial: list[int], node: int) -> tuple:
        score = averaged_soft_min_separation(states, trial, noise_covariance, tau, leak_columns, separation_scale)
        return (score, -int(node))

    return _greedy_forward_selection(candidates, count, score_key)


def choose_spread(graph: nx.Graph, candidates: list[int], count: int, seed: int) -> list[int]:
    """Farthest-first topology spread with degree as a tie-breaker."""
    candidates = eligible_sensor_candidates(candidates)
    count = max(0, min(int(count), len(candidates)))
    if count == 0 or not candidates:
        return []
    if count >= len(candidates):
        return sorted(candidates)
    rng = np.random.default_rng(seed + count * 997)
    degree = dict(graph.degree())
    selected = [max(candidates, key=lambda node: (degree.get(node, 0), -node))]
    while len(selected) < count:
        best_node = None
        best_key = None
        for node in candidates:
            if node in selected:
                continue
            distances = []
            for sensor in selected:
                try:
                    distances.append(nx.shortest_path_length(graph, node, sensor))
                except nx.NetworkXNoPath:
                    distances.append(len(candidates))
            key = (min(distances), degree.get(node, 0), float(rng.normal(0.0, 1e-7)), -node)
            if best_key is None or key > best_key:
                best_key = key
                best_node = node
        if best_node is None:
            break
        selected.append(int(best_node))
    return sorted(selected)


def choose_random(candidates: list[int], count: int, rng: np.random.Generator) -> list[int]:
    """Random generated placement that always excludes the fixed source/reference node."""
    candidates = eligible_sensor_candidates(candidates)
    count = max(0, min(int(count), len(candidates)))
    if count == 0:
        return []
    return sorted(rng.choice(candidates, size=count, replace=False).astype(int).tolist())


def choose_degree(graph: nx.Graph, candidates: list[int], count: int) -> list[int]:
    """Highest-degree generated placement with the source/reference node excluded."""
    candidates = set(eligible_sensor_candidates(candidates))
    count = max(0, min(int(count), len(candidates)))
    degree_sorted = [int(node) for node, _ in sorted(graph.degree(), key=lambda item: (item[1], -item[0]), reverse=True) if int(node) in candidates]
    return sorted(degree_sorted[:count])


def node56_family_from_text(text: str, available_nodes: list[int]) -> list[int]:
    available = set(int(node) for node in available_nodes)
    out = []
    for item in str(text).split(","):
        item = item.strip()
        if not item:
            continue
        node = int(item)
        if node in available and node != 56:
            out.append(node)
    return list(dict.fromkeys(out))


def ambiguity_score(A: np.ndarray, node56_family: list[int], target: int = 56) -> dict[str, float]:
    if target >= A.shape[1] or not node56_family:
        return {"max_abs_corr": float("nan"), "mean_abs_corr": float("nan"), "min_signed_distance": float("nan")}
    _, corr = column_metrics(A)
    valid_family = [node for node in node56_family if node < A.shape[1]]
    if not valid_family:
        return {"max_abs_corr": float("nan"), "mean_abs_corr": float("nan"), "min_signed_distance": float("nan")}
    vals = np.asarray([abs(float(corr[target, node])) for node in valid_family], dtype=float)
    target_col = A[:, target]
    signed_distances = []
    for node in valid_family:
        fam_col = A[:, node]
        signed_distances.append(min(float(np.linalg.norm(target_col - fam_col)), float(np.linalg.norm(target_col + fam_col))))
    return {
        "max_abs_corr": float(np.max(vals)),
        "mean_abs_corr": float(np.mean(vals)),
        "min_signed_distance": float(np.min(signed_distances)),
    }


def choose_ambiguity_reduction(A_all: np.ndarray, candidates: list[int], count: int, node56_family: list[int], target: int = 56) -> list[int]:
    """Greedily select sensors that separate node 56 from its high-correlation family."""
    candidates = eligible_sensor_candidates(candidates)
    count = max(0, min(int(count), len(candidates)))
    if count == 0:
        return []
    if target >= A_all.shape[1] or not node56_family:
        return choose_greedy(A_all, candidates, count, "greedy_condition")
    selected: list[int] = []
    remaining = list(candidates)
    while len(selected) < count and remaining:
        best_node = None
        best_key = None
        for node in remaining:
            trial = selected + [node]
            A = A_all[trial, :]
            diag = singular_diagnostics(A)
            score = ambiguity_score(A, node56_family, target)
            s = np.linalg.svd(A, compute_uv=False)
            smallest = float(s[-1]) if s.size else 0.0
            cond = float(diag["condition_number"])
            cond_key = -np.log10(cond) if np.isfinite(cond) and cond > 0 else -20.0
            key = (
                float(score["min_signed_distance"]),
                -float(score["max_abs_corr"]) if np.isfinite(score["max_abs_corr"]) else -1.0,
                float(diag["effective_rank"]),
                int(diag["rank"]),
                smallest,
                cond_key,
                -node,
            )
            if best_key is None or key > best_key:
                best_key = key
                best_node = node
        if best_node is None:
            break
        selected.append(int(best_node))
        remaining.remove(int(best_node))
    return sorted(selected)


def choose_ambiguity_family_cover(graph: nx.Graph, candidates: list[int], count: int, node56_family: list[int], target: int = 56, seed: int = 42) -> list[int]:
    """Place sensors directly on the known ambiguity family, then fill by topology spread."""
    candidates = eligible_sensor_candidates(candidates)
    count = max(0, min(int(count), len(candidates)))
    if count == 0:
        return []
    selected = []
    if target in candidates:
        selected.append(int(target))
    for node in node56_family:
        if node in candidates and node not in selected:
            selected.append(int(node))
        if len(selected) >= count:
            return sorted(selected[:count])
    if len(selected) >= count:
        return sorted(selected[:count])
    remaining = [node for node in candidates if node not in selected]
    fill = choose_spread(graph, remaining, min(len(remaining), count - len(selected)), seed)
    return sorted((selected + fill)[:count])


def parse_sensor_counts_for_sweep(text: str, full_count: int, current_count: int | None) -> list[int]:
    full_count = max(0, int(full_count))
    if full_count == 0:
        return []
    counts = []
    for item in str(text).split(","):
        value = item.strip().lower()
        if not value:
            continue
        if value == "all":
            counts.append(full_count)
        elif value == "current":
            if current_count:
                counts.append(int(current_count))
        else:
            counts.append(int(value))
    return sorted(set(min(max(1, count), full_count) for count in counts))


def solve_sensor_model(A: np.ndarray, y: np.ndarray, model: str, ridge_alpha: float, lasso_alpha: float) -> np.ndarray:
    model = model.strip().lower()
    if model == "nnls":
        return solve_nnls_batch(A, y)
    if model in {"positive_ridge", "ridge_positive"}:
        return solve_positive_ridge(A, y, ridge_alpha)
    if model == "ridge":
        return solve_ridge(A, y, ridge_alpha, True)
    if model == "lasso":
        return solve_lasso(A, y, lasso_alpha, True)
    if model == "ols_pinv_raw":
        return solve_pinv(A, y)
    if model == "ols_pinv_clipped":
        return np.clip(solve_pinv(A, y), 0.0, None)
    if model.startswith("tsvd_k") and model.endswith("_clipped"):
        rank_text = model.replace("tsvd_k", "", 1).split("_", 1)[0]
        rank = int(rank_text)
        return np.clip(solve_truncated_svd(A, y, rank), 0.0, None)
    raise ValueError(f"Unknown sensor model: {model}")


def top_nodes(pred: np.ndarray, node_ids: list[int], k: int) -> list[int]:
    idx = np.argsort(-np.abs(pred))[: max(1, min(int(k), len(pred)))]
    return [int(node_ids[i]) for i in idx]


def true_nodes_from_row(truth: np.ndarray, node_ids: list[int]) -> list[int]:
    return [int(node_ids[i]) for i in np.where(truth > 1e-8)[0]]


def nearest_graph_error(graph: nx.Graph, true_nodes: list[int], pred_nodes: list[int]) -> float:
    if not true_nodes or not pred_nodes:
        return float("nan")
    vals = []
    for true_node in true_nodes:
        distances = []
        for pred_node in pred_nodes:
            try:
                distances.append(nx.shortest_path_length(graph, true_node, pred_node))
            except nx.NetworkXNoPath:
                distances.append(float("inf"))
        finite = [d for d in distances if np.isfinite(d)]
        vals.append(min(finite) if finite else float("inf"))
    return float(np.mean(vals))


def nearest_sensor_hops(graph: nx.Graph, sensors: list[int]) -> dict[int, float]:
    distances: dict[int, float] = {}
    for node in graph.nodes:
        vals = []
        for sensor in sensors:
            try:
                vals.append(nx.shortest_path_length(graph, int(node), int(sensor)))
            except nx.NetworkXNoPath:
                vals.append(float("inf"))
        finite = [v for v in vals if np.isfinite(v)]
        distances[int(node)] = float(min(finite)) if finite else float("inf")
    return distances


def safe_corr(x: list[float], y: list[float], method: str = "pearson") -> float:
    if len(x) < 2 or len(y) < 2:
        return float("nan")
    frame = pd.DataFrame({"x": x, "y": y}).replace([np.inf, -np.inf], np.nan).dropna()
    if len(frame) < 2 or frame["x"].nunique() < 2 or frame["y"].nunique() < 2:
        return float("nan")
    return float(frame["x"].corr(frame["y"], method=method))


def placement_matrix_metrics(A: np.ndarray, node_ids: list[int], node56_family: list[int]) -> dict[str, object]:
    diag = singular_diagnostics(A)
    norms, corr = column_metrics(A)
    abs_upper = np.abs(corr[np.triu_indices_from(corr, k=1)]) if corr.shape[0] > 1 else np.array([])
    max_corr = float(np.max(abs_upper)) if abs_upper.size else 0.0
    mean_corr = float(np.mean(abs_upper)) if abs_upper.size else 0.0
    node56 = {}
    if 56 in node_ids:
        idx56 = node_ids.index(56)
        abs_corr = np.abs(corr[idx56, :]).copy()
        abs_corr[idx56] = -np.inf
        top_idx = int(np.argmax(abs_corr))
        node56_family_idx = [node_ids.index(node) for node in node56_family if node in node_ids]
        family_vals = np.asarray([abs(float(corr[idx56, idx])) for idx in node56_family_idx], dtype=float)
        node56 = {
            "node56_max_abs_corr": float(np.max(abs_corr[np.isfinite(abs_corr)])) if np.any(np.isfinite(abs_corr)) else float("nan"),
            "node56_most_correlated_node": int(node_ids[top_idx]) if np.isfinite(abs_corr[top_idx]) else -1,
            "node56_family_max_abs_corr": float(np.max(family_vals)) if family_vals.size else float("nan"),
            "node56_family_mean_abs_corr": float(np.mean(family_vals)) if family_vals.size else float("nan"),
        }
    else:
        node56 = {
            "node56_max_abs_corr": float("nan"),
            "node56_most_correlated_node": -1,
            "node56_family_max_abs_corr": float("nan"),
            "node56_family_mean_abs_corr": float("nan"),
        }
    return {
        "rank": int(diag["rank"]),
        "nullity": int(A.shape[1] - int(diag["rank"])),
        "effective_rank": float(diag["effective_rank"]),
        "condition_number": float(diag["condition_number"]),
        "energy_rank_90": energy_rank(np.asarray(diag["cumulative_energy"]), 0.90),
        "energy_rank_95": energy_rank(np.asarray(diag["cumulative_energy"]), 0.95),
        "energy_rank_99": energy_rank(np.asarray(diag["cumulative_energy"]), 0.99),
        "singular_value_1": float(diag["singular_values"][0]) if len(diag["singular_values"]) else 0.0,
        "singular_value_last": float(diag["singular_values"][-1]) if len(diag["singular_values"]) else 0.0,
        "max_abs_column_correlation": max_corr,
        "mean_abs_column_correlation": mean_corr,
        "median_column_norm": float(np.median(norms)) if norms.size else 0.0,
        **node56,
    }


def model_localisation_metrics(
    graph: nx.Graph,
    A: np.ndarray,
    y: np.ndarray,
    x_test: np.ndarray,
    node_ids: list[int],
    sensors: list[int],
    model: str,
    ridge_alpha: float,
    lasso_alpha: float,
    node56_family: list[int],
) -> dict[str, object]:
    pred = solve_sensor_model(A, y, model, ridge_alpha, lasso_alpha)
    if pred.ndim == 1:
        pred = pred.reshape(1, -1)
    true_sets = []
    sample_errors = []
    sample_nearest_sensor = []
    event_sensor_hops = []
    event_errors = []
    top1_hits = []
    top3_hits = []
    top5_hits = []
    top3_all_hits = []
    top1_nodes = []
    node56_top1_count = 0
    node56_family_top1_56_count = 0
    node56_family_top1_nodes = []
    node56_family_sample_count = 0
    sensor_hops = nearest_sensor_hops(graph, sensors)
    family = set(node56_family)
    for truth, row in zip(x_test, pred):
        true_nodes = true_nodes_from_row(truth, node_ids)
        true_set = set(true_nodes)
        true_sets.append(true_set)
        leak_count = max(1, len(true_nodes))
        pred_top1 = top_nodes(row, node_ids, 1)
        pred_top3 = top_nodes(row, node_ids, 3)
        pred_top5 = top_nodes(row, node_ids, 5)
        pred_topm = top_nodes(row, node_ids, leak_count)
        top1_nodes.append(pred_top1[0] if pred_top1 else -1)
        if pred_top1 and pred_top1[0] == 56:
            node56_top1_count += 1
        graph_error = nearest_graph_error(graph, true_nodes, pred_topm)
        sample_errors.append(graph_error)
        sample_nearest_sensor.append(float(np.mean([sensor_hops.get(node, float("inf")) for node in true_nodes])) if true_nodes else float("nan"))
        top1_hits.append(int(bool(true_set & set(pred_top1))) if true_set else 0)
        top3_hits.append(int(bool(true_set & set(pred_top3))) if true_set else 0)
        top5_hits.append(int(bool(true_set & set(pred_top5))) if true_set else 0)
        top3_all_hits.append(int(true_set.issubset(set(pred_top3))) if true_set else 0)
        if true_set & family:
            node56_family_sample_count += 1
            node56_family_top1_nodes.extend(pred_top1)
            if pred_top1 and pred_top1[0] == 56:
                node56_family_top1_56_count += 1
        for true_node in true_nodes:
            event_sensor_hops.append(sensor_hops.get(true_node, float("inf")))
            event_errors.append(nearest_graph_error(graph, [true_node], pred_topm))
    residuals = pred @ A.T - y
    ambiguity = ambiguity_metrics_for_predictions(x_test, pred, A)
    solver_alpha = ridge_alpha if "ridge" in model else lasso_alpha if "lasso" in model else None
    solver_metadata = solver_metadata_from_name(model, solver_alpha)
    top1_counts = pd.Series(top1_nodes).value_counts() if top1_nodes else pd.Series(dtype=int)
    family_top1_counts = pd.Series(node56_family_top1_nodes).value_counts() if node56_family_top1_nodes else pd.Series(dtype=int)
    return {
        "model": model,
        **solver_metadata,
        "mean_graph_localisation_error": float(np.nanmean(sample_errors)),
        "median_graph_localisation_error": float(np.nanmedian(sample_errors)),
        "top1_any_hit_rate": float(np.mean(top1_hits)) if top1_hits else 0.0,
        "top3_any_hit_rate": float(np.mean(top3_hits)) if top3_hits else 0.0,
        "top5_any_hit_rate": float(np.mean(top5_hits)) if top5_hits else 0.0,
        "top3_all_hit_rate": float(np.mean(top3_all_hits)) if top3_all_hits else 0.0,
        "mean_residual_norm": float(np.mean(np.linalg.norm(residuals, axis=1))),
        "median_residual_norm": float(np.median(np.linalg.norm(residuals, axis=1))),
        "mean_prediction_sparsity": float(np.mean(np.sum(np.abs(pred) > 1e-8, axis=1))),
        "ambiguity_top1": float(ambiguity["ambiguity_top1"]),
        "ambiguity_top3": float(ambiguity["ambiguity_top3"]),
        "ambiguity_top5": float(ambiguity["ambiguity_top5"]),
        "best_signature_corr": float(ambiguity["mean_best_signature_corr"]),
        "true_ambiguity_family_size": float(ambiguity["mean_true_ambiguity_family_size"]),
        "predicted_same_ambiguity_family": float(ambiguity["ambiguity_top1"]),
        "nearest_sensor_distance_error_pearson": safe_corr(sample_nearest_sensor, sample_errors, "pearson"),
        "nearest_sensor_distance_error_spearman": safe_corr(event_sensor_hops, event_errors, "spearman"),
        "node56_top1_count": int(node56_top1_count),
        "node56_family_sample_count": int(node56_family_sample_count),
        "node56_family_top1_56_count": int(node56_family_top1_56_count),
        "node56_family_top1_56_rate": float(node56_family_top1_56_count / node56_family_sample_count) if node56_family_sample_count else float("nan"),
        "top1_attractor_node": int(top1_counts.index[0]) if len(top1_counts) else -1,
        "top1_attractor_count": int(top1_counts.iloc[0]) if len(top1_counts) else 0,
        "node56_family_top1_attractor_node": int(family_top1_counts.index[0]) if len(family_top1_counts) else -1,
        "node56_family_top1_attractor_count": int(family_top1_counts.iloc[0]) if len(family_top1_counts) else 0,
    }


def write_sensor_report(out: Path, summary: pd.DataFrame, aggregate: pd.DataFrame, current_diff: float | None, node56_family: list[int]) -> None:
    report_aggregate = aggregate[aggregate["measurement_mode"] == "clean"].copy() if "measurement_mode" in aggregate.columns else aggregate.copy()
    if report_aggregate.empty:
        report_aggregate = aggregate.copy()
    metric_order = ["mean_graph_localisation_error", "top3_any_hit_rate", "condition_number"]
    nnls = report_aggregate[report_aggregate["model"] == "nnls"].sort_values(metric_order, ascending=[True, False, True])
    best_nnls = nnls.iloc[0] if not nnls.empty else None
    if "placement_evidence_class" in report_aggregate.columns:
        deployable_aggregate = report_aggregate[report_aggregate["placement_evidence_class"] == "deployable_generated"].copy()
        diagnostic_aggregate = report_aggregate[report_aggregate["placement_evidence_class"].astype(str).str.startswith("diagnostic_")].copy()
    else:
        deployable_aggregate = report_aggregate.copy()
        diagnostic_aggregate = report_aggregate.iloc[0:0].copy()
    deployable_nnls = deployable_aggregate[deployable_aggregate["model"] == "nnls"].sort_values(metric_order, ascending=[True, False, True])
    diagnostic_nnls = diagnostic_aggregate[diagnostic_aggregate["model"] == "nnls"].sort_values(metric_order, ascending=[True, False, True])
    best_deployable_nnls = deployable_nnls.iloc[0] if not deployable_nnls.empty else None
    best_diagnostic_nnls = diagnostic_nnls.iloc[0] if not diagnostic_nnls.empty else None
    current_nnls = report_aggregate[(report_aggregate["placement"] == "current") & (report_aggregate["model"] == "nnls")]
    current_best = report_aggregate[report_aggregate["placement"] == "current"].sort_values(metric_order, ascending=[True, False, True]).head(1)
    best_overall = report_aggregate.sort_values(metric_order, ascending=[True, False, True]).head(1)
    best_deployable_overall = deployable_aggregate.sort_values(metric_order, ascending=[True, False, True]).head(1)
    current_noisy = aggregate[(aggregate["placement"] == "current") & (aggregate["model"] == "nnls") & (aggregate.get("measurement_mode", "") == "scenario_noisy")]
    lines = [
        "# Sensor Placement Sweep",
        "",
        "This sweep reuses the scenario leak vectors and recomputes ideal clean measurements from the all-node sensitivity matrix for each sensor placement. Optional `scenario_noisy` rows are included only for the current placement because alternative sensor layouts do not have observed test CSV measurements.",
        "",
        "## Scope",
        "",
        "- Primary dataset: current scenario passed to the runner.",
        "- Current placement is compared with random, degree, greedy-rank, greedy-conditioning, topology-spread, and node-56 ambiguity-reduction placements when requested.",
        "- Generated placement candidates exclude node 0, the fixed source/reference node; current placements are evaluated as-is and explicitly flagged if they include it.",
        "- Placement rows are labelled as `current_reference`, `deployable_generated`, `diagnostic_ambiguity_targeted`, or `diagnostic_oracle`; oracle rows such as `ambiguity_family_cover` are not deployment evidence.",
        "- Graph localisation error and top-k hit rates are computed on the same test leak samples.",
        "- The headline comparison below uses `measurement_mode=clean` unless only another mode is available.",
        "",
        "## Key Result",
        "",
    ]
    if best_nnls is not None:
        lines.append(
            f"Best NNLS placement by mean graph error across all labelled rows: `{best_nnls['placement']}` (`{best_nnls.get('placement_evidence_class', 'unlabelled')}`) with mean graph error `{best_nnls['mean_graph_localisation_error']:.2f}`, top-3 any-hit `{best_nnls['top3_any_hit_rate']:.2f}`, effective rank `{best_nnls['effective_rank']:.2f}`, and condition number `{best_nnls['condition_number']:.3g}`."
        )
    if best_deployable_nnls is not None:
        lines.append(
            f"Best deployable-generated NNLS row: `{best_deployable_nnls['placement']}` with mean graph error `{best_deployable_nnls['mean_graph_localisation_error']:.2f}`, top-3 any-hit `{best_deployable_nnls['top3_any_hit_rate']:.2f}`, effective rank `{best_deployable_nnls['effective_rank']:.2f}`, and condition number `{best_deployable_nnls['condition_number']:.3g}`."
        )
    if best_diagnostic_nnls is not None:
        lines.append(
            f"Best diagnostic/oracle NNLS row: `{best_diagnostic_nnls['placement']}` (`{best_diagnostic_nnls.get('placement_evidence_class', 'diagnostic')}`) with mean graph error `{best_diagnostic_nnls['mean_graph_localisation_error']:.2f}` and top-3 any-hit `{best_diagnostic_nnls['top3_any_hit_rate']:.2f}`; this row is not deployable evidence."
        )
    if not best_overall.empty:
        row = best_overall.iloc[0]
        lines.append(
            f"Best overall placement/solver row: `{row['placement']}` (`{row.get('placement_evidence_class', 'unlabelled')}`) + `{row['model']}` with mean graph error `{row['mean_graph_localisation_error']:.2f}` and top-3 any-hit `{row['top3_any_hit_rate']:.2f}`."
        )
    if not current_nnls.empty and best_nnls is not None:
        cur = current_nnls.iloc[0]
        all_labelled_gain = float(cur["mean_graph_localisation_error"] - best_nnls["mean_graph_localisation_error"])
        lines.append(
            f"Current NNLS placement has mean graph error `{cur['mean_graph_localisation_error']:.2f}` and top-3 any-hit `{cur['top3_any_hit_rate']:.2f}`; the best all-labelled NNLS row changes mean graph error by `{all_labelled_gain:.2f}` hops."
        )
        if best_deployable_nnls is not None:
            deployable_gain = float(cur["mean_graph_localisation_error"] - best_deployable_nnls["mean_graph_localisation_error"])
            lines.append(
                f"Against deployable-generated NNLS rows only, the change from current NNLS is `{deployable_gain:.2f}` hops."
            )
    if not current_noisy.empty:
        noisy = current_noisy.iloc[0]
        lines.append(
            f"Current placement with actual scenario noisy measurements has NNLS mean graph error `{noisy['mean_graph_localisation_error']:.2f}` and top-3 any-hit `{noisy['top3_any_hit_rate']:.2f}`."
        )
    if not current_best.empty and best_overall is not None and not best_overall.empty:
        cur_best = current_best.iloc[0]
        all_best = best_overall.iloc[0]
        solver_gain = float(current_nnls.iloc[0]["mean_graph_localisation_error"] - cur_best["mean_graph_localisation_error"]) if not current_nnls.empty else float("nan")
        deployable_plus_solver_gain = (
            float(current_nnls.iloc[0]["mean_graph_localisation_error"] - best_deployable_overall.iloc[0]["mean_graph_localisation_error"])
            if not current_nnls.empty and not best_deployable_overall.empty
            else float("nan")
        )
        lines.append(
            f"Within the current placement, the best solver is `{cur_best['model']}` with mean graph error `{cur_best['mean_graph_localisation_error']:.2f}`. Solver-only gain from current NNLS is `{solver_gain:.2f}` hops; deployable placement-plus-solver gain is `{deployable_plus_solver_gain:.2f}` hops."
        )
        if str(all_best.get("placement_evidence_class", "")).startswith("diagnostic_"):
            all_labelled_plus_solver_gain = float(current_nnls.iloc[0]["mean_graph_localisation_error"] - all_best["mean_graph_localisation_error"]) if not current_nnls.empty else float("nan")
            lines.append(
                f"The all-labelled placement-plus-solver gain is `{all_labelled_plus_solver_gain:.2f}` hops, but that best row is `{all_best.get('placement_evidence_class', 'diagnostic')}` and should not be read as deployable evidence."
            )
        if np.isfinite(solver_gain) and np.isfinite(deployable_plus_solver_gain):
            if deployable_plus_solver_gain > solver_gain + 0.25:
                lines.append("Deployable placement changes are larger than solver-only changes for this sweep.")
            elif solver_gain > deployable_plus_solver_gain + 0.25:
                lines.append("Solver choice is larger than deployable placement changes for this sweep.")
            else:
                lines.append("Deployable placement and solver changes are comparable or both small in this sweep.")
    if current_diff is not None:
        lines.append(f"Current metadata sensor rows versus the recomputed all-node sensitivity cache differ by max absolute `A` entry `{current_diff:.3g}`.")
    if "includes_fixed_source_reference_node0" in aggregate.columns:
        node0_rows = aggregate[aggregate["includes_fixed_source_reference_node0"] > 0]
        if not node0_rows.empty:
            placements = ", ".join(sorted(set(str(v) for v in node0_rows["placement"])))
            lines.append(f"Rows using the fixed source/reference node 0 are flagged in the output tables; affected placements in this run: {placements}.")
    lines.extend(["", "## Node 56 Ambiguity", ""])
    if node56_family:
        lines.append("Tracked node-56 ambiguity family: " + ", ".join(map(str, node56_family)) + ".")
        lines.append(
            "Interpret this as a configured fixed-ID diagnostic unless the node-56 family has been re-derived for the current graph; on expanded graph sizes, matching node IDs do not by themselves prove the same physical ambiguity as the original n60 case."
        )
    current_clean = report_aggregate[(report_aggregate["placement"] == "current") & (report_aggregate["model"] == "nnls")]
    corr_rows = report_aggregate.sort_values(["node56_family_max_abs_corr", "mean_graph_localisation_error"], ascending=[True, True], na_position="last")
    if not current_clean.empty and not corr_rows.empty and np.isfinite(float(current_clean.iloc[0].get("node56_family_max_abs_corr", np.nan))):
        current_corr = float(current_clean.iloc[0]["node56_family_max_abs_corr"])
        best_corr_row = corr_rows.iloc[0]
        best_corr = float(best_corr_row["node56_family_max_abs_corr"])
        corr_delta = current_corr - best_corr
        if corr_delta > 1e-3:
            status = "reduced"
        elif corr_delta < -1e-3:
            status = "worse"
        else:
            status = "essentially unchanged"
        lines.append(
            f"Node-56-family max absolute correlation is `{current_corr:.6f}` for current clean NNLS and `{best_corr:.6f}` for the lowest-correlation clean row (`{best_corr_row['placement']}` + `{best_corr_row['model']}`), so the ambiguity is `{status}` by placement alone."
        )
        if int(best_corr_row.get("node56_family_top1_attractor_node", -1)) not in {-1, 56}:
            lines.append(
                f"The dominant node-56-family top-1 attractor in that row is node `{int(best_corr_row['node56_family_top1_attractor_node'])}`, so any improvement should be read as a shifted ambiguity unless graph error and top-k rates also improve."
            )
    node56_cols = [
        "placement",
        "model",
        "mean_graph_localisation_error",
        "node56_family_max_abs_corr",
        "node56_family_mean_abs_corr",
        "node56_family_top1_56_rate",
        "node56_family_top1_attractor_node",
        "node56_family_top1_attractor_count",
    ]
    node56_rows = report_aggregate[[c for c in node56_cols if c in report_aggregate.columns]].sort_values(
        ["node56_family_max_abs_corr", "mean_graph_localisation_error"],
        ascending=[True, True],
        na_position="last",
    ).head(8)
    if not node56_rows.empty:
        lines.append("")
        lines.append("Lowest node-56-family correlation rows:")
        for _, row in node56_rows.iterrows():
            lines.append(
                f"- `{row['placement']}` + `{row['model']}`: family max corr `{row['node56_family_max_abs_corr']:.6f}`, family top-1-to-56 rate `{row['node56_family_top1_56_rate']:.2f}`, attractor `{int(row['node56_family_top1_attractor_node'])}` count `{int(row['node56_family_top1_attractor_count'])}`."
            )
    lines.extend(
        [
            "",
            "Interpretation: if node-56-family max correlation drops but a different top-1 attractor appears, the ambiguity has shifted rather than disappeared. Treat lower correlation plus improved graph error/top-k rates as stronger evidence than residual reduction alone.",
            "",
            "## Output Tables",
            "",
            "- `sensor_sweep_summary.csv`: one row per placement/repeat/model.",
            "- `sensor_placement_strategy_summary.csv`: repeat-aggregated strategy summary.",
            "- `sensor_placement_singular_values.csv`: singular-value decay per placement/repeat.",
        ]
    )
    (out / "sensor_placement_report.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


def run_sensor(
    network: Path,
    scenario: Path,
    out: Path,
    seed: int,
    ridge_alpha: float,
    lasso_alpha: float,
    sensor_counts: str,
    placements_text: str,
    random_repeats: int,
    sensor_models_text: str = "nnls,ridge,tsvd_k8_clipped,ols_pinv_raw,ols_pinv_clipped",
    measurement_modes_text: str = "clean",
    node56_family_text: str = ",".join(map(str, NODE56_AMBIGUITY_FAMILY)),
) -> None:
    out = ensure_output_dir(out)
    network_raw, graph, _, _ = load_network_graph(network)
    scenario_A = np.load(scenario / "sensitivity_A.npy")
    metadata = read_json_optional(scenario / "metadata.json")
    epsilon = float(metadata.get("epsilon", 1e-4))
    A_all = compute_or_load_full_sensitivity(network, out / "cache", epsilon=epsilon)
    _, x_test, y_scenario, node_ids, _, _ = load_scenario_arrays(scenario / "test.csv", scenario_A, metadata)
    rng = np.random.default_rng(seed)
    dataset_name = network.parent.name
    current_sensors = sensor_nodes_from_metadata_or_network(metadata, network_raw)
    current_sensors = [int(node) for node in current_sensors if int(node) in graph.nodes]
    placements = [item.strip() for item in placements_text.split(",") if item.strip()]
    sensor_models = [item.strip().lower() for item in sensor_models_text.split(",") if item.strip()]
    measurement_modes = [item.strip().lower() for item in measurement_modes_text.split(",") if item.strip()]
    candidates = sensor_placement_candidates(A_all.shape[0])
    if not candidates:
        raise ValueError("No eligible sensor placement candidates after excluding node 0.")
    counts = parse_sensor_counts_for_sweep(sensor_counts, len(candidates), len(current_sensors) if current_sensors else None)
    if not counts:
        raise ValueError("No sensor counts selected for the sweep.")
    node56_family = node56_family_from_text(node56_family_text, node_ids)
    rows = []
    singular_rows = []
    current_diff: float | None = None
    if current_sensors and len(current_sensors) == scenario_A.shape[0]:
        try:
            current_diff = float(np.max(np.abs(A_all[current_sensors, :] - scenario_A)))
        except Exception:
            current_diff = None
    for count in counts:
        for placement in placements:
            repeats = random_repeats if placement == "random" else 1
            for repeat in range(repeats):
                if placement == "random":
                    sensors = choose_random(candidates, count, rng)
                elif placement == "current":
                    if len(current_sensors) != count:
                        continue
                    sensors = sorted(current_sensors)
                elif placement == "degree":
                    sensors = choose_degree(graph, candidates, count)
                elif placement in {"spread", "topology_spread"}:
                    sensors = choose_spread(graph, candidates, count, seed + repeat)
                elif placement in {"greedy_rank", "greedy_condition"}:
                    sensors = choose_greedy(A_all, candidates, count, placement)
                elif placement in {"ambiguity", "ambiguity_node56", "node56_ambiguity"} or re.fullmatch(r"ambiguity_node\d+", placement.lower()) or re.fullmatch(r"node\d+_ambiguity", placement.lower()):
                    target = placement_ambiguity_target(placement, default=56)
                    sensors = choose_ambiguity_reduction(A_all, candidates, count, node56_family, target=target)
                elif placement in {"ambiguity_family_cover", "node56_family_cover"}:
                    sensors = choose_ambiguity_family_cover(graph, candidates, count, node56_family, target=56, seed=seed + repeat)
                else:
                    raise ValueError(f"Unknown placement: {placement}")
                A = A_all[sensors, :]
                y_clean = x_test @ A.T
                matrix_metrics = placement_matrix_metrics(A, node_ids, node56_family)
                evidence_class = placement_evidence_class(placement)
                base_row = {
                    "dataset": dataset_name,
                    "seed": int(seed),
                    "sensor_count": count,
                    "placement": placement,
                    "repeat": repeat,
                    "sensor_nodes": ";".join(map(str, sensors)),
                    "evidence_class": evidence_class,
                    "placement_evidence_class": evidence_class,
                    "is_deployable_strategy": int(evidence_class == "deployable_generated"),
                    "is_diagnostic_strategy": int(evidence_class.startswith("diagnostic_")),
                    "is_oracle_diagnostic_strategy": int(evidence_class == "diagnostic_oracle"),
                    "eligible_sensor_candidate_count": int(len(candidates)),
                    "fixed_source_reference_node": int(FIXED_SOURCE_REFERENCE_NODE),
                    "includes_fixed_source_reference_node0": int(FIXED_SOURCE_REFERENCE_NODE in sensors),
                    "current_sensor_overlap_count": int(len(set(sensors) & set(current_sensors))) if current_sensors else 0,
                    **matrix_metrics,
                }
                s = np.linalg.svd(A, compute_uv=False)
                for i, value in enumerate(s, start=1):
                    singular_rows.append(
                        {
                            "dataset": dataset_name,
                            "seed": int(seed),
                            "sensor_count": count,
                            "placement": placement,
                            "repeat": repeat,
                            "evidence_class": evidence_class,
                            "singular_index": i,
                            "singular_value": float(value),
                            "relative_singular_value": float(value / (s[0] + 1e-30)) if s.size else 0.0,
                        }
                    )
                y_by_mode: dict[str, np.ndarray] = {}
                if "clean" in measurement_modes:
                    y_by_mode["clean"] = y_clean
                if "synthetic_noise" in measurement_modes:
                    noise_rng = np.random.default_rng(seed + 1000003 * count + 1009 * repeat + sum(sensors))
                    scale = np.maximum(np.std(y_clean, axis=1, keepdims=True), 1e-12)
                    y_by_mode["synthetic_noise"] = y_clean + noise_rng.normal(scale=float(metadata.get("noise_scale", 0.0)) * scale, size=y_clean.shape)
                if "scenario_noisy" in measurement_modes and placement == "current" and len(current_sensors) == count:
                    y_by_mode["scenario_noisy"] = y_scenario
                for measurement_mode, y in y_by_mode.items():
                    for model in sensor_models:
                        model_metrics = model_localisation_metrics(
                            graph=graph,
                            A=A,
                            y=y,
                            x_test=x_test,
                            node_ids=node_ids,
                            sensors=sensors,
                            model=model,
                            ridge_alpha=ridge_alpha,
                            lasso_alpha=lasso_alpha,
                            node56_family=node56_family,
                        )
                        rows.append({**base_row, "measurement_mode": measurement_mode, **model_metrics})
    df = pd.DataFrame(rows)
    if df.empty:
        raise RuntimeError("Sensor sweep produced no rows; check placement names, counts, and measurement modes.")
    df.to_csv(out / "sensor_sweep_summary.csv", index=False)
    singular_df = pd.DataFrame(singular_rows)
    singular_df.to_csv(out / "sensor_placement_singular_values.csv", index=False)
    agg_cols = [
        "rank",
        "nullity",
        "effective_rank",
        "condition_number",
        "energy_rank_90",
        "energy_rank_95",
        "energy_rank_99",
        "max_abs_column_correlation",
        "mean_abs_column_correlation",
        "node56_family_max_abs_corr",
        "node56_family_mean_abs_corr",
        "alpha",
        "post_hoc_clipping",
        "true_nonnegative_constraint",
        "mean_graph_localisation_error",
        "median_graph_localisation_error",
        "top1_any_hit_rate",
        "top3_any_hit_rate",
        "top5_any_hit_rate",
        "top3_all_hit_rate",
        "mean_residual_norm",
        "mean_prediction_sparsity",
        "ambiguity_top1",
        "ambiguity_top3",
        "ambiguity_top5",
        "best_signature_corr",
        "true_ambiguity_family_size",
        "predicted_same_ambiguity_family",
        "nearest_sensor_distance_error_pearson",
        "nearest_sensor_distance_error_spearman",
        "node56_top1_count",
        "node56_family_sample_count",
        "node56_family_top1_56_count",
        "node56_family_top1_56_rate",
        "top1_attractor_count",
        "node56_family_top1_attractor_count",
        "eligible_sensor_candidate_count",
        "fixed_source_reference_node",
        "includes_fixed_source_reference_node0",
        "is_deployable_strategy",
        "is_diagnostic_strategy",
        "is_oracle_diagnostic_strategy",
        "current_sensor_overlap_count",
    ]
    present_agg_cols = [col for col in agg_cols if col in df.columns]
    aggregate = df.groupby(["sensor_count", "placement", "measurement_mode", "model"], as_index=False)[present_agg_cols].mean(numeric_only=True)
    mode_cols = [
        "sensor_nodes",
        "dataset",
        "seed",
        "evidence_class",
        "placement_evidence_class",
        "solver_name",
        "objective",
        "regularisation",
        "nonnegative_mode",
        "top1_attractor_node",
        "node56_family_top1_attractor_node",
    ]
    for col in mode_cols:
        if col in df.columns:
            modes = (
                df.groupby(["sensor_count", "placement", "measurement_mode", "model"])[col]
                .agg(lambda values: values.mode().iloc[0] if not values.mode().empty else values.iloc[0])
                .reset_index()
            )
            aggregate = aggregate.merge(modes, on=["sensor_count", "placement", "measurement_mode", "model"], how="left")
    aggregate.to_csv(out / "sensor_placement_strategy_summary.csv", index=False)
    write_sensor_report(out, df, aggregate, current_diff, node56_family)

    agg = df.groupby(["sensor_count", "placement"], as_index=False).mean(numeric_only=True)
    for metric, fname, ylabel, yscale in [("rank", "rank_vs_sensor_count.png", "Rank", None), ("condition_number", "condition_vs_sensor_count.png", "Condition number", "log"), ("ridge_top_1_accuracy", "accuracy_vs_sensor_count.png", "Ridge top-1 accuracy", None)]:
        if metric not in agg.columns:
            continue
        plt.figure(figsize=(7.2, 4.6))
        for placement in agg["placement"].unique():
            sub = agg[agg["placement"] == placement]
            plt.plot(sub["sensor_count"], sub[metric], marker="o", label=placement)
        if yscale:
            plt.yscale(yscale)
        plt.title(ylabel + " vs sensor count")
        plt.xlabel("Sensor count")
        plt.ylabel(ylabel)
        plt.legend()
        plt.grid(alpha=0.3, which="both")
        plt.tight_layout()
        plt.savefig(out / fname, dpi=220)
        plt.close()
    plt.figure(figsize=(8, 5))
    for placement in agg["placement"].unique():
        sub = agg[agg["placement"] == placement]
        plt.plot(sub["rank"], sub["condition_number"], marker="o", label=placement)
    plt.yscale("log")
    plt.title("Placement Comparison: Rank vs Conditioning")
    plt.xlabel("Rank")
    plt.ylabel("Condition number")
    plt.legend()
    plt.grid(alpha=0.3, which="both")
    plt.tight_layout()
    plt.savefig(out / "placement_comparison.png", dpi=220)
    plt.close()
    print(f"Saved sensor outputs to {out}")
