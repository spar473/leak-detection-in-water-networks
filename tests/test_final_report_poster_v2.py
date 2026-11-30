"""Retained-only figure contracts: no experiment runner or resampling is invoked."""

import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from visual_reports import final_report_poster as figures

from tests.public_snapshot import REGENERATE_POINT_VS_SET, skip_missing_generated  # noqa: E402


@pytest.fixture(scope="module")
def evidence():
    try:
        return figures.load_evidence_v2()
    except ValueError as error:
        if "Missing retained source" not in str(error):
            raise
        skip_missing_generated(error, regenerate=REGENERATE_POINT_VS_SET)


def test_v1_registry_and_finalise_expectation_remain_independent():
    assert figures.FIGURE_REGISTRIES["v1"] is figures.FIGURES
    assert len(figures.FIGURES) == 7
    assert "fig01_methodology" in figures.FIGURES
    assert "fig01_network_and_reduction" not in figures.FIGURES
    assert figures.FIGURE_REGISTRIES["v2"] is figures.FIGURES_V2


def test_frozen_input_hash_contract_detects_changes(tmp_path):
    source = tmp_path / "source.csv"
    source.write_text("value\n1\n")
    e = figures.EvidenceV2(tmp_path, {}, {"input": figures.digest(source)}, {}, {"input": "source.csv"})
    e.verify_unchanged()
    source.write_text("value\n2\n")
    with pytest.raises(ValueError, match="Retained inputs changed"):
        e.verify_unchanged()


@pytest.mark.parametrize(
    "path",
    [
        "results/representation/e5_20260915/figures/efig03.png",
        "results/representation/e5_20260915/figures/efig04.pdf",
        "results/representation/e5_rungs_clean_20260921/figures/efig03_speed_vs_accuracy.png",
        "results/PHASE4_READOUT.png",
        "results/previous_generated/pfig06.png",
        "results/figures/F_snr_collapse.pdf",
    ],
)
def test_banned_scientific_sources_are_rejected(path):
    with pytest.raises(ValueError, match="Banned figure source"):
        figures.source_allowed(path)


def test_guide_identity_and_role_shapes_do_not_collide():
    linear, nonlinear = figures.STYLE.values()
    assert linear["color"] == figures.P4P["navy"]
    assert nonlinear["color"] == figures.P4P["blue"]
    assert linear["marker"] != nonlinear["marker"]
    assert linear["linestyle"] != nonlinear["linestyle"]
    assert not {x["marker"] for x in figures.STYLE.values()} & {"o", "s", "^"}
    ramp = figures.sequential_blue()
    assert np.allclose(ramp(1.0)[:3], matplotlib.colors.to_rgb(figures.P4P["navy"]))


@pytest.mark.parametrize("surface", ["report", "poster"])
def test_physical_sizes_and_minimum_fonts(surface):
    fig = figures.v2_canvas(surface, 0.6)
    ax = fig.add_subplot()
    ax.plot([0, 1], [0, 1])
    ax.set_xlabel("σ (mm)")
    qa = figures.figure_text_qa(fig, surface)
    assert not qa["problems"]
    assert fig.get_figwidth() * 25.4 == pytest.approx(144 if surface == "report" else 240)
    assert ax.xaxis.label.get_fontsize() >= (20 if surface == "poster" else 8.5)
    assert qa["minimum_rendered_font_pt"] >= (18 if surface == "poster" else 8)
    plt.close(fig)


def test_pool_seeded_values_reconcile_with_retained_H1(evidence):
    d = figures.pool_seeded(evidence)
    for method, claim in evidence["density_claim"]["per_estimator"].items():
        q = d[d.estimator.eq(method) & d.metric.eq("top1")].set_index("P")
        np.testing.assert_allclose(q.loc[[9, 178], "seeded"], [claim["macro_top1_p9"], claim["macro_top1_p178"]])
        assert (q.n_per_chain == claim["trials_per_pool"]).all()


def test_explicit_claim_mismatch_stops_without_adjusting_inputs(evidence):
    previous = evidence.claims
    evidence.claims = pd.DataFrame([dict(claim_id="test", figure_id="test", source_field="value", expected_value=0.5)])
    rendered = dict(claim_ids=["test"], rows=pd.DataFrame({"value": [0.4]}))
    try:
        with pytest.raises(ValueError, match="Claim mismatch"):
            figures.reconcile_claims(evidence, rendered)
        rendered["rows"]["value"] = 0.5
        assert figures.reconcile_claims(evidence, rendered)["checked"] == ["test"]
    finally:
        evidence.claims = previous


def test_absent_claim_ids_are_pending(evidence):
    previous = evidence.claims
    evidence.claims = pd.DataFrame()
    try:
        assert figures.reconcile_claims(evidence, dict(claim_ids=["P-001"], rows=pd.DataFrame()))["pending"] == ["P-001"]
    finally:
        evidence.claims = previous


@pytest.mark.parametrize("stem", sorted(set(figures.V2_REPORT) & set(figures.V2_POSTER)))
def test_report_and_poster_share_all_plotted_values_and_claim_fields(evidence, stem):
    a = figures.FIGURES_V2[stem](evidence, "report")
    b = figures.FIGURES_V2[stem](evidence, "poster")
    try:
        pd.testing.assert_frame_equal(a["rows"], b["rows"])
        assert a["scope"] == b["scope"]
        assert not figures.caption_lint(a)
        assert not figures.caption_lint(b)
    finally:
        plt.close(a["figure"])
        plt.close(b["figure"])


def test_magnitude_markers_are_retained_quantile_CIs_not_ECDF_bands(evidence):
    r = figures.f7_v2(evidence)
    try:
        d = r["rows"]
        assert set(d.kind) == {"ecdf", "retained_quantile_ci"}
        assert set(d.loc[d.kind.eq("retained_quantile_ci"), "quantile"]) == {0.5, 0.9, 0.95}
        assert not any(isinstance(c, matplotlib.collections.PolyCollection) for ax in r["figure"].axes for c in ax.collections)
    finally:
        plt.close(r["figure"])


def test_fixed_nine_wording_is_backed_by_programmatic_comparison(evidence):
    r = figures.f5_v2(evidence)
    try:
        d = evidence.derived["fixed_nine_comparisons"]["values"]
        assert (d.below_random_low == (d.seeded < d.random_low)).all()
        assert "only for" in r["caption"]
        assert r["status"] == "partial"
        assert "P9 endpoint" in r["pending_items"][0]
    finally:
        plt.close(r["figure"])


def test_P9_CI_is_transferred_only_for_identical_trial_outcomes(evidence):
    """F6 source retains rank coverage, which is not always seeded point recovery.

    Authority: results/additional_report_figures/report_support_20260928/figures/paper/source/fig06_coverage_burden.csv
    The retained pool_slices records are compared trial by trial before using its linear CI.
    """
    r = figures.f5_v2(evidence)
    try:
        ci = r["rows"].query("kind == 'seeded_ci' and P == 9")
        assert set(ci.estimator) == {"linear_nearest_signature"}
        retained = evidence["fig06_coverage_burden"].query("pool_size == 9 and k == 1 and estimator == 'linear_nearest_signature'").iloc[0]
        np.testing.assert_allclose(ci[["ci_low", "ci_high"]].to_numpy().ravel(), [retained.band_low, retained.band_high])
        trial_check = evidence.derived["rank_k1_vs_seeded_point"]["values"].query("pool_size == 9").set_index("estimator")
        assert trial_check.loc["linear_nearest_signature", "different"] == 0
        assert trial_check.loc["nonlinear_one_sparse", "different"] > 0
    finally:
        plt.close(r["figure"])


def test_white_lab_and_identity_CVD_are_numerically_consistent():
    np.testing.assert_allclose(figures.rgb_lab(np.ones(3)), [100, 0, 0], atol=3e-5)
    rgb = np.array([0.1, 0.5, 0.9])
    np.testing.assert_allclose(figures.linear_srgb(figures.srgb_linear(rgb)), rgb, atol=1e-12)


def test_authored_wording_lint_rejects_legacy_names():
    assert figures.lint_strings("Linear signature confirms an optimal design")
    assert not figures.lint_strings("nearest-signature (linear); post-hoc descriptive")
