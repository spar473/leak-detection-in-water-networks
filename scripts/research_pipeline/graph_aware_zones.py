"""Graph-aware inspection zones for ambiguous leak-localisation shortlists."""

from __future__ import annotations

from dataclasses import dataclass
from itertools import combinations

import networkx as nx
import numpy as np
import pandas as pd

from research_pipeline.common import NetworkData


@dataclass(frozen=True)
class GraphZoneContext:
    """Pairwise hydraulic and physical similarity for network node indices."""

    node_ids: tuple[int, ...]
    affinity: np.ndarray
    hop_distance: np.ndarray


@dataclass
class GraphAwareZonePolicy:
    """Turn an adaptive shortlist into a limited set of inspection zones."""

    affinity_threshold: float = 0.75
    max_zones: int = 10
    max_graph_hops: int = 2
    hydraulic_weight: float = 0.60
    topology_weight: float = 0.25
    geographic_weight: float = 0.15


def _parse_indices(value: object) -> tuple[int, ...]:
    return tuple(int(part) for part in str(value).split(";") if part != "")


def build_graph_zone_context(
    network: NetworkData,
    sensitivity: np.ndarray,
    *,
    hydraulic_weight: float = 0.60,
    topology_weight: float = 0.25,
    geographic_weight: float = 0.15,
    topology_scale_hops: float = 2.0,
    geographic_scale_edges: float = 2.0,
) -> GraphZoneContext:
    """Combine sensor-signature, topology, and coordinate proximity into affinity."""
    matrix = np.asarray(sensitivity, dtype=float)
    if matrix.ndim != 2 or matrix.shape[1] != network.num_nodes:
        raise ValueError("sensitivity must have one column per network node")
    weights = np.asarray([hydraulic_weight, topology_weight, geographic_weight], dtype=float)
    if np.any(weights < 0.0) or float(weights.sum()) <= 0.0:
        raise ValueError("zone affinity weights must be non-negative and have positive sum")
    if topology_scale_hops <= 0.0 or geographic_scale_edges <= 0.0:
        raise ValueError("affinity scales must be positive")
    weights /= weights.sum()

    norms = np.linalg.norm(matrix, axis=0)
    normalised = np.divide(
        matrix,
        norms[None, :],
        out=np.zeros_like(matrix),
        where=norms[None, :] > np.finfo(float).eps,
    )
    hydraulic = np.abs(normalised.T @ normalised)
    hydraulic = np.clip(hydraulic, 0.0, 1.0)

    hops = np.full((network.num_nodes, network.num_nodes), np.inf, dtype=float)
    for source_index, source_id in enumerate(network.nodes):
        lengths = nx.single_source_shortest_path_length(network.graph, source_id)
        for target_id, distance in lengths.items():
            hops[source_index, network.id_to_index[int(target_id)]] = float(distance)
    topology = np.zeros_like(hops)
    finite_hops = np.isfinite(hops)
    topology[finite_hops] = np.exp(-hops[finite_hops] / float(topology_scale_hops))

    deltas = network.xy[:, None, :] - network.xy[None, :, :]
    geographic_distance = np.linalg.norm(deltas, axis=2)
    edge_lengths = [
        float(np.linalg.norm(network.xy[network.id_to_index[a]] - network.xy[network.id_to_index[b]]))
        for a, b in network.edges
    ]
    positive_edges = np.asarray([value for value in edge_lengths if value > np.finfo(float).eps])
    characteristic_edge = float(np.median(positive_edges)) if positive_edges.size else 1.0
    geographic = np.exp(
        -geographic_distance / max(geographic_scale_edges * characteristic_edge, np.finfo(float).eps)
    )

    affinity = weights[0] * hydraulic + weights[1] * topology + weights[2] * geographic
    np.fill_diagonal(affinity, 1.0)
    return GraphZoneContext(
        node_ids=tuple(map(int, network.nodes)),
        affinity=np.asarray(affinity, dtype=float),
        hop_distance=hops,
    )


def _shortlist_rows(case_candidates: pd.DataFrame, operating_k: int) -> pd.DataFrame:
    singles = case_candidates.loc[
        (case_candidates["candidate_count"].to_numpy(dtype=int) == 1)
        & (case_candidates["ridge_rank_max"].to_numpy(dtype=float) <= operating_k),
        :,
    ].copy()
    if singles.empty:
        raise ValueError("Every case must contain at least one eligible single-node candidate")
    singles["node_index"] = singles["candidate_indices"].map(lambda value: _parse_indices(value)[0])
    return singles.sort_values(["ridge_rank_max", "node_index"]).drop_duplicates("node_index")


def cluster_shortlist(
    shortlist_indices: list[int],
    context: GraphZoneContext,
    *,
    affinity_threshold: float,
    max_graph_hops: int,
) -> list[tuple[int, ...]]:
    """Return connected candidate groups using physical and hydraulic affinity."""
    if not 0.0 <= affinity_threshold <= 1.0:
        raise ValueError("affinity_threshold must be in [0, 1]")
    if max_graph_hops < 1:
        raise ValueError("max_graph_hops must be at least one")
    nodes = sorted(set(map(int, shortlist_indices)))
    if any(node < 0 or node >= len(context.node_ids) for node in nodes):
        raise ValueError("shortlist contains an invalid network node index")

    ambiguity_graph = nx.Graph()
    ambiguity_graph.add_nodes_from(nodes)
    for first, second in combinations(nodes, 2):
        physically_near = context.hop_distance[first, second] <= max_graph_hops
        sufficiently_similar = context.affinity[first, second] >= affinity_threshold
        if physically_near and sufficiently_similar:
            ambiguity_graph.add_edge(first, second)
    return [tuple(sorted(component)) for component in nx.connected_components(ambiguity_graph)]


def _rank_zones(
    zones: list[tuple[int, ...]],
    singles: pd.DataFrame,
    predicted_indices: tuple[int, ...],
) -> list[tuple[int, ...]]:
    rank = dict(zip(singles["node_index"], singles["ridge_rank_max"], strict=True))
    support = dict(zip(singles["node_index"], singles["ridge_support_mean"], strict=True))
    predicted_position = {node: position for position, node in enumerate(predicted_indices)}

    def zone_key(zone: tuple[int, ...]) -> tuple[float, float, float, float, float, tuple[int, ...]]:
        overlap = [predicted_position[node] for node in zone if node in predicted_position]
        return (
            -float(len(overlap)),
            float(min(overlap, default=len(predicted_indices) + 1)),
            float(min(rank[node] for node in zone)),
            -float(max(support[node] for node in zone)),
            float(len(zone)),
            zone,
        )

    ordered_zones = sorted(zones, key=zone_key)
    ordered_members: list[tuple[int, ...]] = []
    for zone in ordered_zones:
        ordered_members.append(
            tuple(
                sorted(
                    zone,
                    key=lambda node: (
                        predicted_position.get(node, len(predicted_indices) + 1),
                        float(rank[node]),
                        node,
                    ),
                )
            )
        )
    return ordered_members


def _format_zones(zones: list[tuple[int, ...]]) -> str:
    return "|".join(";".join(map(str, zone)) for zone in zones)


def _node_ids(indices: tuple[int, ...], context: GraphZoneContext) -> tuple[int, ...]:
    return tuple(context.node_ids[index] for index in indices)


def evaluate_graph_zone_policy(
    policy: GraphAwareZonePolicy,
    candidates: pd.DataFrame,
    predictions: pd.DataFrame,
    context: GraphZoneContext,
) -> pd.DataFrame:
    """Evaluate graph-aware zones against known truth for research auditing."""
    if policy.max_zones < 1:
        raise ValueError("max_zones must be at least one")
    candidate_groups = {str(case_id): frame for case_id, frame in candidates.groupby("case_id", sort=False)}
    if predictions["case_id"].astype(str).duplicated().any():
        raise ValueError("predictions must contain one row per case")

    rows: list[dict[str, object]] = []
    for prediction in predictions.to_dict(orient="records"):
        case_id = str(prediction["case_id"])
        if case_id not in candidate_groups:
            raise ValueError(f"No candidate fits found for prediction case {case_id}")
        case_candidates = candidate_groups[case_id]
        operating_k = int(prediction["operating_k"])
        singles = _shortlist_rows(case_candidates, operating_k)
        shortlist = singles["node_index"].to_numpy(dtype=int).tolist()
        predicted = _parse_indices(prediction["candidate_indices"])
        truth = _parse_indices(case_candidates.iloc[0]["true_indices"])
        zones = cluster_shortlist(
            shortlist,
            context,
            affinity_threshold=policy.affinity_threshold,
            max_graph_hops=policy.max_graph_hops,
        )
        ranked = _rank_zones(zones, singles, predicted)
        selected = ranked[: policy.max_zones]
        selected_indices = tuple(node for zone in selected for node in zone)
        full_indices = {node for zone in ranked for node in zone}
        selected_set = set(selected_indices)
        truth_set = set(truth)

        truth_zone_rank = 0
        inspected_to_truth = float("nan")
        accumulated: set[int] = set()
        inspected_nodes = 0
        for zone_rank, zone in enumerate(ranked, start=1):
            accumulated.update(zone)
            inspected_nodes += len(zone)
            if truth_set.issubset(accumulated):
                truth_zone_rank = zone_rank
                inspected_to_truth = float(inspected_nodes)
                break

        selected_node_ids = _node_ids(selected_indices, context)
        selected_zone_ids = [_node_ids(zone, context) for zone in selected]
        row = dict(prediction)
        row.update(
            {
                "true_indices": ";".join(map(str, truth)),
                "true_node_ids": ";".join(map(str, _node_ids(truth, context))),
                "zone_affinity_threshold": float(policy.affinity_threshold),
                "zone_limit": int(policy.max_zones),
                "available_zone_count": len(ranked),
                "selected_zone_count": len(selected),
                "selected_node_count": len(selected_indices),
                "selected_zones_indices": _format_zones(selected),
                "selected_node_indices": ";".join(map(str, selected_indices)),
                "selected_zones_node_ids": _format_zones(selected_zone_ids),
                "selected_node_ids": ";".join(map(str, selected_node_ids)),
                "any_true_in_selected_zones": int(bool(truth_set.intersection(selected_set))),
                "all_true_in_selected_zones": int(truth_set.issubset(selected_set)),
                "all_true_in_full_shortlist": int(truth_set.issubset(full_indices)),
                "truth_zone_rank": truth_zone_rank,
                "nodes_inspected_to_truth": inspected_to_truth,
            }
        )
        rows.append(row)
    return pd.DataFrame(rows)


def graph_zone_metric_summary(zone_predictions: pd.DataFrame) -> dict[str, float | int]:
    """Summarise coverage and inspection workload for a zone policy."""
    covered = zone_predictions["all_true_in_selected_zones"].to_numpy(dtype=bool)
    inspection = zone_predictions.loc[covered, "nodes_inspected_to_truth"]
    truth_zone_rank = zone_predictions["truth_zone_rank"].to_numpy(dtype=int)
    return {
        "cases": len(zone_predictions),
        "zone_coverage": float(zone_predictions["all_true_in_selected_zones"].mean()),
        "any_truth_coverage": float(zone_predictions["any_true_in_selected_zones"].mean()),
        "full_shortlist_coverage": float(zone_predictions["all_true_in_full_shortlist"].mean()),
        "mean_selected_zones": float(zone_predictions["selected_zone_count"].mean()),
        "mean_selected_nodes": float(zone_predictions["selected_node_count"].mean()),
        "median_selected_nodes": float(zone_predictions["selected_node_count"].median()),
        "mean_nodes_inspected_to_truth_when_covered": float(inspection.mean()) if not inspection.empty else float("nan"),
        "median_nodes_inspected_to_truth_when_covered": (
            float(inspection.median()) if not inspection.empty else float("nan")
        ),
        "p90_nodes_inspected_to_truth_when_covered": (
            float(inspection.quantile(0.90)) if not inspection.empty else float("nan")
        ),
        "all_truth_in_first_zone": float(np.mean((truth_zone_rank > 0) & (truth_zone_rank <= 1))),
        "all_truth_within_first_two_zones": float(np.mean((truth_zone_rank > 0) & (truth_zone_rank <= 2))),
        "all_truth_within_first_three_zones": float(np.mean((truth_zone_rank > 0) & (truth_zone_rank <= 3))),
    }


def calibrate_graph_zone_policy(
    policy: GraphAwareZonePolicy,
    candidates: pd.DataFrame,
    predictions: pd.DataFrame,
    context: GraphZoneContext,
    *,
    coverage_target: float = 0.95,
    confidence_level: float = 0.95,
    bootstrap_resamples: int = 2_000,
    random_state: int = 42,
    affinity_thresholds: np.ndarray | None = None,
    max_zone_options: list[int] | None = None,
    preserve_full_shortlist: bool = False,
    target_mean_zone_size: float = 2.0,
) -> pd.DataFrame:
    """Select the smallest inspection workload whose seed-bootstrap bound meets target."""
    if not 0.0 < coverage_target <= 1.0:
        raise ValueError("coverage_target must be in (0, 1]")
    if not 0.0 < confidence_level < 1.0 or bootstrap_resamples < 100:
        raise ValueError("confidence_level must be in (0, 1) and bootstrap_resamples at least 100")
    thresholds = np.asarray(
        np.linspace(0.45, 0.95, 11) if affinity_thresholds is None else affinity_thresholds,
        dtype=float,
    )
    zone_options = list(range(1, 11)) if max_zone_options is None else list(map(int, max_zone_options))
    if thresholds.size == 0 or not zone_options:
        raise ValueError("calibration requires at least one threshold and zone limit")
    if target_mean_zone_size <= 0.0:
        raise ValueError("target_mean_zone_size must be positive")
    if preserve_full_shortlist:
        zone_options = [max(zone_options)]

    seeds = predictions["seed"].to_numpy(dtype=int)
    unique_seeds = np.unique(seeds)
    rng = np.random.default_rng(random_state)
    bootstrap_indices = rng.integers(0, len(unique_seeds), size=(bootstrap_resamples, len(unique_seeds)))
    alpha = (1.0 - confidence_level) / 2.0
    rows: list[dict[str, float | int]] = []
    for threshold in thresholds:
        for max_zones in zone_options:
            policy.affinity_threshold = float(threshold)
            policy.max_zones = int(max_zones)
            evaluated = evaluate_graph_zone_policy(policy, candidates, predictions, context)
            coverage = evaluated["all_true_in_selected_zones"].to_numpy(dtype=float)
            evaluated_seeds = evaluated["seed"].to_numpy(dtype=int)
            seed_coverage = np.asarray(
                [np.mean(coverage[evaluated_seeds == seed]) for seed in unique_seeds],
                dtype=float,
            )
            bootstrap_coverage = np.mean(seed_coverage[bootstrap_indices], axis=1)
            rows.append(
                {
                    "affinity_threshold": float(threshold),
                    "max_zones": int(max_zones),
                    "cases": len(evaluated),
                    "zone_coverage": float(np.mean(coverage)),
                    "zone_coverage_ci_low": float(np.quantile(bootstrap_coverage, alpha)),
                    "zone_coverage_ci_high": float(np.quantile(bootstrap_coverage, 1.0 - alpha)),
                    "any_truth_coverage": float(evaluated["any_true_in_selected_zones"].mean()),
                    "full_shortlist_coverage": float(evaluated["all_true_in_full_shortlist"].mean()),
                    "mean_selected_zones": float(evaluated["selected_zone_count"].mean()),
                    "mean_selected_nodes": float(evaluated["selected_node_count"].mean()),
                    "mean_zone_size": float(
                        evaluated["selected_node_count"].sum()
                        / max(float(evaluated["selected_zone_count"].sum()), 1.0)
                    ),
                }
            )

    curve = pd.DataFrame(rows)
    if preserve_full_shortlist:
        safe = curve.loc[np.isclose(curve["zone_coverage"], curve["full_shortlist_coverage"]), :].copy()
        if safe.empty:
            raise RuntimeError("No calibrated zone policy preserved the complete shortlist")
        safe["zone_size_target_error"] = np.abs(safe["mean_zone_size"] - target_mean_zone_size)
        selected = safe.sort_values(
            ["zone_size_target_error", "affinity_threshold"],
            ascending=[True, False],
        ).iloc[0]
    else:
        qualifying = curve.loc[curve["zone_coverage_ci_low"] >= coverage_target, :]
        if qualifying.empty:
            selected = curve.sort_values(
                ["zone_coverage", "zone_coverage_ci_low", "mean_selected_nodes", "mean_selected_zones"],
                ascending=[False, False, True, True],
            ).iloc[0]
        else:
            selected = qualifying.sort_values(
                ["mean_selected_nodes", "mean_selected_zones", "zone_coverage", "affinity_threshold"],
                ascending=[True, True, False, False],
            ).iloc[0]
    policy.affinity_threshold = float(selected["affinity_threshold"])
    policy.max_zones = int(selected["max_zones"])
    curve["selected"] = np.isclose(curve["affinity_threshold"], policy.affinity_threshold) & (
        curve["max_zones"].to_numpy(dtype=int) == policy.max_zones
    )
    return curve.sort_values(["affinity_threshold", "max_zones"]).reset_index(drop=True)
