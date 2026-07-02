"""Fair sensor-placement ranking helpers.

These helpers normalize legacy sensor-placement CSV schemas before ranking so
clean/noisy rows and deployable/diagnostic evidence cannot be mixed by accident.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

from research_pipeline.sensor_placement import placement_evidence_class


GROUP_COLUMNS = ["dataset", "sensor_count", "measurement_mode", "model"]
RANKING_COLUMNS = [
    "dataset",
    "sensor_count",
    "measurement_mode",
    "model",
    "placement",
    "evidence_class",
    "mean_graph_error",
    "median_graph_error",
    "within_1_hop_accuracy",
    "within_2_hop_accuracy",
    "within_3_hop_accuracy",
    "top_3_any_hit",
    "top_5_any_hit",
    "mean_geographic_error_m",
    "residual_norm",
    "rank_engineering",
    "notes",
]


def _coalesce_numeric(df: pd.DataFrame, names: list[str]) -> pd.Series:
    values = pd.Series(np.nan, index=df.index, dtype=float)
    for name in names:
        if name in df.columns:
            candidate = pd.to_numeric(df[name], errors="coerce")
            values = values.where(values.notna(), candidate)
    return values


def _coalesce_text(df: pd.DataFrame, names: list[str], default: str) -> pd.Series:
    values = pd.Series(pd.NA, index=df.index, dtype="object")
    for name in names:
        if name in df.columns:
            candidate = df[name].astype("object")
            candidate = candidate.where(candidate.notna() & (candidate.astype(str).str.len() > 0), pd.NA)
            values = values.combine_first(candidate)
    return values.fillna(default).astype(str)


def normalize_sensor_placement_rows(
    rows: pd.DataFrame,
    default_dataset: str = "unknown_dataset",
    default_model: str = "unknown_model",
    default_measurement_mode: str = "clean",
) -> pd.DataFrame:
    """Return rows with canonical fairness/ranking columns.

    Legacy outputs used `placement_evidence_class` and
    `mean_graph_localisation_error`; newer consumers should use
    `evidence_class` and `mean_graph_error`.
    """
    df = rows.copy()
    if "placement" not in df.columns:
        raise ValueError("Sensor-placement rows must include a placement column.")

    df["dataset"] = _coalesce_text(df, ["dataset", "dataset_dir"], default_dataset)
    df["model"] = _coalesce_text(df, ["model", "solver_name"], default_model)
    df["measurement_mode"] = _coalesce_text(df, ["measurement_mode"], default_measurement_mode)
    df["sensor_count"] = _coalesce_numeric(df, ["sensor_count", "scenario_sensor_count"])
    df["placement"] = df["placement"].astype(str)

    mapped_classes = df["placement"].map(placement_evidence_class)
    if "evidence_class" in df.columns or "placement_evidence_class" in df.columns:
        evidence = _coalesce_text(df, ["evidence_class", "placement_evidence_class"], "")
        df["evidence_class"] = evidence.where(evidence != "", mapped_classes)
    else:
        df["evidence_class"] = mapped_classes
    df["placement_evidence_class"] = df["evidence_class"]

    df["mean_graph_error"] = _coalesce_numeric(
        df,
        ["mean_graph_error", "mean_graph_localisation_error", "mean_graph_distance", "localisation_error"],
    )
    df["median_graph_error"] = _coalesce_numeric(
        df,
        ["median_graph_error", "median_graph_localisation_error", "median_graph_distance"],
    )
    df["within_1_hop_accuracy"] = _coalesce_numeric(df, ["within_1_hop_accuracy"])
    df["within_2_hop_accuracy"] = _coalesce_numeric(df, ["within_2_hop_accuracy"])
    df["within_3_hop_accuracy"] = _coalesce_numeric(df, ["within_3_hop_accuracy"])
    df["top_3_any_hit"] = _coalesce_numeric(df, ["top_3_any_hit", "top3_any_hit_rate", "top_3_accuracy"])
    df["top_5_any_hit"] = _coalesce_numeric(df, ["top_5_any_hit", "top5_any_hit_rate", "top_5_accuracy"])
    df["mean_geographic_error_m"] = _coalesce_numeric(df, ["mean_geographic_error_m", "geographic_distance_top1_m"])
    df["residual_norm"] = _coalesce_numeric(df, ["residual_norm", "mean_residual_norm"])
    if "seed" not in df.columns:
        df["seed"] = pd.NA
    return df


def rank_sensor_placements(
    rows: pd.DataFrame,
    include_current_reference: bool = False,
    include_diagnostic: bool = False,
) -> pd.DataFrame:
    """Rank rows only within fair comparison groups.

    By default the output contains deployable-generated rows only. Current
    reference and diagnostic/oracle rows can be included explicitly for
    diagnostic summaries, but they are never included by default.
    """
    df = normalize_sensor_placement_rows(rows)
    allowed = {"deployable_generated"}
    if include_current_reference:
        allowed.add("current_reference")
    if include_diagnostic:
        allowed.update({"diagnostic_ambiguity_targeted", "diagnostic_oracle"})
    ranked = df[df["evidence_class"].isin(allowed)].copy()
    if ranked.empty:
        return pd.DataFrame(columns=RANKING_COLUMNS)

    ranked["_sort_mean_graph_error"] = ranked["mean_graph_error"].fillna(np.inf)
    ranked["_sort_within_2"] = ranked["within_2_hop_accuracy"].fillna(-np.inf)
    ranked["_sort_top3"] = ranked["top_3_any_hit"].fillna(-np.inf)
    ranked["_sort_top5"] = ranked["top_5_any_hit"].fillna(-np.inf)
    ranked["_sort_geo"] = ranked["mean_geographic_error_m"].fillna(np.inf)
    ranked["_sort_residual"] = ranked["residual_norm"].fillna(np.inf)

    ranked = ranked.sort_values(
        [
            *GROUP_COLUMNS,
            "_sort_mean_graph_error",
            "_sort_within_2",
            "_sort_top3",
            "_sort_top5",
            "_sort_geo",
            "_sort_residual",
            "placement",
        ],
        ascending=[True, True, True, True, True, False, False, False, True, True, True],
    ).reset_index(drop=True)
    ranked["rank_engineering"] = ranked.groupby(GROUP_COLUMNS, dropna=False).cumcount() + 1
    ranked["notes"] = (
        "Ranked only within dataset, sensor_count, measurement_mode, and model; "
        "diagnostic/oracle rows excluded by default; residual_norm is diagnostic tiebreaker only."
    )
    return ranked[RANKING_COLUMNS].copy()


def write_deployable_ranking(rows: pd.DataFrame, output_csv: Path) -> pd.DataFrame:
    """Write the default deployable-only fair ranking CSV."""
    ranking = rank_sensor_placements(rows)
    output_csv.parent.mkdir(parents=True, exist_ok=True)
    ranking.to_csv(output_csv, index=False)
    return ranking
