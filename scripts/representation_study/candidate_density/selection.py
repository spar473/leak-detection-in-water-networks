"""Pool-agnostic winner selection replayed from stored per-candidate records.

The candidate-density design runs inference once at P = 178 and derives every
smaller pool by slicing. That is only sound if choosing the winner is a pure
function of the stored per-candidate records plus trial-level keys. This module
is that function, and ``scripts`` under ``02_selection_logic_check`` is the
evidence that it reproduces the production path.

Nothing here re-solves hydraulics or re-fits a candidate. Estimator numerics are
untouched; this is a selection wrapper only.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from network_design import localisation_validation as lv
from research_pipeline import nonlinear_estimation as nle
from research_pipeline.packed_comparison import stable_rng

from representation_study.config import CONFIG

#: Fields a per-candidate record must carry for selection to be replayable.
#: ``verified_residual`` is the one field the production path does *not*
#: currently store: it re-solves the winner only. Under slicing the winner can
#: differ, so the re-solve result is needed for every candidate.
REQUIRED_FIELDS = (
    "node_id",
    "objective",
    "q_hat",
    "relative_residual",          # nonlinear ranking key
    "score",                      # linear ranking key
    "hydraulically_acceptable",
    "verified_residual",          # strict re-solve of this candidate at its own q_hat
)


@dataclass(frozen=True)
class Selection:
    """The outcome of applying the production winner rule to one pool."""

    winner_node_id: str
    winner_position: int
    order_node_ids: list
    tie_set_node_ids: list
    q_hat: float
    objective: float
    true_location_rank: int
    gate_passed: bool
    gate_relative_residual: float


def _ordered_pool(records, pool_ids):
    """Slice ``records`` to ``pool_ids``, preserving canonical pool order.

    Relative order is preserved deliberately. The nonlinear tie draw indexes
    into the tie set by position, so a pool that reordered candidates would
    resolve an identical tie set differently.
    """
    by_id = {r["node_id"]: r for r in records}
    missing = [n for n in pool_ids if n not in by_id]
    if missing:
        raise KeyError(f"pool ids absent from records: {missing[:5]}")
    return [by_id[n] for n in pool_ids]


def select_nonlinear(records, pool_ids, *, trial_keys, continuity_scale, true_node_id=None):
    """Replay ``nonlinear_one_sparse`` winner selection on an arbitrary pool."""
    rows = _ordered_pool(records, pool_ids)
    residuals = np.array([float(r["relative_residual"]) for r in rows], dtype=float)
    order, blocks = nle.rank_with_tie_blocks(residuals, CONFIG.nonlinear_tie_tolerance)
    tie_set = np.flatnonzero(blocks == 0)

    # One fresh draw per trial, exactly as ``seeded_prediction`` makes it. The
    # generator is keyed on the trial alone, never on the pool.
    rng = stable_rng(*trial_keys)
    chosen = int(tie_set[rng.integers(tie_set.size)])

    winner = rows[chosen]
    verified = winner.get("verified_residual")
    relative = float("inf") if verified is None else float(verified) / float(continuity_scale)
    return Selection(
        winner_node_id=winner["node_id"],
        winner_position=chosen,
        order_node_ids=[rows[int(i)]["node_id"] for i in order],
        tie_set_node_ids=[rows[int(i)]["node_id"] for i in tie_set],
        q_hat=float(winner["q_hat"]),
        objective=float(winner["objective"]),
        true_location_rank=_rank_of(order, rows, true_node_id),
        # The production path asserts this rather than falling back; see
        # ``estimators.estimate_trial`` -> require("winning_fit_hydraulics").
        gate_passed=bool(np.isfinite(relative) and relative < nle.RELATIVE_CONTINUITY_TOLERANCE),
        gate_relative_residual=relative,
    )


def select_linear(records, pool_ids, *, tie_priority_key, true_node_id=None):
    """Replay ``linear_nearest_signature`` winner selection on an arbitrary pool.

    Note the width: ``lv.tie_priorities`` draws ``permutation(len(pool))``, so
    the priority vector is a function of pool size. That is faithful to the
    production path, and it is also the defect recorded in the Stage 1 report.
    """
    rows = _ordered_pool(records, pool_ids)
    scores = np.array([float(r["score"]) for r in rows], dtype=float)[None, :]
    key = np.asarray([np.uint64(tie_priority_key)], dtype=np.uint64)
    priorities = lv.tie_priorities(key, len(pool_ids), CONFIG.linear_tie_seed)
    order, _, near_ties = lv.tolerance_rank_order(scores, priorities)
    order_row = order[0].astype(int)
    chosen = int(order_row[0])
    winner = rows[chosen]
    n_near = int(near_ties[0])
    return Selection(
        winner_node_id=winner["node_id"],
        winner_position=chosen,
        order_node_ids=[rows[int(i)]["node_id"] for i in order_row],
        tie_set_node_ids=[rows[int(i)]["node_id"] for i in order_row[:n_near]],
        q_hat=float(winner["q_hat"]),
        objective=float(winner["objective"]),
        true_location_rank=_rank_of(order_row, rows, true_node_id),
        gate_passed=True,      # the linear path carries no hydraulic re-solve gate
        gate_relative_residual=float("nan"),
    )


def _rank_of(order, rows, true_node_id):
    if true_node_id is None:
        return -1
    ranked = [rows[int(i)]["node_id"] for i in order]
    return ranked.index(true_node_id) + 1 if true_node_id in ranked else -1


def select_from_records(records, pool_ids, *, estimator, **kwargs):
    """Dispatch to the estimator's winner rule. Pure in ``records``."""
    if estimator == "linear_nearest_signature":
        return select_linear(records, pool_ids, **kwargs)
    if estimator == "nonlinear_one_sparse":
        return select_nonlinear(records, pool_ids, **kwargs)
    raise ValueError(f"unknown estimator: {estimator}")
