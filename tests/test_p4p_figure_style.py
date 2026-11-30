"""Tests for the reusable P4P figure standard and its synthesis-suite helpers.

These protect the parts of the figure contract that fail silently: an export
that quietly overwrites a published figure, a slide asset whose canvas drifted
from the measured placeholder, a footer that stretches a paper figure past its
column width, and end labels that overplot each other.
"""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "scripts") not in sys.path:
    sys.path.insert(0, str(ROOT / "scripts"))

pytest.importorskip("matplotlib")

import matplotlib.pyplot as plt  # noqa: E402
from visual_reports.p4p_figure_style import (  # noqa: E402
    P4P,
    PROFILES,
    apply_p4p_style,
    export_figure,
    finish_axis,
)


@pytest.fixture
def figure():
    created = plt.figure(figsize=(4.0, 3.0))
    yield created
    plt.close(created)


@pytest.mark.parametrize("surface", sorted(PROFILES))
def test_apply_style_installs_the_surface_profile(surface: str) -> None:
    apply_p4p_style(surface)
    assert plt.rcParams["font.sans-serif"][:2] == ["Inter", "DejaVu Sans"]
    assert plt.rcParams["axes.grid"] is False
    assert plt.rcParams["legend.frameon"] is False
    # Vector text must stay selectable in the exported PDF and SVG.
    assert plt.rcParams["pdf.fonttype"] == 42
    assert plt.rcParams["svg.fonttype"] == "none"
    assert plt.rcParams["font.size"] == PROFILES[surface]["font.size"]


def test_apply_style_resets_an_inherited_style() -> None:
    plt.rcParams["axes.grid"] = True
    plt.rcParams["font.size"] = 42.0
    apply_p4p_style("paper")
    assert plt.rcParams["axes.grid"] is False
    assert plt.rcParams["font.size"] == PROFILES["paper"]["font.size"]


def test_unknown_surface_is_rejected(figure) -> None:
    with pytest.raises(ValueError, match="Unknown figure surface"):
        apply_p4p_style("poster")
    with pytest.raises(ValueError, match="Unknown figure surface"):
        finish_axis(figure.add_subplot(), surface="poster")


def test_finish_axis_hides_spines_and_grids_one_axis_only(figure) -> None:
    apply_p4p_style("discussion")
    axis = figure.add_subplot()
    finish_axis(axis, surface="discussion", grid_axis="y")
    assert not axis.spines["top"].get_visible()
    assert not axis.spines["right"].get_visible()
    assert axis.yaxis._major_tick_kw.get("gridOn")
    assert not axis.xaxis._major_tick_kw.get("gridOn", False)
    assert axis.get_axisbelow()


@pytest.mark.parametrize(
    ("surface", "suffixes"),
    [("discussion", {".pdf", ".png"}), ("paper", {".pdf", ".svg", ".png"})],
)
def test_export_writes_the_declared_formats(figure, tmp_path, surface, suffixes) -> None:
    apply_p4p_style(surface)
    outputs = export_figure(figure, tmp_path / "fig01_example", surface)
    assert {path.suffix for path in outputs} == suffixes
    assert all(path.exists() and path.stat().st_size > 0 for path in outputs)


def test_export_refuses_to_replace_a_published_figure(figure, tmp_path) -> None:
    apply_p4p_style("paper")
    stem = tmp_path / "fig01_example"
    export_figure(figure, stem, "paper")
    with pytest.raises(FileExistsError, match="Refusing to overwrite"):
        export_figure(figure, stem, "paper")
    assert export_figure(figure, stem, "paper", overwrite=True)


def test_presentation_export_requires_the_measured_canvas(figure, tmp_path) -> None:
    apply_p4p_style("presentation")
    with pytest.raises(ValueError, match="requires the measured canvas"):
        export_figure(figure, tmp_path / "fig01_slide", "presentation")


def test_presentation_export_rejects_a_drifted_canvas(tmp_path) -> None:
    apply_p4p_style("presentation")
    created = plt.figure(figsize=(9.0, 4.2))
    try:
        assert export_figure(
            created, tmp_path / "fig01_slide", "presentation", expected_canvas=(9.0, 4.2)
        )
        with pytest.raises(ValueError, match="differs from"):
            export_figure(
                created, tmp_path / "fig02_slide", "presentation",
                expected_canvas=(7.3, 3.85),
            )
    finally:
        plt.close(created)


def test_palette_tokens_are_the_declared_hex_values() -> None:
    assert P4P["navy"] == "#0C0C48"
    assert P4P["azure"] == "#00CAEF"
    assert P4P["coral"] == "#D8572A"
    assert set(P4P) == {
        "navy", "blue", "azure", "mahina", "pale_cyan",
        "grey_navy", "coral", "pipe_grey", "white",
    }


# --- synthesis-suite helpers -------------------------------------------------

synthesis = pytest.importorskip("visual_reports.create_point_vs_set_synthesis_figures")

from tests.public_snapshot import REGENERATE_POINT_VS_SET, requires_generated  # noqa: E402

needs_synthesis_sources = requires_generated(*synthesis.SOURCES.values(), regenerate=REGENERATE_POINT_VS_SET)


def test_spread_labels_separates_crowded_end_labels() -> None:
    values = [88.3, 85.8, 85.7, 32.8, 27.3]
    spread = synthesis.spread_labels(values, 6.5)
    ordered = sorted(spread, reverse=True)
    gaps = [a - b for a, b in zip(ordered[:-1], ordered[1:], strict=True)]
    assert all(gap >= 6.5 - 1e-9 for gap in gaps)
    # Rank order is preserved and no label is pushed above its own value.
    assert list(spread.argsort()) == list(np.argsort(values))
    assert all(s <= v + 1e-9 for s, v in zip(spread, values, strict=True))
    assert spread[0] == pytest.approx(88.3)


def test_spread_labels_leaves_separated_values_alone() -> None:
    values = [90.0, 60.0, 30.0]
    assert synthesis.spread_labels(values, 6.5).tolist() == values


def test_footer_band_grows_with_the_wrapped_line_count() -> None:
    short = ["one short line"]
    long = ["word " * 120, "word " * 120]
    assert synthesis.footer_band(6.0, long) > synthesis.footer_band(6.0, short)
    # A taller canvas needs a smaller fraction for the same text.
    assert synthesis.footer_band(12.0, long) < synthesis.footer_band(6.0, long)


def test_every_declared_method_has_a_complete_visual_identity() -> None:
    for method in synthesis.METHOD_ORDER:
        style = synthesis.STYLE[method]
        assert style["colour"] in P4P.values()
        assert style["marker"] and style["label"] and style["short"]
    colours = [synthesis.STYLE[m]["colour"] for m in synthesis.METHOD_ORDER]
    markers = [synthesis.STYLE[m]["marker"] for m in synthesis.METHOD_ORDER]
    assert len(set(colours)) == len(colours), "a colour is reused across methods"
    assert len(set(markers)) == len(markers), "a marker is reused across methods"


def test_every_figure_id_built_has_a_metadata_contract() -> None:
    built = {
        "DFIGURE_01", "DFIGURE_02", "DFIGURE_03", "DFIGURE_04", "DFIGURE_05",
        "DFIGURE_06", "DFIGURE_07", "DFIGURE_08", "DFIGURE_09",
        "FIGURE_01", "FIGURE_02", "FIGURE_03", "FIGURE_04", "FIGURE_05",
        "FIGURE_06", "FIGURE_07",
        "PFIGURE_01", "PFIGURE_02", "PFIGURE_03", "PFIGURE_04", "PFIGURE_05",
    }
    assert built <= set(synthesis.METADATA)
    required = {
        "status", "analytical_question", "supported_takeaway", "claim_boundary",
        "display_evidence_labels", "layout_contract", "denominators",
        "uncertainty", "alt_text", "qualifications",
    }
    for figure_id in built:
        entry = synthesis.METADATA[figure_id]
        assert required <= set(entry), f"{figure_id} is missing manifest fields"
        assert entry["alt_text"].strip(), f"{figure_id} has no alt text"
        assert entry["claim_boundary"].strip(), f"{figure_id} has no claim boundary"


@needs_synthesis_sources
def test_declared_sources_all_exist_in_the_retained_packages() -> None:
    missing = [str(path) for path in synthesis.SOURCES.values() if not path.exists()]
    assert not missing, f"declared evidence is missing: {missing}"


@needs_synthesis_sources
def test_operating_point_values_come_from_the_retained_curve() -> None:
    """The k=1/3/5/10 table is read, never transcribed."""
    evidence = synthesis.load_evidence()
    table = synthesis.operating_point_table(evidence)
    assert list(synthesis.OPERATING_KS) == [1, 3, 5, 10]
    for method in synthesis.OPERATING_ORDER:
        coverages = [table.loc[(method, k), "coverage"] for k in synthesis.OPERATING_KS]
        burdens = [
            table.loc[(method, k), "mean_survey_length_m"] for k in synthesis.OPERATING_KS
        ]
        # Coverage and burden are both monotone non-decreasing in k by construction.
        assert coverages == sorted(coverages)
        assert burdens == sorted(burdens)
    # The headline row the figure is built around, from the v1 coverage/burden
    # curve. Not to be confused with the repaired arm's 0.3245, which is a
    # different table: this figure's burden axis only exists for the v1 arm.
    assert table.loc[("nearest_signature", 1), "coverage"] == pytest.approx(0.3229, abs=5e-4)
    assert table.loc[("nearest_signature", 1), "mean_survey_length_m"] == pytest.approx(756.3, abs=0.1)
    assert table.loc[("nearest_signature", 10), "coverage"] == pytest.approx(0.8901, abs=5e-4)
    assert table.loc[("nearest_signature", 10), "mean_survey_length_m"] == pytest.approx(4637.5, abs=0.1)
