"""Focused checks for the 2026-09-28 report-support helpers (no retained data needed)."""
from __future__ import annotations

import numpy as np
import pandas as pd
import pytest
from representation_study.candidate_density import report_support as rs
from research_pipeline.hierarchical_bootstrap import hierarchical_bootstrap


def synthetic_trials(seed: int = 3) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    rows = []
    for state in (34, 114, 195):
        for site in range(5):
            for sigma in (0.1, 0.5):
                for replicate in range(3):
                    rows.append({"state_id": state, "case_id": f"s{state}_N{site}", "sigma_mm": sigma,
                                 "replicate": replicate, "hit": float(rng.random() < 0.4)})
    return pd.DataFrame(rows)


def test_weight_bootstrap_equals_retained_hierarchical_bootstrap():
    frame = synthetic_trials()
    check = rs.check_bootstrap_equivalence(frame, "hit")
    assert check["max_abs_difference"] < 1e-12
    direct = hierarchical_bootstrap(
        frame.assign(scenario_id=frame.case_id, replicate_id=frame.sigma_mm.astype(str) + "|" + frame.replicate.astype(str)),
        lambda f: f["hit"].mean(), n_resamples=rs.B, seed=rs.SEED)
    w = rs.weights(rs.bootstrap_indices(frame), len(frame))
    assert rs.mean_with_ci(w, frame.hit.to_numpy()) == pytest.approx(
        (direct.point_estimate, direct.ci_low, direct.ci_high), abs=1e-12)


def test_masked_ratio_uses_only_masked_rows():
    frame = synthetic_trials()
    w = rs.weights(rs.bootstrap_indices(frame), len(frame))
    mask = frame.case_id.str.endswith("N0").to_numpy(float)
    point, low, high = rs.mean_with_ci(w, frame.hit.to_numpy(), mask)
    assert point == pytest.approx(frame.loc[mask == 1, "hit"].mean())
    assert 0.0 <= low <= point <= high <= 1.0


def test_require_stops_the_run():
    with pytest.raises(rs.AssertionFailure):
        rs.require(False, "definition_changed", detail=1)


def test_source_constants_are_read_without_import():
    assert rs.source_constant(rs.INPUTS["nonlinear_estimation_source"], "RELATIVE_CONTINUITY_TOLERANCE") == 1e-9
    verification = rs.source_constant(rs.INPUTS["study_config_source"], "verification")
    assert verification == {"tolerance": 1e-8, "root_tolerance": 1e-14}
