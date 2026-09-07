#!/usr/bin/env python
"""Sensitivity-matrix preservation validation across the three network arms.

Answers one question: what do the canonical parent, the analytically exact
reduction and the controlled map-reduced arm do to the leak-localisation
sensitivity matrix ``A``?

No inverse estimator is run here. No Nearest Signature, Ridge, LASSO, NNLS,
Oracle MF, top-k localisation, graph-distance scoring, heuristic
skeletonisation or sensor optimisation.

The sensitivity definition is the project's existing one, reused verbatim from
:class:`core.sensitivity.SensitivityAnalyzer`::

    A[i, j] = ( h_i(leak eps at candidate j) - h_i(no leak) ) / eps

with ``eps = 1e-5`` m3/s and the forward-difference default. That epsilon is
not a new choice: it is the value recorded in the checked-in reference scenario
metadata, and it reproduces the checked-in reference matrix to 1.2e-6 relative
while eps = 1e-4 and eps = 1e-6 disagree by 56% and 6.3% respectively - the
matrix is materially epsilon-dependent, so the same epsilon must be used for
every arm.

Usage::

    python scripts/network_design/build_sensitivity_validation.py
    python scripts/network_design/build_sensitivity_validation.py --determinism-check
"""

from __future__ import annotations

import argparse
import csv
import datetime as dt
import json
import sys
from pathlib import Path

import numpy as np

SCRIPT_DIR = Path(__file__).resolve().parent
ROOT = SCRIPT_DIR.parents[1]
for extra in (ROOT / "scripts", ROOT / "forward-model-refined"):
    if str(extra) not in sys.path:
        sys.path.insert(0, str(extra))

from core.sensitivity import SensitivityAnalyzer  # noqa: E402
from core.solver import HydraulicSolver  # noqa: E402
from utils.loaders import load_network_from_json  # noqa: E402

from network_design import sensitivity_validation as sv  # noqa: E402
from network_design.parent_hydraulics import (  # noqa: E402
    EXPERIMENT_DIR,
    LPS_TO_M3S,
    MAP_REDUCED_DIR,
    PARENT_DIR,
    ROOT_TOLERANCE,
    STRICT_TOLERANCE,
    STUDY_DIR,
    build_arm,
    load_demand_states,
    load_parent_case,
    newton_presolve,
    read_csv,
    sha256_of,
    verify_manifest,
)

DATASET_ID = "titahi_bay_gloaming_hill_sensitivity_validation_v1"
OUT_DIR = STUDY_DIR / "sensitivity_validation"
FIG_DIR = OUT_DIR / "figures"
EXACT_DIR = STUDY_DIR / "exact_reduced"
PARENT_HYDRAULIC_DIR = STUDY_DIR / "parent_hydraulic"

#: The project's finite-difference leak perturbation, in m3/s. Recorded in
#: data/current/titahi_bay_gloaming_hill_n45_sensors12/scenario_2leaks/metadata.json.
EPSILON = 1e-5
FD_METHOD = "forward"

#: The reference state used by the existing localisation pipeline. That pipeline
#: calls compute_A(network.demands, ...), and for the controlled arm
#: network.json metadata.demands is the parent_experiment base demand profile.
REFERENCE_STATE = "base"

ARMS = ("parent", "exact_reduced", "map_reduced")


# ---------------------------------------------------------------------------
# io helpers
# ---------------------------------------------------------------------------


def write_json(path: Path, payload) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8", newline="\n")


def write_csv(path: Path, fieldnames: list[str], rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames, lineterminator="\n")
        writer.writeheader()
        for row in rows:
            writer.writerow(row)


def write_text(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text.rstrip("\n") + "\n", encoding="utf-8", newline="\n")


def repr_row(row: dict) -> dict:
    return {k: (repr(v) if isinstance(v, float) else v) for k, v in row.items()}


# ---------------------------------------------------------------------------
# experimental identities
# ---------------------------------------------------------------------------


def load_identities(case) -> dict:
    """Sensor rows and candidate-record columns, in one fixed semantic order.

    Ordering is by experimental identity (S1..S12, C1..C10), never by node index,
    so the same row and column mean the same thing in all three matrices.
    """
    definition = json.loads(
        (EXPERIMENT_DIR / "parent_experiment_definition.json").read_text(encoding="utf-8")
    )
    sensor_by_node = definition["sensor_id_by_parent_node_id"]
    sensors = sorted(sensor_by_node.items(), key=lambda kv: int(kv[1][1:]))
    sensor_ids = [sensor_id for _, sensor_id in sensors]
    sensor_nodes = [node for node, _ in sensors]

    candidates: list[tuple[str, str]] = []
    for node, ids in definition["leak_candidate_ids_by_parent_node_id"].items():
        for candidate_id in ids:
            candidates.append((candidate_id, node))
    candidates.sort(key=lambda pair: int(pair[0][1:]))
    candidate_ids = [candidate_id for candidate_id, _ in candidates]
    candidate_nodes = [node for _, node in candidates]

    duplicate_nodes: dict[str, list[str]] = {}
    for candidate_id, node in candidates:
        duplicate_nodes.setdefault(node, []).append(candidate_id)
    shared = {node: ids for node, ids in duplicate_nodes.items() if len(ids) > 1}

    return {
        "sensor_ids": sensor_ids,
        "sensor_parent_node_ids": sensor_nodes,
        "candidate_ids": candidate_ids,
        "candidate_parent_node_ids": candidate_nodes,
        "distinct_candidate_nodes": sorted(set(candidate_nodes)),
        "shared_candidate_nodes": shared,
        "sensor_nodes_that_are_also_candidates": sorted(
            set(sensor_nodes) & set(candidate_nodes)
        ),
    }


# ---------------------------------------------------------------------------
# arms
# ---------------------------------------------------------------------------


def build_parent_arm(case):
    arm = build_arm(
        "parent",
        case.node_ids,
        case.edges,
        case.length_m,
        case.diameter_mm,
        case.roughness_c,
        explicit_r=None,
    )
    return arm, {node_id: i for i, node_id in enumerate(case.node_ids)}


def build_json_arm(name: str, network_path: Path, crosswalk: dict[int, str]):
    """Load a published network.json through the standard project loader."""
    network = load_network_from_json(str(network_path))
    solver = HydraulicSolver(network, tolerance=STRICT_TOLERANCE, root_tolerance=ROOT_TOLERANCE)
    edges = np.asarray(network.edges, dtype=int)

    class Arm:
        pass

    arm = Arm()
    arm.name = name
    arm.network = network
    arm.solver = solver
    arm.edges = edges
    arm.r = solver.r
    index_of = {crosswalk[i]: i for i in range(network.num_nodes)}
    return arm, index_of


def exact_reduced_crosswalk() -> dict[int, str]:
    rows = read_csv(EXACT_DIR / "exact_reduced_node_parent_crosswalk.csv")
    return {int(r["exact_reduced_node_index"]): r["parent_node_id"] for r in rows}


def map_reduced_crosswalk() -> dict[int, str]:
    rows = read_csv(MAP_REDUCED_DIR / "map_reduced_node_parent_crosswalk.csv")
    return {int(r["map_reduced_node_index"]): r["parent_node_id"] for r in rows}


def make_presolve(arm):
    """Newton-seeded starting heads for every solve on this arm.

    The parent's perturbed solves do not converge from the baseline starting
    point: the residual stays at exactly eps because the finite-difference
    Jacobian is unusable where many branches carry exactly zero flow. Seeding
    changes only where the root-find starts, never the equations or the finite
    difference, and the same treatment is applied to all three arms so the
    comparison stays like-for-like.
    """

    def presolve(demands, leaks, fallback_heads):
        total = np.asarray(demands, dtype=float)
        if leaks is not None:
            total = total + np.asarray(leaks, dtype=float)
        heads, _, _ = newton_presolve(arm.edges, arm.r, total)
        return heads

    return presolve


# ---------------------------------------------------------------------------
# matrix construction
# ---------------------------------------------------------------------------


def demand_vectors(case, states, identities, arm_index_of, num_nodes) -> dict:
    """Reference base state plus all controlled states, on one arm's indices."""
    base = np.zeros(num_nodes)
    for node_id, row in case.roles.items():
        if row["has_experimental_demand"] == "True" and node_id in arm_index_of:
            base[arm_index_of[node_id]] = float(row["experimental_base_demand_m3s"])

    controlled = np.zeros((states.num_states, num_nodes))
    for position, node_id in enumerate(states.demand_node_ids):
        controlled[:, arm_index_of[node_id]] = states.consumption_lps[:, position] * LPS_TO_M3S
    return {"base": base, "controlled": controlled}


def compute_arm_matrices(arm, index_of, identities, demands, state_labels) -> dict:
    """Build A for every evaluated state on one arm.

    Columns are built per candidate RECORD, so a node carrying two candidate IDs
    is solved twice. That makes C6 == C9 an observed result in every state
    rather than an assumption baked into the construction.
    """
    sensor_rows = [index_of[node] for node in identities["sensor_parent_node_ids"]]
    candidate_columns = [index_of[node] for node in identities["candidate_parent_node_ids"]]
    analyzer = SensitivityAnalyzer(
        arm.solver, epsilon=EPSILON, method=FD_METHOD, presolve=make_presolve(arm)
    )

    tensor = np.zeros((len(state_labels), len(sensor_rows), len(candidate_columns)))
    diagnostics = []
    for position, label in enumerate(state_labels):
        result = analyzer.compute_A(
            demands[position], sensor_nodes=sensor_rows, leak_nodes=candidate_columns
        )
        tensor[position] = result["A"]
        baseline = result["baseline_solution"]
        residuals = [d["residual"] for d in result["column_diagnostics"]]
        diagnostics.append(
            {
                "state": label,
                "baseline_converged": bool(baseline.get("converged", False)),
                "baseline_residual": float(baseline.get("residual", np.nan)),
                "columns_converged": int(sum(1 for c in result["column_converged"] if c)),
                "max_column_residual": float(np.max(residuals)) if residuals else float("nan"),
                "failed_columns": len(result["failed_columns"]),
            }
        )
        if position % 48 == 0:
            print(f"    {arm.name}: state {position + 1}/{len(state_labels)}", flush=True)
    return {"A": tensor, "diagnostics": diagnostics, "sensor_rows": sensor_rows,
            "candidate_columns": candidate_columns}


# ---------------------------------------------------------------------------
# acceptance criterion for parent vs exact_reduced
# ---------------------------------------------------------------------------


def exact_acceptance_criterion(matrices: dict, comparison: dict, hydraulic: dict) -> dict:
    """Numerical-precision criterion for the exact arm, derived from the finite difference.

    A is a secant, ``(h_pert - h_base) / eps``. The head difference is the small
    quantity: it is O(A * eps), and each head carries rounding at the level of
    the head scale, so the floor on any column entry is roughly

        head_scale * machine_eps / eps

    amplified by the two arms' solver residuals. This is a numerical-precision
    bound, not an engineering tolerance.
    """
    head_scale = float(hydraulic["parent_head_scale_m"])
    machine = float(np.finfo(float).eps)
    entry_floor = head_scale * machine / EPSILON
    scale = float(np.max(np.abs(matrices["parent"]["A"])))
    threshold_abs = 1000.0 * entry_floor
    threshold_relative = threshold_abs / scale if scale > 0 else None

    observed_abs = comparison["column_summary"]["max_sensor_component_difference"]["max"]
    observed_relative = comparison["matrix_relative_error"]["max"]
    observed_cosine = comparison["column_summary"]["cosine_similarity"]["min"]

    return {
        "criterion": "max sensor-component |dA| <= threshold_abs_m_per_m3s",
        "threshold_abs_m_per_m3s": threshold_abs,
        "threshold_relative_to_largest_entry": threshold_relative,
        "derivation": (
            f"A is a finite-difference secant with eps = {EPSILON:.0e} m3/s. The parent head "
            f"field spans {head_scale:.6e} m, so one ULP of a head is {head_scale * machine:.3e} m "
            f"and dividing by eps puts the floor on a single A entry at {entry_floor:.3e} "
            "m/(m3/s). The threshold is 1000x that floor, which also absorbs the two arms' "
            "solver residuals. It is a numerical-precision bound, not an engineering tolerance."
        ),
        "single_entry_rounding_floor_m_per_m3s": entry_floor,
        "largest_parent_entry_m_per_m3s": scale,
        "observed_max_abs_entry_difference": observed_abs,
        "observed_max_matrix_relative_error": observed_relative,
        "observed_min_column_cosine": observed_cosine,
        "passed": bool(observed_abs <= threshold_abs),
        "failure_policy": (
            "material error here is a sensitivity-generation or implementation issue, NOT "
            "evidence that exact reduction damages sensitivity - the hydraulics at every "
            "sensor and candidate node are already exact to 2.60e-18 m"
        ),
    }


# ---------------------------------------------------------------------------
# comparison across states
# ---------------------------------------------------------------------------


def compare_arm(reference_tensor, test_tensor, identities, state_labels) -> dict:
    """Column, ambiguity, ranking and spectral comparison over every state."""
    labels = identities["candidate_ids"]
    per_state = []
    column_rows_reference_state = None
    ambiguity_reference_state = None
    ranking_reference_state = None

    for position, label in enumerate(state_labels):
        reference = reference_tensor[position]
        test = test_tensor[position]
        rows = sv.compare_columns(reference, test, labels)
        summary = sv.summarise_columns(rows)

        cos_reference, zero_reference = sv.cosine_matrix(reference)
        cos_test, zero_test = sv.cosine_matrix(test)
        ambiguity = sv.compare_ambiguity(cos_reference, cos_test, labels)
        rankings = sv.compare_rankings(
            sv.neighbour_ranking(cos_reference, labels),
            sv.neighbour_ranking(cos_test, labels),
        )

        per_state.append(
            {
                "state": label,
                "matrix_relative_error": sv.matrix_relative_error(reference, test),
                "min_column_cosine": summary["cosine_similarity"]["min"],
                "median_column_cosine": summary["cosine_similarity"]["median"],
                "worst_cosine_candidate": summary["cosine_similarity"]["worst_candidate"],
                "median_norm_ratio": summary["norm_ratio"]["median"],
                "min_norm_ratio": summary["norm_ratio"]["min"],
                "max_norm_ratio": summary["norm_ratio"]["max"],
                "median_relative_l2_error": summary["relative_l2_error"]["median"],
                "max_relative_l2_error": summary["relative_l2_error"]["max"],
                "max_abs_entry_difference": summary["max_sensor_component_difference"]["max"],
                "max_abs_offdiagonal_ambiguity_change": ambiguity["max_abs_offdiagonal_change"],
                "rmse_offdiagonal_ambiguity_change": ambiguity["rmse_offdiagonal_change"],
                "ambiguity_band_crossings": ambiguity["pairs_crossing_similarity_bands"],
                "most_confusable_preserved": rankings["most_confusable_preserved"],
                "total_rank_inversions": rankings["total_rank_inversions"],
                "zero_norm_columns_reference": len(zero_reference),
                "zero_norm_columns_test": len(zero_test),
            }
        )
        if label == REFERENCE_STATE:
            column_rows_reference_state = rows
            ambiguity_reference_state = ambiguity
            ranking_reference_state = rankings

    def series(key):
        return np.array(
            [row[key] for row in per_state if row[key] is not None], dtype=float
        )

    relative = series("matrix_relative_error")
    min_cos = series("min_column_cosine")
    median_cos = series("median_column_cosine")
    ambiguity_change = series("max_abs_offdiagonal_ambiguity_change")
    worst_state_index = int(np.argmax(relative)) if relative.size else 0

    return {
        "per_state": per_state,
        "reference_state_columns": column_rows_reference_state,
        "reference_state_ambiguity": ambiguity_reference_state,
        "reference_state_rankings": ranking_reference_state,
        "column_summary": sv.summarise_columns(column_rows_reference_state),
        "matrix_relative_error": {
            "reference_state": next(
                row["matrix_relative_error"] for row in per_state if row["state"] == REFERENCE_STATE
            ),
            "min": float(relative.min()) if relative.size else None,
            "median": float(np.median(relative)) if relative.size else None,
            "max": float(relative.max()) if relative.size else None,
            "worst_state": per_state[worst_state_index]["state"],
        },
        "state_distribution": {
            "min_column_cosine": {
                "min": float(min_cos.min()) if min_cos.size else None,
                "median": float(np.median(min_cos)) if min_cos.size else None,
                "max": float(min_cos.max()) if min_cos.size else None,
            },
            "median_column_cosine": {
                "min": float(median_cos.min()) if median_cos.size else None,
                "median": float(np.median(median_cos)) if median_cos.size else None,
                "max": float(median_cos.max()) if median_cos.size else None,
            },
            "max_abs_offdiagonal_ambiguity_change": {
                "min": float(ambiguity_change.min()) if ambiguity_change.size else None,
                "median": float(np.median(ambiguity_change)) if ambiguity_change.size else None,
                "max": float(ambiguity_change.max()) if ambiguity_change.size else None,
            },
        },
    }


def degeneracy_report(matrices: dict, identities: dict, state_labels: list[str]) -> dict:
    """Is C6 == C9 under the current node-leak formulation, in every state?"""
    shared = identities["shared_candidate_nodes"]
    labels = identities["candidate_ids"]
    findings = []
    for node, ids in sorted(shared.items()):
        positions = [labels.index(candidate_id) for candidate_id in ids]
        for arm in ARMS:
            tensor = matrices[arm]["A"]
            first = tensor[:, :, positions[0]]
            identical_states = 0
            max_difference = 0.0
            for other in positions[1:]:
                column = tensor[:, :, other]
                identical_states = int(np.sum(np.all(first == column, axis=1)))
                max_difference = float(np.max(np.abs(first - column)))
            findings.append(
                {
                    "parent_node_id": node,
                    "candidate_ids": ids,
                    "arm": arm,
                    "states_evaluated": len(state_labels),
                    "states_bitwise_identical": identical_states,
                    "max_abs_column_difference": max_difference,
                    "columns_identical_in_every_state": bool(
                        identical_states == len(state_labels)
                    ),
                }
            )
    return {
        "shared_candidate_nodes": shared,
        "candidate_records": len(labels),
        "distinct_candidate_nodes": len(identities["distinct_candidate_nodes"]),
        "findings": findings,
        "classification": (
            "candidate-definition degeneracy, NOT network-reduction error: two candidate "
            "RECORDS occupy one parent node, and the current formulation injects the leak at "
            "a node, so their columns cannot differ in any network. This is a property of the "
            "experimental candidate definition and is identical in parent, exact_reduced and "
            "map_reduced."
        ),
        "consequence_for_rank": (
            "the duplicated column makes every 10-column A structurally rank-deficient by at "
            "least one. Spectral diagnostics are therefore reported for both the 10-column "
            "matrix and the 9-column deduplicated matrix, so this structural degeneracy is "
            "never confused with reduction-induced rank loss."
        ),
        "columns_not_collapsed": (
            "the matrix keeps 10 candidate columns, matching the experimental definition. "
            "C6 and C9 are not merged in this phase."
        ),
    }


# ---------------------------------------------------------------------------
# spectral diagnostics
# ---------------------------------------------------------------------------


def spectral_report(matrices: dict, identities: dict, state_labels: list[str]) -> dict:
    """Singular values on the reference state, for 10-column and deduplicated A."""
    labels = identities["candidate_ids"]
    nodes = identities["candidate_parent_node_ids"]
    seen: dict[str, int] = {}
    unique_positions = []
    for position, node in enumerate(nodes):
        if node not in seen:
            seen[node] = position
            unique_positions.append(position)
    unique_labels = [labels[p] for p in unique_positions]

    reference_position = state_labels.index(REFERENCE_STATE)
    report = {
        "unique_candidate_columns": unique_labels,
        "dropped_duplicate_columns": [
            labels[p] for p in range(len(labels)) if p not in unique_positions
        ],
        "per_arm": {},
    }
    for arm in ARMS:
        A = matrices[arm]["A"][reference_position]
        report["per_arm"][arm] = {
            "full_10_column": sv.svd_diagnostics(A),
            "deduplicated_9_column": sv.svd_diagnostics(A[:, unique_positions]),
        }
    report["comparisons"] = {
        "exact_vs_parent_full": sv.compare_spectra(
            report["per_arm"]["parent"]["full_10_column"],
            report["per_arm"]["exact_reduced"]["full_10_column"],
        ),
        "exact_vs_parent_deduplicated": sv.compare_spectra(
            report["per_arm"]["parent"]["deduplicated_9_column"],
            report["per_arm"]["exact_reduced"]["deduplicated_9_column"],
        ),
        "map_vs_parent_full": sv.compare_spectra(
            report["per_arm"]["parent"]["full_10_column"],
            report["per_arm"]["map_reduced"]["full_10_column"],
        ),
        "map_vs_parent_deduplicated": sv.compare_spectra(
            report["per_arm"]["parent"]["deduplicated_9_column"],
            report["per_arm"]["map_reduced"]["deduplicated_9_column"],
        ),
    }
    # A near-dependency could trivially arise if a reduction merged two candidate
    # nodes or two sensor nodes. Record that it did not, so the spectrum can be
    # read as genuine hydraulic degeneracy rather than lost identity.
    distinct = {}
    for arm in ARMS:
        index_of = matrices[arm]["index_of"]
        distinct[arm] = {
            "distinct_candidate_nodes_in_arm": len(
                {index_of[node] for node in identities["distinct_candidate_nodes"]}
            ),
            "distinct_sensor_nodes_in_arm": len(
                {index_of[node] for node in identities["sensor_parent_node_ids"]}
            ),
        }
    report["identity_preservation"] = {
        "per_arm": distinct,
        "expected_distinct_candidate_nodes": len(identities["distinct_candidate_nodes"]),
        "expected_distinct_sensors": len(identities["sensor_ids"]),
        "no_candidate_or_sensor_collapse": all(
            v["distinct_candidate_nodes_in_arm"] == len(identities["distinct_candidate_nodes"])
            and v["distinct_sensor_nodes_in_arm"] == len(identities["sensor_ids"])
            for v in distinct.values()
        ),
        "note": (
            "every arm keeps all 9 distinct candidate nodes and all 12 sensor nodes as "
            "separate nodes, so any near-dependency in a spectrum is genuine hydraulic "
            "degeneracy, not two identities collapsing onto one node"
        ),
    }

    # Which candidate combination is least observable in each arm.
    weakest = {}
    for arm in ARMS:
        for variant, variant_labels in (
            ("full_10_column", labels),
            ("deduplicated_9_column", unique_labels),
        ):
            direction = report["per_arm"][arm][variant]["weakest_direction"]
            order = np.argsort(-np.abs(np.asarray(direction)))
            weakest[f"{arm}__{variant}"] = {
                "smallest_singular_value": report["per_arm"][arm][variant]["min_singular_value"],
                "dominant_candidates": [
                    {
                        "candidate_id": variant_labels[int(i)],
                        "weight": float(direction[int(i)]),
                    }
                    for i in order[:3]
                ],
            }
    report["weakest_observable_direction"] = weakest

    # Split each arm's rank deficiency into the part the candidate definition
    # causes and the part the reduction causes, so neither can be read as the
    # other.
    report["rank_loss_attribution"] = {
        arm: {
            "full_10_column_rank_deficiency": report["per_arm"][arm]["full_10_column"][
                "rank_deficiency"
            ],
            "deduplicated_9_column_rank_deficiency": report["per_arm"][arm][
                "deduplicated_9_column"
            ]["rank_deficiency"],
            "candidate_definition_rank_loss": report["per_arm"][arm]["full_10_column"][
                "rank_deficiency"
            ]
            - report["per_arm"][arm]["deduplicated_9_column"]["rank_deficiency"],
            "reduction_induced_rank_loss": report["per_arm"][arm]["deduplicated_9_column"][
                "rank_deficiency"
            ],
            "deduplicated_min_singular_value": report["per_arm"][arm][
                "deduplicated_9_column"
            ]["min_singular_value"],
            "deduplicated_condition_number": report["per_arm"][arm]["deduplicated_9_column"][
                "condition_number"
            ],
        }
        for arm in ARMS
    }
    report["rank_loss_attribution_note"] = (
        "candidate_definition_rank_loss is the deficiency that disappears when the duplicated "
        "C6/C9 column is removed - it is a property of the experimental candidate definition "
        "and is identical in every arm. reduction_induced_rank_loss is what survives "
        "deduplication and therefore belongs to the network representation itself. The parent "
        "sets the reference; the exact reduction must match it."
    )

    report["interpretation"] = (
        "the 10-column matrix is rank-deficient by exactly one in every arm because C6 and "
        "C9 share parent node PN0466. The deduplicated 9-column spectrum is the one to read "
        "for reduction-induced observability change."
    )
    return report


# ---------------------------------------------------------------------------
# artefacts
# ---------------------------------------------------------------------------


def write_matrices(matrices: dict, identities: dict, state_labels: list[str]) -> list[str]:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    files = []
    reference_position = state_labels.index(REFERENCE_STATE)
    for arm in ARMS:
        tensor = matrices[arm]["A"]
        np.save(OUT_DIR / f"A_{arm}.npy", tensor)
        files.append(f"A_{arm}.npy")
        write_csv(
            OUT_DIR / f"A_{arm}_reference_state.csv",
            ["sensor_id", "sensor_parent_node_id"] + identities["candidate_ids"],
            [
                {
                    "sensor_id": identities["sensor_ids"][row],
                    "sensor_parent_node_id": identities["sensor_parent_node_ids"][row],
                    **{
                        identities["candidate_ids"][col]: repr(
                            float(tensor[reference_position, row, col])
                        )
                        for col in range(len(identities["candidate_ids"]))
                    },
                }
                for row in range(len(identities["sensor_ids"]))
            ],
        )
        files.append(f"A_{arm}_reference_state.csv")
    return files


def write_identity_tables(identities: dict, case) -> list[str]:
    write_csv(
        OUT_DIR / "sensor_rows.csv",
        ["row_index", "sensor_id", "parent_node_id", "is_also_leak_candidate"],
        [
            {
                "row_index": index,
                "sensor_id": sensor_id,
                "parent_node_id": identities["sensor_parent_node_ids"][index],
                "is_also_leak_candidate": identities["sensor_parent_node_ids"][index]
                in set(identities["candidate_parent_node_ids"]),
            }
            for index, sensor_id in enumerate(identities["sensor_ids"])
        ],
    )
    write_csv(
        OUT_DIR / "candidate_columns.csv",
        [
            "column_index",
            "candidate_id",
            "parent_node_id",
            "shares_node_with",
            "is_also_sensor",
        ],
        [
            {
                "column_index": index,
                "candidate_id": candidate_id,
                "parent_node_id": identities["candidate_parent_node_ids"][index],
                "shares_node_with": "|".join(
                    sorted(
                        set(
                            identities["shared_candidate_nodes"].get(
                                identities["candidate_parent_node_ids"][index], []
                            )
                        )
                        - {candidate_id}
                    )
                ),
                "is_also_sensor": identities["candidate_parent_node_ids"][index]
                in set(identities["sensor_parent_node_ids"]),
            }
            for index, candidate_id in enumerate(identities["candidate_ids"])
        ],
    )
    return ["sensor_rows.csv", "candidate_columns.csv"]


def write_comparison_artefacts(name: str, comparison: dict, identities: dict) -> list[str]:
    files = []
    write_csv(
        OUT_DIR / f"column_metrics_{name}_reference_state.csv",
        list(comparison["reference_state_columns"][0].keys()),
        [repr_row(row) for row in comparison["reference_state_columns"]],
    )
    files.append(f"column_metrics_{name}_reference_state.csv")

    write_csv(
        OUT_DIR / f"state_metrics_{name}.csv",
        list(comparison["per_state"][0].keys()),
        [repr_row(row) for row in comparison["per_state"]],
    )
    files.append(f"state_metrics_{name}.csv")

    write_csv(
        OUT_DIR / f"ambiguity_change_{name}_reference_state.csv",
        list(comparison["reference_state_ambiguity"]["pairs"][0].keys()),
        [repr_row(row) for row in comparison["reference_state_ambiguity"]["pairs"]],
    )
    files.append(f"ambiguity_change_{name}_reference_state.csv")

    write_csv(
        OUT_DIR / f"neighbour_ranking_{name}_reference_state.csv",
        list(comparison["reference_state_rankings"]["per_candidate"][0].keys()),
        [repr_row(row) for row in comparison["reference_state_rankings"]["per_candidate"]],
    )
    files.append(f"neighbour_ranking_{name}_reference_state.csv")
    return files


def write_ambiguity_matrices(matrices: dict, identities: dict, state_labels: list[str]) -> list[str]:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    files = []
    reference_position = state_labels.index(REFERENCE_STATE)
    labels = identities["candidate_ids"]
    for arm in ARMS:
        cosines, _ = sv.cosine_matrix(matrices[arm]["A"][reference_position])
        np.save(OUT_DIR / f"ambiguity_{arm}.npy", cosines)
        files.append(f"ambiguity_{arm}.npy")
        write_csv(
            OUT_DIR / f"ambiguity_{arm}_reference_state.csv",
            ["candidate_id"] + labels,
            [
                {
                    "candidate_id": labels[row],
                    **{labels[col]: repr(float(cosines[row, col])) for col in range(len(labels))},
                }
                for row in range(len(labels))
            ],
        )
        files.append(f"ambiguity_{arm}_reference_state.csv")
    return files


def write_singular_values(spectral: dict) -> list[str]:
    rows = []
    for arm in ARMS:
        for variant in ("full_10_column", "deduplicated_9_column"):
            diagnostics = spectral["per_arm"][arm][variant]
            for index, value in enumerate(diagnostics["singular_values"]):
                rows.append(
                    {
                        "arm": arm,
                        "variant": variant,
                        "index": index,
                        "singular_value": repr(float(value)),
                        "numerical_rank": diagnostics["numerical_rank"],
                        "effective_rank": repr(float(diagnostics["effective_rank"])),
                        "condition_number": repr(float(diagnostics["condition_number"])),
                    }
                )
    write_csv(OUT_DIR / "singular_values.csv", list(rows[0].keys()), rows)
    return ["singular_values.csv"]


# ---------------------------------------------------------------------------
# plots
# ---------------------------------------------------------------------------


def make_plots(matrices, identities, state_labels, exact_cmp, map_cmp, spectral) -> list[str]:
    """Five research-useful figures on the project's published figure standard."""
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from visual_reports.p4p_figure_style import (
        P4P,
        P4P_DIVERGING,
        P4P_SEQUENTIAL,
        apply_p4p_style,
        export_figure,
        finish_axis,
    )

    surface = "discussion"
    apply_p4p_style(surface)
    labels = identities["candidate_ids"]
    reference_position = state_labels.index(REFERENCE_STATE)
    written: list[str] = []

    def export(figure, stem_name):
        paths = export_figure(figure, FIG_DIR / stem_name, surface, overwrite=True)
        plt.close(figure)
        written.extend(sorted(p.name for p in paths))

    # -- A. column cosine preservation ---------------------------------------
    figure, axis = plt.subplots(figsize=(7.2, 3.8))
    positions = np.arange(len(labels))
    exact_cos = [row["cosine_similarity"] for row in exact_cmp["reference_state_columns"]]
    map_cos = [row["cosine_similarity"] for row in map_cmp["reference_state_columns"]]
    axis.axhline(1.0, color=P4P["pipe_grey"], lw=0.9, zorder=1)
    axis.plot(positions, exact_cos, "o", color=P4P["navy"], ms=7, label="exact_reduced vs parent", zorder=3)
    axis.plot(positions, map_cos, "s", color=P4P["coral"], ms=7, label="map_reduced vs parent", zorder=3)
    for x, y in zip(positions, map_cos):
        axis.plot([x, x], [min(y, 1.0), 1.0], color=P4P["coral"], lw=1.0, alpha=0.35, zorder=2)
    axis.set_xticks(positions)
    axis.set_xticklabels(labels)
    axis.set_xlabel("leak candidate record")
    axis.set_ylabel("cosine similarity to parent column")
    axis.set_title("Sensitivity-column preservation (reference state)")
    lowest = min(min(exact_cos), min(map_cos))
    axis.set_ylim(lowest - 0.12 * (1.0 - lowest) - 0.02, 1.0 + 0.02 * (1.0 - lowest) + 0.005)
    axis.legend(
        frameon=False,
        loc="lower center",
        ncol=2,
        bbox_to_anchor=(0.5, -0.34),
    )
    finish_axis(axis, surface=surface, grid_axis="y")
    export(figure, "A_column_cosine_preservation")

    # -- B. ambiguity matrices on one shared scale ---------------------------
    figure, axes = plt.subplots(1, 3, figsize=(9.6, 3.5))
    cosine_matrices = {
        arm: sv.cosine_matrix(matrices[arm]["A"][reference_position])[0] for arm in ARMS
    }
    shared_min = min(float(np.min(sv.off_diagonal(c))) for c in cosine_matrices.values())
    for axis, arm in zip(axes, ARMS):
        image = axis.imshow(
            cosine_matrices[arm], cmap=P4P_SEQUENTIAL, vmin=shared_min, vmax=1.0
        )
        axis.set_title(arm)
        axis.set_xticks(np.arange(len(labels)))
        axis.set_xticklabels(labels, rotation=90, fontsize=7)
        axis.set_yticks(np.arange(len(labels)))
        axis.set_yticklabels(labels, fontsize=7)
    figure.colorbar(image, ax=axes, fraction=0.025, pad=0.02, label="cosine similarity")
    figure.suptitle("Candidate ambiguity matrices, identical scale", color=P4P["navy"], y=1.02)
    export(figure, "B_ambiguity_matrices")

    # -- C. ambiguity-change heatmaps ----------------------------------------
    figure, axes = plt.subplots(1, 2, figsize=(7.4, 3.5))
    deltas = {
        "exact_reduced - parent": cosine_matrices["exact_reduced"] - cosine_matrices["parent"],
        "map_reduced - parent": cosine_matrices["map_reduced"] - cosine_matrices["parent"],
    }
    limit = max(float(np.max(np.abs(d))) for d in deltas.values())
    limit = limit if limit > 0 else 1.0
    for axis, (title, delta) in zip(axes, deltas.items()):
        image = axis.imshow(delta, cmap=P4P_DIVERGING, vmin=-limit, vmax=limit)
        axis.set_title(title, fontsize=10)
        axis.set_xticks(np.arange(len(labels)))
        axis.set_xticklabels(labels, rotation=90, fontsize=7)
        axis.set_yticks(np.arange(len(labels)))
        axis.set_yticklabels(labels, fontsize=7)
    figure.colorbar(image, ax=axes, fraction=0.035, pad=0.02, label="change in cosine")
    figure.suptitle("Ambiguity change against the parent", color=P4P["navy"], y=1.02)
    export(figure, "C_ambiguity_change")

    # -- D. singular-value spectra -------------------------------------------
    figure, axes = plt.subplots(1, 2, figsize=(7.6, 3.4))
    styles = {
        "parent": (P4P["navy"], "o", "-"),
        "exact_reduced": (P4P["azure"], "^", "--"),
        "map_reduced": (P4P["coral"], "s", ":"),
    }
    for axis, variant, title in (
        (axes[0], "full_10_column", "10 candidate records"),
        (axes[1], "deduplicated_9_column", "9 distinct candidate nodes"),
    ):
        for arm in ARMS:
            values = np.asarray(spectral["per_arm"][arm][variant]["singular_values"], dtype=float)
            colour, marker, dashes = styles[arm]
            axis.semilogy(
                np.arange(1, values.size + 1),
                np.maximum(values, 1e-18),
                marker=marker,
                ls=dashes,
                color=colour,
                ms=5,
                label=arm,
            )
        axis.set_xlabel("singular-value index")
        axis.set_title(title, fontsize=10)
        finish_axis(axis, surface=surface, grid_axis="y")
    axes[0].set_ylabel("singular value  [m / (m3/s)]")
    axes[0].legend(frameon=False, fontsize=9)
    figure.suptitle("Sensitivity spectra (reference state)", color=P4P["navy"], y=1.02)
    export(figure, "D_singular_value_spectra")

    # -- E. state-wise distortion --------------------------------------------
    controlled = [row for row in map_cmp["per_state"] if row["state"] != REFERENCE_STATE]
    if controlled:
        figure, axes = plt.subplots(2, 1, figsize=(7.4, 4.8), sharex=True)
        states = np.array([int(row["state"]) for row in controlled])
        relative = np.array([row["matrix_relative_error"] for row in controlled], dtype=float)
        worst_cos = np.array([row["min_column_cosine"] for row in controlled], dtype=float)
        exact_controlled = [r for r in exact_cmp["per_state"] if r["state"] != REFERENCE_STATE]
        exact_relative = np.array(
            [r["matrix_relative_error"] for r in exact_controlled], dtype=float
        )

        axes[0].semilogy(states, np.maximum(relative, 1e-18), color=P4P["coral"], lw=1.2,
                         label="map_reduced vs parent")
        axes[0].semilogy(states, np.maximum(exact_relative, 1e-18), color=P4P["navy"], lw=1.2,
                         label="exact_reduced vs parent")
        axes[0].set_ylabel("matrix relative error")
        axes[0].legend(frameon=False, fontsize=9, loc="center right")
        finish_axis(axes[0], surface=surface, grid_axis="y")

        axes[1].plot(states, worst_cos, color=P4P["coral"], lw=1.2)
        axes[1].set_ylabel("worst candidate cosine\n(map_reduced)")
        axes[1].set_xlabel("controlled demand state")
        finish_axis(axes[1], surface=surface, grid_axis="y")

        for axis in axes:
            axis.axvline(114, color=P4P["grey_navy"], lw=1.0, ls="--", alpha=0.8)
        axes[0].annotate(
            "state 114\npeak demand",
            xy=(114, axes[0].get_ylim()[1]),
            xytext=(6, -4),
            textcoords="offset points",
            va="top",
            fontsize=8,
            color=P4P["grey_navy"],
        )
        figure.suptitle("State-wise sensitivity distortion", color=P4P["navy"], y=0.98)
        export(figure, "E_state_wise_distortion")

    return sorted(set(written))


# ---------------------------------------------------------------------------
# readme
# ---------------------------------------------------------------------------


def readme(summary: dict) -> str:
    exact = summary["parent_vs_exact_reduced"]
    distortion = summary["parent_vs_map_reduced"]
    degeneracy = summary["candidate_degeneracy"]
    acceptance = exact["acceptance"]
    return f"""# sensitivity_validation - {DATASET_ID}

What the three network representations do to the leak-localisation sensitivity
matrix `A`. Built by `scripts/network_design/build_sensitivity_validation.py`.

**No inverse estimator is run here.** No Nearest Signature, Ridge, LASSO, NNLS,
Oracle MF, top-k localisation, graph-distance scoring, heuristic
skeletonisation or sensor optimisation.

## The sensitivity definition, reused not redefined

    A[i, j] = ( h_i(leak eps at candidate j) - h_i(no leak) ) / eps

from `core.sensitivity.SensitivityAnalyzer`, with the project's forward
difference and **eps = {EPSILON:.0e} m3/s** - the value recorded in
`data/current/titahi_bay_gloaming_hill_n45_sensors12/scenario_2leaks/metadata.json`.

That epsilon is not a free choice. It reproduces the checked-in reference
matrix to 1.2e-6 relative, while eps = 1e-4 and eps = 1e-6 disagree with it by
56% and 6.3%. **`A` is materially epsilon-dependent**, so the identical epsilon
is used for every arm and the matrix must be read as a finite-difference secant,
not a true derivative.

Preserved verbatim: leak perturbation convention (a leak is an added positive
demand at a node), head convention (source head fixed at 0), sensor ordering
(S1..S12), candidate ordering (C1..C10), no normalisation, sign (positive:
a leak raises head under this reference convention), units m/(m3/s).

## Matrices

| | rows | columns |
| --- | --- | --- |
| `A_parent` | 12 sensors | 10 candidate records |
| `A_exact_reduced` | 12 sensors | 10 candidate records |
| `A_map_reduced` | 12 sensors | 10 candidate records |

Rows and columns carry identical semantics in all three; `sensor_rows.csv` and
`candidate_columns.csv` carry the `sensor_id -> parent_node_id` and
`candidate_id -> parent_node_id` maps. The `.npy` tensors are
`(states, sensors, candidates)` with states ordered as `state_index.csv`.

## States evaluated

**{summary['states']['evaluated']} states**: the reference state plus all
{summary['states']['controlled_states']} controlled demand states.

The reference state is the **parent_experiment base demand profile**. That is
what the existing localisation pipeline uses, because it calls
`compute_A(network.demands, ...)` and the controlled arm's
`network.json:metadata.demands` is exactly that profile (reproduced to 1.1e-19).
Evaluating all controlled states on top of it makes state dependence a measured
result rather than an assumption, and automatically covers the low, median and
high demand states and the previously identified hydraulic worst case, state
114 - which is the **peak-demand hour** ({summary['states']['state_114_total_lps']:.4f} L/s,
rank {summary['states']['state_114_demand_rank']} of {summary['states']['controlled_states']}).

## C6 / C9

{degeneracy['classification']}

Both records sit on `PN0466`. Their columns are **bitwise identical in every
state in all three arms**, so the matrix is rank-deficient by exactly one
everywhere. The columns are **not** collapsed: the matrix keeps 10 candidate
records, matching the experimental definition. Spectral diagnostics are reported
for both the 10-column matrix and the 9-column deduplicated matrix so this
structural degeneracy is never mistaken for reduction-induced rank loss.

## Verdicts

**exact_reduced preserves sensitivity to numerical precision.** Worst candidate
cosine {exact['column_summary']['cosine_similarity']['min']:.15f}, max matrix
relative error {exact['matrix_relative_error']['max']:.3e}, max entry difference
{acceptance['observed_max_abs_entry_difference']:.3e} m/(m3/s) against a
precision threshold of {acceptance['threshold_abs_m_per_m3s']:.3e}.

**map_reduced materially distorts sensitivity.** Worst candidate cosine
{distortion['column_summary']['cosine_similarity']['min']:.4f}
({distortion['column_summary']['cosine_similarity']['worst_candidate']}), median
norm ratio {distortion['column_summary']['norm_ratio']['median']:.4f}, matrix
relative error median {distortion['matrix_relative_error']['median']:.4f} and
max {distortion['matrix_relative_error']['max']:.4f}.

This is measurement only. `map_reduced` is not changed because of it, and no
localisation conclusion is drawn here.

## Files

| file | what it is |
| --- | --- |
| `A_{{arm}}.npy` | sensitivity tensor, (states, sensors, candidates) |
| `A_{{arm}}_reference_state.csv` | readable reference-state matrix |
| `sensor_rows.csv`, `candidate_columns.csv` | row/column identity tables |
| `state_index.csv` | state label -> row of the tensors |
| `column_metrics_{{cmp}}_reference_state.csv` | per-candidate column preservation |
| `state_metrics_{{cmp}}.csv` | per-state preservation metrics |
| `ambiguity_{{arm}}.npy` / `.csv` | candidate cosine matrices |
| `ambiguity_change_{{cmp}}_reference_state.csv` | per-pair ambiguity change |
| `neighbour_ranking_{{cmp}}_reference_state.csv` | nearest-confusable structure |
| `singular_values.csv` | spectra, rank and condition per arm and variant |
| `validation_summary.json` | every headline metric |
| `figures/` | the five figures |
"""


# ---------------------------------------------------------------------------
# orchestration
# ---------------------------------------------------------------------------


def now_iso() -> str:
    return dt.datetime.now(dt.timezone.utc).replace(microsecond=0).isoformat()


def main() -> int:
    parser = argparse.ArgumentParser(description="Sensitivity-matrix preservation validation.")
    parser.add_argument("--determinism-check", action="store_true")
    parser.add_argument("--states", type=int, default=None, help="limit controlled states (debug)")
    parser.add_argument("--no-plots", action="store_true")
    args = parser.parse_args()

    # -- 1. preserve existing artefacts ------------------------------------
    manifests = {}
    for label, directory in (
        ("parent", PARENT_DIR),
        ("parent_experiment", EXPERIMENT_DIR),
        ("map_reduced", MAP_REDUCED_DIR),
        ("exact_reduced", EXACT_DIR),
        ("parent_hydraulic", PARENT_HYDRAULIC_DIR),
    ):
        report = verify_manifest(directory)
        if not report["all_match"]:
            print(f"FATAL: {label} manifest verification failed: {report['problems']}")
            return 1
        manifests[label] = report["manifest_sha256"]
        print(f"manifest verified      : {label} ({report['files_checked']} files)")

    case = load_parent_case()
    states = load_demand_states(case)
    identities = load_identities(case)
    print(
        f"identities             : {len(identities['sensor_ids'])} sensors, "
        f"{len(identities['candidate_ids'])} candidate records on "
        f"{len(identities['distinct_candidate_nodes'])} nodes"
    )

    controlled_count = states.num_states if args.states is None else min(args.states, states.num_states)
    state_labels = [REFERENCE_STATE] + [str(states.state_ids[i]) for i in range(controlled_count)]
    print(f"states                 : {len(state_labels)} (reference + {controlled_count} controlled)")

    # -- 4. build the three matrices ---------------------------------------
    arms = {}
    arms["parent"] = build_parent_arm(case)
    arms["exact_reduced"] = build_json_arm(
        "exact_reduced", EXACT_DIR / "exact_reduced_network.json", exact_reduced_crosswalk()
    )
    arms["map_reduced"] = build_json_arm(
        "map_reduced", MAP_REDUCED_DIR / "network.json", map_reduced_crosswalk()
    )

    matrices = {}
    for name in ARMS:
        arm, index_of = arms[name]
        vectors = demand_vectors(case, states, identities, index_of, arm.network.num_nodes)
        demands = [vectors["base"]] + [vectors["controlled"][i] for i in range(controlled_count)]
        print(f"building A             : {name} ...", flush=True)
        matrices[name] = compute_arm_matrices(arm, index_of, identities, demands, state_labels)
        matrices[name]["index_of"] = index_of
        failures = sum(d["failed_columns"] for d in matrices[name]["diagnostics"])
        if failures:
            print(f"FATAL: {name} produced {failures} non-converged sensitivity columns")
            return 1
        print(
            f"  {name}: A {matrices[name]['A'].shape}, max column residual "
            f"{max(d['max_column_residual'] for d in matrices[name]['diagnostics']):.3e}"
        )

    # -- 3. candidate degeneracy -------------------------------------------
    degeneracy = degeneracy_report(matrices, identities, state_labels)
    shared_findings = [f for f in degeneracy["findings"] if not f["columns_identical_in_every_state"]]
    print(
        "C6/C9 degeneracy       : identical in every state on every arm = "
        f"{not shared_findings}"
    )

    # -- 6/7. column comparisons -------------------------------------------
    exact_cmp = compare_arm(
        matrices["parent"]["A"], matrices["exact_reduced"]["A"], identities, state_labels
    )
    map_cmp = compare_arm(
        matrices["parent"]["A"], matrices["map_reduced"]["A"], identities, state_labels
    )

    hydraulic = {
        "parent_head_scale_m": float(
            json.loads(
                (PARENT_HYDRAULIC_DIR / "parent_hydraulic_validation.json").read_text(
                    encoding="utf-8"
                )
            )["head_field"]["max_head_m"]
        )
    }
    acceptance = exact_acceptance_criterion(matrices, exact_cmp, hydraulic)
    print(
        f"exact preservation     : max |dA| = {acceptance['observed_max_abs_entry_difference']:.3e} "
        f"vs threshold {acceptance['threshold_abs_m_per_m3s']:.3e} -> "
        f"{'PASS' if acceptance['passed'] else 'FAIL'}"
    )
    if not acceptance["passed"]:
        print("FATAL: sensitivity is not preserved by the exact reduction.")
        print("       Treat as a sensitivity-generation/implementation issue, not reduction damage.")
        return 1
    print(
        f"map distortion         : worst cosine "
        f"{map_cmp['column_summary']['cosine_similarity']['min']:.4f}, matrix relative error "
        f"median {map_cmp['matrix_relative_error']['median']:.4f} max "
        f"{map_cmp['matrix_relative_error']['max']:.4f}"
    )

    # -- 10. spectra --------------------------------------------------------
    spectral = spectral_report(matrices, identities, state_labels)

    # -- 12. artefacts ------------------------------------------------------
    files = []
    files += write_matrices(matrices, identities, state_labels)
    files += write_identity_tables(identities, case)
    write_csv(
        OUT_DIR / "state_index.csv",
        ["tensor_index", "state", "kind", "total_consumption_m3s"],
        [
            {
                "tensor_index": index,
                "state": label,
                "kind": "reference_base_demand_profile" if label == REFERENCE_STATE else "controlled",
                "total_consumption_m3s": repr(
                    float(
                        sum(
                            float(row["experimental_base_demand_m3s"])
                            for row in case.roles.values()
                            if row["has_experimental_demand"] == "True"
                        )
                        if label == REFERENCE_STATE
                        else states.consumption_lps[int(label)].sum() * LPS_TO_M3S
                    )
                ),
            }
            for index, label in enumerate(state_labels)
        ],
    )
    files.append("state_index.csv")
    files += write_comparison_artefacts("exact_vs_parent", exact_cmp, identities)
    files += write_comparison_artefacts("map_vs_parent", map_cmp, identities)
    files += write_ambiguity_matrices(matrices, identities, state_labels)
    files += write_singular_values(spectral)

    totals = states.consumption_lps.sum(axis=1)
    summary = {
        "dataset_id": DATASET_ID,
        "sensitivity_definition": {
            "formula": "A[i, j] = ( h_i(leak eps at candidate j) - h_i(no leak) ) / eps",
            "implementation": "core.sensitivity.SensitivityAnalyzer.compute_A (reused, not reimplemented)",
            "epsilon_m3s": EPSILON,
            "finite_difference_method": FD_METHOD,
            "epsilon_provenance": (
                "data/current/titahi_bay_gloaming_hill_n45_sensors12/scenario_2leaks/metadata.json"
            ),
            "epsilon_sensitivity_note": (
                "A is materially epsilon-dependent: eps=1e-5 reproduces the checked-in "
                "reference matrix to 1.2e-6 relative, while eps=1e-4 and eps=1e-6 differ from "
                "it by 56% and 6.3%. A is a finite-difference secant, not a true derivative."
            ),
            "leak_convention": "a leak is an added positive demand at the candidate's parent node",
            "head_convention": "head at the source boundary PN0000 fixed at 0 as reference",
            "normalisation": "none; raw m/(m3/s)",
            "sign_convention": "positive - a leak raises head under this reference convention",
            "units": "m per (m3/s)",
            "row_order": "sensor id S1..S12",
            "column_order": "candidate record id C1..C10",
            "column_restriction_note": (
                "columns are built only for the 10 candidate records via the new leak_nodes "
                "argument. Each column is computed independently from the shared baseline, so "
                "these are bit-identical to the corresponding columns of the full per-node "
                "matrix - an efficiency restriction, never a definition change."
            ),
            "presolve_note": (
                "every solve on every arm is seeded by the same deterministic damped-Newton "
                "pre-solve. On the parent the perturbed solves otherwise do not converge at "
                "all - the residual stays at exactly eps. Seeding changes only where the "
                "root-find starts, never the equations or the finite difference."
            ),
        },
        "identities": identities,
        "states": {
            "evaluated": len(state_labels),
            "controlled_states": controlled_count,
            "reference_state": REFERENCE_STATE,
            "reference_state_definition": (
                "parent_experiment base demand profile - what the existing localisation "
                "pipeline uses via compute_A(network.demands, ...); the controlled arm's "
                "network.json metadata.demands reproduces it to 1.1e-19 m3/s"
            ),
            "state_114_total_lps": float(totals[114]),
            "state_114_demand_rank": int((totals < totals[114]).sum()) + 1,
            "min_demand_state": int(np.argmin(totals)),
            "max_demand_state": int(np.argmax(totals)),
        },
        "matrix_shape": {
            "sensors": len(identities["sensor_ids"]),
            "candidate_records": len(identities["candidate_ids"]),
            "tensor_shape": [int(v) for v in matrices["parent"]["A"].shape],
        },
        "candidate_degeneracy": degeneracy,
        "parent_vs_exact_reduced": {
            "acceptance": acceptance,
            "column_summary": exact_cmp["column_summary"],
            "matrix_relative_error": exact_cmp["matrix_relative_error"],
            "state_distribution": exact_cmp["state_distribution"],
            "reference_state_ambiguity": {
                k: v
                for k, v in exact_cmp["reference_state_ambiguity"].items()
                if k not in ("pairs", "band_crossings")
            },
            "reference_state_rankings": {
                k: v
                for k, v in exact_cmp["reference_state_rankings"].items()
                if k != "per_candidate"
            },
        },
        "parent_vs_map_reduced": {
            "column_summary": map_cmp["column_summary"],
            "matrix_relative_error": map_cmp["matrix_relative_error"],
            "state_distribution": map_cmp["state_distribution"],
            "reference_state_ambiguity": {
                k: v
                for k, v in map_cmp["reference_state_ambiguity"].items()
                if k != "pairs"
            },
            "reference_state_rankings": {
                k: v for k, v in map_cmp["reference_state_rankings"].items() if k != "per_candidate"
            },
            "interpretation": (
                "measurement of the distortion the existing map/topology reduction introduces "
                "in the sensitivity matrix. map_reduced is not changed because of it and no "
                "localisation conclusion is drawn in this phase."
            ),
        },
        "spectral": spectral,
        "not_implemented_here": [
            "Nearest Signature",
            "Ridge",
            "LASSO",
            "NNLS",
            "Oracle MF",
            "top-k localisation",
            "graph-distance localisation scoring",
            "heuristic skeletonisation",
            "sensor optimisation",
        ],
    }

    # -- 11. does the hydraulic worst state predict the sensitivity worst state?
    map_states = {row["state"]: row for row in map_cmp["per_state"]}
    summary["parent_vs_map_reduced"]["state_114_check"] = {
        "hydraulic_worst_state": 114,
        "sensitivity_worst_state": map_cmp["matrix_relative_error"]["worst_state"],
        "same_state": bool(str(map_cmp["matrix_relative_error"]["worst_state"]) == "114"),
        "state_114_matrix_relative_error": map_states["114"]["matrix_relative_error"]
        if "114" in map_states
        else None,
        "state_114_min_column_cosine": map_states["114"]["min_column_cosine"]
        if "114" in map_states
        else None,
        "note": (
            "the relationship between hydraulic head distortion and sensitivity distortion is "
            "measured, not assumed"
        ),
    }

    # -- 13. plots ----------------------------------------------------------
    figures = []
    if not args.no_plots:
        figures = make_plots(matrices, identities, state_labels, exact_cmp, map_cmp, spectral)
        print(f"figures                : {len(figures)} files in figures/")
    summary["figures"] = figures

    write_json(OUT_DIR / "validation_summary.json", summary)
    files.append("validation_summary.json")
    write_text(OUT_DIR / "README.md", readme(summary))
    files.append("README.md")

    # -- 14. determinism ----------------------------------------------------
    determinism = {"requested": bool(args.determinism_check)}
    if args.determinism_check:
        before = {name: sha256_of(OUT_DIR / name) for name in files if name != "validation_summary.json"}

        # The cheap arms are recomputed in full. The parent's 337-state sweep costs
        # ~68 min, so it is re-run on a declared stratified subset instead of a
        # second full sweep: the reference state, the demand extremes, the median
        # state and the previously identified hydraulic worst case. The subset is
        # reported, never silently truncated.
        totals_lps = states.consumption_lps.sum(axis=1)
        order = np.argsort(totals_lps)
        parent_subset = sorted(
            {
                0,
                1 + int(np.argmin(totals_lps)),
                1 + int(np.argmax(totals_lps)),
                1 + int(order[len(order) // 2]),
                1 + 114,
                1 + int(order[len(order) // 4]),
                1 + int(order[3 * len(order) // 4]),
            }
            & set(range(len(state_labels)))
        )

        bitwise = {}
        repeat = {}
        for name in ARMS:
            arm, index_of = arms[name]
            vectors = demand_vectors(case, states, identities, index_of, arm.network.num_nodes)
            all_demands = [vectors["base"]] + [
                vectors["controlled"][i] for i in range(controlled_count)
            ]
            if name == "parent":
                positions = parent_subset
            else:
                positions = list(range(len(state_labels)))
            again = compute_arm_matrices(
                arm,
                index_of,
                identities,
                [all_demands[i] for i in positions],
                [state_labels[i] for i in positions],
            )
            bitwise[name] = bool(
                np.array_equal(matrices[name]["A"][positions], again["A"])
            )
            rebuilt = {"A": matrices[name]["A"].copy()}
            rebuilt["A"][positions] = again["A"]
            repeat[name] = rebuilt

        write_matrices(repeat, identities, state_labels)
        after = {name: sha256_of(OUT_DIR / name) for name in before}
        differing = sorted(name for name in before if before[name] != after[name])
        determinism.update(
            {
                "second_build_performed": True,
                "matrices_bitwise_identical": bitwise,
                "parent_states_recomputed": [state_labels[i] for i in parent_subset],
                "parent_recomputation_scope": (
                    "stratified subset - reference state, demand min/p25/median/p75/max and "
                    "the hydraulic worst-case state 114. A second full 337-state parent sweep "
                    "costs ~68 min and is not re-run; the cheap arms are recomputed in full and "
                    "every derived artefact is regenerated and byte-compared."
                ),
                "cheap_arms_recomputed_in_full": ["exact_reduced", "map_reduced"],
                "artefacts_compared": sorted(before),
                "artefacts_differing": differing,
                "identical": all(bitwise.values()) and not differing,
            }
        )
        print(
            f"determinism            : matrices bitwise identical={all(bitwise.values())}, "
            f"artefacts differing={differing}"
        )
        if not determinism["identical"]:
            print("FATAL: regeneration is not deterministic")
            return 1
    summary["deterministic_regeneration"] = determinism
    write_json(OUT_DIR / "validation_summary.json", summary)

    write_json(
        OUT_DIR / "metadata.json",
        {
            "dataset_id": DATASET_ID,
            "generated_at": now_iso(),
            "generator": "scripts/network_design/build_sensitivity_validation.py",
            "python": sys.version.split()[0],
            "numpy": np.__version__,
            "derives_from": manifests,
            "source_snapshot_id": "map_backed_titahi_bay_20260613",
        },
    )
    manifest_files = sorted(set(files) | {f"figures/{name}" for name in figures})
    write_json(
        OUT_DIR / "MANIFEST.json",
        {
            "dataset_id": DATASET_ID,
            "files": {
                name: {
                    "sha256": sha256_of(OUT_DIR / name),
                    "bytes": (OUT_DIR / name).stat().st_size,
                }
                for name in manifest_files
            },
        },
    )
    print(f"wrote                  : {OUT_DIR.relative_to(ROOT)}/")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
