"""Audit Ridge shortlist recall from reusable maximum-k candidate features."""

from __future__ import annotations

import pandas as pd


def _indices(value: object) -> set[int]:
    return {int(item) for item in str(value).split(";") if item != ""}


def shortlist_recall_trials(candidates: pd.DataFrame, k_values: list[int]) -> pd.DataFrame:
    required = {"case_id", "seed", "true_indices", "candidate_indices", "ridge_rank_max"}
    missing = sorted(required.difference(candidates.columns))
    if missing:
        raise ValueError(f"Candidate features are missing required columns: {missing}")
    if not k_values or min(k_values) < 1:
        raise ValueError("k_values must contain positive integers")

    rows: list[dict[str, object]] = []
    for case_id, frame in candidates.groupby("case_id", sort=False):
        first = frame.iloc[0]
        truth = _indices(first["true_indices"])
        for k in sorted(set(map(int, k_values))):
            eligible = frame.loc[frame["ridge_rank_max"].to_numpy(dtype=float) <= k, :]
            shortlisted: set[int] = set()
            for candidate in eligible["candidate_indices"]:
                shortlisted.update(_indices(candidate))
            rows.append(
                {
                    "case_id": case_id,
                    "seed": int(first["seed"]),
                    "k": k,
                    "true_leak_count": int(first["true_leak_count"]),
                    "noise_level": float(first["noise_level"]),
                    "all_true_shortlisted": int(truth.issubset(shortlisted)),
                    "shortlisted_nodes": len(shortlisted),
                    "candidate_fits": len(eligible),
                }
            )
    return pd.DataFrame(rows)


def shortlist_recall_summary(trials: pd.DataFrame) -> pd.DataFrame:
    return pd.DataFrame(
        trials.groupby("k", as_index=False).agg(
            cases=("case_id", "size"),
            all_true_shortlisted_rate=("all_true_shortlisted", "mean"),
            mean_shortlisted_nodes=("shortlisted_nodes", "mean"),
            mean_candidate_fits=("candidate_fits", "mean"),
        )
    ).sort_values("k")


def select_shortlist_k(summary: pd.DataFrame, *, recall_target: float = 0.95) -> int:
    if not 0.0 < recall_target <= 1.0:
        raise ValueError("recall_target must be in (0, 1]")
    qualifying = summary.loc[summary["all_true_shortlisted_rate"] >= recall_target, :]
    if not qualifying.empty:
        return int(qualifying.sort_values("k").iloc[0]["k"])
    best = summary.sort_values(["all_true_shortlisted_rate", "k"], ascending=[False, True]).iloc[0]
    return int(best["k"])
