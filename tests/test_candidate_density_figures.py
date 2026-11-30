"""Figure-value and evidence-contract tests for the candidate-density suite."""

from __future__ import annotations

import math
import platform

import matplotlib.colors
import numpy as np
import pytest
import scipy

from scripts.representation_study.candidate_density.figures import (
    ESTIMATORS,
    METHOD_STYLE,
    POOL_COLOURS,
    POOL_RAMP_POSITIONS,
    POOLS,
    headline,
    load_evidence,
)
from scripts.visual_reports.p4p_figure_style import P4P, P4P_SEQUENTIAL

REFERENCE = {
    "linear_nearest_signature": {
        9: (0.542, 0.1111, 197, 0.837, 1029, 6.4),
        20: (0.448, 0.0500, 447, 0.674, 899, 14.3),
        45: (0.376, 0.0222, 541, 0.565, 822, 32.3),
        90: (0.328, 0.0111, 581, 0.480, 793, 64.7),
        178: (0.288, 0.0056, 608, 0.441, 741, 128.0),
    },
    "nonlinear_one_sparse": {
        9: (0.539, 0.1111, 236, 0.842, 1058, 6.4),
        20: (0.457, 0.0500, 430, 0.697, 922, 14.3),
        45: (0.408, 0.0222, 514, 0.593, 841, 32.3),
        90: (0.377, 0.0111, 541, 0.514, 798, 64.7),
        178: (0.349, 0.0056, 548, 0.474, 747, 128.0),
    },
}


def _row(frame, estimator: str, pool: int):
    result = frame[frame["estimator"].eq(estimator) & frame["pool_size"].eq(pool)]
    assert len(result) == 1
    return result.iloc[0]


FIGURE_ENVIRONMENT = {"CPython": "3.12.10", "NumPy": "2.5.1", "SciPy": "1.18.1"}


def test_required_environment() -> None:
    current = {"CPython": platform.python_version(), "NumPy": np.__version__, "SciPy": scipy.__version__}
    differences = [f"{name} {current[name]} (figures used {version})"
                   for name, version in FIGURE_ENVIRONMENT.items() if current[name] != version]
    if differences:
        pytest.skip(
            "the candidate-density figures were produced in a separate environment; this one differs: "
            + ", ".join(differences) + ". The project test lock pins its own versions."
        )


def test_uoa_p4p_colour_contract() -> None:
    assert METHOD_STYLE == {
        "linear_nearest_signature": (P4P["navy"], "o"),
        "nonlinear_one_sparse": (P4P["blue"], "s"),
    }
    assert POOL_COLOURS == {pool: matplotlib.colors.to_hex(P4P_SEQUENTIAL(POOL_RAMP_POSITIONS[pool])) for pool in POOLS}
    assert POOL_RAMP_POSITIONS[9] == 0.50
    assert POOL_RAMP_POSITIONS[178] == 1.00


def test_evidence_shapes_and_reference_values() -> None:
    evidence = load_evidence(include_spatial=False)
    top1 = headline(evidence["top1"])
    distance = headline(evidence["distance"])
    set5 = evidence["set"][evidence["set"]["k"].eq(5)]
    sep = headline(evidence["separability"]).groupby("pool_size", as_index=False)["separability_set_size"].mean()
    assert list(sorted(top1["pool_size"].unique())) == POOLS
    assert set(top1["estimator"]) == set(ESTIMATORS)
    for estimator, pools in REFERENCE.items():
        for pool, expected in pools.items():
            top = _row(top1, estimator, pool)
            dist = _row(distance, estimator, pool)
            coverage = _row(set5, estimator, pool)
            separability = sep[sep["pool_size"].eq(pool)].iloc[0]
            assert math.isclose(top["top1_accuracy"], expected[0], abs_tol=5e-4)
            assert math.isclose(top["chance"], 1 / pool, rel_tol=0, abs_tol=1e-15)
            assert math.isclose(top["chance"], expected[1], abs_tol=5e-4)
            assert math.isclose(dist["distance_error_median_m"], expected[2], abs_tol=1.0)
            assert math.isclose(coverage["coverage"], expected[3], abs_tol=5e-4)
            assert math.isclose(coverage["burden_m"], expected[4], abs_tol=1.0)
            assert math.isclose(separability["separability_set_size"], expected[5], abs_tol=0.1)


def test_chance_is_exact_and_winner_gate_never_failed() -> None:
    evidence = load_evidence(include_spatial=False)
    for _, row in evidence["top1"].iterrows():
        assert row["chance"] == 1 / int(row["pool_size"])
    assert evidence["top1"]["winning_fit_gate_failed"].eq(0).all()
    assert evidence["distance"]["winning_fit_gate_failed"].eq(0).all()
    assert evidence["magnitude"]["winning_fit_gate_failed"].eq(0).all()
    assert evidence["set"]["winning_fit_gate_failed"].eq(0).all()


def test_primary_claim_matches_headline_table() -> None:
    evidence = load_evidence(include_spatial=False)
    top1 = headline(evidence["top1"])
    claim = evidence.jsons["primary"]
    for estimator in ESTIMATORS:
        p9 = _row(top1, estimator, 9)["top1_accuracy"]
        p178 = _row(top1, estimator, 178)["top1_accuracy"]
        values = claim["per_estimator"][estimator]
        assert math.isclose(p9, values["macro_top1_p9"], abs_tol=1e-15)
        assert math.isclose(p178, values["macro_top1_p178"], abs_tol=1e-15)
        assert math.isclose(p178 - p9, values["macro_difference"], abs_tol=1e-15)
        assert values["ci_high"] < -claim["equivalence_margin"]
