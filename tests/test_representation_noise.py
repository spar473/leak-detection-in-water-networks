import numpy as np
import pytest
from representation_study.arms import Case
from representation_study.config import CONFIG
from representation_study.gates import GateFailure
from representation_study.noise import NoiseBank

from tests.public_snapshot import requires_packed_noise_package

pytestmark = requires_packed_noise_package()


@pytest.fixture(scope="module")
def bank():
    return NoiseBank()


def test_continuity_covers_every_old_exploratory_row(bank):
    assert bank.continuity["rows_checked"] == 1944
    assert bank.continuity["unique_observations"] == 972
    assert bank.continuity["maximum_relative_error"] <= CONFIG.continuity_rtol
    assert bank.continuity["classification"] == "matches_packed_package"


def test_all_small_magnitude_noise_is_paired_and_order_independent(bank):
    for state in CONFIG.states:
        for index, location in enumerate(CONFIG.candidate_ids):
            small = Case(state, state, location, index, 0.01, index * 3)
            retained = Case(state, state, location, index, 0.05, index * 3)
            conditions = [(0.0, -1)] + [(s, r) for s in CONFIG.noise_mm[1:] for r in range(CONFIG.replicates)]
            original = {(s, r): bank.vector(small, s, r) for s, r in conditions}
            for sigma, replicate in reversed(conditions):
                assert np.array_equal(original[sigma, replicate], bank.vector(retained, sigma, replicate))
                assert np.array_equal(original[sigma, replicate], bank.vector(small, sigma, replicate))


def test_checksum_mismatch_rejected(bank, tmp_path):
    path = tmp_path / "noise.npy"
    path.write_bytes(b"corrupt")
    with pytest.raises(GateFailure, match="noise_checksum"):
        bank._verify(path, "0" * 64)


def test_replicates_not_silently_extended(bank):
    case = Case(195, 195, CONFIG.candidate_ids[0], 0, 0.05, 0)
    with pytest.raises(GateFailure, match="noise_replicate"):
        bank.vector(case, 0.1, 3)
