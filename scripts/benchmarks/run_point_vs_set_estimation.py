#!/usr/bin/env python3
"""Run the point-versus-set estimation comparison on a fixed sensor layout.

This is an **evaluation-only** study. Nothing about the estimators, the sensor
placement, the network geometry, or the hydraulic model changes: the sensor
layout is read from the dataset and held fixed, and every estimator is used at
settings frozen before the validation and locked-test partitions are opened.

What the runner produces is one long table plus the full score vector for every
row. Every metric in the analysis layer is then a pure function of that table, so
a set rule, a tolerance, a threshold, or an added metric can be changed and all
figures regenerated without re-running a single inversion.

Design
------
Factor grid, per dataset:

======================  ==========================================  =====
Factor                  Levels                                      Count
======================  ==========================================  =====
Hydraulic state         6 design / 6 validation / 12 locked test       24
Leak node               every leak-eligible candidate                  44
Leak magnitude          0.05 / 0.10 / 0.20 of nominal total demand      3
Noise replicate         independent draws, shared across estimators     30
Estimator               NNLS, nearest-signature, Ridge, LASSO, oracle    5
======================  ==========================================  =====

``oracle_ml`` is the known-magnitude matched filter: the Bayes-optimal single-leak
decision rule for this sensor set and noise level. It is not a deployable method
and is never reported as one. It is here so that an exact-node accuracy can be
read against what is *achievable* rather than against 100%.

Noise is drawn **once** per (state, replicate) and shared by every estimator, so
every contrast is paired and a paired bootstrap can halve the interval width for
free. Scenarios whose hydraulic solve fails are logged as rows and stay in their
denominators; they are never silently retried or dropped.

Hyperparameter discipline
-------------------------
Ridge and LASSO need a penalty. Both are selected on the **design** partition
only, over a declared grid, and then frozen into the run config before the
validation or locked-test partitions are touched. NNLS and nearest-signature have
no free parameter. The selection criterion is exact-node accuracy, which is the
choice most favourable to the regularised estimators, so any underperformance
they show later cannot be dismissed as a tuning artefact.

Outputs (under ``results/workstreams/point_vs_set_estimation_v1/<dataset>/``)::

    trials.csv.gz         one row per scenario x replicate x estimator
    scores.npy            (n_rows, n_candidates) float32, row-aligned to trials
    order.npy             (n_rows, n_candidates) int8 tie-broken ranking
    precompute.npz        D_hop, D_len, per-state separability and family labels
    run_config.json       every setting, grid, and selected value
    failures.csv          hydraulic, solver-fallback, and convergence failures
    states.csv            per-state provenance and usability
"""

from __future__ import annotations

import argparse
import json
import sys
import time
import zlib
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
for _path in (ROOT / "scripts", ROOT / "forward-model-refined", ROOT / "inverse-model"):
    if str(_path) not in sys.path:
        sys.path.insert(0, str(_path))

from research_pipeline import point_set_estimation as pse  # noqa: E402
from research_pipeline.pilot_evaluation import generate_state_observations  # noqa: E402
from research_pipeline.pilot_masks import build_default_masks  # noqa: E402
from research_pipeline.pilot_objectives import whiten_columns  # noqa: E402
from research_pipeline.pilot_state_generator import (  # noqa: E402
    PilotStateConfig,
    generate_states,
)
from research_pipeline.research_analysis import load_network_graph  # noqa: E402
from utils.loaders import load_network_from_json  # noqa: E402

# Frozen study parameters. Declared here, echoed into run_config.json, and not
# reachable from the command line, so a run cannot quietly differ from its record.
MAGNITUDE_FRACTIONS: tuple[float, ...] = (0.05, 0.10, 0.20)
N_NOISE_REPLICATES: int = 30
SENSOR_NOISE_SD: float = 1e-4
DETECTION_THRESHOLD_SIGMA: float = 3.0
STUDY_SEED: int = 20260814
TIEBREAK_SEED: int = 20260815

#: Ratified before any result was inspected. Any point estimate more than five
#: pipes from the leak on a network of hop diameter 19 is a catastrophic miss.
D_CAT_HOPS: int = 5

#: Cosine thresholds for the ambiguity-family sensitivity sweep.
FAMILY_THRESHOLDS: tuple[float, ...] = (0.95, 0.98, 0.99)

#: Design-partition grids. Selection happens once, then the value is frozen.
RIDGE_ALPHA_RELATIVE_GRID: tuple[float, ...] = (1e-10, 1e-8, 1e-6, 1e-5, 1e-4, 1e-3, 1e-2, 1e-1, 1.0)
LASSO_ALPHA_GRID: tuple[float, ...] = (1e-12, 1e-11, 1e-10, 1e-9, 1e-8, 1e-7, 1e-6)

DEFAULT_DATASET = "titahi_bay_gloaming_hill_n45_sensors12"


def state_seed(state_id: str, salt: int) -> int:
    """Deterministic per-state seed.

    ``hash()`` on a ``str`` is salted per interpreter process, so using it here
    would make the run irreproducible between invocations while looking perfectly
    deterministic inside any single one. CRC32 is stable across processes and
    platforms, which is what the bit-for-bit reproduction check requires.
    """
    digest = zlib.crc32(state_id.encode("utf-8"))
    return int((digest ^ (int(salt) & 0xFFFFFFFF)) % (2**32))


def load_dataset(dataset: str):
    """Load the network, fixed sensor layout, candidate masks, and pipe graph."""
    dataset_dir = ROOT / "data" / "current" / dataset
    if not dataset_dir.is_dir():
        raise FileNotFoundError(f"dataset not found: {dataset_dir}")
    network = load_network_from_json(dataset_dir / "network.json")
    sensors = pd.read_csv(dataset_dir / "sensor_nodes.csv")["sensor_node"].astype(int).tolist()
    masks = build_default_masks(network.num_nodes)
    _, graph, _, node_ids = load_network_graph(dataset_dir / "network.json")
    return network, sensors, masks, graph, [int(n) for n in node_ids], dataset_dir


def build_geometry(graph, node_ids: list[int], leak_nodes: list[int]) -> pse.NetworkGeometry:
    """Precompute both distance matrices and the pipe-incidence structure."""
    hop, length = pse.build_distance_matrices(graph, node_ids)
    pse.assert_distance_contract(hop, "D_hop")
    pse.assert_distance_contract(length, "D_len")
    ends, lengths, _ = pse.incident_length_lookup(graph, node_ids)
    position = {node: index for index, node in enumerate(node_ids)}
    candidate_positions = np.asarray([position[int(n)] for n in leak_nodes], dtype=int)
    return pse.NetworkGeometry(
        node_ids=node_ids,
        candidate_positions=candidate_positions,
        hop_all=hop,
        length_all=length,
        edge_ends=ends,
        edge_lengths=lengths,
    )


def state_observations(network, state, leak_nodes: list[int]):
    """Clean all-node residuals plus scenario descriptors for one hydraulic state."""
    return generate_state_observations(network, state, leak_nodes, MAGNITUDE_FRACTIONS)


def select_hyperparameters(
    network,
    design_states: list,
    leak_nodes: list[int],
    sensors: list[int],
    hop_candidates: np.ndarray,
    column_scaling: str = "raw",
    solver_variant: str = "v1",
) -> tuple[float, float, pd.DataFrame]:
    """Choose the Ridge and LASSO penalties on the design partition only.

    Returns ``(ridge_alpha_relative, lasso_alpha, sweep_table)``. Two noise
    replicates per design state are enough to rank a smooth one-dimensional grid,
    and using more would spend locked-test-equivalent effort on a tuning step.

    The selection is repeated independently for every ``(column_scaling,
    solver_variant)`` pair rather than inherited. An absolute ``alpha`` means a
    different amount of shrinkage once the columns are unit-norm, and a penalty
    tuned against a solver that stops at an iteration cap is partly tuned against
    that cap; carrying either across would confound the arm it was carried into.
    """
    blocks = []
    for state in design_states:
        if not state.usable:
            continue
        clean, scenarios, _ = state_observations(network, state, leak_nodes)
        if not scenarios:
            continue
        A_S = np.asarray(state.A_nominal, dtype=float)[sensors, :][:, leak_nodes]
        truth = np.asarray([leak_nodes.index(s["leak_node"]) for s in scenarios], dtype=int)
        rng = np.random.default_rng(state_seed(state.state_id, STUDY_SEED + 1))
        for _ in range(2):
            Y = (clean + rng.normal(0.0, SENSOR_NOISE_SD, clean.shape))[:, sensors]
            blocks.append((A_S, Y, truth))

    rows: list[dict] = []

    def _accuracy(scores_blocks: list[np.ndarray], truths: list[np.ndarray]) -> tuple[float, float]:
        errors = []
        rng = np.random.default_rng(TIEBREAK_SEED)
        for scores, truth in zip(scores_blocks, truths):
            order, _, _ = pse.ranked_order_with_tiebreak(scores, rng)
            errors.append(hop_candidates[truth, order[:, 0]])
        stacked = np.concatenate(errors)
        return float(np.mean(stacked == 0.0)), float(np.mean(stacked <= 2.0))

    truths = [truth for _, _, truth in blocks]

    for method, grid, field in (
        ("ridge", RIDGE_ALPHA_RELATIVE_GRID, "ridge_alpha_relative"),
        ("lasso", LASSO_ALPHA_GRID, "lasso_alpha"),
    ):
        for alpha in grid:
            config = pse.ScoreConfig(
                noise_sd=SENSOR_NOISE_SD,
                column_scaling=column_scaling,
                solver_variant=solver_variant,
                **{field: float(alpha)},
            )
            scored = []
            unconverged = 0
            n_rows = 0
            for A_S, Y, _ in blocks:
                scores, diagnostics = pse.score_vectors_with_diagnostics(method, A_S, Y, config)
                scored.append(scores)
                unconverged += int(diagnostics["n_unconverged"])
                n_rows += int(diagnostics["n_rows"])
            exact, within2 = _accuracy(scored, truths)
            rows.append(
                {
                    "method": method,
                    "parameter": float(alpha),
                    "exact_accuracy": exact,
                    "within_2_hop": within2,
                    "column_scaling": column_scaling,
                    "solver_variant": solver_variant,
                    "n_design_rows": int(n_rows),
                    "unconverged_rate": float(unconverged / max(n_rows, 1)),
                }
            )

    sweep = pd.DataFrame(rows)
    ridge_rows = sweep[sweep["method"] == "ridge"]
    lasso_rows = sweep[sweep["method"] == "lasso"]
    ridge_alpha = float(ridge_rows.loc[ridge_rows["exact_accuracy"].idxmax(), "parameter"])
    lasso_alpha = float(lasso_rows.loc[lasso_rows["exact_accuracy"].idxmax(), "parameter"])
    return ridge_alpha, lasso_alpha, sweep


def run(
    dataset: str,
    output_root: Path,
    progress: bool = True,
    column_scaling: str = "raw",
    solver_variant: str = "v1",
) -> Path:
    """Execute the full grid for one dataset and write the evidence package."""
    started = time.time()
    network, sensors, masks, graph, node_ids, dataset_dir = load_dataset(dataset)
    leak_nodes = masks.leak_candidate_indices()
    n_candidates = len(leak_nodes)

    geometry = build_geometry(graph, node_ids, leak_nodes)
    hop_candidates = geometry.hop
    length_candidates = geometry.length

    state_config = PilotStateConfig(seed=STUDY_SEED)
    partitions = generate_states(network, masks, state_config, verbose=progress)
    all_states = list(partitions.design) + list(partitions.validation) + list(partitions.locked_test)

    if progress:
        print(f"[{dataset}] states generated: {len(all_states)} ({time.time() - started:.1f}s)")

    ridge_alpha, lasso_alpha, sweep = select_hyperparameters(
        network, list(partitions.design), leak_nodes, sensors, hop_candidates, column_scaling, solver_variant
    )
    config = pse.ScoreConfig(
        noise_sd=SENSOR_NOISE_SD,
        ridge_alpha_relative=ridge_alpha,
        lasso_alpha=lasso_alpha,
        column_scaling=column_scaling,
        solver_variant=solver_variant,
    )
    if progress:
        print(f"[{dataset}] design-selected ridge_alpha_rel={ridge_alpha:g} lasso_alpha={lasso_alpha:g}")

    critical = pse.separability_critical_distance()
    frames: list[pd.DataFrame] = []
    score_blocks: list[np.ndarray] = []
    order_blocks: list[np.ndarray] = []
    failures: list[dict] = []
    solver_diagnostics: list[dict] = []
    separability_by_state: dict[str, np.ndarray] = {}
    column_norms_by_state: dict[str, np.ndarray] = {}
    family_labels: dict[str, np.ndarray] = {}
    family_label_keys: list[str] = []
    tiebreak_rng = np.random.default_rng(TIEBREAK_SEED)

    for state in all_states:
        if not state.usable:
            failures.append({"state_id": state.state_id, "scope": "state", "reason": state.failure_reason or "unusable"})
            continue

        clean, scenarios, solve_failures = state_observations(network, state, leak_nodes)
        failures.extend({**failure, "scope": "scenario"} for failure in solve_failures)
        if not scenarios:
            continue

        A_state = np.asarray(state.A_nominal, dtype=float)
        A_S = A_state[sensors, :][:, leak_nodes]
        whitened = whiten_columns(A_state[sensors, :], SENSOR_NOISE_SD**2)

        column_norms_by_state[state.state_id] = np.linalg.norm(A_S, axis=0)

        separation = pse.separability_matrix(whitened, leak_nodes)
        separability_by_state[state.state_id] = separation.astype(np.float32)
        g_j = np.min(separation + np.diag(np.full(n_candidates, np.inf)), axis=1)

        labels: dict[str, np.ndarray] = {}
        for threshold in FAMILY_THRESHOLDS:
            tag = f"{int(round(threshold * 100))}"
            labels[f"single{tag}"] = pse.single_linkage_families(A_S, threshold)
            labels[f"clique{tag}"] = pse.complete_linkage_families(A_S, threshold)
        family_label_keys = sorted(labels)
        family_labels[state.state_id] = np.vstack([labels[key] for key in family_label_keys])

        truth_column = np.asarray([leak_nodes.index(s["leak_node"]) for s in scenarios], dtype=int)
        magnitudes = np.asarray([s["magnitude"] for s in scenarios], dtype=float)
        fractions = np.asarray([s["magnitude_fraction"] for s in scenarios], dtype=float)
        scenario_ids = np.asarray([s["scenario_id"] for s in scenarios])
        leak_node_array = np.asarray([s["leak_node"] for s in scenarios], dtype=int)

        # Separability set membership is magnitude-dependent: the same two columns
        # are confusable at a small leak and separable at a large one.
        confusable = np.zeros((len(scenarios), n_candidates), dtype=bool)
        for row, (truth, magnitude) in enumerate(zip(truth_column, magnitudes)):
            confusable[row] = (magnitude * separation[truth]) < critical
            confusable[row, truth] = True
        sep_group_size = confusable.sum(axis=1).astype(float)

        noise_rng = np.random.default_rng(state_seed(state.state_id, STUDY_SEED))

        for replicate in range(N_NOISE_REPLICATES):
            noise = noise_rng.normal(0.0, SENSOR_NOISE_SD, clean.shape)
            Y = (clean + noise)[:, sensors]
            observed_norm = np.linalg.norm(Y, axis=1)
            detection_floor = DETECTION_THRESHOLD_SIGMA * SENSOR_NOISE_SD * np.sqrt(len(sensors))
            abstained = (observed_norm < detection_floor).astype(float)

            for method in pse.SCORE_METHODS:
                scores, diagnostics = pse.score_vectors_with_diagnostics(
                    method, A_S, Y, config, magnitudes=magnitudes
                )
                n_fallback = int(diagnostics["n_fallback"])
                n_unconverged = int(diagnostics["n_unconverged"])
                solver_diagnostics.append(
                    {
                        "state_id": state.state_id,
                        "partition": state.partition,
                        "replicate_id": replicate,
                        "method": method,
                        "solver": diagnostics["solver"],
                        "n_rows": int(diagnostics["n_rows"]),
                        "n_fallback": n_fallback,
                        "n_unconverged": n_unconverged,
                        "max_kkt_violation": diagnostics["max_kkt_violation"],
                        "median_kkt_violation": diagnostics["median_kkt_violation"],
                    }
                )
                # Two distinct failure modes, logged under two distinct scopes. v1
                # reported both through one channel called "solver_fallback", which
                # made the NNLS fallback rate and the LASSO non-convergence rate
                # indistinguishable in the run report.
                if n_fallback:
                    failures.append(
                        {
                            "state_id": state.state_id,
                            "scope": "solver_fallback",
                            "method": method,
                            "replicate_id": replicate,
                            "reason": "primary numerical route failed; documented alternative used",
                            "count": int(n_fallback),
                        }
                    )
                if n_unconverged:
                    failures.append(
                        {
                            "state_id": state.state_id,
                            "scope": "solver_nonconvergence",
                            "method": method,
                            "replicate_id": replicate,
                            "reason": f"KKT stationarity residual above {pse.KKT_TOLERANCE:g} after the solve returned",
                            "count": int(n_unconverged),
                        }
                    )
                order, ties_exact, ties_near = pse.ranked_order_with_tiebreak(scores, tiebreak_rng)
                n_hat = order[:, 0]
                point_hop = hop_candidates[truth_column, n_hat]
                point_len = length_candidates[truth_column, n_hat]
                rank = pse.true_node_rank(order, truth_column)

                frame = pd.DataFrame(
                    {
                        "state_id": state.state_id,
                        "partition": state.partition,
                        "demand_period": state.demand_period,
                        "is_model_mismatch": state.is_model_mismatch,
                        "scenario_id": scenario_ids,
                        "replicate_id": replicate,
                        "method": method,
                        "true_node": leak_node_array,
                        "true_column": truth_column,
                        "magnitude": magnitudes,
                        "magnitude_fraction": fractions,
                        "n_hat_column": n_hat.astype(int),
                        "n_hat_node": np.asarray(leak_nodes, dtype=int)[n_hat],
                        "point_error_hop": point_hop,
                        "point_error_len_m": point_len,
                        "true_rank": rank,
                        "tie_multiplicity_exact": ties_exact,
                        "tie_multiplicity_near": ties_near,
                        "abstained": abstained,
                        "residual_norm": observed_norm,
                        "nearest_competitor_separation": g_j[truth_column],
                        "n_fallback": int(n_fallback),
                        "n_unconverged": int(n_unconverged),
                    }
                )
                for tolerance in (0, 1, 2):
                    frame[f"tolerant_rank_d{tolerance}"] = pse.distance_tolerant_rank(
                        order, truth_column, hop_candidates, tolerance
                    )

                rows = np.arange(len(scenarios))
                frame["sep_same_group"] = confusable[rows, n_hat]
                frame["sep_group_size"] = sep_group_size
                for threshold in FAMILY_THRESHOLDS:
                    tag = f"{int(round(threshold * 100))}"
                    for construction in ("single", "clique"):
                        label = labels[f"{construction}{tag}"]
                        sizes = pse.family_sizes(label)
                        frame[f"{construction}{tag}_same_group"] = label[truth_column] == label[n_hat]
                        frame[f"{construction}{tag}_group_size"] = sizes[truth_column].astype(float)

                frames.append(frame)
                score_blocks.append(scores.astype(np.float32))
                order_blocks.append(order.astype(np.int8))

        if progress:
            print(
                f"  [{dataset}] {state.state_id} ({state.partition}) "
                f"{len(scenarios)} scenarios x {N_NOISE_REPLICATES} replicates "
                f"[{time.time() - started:.0f}s]"
            )

    trials = pd.concat(frames, ignore_index=True)
    scores_array = np.vstack(score_blocks)
    order_array = np.vstack(order_blocks)
    if len(trials) != scores_array.shape[0] or len(trials) != order_array.shape[0]:
        raise RuntimeError("trial table and stored arrays are misaligned")
    trials.insert(0, "row_index", np.arange(len(trials), dtype=np.int64))

    suffix = "" if column_scaling == "raw" else f"__{column_scaling}cols"
    if solver_variant != "v1":
        suffix += f"__{solver_variant}"
    output = output_root / f"{dataset}{suffix}"
    output.mkdir(parents=True, exist_ok=True)
    # Gzipped CSV rather than parquet: the locked project environment carries no
    # pyarrow/fastparquet, and adding a dependency to run an evaluation layer is
    # not a trade this study is allowed to make. CSV also matches the format every
    # other result package in this repository already uses.
    trials.to_csv(output / "trials.csv.gz", index=False, compression="gzip")
    np.save(output / "scores.npy", scores_array)
    np.save(output / "order.npy", order_array)

    np.savez_compressed(
        output / "precompute.npz",
        hop_all=geometry.hop_all,
        length_all=geometry.length_all,
        candidate_positions=geometry.candidate_positions,
        leak_nodes=np.asarray(leak_nodes, dtype=int),
        node_ids=np.asarray(node_ids, dtype=int),
        edge_ends=geometry.edge_ends,
        edge_lengths=geometry.edge_lengths,
        separability=np.stack([separability_by_state[key] for key in sorted(separability_by_state)]),
        column_norms=np.stack([column_norms_by_state[key] for key in sorted(column_norms_by_state)]),
        family_labels=np.stack([family_labels[key] for key in sorted(family_labels)]),
    )
    # State ids and family-construction keys are written as text, not into the npz:
    # a string array there would force allow_pickle on every reader.
    pd.DataFrame(
        {"state_index": range(len(separability_by_state)), "state_id": sorted(separability_by_state)}
    ).to_csv(output / "precompute_state_index.csv", index=False)
    pd.DataFrame({"family_row": range(len(family_label_keys)), "construction": family_label_keys}).to_csv(
        output / "precompute_family_index.csv", index=False
    )

    pd.DataFrame(failures).to_csv(output / "failures.csv", index=False)
    pd.DataFrame([state.summary_row() for state in all_states]).to_csv(output / "states.csv", index=False)
    sweep.to_csv(output / "hyperparameter_sweep_design_partition.csv", index=False)

    # Per-(state, replicate, method) solver health, written as a table so the
    # convergence and fallback rates in any report are read from an artefact rather
    # than recomputed by whoever is writing the prose.
    diagnostics_frame = pd.DataFrame(solver_diagnostics)
    diagnostics_frame.to_csv(output / "solver_diagnostics.csv", index=False)
    solver_summary = (
        diagnostics_frame.groupby(["method", "solver"], dropna=False)
        .agg(
            n_solves=("n_rows", "sum"),
            n_fallback=("n_fallback", "sum"),
            n_unconverged=("n_unconverged", "sum"),
            max_kkt_violation=("max_kkt_violation", "max"),
        )
        .reset_index()
    )
    solver_summary["fallback_rate"] = solver_summary["n_fallback"] / solver_summary["n_solves"].clip(lower=1)
    solver_summary["unconverged_rate"] = solver_summary["n_unconverged"] / solver_summary["n_solves"].clip(lower=1)
    solver_summary.to_csv(output / "solver_summary.csv", index=False)

    # Two denominators, both reported. The first is the grid as designed; the
    # second subtracts scenarios whose hydraulic solve failed. Failed scenarios stay
    # in the failure log and in the first denominator -- they are not quietly
    # written out of the experiment -- but the row count can only match the second.
    n_usable_states = sum(1 for state in all_states if state.usable)
    n_hydraulic_failures = sum(1 for failure in failures if failure.get("scope") == "scenario")
    per_arm = len(pse.SCORE_METHODS) * N_NOISE_REPLICATES
    expected_rows_designed = n_usable_states * len(MAGNITUDE_FRACTIONS) * n_candidates * per_arm
    expected_rows = expected_rows_designed - n_hydraulic_failures * per_arm
    run_config = {
        "dataset": dataset,
        "dataset_dir": str(dataset_dir.relative_to(ROOT)).replace("\\", "/"),
        "study": "point_vs_set_estimation_v1",
        "evaluation_only": True,
        "sensor_layout": {
            "source": "dataset sensor_nodes.csv, held fixed",
            "sensors": [int(s) for s in sensors],
            "sensor_count": len(sensors),
        },
        "candidates": masks.provenance(),
        "magnitude_fractions_of_nominal_total_demand": list(MAGNITUDE_FRACTIONS),
        "n_noise_replicates": N_NOISE_REPLICATES,
        "sensor_noise_sd_m": SENSOR_NOISE_SD,
        "detection_threshold_sigma": DETECTION_THRESHOLD_SIGMA,
        "study_seed": STUDY_SEED,
        "tiebreak_seed": TIEBREAK_SEED,
        "d_cat_hops": D_CAT_HOPS,
        "family_thresholds": list(FAMILY_THRESHOLDS),
        "separability_alpha": pse.SEPARABILITY_ALPHA,
        "separability_critical_distance": critical,
        "methods": list(pse.SCORE_METHODS),
        "oracle_methods": sorted(pse.ORACLE_METHODS),
        "oracle_note": (
            "oracle_ml consumes the true leak magnitude and is the Bayes-optimal known-magnitude "
            "matched filter. It is the achievable ceiling for this sensor configuration and noise "
            "level, not a deployable estimator, and must never be reported as one."
        ),
        "score_config": config.as_dict(),
        "ridge_alpha_relative_grid": list(RIDGE_ALPHA_RELATIVE_GRID),
        "lasso_alpha_grid": list(LASSO_ALPHA_GRID),
        "hyperparameter_selection": "exact accuracy on the design partition only",
        "state_config": state_config.as_dict(),
        "n_rows": int(len(trials)),
        "n_rows_expected": int(expected_rows),
        "n_rows_expected_full_grid": int(expected_rows_designed),
        "n_hydraulic_scenario_failures": int(n_hydraulic_failures),
        "n_usable_states": int(n_usable_states),
        "n_failures_logged": int(len(failures)),
        "solver_variant": solver_variant,
        "solver_summary": solver_summary.to_dict(orient="records"),
        "kkt_tolerance": float(pse.KKT_TOLERANCE),
        "convergence_criterion": (
            "Relative KKT stationarity residual of the non-negative LASSO problem, identical for every "
            "solver route so before/after rates are comparable. Not the solver's own warning."
        ),
        "lasso_convergence_caveat": (
            "LASSO coordinate descent does not reach the duality-gap tolerance on most rows within the "
            "iteration cap, because the sensitivity columns are near-collinear. The cap was chosen for "
            "affordability, and it is not neutral: on a design-partition probe, exact accuracy fell from "
            "0.262 at 50k iterations to 0.192 at 500k while within-2-hop rose from 0.669 to 0.708. LASSO's "
            "exact accuracy here is therefore biased upward and its within-2-hop biased downward."
        ),
        "runtime_s": round(time.time() - started, 1),
    }
    (output / "run_config.json").write_text(json.dumps(run_config, indent=2), encoding="utf-8")

    if progress:
        print(f"[{dataset}] wrote {len(trials):,} rows to {output} in {run_config['runtime_s']}s")
        if len(trials) != expected_rows:
            print(f"  WARNING: row count {len(trials):,} != expected {expected_rows:,}")
    return output


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--dataset", default=DEFAULT_DATASET, help="dataset folder under data/current")
    parser.add_argument(
        "--output",
        default=str(ROOT / "results" / "workstreams" / "point_vs_set_estimation_v1"),
        help="output root; a per-dataset subdirectory is created inside it",
    )
    parser.add_argument(
        "--column-scaling",
        choices=("raw", "unit"),
        default="raw",
        help="fit the penalised estimators on raw or unit-norm columns",
    )
    parser.add_argument(
        "--solver-variant",
        choices=pse.SOLVER_VARIANTS,
        default="v1",
        help="'v1' reproduces the shipped solver routes; 'repaired' solves the same problems without a fallback",
    )
    parser.add_argument("--quiet", action="store_true")
    args = parser.parse_args()

    run(
        args.dataset,
        Path(args.output),
        progress=not args.quiet,
        column_scaling=args.column_scaling,
        solver_variant=args.solver_variant,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
