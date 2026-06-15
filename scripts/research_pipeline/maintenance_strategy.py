"""Prototype maintenance recommendations from leak model outputs."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

from .common import NetworkData, normalise_series
from .visualisation import plot_error_heatmap


def build_maintenance_recommendations(
    network: NetworkData,
    comparison_df: pd.DataFrame,
    node_importance_df: pd.DataFrame,
    sensors: list[int],
    figures_dir: Path,
    results_dir: Path,
) -> pd.DataFrame:
    """Score nodes and assign simple maintenance actions."""
    prediction_counts = comparison_df.groupby("predicted_top_node").size()
    residual_by_node = comparison_df.groupby("predicted_top_node")["residual_norm"].mean()
    rows = []
    for node in network.nodes:
        sensor_dists = [np.linalg.norm(network.xy[network.id_to_index[node]] - network.xy[network.id_to_index[s]]) for s in sensors]
        coverage = 1.0 / (1.0 + min(sensor_dists) if sensor_dists else 1.0)
        rows.append(
            {
                "node_id": node,
                "leak_score": float(prediction_counts.get(node, 0)),
                "uncertainty": float(residual_by_node.get(node, comparison_df["residual_norm"].mean())),
                "sensor_coverage": float(coverage),
            }
        )
    df = pd.DataFrame(rows)
    importance = node_importance_df.set_index("node_id")["importance_score"]
    df["node_importance"] = df["node_id"].map(importance).fillna(0.0)
    df["leak_score_norm"] = normalise_series(df["leak_score"])
    df["importance_norm"] = normalise_series(df["node_importance"])
    df["uncertainty_norm"] = normalise_series(df["uncertainty"])
    df["coverage_norm"] = normalise_series(df["sensor_coverage"])
    df["maintenance_score"] = (
        0.40 * df["leak_score_norm"]
        + 0.30 * df["importance_norm"]
        + 0.20 * df["uncertainty_norm"]
        - 0.10 * df["coverage_norm"]
    )

    def action(score: float, leak: float, importance_value: float, coverage_value: float) -> str:
        if score >= 0.70:
            return "repair immediately"
        if score >= 0.50:
            return "inspect manually"
        if coverage_value < 0.25 and importance_value >= 0.55:
            return "add sensor"
        if leak > 0.0 or score >= 0.25:
            return "monitor"
        return "low priority"

    df["recommended_action"] = [
        action(row.maintenance_score, row.leak_score_norm, row.importance_norm, row.coverage_norm)
        for row in df.itertuples()
    ]
    df = df.sort_values("maintenance_score", ascending=False).reset_index(drop=True)
    df.to_csv(results_dir / "maintenance_recommendations.csv", index=False)
    plot_error_heatmap(
        network,
        df.set_index("node_id")["maintenance_score"],
        figures_dir / "maintenance_priority_map.png",
        "Maintenance Priority Map",
        map_backed=False,
    )
    return df
