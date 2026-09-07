#!/usr/bin/env python3
"""Phase 2B: linear-estimator correctness gates for the point-estimation study.

Phase 2A validated the forward model and, in doing so, removed an artefact that
had been inflating the self-consistent linear cell. What was left is a genuine
estimator question: on exact, matched, noise-free linear data -- the easiest
problem the study can pose -- BVLS recovers the true node in only about a
quarter of cases, far *below* the structural ceiling of 0.8409 rather than above
it. Phase 2B asks why, and insists on separating two questions that a single
accuracy number runs together:

1. **Solver correctness.** Does the implementation return a point satisfying the
   optimality conditions of the objective it claims to solve?
2. **Estimator recovery.** Does that valid optimum identify the true leak?

The gates run on ``LL0``: ``y = q a_j`` generated from the same Jacobian that is
inverted, no noise, no parameter mismatch, no linearisation error. Any failure
here is a property of the estimator's objective or of the sensor layout, because
every other error source has been removed by construction.

Nothing frozen is touched. The Jacobian is Phase 2A's validated construction
(forward difference, ``epsilon = 1e-5``, ``root_tolerance = 1e-14``); the
production tolerance is carried alongside as a legacy-comparability arm; the
frozen benchmark's ridge alpha and lasso lambda are *marked* on the diagnostic
paths, never replaced; and no hyperparameter is re-selected on anything.

Writes tables only. Figures are generated separately from the persisted tables.
"""

from __future__ import annotations

import argparse
import json
import platform
import subprocess
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
for _path in (ROOT / "scripts", ROOT / "forward-model-refined", ROOT / "inverse-model"):
    if str(_path) not in sys.path:
        sys.path.insert(0, str(_path))

from research_pipeline import estimator_validation as ev  # noqa: E402
from research_pipeline import point_set_estimation as pse  # noqa: E402

DEFAULT_DATASET = "titahi_bay_gloaming_hill_n45_sensors12"
DEFAULT_OUTPUT = ROOT / "results" / "workstreams" / "point_estimation_model_validation_v1"

#: Study magnitudes, matching Phase 2A and the frozen benchmark.
MAGNITUDE_FRACTIONS: tuple[float, ...] = (0.05, 0.10, 0.20)
#: The magnitude Phase 2A's blocking gate used; every headline number is quoted here.
HEADLINE_FRACTION: float = 0.10

#: Column-scaling arms. ``raw`` is the primary benchmark parameterisation;
#: ``unit`` is a diagnostic arm and is never allowed to redefine the benchmark.
SCALINGS: tuple[str, ...] = ("raw", "unit")

#: Jacobian arms. ``validated`` is Phase 2A's primary; ``legacy`` reproduces the
#: production tolerance so every new number has its predecessor beside it.
JACOBIAN_ARMS: dict[str, float] = {
    "validated": ev.VALIDATED_ROOT_TOLERANCE,
    "legacy": ev.LEGACY_ROOT_TOLERANCE,
}

#: Relative half-widths for the optimal-face tolerance ladder. 0 is the exact
#: equality question; the rest test whether the answer is threshold-sensitive.
FACE_TOLERANCE_LADDER: tuple[float, ...] = (0.0, 1e-12, 1e-10, 1e-8, 1e-6, 1e-4)

#: Ridge relative-alpha path. Spans the frozen benchmark grid in both directions.
RIDGE_ALPHA_PATH: tuple[float, ...] = (
    1e-12, 1e-10, 1e-9, 1e-8, 1e-7, 1e-6, 1e-5, 1e-4, 1e-3, 1e-2, 1e-1, 1.0,
)

#: LASSO lambda path, extended below the frozen values towards the lambda -> 0 limit.
LASSO_ALPHA_PATH: tuple[float, ...] = (
    1e-14, 1e-13, 1e-12, 1e-11, 1e-10, 1e-9, 1e-8, 1e-7, 1e-6, 1e-5,
)


def git_commit() -> str:
    try:
        result = subprocess.run(
            ["git", "rev-parse", "HEAD"], cwd=ROOT, check=True, capture_output=True, text=True
        )
        return result.stdout.strip() or "unknown"
    except Exception:
        return "unknown"


def observation(A_S: np.ndarray, index: int, magnitude: float) -> np.ndarray:
    """The ``LL0`` observation: exact, matched, noise-free, no mismatch."""
    return float(magnitude) * A_S[:, int(index)]


# --- priority 1: NNLS / BVLS --------------------------------------------------


def nnls_bvls_cases(context: ev.ValidationContext, arm: str) -> pd.DataFrame:
    """Per-case NNLS and BVLS diagnostics over every scaling and magnitude.

    Both routes solve the identical problem on the identical feasible set, so a
    disagreement between them is never evidence that one is wrong. It is evidence
    about the *problem*: two distinct coefficient vectors, both feasible, both
    satisfying the KKT conditions, both reconstructing the observation to machine
    precision. The columns that establish that -- ``coefficient_distance`` beside
    ``reconstruction_distance`` and ``objective_gap`` -- are the point of this
    table, not a footnote to it.
    """
    A_S = context.A_S
    norms = np.linalg.norm(A_S, axis=0)
    rows: list[dict] = []

    for fraction in MAGNITUDE_FRACTIONS:
        magnitude = float(fraction) * context.total_demand
        for scaling in SCALINGS:
            A_fit, unscale = pse.scale_columns(A_S, scaling)
            for index, node in enumerate(context.candidates):
                y = observation(A_S, index, magnitude)

                # The first column a Lawson-Hanson active set admits is
                # ``argmax_k a_k^T y``. Under unit scaling that is ``argmax_k
                # cos(a_k, y)``, which on LL0 is the true node; under raw scaling
                # it is ``argmax_k ||a_k|| cos(a_k, y)``, so a high-energy column
                # only moderately aligned with the observation outbids the true
                # one. This is the concrete mechanism behind the scaling arm and
                # is recorded per case rather than argued for in prose.
                greedy = int(np.argmax(A_fit.T @ y))

                nnls_result = ev.solve_nnls(A_fit, y)
                bvls_result = ev.solve_bvls(A_fit, y)
                # Coefficients are returned to physical leak units before any
                # comparison, so raw and unit arms are commensurable.
                x_nnls = nnls_result["x"] / unscale
                x_bvls = bvls_result["x"] / unscale

                record: dict = {
                    "jacobian_arm": arm,
                    "root_tolerance": context.root_tolerance,
                    "column_scaling": scaling,
                    "magnitude_fraction": float(fraction),
                    "magnitude_m3s": magnitude,
                    "true_node": int(node),
                    "true_index": index,
                    "nnls_status": nnls_result["status"],
                    "nnls_message": nnls_result["message"],
                    "bvls_status": bvls_result["status"],
                    "bvls_iterations": bvls_result["n_iterations"],
                    "bvls_reported_optimality": bvls_result["optimality"],
                    "greedy_first_choice_node": int(context.candidates[greedy]),
                    "greedy_first_choice_is_true": bool(greedy == index),
                    "greedy_first_choice_norm_ratio": float(norms[greedy] / norms[index]),
                    "true_column_norm": float(norms[index]),
                }

                for label, x_fit, x_physical in (
                    ("nnls", nnls_result["x"], x_nnls),
                    ("bvls", bvls_result["x"], x_bvls),
                ):
                    optimality = ev.nnls_optimality(A_fit, y, x_fit)
                    support = ev.support_of(x_physical)
                    # Both routes are read out with the *same* tie-break
                    # realisation, so a top-1 disagreement between them is a real
                    # disagreement rather than two different coin flips.
                    readout = ev.localisation_readout(
                        context, x_physical, index, np.random.default_rng(ev.TIEBREAK_SEED + index)
                    )
                    mass = ev.concentration(x_physical)
                    total_mass = float(np.sum(x_physical))
                    record.update(
                        {
                            f"{label}_objective": optimality["objective"],
                            f"{label}_reconstruction_residual": optimality["residual_norm"],
                            f"{label}_relative_reconstruction_residual": optimality["relative_residual"],
                            f"{label}_feasibility_violation": optimality["feasibility_violation"],
                            f"{label}_kkt_violation": optimality["kkt_violation"],
                            f"{label}_dual_violation": optimality["dual_violation"],
                            f"{label}_complementarity_violation": optimality["complementarity_violation"],
                            f"{label}_support_size": int(support.size),
                            f"{label}_support_nodes": ",".join(str(context.candidates[k]) for k in support),
                            f"{label}_true_node_coefficient": float(x_physical[index]),
                            f"{label}_true_node_coefficient_fraction": float(x_physical[index] / magnitude),
                            f"{label}_max_coefficient": float(np.max(x_physical)),
                            f"{label}_total_mass_fraction": float(total_mass / magnitude),
                            f"{label}_predicted_node": readout["predicted_node"],
                            f"{label}_predicted_node_argmax": readout["predicted_node_argmax"],
                            f"{label}_exact_correct": readout["exact_correct"],
                            f"{label}_exact_correct_argmax": readout["exact_correct_argmax"],
                            f"{label}_degeneracy_aware_correct": readout["degeneracy_aware_correct"],
                            f"{label}_true_node_rank": readout["true_node_rank"],
                            f"{label}_graph_distance_error": readout["graph_distance_error"],
                            f"{label}_n_exact_ties_at_top": readout["n_exact_ties_at_top"],
                            f"{label}_predicted_node_norm_ratio": float(
                                norms[int(context.position[readout["predicted_node"]])] / norms[index]
                            ),
                            f"{label}_top1_mass_fraction": mass["top1_mass_fraction"],
                            f"{label}_participation_ratio": mass["participation_ratio"],
                            # Where did the mass go? A ratio above 1 means the
                            # solution loaded columns of larger energy than the
                            # true one, which is the transfer the brief asks about.
                            f"{label}_mass_weighted_column_norm": float(
                                np.sum(x_physical * norms) / total_mass
                            )
                            if total_mass > 0.0
                            else np.nan,
                            f"{label}_norm_transfer_ratio": float(
                                (np.sum(x_physical * norms) / total_mass) / norms[index]
                            )
                            if total_mass > 0.0
                            else np.nan,
                        }
                    )

                record["nnls_converged"] = bool(nnls_result["status"] == "converged")
                record["bvls_converged"] = bool(bvls_result["status"] == "converged")
                record["agree_on_top1"] = bool(record["nnls_predicted_node"] == record["bvls_predicted_node"])
                record["coefficient_distance"] = float(np.linalg.norm(x_nnls - x_bvls))
                record["coefficient_distance_relative"] = float(
                    np.linalg.norm(x_nnls - x_bvls) / magnitude
                )
                record["reconstruction_distance"] = float(np.linalg.norm(A_S @ (x_nnls - x_bvls)))
                record["reconstruction_distance_relative"] = float(
                    np.linalg.norm(A_S @ (x_nnls - x_bvls)) / np.linalg.norm(y)
                )
                record["objective_gap"] = float(record["nnls_objective"] - record["bvls_objective"])
                record["objective_gap_relative"] = float(
                    abs(record["nnls_objective"] - record["bvls_objective"])
                    / max(record["nnls_objective"], record["bvls_objective"], np.finfo(float).tiny)
                )
                rows.append(record)
    return pd.DataFrame(rows)


def nnls_face_table(context: ev.ValidationContext, arm: str) -> pd.DataFrame:
    """The uniqueness question, answered exactly, for every ``LL0`` case.

    Column scaling is a diagonal reparameterisation of the *variables*, so it
    cannot change which coefficient vectors are optimal -- only which one an
    algorithm walks to. The face is therefore computed once per magnitude and
    shared by both scaling arms, and the runner verifies that invariance rather
    than asserting it.
    """
    A_S = context.A_S
    norms = np.linalg.norm(A_S, axis=0)
    rows: list[dict] = []
    for fraction in MAGNITUDE_FRACTIONS:
        magnitude = float(fraction) * context.total_demand
        for index, node in enumerate(context.candidates):
            y = observation(A_S, index, magnitude)
            face = ev.optimal_face(A_S, y, true_index=index)
            extreme = ev.is_extreme_ray(A_S, index)
            admissible = face["admissible_support"]
            directions = ev.null_space_directions(A_S, admissible)
            within_class = {
                context.position[int(other)]
                for other in context.candidates
                if context.fold[int(other)] == context.fold[int(node)]
            }
            outside = [int(k) for k in admissible if int(k) not in within_class]
            rows.append(
                {
                    "jacobian_arm": arm,
                    "magnitude_fraction": float(fraction),
                    "magnitude_m3s": magnitude,
                    "true_node": int(node),
                    "true_index": index,
                    "admissible_support_size": face["admissible_support_size"],
                    "admissible_support_nodes": ",".join(
                        str(context.candidates[k]) for k in admissible
                    ),
                    "admissible_support_outside_class": len(outside),
                    "admissible_support_outside_class_nodes": ",".join(
                        str(context.candidates[k]) for k in outside
                    ),
                    "face_rank": face["face_rank"],
                    "face_dimension": face["face_dimension"],
                    "face_dimension_machine_precision": face["face_dimension_machine_precision"],
                    "n_null_space_directions": int(directions.shape[0]),
                    "is_extreme_ray": extreme["is_extreme_ray"],
                    "true_node_min_mass": float(face["min_mass"][index]),
                    "true_node_max_mass": float(face["max_mass"][index]),
                    "true_node_min_mass_fraction": float(face["min_mass"][index] / magnitude),
                    "true_node_max_mass_fraction": float(face["max_mass"][index] / magnitude),
                    "optimum_is_unique": bool(
                        face["face_dimension"] == 0 and face["admissible_support_size"] <= 1
                    ),
                    "true_node_mass_can_be_zero": bool(
                        face["min_mass"][index] <= 1e-9 * magnitude
                    ),
                    "max_admissible_column_norm_ratio": float(
                        np.max(norms[admissible]) / norms[index]
                    )
                    if admissible.size
                    else np.nan,
                    "n_lp_failures": face["n_lp_failures"],
                }
            )
    return pd.DataFrame(rows)


def face_scaling_invariance(context: ev.ValidationContext) -> pd.DataFrame:
    """Check, rather than assert, that column scaling does not move the optimal set.

    Unit scaling replaces ``A`` by ``A D^-1`` and the coefficient by ``D x``, a
    bijection of the feasible set onto itself. The optimal *set* in physical units
    is therefore identical under both parameterisations, and only the point an
    algorithm walks to can differ. That claim carries the entire interpretation of
    the scaling arm, so it is measured here rather than reasoned about in prose.
    """
    A_S = context.A_S
    magnitude = HEADLINE_FRACTION * context.total_demand
    rows: list[dict] = []
    for index, node in enumerate(context.candidates):
        y = observation(A_S, index, magnitude)
        raw_face = ev.optimal_face(A_S, y, true_index=index)
        A_unit, unscale = pse.scale_columns(A_S, "unit")
        unit_face = ev.optimal_face(A_unit, y, true_index=index)
        # Map the unit-parameterisation masses back to physical leak units.
        unit_max = unit_face["max_mass"] / unscale
        rows.append(
            {
                "true_node": int(node),
                "raw_admissible_support_size": raw_face["admissible_support_size"],
                "unit_admissible_support_size": unit_face["admissible_support_size"],
                "admissible_support_identical": bool(
                    np.array_equal(raw_face["admissible_support"], unit_face["admissible_support"])
                ),
                "raw_face_dimension": raw_face["face_dimension"],
                "unit_face_dimension": unit_face["face_dimension"],
                "max_mass_max_relative_difference": float(
                    np.max(np.abs(raw_face["max_mass"] - unit_max)) / magnitude
                ),
                "true_node_max_mass_fraction_raw": float(raw_face["max_mass"][index] / magnitude),
                "true_node_max_mass_fraction_unit": float(unit_max[index] / magnitude),
            }
        )
    return pd.DataFrame(rows)


def nnls_failure_detail(nnls: pd.DataFrame) -> pd.DataFrame:
    """Every row where ``scipy.optimize.nnls`` raised instead of returning.

    The shipped ``v1`` route catches this and answers with BVLS, so in production
    the failure is invisible in the output and shows up only as a fallback count.
    Here it is left uncaught and tabulated, because "the primary solver does not
    converge on this matrix" is a finding about the implementation and belongs in
    the solver-correctness column rather than in the accuracy one.
    """
    failed = nnls[~nnls["nnls_converged"]]
    columns = [
        "jacobian_arm",
        "column_scaling",
        "magnitude_fraction",
        "true_node",
        "nnls_status",
        "nnls_message",
        "bvls_status",
        "bvls_support_size",
        "bvls_relative_reconstruction_residual",
        "bvls_exact_correct",
    ]
    return failed[columns].reset_index(drop=True)


def face_tolerance_ladder(context: ev.ValidationContext, nodes: list[int]) -> pd.DataFrame:
    """Is the uniqueness verdict an artefact of the LP's feasibility tolerance?

    Reruns the face computation over a ladder of relative residual half-widths.
    A verdict that survives six orders of magnitude of relaxation is a statement
    about the problem; one that moves is a statement about the LP solver, and
    would have to be reported as *numerically unresolved* instead.
    """
    A_S = context.A_S
    magnitude = HEADLINE_FRACTION * context.total_demand
    rows: list[dict] = []
    for node in nodes:
        index = context.position[int(node)]
        y = observation(A_S, index, magnitude)
        for delta in FACE_TOLERANCE_LADDER:
            face = ev.optimal_face(A_S, y, residual_tolerance=delta, true_index=index)
            rows.append(
                {
                    "true_node": int(node),
                    "residual_tolerance": float(delta),
                    "admissible_support_size": face["admissible_support_size"],
                    "face_dimension": face["face_dimension"],
                    "true_node_min_mass_fraction": float(face["min_mass"][index] / magnitude),
                    "true_node_max_mass_fraction": float(face["max_mass"][index] / magnitude),
                }
            )
    return pd.DataFrame(rows)


def null_space_report(context: ev.ValidationContext, nodes: list[int]) -> pd.DataFrame:
    """Named directions along which the coefficient vector moves and ``A x`` does not.

    One row per basis direction of ``null(A[:, S*])`` for the representative
    cases, with the three largest-magnitude participating nodes written out. This
    is the concrete answer to "``x1 != x2`` but ``A x1 = A x2``": these are the
    vectors that connect the two.
    """
    A_S = context.A_S
    magnitude = HEADLINE_FRACTION * context.total_demand
    rows: list[dict] = []
    for node in nodes:
        index = context.position[int(node)]
        y = observation(A_S, index, magnitude)
        face = ev.optimal_face(A_S, y, true_index=index)
        admissible = face["admissible_support"]
        directions = ev.null_space_directions(A_S, admissible)
        for number, direction in enumerate(directions):
            order = np.argsort(-np.abs(direction))[:3]
            rows.append(
                {
                    "true_node": int(node),
                    "direction_id": number,
                    "support_size": int(admissible.size),
                    "reconstruction_change": float(
                        np.linalg.norm(A_S[:, admissible] @ direction)
                    ),
                    # The direction is unit-norm, so scaling it by q makes the
                    # move comparable to a whole leak; the reconstruction change
                    # is then reported relative to the observation it would have
                    # to alter.
                    "reconstruction_change_relative_to_a_full_leak_move": float(
                        np.linalg.norm(A_S[:, admissible] @ direction) * magnitude / np.linalg.norm(y)
                    ),
                    "leading_nodes": ",".join(
                        f"{context.candidates[int(admissible[k])]}:{direction[k]:+.3f}" for k in order
                    ),
                }
            )
    return pd.DataFrame(rows)


# --- priority 2: nearest signature -------------------------------------------


def nearest_signature_cases(context: ev.ValidationContext, arm: str) -> pd.DataFrame:
    """Validate the shipped score against the ranking it is claimed to implement.

    The production score is ``(max(a_j^T y, 0))^2 / ||a_j||^2`` on
    scalar-sigma-whitened data. It is not literal cosine and its *values* are not
    expected to match one; within a fixed observation row ``||y||`` is constant,
    so the claim under test is that the *ordering* is the ordering of positive-part
    cosine. Score equality is therefore not required and not checked; rank
    equality is required and is.
    """
    from research_pipeline.pilot_evaluation import localise_nearest_signature

    A_S = context.A_S
    rows: list[dict] = []
    for fraction in MAGNITUDE_FRACTIONS:
        magnitude = float(fraction) * context.total_demand
        for index, node in enumerate(context.candidates):
            y = observation(A_S, index, magnitude)
            shipped = np.asarray(localise_nearest_signature(A_S, y[None, :], ev.SENSOR_NOISE_SD))[0]
            reproduced = ev.nearest_signature_production(A_S, y, ev.SENSOR_NOISE_SD)
            cosine = ev.positive_part_cosine(A_S, y)

            # The analytic claim: score == positive-cosine^2 * ||y/sigma||^2, so the
            # ranking is the positive-cosine ranking and the values are not equal.
            identity = (cosine**2) * float(np.linalg.norm(y / ev.SENSOR_NOISE_SD)) ** 2
            agreement = ev.ranking_agreement(shipped, cosine)
            readout = ev.localisation_readout(
                context, shipped, index, np.random.default_rng(ev.TIEBREAK_SEED + index)
            )
            top = float(np.max(shipped))
            tied = np.flatnonzero(shipped == top)
            within_class = all(
                context.fold[int(context.candidates[k])] == context.fold[int(context.candidates[tied[0]])]
                for k in tied
            )
            rows.append(
                {
                    "jacobian_arm": arm,
                    "magnitude_fraction": float(fraction),
                    "true_node": int(node),
                    "true_index": index,
                    "score_reproduction_max_abs_error": float(np.max(np.abs(shipped - reproduced))),
                    "score_reproduction_max_rel_error": float(
                        np.max(np.abs(shipped - reproduced)) / max(top, np.finfo(float).tiny)
                    ),
                    "cosine_identity_max_rel_error": float(
                        np.max(np.abs(shipped - identity)) / max(top, np.finfo(float).tiny)
                    ),
                    "ranking_equivalent_to_positive_cosine": agreement["ranking_equivalent_up_to_ties"],
                    "n_discordant_pairs_vs_cosine": agreement["n_discordant_pairs"],
                    "top1_set_matches_cosine": agreement["top1_set_matches"],
                    "strict_order_identical_to_cosine": agreement["strict_order_identical"],
                    "max_rank_displacement_vs_cosine": agreement["max_rank_displacement"],
                    "spearman_vs_cosine": float(
                        pd.Series(shipped).rank().corr(pd.Series(cosine).rank())
                    ),
                    "n_exact_ties_at_top": int(tied.size),
                    "tie_block_within_one_class": bool(within_class),
                    "tie_block_nodes": ",".join(str(context.candidates[k]) for k in tied),
                    **readout,
                }
            )
    return pd.DataFrame(rows)


def tie_break_determinism(context: ev.ValidationContext) -> pd.DataFrame:
    """Does the seeded tie contract give the same answer twice, and vary over seeds?

    Two properties are wanted and they pull in opposite directions: the same seed
    must reproduce, and different seeds must spread the choice uniformly over the
    tied block rather than concentrating on the lowest node index. Both are
    measured on the exactly-tied structural classes, which is where the contract
    actually fires.
    """
    from research_pipeline.pilot_evaluation import localise_nearest_signature

    A_S = context.A_S
    magnitude = HEADLINE_FRACTION * context.total_demand
    rows: list[dict] = []
    for index, node in enumerate(context.candidates):
        y = observation(A_S, index, magnitude)
        scores = np.asarray(localise_nearest_signature(A_S, y[None, :], ev.SENSOR_NOISE_SD))[0]
        top = float(np.max(scores))
        tied = np.flatnonzero(scores == top)
        if tied.size <= 1:
            continue
        first = [
            int(ev.ranked_order(scores, np.random.default_rng(ev.TIEBREAK_SEED + seed))[0][0])
            for seed in range(400)
        ]
        repeat = [
            int(ev.ranked_order(scores, np.random.default_rng(ev.TIEBREAK_SEED + seed))[0][0])
            for seed in range(400)
        ]
        counts = pd.Series([context.candidates[k] for k in first]).value_counts()
        rows.append(
            {
                "true_node": int(node),
                "tie_multiplicity": int(tied.size),
                "tie_block_nodes": ",".join(str(context.candidates[k]) for k in tied),
                "reproducible_under_same_seed": bool(first == repeat),
                "n_distinct_choices_over_400_seeds": int(counts.size),
                "max_selection_share": float(counts.max() / counts.sum()),
                "expected_uniform_share": float(1.0 / tied.size),
                "all_choices_inside_tie_block": bool(
                    set(counts.index) <= {int(context.candidates[k]) for k in tied}
                ),
            }
        )
    return pd.DataFrame(rows)


# --- priority 3: oracle matched filter ---------------------------------------


def oracle_cases(context: ev.ValidationContext, arm: str) -> pd.DataFrame:
    """Independent reproduction of ``argmin_j ||y - q a_j||^2`` at the true ``q``."""
    A_S = context.A_S
    rows: list[dict] = []
    for fraction in MAGNITUDE_FRACTIONS:
        magnitude = float(fraction) * context.total_demand
        for index, node in enumerate(context.candidates):
            y = observation(A_S, index, magnitude)
            shipped = np.asarray(
                pse._score_oracle_ml(A_S, y[None, :], np.array([magnitude]))
            )[0]
            objective, reference = ev.oracle_matched_filter(A_S, y, magnitude)
            agreement = ev.ranking_agreement(shipped, objective, higher_is_better=False)
            readout = ev.localisation_readout(
                context, shipped, index, np.random.default_rng(ev.TIEBREAK_SEED + index)
            )
            top = float(np.max(shipped))
            tied = np.flatnonzero(shipped == top)
            rows.append(
                {
                    "jacobian_arm": arm,
                    "magnitude_fraction": float(fraction),
                    "true_node": int(node),
                    "true_index": index,
                    "score_max_abs_error_vs_reference": float(np.max(np.abs(shipped - reference))),
                    "objective_at_true_node": float(objective[index]),
                    "objective_min": float(np.min(objective)),
                    "objective_argmin_node": int(context.candidates[int(np.argmin(objective))]),
                    "ranking_equivalent_to_objective": agreement["ranking_equivalent_up_to_ties"],
                    "n_discordant_pairs_vs_objective": agreement["n_discordant_pairs"],
                    "top1_set_matches_objective": agreement["top1_set_matches"],
                    "strict_order_identical_to_objective": agreement["strict_order_identical"],
                    "max_rank_displacement_vs_objective": agreement["max_rank_displacement"],
                    "objective_minimised_at_true_node": bool(
                        objective[index] <= float(np.min(objective)) + 1e-12 * float(np.max(objective))
                    ),
                    "n_exact_ties_at_top": int(tied.size),
                    "tie_block_nodes": ",".join(str(context.candidates[k]) for k in tied),
                    **readout,
                }
            )
    return pd.DataFrame(rows)


# --- priority 4: ridge --------------------------------------------------------


def ridge_reference_comparison(context: ev.ValidationContext, arm: str) -> pd.DataFrame:
    """Production normal equations against an SVD reference at the *identical* alpha.

    Both routes are the same estimator: for ``alpha > 0`` the filter factors
    ``s / (s^2 + alpha)`` are exactly the Tikhonov solution. Any difference is
    arithmetic, not modelling. ``pinv(A) y`` is deliberately absent -- it is the
    ``alpha -> 0`` limit and would confuse a regularisation effect with a
    numerical one.
    """
    A_S = context.A_S
    rows: list[dict] = []
    for scaling in SCALINGS:
        A_fit, unscale = pse.scale_columns(A_S, scaling)
        for alpha_relative in RIDGE_ALPHA_PATH:
            alpha = ev.ridge_alpha_absolute(A_fit, alpha_relative)
            for fraction in MAGNITUDE_FRACTIONS:
                magnitude = float(fraction) * context.total_demand
                differences, relatives, predictions, objectives = [], [], [], []
                top_agree, rank_agree, cross_class_disagreements = 0, 0, 0
                for index in range(context.n_candidates):
                    y = observation(A_S, index, magnitude)
                    x_normal = ev.ridge_normal_equations(A_fit, y, alpha)
                    x_svd = ev.ridge_svd(A_fit, y, alpha)
                    differences.append(float(np.max(np.abs(x_normal - x_svd))))
                    scale = float(np.max(np.abs(x_svd)))
                    relatives.append(
                        float(np.max(np.abs(x_normal - x_svd)) / scale) if scale > 0.0 else np.nan
                    )
                    predictions.append(float(np.linalg.norm(A_fit @ (x_normal - x_svd))))
                    objectives.append(
                        abs(
                            ev.ridge_objective(A_fit, y, x_normal, alpha)
                            - ev.ridge_objective(A_fit, y, x_svd, alpha)
                        )
                    )
                    top_normal = int(np.argmax(np.abs(x_normal / unscale)))
                    top_svd = int(np.argmax(np.abs(x_svd / unscale)))
                    top_agree += int(top_normal == top_svd)
                    # A disagreement inside one structural class is a tie broken
                    # differently, not a numerical failure: the two candidates are
                    # observationally identical, so both answers are equally right.
                    if top_normal != top_svd:
                        same_class = (
                            context.fold[int(context.candidates[top_normal])]
                            == context.fold[int(context.candidates[top_svd])]
                        )
                        cross_class_disagreements += int(not same_class)
                    rank_normal = int(
                        np.flatnonzero(np.argsort(-np.abs(x_normal), kind="stable") == index)[0]
                    )
                    rank_svd = int(
                        np.flatnonzero(np.argsort(-np.abs(x_svd), kind="stable") == index)[0]
                    )
                    rank_agree += int(rank_normal == rank_svd)
                rows.append(
                    {
                        "jacobian_arm": arm,
                        "column_scaling": scaling,
                        "ridge_alpha_relative": float(alpha_relative),
                        "ridge_alpha_absolute": float(alpha),
                        "is_frozen_benchmark_alpha": bool(
                            float(alpha_relative) == ev.FROZEN_RIDGE_ALPHA_RELATIVE[scaling]
                        ),
                        "magnitude_fraction": float(fraction),
                        "coefficient_abs_difference_max": float(np.max(differences)),
                        "coefficient_abs_difference_median": float(np.median(differences)),
                        "coefficient_rel_difference_max": float(np.nanmax(relatives)),
                        "coefficient_rel_difference_median": float(np.nanmedian(relatives)),
                        "prediction_difference_max": float(np.max(predictions)),
                        "objective_difference_max": float(np.max(objectives)),
                        "top1_agreement": top_agree / context.n_candidates,
                        "top1_disagreements_across_structural_classes": int(cross_class_disagreements),
                        "top1_agreement_up_to_structural_degeneracy": (
                            context.n_candidates - cross_class_disagreements
                        )
                        / context.n_candidates,
                        "true_node_rank_agreement": rank_agree / context.n_candidates,
                    }
                )
    return pd.DataFrame(rows)


def ridge_alpha_path(context: ev.ValidationContext, arm: str) -> pd.DataFrame:
    """Localisation and shrinkage along the alpha path, with the frozen alpha marked.

    This is a *diagnostic*. No alpha is selected here and none is compared on the
    locked test partition; the frozen benchmark value is flagged so the path can
    be read against it.
    """
    A_S = context.A_S
    taxonomy_singleton = {
        int(node): len(group) == 1 for group in context.classes for node in group
    }
    rows: list[dict] = []
    for scaling in SCALINGS:
        A_fit, unscale = pse.scale_columns(A_S, scaling)
        for alpha_relative in RIDGE_ALPHA_PATH:
            alpha = ev.ridge_alpha_absolute(A_fit, alpha_relative)
            for fraction in MAGNITUDE_FRACTIONS:
                magnitude = float(fraction) * context.total_demand
                readouts, norms, residuals, supports, top1 = [], [], [], [], []
                for index, node in enumerate(context.candidates):
                    y = observation(A_S, index, magnitude)
                    x = ev.ridge_svd(A_fit, y, alpha) / unscale
                    scores = np.abs(x)
                    readout = ev.localisation_readout(
                        context, scores, index, np.random.default_rng(ev.TIEBREAK_SEED + index)
                    )
                    readout["true_node"] = int(node)
                    readout["is_singleton"] = taxonomy_singleton[int(node)]
                    readouts.append(readout)
                    norms.append(float(np.linalg.norm(x)))
                    residuals.append(
                        float(np.linalg.norm(A_fit @ (x * unscale) - y) / np.linalg.norm(y))
                    )
                    supports.append(int(ev.support_of(scores, 1e-3).size))
                    top1.append(ev.concentration(scores)["top1_mass_fraction"])
                frame = pd.DataFrame(readouts)
                singleton = frame[frame["is_singleton"]]
                rows.append(
                    {
                        "jacobian_arm": arm,
                        "column_scaling": scaling,
                        "ridge_alpha_relative": float(alpha_relative),
                        "ridge_alpha_absolute": float(alpha),
                        "is_frozen_benchmark_alpha": bool(
                            float(alpha_relative) == ev.FROZEN_RIDGE_ALPHA_RELATIVE[scaling]
                        ),
                        "magnitude_fraction": float(fraction),
                        "raw_exact_accuracy": float(frame["exact_correct"].mean()),
                        "degeneracy_aware_accuracy": float(frame["degeneracy_aware_correct"].mean()),
                        "singleton_conditioned_accuracy": float(singleton["exact_correct"].mean()),
                        "median_true_node_rank": float(frame["true_node_rank"].median()),
                        "coefficient_norm_median": float(np.median(norms)),
                        "relative_reconstruction_residual_median": float(np.median(residuals)),
                        "support_size_median_at_1e-3": float(np.median(supports)),
                        "top1_mass_fraction_median": float(np.median(top1)),
                    }
                )
    return pd.DataFrame(rows)


# --- priority 5: LASSO --------------------------------------------------------


def lasso_cases(context: ev.ValidationContext, arm: str) -> pd.DataFrame:
    """KKT validation of both LASSO routes at the exact locked lambda."""
    A_S = context.A_S
    rows: list[dict] = []
    for scaling in SCALINGS:
        A_fit, unscale = pse.scale_columns(A_S, scaling)
        alpha = ev.FROZEN_LASSO_ALPHA[scaling]
        for fraction in MAGNITUDE_FRACTIONS:
            magnitude = float(fraction) * context.total_demand
            for variant in ("v1", "repaired"):
                config = pse.ScoreConfig(
                    lasso_alpha=alpha, column_scaling=scaling, solver_variant=variant
                )
                for index, node in enumerate(context.candidates):
                    y = observation(A_S, index, magnitude)
                    if variant == "repaired":
                        coefficients, _ = pse._score_lasso_repaired(A_fit, y[None, :], config)
                    else:
                        coefficients, _ = pse._score_lasso(A_fit, y[None, :], config)
                    x_fit = np.asarray(coefficients)[0]
                    violation = float(
                        pse.lasso_kkt_violation(A_fit, y[None, :], x_fit[None, :], alpha)[0]
                    )
                    x = x_fit / unscale
                    residual = A_fit @ x_fit - y
                    objective = float(
                        residual @ residual / (2.0 * A_fit.shape[0]) + alpha * float(np.sum(x_fit))
                    )
                    support = ev.support_of(x)
                    readout = ev.localisation_readout(
                        context, x, index, np.random.default_rng(ev.TIEBREAK_SEED + index)
                    )
                    rows.append(
                        {
                            "jacobian_arm": arm,
                            "column_scaling": scaling,
                            "solver_variant": variant,
                            "lasso_alpha": float(alpha),
                            "is_frozen_benchmark_alpha": True,
                            "magnitude_fraction": float(fraction),
                            "true_node": int(node),
                            "true_index": index,
                            "objective": objective,
                            "max_kkt_violation": violation,
                            "converged_by_kkt": bool(violation <= ev.KKT_TOLERANCE),
                            "feasibility_violation": float(max(0.0, -np.min(x_fit))),
                            "relative_reconstruction_residual": float(
                                np.linalg.norm(residual) / np.linalg.norm(y)
                            ),
                            "support_size": int(support.size),
                            "support_nodes": ",".join(str(context.candidates[k]) for k in support),
                            "true_node_coefficient": float(x[index]),
                            "true_node_coefficient_fraction": float(x[index] / magnitude),
                            "l1_norm": float(np.sum(np.abs(x_fit))),
                            **readout,
                        }
                    )
    return pd.DataFrame(rows)


def lasso_alpha_path(context: ev.ValidationContext, arm: str) -> pd.DataFrame:
    """The ``lambda -> 0`` diagnostic, with the frozen lambda marked.

    Run on the ``repaired`` route only, because it is the one solved to the KKT
    conditions rather than to an iteration cap: a path traced with coordinate
    descent at a finite cap would measure the cap, not lambda.
    """
    A_S = context.A_S
    singleton = {int(node): len(group) == 1 for group in context.classes for node in group}
    rows: list[dict] = []
    for scaling in SCALINGS:
        A_fit, unscale = pse.scale_columns(A_S, scaling)
        for alpha in LASSO_ALPHA_PATH:
            config = pse.ScoreConfig(
                lasso_alpha=float(alpha), column_scaling=scaling, solver_variant="repaired"
            )
            for fraction in MAGNITUDE_FRACTIONS:
                magnitude = float(fraction) * context.total_demand
                readouts, supports, l1, residuals, violations = [], [], [], [], []
                for index, node in enumerate(context.candidates):
                    y = observation(A_S, index, magnitude)
                    coefficients, _ = pse._score_lasso_repaired(A_fit, y[None, :], config)
                    x_fit = np.asarray(coefficients)[0]
                    x = x_fit / unscale
                    readout = ev.localisation_readout(
                        context, x, index, np.random.default_rng(ev.TIEBREAK_SEED + index)
                    )
                    readout["is_singleton"] = singleton[int(node)]
                    readouts.append(readout)
                    supports.append(int(ev.support_of(x).size))
                    l1.append(float(np.sum(np.abs(x_fit))))
                    residuals.append(
                        float(np.linalg.norm(A_fit @ x_fit - y) / np.linalg.norm(y))
                    )
                    violations.append(
                        float(pse.lasso_kkt_violation(A_fit, y[None, :], x_fit[None, :], float(alpha))[0])
                    )
                frame = pd.DataFrame(readouts)
                singles = frame[frame["is_singleton"]]
                rows.append(
                    {
                        "jacobian_arm": arm,
                        "column_scaling": scaling,
                        "lasso_alpha": float(alpha),
                        "is_frozen_benchmark_alpha": bool(
                            float(alpha) == ev.FROZEN_LASSO_ALPHA[scaling]
                        ),
                        "magnitude_fraction": float(fraction),
                        "raw_exact_accuracy": float(frame["exact_correct"].mean()),
                        "degeneracy_aware_accuracy": float(frame["degeneracy_aware_correct"].mean()),
                        "singleton_conditioned_accuracy": float(singles["exact_correct"].mean()),
                        "median_true_node_rank": float(frame["true_node_rank"].median()),
                        "support_size_median": float(np.median(supports)),
                        "l1_norm_median": float(np.median(l1)),
                        "relative_reconstruction_residual_median": float(np.median(residuals)),
                        "max_kkt_violation": float(np.max(violations)),
                        "kkt_converged_fraction": float(
                            np.mean(np.asarray(violations) <= ev.KKT_TOLERANCE)
                        ),
                    }
                )
    return pd.DataFrame(rows)


# --- summaries ----------------------------------------------------------------


def estimator_summary(
    context: ev.ValidationContext,
    taxonomy: pd.DataFrame,
    nnls: pd.DataFrame,
    nearest: pd.DataFrame,
    oracle: pd.DataFrame,
    ridge: pd.DataFrame,
    ridge_reference: pd.DataFrame,
    lasso: pd.DataFrame,
) -> pd.DataFrame:
    """One row per estimator arm, with solver correctness beside estimator recovery.

    The two blocks of columns are deliberately adjacent and deliberately not
    combined into a single verdict: a row can be, and several are, perfectly
    correct in the first block and poor in the second. Collapsing them would
    destroy the only distinction this phase exists to draw.
    """
    rows: list[dict] = []

    def views(frame: pd.DataFrame) -> dict:
        return ev.accuracy_views(frame, taxonomy)

    # Each estimator's correctness has to be judged against *its own* optimality
    # conditions. A constrained solve is judged by its KKT residual; a closed-form
    # estimator has none, so it is judged against an independent reimplementation
    # of the same formula. The metric name travels with the number so the column
    # is never read as though one definition applied to every row.
    def correctness(value: float, name: str) -> dict:
        return {"solver_correctness_metric": float(value), "solver_correctness_metric_name": name}

    KKT_NAME = "max relative KKT violation"
    REFERENCE_NAME = "max relative difference vs independent reference"

    for scaling in SCALINGS:
        subset = nnls[
            (nnls["column_scaling"] == scaling)
            & (nnls["magnitude_fraction"] == HEADLINE_FRACTION)
        ]
        for label in ("nnls", "bvls"):
            renamed = subset.rename(
                columns={
                    f"{label}_exact_correct": "exact_correct",
                    f"{label}_degeneracy_aware_correct": "degeneracy_aware_correct",
                    f"{label}_true_node_rank": "true_node_rank",
                }
            )
            views_with_convergence = ev.accuracy_views(
                renamed, taxonomy, converged_column=f"{label}_converged"
            )
            rows.append(
                {
                    "estimator": label,
                    "column_scaling": scaling,
                    "solver_converged_fraction": float(
                        (subset[f"{label}_status"] == "converged").mean()
                    ),
                    "max_feasibility_violation": float(subset[f"{label}_feasibility_violation"].max()),
                    "max_kkt_violation": float(subset[f"{label}_kkt_violation"].max()),
                    "median_relative_reconstruction_residual": float(
                        subset[f"{label}_relative_reconstruction_residual"].median()
                    ),
                    "max_relative_reconstruction_residual": float(
                        subset[f"{label}_relative_reconstruction_residual"].max()
                    ),
                    "median_support_size": float(subset[f"{label}_support_size"].median()),
                    "median_true_node_coefficient_fraction": float(
                        subset[f"{label}_true_node_coefficient_fraction"].median()
                    ),
                    **correctness(subset[f"{label}_kkt_violation"].max(), KKT_NAME),
                    **views_with_convergence,
                }
            )

    nearest_subset = nearest[nearest["magnitude_fraction"] == HEADLINE_FRACTION]
    rows.append(
        {
            "estimator": "nearest_signature",
            "column_scaling": "n/a (scale-free)",
            "solver_converged_fraction": 1.0,
            "max_feasibility_violation": 0.0,
            "max_kkt_violation": 0.0,
            "median_relative_reconstruction_residual": np.nan,
            "max_relative_reconstruction_residual": np.nan,
            "median_support_size": 1.0,
            "median_true_node_coefficient_fraction": np.nan,
            **correctness(
                max(
                    float(nearest_subset["score_reproduction_max_rel_error"].max()),
                    float(nearest_subset["cosine_identity_max_rel_error"].max()),
                ),
                REFERENCE_NAME,
            ),
            **views(nearest_subset),
        }
    )

    oracle_subset = oracle[oracle["magnitude_fraction"] == HEADLINE_FRACTION]
    rows.append(
        {
            "estimator": "oracle_ml",
            "column_scaling": "n/a (physical magnitude)",
            "solver_converged_fraction": 1.0,
            "max_feasibility_violation": 0.0,
            "max_kkt_violation": 0.0,
            "median_relative_reconstruction_residual": np.nan,
            "max_relative_reconstruction_residual": np.nan,
            "median_support_size": 1.0,
            "median_true_node_coefficient_fraction": np.nan,
            # The oracle's objective is exactly zero at the true node, so the
            # score scale is set by its largest value, not its smallest.
            **correctness(
                float(
                    (
                        oracle_subset["score_max_abs_error_vs_reference"]
                        / oracle_subset["max_score"].clip(lower=np.finfo(float).tiny)
                    ).max()
                ),
                REFERENCE_NAME,
            ),
            **views(oracle_subset),
        }
    )

    for scaling in SCALINGS:
        frozen = ridge[
            (ridge["column_scaling"] == scaling)
            & (ridge["is_frozen_benchmark_alpha"])
            & (ridge["magnitude_fraction"] == HEADLINE_FRACTION)
        ]
        rows.append(
            {
                "estimator": "ridge",
                "column_scaling": scaling,
                "solver_converged_fraction": 1.0,
                "max_feasibility_violation": np.nan,
                "max_kkt_violation": np.nan,
                "median_relative_reconstruction_residual": float(
                    frozen["relative_reconstruction_residual_median"].iloc[0]
                )
                if len(frozen)
                else np.nan,
                "max_relative_reconstruction_residual": np.nan,
                "median_support_size": float(frozen["support_size_median_at_1e-3"].iloc[0])
                if len(frozen)
                else np.nan,
                "median_true_node_coefficient_fraction": np.nan,
                **correctness(
                    float(
                        ridge_reference[
                            (ridge_reference["column_scaling"] == scaling)
                            & ridge_reference["is_frozen_benchmark_alpha"]
                            & (ridge_reference["magnitude_fraction"] == HEADLINE_FRACTION)
                        ]["coefficient_rel_difference_max"].max()
                    ),
                    REFERENCE_NAME,
                ),
                "n_cases": context.n_candidates,
                "raw_exact_accuracy": float(frozen["raw_exact_accuracy"].iloc[0]) if len(frozen) else np.nan,
                "degeneracy_aware_accuracy": float(frozen["degeneracy_aware_accuracy"].iloc[0])
                if len(frozen)
                else np.nan,
                "singleton_conditioned_accuracy": float(
                    frozen["singleton_conditioned_accuracy"].iloc[0]
                )
                if len(frozen)
                else np.nan,
                "n_singleton_cases": int(taxonomy["is_structural_singleton"].sum()),
                "separable_conditioned_accuracy": np.nan,
                "n_separable_cases": int((taxonomy["identifiability_tier"] == "separable").sum()),
                "median_true_node_rank": float(frozen["median_true_node_rank"].iloc[0])
                if len(frozen)
                else np.nan,
                "mean_true_node_rank": np.nan,
            }
        )

    for scaling in SCALINGS:
        for variant in ("v1", "repaired"):
            subset = lasso[
                (lasso["column_scaling"] == scaling)
                & (lasso["solver_variant"] == variant)
                & (lasso["magnitude_fraction"] == HEADLINE_FRACTION)
            ]
            rows.append(
                {
                    "estimator": f"lasso ({variant})",
                    "column_scaling": scaling,
                    "solver_converged_fraction": float(subset["converged_by_kkt"].mean()),
                    "max_feasibility_violation": float(subset["feasibility_violation"].max()),
                    "max_kkt_violation": float(subset["max_kkt_violation"].max()),
                    "median_relative_reconstruction_residual": float(
                        subset["relative_reconstruction_residual"].median()
                    ),
                    "max_relative_reconstruction_residual": float(
                        subset["relative_reconstruction_residual"].max()
                    ),
                    "median_support_size": float(subset["support_size"].median()),
                    "median_true_node_coefficient_fraction": float(
                        subset["true_node_coefficient_fraction"].median()
                    ),
                    **correctness(subset["max_kkt_violation"].max(), KKT_NAME),
                    **views(subset),
                }
            )
    return pd.DataFrame(rows)


def scaling_comparison(nnls: pd.DataFrame, taxonomy: pd.DataFrame) -> pd.DataFrame:
    """The column-scaling diagnostic arm, reported as a controlled contrast."""
    rows: list[dict] = []
    for fraction in MAGNITUDE_FRACTIONS:
        for scaling in SCALINGS:
            subset = nnls[
                (nnls["column_scaling"] == scaling) & (nnls["magnitude_fraction"] == fraction)
            ]
            for label in ("nnls", "bvls"):
                renamed = subset.rename(
                    columns={
                        f"{label}_exact_correct": "exact_correct",
                        f"{label}_degeneracy_aware_correct": "degeneracy_aware_correct",
                        f"{label}_true_node_rank": "true_node_rank",
                    }
                )
                rows.append(
                    {
                        "estimator": label,
                        "column_scaling": scaling,
                        "magnitude_fraction": float(fraction),
                        "convergence_fraction": float((subset[f"{label}_status"] == "converged").mean()),
                        "fallback_or_failure_fraction": float(
                            (subset[f"{label}_status"] != "converged").mean()
                        ),
                        "median_support_size": float(subset[f"{label}_support_size"].median()),
                        "mean_support_size": float(subset[f"{label}_support_size"].mean()),
                        "median_top1_mass_fraction": float(subset[f"{label}_top1_mass_fraction"].median()),
                        "median_participation_ratio": float(
                            subset[f"{label}_participation_ratio"].median()
                        ),
                        "median_norm_transfer_ratio": float(
                            subset[f"{label}_norm_transfer_ratio"].median()
                        ),
                        "median_relative_reconstruction_residual": float(
                            subset[f"{label}_relative_reconstruction_residual"].median()
                        ),
                        "max_kkt_violation": float(subset[f"{label}_kkt_violation"].max()),
                        **ev.accuracy_views(
                            renamed, taxonomy, converged_column=f"{label}_converged"
                        ),
                    }
                )
    return pd.DataFrame(rows)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset", default=DEFAULT_DATASET)
    parser.add_argument("--output-root", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args()

    started = time.time()
    output = args.output_root / args.dataset
    tables = output / "tables" / "phase2b"
    tables.mkdir(parents=True, exist_ok=True)

    print("[0/9] building validated and legacy Jacobians ...", flush=True)
    contexts = {
        arm: ev.load_context(ROOT, args.dataset, root_tolerance=tolerance)
        for arm, tolerance in JACOBIAN_ARMS.items()
    }
    context = contexts["validated"]

    print("[1/9] candidate taxonomy from the Phase 2A nonlinear cross-fit ...", flush=True)
    residual = np.load(
        output / "raw" / f"hydraulic_relative_residual_f{HEADLINE_FRACTION:.4f}.npy"
    )
    linearisation = pd.read_csv(output / "tables" / "linearisation_error.csv.gz")
    at_magnitude = linearisation[
        np.isclose(linearisation["magnitude_fraction"], HEADLINE_FRACTION)
    ].set_index("node")
    observed_norm = np.array(
        [float(at_magnitude.loc[int(node), "observed_norm"]) for node in context.candidates]
    )
    taxonomy = ev.candidate_taxonomy(context, residual, observed_norm)
    taxonomy.to_csv(tables / "candidate_taxonomy.csv", index=False)
    print(
        "      tiers: "
        + ", ".join(f"{k}={v}" for k, v in taxonomy["identifiability_tier"].value_counts().items()),
        flush=True,
    )

    print("[2/9] NNLS / BVLS per-case diagnostics ...", flush=True)
    nnls = pd.concat(
        [nnls_bvls_cases(contexts[arm], arm) for arm in JACOBIAN_ARMS], ignore_index=True
    )
    nnls.to_csv(tables / "nnls_bvls_cases.csv", index=False)

    print("[3/9] optimal-face enumeration (linear programming) ...", flush=True)
    face = pd.concat(
        [nnls_face_table(contexts[arm], arm) for arm in JACOBIAN_ARMS], ignore_index=True
    )
    face.to_csv(tables / "nnls_bvls_optimal_face.csv", index=False)

    # Representative cases for the deep-dive tables: one structural twin, one
    # uniquely-identified singleton, one singleton with a high-dimensional face.
    validated_face = face[
        (face["jacobian_arm"] == "validated")
        & (face["magnitude_fraction"] == HEADLINE_FRACTION)
    ].merge(taxonomy, left_on="true_node", right_on="node")
    structural_case = validated_face[
        validated_face["identifiability_tier"] == "structural_equivalent"
    ].sort_values("face_dimension").iloc[0]["true_node"]
    unique_case = validated_face[validated_face["optimum_is_unique"]]
    unique_case = int(unique_case.iloc[0]["true_node"]) if len(unique_case) else int(
        validated_face.sort_values("face_dimension").iloc[0]["true_node"]
    )
    spread_case = int(
        validated_face[validated_face["is_structural_singleton"]]
        .sort_values("face_dimension", ascending=False)
        .iloc[0]["true_node"]
    )
    representatives = [int(structural_case), int(unique_case), int(spread_case)]
    print(f"      representative cases: {representatives}", flush=True)

    nnls_failure_detail(nnls).to_csv(tables / "nnls_solver_failures.csv", index=False)
    face_scaling_invariance(context).to_csv(
        tables / "nnls_bvls_face_scaling_invariance.csv", index=False
    )

    print("[4/9] optimal-face tolerance ladder ...", flush=True)
    face_tolerance_ladder(context, representatives).to_csv(
        tables / "nnls_bvls_face_tolerance_ladder.csv", index=False
    )
    null_space_report(context, representatives).to_csv(
        tables / "nnls_bvls_null_space_directions.csv", index=False
    )

    # Representative coefficient vectors, persisted so the figure script never
    # re-solves anything.
    vectors: list[dict] = []
    magnitude = HEADLINE_FRACTION * context.total_demand
    for node in representatives:
        index = context.position[int(node)]
        y = observation(context.A_S, index, magnitude)
        for scaling in SCALINGS:
            A_fit, unscale = pse.scale_columns(context.A_S, scaling)
            for label, solver in (("nnls", ev.solve_nnls), ("bvls", ev.solve_bvls)):
                x = solver(A_fit, y)["x"] / unscale
                for position, value in enumerate(x):
                    vectors.append(
                        {
                            "true_node": int(node),
                            "column_scaling": scaling,
                            "solver": label,
                            "node": int(context.candidates[position]),
                            "coefficient": float(value),
                            "coefficient_fraction": float(value / magnitude),
                        }
                    )
    pd.DataFrame(vectors).to_csv(tables / "nnls_bvls_representative_vectors.csv", index=False)

    print("[5/9] nearest-signature validation ...", flush=True)
    nearest = pd.concat(
        [nearest_signature_cases(contexts[arm], arm) for arm in JACOBIAN_ARMS], ignore_index=True
    )
    nearest.to_csv(tables / "nearest_signature_cases.csv", index=False)
    tie_break_determinism(context).to_csv(tables / "nearest_signature_tie_contract.csv", index=False)

    print("[6/9] oracle matched-filter validation ...", flush=True)
    oracle = pd.concat(
        [oracle_cases(contexts[arm], arm) for arm in JACOBIAN_ARMS], ignore_index=True
    )
    oracle.to_csv(tables / "oracle_matched_filter_cases.csv", index=False)

    print("[7/9] ridge: normal equations vs SVD reference, and the alpha path ...", flush=True)
    ridge_reference = ridge_reference_comparison(context, "validated")
    ridge_reference.to_csv(tables / "ridge_reference_comparison.csv", index=False)
    ridge_path = ridge_alpha_path(context, "validated")
    ridge_path.to_csv(tables / "ridge_alpha_path.csv", index=False)

    print("[8/9] LASSO: KKT at the locked lambda, and the lambda path ...", flush=True)
    lasso = lasso_cases(context, "validated")
    lasso.to_csv(tables / "lasso_kkt_cases.csv", index=False)
    lasso_path = lasso_alpha_path(context, "validated")
    lasso_path.to_csv(tables / "lasso_alpha_path.csv", index=False)

    print("[9/9] summaries ...", flush=True)
    validated_nnls = nnls[nnls["jacobian_arm"] == "validated"]
    summary = estimator_summary(
        context,
        taxonomy,
        validated_nnls,
        nearest[nearest["jacobian_arm"] == "validated"],
        oracle[oracle["jacobian_arm"] == "validated"],
        ridge_path,
        ridge_reference,
        lasso,
    )
    summary.to_csv(tables / "solver_correctness_vs_estimator_recovery.csv", index=False)
    scaling_comparison(validated_nnls, taxonomy).to_csv(
        tables / "nnls_bvls_scaling_comparison.csv", index=False
    )

    # Legacy arm reported separately so no table mixes the two Jacobians.
    scaling_comparison(nnls[nnls["jacobian_arm"] == "legacy"], taxonomy).to_csv(
        tables / "nnls_bvls_scaling_comparison_legacy_jacobian.csv", index=False
    )

    manifest = {
        "study": "point_estimation_model_validation_v1 / phase_2b_estimator_correctness_gates",
        "dataset": args.dataset,
        "cell": "LL0 -- exact matched noise-free linear data, y = q * a_j",
        "jacobian_construction": {
            "scheme": ev.PRODUCTION_SCHEME,
            "epsilon": ev.PRODUCTION_EPSILON,
            "validated_root_tolerance": ev.VALIDATED_ROOT_TOLERANCE,
            "legacy_root_tolerance": ev.LEGACY_ROOT_TOLERANCE,
            "solver_tolerance": ev.PRODUCTION_SOLVER_TOLERANCE,
            "changed_in_this_phase": "nothing",
        },
        "parameter_mismatch": "disabled -- this study never constructs TruthParameters",
        "magnitude_fractions": list(MAGNITUDE_FRACTIONS),
        "headline_magnitude_fraction": HEADLINE_FRACTION,
        "column_scalings": list(SCALINGS),
        "column_scaling_role": "raw is primary; unit is a diagnostic arm and does not redefine the benchmark",
        "tiebreak_seed": ev.TIEBREAK_SEED,
        "frozen_ridge_alpha_relative": ev.FROZEN_RIDGE_ALPHA_RELATIVE,
        "frozen_lasso_alpha": ev.FROZEN_LASSO_ALPHA,
        "hyperparameters_reselected": False,
        "structural_raw_accuracy_ceiling": context.ceiling,
        "identifiability_tiers": taxonomy["identifiability_tier"].value_counts().to_dict(),
        "representative_cases": representatives,
        "face_tolerance_ladder": list(FACE_TOLERANCE_LADDER),
        "ridge_alpha_path": list(RIDGE_ALPHA_PATH),
        "lasso_alpha_path": list(LASSO_ALPHA_PATH),
        "git_commit": git_commit(),
        "python": platform.python_version(),
        "numpy": np.__version__,
        "runtime_seconds": round(time.time() - started, 1),
    }
    (output / "phase2b_run_manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print(f"\nwrote {tables} in {manifest['runtime_seconds']}s")


if __name__ == "__main__":
    main()
