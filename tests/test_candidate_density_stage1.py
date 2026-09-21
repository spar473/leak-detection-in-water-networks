from types import SimpleNamespace

import pytest
from representation_study.candidate_density.chains import build_chains, chain_gate
from representation_study.candidate_density.config import CD_CONFIG, canonical_pool
from representation_study.candidate_density.gates import (
    addendum_02_gate,
    addendum_gate,
    predeclaration_gate,
)
from representation_study.candidate_density.selection import select_from_records
from representation_study.candidate_density.stage1 import JsonlWriter
from representation_study.config import CONFIG
from representation_study.gates import GateFailure


def fake_context():
    remaining = [f"PN{number:04d}" for number in range(1, 400)]
    available = [CD_CONFIG.source_id, *CONFIG.candidate_ids]
    available.extend(node_id for node_id in remaining if node_id not in available)
    available = available[:179]
    return SimpleNamespace(arm_indices={CD_CONFIG.arm: {node_id: index for index, node_id in enumerate(available)}})


def record(node_id, *, score=0.0, relative=1.0, verified=0.0):
    return {
        "node_id": node_id,
        "objective": relative,
        "q_hat": 0.1,
        "relative_residual": relative,
        "score": score,
        "hydraulically_acceptable": True,
        "verified_residual": verified,
    }


def test_predeclaration_hash_is_pinned():
    assert predeclaration_gate() == CD_CONFIG.predeclaration_sha256


def test_addendum_01_hash_is_pinned():
    assert addendum_gate() == CD_CONFIG.addendum_01_sha256


def test_addendum_02_hash_is_pinned():
    assert addendum_02_gate() == CD_CONFIG.addendum_02_sha256


def test_canonical_pool_uses_truth_prefix_then_sorted_remainder():
    pool = canonical_pool(fake_context())
    assert pool[:9] == CONFIG.candidate_ids
    assert len(pool) == 178
    assert len(pool[9:]) == 169
    assert list(pool[9:]) == sorted(pool[9:])
    assert CD_CONFIG.source_id not in pool


def test_chains_are_deterministic_nested_ordered_subsequences():
    context = fake_context()
    canonical = canonical_pool(context)
    first, permutations_first = build_chains(context)
    second, permutations_second = build_chains(context)
    assert first == second
    assert permutations_first == permutations_second
    gate = chain_gate(first, canonical)
    assert gate["chains"] == 50
    assert gate["ordered_subsequence_checked"]
    positions = {node_id: index for index, node_id in enumerate(canonical)}
    for pools in first.values():
        for pool in pools.values():
            observed = [positions[node_id] for node_id in pool]
            assert observed == sorted(observed)


def test_selection_replays_stored_records_without_refitting():
    ids = ("PN0001", "PN0002", "PN0003")
    linear = [record(ids[0], score=0.1), record(ids[1], score=0.9), record(ids[2], score=0.2)]
    selected_linear = select_from_records(
        linear,
        ids,
        estimator="linear_nearest_signature",
        tie_priority_key=123,
        true_node_id=ids[1],
    )
    assert selected_linear.winner_node_id == ids[1]
    assert selected_linear.true_location_rank == 1

    nonlinear = [record(ids[0], relative=0.2), record(ids[1], relative=0.1), record(ids[2], relative=0.3)]
    selected_nonlinear = select_from_records(
        nonlinear,
        ids,
        estimator="nonlinear_one_sparse",
        trial_keys=(114, 0, 0),
        continuity_scale=1.0,
        true_node_id=ids[1],
    )
    assert selected_nonlinear.winner_node_id == ids[1]
    assert selected_nonlinear.gate_passed


def test_jsonl_writer_resumes_and_rejects_duplicates(tmp_path):
    path = tmp_path / "records.jsonl"
    row = {"trial_key": ["case", 0.1, 0, "linear"], "candidate_records": []}
    with JsonlWriter(path) as writer:
        writer.append(row)
        with pytest.raises(GateFailure, match="jsonl_duplicate"):
            writer.append(row)
    with JsonlWriter(path) as resumed:
        assert tuple(row["trial_key"]) in resumed.keys
        assert len(resumed.rows) == 1
