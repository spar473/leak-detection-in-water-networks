#!/usr/bin/env python3
"""Separate noise, linearisation error, and structural ambiguity by construction.

The point-versus-set package reports one observation model -- a nonlinear
hydraulic solve with sensor noise, on states half of which carry perturbed truth
parameters -- so every error it measures is the sum of three things it cannot
tell apart. A reader is entitled to ask which of them is binding, and the answer
decides what would actually help: a better sensor, a better forward model, or
neither.

Three arms, differing *only* in how the observation is generated:

======  =========================================  =======  ==========================
Arm     Observation                                Noise    Isolates
======  =========================================  =======  ==========================
N1      nonlinear hydraulic solve (theta_true)     1e-4     everything combined
N2      nonlinear hydraulic solve (theta_true)     none     linearisation + ambiguity
N3      the linear relation y = A x directly       none     ambiguity alone
======  =========================================  =======  ==========================

and the shares follow by differencing::

    ambiguity      = 1 - accuracy(N3)
    linearisation  = accuracy(N3) - accuracy(N2)
    noise          = accuracy(N2) - accuracy(N1)

N3 uses ``pca_signature_analysis.build_equal_rate_configurations``, which is the
repository's existing construction of a leak signature from the sensitivity
matrix, restricted to its single-node configurations. Writing a second linear
forward path would have risked a subtly different one.

What each arm can and cannot say
--------------------------------
N3's forward model *is* the inverse model's, so on N3 there is no linearisation
error and no parameter mismatch by construction: whatever error survives is the
inverse problem's own non-identifiability at this sensor set and noise level.
N2 keeps the nonlinear solve and the perturbed parameters, so the N3-to-N2 step
is linearisation error **and model mismatch together**; the two are separated
downstream by conditioning on ``is_model_mismatch`` rather than by a fourth arm.
That is stated rather than smoothed over, because "linearisation" is the name the
decomposition gives that term and it is carrying a passenger.

Observations in N2 and N3 are deterministic, so their replicates vary only
through the seeded tie-break. That is not padding: exact ties are common here --
NNLS and LASSO return whole blocks of zeros -- and the tie-break is part of the
estimator, so averaging over it is measuring the estimator rather than one lucky
draw. Score vectors are stored once per distinct solve and referenced by
``score_row``, so the package does not hold thirty identical copies of anything.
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
from research_pipeline.pca_signature_analysis import build_equal_rate_configurations  # noqa: E402
from research_pipeline.pilot_masks import build_default_masks  # noqa: E402
from research_pipeline.pilot_state_generator import PilotStateConfig, generate_states  # noqa: E402

from benchmarks.run_point_vs_set_estimation import (  # noqa: E402
    D_CAT_HOPS,
    MAGNITUDE_FRACTIONS,
    N_NOISE_REPLICATES,
    SENSOR_NOISE_SD,
    STUDY_SEED,
    TIEBREAK_SEED,
    build_geometry,
    load_dataset,
    select_hyperparameters,
    state_observations,
)

#: Observation-generation arms, in the order the decomposition differences them.
ARMS: tuple[str, ...] = ("N1_nonlinear_noisy", "N2_nonlinear_noiseless", "N3_linear_noiseless")

#: Arms whose observation is deterministic. Their replicates re-draw the
#: estimator's own tie-break and nothing else.
DETERMINISTIC_ARMS: frozenset[str] = frozenset({"N2_nonlinear_noiseless", "N3_linear_noiseless"})

DEFAULT_DATASET = "titahi_bay_gloaming_hill_n45_sensors12"
COVERAGE_K: tuple[int, ...] = (1, 2, 3, 5, 10, 20)


def state_seed(state_id: str, salt: int) -> int:
    """Byte-identical copy of the main runner's per-state seed derivation."""
    digest = zlib.crc32(state_id.encode("utf-8"))
    return int((digest ^ (int(salt) & 0xFFFFFFFF)) % (2**32))


def tiebreak_generator(state_id: str, replicate: int, method_index: int) -> np.random.Generator:
    """Tie-break stream keyed by (state, replicate, method) and *not* by arm.

    Deliberately arm-independent. The three arms then break identical ties
    identically, so a difference between them is a difference in the observation
    model rather than a difference in which coin was tossed -- which is the whole
    point of running them as a paired decomposition rather than as three studies.
    """
    return np.random.default_rng([int(TIEBREAK_SEED), state_seed(state_id, 0), int(replicate), int(method_index)])


def linear_observations(
    A_state: np.ndarray,
    sensors: list[int],
    leak_nodes: list[int],
    scenarios: list[dict],
) -> np.ndarray:
    """Arm N3: ``y = A x`` for every scenario, via the existing signature builder.

    ``build_equal_rate_configurations`` emits one signature per single-node and
    per-pair configuration at a common leak rate; only the single-node rows are
    used here, looked up by node rather than by position so a change to the
    builder's ordering cannot silently misalign the arm.
    """
    A_sensors = np.asarray(A_state, dtype=float)[sensors, :]
    observations = np.empty((len(scenarios), len(sensors)), dtype=float)
    cache: dict[float, dict[int, np.ndarray]] = {}
    for row, scenario in enumerate(scenarios):
        magnitude = float(scenario["magnitude"])
        if magnitude not in cache:
            signatures, configurations = build_equal_rate_configurations(A_sensors, leak_nodes, magnitude)
            cache[magnitude] = {
                int(configuration[0]): signatures[index]
                for index, configuration in enumerate(configurations)
                if len(configuration) == 1
            }
        observations[row] = cache[magnitude][int(scenario["leak_node"])]
    return observations


def run(
    dataset: str,
    output_root: Path,
    solver_variant: str = "v1",
    progress: bool = True,
    jacobian_root_tolerance: float | None = None,
    fixed_hyperparameters: tuple[float, float] | None = None,
    output_name: str | None = None,
    study_label: str | None = None,
) -> Path:
    """Execute all three observation arms on one dataset and write the package.

    The four keyword arguments below all default to the behaviour that produced
    the frozen package, so calling ``run(dataset, output_root)`` is unchanged.
    They exist so the *same code* can be re-run with exactly one variable moved --
    the Jacobian's root-finder tolerance -- for the validated-Jacobian
    compatibility reproduction.

    ``jacobian_root_tolerance``
        When given, ``A`` is rebuilt per state at this tolerance instead of being
        taken from ``state.A_nominal`` (which ``build_sensitivity`` produced at
        the production ``1e-9``). The replacement construction is verified to
        reproduce ``state.A_nominal`` **bitwise** when handed ``1e-9``, so the
        substitution moves the tolerance and nothing else.
    ``fixed_hyperparameters``
        ``(ridge_alpha_relative, lasso_alpha)``. When given, the design-partition
        selection is skipped and these are used. The compatibility reproduction
        must hold the estimator fixed at the frozen package's own penalties, or
        the differenced quantity would be the Jacobian *and* the hyperparameters.
    """
    started = time.time()
    network, sensors, masks, graph, node_ids, dataset_dir = load_dataset(dataset)
    leak_nodes = masks.leak_candidate_indices()
    n_candidates = len(leak_nodes)

    geometry = build_geometry(graph, node_ids, leak_nodes)
    hop_candidates = geometry.hop
    length_candidates = geometry.length

    state_config = PilotStateConfig(seed=STUDY_SEED)
    partitions = generate_states(network, build_default_masks(network.num_nodes), state_config, verbose=progress)
    all_states = list(partitions.design) + list(partitions.validation) + list(partitions.locked_test)

    # Penalties are selected once, on the design partition, under the *noisy
    # nonlinear* arm, and then held fixed across all three arms. Re-selecting per
    # arm would let the estimator change between the arms being differenced, and
    # the difference would no longer be attributable to the observation model.
    if fixed_hyperparameters is None:
        ridge_alpha, lasso_alpha, sweep = select_hyperparameters(
            network, list(partitions.design), leak_nodes, sensors, hop_candidates, "raw", solver_variant
        )
    else:
        ridge_alpha, lasso_alpha = (float(v) for v in fixed_hyperparameters)
        sweep = pd.DataFrame(
            [
                {
                    "method": "ridge",
                    "parameter": ridge_alpha,
                    "source": "frozen: carried from the reference package, not re-selected",
                },
                {
                    "method": "lasso",
                    "parameter": lasso_alpha,
                    "source": "frozen: carried from the reference package, not re-selected",
                },
            ]
        )
    config = pse.ScoreConfig(
        noise_sd=SENSOR_NOISE_SD,
        ridge_alpha_relative=ridge_alpha,
        lasso_alpha=lasso_alpha,
        column_scaling="raw",
        solver_variant=solver_variant,
    )
    if progress:
        print(f"[{dataset}/{solver_variant}] ridge_alpha_rel={ridge_alpha:g} lasso_alpha={lasso_alpha:g}", flush=True)

    frames: list[pd.DataFrame] = []
    score_blocks: list[np.ndarray] = []
    order_blocks: list[np.ndarray] = []
    failures: list[dict] = []
    diagnostics_rows: list[dict] = []
    jacobian_diagnostics: list[dict] = []
    n_score_rows = 0

    for state in all_states:
        if not state.usable:
            failures.append({"state_id": state.state_id, "scope": "state", "reason": state.failure_reason or "unusable"})
            continue

        clean, scenarios, solve_failures = state_observations(network, state, leak_nodes)
        failures.extend({**failure, "scope": "scenario"} for failure in solve_failures)
        if not scenarios:
            continue

        if jacobian_root_tolerance is None:
            A_state = np.asarray(state.A_nominal, dtype=float)
        else:
            from research_pipeline.estimator_matrix_support import validated_all_node_jacobian

            A_state, jacobian_notes = validated_all_node_jacobian(
                network,
                state.nominal.demands,
                epsilon=state_config.epsilon,
                root_tolerance=float(jacobian_root_tolerance),
                solver_tolerance=state_config.solver_tolerance,
            )
            jacobian_diagnostics.append({"state_id": state.state_id, **jacobian_notes})
            if jacobian_notes["jacobian_n_unacceptable_columns"]:
                failures.append(
                    {
                        "state_id": state.state_id,
                        "scope": "jacobian_column",
                        "reason": "columns fail the relative continuity criterion",
                        "count": jacobian_notes["jacobian_n_unacceptable_columns"],
                        "columns": jacobian_notes["jacobian_unacceptable_columns"],
                    }
                )
        A_S = A_state[sensors, :][:, leak_nodes]

        truth_column = np.asarray([leak_nodes.index(s["leak_node"]) for s in scenarios], dtype=int)
        magnitudes = np.asarray([s["magnitude"] for s in scenarios], dtype=float)
        fractions = np.asarray([s["magnitude_fraction"] for s in scenarios], dtype=float)
        scenario_ids = np.asarray([s["scenario_id"] for s in scenarios])
        leak_node_array = np.asarray([s["leak_node"] for s in scenarios], dtype=int)

        clean_sensors = clean[:, sensors]
        linear_sensors = linear_observations(A_state, sensors, leak_nodes, scenarios)
        noise_rng = np.random.default_rng(state_seed(state.state_id, STUDY_SEED))

        # One noise field per replicate, drawn from the same stream and in the same
        # order as the v1 runner, so N1 sits on the identical observations the
        # shipped package was built from rather than on a fresh realisation.
        noise_fields = [noise_rng.normal(0.0, SENSOR_NOISE_SD, clean.shape) for _ in range(N_NOISE_REPLICATES)]

        for arm in ARMS:
            deterministic = arm in DETERMINISTIC_ARMS
            # A deterministic arm solves once and re-ranks; a noisy arm solves per
            # replicate. ``cached`` holds the (scores, score_row) pair so the stored
            # array carries one copy of each distinct solve.
            cached: dict[str, tuple[np.ndarray, np.ndarray]] = {}

            for replicate in range(N_NOISE_REPLICATES):
                if arm == "N1_nonlinear_noisy":
                    Y = (clean + noise_fields[replicate])[:, sensors]
                elif arm == "N2_nonlinear_noiseless":
                    Y = clean_sensors
                else:
                    Y = linear_sensors

                observed_norm = np.linalg.norm(Y, axis=1)
                detection_floor = 3.0 * SENSOR_NOISE_SD * np.sqrt(len(sensors))
                abstained = (observed_norm < detection_floor).astype(float)

                for method_index, method in enumerate(pse.SCORE_METHODS):
                    if deterministic and method in cached:
                        scores, score_rows = cached[method]
                        new_scores = None
                    else:
                        scores, diagnostics = pse.score_vectors_with_diagnostics(
                            method, A_S, Y, config, magnitudes=magnitudes
                        )
                        score_rows = np.arange(n_score_rows, n_score_rows + scores.shape[0], dtype=np.int64)
                        n_score_rows += scores.shape[0]
                        new_scores = scores.astype(np.float32)
                        diagnostics_rows.append(
                            {
                                "arm": arm,
                                "state_id": state.state_id,
                                "partition": state.partition,
                                "replicate_id": replicate,
                                "method": method,
                                "solver": diagnostics["solver"],
                                "n_rows": int(diagnostics["n_rows"]),
                                "n_fallback": int(diagnostics["n_fallback"]),
                                "n_unconverged": int(diagnostics["n_unconverged"]),
                                "max_kkt_violation": diagnostics["max_kkt_violation"],
                            }
                        )
                        for scope, count in (
                            ("solver_fallback", int(diagnostics["n_fallback"])),
                            ("solver_nonconvergence", int(diagnostics["n_unconverged"])),
                        ):
                            if count:
                                failures.append(
                                    {
                                        "state_id": state.state_id,
                                        "scope": scope,
                                        "arm": arm,
                                        "method": method,
                                        "replicate_id": replicate,
                                        "reason": f"{scope} logged by the score layer",
                                        "count": count,
                                    }
                                )
                        if deterministic:
                            cached[method] = (scores, score_rows)

                    order, ties_exact, ties_near = pse.ranked_order_with_tiebreak(
                        scores, tiebreak_generator(state.state_id, replicate, method_index)
                    )
                    n_hat = order[:, 0]
                    rank = pse.true_node_rank(order, truth_column)

                    frame = pd.DataFrame(
                        {
                            "arm": arm,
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
                            "point_error_hop": hop_candidates[truth_column, n_hat],
                            "point_error_len_m": length_candidates[truth_column, n_hat],
                            "true_rank": rank,
                            "tie_multiplicity_exact": ties_exact,
                            "tie_multiplicity_near": ties_near,
                            "abstained": abstained,
                            "residual_norm": observed_norm,
                            "score_row": score_rows,
                        }
                    )
                    for tolerance in (0, 1, 2):
                        frame[f"tolerant_rank_d{tolerance}"] = pse.distance_tolerant_rank(
                            order, truth_column, hop_candidates, tolerance
                        )
                    frames.append(frame)
                    order_blocks.append(order.astype(np.int8))
                    if new_scores is not None:
                        score_blocks.append(new_scores)

        if progress:
            print(
                f"  [{dataset}/{solver_variant}] {state.state_id} ({state.partition}) "
                f"3 arms x {len(scenarios)} scenarios [{time.time() - started:.0f}s]",
                flush=True,
            )

    trials = pd.concat(frames, ignore_index=True)
    scores_array = np.vstack(score_blocks)
    order_array = np.vstack(order_blocks)
    if len(trials) != order_array.shape[0]:
        raise RuntimeError("trial table and stored ranking are misaligned")
    if scores_array.shape[0] != n_score_rows or int(trials["score_row"].max()) != n_score_rows - 1:
        raise RuntimeError("score_row index does not span the stored score array")
    trials.insert(0, "row_index", np.arange(len(trials), dtype=np.int64))

    suffix = "" if solver_variant == "v1" else f"__{solver_variant}"
    output = output_root / (output_name or f"{dataset}{suffix}")
    output.mkdir(parents=True, exist_ok=True)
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
    )
    pd.DataFrame(failures).to_csv(output / "failures.csv", index=False)
    pd.DataFrame(diagnostics_rows).to_csv(output / "solver_diagnostics.csv", index=False)
    if jacobian_diagnostics:
        pd.DataFrame(jacobian_diagnostics).to_csv(output / "jacobian_diagnostics.csv", index=False)
    sweep.to_csv(output / "hyperparameter_sweep_design_partition.csv", index=False)

    run_config = {
        "dataset": dataset,
        "dataset_dir": str(dataset_dir.relative_to(ROOT)).replace("\\", "/"),
        "study": study_label or "point_vs_set_estimation_v1_errsplit",
        "jacobian_root_tolerance": float(jacobian_root_tolerance)
        if jacobian_root_tolerance is not None
        else "production default (1e-9), taken from state.A_nominal",
        "jacobian_construction_note": (
            "forward difference, epsilon = 1e-5, warm-started from the shared zero-leak baseline. "
            "When a root tolerance is supplied here the matrix is rebuilt by "
            "estimator_matrix_support.validated_all_node_jacobian, which reproduces "
            "build_sensitivity bitwise at the production tolerance, so only the tolerance moves."
        ),
        "hyperparameter_source": "frozen from the reference package"
        if fixed_hyperparameters is not None
        else "re-selected on the design partition",
        "evaluation_only": True,
        "arms": list(ARMS),
        "arm_definitions": {
            "N1_nonlinear_noisy": "nonlinear hydraulic solve under theta_true, plus isotropic sensor noise",
            "N2_nonlinear_noiseless": "the same nonlinear solve, noise removed",
            "N3_linear_noiseless": "y = A x built from the design sensitivity matrix, noise removed",
        },
        "deterministic_arms": sorted(DETERMINISTIC_ARMS),
        "deterministic_arm_note": (
            "N2 and N3 observations do not depend on the replicate index, so their replicates re-draw "
            "the estimator's seeded tie-break and nothing else. Score vectors are stored once per "
            "distinct solve and addressed through the trial table's score_row column."
        ),
        "n3_linearisation_note": (
            "N3's forward model is the inverse model's own sensitivity matrix, so model mismatch and "
            "linearisation error are both absent from it by construction, including on the perturbed "
            "locked-test states. The N3-to-N2 step therefore carries linearisation error and model "
            "mismatch together and is reported under that name."
        ),
        "sensor_layout": {"sensors": [int(s) for s in sensors], "sensor_count": len(sensors)},
        "candidates": masks.provenance(),
        "magnitude_fractions_of_nominal_total_demand": list(MAGNITUDE_FRACTIONS),
        "n_replicates": N_NOISE_REPLICATES,
        "sensor_noise_sd_m": SENSOR_NOISE_SD,
        "study_seed": STUDY_SEED,
        "tiebreak_seed": TIEBREAK_SEED,
        "tiebreak_note": "keyed by (state, replicate, method) and not by arm, so the arms break identical ties identically",
        "d_cat_hops": D_CAT_HOPS,
        "methods": list(pse.SCORE_METHODS),
        "score_config": config.as_dict(),
        "hyperparameter_selection": (
            "exact accuracy on the design partition under N1 only, then frozen across all three arms so "
            "the differenced quantity is the observation model rather than the estimator"
        ),
        "n_candidates": int(n_candidates),
        "n_rows": int(len(trials)),
        "n_distinct_score_rows": int(n_score_rows),
        "n_usable_states": int(sum(1 for state in all_states if state.usable)),
        "n_hydraulic_scenario_failures": int(sum(1 for f in failures if f.get("scope") == "scenario")),
        "runtime_s": round(time.time() - started, 1),
    }
    (output / "run_config.json").write_text(json.dumps(run_config, indent=2), encoding="utf-8")

    if progress:
        print(f"[{dataset}/{solver_variant}] wrote {len(trials):,} rows to {output} in {run_config['runtime_s']}s")
    return output


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--dataset", default=DEFAULT_DATASET)
    parser.add_argument(
        "--output",
        default=str(ROOT / "results" / "workstreams" / "point_vs_set_estimation_v1_errsplit"),
    )
    parser.add_argument("--solver-variant", choices=pse.SOLVER_VARIANTS, default="v1")
    parser.add_argument("--quiet", action="store_true")
    args = parser.parse_args()

    run(args.dataset, Path(args.output), solver_variant=args.solver_variant, progress=not args.quiet)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
