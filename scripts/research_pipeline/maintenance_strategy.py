"""Prototype maintenance recommendations from leak model outputs."""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd

from .common import NetworkData, normalise_series
from .visualisation import plot_error_heatmap


def _jsonable(value):
    if isinstance(value, dict):
        return {str(k): _jsonable(v) for k, v in value.items()}
    if isinstance(value, list):
        return [_jsonable(v) for v in value]
    if isinstance(value, (np.integer,)):
        return int(value)
    if isinstance(value, (np.floating,)):
        return float(value)
    if isinstance(value, (np.bool_,)):
        return bool(value)
    return value


def build_maintenance_recommendations(
    network: NetworkData,
    comparison_df: pd.DataFrame,
    node_importance_df: pd.DataFrame,
    sensors: list[int],
    figures_dir: Path,
    results_dir: Path,
    regional_df: pd.DataFrame | None = None,
) -> pd.DataFrame:
    """Score nodes and assign maintenance actions from risk, uncertainty, and observability."""
    prediction_counts = comparison_df.groupby("predicted_top_node").size()
    residual_by_node = comparison_df.groupby("predicted_top_node")["residual_norm"].mean()
    true_counts = pd.Series(0, index=pd.Index(network.nodes, name="node_id"), dtype=float)
    miss_counts = pd.Series(0, index=pd.Index(network.nodes, name="node_id"), dtype=float)
    error_by_true: dict[int, list[float]] = {node: [] for node in network.nodes}
    for row in comparison_df.itertuples(index=False):
        true_nodes = [int(v) for v in str(getattr(row, "true_leak_nodes", "")).split(";") if str(v).strip()]
        predicted = int(getattr(row, "predicted_top_node"))
        graph_error = float(getattr(row, "graph_distance_error"))
        for node in true_nodes:
            if node in true_counts.index:
                true_counts.loc[node] += 1
                miss_counts.loc[node] += int(predicted not in true_nodes)
                error_by_true[node].append(graph_error)

    regional_error = pd.Series(0.0, index=pd.Index(network.nodes, name="node_id"), dtype=float)
    if regional_df is not None and not regional_df.empty and {"true_node", "graph_distance_error"}.issubset(regional_df.columns):
        regional_error = regional_df.groupby("true_node")["graph_distance_error"].mean().reindex(network.nodes).fillna(0.0)

    rows = []
    for node in network.nodes:
        sensor_dists = [np.linalg.norm(network.xy[network.id_to_index[node]] - network.xy[network.id_to_index[s]]) for s in sensors]
        coverage = 1.0 / (1.0 + min(sensor_dists) if sensor_dists else 1.0)
        avg_true_error = float(np.mean(error_by_true[node])) if error_by_true[node] else 0.0
        rows.append(
            {
                "node_id": node,
                "predicted_hotspot_count": float(prediction_counts.get(node, 0)),
                "true_leak_count": float(true_counts.get(node, 0.0)),
                "missed_when_true_count": float(miss_counts.get(node, 0.0)),
                "mean_graph_error_when_true": avg_true_error,
                "uncertainty": float(residual_by_node.get(node, comparison_df["residual_norm"].mean())),
                "sensor_coverage": float(coverage),
                "regional_error": float(regional_error.get(node, 0.0)),
            }
        )
    df = pd.DataFrame(rows)
    importance = node_importance_df.set_index("node_id")["importance_score"]
    df["node_importance"] = df["node_id"].map(importance).fillna(0.0)
    df["predicted_hotspot_norm"] = normalise_series(df["predicted_hotspot_count"])
    df["true_leak_norm"] = normalise_series(df["true_leak_count"])
    df["miss_norm"] = normalise_series(df["missed_when_true_count"])
    df["true_error_norm"] = normalise_series(df["mean_graph_error_when_true"])
    df["regional_error_norm"] = normalise_series(df["regional_error"])
    df["importance_norm"] = normalise_series(df["node_importance"])
    df["uncertainty_norm"] = normalise_series(df["uncertainty"])
    df["coverage_norm"] = normalise_series(df["sensor_coverage"])
    df["poor_coverage_norm"] = 1.0 - df["coverage_norm"]
    df["maintenance_score"] = (
        0.20 * df["predicted_hotspot_norm"]
        + 0.20 * df["true_leak_norm"]
        + 0.15 * df["miss_norm"]
        + 0.15 * df["true_error_norm"]
        + 0.15 * df["importance_norm"]
        + 0.10 * df["regional_error_norm"]
        + 0.05 * df["poor_coverage_norm"]
    )

    def action(row) -> str:
        if row.true_leak_norm >= 0.6 and row.miss_norm >= 0.5:
            return "inspect manually"
        if row.poor_coverage_norm >= 0.65 and (row.importance_norm >= 0.55 or row.regional_error_norm >= 0.45):
            return "add sensor"
        if row.predicted_hotspot_norm >= 0.6 and row.true_leak_norm <= 0.2:
            return "false-alarm review"
        if row.maintenance_score >= 0.55:
            return "inspect manually"
        if row.maintenance_score >= 0.25:
            return "monitor"
        return "low priority"

    def reason(row) -> str:
        parts = []
        if row.importance_norm >= 0.55:
            parts.append("critical topology")
        if row.true_leak_norm >= 0.5:
            parts.append("frequent simulated leak")
        if row.miss_norm >= 0.5:
            parts.append("often missed")
        if row.poor_coverage_norm >= 0.65:
            parts.append("poor sensor coverage")
        if row.regional_error_norm >= 0.45:
            parts.append("regional search unreliable")
        if row.predicted_hotspot_norm >= 0.6 and row.true_leak_norm <= 0.2:
            parts.append("frequent false hotspot")
        return "; ".join(parts) if parts else "low combined risk"

    df["recommended_action"] = [action(row) for row in df.itertuples()]
    df["recommendation_reason"] = [reason(row) for row in df.itertuples()]
    df = df.sort_values("maintenance_score", ascending=False).reset_index(drop=True)
    df.to_csv(results_dir / "maintenance_recommendations.csv", index=False)
    summary = {
        "action_counts": df["recommended_action"].value_counts().to_dict(),
        "top_nodes": df.head(10).to_dict(orient="records"),
    }
    (results_dir / "maintenance_strategy_summary.json").write_text(json.dumps(_jsonable(summary), indent=2), encoding="utf-8")
    plot_error_heatmap(
        network,
        df.set_index("node_id")["maintenance_score"],
        figures_dir / "maintenance_priority_map.png",
        "Maintenance Priority Map",
        map_backed=False,
    )
    return df
