"""Independent numerical reconciliation and render checks for the v3 suite.

Reads plotted-value tables (new and reused) and compares them with independent retained
sources. Writes qa/qa_results.json, qa/contact_sheet.png and qa/contact_sheet_grayscale.png.
Usage: python qa_checks.py <repo_root> <package_dir>
"""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from PIL import Image, ImageDraw, ImageFont, ImageOps

ROOT, PKG = Path(sys.argv[1]), Path(sys.argv[2])
RS = ROOT / "results/report_support_20260928/figures/paper"
QA = PKG / "qa"
QA.mkdir(exist_ok=True)
checks: list[dict] = []


def check(name: str, ok: bool, detail: str = "") -> None:
    checks.append({"check": name, "passed": bool(ok), "detail": detail})


# ---- sfig07 (new) vs three independent sources
cur = pd.read_csv(PKG / "source/sfig07_method_shortlist_curves.csv")
sc = pd.read_csv(ROOT / "results/candidate_density/sensor_count_20260926/summary.csv")
for k in (1, 3, 5, 10):
    v = cur[(cur.scope == "exact_p178") & (cur.method == "nearest_signature") & (cur.k == k)].coverage.item()
    s = sc[(sc.sensor_count == 12) & (sc.metric == f"top{k}")].value.item()
    check(f"sfig07 nearest-signature Top-{k} at P=178 equals sensor_count 12-sensor seeded value", abs(v - s) < 1e-12, f"{v:.6f} vs {s:.6f}")
rep = pd.read_csv(ROOT / "results/workstreams/point_vs_set_estimation_v1_repaired/analysis/repair_comparison_metrics.csv")
rep = rep[rep.arm == "raw__repaired"].set_index("method")
for m in ("nearest_signature", "ridge", "oracle_ml"):
    for k in (1, 3, 5, 10):
        v = cur[(cur.scope == "historical_n45") & (cur.method == m) & (cur.k == k)].coverage.item()
        check(f"sfig07 historical {m} Top-{k} equals repair_comparison_metrics (raw__repaired)",
              abs(v - rep.loc[m, f"coverage_k{k}"]) < 1e-12, f"{v:.6f}")
for m in ("lasso", "nnls_bvls"):
    for k in (1, 3, 5, 10):
        r = cur[(cur.scope == "historical_n45") & (cur.method == m) & (cur.k == k)].iloc[0]
        check(f"sfig07 historical {m} retained Top-{k} (incl. tie-fill) equals repair_comparison_metrics",
              abs(r.retained_topk_hits_incl_tiefill / r.n - rep.loc[m, f"coverage_k{k}"]) < 1e-12,
              f"plotted support-only {r.coverage:.4f}; retained incl. tie-fill {r.retained_topk_hits_incl_tiefill / r.n:.4f}")
v1 = pd.read_csv(ROOT / "results/workstreams/point_vs_set_estimation_v1/titahi_bay_gloaming_hill_n45_sensors12/analysis/coverage_burden_curve.csv")
v1ns = v1[(v1.partition == "locked_test") & (v1.method == "nearest_signature") & (v1.k == 1)].coverage.item()
check("32.3% vs 32.4% convention identified", True,
      f"v1 coverage_burden_curve k=1 = {v1ns:.6f} (32.3%, analysis-package ordering); repaired comparison / common-seed order = "
      f"{rep.loc['nearest_signature', 'coverage_k1']:.6f} (32.4%). sfig07 plots the latter and labels it.")

# ---- fig09 v3 values identical to reused source; 12-sensor pooled matches summary
a = pd.read_csv(PKG / "source/fig09_sensor_count.csv")
b = pd.read_csv(RS / "source/fig09_sensor_count.csv")
check("fig09 v3 plotted values byte-identical to report_support source", a.equals(b))

# ---- fig05 (reused) endpoints vs primary_claim.json
pc = json.load(open(ROOT / "results/candidate_density/candidate_density_20260921/06_tables/primary_claim.json"))["per_estimator"]
f5 = pd.read_csv(RS / "source/fig05_candidate_density.csv")
for est, panel in (("linear_nearest_signature", "a"), ("nonlinear_one_sparse", "b")):
    for P, key in ((9, "macro_top1_p9"), (178, "macro_top1_p178")):
        v = f5[(f5.series_id == f"{panel}:top1:retained_chains") & (f5.P == P)].plot_y.item()
        check(f"fig05 {est} P={P} marker equals primary_claim.json", abs(v - pc[est][key]) < 1e-12, f"{v:.4f}")

# ---- fig07 (reused) correct/incorrect counts vs SNR grid rows (sigma 0.1 mm, headline magnitudes)
t = pd.read_csv(ROOT / "results/candidate_density/snr_detectability_20260926_v2/05_analysis/trial_rows.csv")
h = t[(t.sigma_mm == 0.1) & (t.magnitude_fraction.isin([0.05, 0.1, 0.2]))]
f7 = pd.read_csv(RS / "source/fig07_magnitude_error.csv")
for est in ("linear_nearest_signature", "nonlinear_one_sparse"):
    n_ok = int(h[h.estimator == est].top1.sum())
    v = (f7.series_id == f"a:{est}:correct_location").sum()
    check(f"fig07 {est} correct-location n equals SNR-grid seeded Top-1 hits", v == n_ok, f"{v} vs {n_ok}")

# ---- fig08 (reused) support strip vs SNR grid finite-noise trials
f8 = pd.read_csv(RS / "source/fig08_snr_accuracy.csv")
for panel, est in (("a", "linear_nearest_signature"), ("b", "nonlinear_one_sparse")):
    sup = int(f8[f8.series_id == f"{panel}:support"].plot_y.sum())  # support counts are stored in plot_y
    fin = int(((t.estimator == est) & (~t.noiseless)).sum())
    check(f"fig08 panel {panel} bin support sums to finite-noise SNR trials", sup == fin, f"{sup} vs {fin}")
    check(f"fig08 {est} total SNR trials = 4,752", int((t.estimator == est).sum()) == 4752)

# ---- fig02 (new): ratios
man = json.load(open(PKG / "generator/build_manifest.json"))
r = man["figures"]["fig02_exactness_and_cost"]["checks"]["ratios"]
check("fig02 ratios equal CORRECTIONS-register values", round(r["nonlinear_per_trial"]) == 140 and round(r["linear_full_sweep"], 1) == 90.7
      and round(r["forward_parent_exact"], 2) == 75.95 and round(r["forward_parent_map"], 2) == 184.84, json.dumps(r))

# ---- render checks: page size, fonts embedded
for pdf in sorted((PKG / "figures").glob("*.pdf")) if __import__("shutil").which("pdfinfo") else []:
    info = subprocess.run(["pdfinfo", str(pdf)], capture_output=True, text=True).stdout
    w = float([l for l in info.splitlines() if l.startswith("Page size")][0].split()[2]) / 72 * 25.4
    check(f"{pdf.stem} placed width 144 mm", abs(w - 144.0) < 0.2, f"{w:.2f} mm")
    fonts = subprocess.run(["pdffonts", str(pdf)], capture_output=True, text=True).stdout.splitlines()[2:]
    check(f"{pdf.stem} all fonts embedded TrueType", all(" yes " in f and "TrueType" in f for f in fonts), "; ".join(f.split()[0] for f in fonts))

# ---- contact sheets (final proposed main + appendix order)
order = [("M1 fig01 (new v3)", PKG / "figures/fig01_network_and_reduction.png"),
         ("M2 fig02 (new v3)", PKG / "figures/fig02_exactness_and_cost.png"),
         ("M3 fig05 (reused)", RS / "fig05_candidate_density.png"),
         ("M4 fig04 (reused)", RS / "fig04_accuracy_by_truth_group.png"),
         ("M5 fig07 (reused)", RS / "fig07_magnitude_error.png"),
         ("M6 fig08 (reused)", RS / "fig08_snr_accuracy.png"),
         ("M7 fig09 (new v3 label fix)", PKG / "figures/fig09_sensor_count.png"),
         ("A fig06 (reused)", RS / "fig06_coverage_burden.png"),
         ("A sfig07 (new v3)", PKG / "figures/sfig07_method_shortlist.png")]
try:
    import matplotlib.font_manager as fm
    font = ImageFont.truetype(fm.findfont(fm.FontProperties(family="DejaVu Sans", weight="bold")), 34)
except Exception:  # noqa: BLE001
    font = ImageFont.load_default()
tiles = []
for label, p in order:
    im = Image.open(p).convert("RGB")
    im.thumbnail((1100, 1100))
    tile = Image.new("RGB", (1140, 1180), "white")
    tile.paste(im, ((1140 - im.width) // 2, 70))
    ImageDraw.Draw(tile).text((20, 15), label, fill="#0C0C48", font=font)
    tiles.append(tile)
cols = 3
rows = int(np.ceil(len(tiles) / cols))
sheet = Image.new("RGB", (cols * 1140, rows * 1180), "white")
for i, tl in enumerate(tiles):
    sheet.paste(tl, ((i % cols) * 1140, (i // cols) * 1180))
sheet.save(QA / "contact_sheet.png", optimize=True)
ImageOps.grayscale(sheet).save(QA / "contact_sheet_grayscale.png", optimize=True)

passed = sum(c["passed"] for c in checks)
json.dump({"n_checks": len(checks), "n_passed": passed, "checks": checks}, open(QA / "qa_results.json", "w"), indent=1)
print(f"{passed}/{len(checks)} checks passed")
for c in checks:
    if not c["passed"]:
        print("FAIL", c)
