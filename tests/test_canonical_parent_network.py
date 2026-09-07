"""Contract tests for the canonical parent network (Option B network redesign).

These protect the parent's scientific claims rather than its implementation:

* the frozen raw-GIS snapshot still matches its recorded bytes;
* the parent still reproduces the canonical generator's raw statistics;
* parent identities are unique, stable and independent of reduced numbering;
* every source record is accounted for, retained or excluded with a reason;
* the source/boundary node is protected despite having degree 1;
* no demand/sensor/leak-candidate design has crept in;
* no hydraulic reduction has crept in.

The package is a checked-in generated artifact, so the fast tests read it
directly. The slow rebuild-from-source test is skipped unless the snapshot is
present, and is the one that proves deterministic regeneration.
"""

from __future__ import annotations

import json
from pathlib import Path

import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
PARENT_DIR = ROOT / "data" / "network_design" / "titahi_bay_gloaming_hill" / "parent"
SNAPSHOT_DIR = (
    ROOT / "data" / "previous_generated" / "map_backed_titahi_bay_20260613" / "raw_gis"
)

# Canonical raw statistics recorded in the checked-in n45/s12 baseline metadata.
CANONICAL_RAW_NODES = 4547
CANONICAL_RAW_EDGES = 2710
CANONICAL_PARENT_NODES = 770
CANONICAL_PARENT_PIPES = 869
CANONICAL_RAW_LINE_PART_RECORDS = 3158

pytestmark = pytest.mark.skipif(
    not PARENT_DIR.exists(), reason="canonical parent package has not been generated"
)


def _json(name: str) -> dict:
    return json.loads((PARENT_DIR / name).read_text(encoding="utf-8"))


def _csv(name: str) -> pd.DataFrame:
    return pd.read_csv(PARENT_DIR / name)


@pytest.fixture(scope="module")
def metadata() -> dict:
    return _json("metadata.json")


@pytest.fixture(scope="module")
def statistics() -> dict:
    return _json("network_statistics.json")


@pytest.fixture(scope="module")
def nodes() -> pd.DataFrame:
    return _csv("parent_nodes.csv")


@pytest.fixture(scope="module")
def pipes() -> pd.DataFrame:
    return _csv("parent_pipes.csv")


def test_package_declares_its_frozen_source_snapshot(metadata):
    snapshot = metadata["source_snapshot"]
    assert snapshot["source_snapshot_id"] == "map_backed_titahi_bay_20260613"
    assert snapshot["all_files_match_expected"] is True
    assert set(snapshot["files"]) == {
        "water_fittings_nodes.geojson",
        "water_hydrants.geojson",
        "water_pipes.geojson",
        "water_reservoirs_tanks.geojson",
        "water_valves.geojson",
    }
    for record in snapshot["files"].values():
        assert record["matches_expected"] is True


@pytest.mark.skipif(not SNAPSHOT_DIR.exists(), reason="frozen GIS snapshot is not present")
def test_frozen_snapshot_still_matches_its_recorded_bytes():
    from network_design import source_snapshot as ss

    block = ss.verify_snapshot(SNAPSHOT_DIR, strict=False)
    assert block["all_files_match_expected"], block["problems"]


def test_parent_reproduces_the_canonical_generator_raw_statistics(metadata, statistics):
    reconciliation = metadata["record_reconciliation"]
    assert reconciliation["raw_graph_nodes"] == CANONICAL_RAW_NODES
    assert reconciliation["raw_graph_edges"] == CANONICAL_RAW_EDGES
    assert statistics["nodes"] == CANONICAL_PARENT_NODES
    assert statistics["pipes"] == CANONICAL_PARENT_PIPES
    assert statistics["attribute_sources_all_retained_source_records"] == {
        "length_m": {"real": 2732, "computed": 0},
        "diameter_mm": {"real": 2718, "imputed": 14},
        "material": {"real": 2125, "imputed": 607},
        "install_year": {"real": 1068, "imputed": 1664},
        "geometry": {"real": 2732, "imputed": 0},
    }


def test_parent_identities_are_unique_and_independent_of_reduced_numbering(nodes, pipes):
    assert nodes["parent_node_id"].is_unique
    assert pipes["parent_pipe_id"].is_unique
    assert nodes["coordinate_key"].is_unique
    assert list(nodes["parent_node_id"])[:2] == ["PN0000", "PN0001"]
    assert list(pipes["parent_pipe_id"])[:2] == ["PP0001", "PP0002"]
    # Parent IDs must not be the Wellington Water asset IDs.
    assert "source_asset_id" in nodes.columns
    assert "representative_source_asset_id" in pipes.columns
    assert not set(nodes["parent_node_id"]) & set(nodes["source_asset_id"].fillna(""))


def test_every_pipe_references_valid_parent_nodes(nodes, pipes):
    valid = set(nodes["parent_node_id"])
    assert set(pipes["from_parent_node_id"]) <= valid
    assert set(pipes["to_parent_node_id"]) <= valid
    assert (pipes["from_node_index"] != pipes["to_node_index"]).all()
    assert (pipes["length_m"] > 0).all()
    assert (pipes["diameter_mm"] > 0).all()


def test_source_record_provenance_is_resolvable(pipes):
    records = _csv("parent_pipe_source_records.csv")
    assert set(records["parent_pipe_id"]) == set(pipes["parent_pipe_id"])
    assert records["source_asset_id"].notna().all()
    representatives = records.groupby("parent_pipe_id")["is_hydraulic_representative"].sum()
    assert (representatives == 1).all()


def test_cleaning_exclusions_reconcile_with_the_source_record_count(metadata):
    reconciliation = metadata["record_reconciliation"]
    excluded = _csv("excluded_source_records.csv")
    mapped = reconciliation["records_mapped_into_parent"]
    assert reconciliation["raw_line_part_records"] == CANONICAL_RAW_LINE_PART_RECORDS
    assert mapped + len(excluded) == CANONICAL_RAW_LINE_PART_RECORDS
    assert reconciliation["reconciles"] is True
    # Nothing may be excluded without a reason or without its geometry.
    assert (excluded["exclusion_reason"].astype(str) != "").all()
    assert excluded["geometry_lonlat"].notna().all()
    assert set(excluded["exclusion_reason"]) == {
        "snapped_self_loop_within_snap_tolerance",
        "outside_selected_study_component",
    }


def test_parallel_records_are_retained_not_dropped(metadata, pipes):
    audit = _csv("parallel_record_audit.csv")
    summary = metadata["parallel_record_audit"]
    assert len(audit) == summary["endpoint_pairs_with_multiple_source_records"]
    assert bool(audit["all_records_retained"].all())
    # No pair in this snapshot is a byte/geometry duplicate, so none may be
    # silently collapsed.
    assert summary["byte_or_geometry_duplicates_found"] == 0
    in_parent = audit[audit["in_canonical_parent"]]
    assert len(in_parent) == int(pipes["is_parallel_bundle"].sum())
    assert int(pipes["parallel_record_count"].sum()) == len(pipes[pipes["is_parallel_bundle"]])


def test_source_boundary_node_is_present_and_protected_despite_degree_one(nodes, metadata):
    roles = _csv("parent_node_roles.csv")
    source = nodes[nodes["is_source_boundary"]]
    assert len(source) == 1
    assert source.iloc[0]["parent_node_id"] == "PN0000"
    assert source.iloc[0]["source_asset_id"] == "PCC_PWRS261"
    assert int(source.iloc[0]["degree"]) == 1

    source_role = roles[roles["parent_node_id"] == "PN0000"].iloc[0]
    assert bool(source_role["is_protected"]) is True
    assert str(source_role["protected_reason"]).strip() != ""
    assert metadata["protected_roles"]["source_boundary"]["protected"] is True


def test_no_node_is_yet_declared_exact_reduction_eligible():
    roles = _csv("parent_node_roles.csv")
    assert (
        roles["hydraulic_reduction_eligibility"]
        == "undetermined_parent_roles_not_yet_defined"
    ).all()
    # Topological diagnostics are allowed; hydraulic eligibility is not.
    assert set(roles["topological_class"]) <= {
        "terminal_degree_1",
        "series_degree_2",
        "junction_degree_3_plus",
    }
    # Only the source/boundary node is protected so far.
    assert int(roles["is_protected"].sum()) == 1


def test_parent_invents_no_demands_sensors_or_leak_candidates(nodes, metadata):
    network = _json("parent_network.json")
    assert network["demands"] is None
    assert network["sensor_nodes"] is None
    assert network["leak_candidates"] is None
    assert network["is_solver_ready"] is False
    # A zero-demand placeholder would be just as wrong as an invented one.
    assert not [c for c in nodes.columns if "demand" in c.lower()]
    assert set(metadata["not_yet_designed"]) >= {
        "parent_demands",
        "parent_sensors",
        "parent_leak_candidates",
    }
    for node in network["nodes"]:
        assert "demand" not in node


def test_no_hydraulic_reduction_has_been_applied(statistics, pipes):
    # A reduction would collapse nodes; the parent must still be the full
    # 770/869 study component with its degree-2 chains intact.
    assert statistics["degree_2_nodes"] == 350
    assert statistics["independent_loops"] == 100
    assert len(pipes) == CANONICAL_PARENT_PIPES
    # Aggregated map-reduced pipes carry these markers; the parent must not.
    assert "aggregated_asset_ids" not in pipes.columns
    assert not pipes["length_source"].astype(str).str.contains("aggregated").any()


def test_component_selection_verdict_is_recorded_with_evidence(metadata):
    selection = metadata["component_selection"]
    verdict = selection["selection_verdict"]
    assert verdict["verdict"] in {"A", "B", "C"}
    assert selection["total_components"] == 1939
    assert selection["study_component_nodes"] == CANONICAL_PARENT_NODES
    assert selection["discarded_nodes"] == 3777
    audit = _csv("component_audit.csv")
    assert len(audit) == selection["total_components"]
    assert int(audit.loc[audit["component_rank"] == 0, "node_count"].iloc[0]) == 770
    # Both reservoir assets must be located, whichever component holds them.
    assert len(selection["reservoir_assets"]) == 2


def test_validation_summary_passed_every_check():
    validation = _json("validation_summary.json")
    assert validation["all_checks_passed"] is True
    assert validation["checks_failed"] == []
    assert validation["checks_run"] >= 20
    determinism = validation.get("deterministic_regeneration")
    assert determinism is not None, "package was not built with --determinism-check"
    assert determinism["identical"] is True
    assert determinism["parent_node_ids_identical"] is True
    assert determinism["parent_pipe_ids_identical"] is True


def test_manifest_covers_every_generated_file():
    manifest = _json("MANIFEST.json")
    generated = {
        path.name
        for path in PARENT_DIR.iterdir()
        if path.is_file() and path.name not in {"MANIFEST.json", "DATASET_CARD.md"}
    }
    assert set(manifest["files"]) == generated


def test_parent_stays_loadable_by_the_unchanged_map_reduction_algorithm(nodes, pipes):
    """The controlled map_reduced comparator must be producible without code change.

    This asserts the loading contract only. It deliberately does NOT run the
    reduction: generating the comparator is a later task.
    """
    import networkx as nx

    from network_design.parent_graph import (
        MAP_REDUCTION_EDGE_ATTRIBUTES,
        MAP_REDUCTION_NODE_ATTRIBUTES,
        load_parent_graph,
    )

    graph = load_parent_graph(PARENT_DIR)
    assert graph.number_of_nodes() == len(nodes)
    assert graph.number_of_edges() == len(pipes)
    assert nx.is_connected(graph)
    # The reduction algorithm assumes the source is node 0.
    assert 0 in graph
    assert graph.nodes[0]["parent_node_id"] == "PN0000"
    assert graph.nodes[0]["source_asset_id"] == "PCC_PWRS261"

    for attribute in MAP_REDUCTION_NODE_ATTRIBUTES:
        assert all(attribute in data for _, data in graph.nodes(data=True)), attribute
    for attribute in MAP_REDUCTION_EDGE_ATTRIBUTES:
        assert all(attribute in data for _, _, data in graph.edges(data=True)), attribute
    assert all(float(data["length"]) > 0 for _, _, data in graph.edges(data=True))
    assert all(len(data["geometry"]) >= 2 for _, _, data in graph.edges(data=True))


@pytest.mark.skipif(not SNAPSHOT_DIR.exists(), reason="frozen GIS snapshot is not present")
def test_rebuild_from_frozen_source_reproduces_the_checked_in_identities(nodes, pipes):
    """Slow: rebuilds the parent from the frozen snapshot and compares identities."""
    from network_design.build_parent_network import build_parent_payload

    payload = build_parent_payload()
    assert list(payload["nodes_df"]["parent_node_id"]) == list(nodes["parent_node_id"])
    assert list(payload["pipes_df"]["parent_pipe_id"]) == list(pipes["parent_pipe_id"])
    assert list(payload["nodes_df"]["coordinate_key"]) == list(nodes["coordinate_key"])
    assert payload["nodes_df"]["source_asset_id"].iloc[0] == "PCC_PWRS261"
