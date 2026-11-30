"""Contract tests for the E1-E5 cross-study figure generator."""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "scripts") not in sys.path:
    sys.path.insert(0, str(ROOT / "scripts"))

pytest.importorskip("matplotlib")
suite = pytest.importorskip("visual_reports.create_e1_e5_cross_study_figures")

from tests.public_snapshot import REGENERATE_POINT_VS_SET, requires_generated  # noqa: E402

needs_sources = requires_generated(*suite.SOURCES.values(), regenerate=REGENERATE_POINT_VS_SET)


@needs_sources
def test_declared_sources_exist() -> None:
    assert all(path.exists() for path in suite.SOURCES.values())


@needs_sources
def test_saved_e3_rows_support_one_percent_without_rerun() -> None:
    tables = suite.build_source_tables(suite.load_sources())
    accuracy = tables["fig01_accuracy_by_noise_source.csv"]
    one_percent = accuracy[np.isclose(accuracy["magnitude_fraction"], 0.01)]
    assert len(one_percent) == 12
    assert set(one_percent["magnitude_status"]) == {"exploratory"}
    assert set(one_percent["noise_sd_mm"]) == set(suite.NOISE_ORDER)
    assert set(one_percent["method"]) == set(suite.METHODS)
    assert set(one_percent.loc[one_percent["noise_sd_mm"] == 0, "n_cases"]) == {27}
    assert set(one_percent.loc[one_percent["noise_sd_mm"] > 0, "n_cases"]) == {81}


@needs_sources
def test_cross_study_tables_keep_lineages_separate() -> None:
    tables = suite.build_source_tables(suite.load_sources())
    assert set(tables["fig03_model_fidelity_source.csv"]["n_paired_cases"]) == {3300, 99000}
    point_set = tables["fig04_point_set_operating_curve_source.csv"]
    assert set(point_set["partition"]) == {"locked_test"}
    assert set(point_set["method"]) == {"nearest_signature"}
    assert set(point_set["n_cases"]) == {42840}


@needs_sources
def test_e5_accuracy_is_invariant_and_speedup_is_large() -> None:
    tables = suite.build_source_tables(suite.load_sources())
    e5 = tables["fig05_e5_scaling_source.csv"]
    assert e5["location_equivalence_top1_macro"].nunique() == 1
    assert e5["top3_recall"].nunique() == 1
    smallest = e5.loc[e5["n_nodes"].idxmin()]
    assert smallest["speedup_vs_770"] == pytest.approx(90.73, rel=0.002)


@needs_sources
def test_cross_dataset_point_set_table_preserves_distinct_designs() -> None:
    tables = suite.build_source_tables(suite.load_sources())
    curve = tables["fig06_cross_dataset_point_set_source.csv"]
    packed = curve[curve["dataset_id"] == "e3_parent_to_exact"]
    historical = curve[curve["dataset_id"] == "historical_n45_locked_test"]
    assert set(packed["method"]) == set(suite.METHODS)
    assert set(packed["candidate_universe"]) == {9}
    assert set(packed["n_cases"]) == {243}
    assert set(packed["k"]) == {1, 3}
    assert set(historical["method"]) == {"linear_nearest_signature"}
    assert set(historical["candidate_universe"]) == {44}
    assert set(historical["n_cases"]) == {42840}
    assert set(historical["k"]) == {1, 3}


@needs_sources
def test_packed_top3_is_a_valid_set_extension_of_top1() -> None:
    tables = suite.build_source_tables(suite.load_sources())
    topk = tables["fig07_packed_topk_by_noise_source.csv"]
    assert len(topk) == 48
    assert (topk["top3_coverage"] >= topk["top1_coverage"]).all()
    assert np.allclose(topk["top3_gain"], topk["top3_coverage"] - topk["top1_coverage"])

    raw = suite.load_sources()["e3_cases"]
    expected = (
        raw.groupby(["method", "noise_sd_mm", "magnitude_fraction"], as_index=False)
        .agg(top1=("exact_location_correct", "mean"), top3=("top3_correct", "mean"))
        .merge(topk, on=["method", "noise_sd_mm", "magnitude_fraction"])
    )
    assert np.allclose(expected["top1"], expected["top1_coverage"])
    assert np.allclose(expected["top3"], expected["top3_coverage"])


def test_every_figure_has_a_complete_contract() -> None:
    assert set(suite.FIGURE_METADATA) == {
        "FIG01", "FIG02", "FIG03", "FIG04", "FIG05", "FIG06", "FIG07"
    }
    for metadata in suite.FIGURE_METADATA.values():
        required = [
            "question", "takeaway", "boundary", "evidence_label", "denominator", "uncertainty", "alt_text"
        ]
        assert all(metadata[key].strip() for key in required)
