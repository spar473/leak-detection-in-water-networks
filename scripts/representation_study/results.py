"""A single CSV owner, strict schema, durable appends and explicit resume keys."""
import csv
import os
from dataclasses import asdict, dataclass, fields
from pathlib import Path

from representation_study.gates import require


@dataclass(frozen=True)
class TrialResult:
    experiment: str
    truth_arm: str
    inversion_arm: str
    case_id: str
    state_id: int
    state_position: int
    scenario_index: int
    noise_condition: str
    noise_replicate: int
    noise_sd_mm: float
    magnitude_fraction: float
    true_parent_node_id: str
    predicted_parent_node_id: str
    method: str
    method_label: str
    true_magnitude_m3s: float
    estimated_magnitude_m3s: float
    absolute_magnitude_error_m3s: float
    relative_magnitude_error: float
    exact_location_correct: bool
    within_1_hop_correct: bool
    graph_distance_hops: float
    true_location_rank: int
    observation_norm_m: float
    runtime_seconds: float
    tie_set_size: int
    n_hydraulic_evaluations: int
    n_unacceptable_fits: int
    max_relative_continuity: float | None
    estimator: str
    sigma_mm: float
    replicate: int
    magnitude_label: str
    noise_label: str
    snr: float | None
    solver_tolerance_profile: str
    precision_ratio: float | None
    below_numerical_resolution: bool
    precision_status: str
    tie_block_ids: str
    #: JSON list of candidate IDs whose kept fit rested on an unacceptable solve.
    #: Non-blocking: a losing candidate at a zero-flow boundary optimum is an
    #: expected TRF artifact. The winning fit is separately re-verified strictly.
    unacceptable_candidate_ids: str
    #: True when the *true* leak's own candidate fit was unacceptable. A different
    #: and more serious finding than a losing candidate hitting the boundary.
    true_candidate_unacceptable: bool
    #: Fits answered by the derivative-free bounded minimiser because TRF could
    #: not terminate at a boundary optimum.
    n_bounded_fallbacks: int
    n_solver_calls_total: int
    objective: float
    graph_distance_m: float
    top3_correct: bool
    noise_sha256: str

    def as_dict(self):
        return asdict(self)


COLUMNS = tuple(f.name for f in fields(TrialResult))


def trial_key(row):
    return (row["experiment"], row["case_id"], float(row["sigma_mm"]), int(row["replicate"]), row["estimator"])


def read_rows(path):
    path = Path(path)
    if not path.exists():
        return []
    with path.open(newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        require(tuple(reader.fieldnames or ()) == COLUMNS, "csv_schema", path=str(path))
        rows = list(reader)
    require(all(None not in r and all(v is not None for v in r.values()) for r in rows), "csv_truncated", path=str(path))
    keys = [trial_key(r) for r in rows]
    require(len(keys) == len(set(keys)), "csv_duplicate", path=str(path))
    return rows


class ResultWriter:
    """Exclusive writer lock prevents two runs appending to the same results."""
    def __init__(self, path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.lock = self.path.with_suffix(".lock")
        self.lock_handle = self.lock.open("x")
        try:
            self.rows = read_rows(self.path)
            self.keys = {trial_key(r) for r in self.rows}
            self.handle = self.path.open("a", newline="", encoding="utf-8")
            self.writer = csv.DictWriter(self.handle, fieldnames=COLUMNS, lineterminator="\n")
            if self.path.stat().st_size == 0:
                self.writer.writeheader()
                self.handle.flush()
                os.fsync(self.handle.fileno())
        except BaseException:
            self.lock_handle.close()
            self.lock.unlink()
            raise

    def append(self, row):
        row = row.as_dict() if isinstance(row, TrialResult) else row
        key = trial_key(row)
        require(key not in self.keys, "csv_duplicate", key=key)
        require(set(row) == set(COLUMNS), "csv_schema", key=key)
        self.writer.writerow(row)
        self.handle.flush()
        os.fsync(self.handle.fileno())
        self.keys.add(key)
        self.rows.append(row)

    def __enter__(self):
        return self

    def __exit__(self, *args):
        self.handle.close()
        self.lock_handle.close()
        self.lock.unlink()
