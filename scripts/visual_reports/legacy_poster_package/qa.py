"""Independent saved-array, data-to-artist, provenance, and output checks."""

from __future__ import annotations

import json

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from .common import FIGURES, KS, METHODS, ROOT, assert_permutations, sha256, write_json
from .render import METRIC_STYLE, draw_from_csv


def verify(out):
    checks = {}

    def check(name, passed):
        checks[name] = bool(passed)
        if not passed:
            raise AssertionError(name)

    for name in FIGURES:
        csv = out / "05_plotted_data" / f"{name}.csv"
        table = pd.read_csv(csv, float_precision="round_trip")
        meta = json.loads((out / "07_metadata" / f"{name}.json").read_text())
        for source, expected in meta["sources"].items():
            check("input hash: " + source, sha256(ROOT / source) == expected)
        check(
            name + " complete exports",
            all(
                (out / surface / f"{name}.{ext}").stat().st_size > 1000 for surface in ("report", "poster") for ext in ("pdf", "svg", "png")
            ),
        )
        fig = draw_from_csv(csv)
        kind = name.rsplit("_", 1)[0]
        if kind == "network":
            n = table[table.kind.eq("node")]
            e = table[table.kind.eq("edge")]
            size = int(name.rsplit("_", 1)[1])
            check(name + " topology", len(n) == size and len(e) == (61 if size == 45 else 259))
            check(name + " scale CSV", float(table[table.kind.eq("scale_bar")].length_m.iloc[0]) == 500)
            check(name + " sensors", n.sensor.astype(str).str.lower().eq("true").sum() == 12)
            check(name + " true sites", n.truth.astype(str).str.lower().eq("true").sum() == (0 if size == 45 else 9))
            plotted = fig.axes[0].collections[1].get_offsets()
            np.testing.assert_allclose(plotted, n[["x", "y"]].to_numpy())
            checks[name + " node coordinates match CSV"] = True
        elif kind == "epanet_validation":
            for ax, k in zip(fig.axes, ("head", "flow")):
                b = table[table.kind.eq(k)]
                np.testing.assert_allclose(ax.collections[0].get_offsets(), b[["local_value", "epanet_value"]].to_numpy())
                err = np.abs(b.local_value - b.epanet_value)
                actual = 100 * (err.mean() / np.abs(b.epanet_value).max() if k == "head" else err.sum() / np.abs(b.epanet_value).sum())
                np.testing.assert_allclose(actual, b.error_percent.iloc[0], rtol=1e-10)
                check(name + " equal " + k + " axes", np.array_equal(ax.get_xlim(), ax.get_ylim()))
            checks[name + " scatter and errors match CSV"] = True
        elif kind == "shortlist_coverage":
            check(name + " model rows", set(table.method) == set(METHODS))
            check(name + " depths", all(set(g.k) == set(KS) for _, g in table.groupby("method")))
            np.testing.assert_allclose(table.coverage_percent, table.hits / table.n * 100, atol=1e-12)
            labels = {t.get_text() for t in fig.axes[0].texts}
            check(name + " percentage text", all(f"{v:.1f}%" in labels for v in table.coverage_percent))
            markers = [line for line in fig.axes[0].lines if line.get_marker() not in (None, "None", "", " ")]
            np.testing.assert_allclose(np.sort([float(line.get_xdata()[0]) for line in markers]), np.sort(table.coverage_percent))
            check(name + " coverage limits", fig.axes[0].get_xlim() == (0, 100))
            check(name + " oracle diagnostic", table[table.method.eq("oracle_ml")].label.str.contains("diagnostic").all())
        elif kind == "candidate_pool":
            size = int(name.rsplit("_", 1)[1])
            models = ("nearest_signature", "oracle_ml") if size == 45 else ("linear_nearest_signature", "nonlinear_one_sparse")
            for ax, method in zip(fig.axes, models):
                b = table[table.method.eq(method)]
                for metric in METRIC_STYLE:
                    curve = b[b.metric.eq(metric) & b.layer.eq("expected")].sort_values("P")
                    drawn = next(line for line in ax.lines if line.get_label() == METRIC_STYLE[metric][2])
                    np.testing.assert_allclose(drawn.get_xdata(), curve.P)
                    np.testing.assert_allclose(drawn.get_ydata(), 100 * (curve.value if size == 45 else curve.high))
                    check(name + " " + method + " " + metric + " ordered tie envelope", bool((curve.low <= curve.high + 1e-14).all()))
                    points = b[b.metric.eq(metric) & b.layer.eq("chains")].sort_values("P")
                    marked = next(line for line in ax.lines if line.get_gid() == f"chains:{metric}")
                    np.testing.assert_allclose(marked.get_xdata(), points.P)
                    np.testing.assert_allclose(marked.get_ydata(), points.value * 100)
                    for layer in ("ties", "ci") if size == 179 else ("ties",):
                        band = next(c for c in ax.collections if c.get_gid() == f"{layer}:{metric}")
                        vertices = band.get_paths()[0].vertices
                        low = curve.low if layer == "ties" else curve.high_ci_low
                        high = curve.high if layer == "ties" else curve.high_ci_high
                        for P, lo, hi in zip(curve.P, low, high):
                            ys = vertices[np.isclose(vertices[:, 0], P), 1]
                            np.testing.assert_allclose([ys.min(), ys.max()], [lo * 100, hi * 100], atol=1e-12)
                    bars = next(c for c in ax.collections if c.get_gid() == f"chain_ranges:{metric}")
                    for segment, r in zip(bars.get_segments(), points.itertuples()):
                        if np.isfinite(r.chain_p5) and np.isfinite(r.chain_p95):
                            np.testing.assert_allclose(segment[:, 1], [r.chain_p5 * 100, r.chain_p95 * 100], atol=1e-12)
                    if size == 179:
                        ref = b[b.metric.eq(metric) & b.layer.eq("fixed_nine")].sort_values("P")
                        line = next(line for line in ax.lines if line.get_gid() == f"fixed_nine:{metric}")
                        np.testing.assert_allclose(line.get_ydata(), ref.high * 100)
                        for site_id, site in b[b.metric.eq(metric) & b.layer.eq("site")].groupby("site"):
                            line = next(line for line in ax.lines if line.get_gid() == f"site:{metric}:{site_id}")
                            np.testing.assert_allclose(line.get_ydata(), site.high * 100)
                    checks[name + " " + method + " " + metric + " all data layers match CSV"] = True
                check(name + " " + method + " P limit", ax.get_xlim() == (1, size - 1))
            check(
                name + " within500 excluded from graphics",
                not any(line.get_label() == "Within 500 m" for ax in fig.axes for line in ax.lines),
            )
            if size == 179:
                check(name + " within500 retained in data", "within500" in set(table.metric))
        plt.close(fig)
    folder = out / "computations/shortlist_179"
    rankings = np.load(folder / "rankings.npy")
    scores = np.load(folder / "scores.npy")
    valid = np.load(folder / "valid.npy")
    assert_permutations(rankings, 178)
    check("179 ranking shape", rankings.shape == (5, 243, 178))
    check("179 scores finite", np.isfinite(scores).all())
    check("179 numerical fits", valid.all())
    obs = pd.read_csv(folder / "observation_index.csv")
    check("179 matched evaluation grid", set(obs.state_id) == {195, 34, 114} and obs.truth_id.nunique() == 9 and len(obs) == 243)
    for j, method in enumerate(METHODS):
        rank = np.argmax(rankings[j] == obs.true_column.to_numpy()[:, None], axis=1) + 1
        tab = pd.read_csv(out / "05_plotted_data/shortlist_coverage_179.csv")
        for k in KS:
            saved = tab[tab.method.eq(method) & tab.k.eq(k)].iloc[0]
            check(f"179 {method} k{k} saved rank/hits", int((valid[j] & (rank <= k)).sum()) == saved.hits and saved.n == 243)
    overlap = pd.read_csv(folder / "retained_overlap_checks.csv")
    check("179 retained overlap", overlap.score_gate_passed.all() and overlap.rank_array_match.all() and overlap.point_match.all())
    historical = pd.read_csv(out / "05_plotted_data/shortlist_coverage_45.csv")
    pools = pd.read_csv(out / "05_plotted_data/candidate_pool_45.csv")
    for method in ("nearest_signature", "oracle_ml"):
        for k in KS:
            original = historical[historical.method.eq(method) & historical.k.eq(k)].coverage.iloc[0]
            block = pools[pools.method.eq(method) & pools.metric.eq(f"top{k}") & pools.P.eq(44)]
            np.testing.assert_allclose(block.value, original, atol=1e-14)
    check("45 pool full endpoint matches shortlist", True)
    chains = json.loads((out / "computations/candidate_pool_45/chains.json").read_text())
    for truth, permutations in chains["competitor_column_permutations_by_truth"].items():
        expected = set(range(44)) - {int(truth)}
        check("45 nested chains truth " + truth, len(permutations) == 50 and all(len(p) == 43 and set(p) == expected for p in permutations))
    resistance = pd.read_csv(out / "computations/epanet_179/resistance_preservation.csv")
    toolkit = pd.read_csv(out / "computations/epanet_179/toolkit_resistance_preservation.csv")
    check(
        "179 resistance strict roundtrip",
        len(resistance) == 259
        and len(toolkit) == 259
        and max(resistance.relative_difference.max(), toolkit.relative_difference.max()) <= 1e-10,
    )
    render = json.loads((out / "07_metadata/render_checks.json").read_text())
    check("16 exports text not clipped", len(render) == 16 and all(not r["clipped_text"] for r in render))
    check("profile minimum fonts", all(r["minimum_visible_font_pt"] >= (7.5 if r["surface"] == "report" else 13) for r in render))
    write_json(
        out / "07_metadata/qa_checks.json",
        {
            "passed": all(checks.values()),
            "checks": checks,
            "n_checks": len(checks),
            "scientific_caveats": "QA success does not erase historical exclusions, diagnostic oracle scope, or EPANET warning code 6.",
        },
    )
    print(f"Package QA: {len(checks)} checks passed", flush=True)
    return checks
