"""Contract tests for the controlled map_reduced arm and the shared parent experiment.

These protect the scientific claims of the CONTROL experiment:

A. controlled network   -- size, connectivity, sensor/candidate counts, hydraulics;
B. parent provenance    -- every reduced node and edge resolves into the canonical
                           parent, by carried identity rather than geometry;
C. shared roles         -- roles lift into parent coordinates with exact demand
                           reconciliation and complete protection bookkeeping;
D. isolation            -- the historical baseline and the canonical parent are
                           untouched, and no exact-reduction decision has crept in.

The packages are checked-in generated artifacts, so the fast tests read them
directly; the rebuild test is the one that proves deterministic regeneration.
"""

from __future__ import annotations

import json
from pathlib import Path

import networkx as nx
import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
DESIGN_ROOT = ROOT / "data" / "network_design" / "titahi_bay_gloaming_hill"
PARENT_DIR = DESIGN_ROOT / "parent"
MAP_REDUCED_DIR = DESIGN_ROOT / "map_reduced"
EXPERIMENT_DIR = DESIGN_ROOT / "parent_experiment"
HISTORICAL_DIR = ROOT / "data" / "current" / "titahi_bay_gloaming_hill_n45_sensors12"

TARGET_NODES = 45
TARGET_PIPES = 61
SENSOR_COUNT = 12
LEAK_CANDIDATE_COUNT = 10

pytestmark = pytest.mark.skipif(
    not MAP_REDUCED_DIR.joinpath("network.json").exists(),
    reason="controlled map_reduced arm has not been generated",
)


def _json(directory: Path, name: str) -> dict:
    return json.loads((directory / name).read_text(encoding="utf-8"))


def _csv(directory: Path, name: str) -> pd.DataFrame:
    return pd.read_csv(directory / name)


@pytest.fixture(scope="module")
def network() -> dict:
    return _json(MAP_REDUCED_DIR, "network.json")


@pytest.fixture(scope="module")
def metadata() -> dict:
    return _json(MAP_REDUCED_DIR, "metadata.json")


@pytest.fixture(scope="module")
def node_crosswalk() -> pd.DataFrame:
    return _csv(MAP_REDUCED_DIR, "map_reduced_node_parent_crosswalk.csv")


@pytest.fixture(scope="module")
def edge_crosswalk() -> pd.DataFrame:
    return _csv(MAP_REDUCED_DIR, "map_reduced_edge_parent_paths.csv")


@pytest.fixture(scope="module")
def roles() -> pd.DataFrame:
    return _csv(EXPERIMENT_DIR, "parent_experimental_roles.csv")


@pytest.fixture(scope="module")
def definition() -> dict:
    return _json(EXPERIMENT_DIR, "parent_experiment_definition.json")


# --------------------------------------------------------------------------
# A. controlled network
# --------------------------------------------------------------------------

def test_controlled_network_has_the_expected_size_and_connectivity(network):
    assert network["num_nodes"] == TARGET_NODES
    assert network["num_edges"] == TARGET_PIPES
    graph = nx.Graph()
    graph.add_nodes_from(node["id"] for node in network["nodes"])
    graph.add_edges_from((edge["source"], edge["target"]) for edge in network["edges"])
    assert graph.number_of_nodes() == TARGET_NODES
    assert nx.is_connected(graph)
    assert network["metadata"]["source_node"] == 0


def test_controlled_sensor_and_leak_candidate_counts(network):
    sensors = _csv(MAP_REDUCED_DIR, "sensor_nodes.csv")
    candidates = _csv(MAP_REDUCED_DIR, "leak_candidates.csv")
    assert len(sensors) == SENSOR_COUNT
    assert len(network["metadata"]["sensor_nodes"]) == SENSOR_COUNT
    assert len(candidates) == LEAK_CANDIDATE_COUNT
    assert 0 not in set(sensors["sensor_node"])


def test_controlled_network_hydraulic_solve_converges():
    hydraulic = _json(MAP_REDUCED_DIR, "hydraulic_validation.json")
    assert hydraulic["connected"] is True
    assert hydraulic["num_nodes"] == TARGET_NODES
    assert hydraulic["num_edges"] == TARGET_PIPES
    assert hydraulic["positive_lengths"] is True
    assert hydraulic["positive_diameters"] is True
    strict = hydraulic["hydraulic_solver"]["strict_tolerance_1e-6"]
    assert strict["attempted"] is True
    assert strict["converged"] is True
    assert abs(float(strict["residual"])) < 1e-6
    assert hydraulic["hydraulic_solver"]["project_tolerance_1e-3"]["converged"] is True


def test_deterministic_regeneration_was_verified():
    validation = _json(MAP_REDUCED_DIR, "validation_summary.json")
    assert validation["all_checks_passed"] is True
    assert validation["checks_failed"] == []
    determinism = validation.get("deterministic_regeneration")
    assert determinism is not None, "package was not built with --determinism-check"
    assert determinism["identical"] is True
    assert determinism["artefacts_differing"] == []
    assert determinism["node_crosswalk_identical"] is True
    assert determinism["edge_crosswalk_identical"] is True
    assert determinism["sensor_nodes_identical"] is True
    assert determinism["parent_node_id_mapping_identical"] is True


# --------------------------------------------------------------------------
# B. parent provenance
# --------------------------------------------------------------------------

def test_every_reduced_node_maps_to_exactly_one_valid_parent_id(node_crosswalk):
    parent_nodes = _csv(PARENT_DIR, "parent_nodes.csv")
    valid = set(parent_nodes["parent_node_id"])
    assert len(node_crosswalk) == TARGET_NODES
    assert node_crosswalk["parent_node_id"].is_unique
    assert node_crosswalk["map_reduced_node_index"].is_unique
    assert set(node_crosswalk["parent_node_id"]) <= valid
    assert sorted(node_crosswalk["map_reduced_node_index"]) == list(range(TARGET_NODES))
    # Identity must have been carried, never inferred after the fact.
    assert (
        node_crosswalk["provenance_mode"] == "carried_through_reduction_as_node_attribute"
    ).all()


def test_source_node_maps_to_the_parent_source_boundary(node_crosswalk):
    source = node_crosswalk[node_crosswalk["map_reduced_node_index"] == 0].iloc[0]
    assert source["parent_node_id"] == "PN0000"
    assert bool(source["is_source_boundary"]) is True
    assert source["source_asset_id"] == "PCC_PWRS261"


def test_every_reduced_edge_has_a_contiguous_parent_path(edge_crosswalk, node_crosswalk):
    parent_network = _json(PARENT_DIR, "parent_network.json")
    parent_graph = nx.Graph()
    parent_pipe_by_pair = {}
    for edge in parent_network["edges"]:
        u, v = int(edge["source"]), int(edge["target"])
        parent_graph.add_edge(u, v)
        parent_pipe_by_pair[(min(u, v), max(u, v))] = edge["parent_pipe_id"]

    parent_id_by_index = {
        int(row.map_reduced_node_index): row.parent_node_id
        for row in node_crosswalk.itertuples(index=False)
    }
    assert len(edge_crosswalk) == TARGET_PIPES

    for row in edge_crosswalk.itertuples(index=False):
        indices = json.loads(row.parent_path_node_indices)
        node_ids = row.parent_path_node_ids.split("|")
        pipe_ids = row.parent_path_pipe_ids.split("|")

        assert len(indices) >= 2, row.pipe_id
        assert len(node_ids) == len(indices)
        assert len(pipe_ids) == len(indices) - 1

        for a, b in zip(indices[:-1], indices[1:]):
            assert parent_graph.has_edge(a, b), f"{row.pipe_id}: {a}-{b} not a parent edge"

        for (a, b), pipe_id in zip(zip(indices[:-1], indices[1:]), pipe_ids):
            assert pipe_id == parent_pipe_by_pair[(min(a, b), max(a, b))]

        expected = {
            parent_id_by_index[int(row.map_reduced_from_node_index)],
            parent_id_by_index[int(row.map_reduced_to_node_index)],
        }
        assert {node_ids[0], node_ids[-1]} == expected, row.pipe_id


def test_reduced_edge_length_equals_its_parent_path_length(edge_crosswalk):
    assert (
        (edge_crosswalk["aggregated_length_m"] - edge_crosswalk["parent_path_length_check_m"])
        .abs()
        .max()
        < 1e-3
    )


def test_network_json_carries_parent_identity_on_nodes_and_edges(network):
    for node in network["nodes"]:
        assert node["parent_node_id"].startswith("PN")
    for edge in network["edges"]:
        assert edge["from_parent_node_id"].startswith("PN")
        assert edge["to_parent_node_id"].startswith("PN")
        assert len(edge["parent_path_node_ids"]) >= 2
        assert len(edge["parent_path_pipe_ids"]) == len(edge["parent_path_node_ids"]) - 1


# --------------------------------------------------------------------------
# C. shared experimental roles
# --------------------------------------------------------------------------

def test_roles_cover_every_parent_node_and_descend_from_the_controlled_arm(roles):
    parent_nodes = _csv(PARENT_DIR, "parent_nodes.csv")
    assert len(roles) == len(parent_nodes)
    assert set(roles["parent_node_id"]) == set(parent_nodes["parent_node_id"])
    assert roles["parent_node_id"].is_unique
    assert (
        roles["role_provenance"] == "controlled_map_reduced_arm_via_carried_parent_ids"
    ).all()


def test_sensors_and_candidates_map_exactly_to_parent_ids(roles, definition, node_crosswalk):
    anchors = set(node_crosswalk["parent_node_id"])
    sensors = set(roles.loc[roles["is_sensor"], "parent_node_id"])
    candidates = set(roles.loc[roles["is_leak_candidate"], "parent_node_id"])

    assert len(sensors) == SENSOR_COUNT
    assert sensors == set(definition["sensor_parent_node_ids"])
    assert sensors <= anchors
    assert (roles.loc[roles["is_sensor"], "sensor_id"].astype(str) != "").all()

    assert candidates == set(definition["leak_candidate_parent_node_ids"])
    assert candidates <= anchors
    total_candidate_ids = sum(
        len(v) for v in definition["leak_candidate_ids_by_parent_node_id"].values()
    )
    assert total_candidate_ids == LEAK_CANDIDATE_COUNT


def test_demand_totals_reconcile_between_the_arm_and_its_parent_lift(definition):
    recon = definition["demand_reconciliation"]
    assert recon["base_demand_reconciles_exactly"] is True
    assert recon["base_demand_absolute_difference_lps"] == 0.0
    assert recon["per_state_demand_reconciles_exactly"] is True
    assert recon["max_per_state_absolute_difference_lps"] == 0.0
    assert recon["demand_states"] > 0

    controlled = _csv(MAP_REDUCED_DIR, "nodes.csv")
    controlled_total = float(controlled.loc[~controlled["is_source"], "base_demand_lps"].sum())
    assert abs(controlled_total - recon["base_demand_total_lps_map_reduced"]) < 1e-9


def test_zero_experimental_demand_is_documented_as_no_assigned_load(definition, roles):
    semantics = definition["demand_reconciliation"]["semantics"]
    assert "does NOT mean the true physical demand there is zero" in semantics
    assert "EXPERIMENTAL CONTROL demands" in semantics

    recon = definition["demand_reconciliation"]
    carrying = roles[roles["has_experimental_demand"]]
    zero = roles[~roles["has_experimental_demand"]]
    assert len(carrying) == recon["demand_carrying_parent_nodes"]
    assert len(zero) == recon["zero_experimental_demand_parent_nodes"]

    # Every demand-carrying node must be a controlled anchor -- demand cannot
    # appear on a node the controlled arm never retained.
    assert bool(carrying["is_comparison_anchor"].all())
    assert float(carrying["experimental_base_demand_lps"].min()) > 0.0

    # The source/boundary node is the one node that is not a demand location yet
    # carries a nonzero value: the negative balancing demand that closes
    # continuity. Every other zero-demand node must be exactly 0.0.
    source = zero[zero["is_source_boundary"]]
    assert len(source) == 1
    assert float(source.iloc[0]["experimental_base_demand_lps"]) < 0.0
    assert (
        abs(
            float(source.iloc[0]["experimental_base_demand_lps"])
            + recon["base_demand_total_lps_map_reduced"]
        )
        < 1e-6
    )
    assert float(source.iloc[0]["experimental_base_demand_lps"]) == pytest.approx(
        recon["source_balancing_demand_lps"]
    )
    others = zero[~zero["is_source_boundary"]]
    assert float(others["experimental_base_demand_lps"].abs().max()) == 0.0


def test_every_controlled_reduced_node_is_a_protected_comparison_anchor(roles, node_crosswalk):
    anchors = roles[roles["is_comparison_anchor"]]
    assert len(anchors) == TARGET_NODES
    assert set(anchors["parent_node_id"]) == set(node_crosswalk["parent_node_id"])
    assert bool(anchors["is_protected"].all())
    assert (anchors["map_reduced_node_id"].astype(str) != "").all()


def test_all_role_bearing_nodes_are_protected_with_every_applicable_reason(roles):
    for flag, reason in (
        ("is_source_boundary", "source_boundary"),
        ("is_comparison_anchor", "comparison_anchor"),
        ("has_experimental_demand", "nonzero_experimental_demand"),
        ("is_sensor", "sensor"),
        ("is_leak_candidate", "leak_candidate"),
    ):
        subset = roles[roles[flag]]
        assert bool(subset["is_protected"].all()), flag
        assert bool(subset["protected_reasons"].str.contains(reason, regex=False).all()), reason

    expected = (
        roles["is_source_boundary"]
        | roles["is_comparison_anchor"]
        | roles["has_experimental_demand"]
        | roles["is_sensor"]
        | roles["is_leak_candidate"]
    )
    assert bool((roles["is_protected"] == expected).all())
    assert set(roles.loc[roles["is_protected"], "role_status"]) == {"protected"}
    assert set(roles.loc[~roles["is_protected"], "role_status"]) == {
        "not_protected_role_complete"
    }


def test_source_remains_protected_in_parent_coordinates(roles):
    source = roles[roles["is_source_boundary"]]
    assert len(source) == 1
    row = source.iloc[0]
    assert row["parent_node_id"] == "PN0000"
    assert row["source_asset_id"] == "PCC_PWRS261"
    assert bool(row["is_protected"]) is True
    assert "source_boundary" in row["protected_reasons"]


def test_topological_class_is_kept_separate_from_experimental_roles(roles):
    parent_roles = _csv(PARENT_DIR, "parent_node_roles.csv")
    carried = dict(zip(roles["parent_node_id"], roles["topological_class"]))
    original = dict(zip(parent_roles["parent_node_id"], parent_roles["topological_class"]))
    assert carried == original
    assert "topological_class" not in set(
        roles.loc[roles["is_protected"], "protected_reasons"].str.cat(sep="|").split("|")
    )


def test_no_node_is_marked_exact_reduction_eligible(roles, definition):
    assert (roles["exact_reduction_eligibility"] == "not_yet_determined_next_phase").all()
    assert "not_yet_determined_next_phase" in definition["exact_reduction_eligibility"]


# --------------------------------------------------------------------------
# D. isolation and semantics
# --------------------------------------------------------------------------

def test_controlled_arm_declares_the_parent_not_the_historical_package(metadata):
    provenance = metadata["provenance"]
    assert metadata["network_design"] == "map_reduced"
    assert metadata["arm"] == "controlled"
    assert provenance["parent_dataset_id"] == "titahi_bay_gloaming_hill_parent_v1"
    assert provenance["source_snapshot_id"] == "map_backed_titahi_bay_20260613"
    assert provenance["parent_nodes"] == 770
    assert provenance["parent_pipes"] == 869
    assert len(provenance["parent_manifest_sha256"]) == 64
    assert "n45_sensors12" in provenance["not_derived_from"]


def test_controlled_arm_pins_the_exact_parent_artifact_bytes(metadata):
    manifest = _json(PARENT_DIR, "MANIFEST.json")
    import hashlib

    expected = hashlib.sha256(
        json.dumps(manifest["files"], sort_keys=True).encode("utf-8")
    ).hexdigest()
    assert metadata["provenance"]["parent_manifest_sha256"] == expected
    assert (
        metadata["provenance"]["parent_network_json_sha256"]
        == manifest["files"]["parent_network.json"]["sha256"]
    )


def test_representative_only_parallel_semantics_are_locked(metadata):
    semantics = metadata["hydraulic_parent_semantics"]
    assert semantics["parallel_handling"] == "representative_only"
    assert semantics["parallel_bundles_in_parent"] == 3
    assert "PP0197" in semantics["pp0197_note"]
    # The shared hydraulic parent must be identical for every arm.
    assert "exact_reduced" in semantics["statement"]
    parent_pipes = _csv(PARENT_DIR, "parent_pipes.csv")
    bundles = parent_pipes[parent_pipes["is_parallel_bundle"]]
    assert len(bundles) == 3
    pp0197 = parent_pipes[parent_pipes["parent_pipe_id"] == "PP0197"].iloc[0]
    assert pp0197["representative_source_asset_id"] == "PCC_PWP031826"
    assert float(pp0197["diameter_mm"]) == 180.0


def test_reduction_declares_unchanged_scientific_behaviour(metadata):
    reduction = metadata["reduction"]
    assert reduction["scientific_behaviour_changed"] is False
    assert reduction["target_nodes"] == TARGET_NODES
    assert reduction["seed"] == 20260606
    assert reduction["resolved_target_pipes"] == TARGET_PIPES
    assert metadata["experimental_stage"]["redesigned"] is False
    for forbidden in (
        "degree-2 contraction",
        "series resistance equivalence",
        "dead-end pruning",
        "parallel-aware parent hydraulics",
        "heuristic skeletonisation",
        "sensor re-optimisation",
        "demand redistribution",
        "new leak-candidate selection",
        "sensitivity matrices",
        "inverse estimators",
    ):
        assert forbidden in metadata["not_implemented_here"]


def test_historical_comparison_is_descriptive_only(metadata):
    comparison = metadata["historical_baseline_comparison"]
    if not comparison.get("available"):
        pytest.skip("historical baseline is not present")
    assert comparison["nodes"] == {"historical": 45, "controlled": 45}
    assert "documentation only" in comparison["caveat"]
    assert "no geometric matching" in comparison["caveat"]
    # The comparison must not be used to define roles.
    roles = _csv(EXPERIMENT_DIR, "parent_experimental_roles.csv")
    assert (
        roles["role_provenance"] == "controlled_map_reduced_arm_via_carried_parent_ids"
    ).all()


@pytest.mark.skipif(not HISTORICAL_DIR.exists(), reason="historical baseline is not present")
def test_historical_baseline_is_a_separate_untouched_arm():
    historical = _json(HISTORICAL_DIR, "metadata.json")
    # The historical package predates the network_design metadata field and has
    # never been regenerated; that absence is itself evidence it is untouched.
    assert "network_design" not in historical
    # It must not have acquired any parent-arm provenance either.
    assert "parent_dataset_id" not in historical
    assert "arm" not in historical
    assert "source_snapshot" not in historical
    controlled = _json(MAP_REDUCED_DIR, "metadata.json")
    assert controlled["dataset_id"] != historical.get("dataset_id")
    historical_nodes = _csv(HISTORICAL_DIR, "nodes.csv")
    assert "parent_node_id" not in historical_nodes.columns


def test_manifests_cover_every_generated_file():
    for directory in (MAP_REDUCED_DIR, EXPERIMENT_DIR):
        manifest = _json(directory, "MANIFEST.json")
        generated = {
            path.name
            for path in directory.iterdir()
            if path.is_file() and path.name not in {"MANIFEST.json", "README.md"}
        }
        assert set(manifest["files"]) == generated, directory.name


@pytest.mark.skipif(not PARENT_DIR.exists(), reason="canonical parent is not present")
def test_rebuild_from_the_canonical_parent_reproduces_the_crosswalks(
    node_crosswalk, edge_crosswalk
):
    """Slow: rebuilds the controlled arm and compares the parent crosswalks."""
    from network_design.build_map_reduced_controlled import build_payload

    payload = build_payload()
    rebuilt_nodes = payload["node_crosswalk"]
    rebuilt_edges = payload["edge_crosswalk"]

    assert list(rebuilt_nodes["map_reduced_node_index"]) == list(
        node_crosswalk["map_reduced_node_index"]
    )
    assert list(rebuilt_nodes["parent_node_id"]) == list(node_crosswalk["parent_node_id"])
    assert list(rebuilt_edges["pipe_id"]) == list(edge_crosswalk["pipe_id"])
    assert list(rebuilt_edges["parent_path_pipe_ids"]) == list(
        edge_crosswalk["parent_path_pipe_ids"]
    )
    assert payload["path_problems"] == []
