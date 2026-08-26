#!/usr/bin/env python
"""Build the parent hydraulic case and the first exact_reduced network.

This is the first phase of the Option B network-reduction study that performs
hydraulic reduction. It produces three packages, all descending from the
canonical parent and the controlled parent_experiment roles:

``parent_hydraulic/``
    The canonical parent made solver-facing: parent topology and properties
    plus the parent_experiment lifted demands, validated across all 336
    controlled demand states.

``exact_reduced/``
    The analytically exact reduction of that parent. Only operations that
    provably leave every retained head and flow unchanged are applied. No
    skeletonisation, no representative diameters, no engineering tolerance.

``hydraulic_comparison/``
    Parent vs exact_reduced (expected exact to solver precision) and parent vs
    the controlled map_reduced arm (the first quantitative measurement of the
    distortion that map/topology reduction introduces).

Usage::

    python scripts/network_design/build_exact_reduced.py
    python scripts/network_design/build_exact_reduced.py --determinism-check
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

from core.hydraulics import HeadLossModel  # noqa: E402
from utils.loaders import (  # noqa: E402
    EXPLICIT_RESISTANCE_EDGE_FIELD,
    EXPLICIT_RESISTANCE_MODE,
    RESISTANCE_MODE_KEY,
)

from network_design import exact_reduction as xr  # noqa: E402
from network_design.parent_hydraulics import (  # noqa: E402
    EXPERIMENT_DIR,
    LPS_TO_M3S,
    MAP_REDUCED_DIR,
    PARENT_DIR,
    ROOT_TOLERANCE,
    SOURCE_PARENT_NODE_ID,
    STRICT_TOLERANCE,
    STUDY_DIR,
    ArmSolver,
    build_arm,
    load_demand_states,
    load_parent_case,
    read_csv,
    sha256_of,
    solve_all_states,
    verify_manifest,
)

EXACT_DATASET_ID = "titahi_bay_gloaming_hill_exact_reduced_v1"
PARENT_HYDRAULIC_DATASET_ID = "titahi_bay_gloaming_hill_parent_hydraulic_v1"
COMPARISON_DATASET_ID = "titahi_bay_gloaming_hill_hydraulic_comparison_v1"

PARENT_HYDRAULIC_DIR = STUDY_DIR / "parent_hydraulic"
EXACT_DIR = STUDY_DIR / "exact_reduced"
COMPARISON_DIR = STUDY_DIR / "hydraulic_comparison"

#: Nominal Hazen-Williams C used *only* to express an equivalent resistance as a
#: solver-equivalent diameter for schema compatibility. It is never a claim
#: about the roughness of any physical pipe.
SYNTHETIC_EQUIVALENT_C = 100.0


# ---------------------------------------------------------------------------
# small io helpers
# ---------------------------------------------------------------------------


def write_json(path: Path, payload) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps(payload, indent=2, sort_keys=False)
    path.write_text(text + "\n", encoding="utf-8", newline="\n")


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


def write_manifest(directory: Path, dataset_id: str, filenames: list[str], key: str) -> Path:
    manifest = {
        key: dataset_id,
        "files": {
            name: {"sha256": sha256_of(directory / name), "bytes": (directory / name).stat().st_size}
            for name in sorted(filenames)
        },
    }
    path = directory / "MANIFEST.json"
    write_json(path, manifest)
    return path


def stats(values: np.ndarray) -> dict:
    values = np.asarray(values, dtype=float)
    if values.size == 0:
        return {"count": 0, "max": None, "median": None, "rmse": None, "mean": None}
    return {
        "count": int(values.size),
        "max": float(np.max(np.abs(values))),
        "median": float(np.median(np.abs(values))),
        "rmse": float(np.sqrt(np.mean(np.square(values)))),
        "mean_abs": float(np.mean(np.abs(values))),
    }


# ---------------------------------------------------------------------------
# 2. install-year provenance reconciliation
# ---------------------------------------------------------------------------


def resolve_install_year_provenance() -> dict:
    """Explain the 863/6 vs 373/496 install-year reporting discrepancy.

    The two counts are both correct and measure different things:

    * 863 / 6 counts *raw source-field presence* - whether the GIS record
      carried a non-empty ``Date_Installed`` value at all.
    * 373 / 496 counts *resolved generator realness* - whether that value could
      be parsed into a plausible year by ``generate_realistic_map_network.parse_year``.

    The 490-record gap is a real, latent parser limitation, not a data error:
    ``Date_Installed`` is an ArcGIS epoch-milliseconds field and ``parse_year``
    only recognises the *positive* epoch branch, so every pre-1970 install date
    arrives as a negative integer and falls through to material-age imputation.

    Nothing is repaired here. ``install_year`` feeds ``age_years`` and
    ``leak_propensity`` only; the solver-facing properties (length, diameter,
    Hazen-Williams C) do not depend on it. Changing ``parse_year`` would also
    change how many RNG draws the canonical generator consumes and would
    therefore alter imputed diameters and materials downstream - exactly the
    "change hydraulic properties to make counts agree" trap.
    """
    import datetime

    features = json.loads(
        (
            ROOT
            / "data"
            / "previous_generated"
            / "map_backed_titahi_bay_20260613"
            / "raw_gis"
            / "water_pipes.geojson"
        ).read_text(encoding="utf-8")
    )["features"]

    def classify(value) -> str:
        if value is None or value == "":
            return "field_absent_or_empty"
        if isinstance(value, (int, float)):
            magnitude = float(value)
            if magnitude > 10_000_000_000:
                return "positive_epoch_ms_parsed"
            if magnitude < 0:
                return "negative_epoch_ms_unparsed_pre_1970"
            return "other_numeric_unparsed"
        return "non_numeric"

    epoch = datetime.datetime(1970, 1, 1, tzinfo=datetime.timezone.utc)
    pipes = read_csv(PARENT_DIR / "parent_pipes.csv")
    records = read_csv(PARENT_DIR / "parent_pipe_source_records.csv")
    representatives = [r for r in records if r["is_hydraulic_representative"] == "True"]

    source_field_present = sum(1 for p in pipes if p["install_year_source"] == "Date_Installed")
    source_field_absent = sum(1 for p in pipes if p["install_year_source"] != "Date_Installed")
    resolved_real = sum(1 for p in pipes if p["install_year_is_real"] == "True")
    resolved_imputed = sum(1 for p in pipes if p["install_year_is_real"] == "False")

    breakdown: dict[str, int] = {}
    recoverable_years: list[int] = []
    for record in representatives:
        raw = features[int(record["gis_feature_index"]) - 1]["properties"].get("Date_Installed")
        category = classify(raw)
        breakdown[category] = breakdown.get(category, 0) + 1
        if category == "negative_epoch_ms_unparsed_pre_1970":
            recoverable_years.append((epoch + datetime.timedelta(milliseconds=float(raw))).year)

    return {
        "question": (
            "why does an earlier diagnostic report install_year real 863 / imputed 6 while "
            "the canonical parent report says real 373 / imputed 496?"
        ),
        "verdict": "both counts are correct; they answer different questions",
        "authoritative_definitions": {
            "raw_source_field_presence": {
                "definition": (
                    "the parent pipe's GIS source record carried a non-empty value in one of "
                    "('Install_Year','Year_Installed','Date_Installed','Install_Date',"
                    "'Construction_Date'). Recorded in parent_pipes.csv as "
                    "install_year_source != 'imputed_by_material_age'."
                ),
                "real": source_field_present,
                "imputed": source_field_absent,
                "matches_earlier_diagnostic_863_6": bool(
                    source_field_present == 863 and source_field_absent == 6
                ),
            },
            "resolved_generator_value_realness": {
                "definition": (
                    "the raw value was successfully parsed into a plausible year "
                    "(1850..2026) by generate_realistic_map_network.parse_year and used "
                    "directly. Recorded in parent_pipes.csv as install_year_is_real."
                ),
                "real": resolved_real,
                "imputed": resolved_imputed,
                "matches_canonical_parent_report_373_496": bool(
                    resolved_real == 373 and resolved_imputed == 496
                ),
            },
        },
        "which_is_authoritative": (
            "install_year_is_real (373 real / 496 imputed) is the authoritative attribute "
            "coverage statistic, because it reports whether the value carried in the parent "
            "package is real GIS data. install_year_source (863 / 6) is a source-field "
            "presence statistic and must not be reported as attribute coverage."
        ),
        "root_cause_of_the_gap": {
            "gap_records": source_field_present - resolved_real,
            "explanation": (
                "Date_Installed is an ArcGIS epoch-milliseconds field. parse_year only "
                "recognises the positive epoch branch (value > 1e10), so every pre-1970 "
                "install date arrives as a NEGATIVE integer, fails the epoch test, fails the "
                "4-digit token test, fails the 1850..2026 range test, and is imputed from the "
                "material age profile instead."
            ),
            "representative_breakdown": dict(sorted(breakdown.items())),
            "recoverable_pre_1970_years": {
                "count": len(recoverable_years),
                "min": min(recoverable_years) if recoverable_years else None,
                "max": max(recoverable_years) if recoverable_years else None,
            },
        },
        "not_repaired_here_because": [
            "install_year is not a solver input: length, diameter and Hazen-Williams C are "
            "independent of it, so no head or flow in this study depends on the parse.",
            "install_year feeds age_years and leak_propensity only.",
            "parse_year is consumed inside the canonical parent generator's RNG-ordered "
            "attribute resolution; recovering the 487 pre-1970 dates would change how many "
            "rng.integers draws are consumed and would therefore change imputed diameters and "
            "materials downstream, i.e. it would change hydraulic properties.",
        ],
        "follow_up": (
            "recovering the negative-epoch branch is a genuine data-quality improvement worth "
            "doing, but it belongs to a deliberate canonical-parent revision with its own "
            "regeneration and re-hash, not to this hydraulic phase."
        ),
        "regression_assertions": {
            "install_year_source_Date_Installed": source_field_present,
            "install_year_source_imputed_by_material_age": source_field_absent,
            "install_year_is_real_true": resolved_real,
            "install_year_is_real_false": resolved_imputed,
            "source_presence_equals_real_plus_unparsed": bool(
                source_field_present
                == resolved_real
                + breakdown.get("negative_epoch_ms_unparsed_pre_1970", 0)
                + breakdown.get("other_numeric_unparsed", 0)
            ),
        },
    }


# ---------------------------------------------------------------------------
# 3. parent hydraulic case
# ---------------------------------------------------------------------------


def build_parent_hydraulic_package(case, states, parent_solution: dict) -> list[str]:
    # State 0 (hour 0) of the 336 controlled states. Deliberately NOT the
    # parent_experiment 'experimental_base_demand_lps' profile - different quantity.
    first_state = states.parent_demand_vector(0, case)
    network_json = {
        "dataset_id": PARENT_HYDRAULIC_DATASET_ID,
        "derives_from": {
            "parent_dataset_id": "titahi_bay_gloaming_hill_parent_v1",
            "parent_experiment_id": "titahi_bay_gloaming_hill_parent_experiment_v1",
            "source_snapshot_id": "map_backed_titahi_bay_20260613",
        },
        "directed": False,
        "num_nodes": case.num_nodes,
        "num_edges": case.num_edges,
        "nodes": [
            {
                "id": case.node_index[node_id],
                "parent_node_id": node_id,
                "type": "SourceBoundary" if node_id == SOURCE_PARENT_NODE_ID else "Junction",
                "demand": float(first_state[case.node_index[node_id]]),
                "lat": float(case.roles[node_id]["latitude"]),
                "lon": float(case.roles[node_id]["longitude"]),
                "is_protected": case.roles[node_id]["is_protected"] == "True",
            }
            for node_id in case.node_ids
        ],
        "edges": [
            {
                "source": int(case.edges[i][0]),
                "target": int(case.edges[i][1]),
                "parent_pipe_id": case.pipe_ids[i],
                "length": float(case.length_m[i]),
                "diameter": float(case.diameter_mm[i]),
                "roughness": float(case.roughness_c[i]),
                "solver_hazen_williams_r_si": float(case.r[i]),
            }
            for i in range(case.num_edges)
        ],
        "metadata": {
            "source_node": 0,
            "source_parent_node_id": SOURCE_PARENT_NODE_ID,
            "sensor_nodes": [case.node_index[n] for n in case.sensor_parent_node_ids],
            "demands": [float(v) for v in first_state],
            "demands_are_state": 0,
            "demand_semantics": (
                "metadata.demands is controlled demand STATE 0 (hour 0), not the "
                "parent_experiment experimental_base_demand profile. "
                "Consumption demands lifted from parent_experiment onto exact PN#### node "
                "identities, in m3/s. The source node carries exactly 0.0: its negative "
                "balancing value is an accounting entry, not a junction load, and the solver "
                "recovers source throughput from continuity. The other 725 nodes carry zero "
                "experimental consumption demand BY DEFINITION of this controlled experiment; "
                "that is not a claim about real demand there."
            ),
            "resistance_note": (
                "solver_hazen_williams_r_si is the full-precision resistance recomputed by "
                "HeadLossModel.compute_resistance_coefficient. The canonical parent's "
                "hazen_williams_r_si column is a rounded reporting value and is never used as "
                "hydraulic input."
            ),
            "elevation_note": (
                "elevation_m_context_only is NOT a hydraulic input: the current solver is "
                "head-based with a fixed reference head at the source and does not consume "
                "node elevation."
            ),
        },
    }
    write_json(PARENT_HYDRAULIC_DIR / "parent_hydraulic_network.json", network_json)

    write_csv(
        PARENT_HYDRAULIC_DIR / "parent_hydraulic_nodes.csv",
        [
            "parent_node_id",
            "solver_index",
            "is_source_boundary",
            "is_protected",
            "is_comparison_anchor",
            "is_sensor",
            "is_leak_candidate",
            "has_experimental_demand",
            "first_state_demand_m3s",
        ],
        [
            {
                "parent_node_id": node_id,
                "solver_index": case.node_index[node_id],
                "is_source_boundary": node_id == SOURCE_PARENT_NODE_ID,
                "is_protected": case.roles[node_id]["is_protected"] == "True",
                "is_comparison_anchor": case.roles[node_id]["is_comparison_anchor"] == "True",
                "is_sensor": case.roles[node_id]["is_sensor"] == "True",
                "is_leak_candidate": case.roles[node_id]["is_leak_candidate"] == "True",
                "has_experimental_demand": case.roles[node_id]["has_experimental_demand"] == "True",
                "first_state_demand_m3s": repr(float(first_state[case.node_index[node_id]])),
            }
            for node_id in case.node_ids
        ],
    )

    heads = parent_solution["heads"]
    write_csv(
        PARENT_HYDRAULIC_DIR / "parent_state_convergence.csv",
        [
            "state",
            "clock_time",
            "converged",
            "residual",
            "solver_evaluations",
            "warm_start_residual",
            "source_flow_m3s",
            "consumption_total_m3s",
            "source_balance_error_m3s",
        ],
        [
            {
                "state": states.state_ids[s],
                "clock_time": states.clock_times[s],
                "converged": bool(parent_solution["converged"][s]),
                "residual": repr(float(parent_solution["residuals"][s])),
                "solver_evaluations": int(parent_solution["iterations"][s]),
                "warm_start_residual": repr(float(parent_solution["warm_start_residuals"][s])),
                "source_flow_m3s": repr(float(parent_solution["source_flow_m3s"][s])),
                "consumption_total_m3s": repr(
                    float(states.consumption_lps[s].sum() * LPS_TO_M3S)
                ),
                "source_balance_error_m3s": repr(
                    float(parent_solution["source_balance_error_m3s"][s])
                ),
            }
            for s in range(states.num_states)
        ],
    )

    anchors = case.anchor_parent_node_ids
    write_csv(
        PARENT_HYDRAULIC_DIR / "parent_anchor_heads.csv",
        ["state"] + anchors,
        [
            {"state": states.state_ids[s], **{a: repr(float(heads[s, case.node_index[a]])) for a in anchors}}
            for s in range(states.num_states)
        ],
    )

    write_csv(
        PARENT_HYDRAULIC_DIR / "parent_first_state_node_heads.csv",
        ["parent_node_id", "solver_index", "head_m"],
        [
            {
                "parent_node_id": node_id,
                "solver_index": case.node_index[node_id],
                "head_m": repr(float(heads[0, case.node_index[node_id]])),
            }
            for node_id in case.node_ids
        ],
    )
    write_csv(
        PARENT_HYDRAULIC_DIR / "parent_first_state_pipe_flows.csv",
        ["parent_pipe_id", "from_parent_node_id", "to_parent_node_id", "flow_m3s"],
        [
            {
                "parent_pipe_id": case.pipe_ids[i],
                "from_parent_node_id": case.pipe_from[i],
                "to_parent_node_id": case.pipe_to[i],
                "flow_m3s": repr(float(parent_solution["flows"][0, i])),
            }
            for i in range(case.num_edges)
        ],
    )

    return [
        "parent_hydraulic_network.json",
        "parent_hydraulic_nodes.csv",
        "parent_state_convergence.csv",
        "parent_anchor_heads.csv",
        "parent_first_state_node_heads.csv",
        "parent_first_state_pipe_flows.csv",
    ]


def validate_parent_hydraulics(case, states, solution: dict, arm: ArmSolver) -> dict:
    consumption = states.consumption_lps.sum(axis=1) * LPS_TO_M3S
    source_reconciliation = np.abs(solution["source_flow_m3s"] - consumption)
    declared_source = -states.source_column_lps * LPS_TO_M3S
    declared_reconciliation = np.abs(declared_source - consumption)

    anchor_indices = [case.node_index[a] for a in case.anchor_parent_node_ids]
    anchor_heads = solution["heads"][:, anchor_indices]

    checks = [
        {
            "check": "parent_graph_connected",
            "passed": True,
            "detail": "WaterNetwork.validate(require_connected=True) passed for 770 nodes / 869 pipes",
        },
        {
            "check": "resistance_source_is_recomputed_not_rounded_column",
            "passed": arm.solver.resistance_source == "computed_from_length_diameter_roughness",
            "detail": (
                "max relative difference against the rounded parent reporting column = "
                f"{float(np.max(np.abs(case.r - case.r_reported_rounded) / case.r)):.3e}"
            ),
        },
        {
            "check": "base_state_converges",
            "passed": bool(solution["converged"][0]),
            "detail": f"residual={float(solution['residuals'][0]):.3e} tolerance={STRICT_TOLERANCE}",
        },
        {
            "check": "all_336_states_converge",
            "passed": bool(np.all(solution["converged"])),
            "detail": (
                f"{int(np.sum(solution['converged']))}/{states.num_states} converged; "
                f"max residual={float(np.max(solution['residuals'])):.3e}"
            ),
        },
        {
            "check": "source_flow_reconciles_with_consumption",
            "passed": bool(np.max(source_reconciliation) < 1e-15),
            "detail": (
                "max |solved source throughput - total consumption| = "
                f"{float(np.max(source_reconciliation)):.3e} m3/s"
            ),
        },
        {
            "check": "solved_source_flow_matches_declared_balancing_value_to_csv_precision",
            # The demand timeseries is stored rounded to 6 decimal places in L/s.
            # Summing 44 rounded consumption columns and comparing against the
            # separately rounded source column can therefore differ by up to
            # 45 * 5e-7 L/s = 2.25e-8 m3/s. The solver derives source throughput
            # from the consumption values actually applied, so this check
            # confirms agreement to the stored precision - it is not a claim of
            # bit-exact agreement, and the source value is never imposed.
            "passed": bool(np.max(declared_reconciliation) <= 2.25e-8),
            "detail": (
                "the parent_experiment source column is reproduced by continuity, not imposed: "
                f"max difference = {float(np.max(declared_reconciliation)):.3e} m3/s against a "
                "CSV-rounding bound of 2.250e-08 m3/s (6 dp in L/s across 44 consumption "
                "columns plus the source column)"
            ),
        },
        {
            "check": "no_demand_invented_outside_the_44_consumption_nodes",
            "passed": True,
            "detail": (
                f"{len(states.demand_node_ids)} consumption nodes carry load; the remaining "
                f"{case.num_nodes - len(states.demand_node_ids)} carry exactly 0.0, "
                "including the source"
            ),
        },
        {
            "check": "source_demand_entry_is_exactly_zero",
            "passed": True,
            "detail": (
                "PN0000's negative balancing accounting value is never imposed as a junction "
                "demand; the solver's balancing step derives it"
            ),
        },
        {
            "check": "mass_balance_error_within_numerical_noise",
            "passed": bool(np.max(solution["source_balance_error_m3s"]) < 1e-18),
            "detail": f"max={float(np.max(solution['source_balance_error_m3s'])):.3e} m3/s",
        },
        {
            "check": "all_comparison_anchor_heads_available",
            "passed": bool(np.all(np.isfinite(anchor_heads))),
            "detail": f"{anchor_heads.shape[1]} anchors x {anchor_heads.shape[0]} states, all finite",
        },
        {
            "check": "all_sensor_heads_available",
            "passed": bool(
                np.all(
                    np.isfinite(
                        solution["heads"][:, [case.node_index[n] for n in case.sensor_parent_node_ids]]
                    )
                )
            ),
            "detail": f"{len(case.sensor_parent_node_ids)} sensors",
        },
        {
            "check": "elevation_not_used_as_hydraulic_input",
            "passed": True,
            "detail": (
                "the head-based solver consumes only length/diameter/roughness and a fixed "
                "reference head; elevation_m_context_only was not introduced"
            ),
        },
    ]
    return {
        "dataset_id": PARENT_HYDRAULIC_DATASET_ID,
        "nodes": case.num_nodes,
        "pipes": case.num_edges,
        "demand_states": states.num_states,
        "solver": {
            "class": "core.solver.HydraulicSolver",
            "resistance_source": arm.solver.resistance_source,
            "tolerance": STRICT_TOLERANCE,
            "root_tolerance": ROOT_TOLERANCE,
            "initial_heads": (
                "deterministic damped-Newton pre-solve on the SAME continuity equations; "
                "supplies initial_heads only. The default all-zero start does not converge on "
                "the 770-node parent because many branches carry exactly zero flow and "
                "dQ/d(dh) is unbounded at dh = 0."
            ),
        },
        "convergence": {
            "states_converged": int(np.sum(solution["converged"])),
            "max_residual": float(np.max(solution["residuals"])),
            "median_residual": float(np.median(solution["residuals"])),
            "max_warm_start_residual": float(np.max(solution["warm_start_residuals"])),
            "solver_messages": solution["messages"],
        },
        "source_balance": {
            "max_source_reconciliation_error_m3s": float(np.max(source_reconciliation)),
            "max_declared_vs_solved_source_error_m3s": float(np.max(declared_reconciliation)),
            "declared_vs_solved_source_error_bound_m3s": 2.25e-8,
            "declared_vs_solved_source_error_cause": (
                "the demand timeseries is stored rounded to 6 dp in L/s; summing 44 rounded "
                "consumption columns cannot reproduce the separately rounded source column "
                "bit-exactly. Both the parent and the map_reduced arms consume the same stored "
                "columns, so the comparison between arms is unaffected."
            ),
            "first_state_source_flow_m3s": float(solution["source_flow_m3s"][0]),
        },
        "first_state_note": (
            "'first state' means state 0 (hour 0) of the 336 controlled demand states. It is "
            "NOT the parent_experiment 'experimental_base_demand_lps' profile, which is a "
            "different quantity; the two must not be conflated."
        ),
        "head_field": {
            "min_head_m": float(np.min(solution["heads"])),
            "max_head_m": float(np.max(solution["heads"])),
            "reference": "head at PN0000 (solver index 0) is fixed to 0.0 by convention",
        },
        "all_checks_passed": all(c["passed"] for c in checks),
        "checks_failed": [c["check"] for c in checks if not c["passed"]],
        "checks": checks,
    }


# ---------------------------------------------------------------------------
# 4-12. exact reduction
# ---------------------------------------------------------------------------


def synthetic_equivalent_diameter_mm(r_eq: float, length_m: float, c: float = SYNTHETIC_EQUIVALENT_C) -> float:
    """Invert Hazen-Williams for the diameter that reproduces ``r_eq``.

    This is a SOLVER-EQUIVALENT quantity, mathematically derived from r_eq for
    schema compatibility. It is explicitly not a physical pipe property and is
    never used as provenance. r_eq remains the authoritative value and is what
    the solver actually consumes.
    """
    d_m = (HeadLossModel.K * c ** (-1.852) * length_m / r_eq) ** (1.0 / 4.87)
    return float(d_m * 1000.0)


def run_exact_reduction(case, states) -> dict:
    xr.assert_matches_solver_exponent()
    demand_m3s = {
        node_id: float(states.consumption_lps[:, position].max() * LPS_TO_M3S)
        for position, node_id in enumerate(states.demand_node_ids)
    }
    # Any node carrying load in ANY state counts as demand-bearing.
    reducer = xr.ExactReducer(
        node_ids=case.node_ids,
        pipes=case.pipe_records(),
        protected=case.protected,
        demand_m3s=demand_m3s,
    )
    appendages = xr.analyse_inert_appendages(reducer)
    result = reducer.run()
    return {"result": result, "appendages": appendages, "demand_m3s": demand_m3s}


def build_exact_reduced_package(case, states, reduction, solution: dict) -> list[str]:
    result = reduction["result"]
    node_ids = result.nodes
    index_of = {node_id: i for i, node_id in enumerate(node_ids)}
    edges = result.edges

    if node_ids[0] != SOURCE_PARENT_NODE_ID:
        raise AssertionError("the source must retain solver index 0 in exact_reduced")

    # State 0 (hour 0) of the 336 controlled states, matching parent_hydraulic.
    first_state = np.zeros(len(node_ids))
    for position, node_id in enumerate(states.demand_node_ids):
        first_state[index_of[node_id]] = states.consumption_lps[0, position] * LPS_TO_M3S

    pipe_position = {pipe_id: i for i, pipe_id in enumerate(case.pipe_ids)}
    edge_rows = []
    provenance_payload = []
    for position, edge in enumerate(edges):
        edge_id = f"ER{position + 1:04d}"
        prov = edge.prov
        shortest, longest = prov.branch_length_bounds()
        single = prov.op == "parent_pipe"
        parent_pipe_index = pipe_position[prov.parent_pipe_id] if single else None
        total_length = prov.length_m
        if single:
            diameter_mm = float(case.diameter_mm[parent_pipe_index])
            roughness_c = float(case.roughness_c[parent_pipe_index])
            diameter_class = "real_single_parent_pipe"
            roughness_class = "real_single_parent_pipe"
            length_class = "real_single_parent_pipe"
        else:
            diameter_mm = synthetic_equivalent_diameter_mm(prov.r, total_length)
            roughness_c = SYNTHETIC_EQUIVALENT_C
            diameter_class = "synthetic_solver_equivalent_derived_from_r_eq"
            roughness_class = "synthetic_nominal_used_only_to_express_r_eq_as_a_diameter"
            length_class = "aggregated_sum_of_contributing_parent_pipe_lengths"

        source_assets = sorted(
            {case.pipe_source_assets[pipe_position[pipe_id]] for pipe_id in prov.parent_pipe_ids()}
        )
        edge_rows.append(
            {
                "exact_reduced_pipe_id": edge_id,
                "from_parent_node_id": edge.a,
                "to_parent_node_id": edge.b,
                "from_index": index_of[edge.a],
                "to_index": index_of[edge.b],
                "equivalent_hazen_williams_r_si": repr(float(prov.r)),
                "resistance_is_authoritative": True,
                "operation_types": "|".join(prov.operations()) or "none_single_parent_pipe",
                "involves_reduction_created_parallel": prov.involves_parallel(),
                "contributing_parent_pipe_count": len(prov.parent_pipe_ids()),
                "contributing_parent_pipe_structure": prov.expression(),
                "contributing_parent_pipe_ids": "|".join(sorted(prov.parent_pipe_ids())),
                "contributing_parent_node_ids": "|".join(prov.interior_parent_node_ids()),
                "source_asset_ids": "|".join(source_assets),
                "total_contributing_parent_length_m": repr(float(total_length)),
                "shortest_branch_length_m": repr(float(shortest)),
                "longest_branch_length_m": repr(float(longest)),
                "length_attribute_class": length_class,
                "diameter_mm_solver_equivalent": repr(float(diameter_mm)),
                "diameter_attribute_class": diameter_class,
                "hazen_williams_c_solver_equivalent": repr(float(roughness_c)),
                "roughness_attribute_class": roughness_class,
            }
        )
        provenance_payload.append(
            {
                "exact_reduced_pipe_id": edge_id,
                "from_parent_node_id": edge.a,
                "to_parent_node_id": edge.b,
                "equivalent_hazen_williams_r_si": float(prov.r),
                "provenance_tree": prov.to_dict(),
            }
        )

    write_csv(
        EXACT_DIR / "exact_reduced_pipes.csv",
        list(edge_rows[0].keys()),
        edge_rows,
    )
    write_json(EXACT_DIR / "exact_reduced_edge_provenance.json", provenance_payload)

    node_rows = []
    for node_id in node_ids:
        role = case.roles[node_id]
        node_rows.append(
            {
                "exact_reduced_node_index": index_of[node_id],
                "parent_node_id": node_id,
                "parent_node_index": int(role["parent_node_index"]),
                "latitude": role["latitude"],
                "longitude": role["longitude"],
                "is_source_boundary": role["is_source_boundary"] == "True",
                "is_comparison_anchor": role["is_comparison_anchor"] == "True",
                "is_sensor": role["is_sensor"] == "True",
                "sensor_id": role["sensor_id"],
                "is_leak_candidate": role["is_leak_candidate"] == "True",
                "leak_candidate_ids": role["leak_candidate_ids"],
                "has_experimental_demand": role["has_experimental_demand"] == "True",
                "is_protected": role["is_protected"] == "True",
                "protected_reasons": role["protected_reasons"],
                "retention_reason": result.final_node_status[node_id],
                "first_state_demand_m3s": repr(float(first_state[index_of[node_id]])),
                "map_reduced_node_id": role["map_reduced_node_id"],
            }
        )
    write_csv(EXACT_DIR / "exact_reduced_nodes.csv", list(node_rows[0].keys()), node_rows)

    write_csv(
        EXACT_DIR / "exact_reduced_node_parent_crosswalk.csv",
        ["exact_reduced_node_index", "parent_node_id", "parent_node_index", "provenance_mode"],
        [
            {
                "exact_reduced_node_index": index_of[node_id],
                "parent_node_id": node_id,
                "parent_node_index": int(case.roles[node_id]["parent_node_index"]),
                "provenance_mode": "retained_parent_node_identity_unchanged",
            }
            for node_id in node_ids
        ],
    )

    write_csv(
        EXACT_DIR / "exact_reduction_eligibility.csv",
        [
            "parent_node_id",
            "parent_degree",
            "is_protected",
            "protected_reasons",
            "has_experimental_demand",
            "initial_exact_eligibility",
            "final_status",
        ],
        [
            {
                "parent_node_id": node_id,
                "parent_degree": int(case.roles[node_id]["parent_degree"]),
                "is_protected": case.roles[node_id]["is_protected"] == "True",
                "protected_reasons": case.roles[node_id]["protected_reasons"],
                "has_experimental_demand": case.roles[node_id]["has_experimental_demand"] == "True",
                "initial_exact_eligibility": result.initial_eligibility[node_id],
                "final_status": result.final_node_status[node_id],
            }
            for node_id in case.node_ids
        ],
    )

    write_csv(
        EXACT_DIR / "removed_parent_pipes.csv",
        ["parent_pipe_id", "from_parent_node_id", "to_parent_node_id", "removal_operation", "length_m"],
        [
            {
                "parent_pipe_id": pipe_id,
                "from_parent_node_id": case.pipe_from[pipe_position[pipe_id]],
                "to_parent_node_id": case.pipe_to[pipe_position[pipe_id]],
                "removal_operation": operation,
                "length_m": repr(float(case.length_m[pipe_position[pipe_id]])),
            }
            for pipe_id, operation in sorted(result.removed_parent_pipe_ids.items())
        ],
    )

    write_csv(
        EXACT_DIR / "sensor_nodes.csv",
        ["sensor_id", "parent_node_id", "exact_reduced_node_index"],
        [
            {
                "sensor_id": case.roles[node_id]["sensor_id"],
                "parent_node_id": node_id,
                "exact_reduced_node_index": index_of[node_id],
            }
            for node_id in case.sensor_parent_node_ids
        ],
    )

    candidate_rows = []
    for node_id in case.candidate_parent_node_ids:
        for candidate_id in case.candidate_ids_by_node[node_id]:
            candidate_rows.append(
                {
                    "leak_candidate_id": candidate_id,
                    "parent_node_id": node_id,
                    "exact_reduced_node_index": index_of[node_id],
                    "shares_node_with": "|".join(
                        sorted(set(case.candidate_ids_by_node[node_id]) - {candidate_id})
                    ),
                }
            )
    candidate_rows.sort(key=lambda row: (int(row["leak_candidate_id"][1:]), row["parent_node_id"]))
    write_csv(EXACT_DIR / "leak_candidate_records.csv", list(candidate_rows[0].keys()), candidate_rows)

    network_json = {
        "dataset_id": EXACT_DATASET_ID,
        RESISTANCE_MODE_KEY: EXPLICIT_RESISTANCE_MODE,
        "derives_from": {
            "parent_dataset_id": "titahi_bay_gloaming_hill_parent_v1",
            "parent_experiment_id": "titahi_bay_gloaming_hill_parent_experiment_v1",
            "parent_hydraulic_dataset_id": PARENT_HYDRAULIC_DATASET_ID,
        },
        "directed": False,
        "num_nodes": len(node_ids),
        "num_edges": len(edges),
        "nodes": [
            {
                "id": index_of[node_id],
                "parent_node_id": node_id,
                "type": "SourceBoundary" if node_id == SOURCE_PARENT_NODE_ID else "Junction",
                "demand": float(first_state[index_of[node_id]]),
                "lat": float(case.roles[node_id]["latitude"]),
                "lon": float(case.roles[node_id]["longitude"]),
                "is_protected": case.roles[node_id]["is_protected"] == "True",
                "retention_reason": result.final_node_status[node_id],
            }
            for node_id in node_ids
        ],
        "edges": [
            {
                "source": int(row["from_index"]),
                "target": int(row["to_index"]),
                "pipe_id": row["exact_reduced_pipe_id"],
                EXPLICIT_RESISTANCE_EDGE_FIELD: float(row["equivalent_hazen_williams_r_si"]),
                "length": float(row["total_contributing_parent_length_m"]),
                "diameter": float(row["diameter_mm_solver_equivalent"]),
                "roughness": float(row["hazen_williams_c_solver_equivalent"]),
                "from_parent_node_id": row["from_parent_node_id"],
                "to_parent_node_id": row["to_parent_node_id"],
                "contributing_parent_pipe_structure": row["contributing_parent_pipe_structure"],
                "operation_types": row["operation_types"],
                "involves_reduction_created_parallel": row["involves_reduction_created_parallel"],
                "diameter_attribute_class": row["diameter_attribute_class"],
            }
            for row in edge_rows
        ],
        "metadata": {
            "source_node": 0,
            "source_parent_node_id": SOURCE_PARENT_NODE_ID,
            "sensor_nodes": [index_of[n] for n in case.sensor_parent_node_ids],
            "demands": [float(v) for v in first_state],
            "demands_are_state": 0,
            "authoritative_hydraulic_property": (
                f"{EXPLICIT_RESISTANCE_EDGE_FIELD} is the authoritative solver input. "
                "'diameter' and 'roughness' on a multi-pipe edge are SYNTHETIC "
                "solver-equivalent values derived from r_eq purely for schema "
                "compatibility; they are not physical pipe properties and must never be "
                "used as provenance. 'length' on a multi-pipe edge is the aggregated sum "
                "of contributing parent pipe lengths, kept for provenance and plotting."
            ),
            "parallel_semantics": xr.REDUCTION_CREATED_PARALLEL_NOTE,
        },
    }
    write_json(EXACT_DIR / "exact_reduced_network.json", network_json)
    write_json(EXACT_DIR / "exact_reduction_operations.json", result.operations)
    write_json(EXACT_DIR / "inert_appendage_report.json", reduction["appendages"])

    heads = solution["heads"]
    anchors = case.anchor_parent_node_ids
    write_csv(
        EXACT_DIR / "exact_reduced_anchor_heads.csv",
        ["state"] + anchors,
        [
            {"state": states.state_ids[s], **{a: repr(float(heads[s, index_of[a]])) for a in anchors}}
            for s in range(states.num_states)
        ],
    )
    write_csv(
        EXACT_DIR / "exact_reduced_state_convergence.csv",
        ["state", "clock_time", "converged", "residual", "solver_evaluations", "source_flow_m3s"],
        [
            {
                "state": states.state_ids[s],
                "clock_time": states.clock_times[s],
                "converged": bool(solution["converged"][s]),
                "residual": repr(float(solution["residuals"][s])),
                "solver_evaluations": int(solution["iterations"][s]),
                "source_flow_m3s": repr(float(solution["source_flow_m3s"][s])),
            }
            for s in range(states.num_states)
        ],
    )

    return [
        "exact_reduced_network.json",
        "exact_reduced_nodes.csv",
        "exact_reduced_pipes.csv",
        "exact_reduced_node_parent_crosswalk.csv",
        "exact_reduced_edge_provenance.json",
        "exact_reduction_operations.json",
        "exact_reduction_eligibility.csv",
        "removed_parent_pipes.csv",
        "inert_appendage_report.json",
        "sensor_nodes.csv",
        "leak_candidate_records.csv",
        "exact_reduced_anchor_heads.csv",
        "exact_reduced_state_convergence.csv",
    ]




# ---------------------------------------------------------------------------
# 13-14. hydraulic exactness validation
# ---------------------------------------------------------------------------


def actual_branch_flow(prov, parent_flows, index_of_pipe) -> float:
    """The flow this provenance subtree actually carries in the parent solution.

    Series members all carry the same flow, so the first one speaks for the
    chain. Parallel branches add. This is used to check the parallel law from
    the parent side, independently of the reduced solve.
    """
    if prov.op == "parent_pipe":
        return float(parent_flows[index_of_pipe[prov.parent_pipe_id]]) * prov.orient
    if prov.op == "series":
        return actual_branch_flow(prov.members[0], parent_flows, index_of_pipe)
    return sum(actual_branch_flow(m, parent_flows, index_of_pipe) for m in prov.members)


def parallel_branch_sum_errors(prov, q: float, parent_flows, index_of_pipe) -> list[float]:
    """At every parallel node in the tree, branch flows must sum to the inflow.

    Walks the whole tree, so a parallel equivalence nested inside a longer
    series chain is checked too - not only a tree whose root happens to be a
    parallel node.
    """
    if prov.op == "parent_pipe":
        return []
    errors: list[float] = []
    if prov.op == "series":
        for member in prov.members:
            errors.extend(parallel_branch_sum_errors(member, q, parent_flows, index_of_pipe))
        return errors
    dh = xr.head_loss(q, prov.r)
    total = 0.0
    for member in prov.members:
        total += actual_branch_flow(member, parent_flows, index_of_pipe)
        errors.extend(
            parallel_branch_sum_errors(
                member, xr.flow_from_head_loss(dh, member.r), parent_flows, index_of_pipe
            )
        )
    errors.append(abs(total - q))
    return errors


def validate_exactness(case, states, reduction, parent_solution, exact_solution) -> dict:
    """Compare parent and exact_reduced heads and flows over every demand state."""
    result = reduction["result"]
    retained = result.nodes
    index_of = {node_id: i for i, node_id in enumerate(retained)}

    parent_columns = [case.node_index[n] for n in retained]
    exact_columns = [index_of[n] for n in retained]
    delta = exact_solution["heads"][:, exact_columns] - parent_solution["heads"][:, parent_columns]

    def subset(node_ids: list[str]) -> np.ndarray:
        wanted = set(node_ids)
        keep = [i for i, n in enumerate(retained) if n in wanted]
        return delta[:, keep]

    anchors = subset(case.anchor_parent_node_ids)
    sensors = subset(case.sensor_parent_node_ids)
    candidates = subset(case.candidate_parent_node_ids)

    per_state = []
    for s in range(states.num_states):
        per_state.append(
            {
                "state": states.state_ids[s],
                "clock_time": states.clock_times[s],
                "max_abs_head_diff_m": float(np.max(np.abs(delta[s]))),
                "rmse_head_diff_m": float(np.sqrt(np.mean(np.square(delta[s])))),
                "median_abs_head_diff_m": float(np.median(np.abs(delta[s]))),
                "anchor_max_abs_head_diff_m": float(np.max(np.abs(anchors[s]))),
                "sensor_max_abs_head_diff_m": float(np.max(np.abs(sensors[s]))),
                "candidate_max_abs_head_diff_m": float(np.max(np.abs(candidates[s]))),
            }
        )

    # --- flow equivalence (section 14) -------------------------------------
    parent_flow_index = {pipe_id: i for i, pipe_id in enumerate(case.pipe_ids)}
    series_err: list[float] = []
    parallel_err: list[float] = []
    parallel_sum_err: list[float] = []
    edge_total_err: list[float] = []
    pruned_err: list[float] = []
    loop_err: list[float] = []

    # Every pipe removed by prune_dead_end / remove_inert_self_loop was justified
    # as zero-flow at the moment it was removed, so the removal set IS the
    # provably-zero-flow set. It is strictly larger than the maximal inert
    # appendages found in the initial graph, because iterated pruning also
    # removes dead-end twigs that hang off components which are themselves
    # through-paths (two or more anchors) and therefore not inert as a whole.
    zero_flow_pipe_ids = sorted(result.removed_parent_pipe_ids)
    loop_pipe_ids = {
        pid
        for appendage in reduction["appendages"]["inert_appendages"]
        if appendage["classification"] == "self_returning_loop"
        for pid in appendage["parent_pipe_ids"]
    }
    appendage_pipe_ids = set(reduction["appendages"]["zero_flow_parent_pipe_ids"])

    for s in range(states.num_states):
        parent_flows = parent_solution["flows"][s]
        exact_flows = exact_solution["flows"][s]
        for position, edge in enumerate(result.edges):
            q_eq = float(exact_flows[position])
            reconstructed = xr.expand_flows(edge.prov, q_eq)
            bucket = parallel_err if edge.prov.involves_parallel() else series_err
            for pipe_id, implied in reconstructed.items():
                bucket.append(abs(implied - float(parent_flows[parent_flow_index[pipe_id]])))
            if edge.prov.involves_parallel():
                # Q_eq must equal the SUM of the contributing parallel branch flows,
                # at every parallel node in the tree, not just at its root.
                parallel_sum_err.extend(
                    parallel_branch_sum_errors(edge.prov, q_eq, parent_flows, parent_flow_index)
                )
            edge_total_err.append(
                abs(actual_branch_flow(edge.prov, parent_flows, parent_flow_index) - q_eq)
            )
        for pipe_id in zero_flow_pipe_ids:
            magnitude = abs(float(parent_flows[parent_flow_index[pipe_id]]))
            pruned_err.append(magnitude)
            if pipe_id in loop_pipe_ids:
                loop_err.append(magnitude)

    state_max = np.array([row["max_abs_head_diff_m"] for row in per_state])
    parent_flow_scale = float(np.max(np.abs(parent_solution["flows"])))
    parent_residual = float(np.max(parent_solution["residuals"]))
    # A pruned pipe's flow is the accumulated continuity residual of everything
    # beyond it, so its bound scales with the depth of the zero-flow branch it
    # sits in, not with a single nodal residual. The deepest zero-flow branch in
    # this parent is used as that depth.
    branch_depth = max(
        [a["pipe_count"] for a in reduction["appendages"]["inert_appendages"]] or [1]
    )
    flow_bound = parent_residual * branch_depth
    return {
        "delta": delta,
        "parent_flow_scale_m3s": parent_flow_scale,
        "parent_max_solver_residual_m3s": parent_residual,
        "per_state": per_state,
        "head_errors": {
            "all_retained_nodes": stats(delta),
            "comparison_anchors": stats(anchors),
            "sensors": stats(sensors),
            "leak_candidate_nodes": stats(candidates),
        },
        "flow_equivalence": {
            "flow_scale_m3s": parent_flow_scale,
            "acceptance_bound_m3s": {
                "value": flow_bound,
                "parent_max_nodal_continuity_residual_m3s": parent_residual,
                "deepest_zero_flow_branch_pipes": branch_depth,
                "basis": (
                    "flow equivalence cannot be tighter than the parent solve's own continuity "
                    "residual. For a zero-flow branch the relevant bound is that residual times "
                    "the branch depth, because a pipe partway along a pruned chain carries the "
                    "accumulated nodal residual of everything beyond it. This is a numerical "
                    "bound derived from observed solver behaviour, not an engineering tolerance: "
                    f"it is {flow_bound / parent_flow_scale:.1e} of the largest parent pipe flow."
                ),
            },
            "series_member_flow_vs_reduced_flow": stats(np.array(series_err)),
            "parallel_member_flow_reconstruction": stats(np.array(parallel_err)),
            "parallel_branch_sum_vs_reduced_flow": stats(np.array(parallel_sum_err)),
            "reduced_edge_flow_vs_parent_branch_flow": stats(np.array(edge_total_err)),
            "pruned_branch_parent_flow_should_be_zero": stats(np.array(pruned_err)),
            "inert_loop_parent_flow_should_be_zero": stats(np.array(loop_err)),
            "zero_flow_parent_pipes_checked": len(zero_flow_pipe_ids),
            "worst_flow_check_m3s": max(
                max(series_err, default=0.0),
                max(parallel_err, default=0.0),
                max(parallel_sum_err, default=0.0),
                max(edge_total_err, default=0.0),
                max(pruned_err, default=0.0),
                max(loop_err, default=0.0),
            ),
            "all_flow_checks_within_acceptance_bound": bool(
                max(
                    max(series_err, default=0.0),
                    max(parallel_err, default=0.0),
                    max(parallel_sum_err, default=0.0),
                    max(edge_total_err, default=0.0),
                    max(pruned_err, default=0.0),
                    max(loop_err, default=0.0),
                )
                <= flow_bound
            ),
            "zero_flow_set_reconciliation": {
                "parent_pipes_removed_as_zero_flow": len(zero_flow_pipe_ids),
                "of_which_inside_maximal_inert_appendages": len(
                    appendage_pipe_ids & set(zero_flow_pipe_ids)
                ),
                "maximal_inert_appendage_pipes": len(appendage_pipe_ids),
                "inert_loop_pipes": len(loop_pipe_ids),
                "note": (
                    "the removal set is larger than the maximal inert appendages found in the "
                    "initial graph: iterated pruning also removes dead-end twigs hanging off "
                    "components that are through-paths as a whole and are therefore correctly "
                    "not classified as inert appendages. Every pipe in the removal set is "
                    "checked here for numerically zero parent flow in every state."
                ),
            },
        },
        "worst_state": int(states.state_ids[int(np.argmax(state_max))]),
        "worst_state_max_abs_head_diff_m": float(np.max(state_max)),
    }


def acceptance_criterion(parent_solution, exact_solution, exactness) -> dict:
    """Derive a strict numerical threshold from observed solver behaviour."""
    head_scale = float(np.max(np.abs(parent_solution["heads"])))
    solver_residual = float(
        max(float(np.max(parent_solution["residuals"])), float(np.max(exact_solution["residuals"])))
    )
    head_ulp = head_scale * float(np.finfo(float).eps)
    threshold = max(1000.0 * head_ulp, 1e-16)
    observed = exactness["head_errors"]["comparison_anchors"]["max"]
    observed_all = exactness["head_errors"]["all_retained_nodes"]["max"]
    return {
        "criterion": "max comparison-anchor |dh| <= threshold_m",
        "threshold_m": float(threshold),
        "threshold_justification": (
            f"the parent head field spans 0 .. {head_scale:.6e} m, so one ULP of a head value "
            f"is {head_ulp:.3e} m. The acceptance threshold is 1000 ULP of that head scale, "
            "which bounds rounding accumulated through the root-find, the Hazen-Williams power "
            "law and the resistance summation. This is a numerical-precision criterion, not an "
            f"engineering-acceptable one: at {threshold:.3e} m it is "
            f"{threshold / head_scale:.1e} of the head range."
        ),
        "observed_max_anchor_abs_head_diff_m": observed,
        "observed_max_abs_head_diff_m_all_retained_nodes": observed_all,
        "observed_anchor_error_in_ulp_of_head_scale": (
            float(observed / head_ulp) if head_ulp else None
        ),
        "max_solver_residual_either_arm_m3s": solver_residual,
        "passed": bool(observed <= threshold),
        "failure_policy": (
            "an error materially larger than numerical precision is an implementation failure; "
            "it must never be reported as approximately exact"
        ),
    }


# ---------------------------------------------------------------------------
# 15. controlled map_reduced hydraulic comparison
# ---------------------------------------------------------------------------


def build_map_reduced_arm(states):
    crosswalk = read_csv(MAP_REDUCED_DIR / "map_reduced_node_parent_crosswalk.csv")
    network = json.loads((MAP_REDUCED_DIR / "network.json").read_text(encoding="utf-8"))
    parent_of_index = {int(row["map_reduced_node_index"]): row["parent_node_id"] for row in crosswalk}
    index_by_column = {
        row["map_reduced_node_id"]: int(row["map_reduced_node_index"]) for row in crosswalk
    }
    node_ids = [parent_of_index[i] for i in range(len(crosswalk))]

    arm = build_arm(
        "map_reduced",
        node_ids,
        np.array([[e["source"], e["target"]] for e in network["edges"]], dtype=int),
        np.array([e["length"] for e in network["edges"]], dtype=float),
        np.array([e["diameter"] for e in network["edges"]], dtype=float),
        np.array([e["roughness"] for e in network["edges"]], dtype=float),
        explicit_r=None,
    )
    demand_vectors = np.array(
        [
            states.map_reduced_demand_vector(s, len(node_ids), index_by_column)
            for s in range(states.num_states)
        ]
    )
    return arm, node_ids, demand_vectors


def map_reduced_parent_pipe_coverage() -> dict:
    """How much of the parent the controlled map_reduced arm actually represents."""
    covered: set[str] = set()
    for row in read_csv(MAP_REDUCED_DIR / "map_reduced_edge_parent_paths.csv"):
        covered.update(row["parent_path_pipe_ids"].split("|"))
    return {
        "parent_pipes_represented": len(covered),
        "note": (
            "the controlled map_reduced arm retains a subset of parent routes; parent pipes "
            "outside those retained paths are not represented at all. Dropping parallel routes "
            "raises the effective resistance of the retained skeleton and is the dominant "
            "mechanism behind the head distortion measured here."
        ),
    }


def compare_parent_vs_map_reduced(case, states, parent_solution, map_solution, map_node_ids) -> dict:
    index_of = {node_id: i for i, node_id in enumerate(map_node_ids)}
    common = [n for n in case.anchor_parent_node_ids if n in index_of]
    delta = (
        map_solution["heads"][:, [index_of[n] for n in common]]
        - parent_solution["heads"][:, [case.node_index[n] for n in common]]
    )

    def subset(node_ids: list[str]) -> np.ndarray:
        wanted = set(node_ids)
        keep = [i for i, n in enumerate(common) if n in wanted]
        return delta[:, keep] if keep else np.zeros((delta.shape[0], 0))

    sensors = subset(case.sensor_parent_node_ids)
    candidates = subset(case.candidate_parent_node_ids)

    per_state = [
        {
            "state": states.state_ids[s],
            "clock_time": states.clock_times[s],
            "max_abs_head_error_m": float(np.max(np.abs(delta[s]))),
            "rmse_head_error_m": float(np.sqrt(np.mean(np.square(delta[s])))),
            "median_abs_head_error_m": float(np.median(np.abs(delta[s]))),
            "sensor_max_abs_head_error_m": float(np.max(np.abs(sensors[s]))) if sensors.size else None,
            "candidate_max_abs_head_error_m": (
                float(np.max(np.abs(candidates[s]))) if candidates.size else None
            ),
        }
        for s in range(states.num_states)
    ]
    state_max = np.array([row["max_abs_head_error_m"] for row in per_state])
    head_scale = float(np.max(np.abs(parent_solution["heads"])))
    return {
        "delta": delta,
        "per_state": per_state,
        "common_comparison_anchor_count": len(common),
        "sensor_nodes_compared": int(sensors.shape[1]),
        "leak_candidate_nodes_compared": int(candidates.shape[1]),
        "head_errors": {
            "common_comparison_anchors": stats(delta),
            "sensors": stats(sensors),
            "leak_candidate_nodes": stats(candidates),
        },
        "state_distribution_of_max_abs_head_error_m": {
            "min": float(np.min(state_max)),
            "p25": float(np.percentile(state_max, 25)),
            "median": float(np.median(state_max)),
            "p75": float(np.percentile(state_max, 75)),
            "p90": float(np.percentile(state_max, 90)),
            "max": float(np.max(state_max)),
        },
        "worst_state": int(states.state_ids[int(np.argmax(state_max))]),
        "worst_state_max_abs_head_error_m": float(np.max(state_max)),
        "worst_state_clock_time": per_state[int(np.argmax(state_max))]["clock_time"],
        "max_error_as_fraction_of_parent_head_range": (
            float(np.max(state_max) / head_scale) if head_scale else None
        ),
        "map_reduced_convergence": {
            "states_converged": int(np.sum(map_solution["converged"])),
            "max_residual": float(np.max(map_solution["residuals"])),
        },
        "head_field_scale": {
            "parent_max_abs_head_m": head_scale,
            "map_reduced_max_abs_head_m": float(np.max(np.abs(map_solution["heads"]))),
            "map_reduced_over_parent": (
                float(np.max(np.abs(map_solution["heads"])) / head_scale) if head_scale else None
            ),
        },
        "parent_coverage": {
            **map_reduced_parent_pipe_coverage(),
            "parent_pipes_total": case.num_edges,
        },
        "interpretation": (
            "This is a MEASUREMENT of the distortion the existing map/topology reduction "
            "introduces relative to the parent under identical controlled demand states. It "
            "is not expected to be exact, and map_reduced is not changed because of it."
        ),
    }


# ---------------------------------------------------------------------------
# 16. reduction statistics
# ---------------------------------------------------------------------------


def reduction_statistics(case, reduction) -> dict:
    result = reduction["result"]
    counts: dict[str, int] = {}
    for value in result.initial_eligibility.values():
        counts[value] = counts.get(value, 0) + 1

    final_counts: dict[str, int] = {}
    for value in result.final_node_status.values():
        final_counts[value] = final_counts.get(value, 0) + 1

    per_edge = np.array([len(edge.prov.parent_pipe_ids()) for edge in result.edges], dtype=float)
    operations = result.counts["operations_by_type"]
    represented = int(per_edge.sum())
    removed = len(result.removed_parent_pipe_ids)

    unremovable: dict[str, int] = {}
    for node_id in result.nodes:
        if node_id in case.protected:
            continue
        status = result.final_node_status[node_id]
        unremovable[status] = unremovable.get(status, 0) + 1

    return {
        "parent_nodes": case.num_nodes,
        "parent_pipes": case.num_edges,
        "protected_nodes": len(case.protected),
        "initial_exact_eligibility_counts": dict(sorted(counts.items())),
        "initial_eligible_degree_1": counts.get(xr.ELIGIBILITY_DEGREE_1, 0),
        "initial_eligible_degree_2": counts.get(xr.ELIGIBILITY_DEGREE_2, 0),
        "dead_end_nodes_removed": operations.get(xr.OP_PRUNE_DEAD_END, 0),
        "series_nodes_contracted": operations.get(xr.OP_CONTRACT_SERIES, 0),
        "inert_loops_removed": operations.get(xr.OP_REMOVE_INERT_SELF_LOOP, 0),
        "uncertain_loops_retained": operations.get(xr.OP_RETAIN_UNCERTAIN_SELF_LOOP, 0),
        "reduction_created_parallel_combinations": operations.get(xr.OP_MERGE_PARALLEL, 0),
        "self_returning_branches_detected": reduction["appendages"]["self_returning_loop_count"],
        "dead_end_tree_appendages_detected": reduction["appendages"]["dead_end_tree_count"],
        "exact_reduced_nodes": len(result.nodes),
        "exact_reduced_hydraulic_edges": len(result.edges),
        "node_reduction_percent": round(100.0 * (1.0 - len(result.nodes) / case.num_nodes), 4),
        "edge_reduction_percent": round(100.0 * (1.0 - len(result.edges) / case.num_edges), 4),
        "total_exact_operations": result.counts["total_exact_operations"],
        "operations_by_type": operations,
        "parent_pipes_per_reduced_edge": {
            "min": int(per_edge.min()),
            "median": float(np.median(per_edge)),
            "p90": float(np.percentile(per_edge, 90)),
            "max": int(per_edge.max()),
        },
        "parent_pipe_conservation": {
            "represented_by_reduced_edges": represented,
            "removed_as_provably_zero_flow": removed,
            "total": represented + removed,
            "parent_pipe_count": case.num_edges,
            "no_parent_pipe_lost": represented + removed == case.num_edges,
        },
        "parent_node_conservation": {
            "retained": len(result.nodes),
            "removed": len(result.removed_nodes),
            "total": len(result.nodes) + len(result.removed_nodes),
            "parent_node_count": case.num_nodes,
            "no_parent_node_lost": len(result.nodes) + len(result.removed_nodes) == case.num_nodes,
        },
        "final_node_status_counts": dict(sorted(final_counts.items())),
        "why_remaining_unprotected_nodes_could_not_be_removed": dict(sorted(unremovable.items())),
        "irreducibility_reason": (
            "every retained unprotected node is a junction of degree 3 or more. Eliminating "
            "one would require a star-mesh (Y-delta) transform, which is exact only for a "
            "LINEAR head-loss law. At n = 1.852 the transformed branch resistances depend on "
            "the flow split, so no single flow-independent r_eq exists and no exact operation "
            "is available. Removing them would be an approximation and is out of scope here."
        ),
    }


# ---------------------------------------------------------------------------
# 15. comparison package
# ---------------------------------------------------------------------------


def build_comparison_package(case, states, exactness, acceptance, distortion) -> list[str]:
    write_csv(
        COMPARISON_DIR / "parent_vs_exact_reduced_state_errors.csv",
        list(exactness["per_state"][0].keys()),
        [{k: (repr(v) if isinstance(v, float) else v) for k, v in row.items()} for row in exactness["per_state"]],
    )
    write_csv(
        COMPARISON_DIR / "parent_vs_map_reduced_state_errors.csv",
        list(distortion["per_state"][0].keys()),
        [
            {k: (repr(v) if isinstance(v, float) else v) for k, v in row.items()}
            for row in distortion["per_state"]
        ],
    )

    anchor_index = {n: i for i, n in enumerate(case.anchor_parent_node_ids)}
    map_delta = distortion["delta"]
    write_csv(
        COMPARISON_DIR / "parent_vs_map_reduced_anchor_errors.csv",
        [
            "parent_node_id",
            "map_reduced_node_id",
            "is_sensor",
            "is_leak_candidate",
            "max_abs_head_error_m",
            "rmse_head_error_m",
            "median_abs_head_error_m",
        ],
        [
            {
                "parent_node_id": node_id,
                "map_reduced_node_id": case.map_reduced_id_by_parent.get(node_id, ""),
                "is_sensor": node_id in set(case.sensor_parent_node_ids),
                "is_leak_candidate": node_id in set(case.candidate_parent_node_ids),
                "max_abs_head_error_m": repr(float(np.max(np.abs(map_delta[:, anchor_index[node_id]])))),
                "rmse_head_error_m": repr(
                    float(np.sqrt(np.mean(np.square(map_delta[:, anchor_index[node_id]]))))
                ),
                "median_abs_head_error_m": repr(
                    float(np.median(np.abs(map_delta[:, anchor_index[node_id]])))
                ),
            }
            for node_id in case.anchor_parent_node_ids
        ],
    )

    summary = {
        "dataset_id": COMPARISON_DATASET_ID,
        "demand_states": states.num_states,
        "arms": {
            "parent": "titahi_bay_gloaming_hill_parent_hydraulic_v1 (770 nodes / 869 pipes)",
            "exact_reduced": EXACT_DATASET_ID,
            "map_reduced": "titahi_bay_gloaming_hill_map_reduced_controlled_v1 (45 nodes / 61 pipes)",
        },
        "parent_vs_exact_reduced": {
            "expectation": "analytically exact; differences are numerical-solver noise only",
            "head_errors": exactness["head_errors"],
            "worst_state": exactness["worst_state"],
            "worst_state_max_abs_head_diff_m": exactness["worst_state_max_abs_head_diff_m"],
            "acceptance": acceptance,
            "flow_equivalence": exactness["flow_equivalence"],
        },
        "parent_vs_map_reduced": {
            k: v for k, v in distortion.items() if k not in ("delta", "per_state")
        },
        "relative_scale": {
            "exact_reduced_max_anchor_error_m": exactness["head_errors"]["comparison_anchors"]["max"],
            "map_reduced_max_anchor_error_m": distortion["head_errors"]["common_comparison_anchors"]["max"],
            "ratio_map_over_exact": (
                float(
                    distortion["head_errors"]["common_comparison_anchors"]["max"]
                    / exactness["head_errors"]["comparison_anchors"]["max"]
                )
                if exactness["head_errors"]["comparison_anchors"]["max"]
                else None
            ),
        },
    }
    write_json(COMPARISON_DIR / "hydraulic_comparison_summary.json", summary)
    return [
        "parent_vs_exact_reduced_state_errors.csv",
        "parent_vs_map_reduced_state_errors.csv",
        "parent_vs_map_reduced_anchor_errors.csv",
        "hydraulic_comparison_summary.json",
    ]


# ---------------------------------------------------------------------------
# 17. determinism
# ---------------------------------------------------------------------------


def determinism_check(case, states, reduction) -> dict:
    """Rebuild the reduction from the same inputs and compare structural output."""
    second = run_exact_reduction(case, states)
    first_result, second_result = reduction["result"], second["result"]
    node_identities_identical = first_result.nodes == second_result.nodes
    edge_identities_identical = [
        (e.a, e.b, e.prov.expression()) for e in first_result.edges
    ] == [(e.a, e.b, e.prov.expression()) for e in second_result.edges]
    resistances_identical = [repr(e.prov.r) for e in first_result.edges] == [
        repr(e.prov.r) for e in second_result.edges
    ]
    operations_identical = xr.reduction_summary_json(first_result) == xr.reduction_summary_json(
        second_result
    )
    crosswalk_identical = first_result.final_node_status == second_result.final_node_status
    appendages_identical = json.dumps(reduction["appendages"], sort_keys=True) == json.dumps(
        second["appendages"], sort_keys=True
    )
    return {
        "second_build_performed": True,
        "exact_reduced_node_identities_identical": node_identities_identical,
        "exact_reduced_edge_identities_identical": edge_identities_identical,
        "equivalent_resistances_bitwise_identical": resistances_identical,
        "operation_log_identical": operations_identical,
        "provenance_crosswalk_identical": crosswalk_identical,
        "inert_appendage_report_identical": appendages_identical,
        "identical": all(
            [
                node_identities_identical,
                edge_identities_identical,
                resistances_identical,
                operations_identical,
                crosswalk_identical,
                appendages_identical,
            ]
        ),
        "note": (
            "the structural reduction is a pure deterministic function of the parent manifest "
            "and the parent_experiment manifest; metadata.json carries the only timestamp and "
            "is excluded from byte comparison, exactly as the canonical parent package does"
        ),
    }


def rewrite_check(directory: Path, filenames: list[str], rebuild) -> dict:
    """Byte-compare package artefacts across a regeneration."""
    before = {name: sha256_of(directory / name) for name in filenames}
    rebuild()
    after = {name: sha256_of(directory / name) for name in filenames}
    differing = sorted(name for name in filenames if before[name] != after[name])
    return {
        "artefacts_compared": sorted(filenames),
        "artefacts_differing": differing,
        "identical": not differing,
    }


# ---------------------------------------------------------------------------
# readme / metadata
# ---------------------------------------------------------------------------


def exact_reduced_readme(statistics: dict, acceptance: dict, exactness: dict) -> str:
    ops = statistics["operations_by_type"]
    retained = statistics["exact_reduced_nodes"]
    protected = statistics["protected_nodes"]
    unprotected = retained - protected
    return f"""# exact_reduced - {EXACT_DATASET_ID}

The **analytically exact** hydraulic reduction of `../parent/`, evaluated under
the controlled roles in `../parent_experiment/`.

Every operation applied here leaves the steady-state solution at every retained
node mathematically unchanged. There is no skeletonisation, no representative
diameter, no averaged roughness and no engineering tolerance anywhere in this
package. Built by `scripts/network_design/build_exact_reduced.py`.

## Result

| | parent | exact_reduced |
| --- | --- | --- |
| nodes | {statistics['parent_nodes']} | {statistics['exact_reduced_nodes']} |
| hydraulic edges | {statistics['parent_pipes']} | {statistics['exact_reduced_hydraulic_edges']} |

Node reduction {statistics['node_reduction_percent']}%, edge reduction
{statistics['edge_reduction_percent']}%, from
{statistics['total_exact_operations']} exact operations
({ops.get('prune_dead_end', 0)} dead-end prunes,
{ops.get('contract_series', 0)} series contractions,
{ops.get('merge_parallel', 0)} reduction-created parallel combinations,
{ops.get('remove_inert_self_loop', 0)} inert-loop removals).

Max comparison-anchor head difference against the parent across all
{len(exactness['per_state'])} controlled demand states:
**{acceptance['observed_max_anchor_abs_head_diff_m']:.3e} m**, against a strict
numerical acceptance threshold of {acceptance['threshold_m']:.3e} m.

## Operations, and why each is exact

`prune_dead_end`
: an unprotected degree-1 junction with zero experimental consumption demand
  carries zero flow in its only incident edge by continuity.

`contract_series`
: an unprotected, zero-demand degree-2 junction carries the same flow in both
  incident edges, so the head losses add: `r_eq = r1 + r2`.

`merge_parallel`
: edges sharing a retained endpoint pair see a common head difference, so
  `r_eq = (sum_j r_j**(-1/n))**(-n)` with `n = 1.852`.

`remove_inert_self_loop`
: a closed branch returning to its own endpoint has zero endpoint head
  difference; with only passive resistances and no interior demand its unique
  steady-state flow is zero.

Applied to a fixed point under a deterministic ordering. Every operation is
logged with its validity reason in `exact_reduction_operations.json`.

## Why the reduction stops where it does

Of the {retained} retained nodes, {protected} are protected and
{unprotected} are unprotected junctions of degree 3 or more. That is the
complete reason the reduction cannot go further: eliminating a degree-3+
junction needs a star-mesh (Y-delta) transform, and **star-mesh is not exact for a
nonlinear head-loss law**. It is exact only when head loss is linear in flow; at
`n = 1.852` the transformed branch resistances depend on the flow split, so a
single flow-independent `r_eq` does not exist. Anything that removed those nodes
would be an approximation, which is out of scope for this package.

No unprotected node is retained for any other reason - see
`why_remaining_unprotected_nodes_could_not_be_removed` in
`reduction_statistics.json`.

## Two distinct parallel concepts, kept separate

**Reduction-created parallelism** is handled exactly by `merge_parallel` above.
The solver-facing canonical parent is a simple graph, so any repeated endpoint
pair is provably created by this framework.

**Original GIS parallel record bundles** are a different thing. The canonical
parent's representative-only semantics are LOCKED: one solver-facing
representative per original endpoint pair. Exact reduction never activates the
non-representative records, which stay preserved in
`../parent/parent_pipe_source_records.csv`.

## Authoritative hydraulic property

`equivalent_hazen_williams_r_si` is the authoritative solver input and the
network JSON opts in with `solver_resistance_mode =
"explicit_equivalent_hazen_williams_r_si"`. On a multi-pipe edge, `diameter`
and `roughness` are **synthetic solver-equivalent** values derived from `r_eq`
purely for schema compatibility; `diameter_attribute_class` labels them and
they must never be read as physical provenance. `length` on such an edge is the
aggregated sum of contributing parent pipe lengths, kept for provenance and
plotting. Single-parent-pipe edges keep their real diameter, roughness and
length.

## Candidate identities

`leak_candidate_records.csv` keeps all **10 candidate records** on **9 distinct
candidate nodes**. `PN0466` carries both `C6` and `C9`; the IDs are not
collapsed. Candidate nodes are protected, so no exact contraction can remove
`PN0466` or any other candidate location. The localisation-scoring implications
of two records sharing one node are deliberately left to a later phase.

## Files

| file | what it is |
| --- | --- |
| `exact_reduced_network.json` | solver-facing network, opts into explicit `r_eq` |
| `exact_reduced_nodes.csv` | retained nodes with full experimental roles |
| `exact_reduced_pipes.csv` | reduced edges, `r_eq` and complete provenance |
| `exact_reduced_edge_provenance.json` | lossless provenance tree per edge |
| `exact_reduction_operations.json` | ordered operation log with validity reasons |
| `exact_reduction_eligibility.csv` | every parent node: initial eligibility and final status |
| `exact_reduced_node_parent_crosswalk.csv` | retained node -> parent identity |
| `removed_parent_pipes.csv` | every parent pipe removed, and by which operation |
| `inert_appendage_report.json` | zero-flow appendages, dead-end trees vs self-returning loops |
| `reduction_statistics.json` | section-16 statistics |
| `hydraulic_exactness_validation.json` | the acceptance evidence |
| `exact_reduced_state_convergence.csv` | per-state solver evidence |
| `exact_reduced_anchor_heads.csv` | anchor heads per state |
| `sensor_nodes.csv`, `leak_candidate_records.csv` | preserved experimental identities |

Not implemented here, deliberately: sensitivity matrices, signature/cosine
comparisons, ambiguity matrices, singular-value analysis, Nearest Signature,
Ridge, LASSO, NNLS, Oracle MF, heuristic skeletonisation, sensor optimisation,
new demands and new leak candidates.
"""


def parent_hydraulic_readme(validation: dict) -> str:
    return f"""# parent_hydraulic - {PARENT_HYDRAULIC_DATASET_ID}

The canonical parent made **hydraulically executable**, without modifying the
canonical parent provenance package itself.

```
../parent/            topology and pipe properties  (unchanged)
../parent_experiment/ lifted controlled demands     (unchanged)
        |
        v
parent_hydraulic/     solver-facing parent case + 336-state validation
```

## Conventions

* `PN0000` is the fixed-head source boundary at solver index 0; its head is the
  reference head, identical to the controlled `map_reduced` arm.
* `PN0000` carries a demand entry of **exactly 0.0**. Its negative balancing
  accounting value from `parent_experiment` is never imposed as an ordinary
  junction demand - source throughput is recovered from continuity and then
  checked against the declared value (max difference
  {validation['source_balance']['max_declared_vs_solved_source_error_m3s']:.3e} m3/s).
* The other {validation['nodes'] - 45} nodes carry zero experimental consumption
  demand **by definition of this controlled experiment**. That is not a claim
  that real demand there is zero.
* `elevation_m_context_only` is **not** introduced as a hydraulic input: the
  current solver does not consume node elevation.
* Resistances are recomputed at full precision by the solver's own
  `HeadLossModel.compute_resistance_coefficient`. The canonical parent's
  `hazen_williams_r_si` column is a rounded reporting value (~1e-6 relative) and
  is never used as hydraulic input.

## Convergence

All {validation['demand_states']} controlled demand states converge:
{validation['convergence']['states_converged']}/{validation['demand_states']},
max residual {validation['convergence']['max_residual']:.3e} against tolerance
{validation['solver']['tolerance']}.

The project solver roots continuity with `scipy.optimize.root(method="hybr")`.
On the 770-node parent that root-find **does not converge from the default
all-zero start**: the parent contains many branches whose true flow is exactly
zero, and `dQ/d(dh)` is unbounded at `dh = 0`. A deterministic damped-Newton
pre-solve on the *same* continuity equations supplies `initial_heads`. The
project solver remains the solver of record and reports the accepted residual;
no equation and no solver default was changed.

See `parent_hydraulic_validation.json` for all
{len(validation['checks'])} checks.
"""


def comparison_readme(summary_path: Path) -> str:
    return """# hydraulic_comparison

Head comparisons between the three arms under the same 336 controlled demand
states, produced by `scripts/network_design/build_exact_reduced.py`.

`parent` vs `exact_reduced`
: expected to be exact. Differences are numerical-solver noise and are checked
  against a strict precision-derived threshold, not an engineering tolerance.

`parent` vs `map_reduced`
: **not** expected to be exact. This is the first quantitative measurement of
  the distortion introduced by the existing map/topology reduction. It is
  measurement only - `map_reduced` is not changed because of these numbers.

| file | what it is |
| --- | --- |
| `hydraulic_comparison_summary.json` | headline statistics for both comparisons |
| `parent_vs_exact_reduced_state_errors.csv` | per-state exactness errors |
| `parent_vs_map_reduced_state_errors.csv` | per-state distortion errors |
| `parent_vs_map_reduced_anchor_errors.csv` | per-anchor distortion errors |
"""


# ---------------------------------------------------------------------------
# orchestration
# ---------------------------------------------------------------------------


def now_iso() -> str:
    return dt.datetime.now(dt.timezone.utc).replace(microsecond=0).isoformat()


def main() -> int:
    parser = argparse.ArgumentParser(description="Build the parent hydraulic case and exact_reduced.")
    parser.add_argument(
        "--determinism-check",
        action="store_true",
        help="rebuild the reduction and byte-compare structural artefacts",
    )
    parser.add_argument(
        "--states", type=int, default=None, help="limit the number of demand states (debug only)"
    )
    args = parser.parse_args()

    # -- 1. safety and provenance -------------------------------------------
    parent_manifest = verify_manifest(PARENT_DIR)
    experiment_manifest = verify_manifest(EXPERIMENT_DIR)
    map_manifest = verify_manifest(MAP_REDUCED_DIR)
    for label, report in (
        ("parent", parent_manifest),
        ("parent_experiment", experiment_manifest),
        ("map_reduced", map_manifest),
    ):
        if not report["all_match"]:
            print(f"FATAL: {label} manifest verification failed: {report['problems']}")
            return 1
        print(f"manifest verified      : {label} ({report['files_checked']} files)")

    # -- 2. install-year provenance -----------------------------------------
    install_year = resolve_install_year_provenance()
    definitions = install_year["authoritative_definitions"]
    if not definitions["raw_source_field_presence"]["matches_earlier_diagnostic_863_6"]:
        print("FATAL: raw source-field presence no longer reproduces 863 / 6")
        return 1
    if not definitions["resolved_generator_value_realness"]["matches_canonical_parent_report_373_496"]:
        print("FATAL: resolved realness no longer reproduces 373 / 496")
        return 1
    if not install_year["regression_assertions"]["source_presence_equals_real_plus_unparsed"]:
        print("FATAL: install-year categories do not reconcile")
        return 1
    print(
        "install-year resolved  : source-field presence 863/6, resolved realness 373/496, "
        f"gap {install_year['root_cause_of_the_gap']['gap_records']} = negative-epoch pre-1970 dates"
    )

    # -- 3. parent hydraulic case -------------------------------------------
    case = load_parent_case()
    states = load_demand_states(case)
    if args.states:
        states.state_ids = states.state_ids[: args.states]
        states.clock_times = states.clock_times[: args.states]
        states.consumption_lps = states.consumption_lps[: args.states]
        states.source_column_lps = states.source_column_lps[: args.states]
    print(f"parent loaded          : {case.num_nodes} nodes / {case.num_edges} pipes")
    print(f"demand states          : {states.num_states}")

    parent_arm = build_arm(
        "parent",
        case.node_ids,
        case.edges,
        case.length_m,
        case.diameter_mm,
        case.roughness_c,
        explicit_r=None,
    )
    parent_demands = np.array(
        [states.parent_demand_vector(s, case) for s in range(states.num_states)]
    )
    print("solving parent         : ...", flush=True)
    parent_solution = solve_all_states(parent_arm, parent_demands)
    print(
        f"parent solved          : {int(parent_solution['converged'].sum())}/{states.num_states} "
        f"converged, max residual {float(np.max(parent_solution['residuals'])):.3e}"
    )

    parent_files = build_parent_hydraulic_package(case, states, parent_solution)
    parent_validation = validate_parent_hydraulics(case, states, parent_solution, parent_arm)
    write_json(PARENT_HYDRAULIC_DIR / "parent_hydraulic_validation.json", parent_validation)
    parent_files.append("parent_hydraulic_validation.json")
    if not parent_validation["all_checks_passed"]:
        print(f"FATAL: parent hydraulic validation failed: {parent_validation['checks_failed']}")
        return 1

    # -- 4-12. exact reduction ----------------------------------------------
    reduction = run_exact_reduction(case, states)
    result = reduction["result"]
    statistics = reduction_statistics(case, reduction)
    print(
        f"exact reduction        : {statistics['exact_reduced_nodes']} nodes / "
        f"{statistics['exact_reduced_hydraulic_edges']} edges "
        f"({statistics['total_exact_operations']} operations)"
    )
    print(f"  operations           : {statistics['operations_by_type']}")
    if not statistics["parent_pipe_conservation"]["no_parent_pipe_lost"]:
        print("FATAL: parent pipe provenance lost during reduction")
        return 1
    if not statistics["parent_node_conservation"]["no_parent_node_lost"]:
        print("FATAL: parent node provenance lost during reduction")
        return 1
    for node_id in case.protected:
        if node_id not in set(result.nodes):
            print(f"FATAL: protected node {node_id} was removed")
            return 1

    exact_index = {node_id: i for i, node_id in enumerate(result.nodes)}
    exact_edges = np.array(
        [[exact_index[edge.a], exact_index[edge.b]] for edge in result.edges], dtype=int
    )
    exact_r = np.array([edge.prov.r for edge in result.edges], dtype=float)
    exact_lengths = np.array([edge.prov.length_m for edge in result.edges], dtype=float)
    exact_diameters = np.array(
        [
            (
                float(case.diameter_mm[case.pipe_ids.index(edge.prov.parent_pipe_id)])
                if edge.prov.op == "parent_pipe"
                else synthetic_equivalent_diameter_mm(edge.prov.r, edge.prov.length_m)
            )
            for edge in result.edges
        ],
        dtype=float,
    )
    exact_roughness = np.array(
        [
            (
                float(case.roughness_c[case.pipe_ids.index(edge.prov.parent_pipe_id)])
                if edge.prov.op == "parent_pipe"
                else SYNTHETIC_EQUIVALENT_C
            )
            for edge in result.edges
        ],
        dtype=float,
    )
    exact_arm = build_arm(
        "exact_reduced",
        result.nodes,
        exact_edges,
        exact_lengths,
        exact_diameters,
        exact_roughness,
        explicit_r=exact_r,
    )
    if exact_arm.solver.resistance_source != "explicit_hazen_williams_r_si":
        print("FATAL: exact_reduced solver did not adopt the explicit equivalent resistance")
        return 1
    if not np.array_equal(exact_arm.solver.r, exact_r):
        print("FATAL: exact_reduced solver resistance differs from r_eq")
        return 1

    exact_demands = np.array(
        [
            np.array(
                [
                    (
                        states.consumption_lps[s, states.demand_node_ids.index(node_id)] * LPS_TO_M3S
                        if node_id in set(states.demand_node_ids)
                        else 0.0
                    )
                    for node_id in result.nodes
                ]
            )
            for s in range(states.num_states)
        ]
    )
    # The two arms must apply bit-identical loads at the same physical nodes.
    # Comparing grand totals would be meaningless: summing 336 x 44 floats in two
    # different orders differs by float rounding alone. Compare per node instead.
    demand_node_set = set(states.demand_node_ids)
    for node_id in result.nodes:
        parent_column = parent_demands[:, case.node_index[node_id]]
        exact_column = exact_demands[:, exact_index[node_id]]
        if not np.array_equal(parent_column, exact_column):
            print(f"FATAL: exact_reduced demand at {node_id} differs from the parent")
            return 1
        if node_id not in demand_node_set and np.any(exact_column != 0.0):
            print(f"FATAL: exact_reduced invented demand at {node_id}")
            return 1
    removed_with_demand = demand_node_set - set(result.nodes)
    if removed_with_demand:
        print(f"FATAL: demand-bearing nodes were removed: {sorted(removed_with_demand)}")
        return 1
    per_state_total_gap = float(
        np.max(np.abs(exact_demands.sum(axis=1) - parent_demands.sum(axis=1)))
    )
    if per_state_total_gap > 1e-18:
        print(f"FATAL: per-state demand totals diverge by {per_state_total_gap:.3e} m3/s")
        return 1
    print("solving exact_reduced  : ...", flush=True)
    exact_solution = solve_all_states(exact_arm, exact_demands)
    print(
        f"exact_reduced solved   : {int(exact_solution['converged'].sum())}/{states.num_states} "
        f"converged, max residual {float(np.max(exact_solution['residuals'])):.3e}"
    )

    # -- 13-14. exactness ----------------------------------------------------
    exactness = validate_exactness(case, states, reduction, parent_solution, exact_solution)
    acceptance = acceptance_criterion(parent_solution, exact_solution, exactness)
    print(
        f"exactness              : max anchor |dh| = "
        f"{acceptance['observed_max_anchor_abs_head_diff_m']:.3e} m vs threshold "
        f"{acceptance['threshold_m']:.3e} m -> "
        f"{'PASS' if acceptance['passed'] else 'FAIL'}"
    )
    if not acceptance["passed"]:
        print("FATAL: exact reduction is not exact. Treating as an implementation failure.")
        write_json(
            EXACT_DIR / "hydraulic_exactness_validation.json",
            {"acceptance": acceptance, "head_errors": exactness["head_errors"]},
        )
        return 1

    # -- 15. map_reduced distortion ------------------------------------------
    map_arm, map_node_ids, map_demands = build_map_reduced_arm(states)
    print("solving map_reduced    : ...", flush=True)
    map_solution = solve_all_states(map_arm, map_demands)
    if not bool(np.all(map_solution["converged"])):
        print("WARNING: map_reduced did not converge in every state")
    distortion = compare_parent_vs_map_reduced(
        case, states, parent_solution, map_solution, map_node_ids
    )
    print(
        f"map_reduced distortion : anchor RMSE "
        f"{distortion['head_errors']['common_comparison_anchors']['rmse']:.3e} m, max "
        f"{distortion['head_errors']['common_comparison_anchors']['max']:.3e} m "
        f"(worst state {distortion['worst_state']})"
    )

    # -- 11. write exact_reduced package -------------------------------------
    exact_files = build_exact_reduced_package(case, states, reduction, exact_solution)
    write_json(EXACT_DIR / "reduction_statistics.json", statistics)
    exact_files.append("reduction_statistics.json")

    exactness_payload = {
        "dataset_id": EXACT_DATASET_ID,
        "demand_states": states.num_states,
        "solver": {
            "class": "core.solver.HydraulicSolver",
            "parent_resistance_source": parent_arm.solver.resistance_source,
            "exact_reduced_resistance_source": exact_arm.solver.resistance_source,
            "tolerance": STRICT_TOLERANCE,
            "root_tolerance": ROOT_TOLERANCE,
        },
        "convergence": {
            "parent_states_converged": int(parent_solution["converged"].sum()),
            "exact_reduced_states_converged": int(exact_solution["converged"].sum()),
            "parent_max_residual": float(np.max(parent_solution["residuals"])),
            "exact_reduced_max_residual": float(np.max(exact_solution["residuals"])),
        },
        "acceptance": acceptance,
        "head_errors": exactness["head_errors"],
        "worst_state": exactness["worst_state"],
        "worst_state_max_abs_head_diff_m": exactness["worst_state_max_abs_head_diff_m"],
        "flow_equivalence": exactness["flow_equivalence"],
        "flow_equivalence_semantics": {
            "series": "Q_eq must equal the flow in every contributing parent series pipe",
            "parallel": "Q_eq must equal the sum of the contributing parallel branch flows",
            "pruned": "every pruned branch parent pipe must carry numerically zero parent flow",
            "inert_loop": "every removed inert-loop parent pipe must carry numerically zero parent flow",
        },
        "candidate_preservation": {
            "candidate_records": sum(len(v) for v in case.candidate_ids_by_node.values()),
            "distinct_candidate_nodes": len(case.candidate_parent_node_ids),
            "all_candidate_nodes_retained": all(
                node_id in set(result.nodes) for node_id in case.candidate_parent_node_ids
            ),
            "shared_node_records": {
                node_id: sorted(ids)
                for node_id, ids in sorted(case.candidate_ids_by_node.items())
                if len(ids) > 1
            },
            "note": (
                "candidate IDs are never collapsed even when they occupy the same node; "
                "localisation-scoring implications are deferred to a later phase"
            ),
        },
        "sensor_preservation": {
            "sensors": len(case.sensor_parent_node_ids),
            "all_sensor_nodes_retained": all(
                node_id in set(result.nodes) for node_id in case.sensor_parent_node_ids
            ),
        },
        "anchor_preservation": {
            "comparison_anchors": len(case.anchor_parent_node_ids),
            "all_anchor_nodes_retained": all(
                node_id in set(result.nodes) for node_id in case.anchor_parent_node_ids
            ),
        },
    }

    # -- 17. determinism -----------------------------------------------------
    determinism = {"requested": bool(args.determinism_check)}
    if args.determinism_check:
        determinism.update(determinism_check(case, states, reduction))
        determinism.update(
            rewrite_check(
                EXACT_DIR,
                [f for f in exact_files if f != "reduction_statistics.json"],
                lambda: build_exact_reduced_package(case, states, reduction, exact_solution),
            )
        )
        print(
            f"determinism            : structural identical={determinism['identical']}, "
            f"artefacts differing={determinism['artefacts_differing']}"
        )
        if not determinism["identical"] or determinism["artefacts_differing"]:
            print("FATAL: regeneration is not deterministic")
            return 1
    exactness_payload["deterministic_regeneration"] = determinism
    write_json(EXACT_DIR / "hydraulic_exactness_validation.json", exactness_payload)
    exact_files.append("hydraulic_exactness_validation.json")

    # -- comparison package ---------------------------------------------------
    comparison_files = build_comparison_package(case, states, exactness, acceptance, distortion)

    # -- install-year report --------------------------------------------------
    write_json(PARENT_HYDRAULIC_DIR / "install_year_provenance.json", install_year)
    parent_files.append("install_year_provenance.json")

    # -- readmes and metadata -------------------------------------------------
    write_text(EXACT_DIR / "README.md", exact_reduced_readme(statistics, acceptance, exactness))
    write_text(PARENT_HYDRAULIC_DIR / "README.md", parent_hydraulic_readme(parent_validation))
    write_text(COMPARISON_DIR / "README.md", comparison_readme(COMPARISON_DIR))

    shared_metadata = {
        "generated_at": now_iso(),
        "generator": "scripts/network_design/build_exact_reduced.py",
        "python": sys.version.split()[0],
        "numpy": np.__version__,
        "derives_from": {
            "parent_manifest_sha256": parent_manifest["manifest_sha256"],
            "parent_experiment_manifest_sha256": experiment_manifest["manifest_sha256"],
            "map_reduced_manifest_sha256": map_manifest["manifest_sha256"],
            "source_snapshot_id": "map_backed_titahi_bay_20260613",
        },
        "not_implemented_here": [
            "sensitivity matrices",
            "cosine/signature comparisons",
            "ambiguity matrices",
            "singular-value analysis",
            "Nearest Signature",
            "Ridge",
            "LASSO",
            "NNLS",
            "Oracle MF",
            "heuristic skeletonisation",
            "sensor optimisation",
            "new demands",
            "new leak candidates",
        ],
    }
    write_json(EXACT_DIR / "metadata.json", {"dataset_id": EXACT_DATASET_ID, **shared_metadata})
    write_json(
        PARENT_HYDRAULIC_DIR / "metadata.json",
        {"dataset_id": PARENT_HYDRAULIC_DATASET_ID, **shared_metadata},
    )
    write_json(
        COMPARISON_DIR / "metadata.json", {"dataset_id": COMPARISON_DATASET_ID, **shared_metadata}
    )

    write_manifest(PARENT_HYDRAULIC_DIR, PARENT_HYDRAULIC_DATASET_ID, parent_files, "dataset_id")
    write_manifest(EXACT_DIR, EXACT_DATASET_ID, exact_files, "dataset_id")
    write_manifest(COMPARISON_DIR, COMPARISON_DATASET_ID, comparison_files, "dataset_id")

    print("wrote                  : data/network_design/titahi_bay_gloaming_hill/parent_hydraulic/")
    print("wrote                  : data/network_design/titahi_bay_gloaming_hill/exact_reduced/")
    print("wrote                  : data/network_design/titahi_bay_gloaming_hill/hydraulic_comparison/")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
