"""Candidate-density Stage 2 Part A: the authorised gate change and the runner.

The one behaviour change Stage 2 carries is that a winning fit which fails its
strict hydraulic re-solve is recorded instead of aborting the run. These tests
pin both sides of that switch, the row it produces, and the checkpoint contract
that lets an interrupted overnight run resume without double-counting.
"""
from __future__ import annotations

import json
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]

from representation_study.candidate_density.selection import Selection  # noqa: E402
from representation_study.candidate_density.stage1 import apply_winner_gate  # noqa: E402
from representation_study.candidate_density.stage2 import (  # noqa: E402
    EXPECTED_ROWS,
    EXPECTED_TRIALS,
    STAGE2_COLUMNS,
    STAGE2_EXTRA_COLUMNS,
    Stage2ResultWriter,
    expected_keys,
    full_conditions,
    full_tasks,
    reconcile_orphans,
    stage2_row,
    stage2_trial_key,
)
from representation_study.config import CONFIG  # noqa: E402
from representation_study.estimators import METHODS  # noqa: E402
from representation_study.gates import GateFailure  # noqa: E402
from representation_study.results import COLUMNS  # noqa: E402

GATE = "winning_fit_hydraulics"


def make_selection(*, passed: bool, winner: str = "PN0123") -> Selection:
    return Selection(
        winner_node_id=winner,
        winner_position=0,
        order_node_ids=[winner, "PN0456"],
        tie_set_node_ids=[winner],
        q_hat=0.004,
        objective=1.5e-6,
        true_location_rank=2,
        gate_passed=passed,
        gate_relative_residual=1.0 if not passed else 1e-14,
    )


class FakeResult:
    """A trial result carrying Stage 1's exact columns, nothing more."""

    def __init__(self, **overrides):
        row = dict.fromkeys(COLUMNS, "")
        row.update(
            experiment="candidate_density_p178_pilot",
            predicted_parent_node_id="PN0123",
            exact_location_correct=True,
            within_1_hop_correct=True,
            top3_correct=True,
            graph_distance_hops=3.0,
            graph_distance_m=241.5,
        )
        row.update(overrides)
        self._row = row

    def as_dict(self):
        return dict(self._row)


def payload_with(winner: str, verified_residual):
    return {
        "candidate_records": [
            {"node_id": "PN0456", "verified_residual": 0.0},
            {"node_id": winner, "verified_residual": verified_residual},
        ]
    }


# --------------------------------------------------------------------------
# the authorised change
# --------------------------------------------------------------------------
def test_winner_gate_raises_by_default():
    """Stage 1's behaviour is untouched: a failed winner still aborts."""
    with pytest.raises(GateFailure) as failure:
        apply_winner_gate(make_selection(passed=False), GATE, case_id="C1", estimator=METHODS[1])
    assert failure.value.gate == GATE


def test_winner_gate_raises_when_mode_requested_explicitly():
    with pytest.raises(GateFailure):
        apply_winner_gate(
            make_selection(passed=False), GATE, on_winner_gate_failure="raise", case_id="C1"
        )


def test_winner_gate_rejects_an_unknown_mode():
    with pytest.raises(GateFailure) as failure:
        apply_winner_gate(
            make_selection(passed=True), GATE, on_winner_gate_failure="ignore"
        )
    assert failure.value.gate == "winner_gate_mode"


def test_winner_gate_records_the_failure_and_the_run_continues():
    """Under 'record' a failed winner yields a disposition, never an exception."""
    selections = [
        make_selection(passed=True, winner="PN0001"),
        make_selection(passed=False, winner="PN0002"),
        make_selection(passed=True, winner="PN0003"),
    ]
    dispositions = [
        apply_winner_gate(selection, GATE, on_winner_gate_failure="record", case_id="C1")
        for selection in selections
    ]
    assert dispositions == ["ok", "winning_fit_gate_failed", "ok"]


def test_recorded_failure_row_carries_the_declared_fields():
    selection = make_selection(passed=False, winner="PN0002")
    row = stage2_row(
        FakeResult(),
        selection,
        payload_with("PN0002", 0.42),
        "winning_fit_gate_failed",
    )
    assert row["disposition"] == "winning_fit_gate_failed"
    assert row["gate_failed_winner_id"] == "PN0002"
    assert row["gate_failed_verified_residual"] == 0.42
    assert row["gate_failed_relative_residual"] == selection.gate_relative_residual
    assert row["predicted_parent_node_id"] == ""
    assert row["exact_location_correct"] is False
    assert row["within_1_hop_correct"] is False
    assert row["top3_correct"] is False
    # A distance to a rejected winner is not a prediction error, so it is not
    # left behind for the Part B distance medians to pick up.
    assert row["graph_distance_hops"] == ""
    assert row["graph_distance_m"] == ""
    assert row["experiment"] == "candidate_density_p178_full"


def test_ok_row_keeps_every_stage1_value():
    row = stage2_row(
        FakeResult(), make_selection(passed=True), payload_with("PN0123", 0.0), "ok"
    )
    assert row["disposition"] == "ok"
    assert row["gate_failed_winner_id"] == ""
    assert row["gate_failed_verified_residual"] == ""
    assert row["predicted_parent_node_id"] == "PN0123"
    assert row["exact_location_correct"] is True
    assert row["graph_distance_m"] == 241.5


def test_stage2_schema_extends_stage1_without_reordering_it():
    assert STAGE2_COLUMNS[: len(COLUMNS)] == COLUMNS
    assert STAGE2_COLUMNS[len(COLUMNS):] == STAGE2_EXTRA_COLUMNS
    assert "disposition" not in COLUMNS


# --------------------------------------------------------------------------
# the declared grid
# --------------------------------------------------------------------------
def test_full_grid_is_the_declared_1728_trials():
    conditions = full_conditions()
    assert len(conditions) == 16
    assert conditions[0] == (0.0, -1)
    assert sorted({sigma for sigma, _ in conditions[1:]}) == sorted(
        s for s in CONFIG.noise_mm if s > 0
    )
    from representation_study.arms import study_context

    tasks = full_tasks(study_context())
    assert len(tasks) == EXPECTED_TRIALS
    keys = expected_keys(tasks)
    assert len(keys) == EXPECTED_ROWS == EXPECTED_TRIALS * len(METHODS)


# --------------------------------------------------------------------------
# the checkpoint contract
# --------------------------------------------------------------------------
def complete_row(case_id: str, estimator: str, disposition: str = "ok") -> dict:
    row = dict.fromkeys(STAGE2_COLUMNS, "")
    row.update(
        case_id=case_id,
        sigma_mm=0.0,
        replicate=-1,
        estimator=estimator,
        disposition=disposition,
    )
    return row


def test_result_writer_is_durable_and_rejects_duplicates(tmp_path):
    path = tmp_path / "case_results.csv"
    with Stage2ResultWriter(path) as writer:
        writer.append(complete_row("C1", METHODS[0]))
        writer.append(complete_row("C1", METHODS[1], "winning_fit_gate_failed"))
        with pytest.raises(GateFailure) as failure:
            writer.append(complete_row("C1", METHODS[0]))
        assert failure.value.gate == "case_results_duplicate"
    assert not path.with_suffix(".lock").exists()

    # Reopening recovers the committed keys, which is what resume reads.
    with Stage2ResultWriter(path) as reopened:
        assert reopened.keys == {
            ("C1", 0.0, -1, METHODS[0]),
            ("C1", 0.0, -1, METHODS[1]),
        }
        assert sum(1 for row in reopened.rows if row["disposition"] != "ok") == 1


def test_result_writer_rejects_a_foreign_schema(tmp_path):
    path = tmp_path / "case_results.csv"
    with Stage2ResultWriter(path) as writer:
        row = complete_row("C1", METHODS[0])
        row.pop("disposition")
        with pytest.raises(GateFailure) as failure:
            writer.append(row)
        assert failure.value.gate == "case_results_schema"


def test_result_writer_refuses_a_second_concurrent_writer(tmp_path):
    path = tmp_path / "case_results.csv"
    with Stage2ResultWriter(path):
        with pytest.raises(RuntimeError, match="already exists"):
            Stage2ResultWriter(path)


def test_orphan_records_are_dropped_and_recorded(tmp_path):
    """Records without a committed trial row are interrupted work, not results."""
    jsonl = tmp_path / "candidate_records.jsonl"
    committed_key = ["C1", 0.0, -1, METHODS[0]]
    orphan_key = ["C1", 0.0, -1, METHODS[1]]
    truncated_key = ["C2", 0.0, -1, METHODS[0]]
    # The last line is cut mid-write, as a killed process leaves it.
    half_written = json.dumps({"trial_key": truncated_key, "candidate_records": []})[:40]
    lines = [
        json.dumps({"trial_key": committed_key, "candidate_records": []}) + "\n",
        json.dumps({"trial_key": orphan_key, "candidate_records": []}) + "\n",
        half_written,
    ]
    jsonl.write_text("".join(lines), encoding="utf-8")

    event = reconcile_orphans(jsonl, {tuple(committed_key)}, tmp_path)

    assert event["kept_rows"] == 1
    assert event["dropped_keys"] == [orphan_key]
    assert event["dropped_truncated_line"] is True
    remaining = [json.loads(line) for line in jsonl.read_text(encoding="utf-8").splitlines()]
    assert [row["trial_key"] for row in remaining] == [committed_key]
    history = json.loads((tmp_path / "orphans_dropped.json").read_text(encoding="utf-8"))
    assert history["events"][-1]["dropped_keys"] == [orphan_key]


def test_reconcile_keeps_a_fully_committed_file_untouched(tmp_path):
    jsonl = tmp_path / "candidate_records.jsonl"
    keys = [["C1", 0.0, -1, METHODS[0]], ["C1", 0.0, -1, METHODS[1]]]
    jsonl.write_text(
        "".join(json.dumps({"trial_key": key}) + "\n" for key in keys), encoding="utf-8"
    )
    before = jsonl.read_bytes()

    event = reconcile_orphans(jsonl, {tuple(key) for key in keys}, tmp_path)

    assert event["kept_rows"] == 2
    assert event["dropped_keys"] == []
    assert jsonl.read_bytes() == before


def test_reconcile_rejects_duplicate_keys_on_startup(tmp_path):
    jsonl = tmp_path / "candidate_records.jsonl"
    key = ["C1", 0.0, -1, METHODS[0]]
    jsonl.write_text(
        json.dumps({"trial_key": key}) + "\n" + json.dumps({"trial_key": key}) + "\n",
        encoding="utf-8",
    )
    with pytest.raises(GateFailure) as failure:
        reconcile_orphans(jsonl, {tuple(key)}, tmp_path)
    assert failure.value.gate == "candidate_records_duplicate_startup"


def test_trial_key_matches_the_jsonl_key_shape():
    row = complete_row("C7", METHODS[1])
    assert stage2_trial_key(row) == ("C7", 0.0, -1, METHODS[1])
