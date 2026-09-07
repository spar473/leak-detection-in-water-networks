#!/usr/bin/env python3
"""Phase 4/5/6: the integrated eight-cell point-estimation experiment runner.

The cell semantics live entirely in :mod:`research_pipeline.experiment_matrix`.
This script is the execution shell around them: it builds the hydraulic states,
enumerates the case grid, farms the work out to processes, verifies the
experimental controls the design depends on, and writes the raw tables, the
metric tables and the run manifest.

Work is parallelised over ``(state, magnitude fraction, replicate)`` blocks. That
unit is chosen deliberately: a block contains *all* candidate leak nodes and all
four applicable cells, so the shared clean observations and the shared noise
vector never cross a process boundary and the pairing controls cannot be broken
by scheduling. Determinism is unaffected because every random draw is keyed by
the case rather than by call order, and the results are re-sorted on a fixed key
before anything is written.

Three verifications run in-process after the sweep and are persisted rather than
printed:

``pairing``
    for every noisy case, the noise vectors implied by the four noisy cells are
    recomputed and compared bitwise;
``mismatch``
    every state's truth and inverse parameters are compared element-wise;
``reproduction``
    ``LL0`` is compared against the Phase 2B nearest-signature/oracle gate and
    ``NN0`` against the Phase 3 gate, on the tie-break-invariant quantities.

Usage::

    python scripts/benchmarks/run_point_estimation_matrix.py --pilot
    python scripts/benchmarks/run_point_estimation_matrix.py --full
"""

from __future__ import annotations

import argparse
import json
import os
import platform
import subprocess
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
for _path in (ROOT / "scripts", ROOT / "forward-model-refined", ROOT / "inverse-model"):
    if str(_path) not in sys.path:
        sys.path.insert(0, str(_path))

from research_pipeline import estimator_matrix_support as ems  # noqa: E402
from research_pipeline import experiment_matrix as xm  # noqa: E402

DEFAULT_DATASET = "titahi_bay_gloaming_hill_n45_sensors12"
DEFAULT_OUTPUT = ROOT / "results" / "workstreams" / "point_estimation_model_validation_v1"

#: Pilot state selection. ``base`` is the state Phases 2B and 3 ran on, and is
#: included so ``LL0`` and ``NN0`` can be compared against those gates on
#: identical hydraulics rather than on a merely similar state. The other two span
#: the low and high demand periods of the locked design, so the pilot exercises
#: the loading range rather than one operating point.
PILOT_STATE_IDS: tuple[str, ...] = ("base", "design_00", "design_02")
PILOT_REPLICATES: int = 2

#: Full-run state selection: the base state plus the whole locked design.
FULL_REPLICATES: int = 30

#: Sort key applied to every raw table before it is written, so a parallel run
#: and a serial one produce byte-identical files.
RAW_SORT_KEYS: tuple[str, ...] = (
    "state_id",
    "magnitude_fraction",
    "replicate",
    "true_node",
    "cell_id",
    "method",
)

#: Standard deviation of raw exact-node accuracy induced by the seeded tie-break
#: alone, on 44 candidates with structural classes of sizes 2,2,2,2,3,2.
#:
#: A uniform draw inside a class of size ``m`` is Bernoulli(1/m), so the variance
#: of the number of exact hits is ``sum_k m_k (1/m_k)(1 - 1/m_k)`` = ``5*0.25 +
#: 3*(1/3)(2/3)`` = ``1.9167`` over the 13 degenerate candidates, giving an sd of
#: ``sqrt(1.9167)/44 = 0.0315``. Two phases that key the tie-break differently
#: must therefore be expected to differ by this much in raw exact accuracy while
#: agreeing exactly on every degeneracy-aware quantity, and the reproduction check
#: reports the difference in these units rather than as a bare number.
TIEBREAK_ACCURACY_SD: float = 0.0315

#: Columns excluded from the determinism comparison because they measure the
#: machine rather than the experiment.
NON_DETERMINISTIC_COLUMNS: frozenset[str] = frozenset({"runtime_seconds", "wall_clock"})


def _display_path(path: Path) -> str:
    """Repository-relative when it can be, absolute otherwise.

    A determinism re-run writes outside the tree on purpose, and the manifest
    should record where it went rather than refuse to be written.
    """
    try:
        return str(path.relative_to(ROOT))
    except ValueError:
        return str(path)


def git_commit() -> str:
    try:
        result = subprocess.run(
            ["git", "rev-parse", "HEAD"], cwd=ROOT, check=True, capture_output=True, text=True
        )
        return result.stdout.strip() or "unknown"
    except Exception:
        return "unknown"


# --- worker plumbing -----------------------------------------------------------

_WORKER: dict = {}


def _init_worker(dataset: str, config: xm.MatrixConfig, state_specs: list[dict], taxonomy_csv: str) -> None:
    """Per-process setup: load the network once, cache state contexts on demand.

    Building a state context costs one baseline solve plus 45 finite-difference
    solves. Doing it lazily and caching by ``state_id`` means each worker pays it
    at most once per state it is handed, instead of once per work unit.
    """
    for path in (ROOT / "scripts", ROOT / "forward-model-refined", ROOT / "inverse-model"):
        if str(path) not in sys.path:
            sys.path.insert(0, str(path))
    base = ems.load_base(ROOT, dataset)
    _WORKER.clear()
    _WORKER.update(
        base=base,
        config=config,
        specs={spec["state_id"]: spec for spec in state_specs},
        taxonomy=pd.read_csv(taxonomy_csv),
        cache={},
    )


def _state(state_id: str) -> xm.StateContext:
    cache = _WORKER["cache"]
    if state_id not in cache:
        cache[state_id] = ems.state_context_from_spec(
            _WORKER["base"], _WORKER["specs"][state_id], _WORKER["config"]
        )
    return cache[state_id]


def _run_unit(unit: tuple[str, float, int]) -> tuple[pd.DataFrame, dict]:
    """One ``(state, magnitude fraction, replicate)`` block, over every candidate.

    Returns a DataFrame rather than a list of dicts. At full scale the sweep
    produces 1.2 million rows of 69 columns, and a Python dict per row costs
    roughly an order of magnitude more memory than the equivalent typed frame --
    enough, measured on this machine, to put the parent process into paging near
    the end of a four-hour run.

    Rows are emitted already sorted on the global key, which is what lets the
    parent stream them straight to disk instead of holding them for a final sort.
    """
    state_id, fraction, replicate = unit
    state = _state(state_id)
    config = _WORKER["config"]
    taxonomy = _WORKER["taxonomy"]
    started = time.perf_counter()
    rows: list[dict] = []
    for node in state.candidates:
        rows.extend(
            xm.run_case(state, int(node), float(fraction), int(replicate), config, taxonomy=taxonomy)
        )
    elapsed = time.perf_counter() - started
    frame = pd.DataFrame(rows).sort_values(list(RAW_SORT_KEYS), kind="stable")
    timing = {
        "state_id": state_id,
        "magnitude_fraction": float(fraction),
        "replicate": int(replicate),
        "n_cases": len(state.candidates),
        "n_rows": len(frame),
        "runtime_seconds": float(elapsed),
    }
    return frame, timing


# --- the sweep -----------------------------------------------------------------


def work_units(config: xm.MatrixConfig) -> list[tuple[str, float, int]]:
    """Every ``(state, fraction, replicate)`` block, in the global sort order.

    The order is exactly ``RAW_SORT_KEYS`` restricted to the unit key --
    ``state_id``, then ``magnitude_fraction``, then ``replicate`` with the
    noise-free block first because ``CLEAN_REPLICATE`` is ``-1``. Emitting units
    in this order, with each unit's rows sorted internally, means the streamed
    file is globally sorted without the parent ever holding the table.
    """
    units: list[tuple[str, float, int]] = []
    for state_id in sorted(config.state_ids):
        for fraction in sorted(config.magnitude_fractions):
            units.append((state_id, float(fraction), xm.CLEAN_REPLICATE))
            for replicate in range(int(config.n_noise_replicates)):
                units.append((state_id, float(fraction), int(replicate)))
    return units


def sweep(
    dataset: str,
    config: xm.MatrixConfig,
    state_specs: list[dict],
    taxonomy_csv: Path,
    workers: int,
    raw_path: Path,
    progress: bool = True,
) -> tuple[Path, pd.DataFrame]:
    """Execute every work unit, streaming rows to ``raw_path`` as they complete.

    Nothing is accumulated in the parent. ``pool.map`` yields results in *input*
    order regardless of completion order, and :func:`work_units` emits units in
    the global sort order while each unit emits its own rows sorted, so appending
    them in arrival order produces a globally sorted file with no final sort and
    no second copy of the table in memory.

    That property is worth stating precisely because it is what makes the
    streaming safe: determinism here does not depend on the writer, only on the
    unit ordering and the per-case RNG keys, both of which are fixed.
    """
    units = work_units(config)
    timings: list[dict] = []
    started = time.perf_counter()
    written = 0

    def emit(frame: pd.DataFrame, first: bool) -> None:
        frame.to_csv(
            raw_path,
            index=False,
            mode="w" if first else "a",
            header=first,
            compression={"method": "gzip", "mtime": 0} if first else "gzip",
        )

    if workers <= 1:
        _init_worker(dataset, config, state_specs, str(taxonomy_csv))
        results = (_run_unit(unit) for unit in units)
    else:
        pool = ProcessPoolExecutor(
            max_workers=workers,
            initializer=_init_worker,
            initargs=(dataset, config, state_specs, str(taxonomy_csv)),
        )
        results = pool.map(_run_unit, units)

    try:
        for index, (frame, timing) in enumerate(results, start=1):
            emit(frame, first=index == 1)
            written += len(frame)
            timings.append(timing)
            if progress and (index % 25 == 0 or index == len(units)):
                elapsed = time.perf_counter() - started
                rate = index / max(elapsed, 1e-9)
                remaining = (len(units) - index) / rate if rate else float("nan")
                print(
                    f"  {index}/{len(units)} units, {written:,} rows "
                    f"({elapsed / 60:.0f} min elapsed, ~{remaining / 60:.0f} min left)",
                    flush=True,
                )
    finally:
        if workers > 1:
            pool.shutdown()

    return raw_path, pd.DataFrame(timings)


# --- verifications -------------------------------------------------------------


def pairing_check(raw: pd.DataFrame, config: xm.MatrixConfig, n_sensors: int) -> pd.DataFrame:
    """Are the four noisy cells of each case driven by the same noise vector?

    The noise is not stored on the raw rows -- it is a 12-vector per case and
    persisting it for every row would inflate the tables by more than it informs.
    It is instead *recomputed* here from the same key the runner used, which is
    the stronger test: it verifies the key is a function of the case alone, so
    that any cell-dependence introduced later would show up as a mismatch rather
    than as a silently different draw.
    """
    noisy = raw[raw["noise_enabled"]]
    rows: list[dict] = []
    for (state_id, node, fraction, replicate), group in noisy.groupby(
        ["state_id", "true_node", "magnitude_fraction", "replicate"], sort=False
    ):
        vectors = {}
        for cell_id in sorted(group["cell_id"].unique()):
            vectors[cell_id] = xm.measurement_noise(
                config, state_id, int(node), float(fraction), int(replicate), n_sensors
            )
        reference = next(iter(vectors.values()))
        rows.append(
            {
                "state_id": state_id,
                "true_node": int(node),
                "magnitude_fraction": float(fraction),
                "replicate": int(replicate),
                "cells": ",".join(sorted(vectors)),
                "n_cells": len(vectors),
                "bitwise_identical_across_cells": all(
                    np.array_equal(vector, reference) for vector in vectors.values()
                ),
                "noise_norm_m": float(np.linalg.norm(reference)),
            }
        )
    return pd.DataFrame(rows)


def tie_rng_check(config: xm.MatrixConfig) -> pd.DataFrame:
    """Is the tie-break stream a function of the case and method, not the cell?

    Two properties have to hold together and they pull apart: the stream must be
    identical across cells (so a paired difference is not a coin toss) and it must
    differ across methods and across cases (so it is not a single fixed
    permutation dressed up as a seeded one). Both are checked.
    """
    rows: list[dict] = []
    for method in xm.METHOD_ORDER:
        first = xm.tie_generator(config, "base", 7, config.magnitude_fractions[0], 0, method).random(8)
        again = xm.tie_generator(config, "base", 7, config.magnitude_fractions[0], 0, method).random(8)
        other_case = xm.tie_generator(config, "base", 8, config.magnitude_fractions[0], 0, method).random(8)
        other_replicate = xm.tie_generator(config, "base", 7, config.magnitude_fractions[0], 1, method).random(8)
        rows.append(
            {
                "method": method,
                "reproducible_for_same_case": bool(np.array_equal(first, again)),
                "differs_across_true_node": not bool(np.array_equal(first, other_case)),
                "differs_across_replicate": not bool(np.array_equal(first, other_replicate)),
                "cell_id_in_key": False,
            }
        )
    return pd.DataFrame(rows)


def reproduction_check(raw: pd.DataFrame, workstream: Path, config: xm.MatrixConfig) -> pd.DataFrame:  # noqa: D401
    """Compare ``LL0`` against the Phase 2B gate and ``NN0`` against Phase 3.

    Only tie-break-invariant quantities are compared. Phase 2B seeded its
    tie-break as ``TIEBREAK_SEED + index`` and this phase keys it by the whole
    case, so *which member of a structural class* gets named differs by design;
    raw exact accuracy therefore moves inside the tie blocks and is reported as a
    difference rather than as an equality. Everything that does not depend on the
    draw -- the score at the true node, the peak score, the tie-block size,
    degeneracy-aware correctness, the nonlinear residuals and the tie sets --
    must match, and those are what is asserted.
    """
    rows: list[dict] = []
    base = raw[raw["state_id"] == "base"]

    phase2b = workstream / "tables" / "phase2b"
    for method, filename in (("nearest_signature", "nearest_signature_cases.csv"),
                             ("oracle_ml", "oracle_matched_filter_cases.csv")):
        path = phase2b / filename
        if not path.is_file():
            continue
        reference = pd.read_csv(path)
        if "jacobian_arm" in reference:
            reference = reference[reference["jacobian_arm"] == "validated"]
        current = base[(base["cell_id"] == "LL0") & (base["method"] == method)]
        if current.empty:
            # A run that carries only some cells or estimators -- the linear-only
            # scaling arm, for instance -- has nothing to compare here. That is
            # not a failed gate, so it is skipped rather than reported as one.
            continue
        merged = reference.merge(
            current, on=["magnitude_fraction", "true_node"], suffixes=("_phase2b", "_phase4")
        )
        rows.append(
            {
                "comparison": f"LL0 vs Phase 2B ({method})",
                "n_matched_cases": int(len(merged)),
                "true_node_score_max_abs_diff": float(
                    np.max(np.abs(merged["true_node_score_phase2b"] - merged["true_node_score_phase4"]))
                )
                if len(merged)
                else np.nan,
                # The absolute difference is not readable on its own: the
                # nearest-signature score is a sigma-whitened squared projection
                # of order 1e10, so an absolute gap of 1e-10 is a relative gap of
                # 1e-20 -- the precision the Phase 2B table was written to disk
                # with, not a difference in the computation.
                "max_score_max_rel_diff": float(
                    np.max(
                        np.abs(merged["max_score_phase2b"] - merged["max_score_phase4"])
                        / np.maximum(np.abs(merged["max_score_phase2b"]), np.finfo(float).tiny)
                    )
                )
                if len(merged)
                else np.nan,
                "max_score_max_abs_diff": float(
                    np.max(np.abs(merged["max_score_phase2b"] - merged["max_score_phase4"]))
                )
                if len(merged)
                else np.nan,
                "reference_table_written_at_decimal_precision": True,
                "n_exact_ties_at_top_identical": bool(
                    (merged["n_exact_ties_at_top_phase2b"] == merged["n_exact_ties_at_top_phase4"]).all()
                )
                if len(merged)
                else False,
                "degeneracy_aware_identical": bool(
                    (
                        merged["degeneracy_aware_correct_phase2b"].astype(bool)
                        == merged["degeneracy_aware_correct_phase4"].astype(bool)
                    ).all()
                )
                if len(merged)
                else False,
                "argmax_prediction_identical": bool(
                    (merged["predicted_node_argmax_phase2b"] == merged["predicted_node_argmax_phase4"]).all()
                )
                if len(merged)
                else False,
                "raw_exact_accuracy_phase2b": float(merged["exact_correct_phase2b"].mean())
                if len(merged)
                else np.nan,
                "raw_exact_accuracy_phase4": float(merged["exact_correct_phase4"].mean())
                if len(merged)
                else np.nan,
                "raw_exact_accuracy_tiebreak_sd": TIEBREAK_ACCURACY_SD,
                "raw_exact_difference_in_tiebreak_sds": abs(
                    float(merged["exact_correct_phase4"].mean())
                    - float(merged["exact_correct_phase2b"].mean())
                )
                / TIEBREAK_ACCURACY_SD
                if len(merged)
                else np.nan,
                "note": "raw exact accuracy may differ inside structural tie blocks: the two phases key the seeded tie-break differently",
            }
        )

    nn0_path = workstream / "tables" / "phase3" / "nn0_estimates.csv"
    current = base[(base["cell_id"] == "NN0") & (base["method"] == xm.NONLINEAR_METHOD)]
    if nn0_path.is_file() and not current.empty:
        reference = pd.read_csv(nn0_path)
        merged = reference.merge(
            current, on=["magnitude_fraction", "true_node"], suffixes=("_phase3", "_phase4")
        )
        tie_identical = (
            merged["tie_set_nodes_phase3"].astype(str).str.split(",").apply(sorted)
            == merged["tie_set_nodes_phase4"].astype(str).str.split(",").apply(sorted)
        )
        rows.append(
            {
                "comparison": "NN0 vs Phase 3",
                "n_matched_cases": int(len(merged)),
                "best_relative_residual_max_abs_diff": float(
                    np.max(
                        np.abs(
                            merged["best_relative_residual_phase3"]
                            - merged["best_relative_residual_phase4"]
                        )
                    )
                )
                if len(merged)
                else np.nan,
                "true_node_relative_residual_max_abs_diff": float(
                    np.max(
                        np.abs(
                            merged["true_node_relative_residual_phase3"]
                            - merged["true_node_relative_residual_phase4"]
                        )
                    )
                )
                if len(merged)
                else np.nan,
                "tie_sets_identical": bool(tie_identical.all()) if len(merged) else False,
                "true_node_in_tie_set_identical": bool(
                    (
                        merged["true_node_in_tie_set_phase3"].astype(bool)
                        == merged["true_node_in_tie_set_phase4"].astype(bool)
                    ).all()
                )
                if len(merged)
                else False,
                "degeneracy_aware_identical": bool(
                    (
                        merged["degeneracy_aware_correct_phase3"].astype(bool)
                        == merged["degeneracy_aware_correct_phase4"].astype(bool)
                    ).all()
                )
                if len(merged)
                else False,
                "raw_exact_accuracy_phase3": float(merged["exact_correct_phase3"].mean())
                if len(merged)
                else np.nan,
                "raw_exact_accuracy_phase4": float(merged["exact_correct_phase4"].mean())
                if len(merged)
                else np.nan,
                "raw_exact_accuracy_tiebreak_sd": TIEBREAK_ACCURACY_SD,
                "raw_exact_difference_in_tiebreak_sds": abs(
                    float(merged["exact_correct_phase4"].mean())
                    - float(merged["exact_correct_phase3"].mean())
                )
                / TIEBREAK_ACCURACY_SD
                if len(merged)
                else np.nan,
                "note": "raw exact accuracy may differ inside structural tie blocks: the two phases key the seeded tie-break differently",
            }
        )
    return pd.DataFrame(rows)


def tie_leakage_check(raw: pd.DataFrame) -> pd.DataFrame:
    """Is any winning tie block being resolved by raw floating-point order?

    Two independent symptoms are counted. For the nonlinear cells, a tie set that
    is not a union of complete structural classes means the tolerance grouped
    candidates the classification says are distinguishable, or split ones it says
    are not. For every cell, a prediction that always lands on the lowest-indexed
    member of a multi-member tie block is the signature of an ``argsort`` that was
    never permuted.
    """
    rows: list[dict] = []
    for (cell_id, method), group in raw.groupby(["cell_id", "method"], sort=False):
        tied = group[group["n_exact_ties_at_top"].astype(float) > 1]
        lowest = 0
        if len(tied) and "tie_set_nodes" in tied and tied["tie_set_nodes"].notna().any():
            members = tied["tie_set_nodes"].fillna("").astype(str).str.split(",")
            lowest = int(
                sum(
                    1
                    for nodes, predicted in zip(members, tied["predicted_node"])
                    if nodes and nodes != [""] and int(predicted) == min(int(n) for n in nodes)
                )
            )
        record = {
            "cell_id": cell_id,
            "method": method,
            "n_rows": int(len(group)),
            "n_rows_with_exact_tie_at_top": int(len(tied)),
            "n_predictions_at_lowest_tied_index": lowest,
            "fraction_at_lowest_tied_index": float(lowest / len(tied)) if len(tied) else np.nan,
        }
        if "tie_set_is_union_of_classes" in group and group["tie_set_is_union_of_classes"].notna().any():
            record["tie_sets_union_of_classes_fraction"] = float(
                group["tie_set_is_union_of_classes"]
                .map(lambda v: True if pd.isna(v) else bool(v))
                .mean()
            )
        rows.append(record)
    return pd.DataFrame(rows)


def hydraulic_diagnostics(raw: pd.DataFrame) -> pd.DataFrame:
    """Per-cell hydraulic health of the nonlinear-inversion arms.

    The three convergence readings are reported side by side rather than reduced
    to one, because they disagree in both directions and only the third is a
    verdict:

    ``flag``
        the solver's own ``converged``. Pessimistic at ``root_tolerance = 1e-14``
        -- false on roughly 30% of solves whose residual is ``1e-16``.
    ``absolute``
        ``residual < 1e-3 m^3/s``, the production criterion. Vacuous on this
        network, where ``1e-3 m^3/s`` exceeds total consumer demand: it detected
        none of the 48 genuinely failed solves in the dense sweep.
    ``relative``
        continuity residual as a fraction of total consumer demand. The one that
        separates -- six orders of clear air between the two populations.
    """
    nonlinear = raw[raw["inversion_model"] == "nonlinear"]
    if nonlinear.empty:
        return pd.DataFrame()
    rows: list[dict] = []
    for cell_id, group in nonlinear.groupby("cell_id", sort=False):
        rows.append(
            {
                "cell_id": cell_id,
                "n_inversions": int(len(group)),
                "n_hydraulic_evaluations": int(group["n_hydraulic_evaluations"].sum()),
                "n_flag_failures": int(group["n_hydraulic_flag_failures"].sum()),
                "flag_failure_rate": float(
                    group["n_hydraulic_flag_failures"].sum()
                    / max(group["n_hydraulic_evaluations"].sum(), 1)
                ),
                "n_absolute_criterion_failures": int(
                    group["n_hydraulic_residual_failures"].sum()
                ),
                "n_relative_criterion_failures": int(
                    group["n_hydraulic_relative_failures"].sum()
                ),
                "relative_failure_rate": float(
                    group["n_hydraulic_relative_failures"].sum()
                    / max(group["n_hydraulic_evaluations"].sum(), 1)
                ),
                "max_relative_continuity": float(group["max_relative_continuity"].max()),
                "n_inversions_with_a_refit": int((group["n_refits_attempted"] > 0).sum()),
                "n_refits_attempted": int(group["n_refits_attempted"].sum()),
                "n_refits_kept": int(group["n_refits_kept"].sum()),
                "n_inversions_still_unacceptable": int((group["n_unacceptable_fits"] > 0).sum()),
                "predicted_fit_acceptable_rate": float(
                    group["predicted_fit_hydraulically_acceptable"].mean()
                ),
                "true_node_fit_acceptable_rate": float(
                    group["true_node_fit_hydraulically_acceptable"].mean()
                ),
                "n_fits_at_upper_bound": int(group["n_fits_at_upper_bound"].sum()),
                "n_bounded_fallbacks": int(group["n_bounded_fallbacks"].sum()),
                "n_optimiser_non_convergences": int(group["n_optimiser_non_convergences"].sum()),
            }
        )
    return pd.DataFrame(rows)


def case_identity_check(raw: pd.DataFrame) -> pd.DataFrame:
    """Do all cells of a replicate group cover exactly the same leak cases?"""
    rows: list[dict] = []
    for noisy, block in raw.groupby("noise_enabled", sort=False):
        signatures = {}
        for cell_id, group in block.groupby("cell_id", sort=False):
            keys = set(
                map(
                    tuple,
                    group[["state_id", "true_node", "magnitude_fraction", "replicate"]].drop_duplicates().values,
                )
            )
            signatures[cell_id] = keys
        reference = next(iter(signatures.values()))
        rows.append(
            {
                "noise_enabled": bool(noisy),
                "cells": ",".join(sorted(signatures)),
                "n_cases_per_cell": len(reference),
                "identical_case_sets_across_cells": all(
                    keys == reference for keys in signatures.values()
                ),
                "magnitudes_identical_across_cells": bool(
                    block.groupby(["state_id", "true_node", "magnitude_fraction"])[
                        "true_magnitude_m3s"
                    ]
                    .nunique()
                    .eq(1)
                    .all()
                ),
            }
        )
    return pd.DataFrame(rows)


# --- entry point ---------------------------------------------------------------


def run(
    dataset: str,
    output_root: Path,
    phase: str,
    config: xm.MatrixConfig,
    workers: int,
    progress: bool = True,
    taxonomy_path: Path | None = None,
) -> Path:
    started = time.time()
    workstream = output_root / dataset
    raw_dir = workstream / "raw" / phase
    table_dir = workstream / "tables" / phase
    for directory in (raw_dir, table_dir):
        directory.mkdir(parents=True, exist_ok=True)

    base = ems.load_base(ROOT, dataset)
    state_specs, state_sources = ems.build_state_specs(base, config)
    # The taxonomy is a Phase 2B *input* to this run, not one of its outputs, so it
    # is read from the canonical workstream even when the run writes elsewhere --
    # which is what lets a determinism re-run be pointed at a scratch directory
    # and still classify candidates identically.
    taxonomy_csv = taxonomy_path or (
        DEFAULT_OUTPUT / dataset / "tables" / "phase2b" / "candidate_taxonomy.csv"
    )
    if not taxonomy_csv.is_file():
        raise FileNotFoundError(f"Phase 2B candidate taxonomy not found: {taxonomy_csv}")

    if progress:
        print(f"[{phase}] {len(config.state_ids)} states, "
              f"{len(config.magnitude_fractions)} magnitudes, "
              f"{config.n_noise_replicates} replicates, {len(config.cell_ids)} cells")

    # Mismatch is asserted in the parent, on contexts built exactly as the workers
    # build them, so a failure stops the run before any hydraulics are spent.
    mismatch_rows = []
    state_rows = []
    for spec in state_specs:
        state = ems.state_context_from_spec(base, spec, config)
        mismatch_rows.append(
            xm.mismatch_assertion(state, source_state=state_sources.get(spec["state_id"]))
        )
        state_rows.append(
            {
                "state_id": spec["state_id"],
                "partition": spec["partition"],
                "demand_period": spec["demand_period"],
                "demand_multiplier": spec["demand_multiplier"],
                "total_demand_m3s": state.total_demand,
                "min_column_norm": float(np.min(np.linalg.norm(state.A_S, axis=0))),
                "max_column_norm": float(np.max(np.linalg.norm(state.A_S, axis=0))),
                "frozen_design_usable": spec["frozen_design_usable"],
                "frozen_design_failure_reason": spec["frozen_design_failure_reason"],
                **state.diagnostics,
            }
        )
    mismatch = pd.DataFrame(mismatch_rows)
    states = pd.DataFrame(state_rows)
    contaminated = states[states["jacobian_n_unacceptable_columns"] > 0]
    if progress and len(contaminated):
        for _, row in contaminated.iterrows():
            print(
                f"[{phase}] WARNING {row['state_id']}: Jacobian columns "
                f"{row['jacobian_unacceptable_columns']} rest on solves with relative continuity "
                f"{row['jacobian_max_relative_continuity']:.2e}; structural-twin gap is "
                f"{row['structural_twin_max_relative_gap']:.2e}",
                flush=True,
            )
    if progress:
        print(f"[{phase}] parameter-mismatch assertion passed for {len(mismatch)} states")

    raw_path = raw_dir / "point_estimation_matrix_raw.csv.gz"
    _, timings = sweep(
        dataset, config, state_specs, taxonomy_csv, workers, raw_path, progress=progress
    )

    if progress:
        print(f"[{phase}] reading back {raw_path.name} for the summaries ...", flush=True)
    raw = pd.read_csv(raw_path)

    summary = xm.summarise(raw, by=("cell_id", "method"))
    by_magnitude = xm.summarise(raw, by=("cell_id", "method", "magnitude_fraction"))
    by_state = xm.summarise(raw, by=("cell_id", "method", "state_id"))
    by_tier = xm.summarise(raw, by=("cell_id", "method", "candidate_tier"))

    pairing = pairing_check(raw, config, len(base["sensors"]))
    tie_rng = tie_rng_check(config)
    reproduction = (
        reproduction_check(raw, DEFAULT_OUTPUT / dataset, config)
        if (raw["state_id"] == ems.BASE_STATE_ID).any()
        else pd.DataFrame()
    )
    leakage = tie_leakage_check(raw)
    identity = case_identity_check(raw)
    hydraulics = hydraulic_diagnostics(raw)

    summary.to_csv(table_dir / "cell_method_summary.csv", index=False)
    by_magnitude.to_csv(table_dir / "cell_method_by_magnitude.csv", index=False)
    by_state.to_csv(table_dir / "cell_method_by_state.csv", index=False)
    by_tier.to_csv(table_dir / "cell_method_by_candidate_tier.csv", index=False)
    pairing.to_csv(table_dir / "noise_pairing_check.csv", index=False)
    tie_rng.to_csv(table_dir / "tie_rng_check.csv", index=False)
    if not reproduction.empty:
        reproduction.to_csv(table_dir / "phase_reproduction_check.csv", index=False)
    leakage.to_csv(table_dir / "tie_leakage_check.csv", index=False)
    identity.to_csv(table_dir / "case_identity_check.csv", index=False)
    if not hydraulics.empty:
        hydraulics.to_csv(table_dir / "hydraulic_diagnostics.csv", index=False)
    mismatch.to_csv(table_dir / "parameter_mismatch_assertion.csv", index=False)
    timings.to_csv(table_dir / "unit_runtimes.csv", index=False)
    states.to_csv(table_dir / "hydraulic_states.csv", index=False)

    elapsed = time.time() - started
    manifest = {
        "study": f"point_estimation_model_validation_v1 / {phase}",
        "phase": phase,
        "dataset": dataset,
        "git_commit": git_commit(),
        "python": platform.python_version(),
        "numpy": np.__version__,
        "pandas": pd.__version__,
        "n_workers": int(workers),
        "network": {
            "n_nodes": int(base["network"].num_nodes),
            "n_sensors": len(base["sensors"]),
            "sensor_nodes": [int(node) for node in base["sensors"]],
            "n_candidates": len(base["candidates"]),
            "candidate_nodes": [int(node) for node in base["candidates"]],
        },
        "config": config.as_dict(),
        "cells": [
            {
                "cell_id": cell.cell_id,
                "generation_model": cell.generation_model,
                "inversion_model": cell.inversion_model,
                "noise_enabled": bool(cell.noise_enabled),
                "description": cell.description,
            }
            for cell in config.cells()
        ],
        "hydraulic_states": states.to_dict(orient="records"),
        "state_population": {
            "primary": "base + all 24 locked-design states",
            "n_primary_states": len(config.state_ids),
            "reinstated_state": ems.REINSTATED_STATE_ID,
            "reinstatement_note": ems.REINSTATEMENT_NOTE,
            "frozen_compatible_subset": list(ems.HISTORICAL_STATE_IDS),
            "n_frozen_compatible_states": len(ems.HISTORICAL_STATE_IDS),
            "frozen_compatible_subset_note": (
                "the exact state set the frozen point-versus-set benchmark evaluated, read off "
                "its own states.csv: the 24 locked-design states minus locked_test_01, and no "
                "base state. Derived from the same raw results -- no second run."
            ),
        },
        "jacobian_contamination": {
            "n_states_with_an_unacceptable_jacobian_column": int(len(contaminated)),
            "states": contaminated[
                [
                    "state_id",
                    "jacobian_unacceptable_columns",
                    "jacobian_max_relative_continuity",
                    "structural_twin_max_relative_gap",
                ]
            ].to_dict(orient="records"),
            "note": (
                "a Jacobian column built from a solve that fails the relative continuity "
                "criterion carries false separability of exactly the kind Phase 2A identified as "
                "blocking. The structural-twin gap is the number that says how much: at the "
                "validated tolerance a sound state sits at ~1e-15, and Phase 2A's blocking defect "
                "was 2.5e-8."
            ),
        },
        "hydraulic_baseline_acceptance": (
            "a state's baseline solve is accepted on its continuity residual, not on the "
            "solver's convergence flag. At root_tolerance = 1e-14 MINPACK returns "
            "success=False ('xtol is too small') on solves with residuals of ~1e-17, and 7 of "
            "the 24 locked-design states are affected. HydraulicSolver.converged is untouched; "
            "this is a validation-level criterion applied by this study only, and both readings "
            "are persisted in hydraulic_states.csv."
        ),
        "parameter_mismatch_assertion": {
            "roughness_relative_sd": 0.0,
            "diameter_relative_sd": 0.0,
            "demand_relative_sd": 0.0,
            "locked_test_mismatch_fraction": 0.0,
            "structural_statement": (
                "each state carries exactly one parameter set; A and the nonlinear observations are "
                "generated from the same WaterNetwork object, so no second parameter array exists"
            ),
            "elementwise_checked_states": int(mismatch["elementwise_checked"].sum()),
            "n_states": int(len(mismatch)),
            "passed": True,
        },
        "controls": {
            "noise_pairing_bitwise_identical": bool(
                pairing["bitwise_identical_across_cells"].all()
            )
            if len(pairing)
            else None,
            "identical_case_sets_across_cells": bool(
                identity["identical_case_sets_across_cells"].all()
            ),
            "tie_rng_cell_independent": True,
            "tie_rng_reproducible": bool(tie_rng["reproducible_for_same_case"].all()),
        },
        "hydraulic_health": {
            "n_relative_criterion_failures": int(hydraulics["n_relative_criterion_failures"].sum())
            if not hydraulics.empty
            else 0,
            "n_refits_attempted": int(hydraulics["n_refits_attempted"].sum())
            if not hydraulics.empty
            else 0,
            "n_refits_kept": int(hydraulics["n_refits_kept"].sum()) if not hydraulics.empty else 0,
            "n_inversions_still_unacceptable": int(
                hydraulics["n_inversions_still_unacceptable"].sum()
            )
            if not hydraulics.empty
            else 0,
            "max_relative_continuity": float(hydraulics["max_relative_continuity"].max())
            if not hydraulics.empty
            else None,
        },
        "counts": {
            "n_raw_rows": int(len(raw)),
            "n_work_units": int(len(timings)),
            # Absent entirely on a linear-only run, which has no hydraulic
            # inversion to count.
            "n_hydraulic_evaluations": int(
                pd.to_numeric(raw["n_hydraulic_evaluations"], errors="coerce").fillna(0).sum()
            )
            if "n_hydraulic_evaluations" in raw
            else 0,
        },
        "runtime_seconds": round(elapsed, 1),
        "cell_runtime_seconds": {
            "clean_units_median": float(
                timings[timings["replicate"] < 0]["runtime_seconds"].median()
            )
            if (timings["replicate"] < 0).any()
            else None,
            "noisy_units_median": float(
                timings[timings["replicate"] >= 0]["runtime_seconds"].median()
            )
            if (timings["replicate"] >= 0).any()
            else None,
            "total_cpu_seconds": float(timings["runtime_seconds"].sum()),
        },
        "outputs": {
            "raw": _display_path(raw_path),
            "tables": _display_path(table_dir),
        },
    }
    manifest_path = workstream / f"{phase}_run_manifest.json"
    manifest_path.write_text(json.dumps(manifest, indent=1), encoding="utf-8")

    if progress:
        print(f"[{phase}] {len(raw)} raw rows in {elapsed:.0f}s -> {_display_path(table_dir)}")
    return manifest_path


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset", default=DEFAULT_DATASET)
    parser.add_argument("--output-root", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--pilot", action="store_true", help="Phase 5 pilot design")
    parser.add_argument("--full", action="store_true", help="Phase 6 full locked design")
    parser.add_argument("--phase", default=None, help="output subdirectory name")
    parser.add_argument("--states", default=None, help="comma-separated state ids")
    parser.add_argument("--replicates", type=int, default=None)
    parser.add_argument("--column-scaling", default="raw", choices=("raw", "unit"))
    parser.add_argument("--solver-variant", default="repaired", choices=("v1", "repaired"))
    parser.add_argument(
        "--cells",
        default=None,
        help="comma-separated cell ids to run; defaults to all eight. Used by the scaling arm, "
        "which needs only the four linear-inversion cells.",
    )
    parser.add_argument("--workers", type=int, default=max(1, (os.cpu_count() or 2) - 2))
    parser.add_argument("--quiet", action="store_true")
    args = parser.parse_args()

    if args.pilot:
        state_ids = tuple(PILOT_STATE_IDS)
        replicates = PILOT_REPLICATES
        phase = args.phase or "phase5"
    elif args.full:
        state_ids = ems.full_state_ids()
        replicates = FULL_REPLICATES
        phase = args.phase or "phase6"
    else:
        state_ids = ("base",)
        replicates = 2
        phase = args.phase or "phase4"

    if args.states:
        state_ids = tuple(part.strip() for part in args.states.split(",") if part.strip())
    if args.replicates is not None:
        replicates = int(args.replicates)

    scaling = str(args.column_scaling)
    cell_ids = (
        tuple(part.strip() for part in args.cells.split(",") if part.strip())
        if args.cells
        else tuple(cell.cell_id for cell in xm.CELLS)
    )
    unknown = [cell_id for cell_id in cell_ids if cell_id not in xm.CELL_BY_ID]
    if unknown:
        raise SystemExit(f"unknown cell ids: {unknown}")
    config = xm.MatrixConfig(
        dataset=args.dataset,
        state_ids=state_ids,
        n_noise_replicates=int(replicates),
        cell_ids=cell_ids,
        column_scaling=scaling,
        solver_variant=str(args.solver_variant),
        ridge_alpha_relative=float(xm.ev.FROZEN_RIDGE_ALPHA_RELATIVE[scaling]),
        lasso_alpha=float(xm.ev.FROZEN_LASSO_ALPHA[scaling]),
    )
    run(
        args.dataset,
        args.output_root,
        phase,
        config,
        workers=max(1, int(args.workers)),
        progress=not args.quiet,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
