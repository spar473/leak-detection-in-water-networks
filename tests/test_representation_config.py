import re
from dataclasses import FrozenInstanceError

import pytest
from network_design.build_localisation_validation import SCORE_CONFIG, STUDY_SEED, TIEBREAK_SEED
from network_design.build_sensitivity_validation import EPSILON, FD_METHOD
from representation_study.config import CONFIG, PREDECLARATION, verify_predeclaration
from representation_study.gates import GateFailure
from research_pipeline.nonlinear_estimation import NONLINEAR_TIE_TOLERANCE
from research_pipeline.packed_comparison import RUN_SEED


def test_config_against_frozen_declaration_and_authorities():
    # The complete byte checksum prevents a changed declaration silently being
    # accepted by these selected semantic checks. Values come from its clauses.
    verify_predeclaration()
    text = PREDECLARATION.read_text(encoding="utf-8")
    sensors = re.search(r"12 sensors, identical across all arms: (.+)\.", text)[1]
    assert tuple(sensors.split()) == CONFIG.sensor_ids
    assert tuple(map(int, re.search(r"\| States \| ([\d, ]+) \|", text)[1].split(","))) == CONFIG.states
    assert tuple(map(float, re.search(r"state total consumption\) \| ([\d., ]+) \|", text)[1].split(","))) == CONFIG.retained_magnitudes
    assert tuple(map(float, re.search(r"σ ∈ \{([^}]+)\}", text)[1].split(","))) == CONFIG.noise_mm
    assert int(re.search(r"R = (\d+), giving", text)[1]) == CONFIG.replicates
    assert float(re.search(r"0 ≤ q ≤ ([\d.]+)", text)[1]) == CONFIG.max_magnitude_fraction
    assert CONFIG.linear_noise_sd == SCORE_CONFIG.noise_sd == float(re.search(r"noise_sd = ([\de-]+)", text)[1])
    assert CONFIG.study_seed == STUDY_SEED == int(re.search(r"Study: (\d+)", text)[1])
    assert CONFIG.linear_tie_seed == TIEBREAK_SEED == int(re.search(r"Linear tie priorities: (\d+)", text)[1])
    assert CONFIG.packed_seed == RUN_SEED == int(re.search(r"nonlinear tie draws: (\d+)", text)[1])
    assert CONFIG.operational.tolerance == 1e-6 and CONFIG.operational.root_tolerance == 1e-12
    assert CONFIG.verification.tolerance == 1e-8 and CONFIG.verification.root_tolerance == 1e-14
    assert CONFIG.epsilon == EPSILON and CONFIG.finite_difference_method == FD_METHOD
    assert CONFIG.nonlinear_tie_tolerance == NONLINEAR_TIE_TOLERANCE == 1e-9
    assert CONFIG.e1_magnitude_error == 1e-6 and CONFIG.precision_factor == 1000
    assert CONFIG.magnitudes == (0.01, *CONFIG.retained_magnitudes)
    assert CONFIG.toy_candidates == (1, 2, 3, 4) and CONFIG.toy_magnitudes == CONFIG.retained_magnitudes
    assert CONFIG.bootstrap_resamples == 10000 and CONFIG.equivalence_margin == 0.05
    with pytest.raises(FrozenInstanceError):
        CONFIG.replicates = 10


def test_changed_declaration_rejected(tmp_path):
    path = tmp_path / "declaration.txt"
    path.write_bytes(PREDECLARATION.read_bytes() + b"changed")
    with pytest.raises(GateFailure, match="predeclaration"):
        verify_predeclaration(path)
