"""Candidate-density Stage 2 Part B: the derivation's pure helpers.

Part B re-solves nothing, so its correctness rests on the reporting rules it
applies to stored records: the rung catalogue, macro-averaging, the chained
mean/percentile band, the survey-burden rule, and the boolean round-trip
through CSV that every point metric depends on.
"""
from __future__ import annotations

from pathlib import Path

import networkx as nx
import numpy as np
import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]

from representation_study.candidate_density.config import CD_CONFIG  # noqa: E402
from representation_study.candidate_density.derive import (  # noqa: E402
    CHAINED_SIZES,
    SINGLE_SIZES,
    ParentGeometry,
    band,
    coerce_bool,
    macro_average,
    magnitude_band,
    pool_catalog,
    ranking_key,
    summarise_over_chains,
)
from representation_study.gates import GateFailure  # noqa: E402


class FakeContext:
    """A four-node line network with known pipe lengths."""

    def __init__(self):
        graph = nx.Graph()
        graph.add_edge("PN0000", "PN0001", weight=10.0)
        graph.add_edge("PN0001", "PN0002", weight=20.0)
        graph.add_edge("PN0002", "PN0003", weight=40.0)
        self.parent_graph = graph


def test_pool_catalog_covers_every_declared_rung():
    from representation_study.arms import study_context

    catalog = pool_catalog(study_context())
    assert len(catalog) == len(SINGLE_SIZES) + len(CHAINED_SIZES) * CD_CONFIG.n_chains == 152
    sizes = {size for size, _, _ in catalog}
    assert sizes == {9, 20, 45, 90, 178}
    # The P = 9 rung is the retained truth order, which the tie rules depend on.
    p9 = [members for size, _, members in catalog if size == 9]
    assert len(p9) == 1 and tuple(p9[0]) == tuple(CD_CONFIG.truth_ids)
    # Every pool contains all nine truth locations and excludes the source.
    for size, _, members in catalog:
        assert len(members) == size
        assert set(CD_CONFIG.truth_ids).issubset(set(members))
        assert CD_CONFIG.source_id not in set(members)


def test_burden_counts_every_pipe_with_an_endpoint_in_the_set():
    geometry = ParentGeometry(FakeContext())
    # PN0001 touches the 10 m and 20 m pipes.
    assert geometry.burden_m(("PN0001",)) == pytest.approx(30.0)
    # An end node touches only its own pipe.
    assert geometry.burden_m(("PN0000",)) == pytest.approx(10.0)
    # A pipe shared by two members is charged once, not twice.
    assert geometry.burden_m(("PN0000", "PN0001")) == pytest.approx(30.0)
    # A scattered set still costs the pipes a crew would walk.
    assert geometry.burden_m(("PN0000", "PN0003")) == pytest.approx(50.0)
    assert geometry.total_length_m == pytest.approx(70.0)


def test_burden_is_order_independent_and_cached():
    geometry = ParentGeometry(FakeContext())
    first = geometry.burden_m(("PN0003", "PN0000"))
    second = geometry.burden_m(("PN0000", "PN0003"))
    assert first == second == pytest.approx(50.0)


def test_parent_distances_use_pipe_length_and_hops():
    geometry = ParentGeometry(FakeContext())
    assert geometry.distance_m("PN0000", "PN0003") == pytest.approx(70.0)
    assert geometry.distance_hops("PN0000", "PN0003") == pytest.approx(3.0)
    assert geometry.distance_m("PN0001", "PN0001") == pytest.approx(0.0)


def test_macro_average_weights_locations_not_trials():
    """One location with many trials must not dominate the other."""
    frame = pd.DataFrame(
        {
            "true_parent_node_id": ["A"] * 9 + ["B"],
            "correct": [True] * 9 + [False],
        }
    )
    # Trial-weighted would be 0.9; macro over two locations is (1.0 + 0.0) / 2.
    assert macro_average(frame, "correct") == pytest.approx(0.5)


def test_macro_average_handles_median_and_p90_and_empty():
    frame = pd.DataFrame(
        {
            "true_parent_node_id": ["A"] * 10 + ["B"] * 10,
            "value": list(range(10)) + list(range(100, 110)),
        }
    )
    assert macro_average(frame, "value", "median") == pytest.approx((4.5 + 104.5) / 2)
    assert macro_average(frame, "value", "p90") == pytest.approx((8.1 + 108.1) / 2)
    assert np.isnan(macro_average(frame.iloc[:0], "value"))
    with pytest.raises(ValueError, match="unknown aggregation"):
        macro_average(frame, "value", "mode")


def test_band_reports_mean_and_percentiles_across_chains():
    frame = pd.DataFrame({"value": list(range(101))})
    result = band(frame, "value")
    assert result["mean"] == pytest.approx(50.0)
    assert result["p5"] == pytest.approx(5.0)
    assert result["p95"] == pytest.approx(95.0)
    assert result["chains"] == 101


def test_single_sized_pools_get_no_percentile_band():
    records = [
        {"pool_size": 178, "estimator": "e", "value": 0.3},
        *[{"pool_size": 20, "estimator": "e", "value": v} for v in np.linspace(0.0, 1.0, 51)],
    ]
    rows = summarise_over_chains(records, ["pool_size", "estimator"], ["value"])
    by_size = {row["pool_size"]: row for row in rows}
    assert by_size[178]["value"] == pytest.approx(0.3)
    assert by_size[178]["value_p5"] == "" and by_size[178]["chains"] == 1
    assert by_size[20]["value"] == pytest.approx(0.5)
    assert by_size[20]["value_p5"] == pytest.approx(0.05)
    assert by_size[20]["chains"] == 51


def test_coerce_bool_rejects_the_silent_all_true_trap():
    """``astype(bool)`` on "True"/"False" strings yields all True; this must not."""
    series = pd.Series(["True", "False", "True"])
    assert series.astype(bool).all()  # the trap being guarded against
    assert list(coerce_bool(series)) == [True, False, True]
    assert list(coerce_bool(pd.Series([True, False]))) == [True, False]
    with pytest.raises(GateFailure) as failure:
        coerce_bool(pd.Series(["True", "yes"]))
    assert failure.value.gate == "boolean_column_unparsed"


def test_magnitude_band_separates_the_exploratory_rung():
    assert magnitude_band(0.01) == "exploratory"
    for fraction in (0.05, 0.1, 0.2):
        assert magnitude_band(fraction) == "headline"


def test_ranking_key_matches_each_estimator_contract():
    assert ranking_key("linear_nearest_signature") == "score"
    assert ranking_key("nonlinear_one_sparse") == "relative_residual"
