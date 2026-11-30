import json

import numpy as np
from network_design import localisation_validation as lv
from representation_study.arms import Case
from representation_study.build_e5_1f_linear import (
    study_cases,
    validate_noise_mapping,
)
from representation_study.build_e5_1f_nonlinear import summarize_rows
from representation_study.config import CONFIG, ROOT
from representation_study.estimators import linear_priorities, linear_priority_key
from representation_study.noise import NoiseBank

from tests.public_snapshot import requires_packed_noise_package


def test_reported_linear_key_reconstructs_production_priorities():
    case = Case(114, 114, CONFIG.candidate_ids[2], 2, 0.10, 8)
    key = linear_priority_key(case, CONFIG.retained_noise_mm, 1)
    expected = lv.tie_priorities(key, len(CONFIG.candidate_ids), CONFIG.linear_tie_seed)
    actual = linear_priorities(
        case, CONFIG.retained_noise_mm, 1, len(CONFIG.candidate_ids)
    )
    assert key.shape == (1,)
    assert np.array_equal(actual, expected)


@requires_packed_noise_package()
def test_e5_noise_bank_maps_to_declared_grid():
    bank = NoiseBank()
    report = validate_noise_mapping(bank, study_cases(bank.state_ids))
    assert report["shape"] == [336, 30, 27, 12]
    assert report["unique_retained_trial_mappings"] == 243
    assert report["sha256"] == (
        "819943fda9cfd29390c4655b35cf8a72794de7f2077f9744e0cf0c32386ddcf6"
    )


def test_nonlinear_summary_rename_changes_only_the_field_name():
    source_dir = ROOT / "results/representation/e5_20260915/1F_nonlinear"
    rows = [
        json.loads(line)
        for line in (source_dir / "k610_trials.jsonl")
        .read_text(encoding="utf-8")
        .splitlines()
        if line.strip()
    ]
    regenerated = summarize_rows(rows, target=179, k=610)
    retained = json.loads(
        (source_dir / "1F_nonlinear_summary.json").read_text(encoding="utf-8")
    )["rungs"][0]
    old_value = retained.pop("mean_wall_clock_completed_seconds")
    new_value = regenerated.pop("mean_estimator_internal_seconds_completed")
    assert new_value == old_value
    assert regenerated == retained
