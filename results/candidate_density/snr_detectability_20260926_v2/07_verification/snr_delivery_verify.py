"""Independently check saved SNR aggregation, hashes and export accounting."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import numpy as np
import pandas as pd
from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[3]
OUT = ROOT / "results/candidate_density/snr_detectability_20260926_v2"
DEST = OUT / "07_verification"
METRICS = ("top1", "top3", "top5", "top10", "within500")


def digest(path):
    with path.open("rb") as handle:
        return hashlib.file_digest(handle, "sha256").hexdigest()


def run():
    checks, failures, hashes = {}, [], []

    def check(name, passed, detail=None):
        checks[name] = {"passed": bool(passed), "detail": detail}
        if not passed:
            failures.append(name)

    def hashcheck(path, expected):
        actual = digest(path)
        hashes.append({"path": str(path.relative_to(ROOT)), "sha256": actual, "passed": actual == expected})

    raw = json.loads((DEST / "validated/inference_verification.json").read_text())
    check("stored_inference_audit", raw["passed"] and not raw["failures"])
    analysis = json.loads((OUT / "05_analysis/manifest.json").read_text())
    for role in ("input_sha256", "output_sha256"):
        for path, expected in analysis[role].items():
            hashcheck(ROOT / path, expected)
    trials = pd.read_csv(OUT / "05_analysis/trial_rows.csv")
    check("trial_denominators", len(trials) == 9504 and trials.groupby("estimator").size().eq(4752).all())
    check("unique_trial_keys", not trials.duplicated(["case_id", "sigma_mm", "replicate", "estimator"]).any())
    endpoint = pd.read_csv(OUT / "05_analysis/endpoint_checks.csv")
    check("all_density_endpoints", len(endpoint) == 9504 and endpoint[["P1_passed", "P178_passed"]].all().all())
    positive = trials[trials.sigma_mm.gt(0)]
    check("SNR_definition", np.allclose(positive.snr, positive.clean_norm_m / (positive.sigma_mm * 0.001 * np.sqrt(12)), rtol=1e-12))
    check("noiseless_separate", np.isinf(trials.loc[trials.sigma_mm.eq(0), "snr"]).all())
    max_difference = {}
    for filename, keys, source in (
        ("accuracy_by_cell.csv", ["magnitude_fraction", "sigma_mm", "estimator"], trials),
        ("accuracy_by_snr.csv", ["snr_bin", "estimator"], positive),
        ("snr_collapse.csv", ["magnitude_fraction", "snr_bin", "estimator"], positive),
    ):
        saved = pd.read_csv(OUT / "05_analysis" / filename)
        maximum, count_ok, support_ok = 0.0, True, True
        for values, group in source.groupby(keys):
            subset = saved
            for column, value in zip(keys, values, strict=True):
                subset = subset[np.isclose(subset[column], value)] if isinstance(value, float) else subset[subset[column].eq(value)]
            support_ok &= len(subset) == 5
            for metric in METRICS:
                row = subset[subset.metric.eq(metric)].iloc[0]
                count_ok &= (
                    row.n_trials == len(group)
                    and row.n_sites == group.true_parent_node_id.nunique()
                    and row.n_states == group.state_id.nunique()
                )
                for field, raw_field in (("value", metric), ("low", metric + "_low"), ("high", metric + "_high")):
                    maximum = max(maximum, abs(row[field] - group[raw_field].mean()))
        max_difference[filename] = maximum
        check(filename + ":mean_and_support", maximum < 1e-12 and count_ok and support_ok)
        for field in ("value", "low", "high"):
            check(
                filename + ":" + field + "_CI",
                saved[field + "_ci_low"].ge(-1e-12).all()
                and saved[field + "_ci_high"].le(1 + 1e-12).all()
                and saved[field + "_ci_low"].le(saved[field + "_ci_high"] + 1e-12).all(),
            )
        check(filename + ":tie_intervals", saved.low.le(saved.value + 1e-12).all() and saved.value.le(saved.high + 1e-12).all())
        check(filename + ":bootstrap_draws", saved.bootstrap_supported_draws.eq(2000).all() and saved.bootstrap_missing_draws.eq(0).all())
    density = pd.read_csv(OUT / "05_analysis/density_curves.csv")
    check(
        "density_grid_complete",
        len(density) == 8 * 8 * 2 * 5 * 178
        and not density.duplicated(["magnitude_fraction", "sigma_mm", "estimator", "metric", "P"]).any(),
    )
    check("density_P1_exact", np.allclose(density.loc[density.P.eq(1), ["low", "high"]], 1))
    cells = pd.read_csv(OUT / "05_analysis/accuracy_by_cell.csv")
    joined = density[density.P.eq(178)].merge(
        cells, on=["magnitude_fraction", "sigma_mm", "estimator", "metric"], suffixes=("_density", "_cell")
    )
    check(
        "density_P178_equals_accuracy",
        len(joined) == 640 and all(np.allclose(joined[f + "_density"], joined[f + "_cell"], atol=1e-12) for f in ("low", "high")),
    )
    density_keys = ["magnitude_fraction", "sigma_mm", "estimator", "metric", "P"]
    accumulated = []
    raw_count = 0
    for chunk in pd.read_csv(OUT / "05_analysis/raw_random177.csv.gz", chunksize=300000, usecols=density_keys + ["low", "high"]):
        raw_count += len(chunk)
        accumulated.append(chunk.groupby(density_keys).agg(low=("low", "sum"), high=("high", "sum"), n=("low", "size")))
    raw_means = pd.concat(accumulated).groupby(level=list(range(5))).sum()
    raw_means[["low", "high"]] = raw_means[["low", "high"]].div(raw_means.n, axis=0)
    saved_means = density.set_index(density_keys).reindex(raw_means.index)
    raw_diff = float(np.max(np.abs(saved_means[["low", "high"]].to_numpy() - raw_means[["low", "high"]].to_numpy())))
    max_difference["density_curves.csv"] = raw_diff
    check("all_raw_density_values_accounted", raw_count == 9504 * 178 * 5 and len(raw_means) == len(density))
    check("all_density_means_match_raw", raw_diff < 1e-12 and saved_means.n_trials.eq(raw_means.n).all())
    check("bootstrap_contract", analysis["bootstrap"]["B"] == 2000 and analysis["bootstrap"]["seed"] == 20260802)
    exported, pngs = [], []
    for surface, expected_figures in (("paper", 4), ("presentation", 22)):
        manifest = json.loads((OUT / "06_figures_v3" / surface / "manifest.json").read_text())
        check(surface + ":figure_count", len(manifest["figures"]) == expected_figures)
        for path, expected in manifest["input_sha256"].items():
            hashcheck(ROOT / path, expected)
        hashcheck(ROOT / manifest["generator"]["path"], manifest["generator"]["sha256"])
        for record in manifest["figures"]:
            extensions = set()
            for export in record["outputs"]:
                path = ROOT / export["path"]
                hashcheck(path, export["sha256"])
                exported.append(export["path"])
                extensions.add(path.suffix)
                if path.suffix == ".png":
                    pngs.append(path)
                    with Image.open(path) as image:
                        image.load()
                        if surface == "presentation":
                            check(record["figure_id"] + ":canvas", image.size == (2700, 1410))
            check(record["figure_id"] + ":formats", extensions == ({".png", ".pdf", ".svg"} if surface == "paper" else {".png", ".pdf"}))
    check("56_unique_exports", len(exported) == len(set(exported)) == 56)
    check("all_manifest_hashes", all(h["passed"] for h in hashes), len(hashes))
    # Contact sheets are inspection aids; original analytical exports are preserved.
    for batch in range(0, len(pngs), 6):
        canvas = Image.new("RGB", (2000, 3 * 580), "white")
        draw = ImageDraw.Draw(canvas)
        for i, path in enumerate(pngs[batch : batch + 6]):
            with Image.open(path) as image:
                image.thumbnail((990, 550))
                x, y = (i % 2) * 1000, (i // 2) * 580
                canvas.paste(image, (x, y + 20))
                draw.text((x + 5, y + 3), path.parent.name + "/" + path.stem, fill="black")
        canvas.save(DEST / f"contact_sheet_{batch // 6 + 1}.png")
    report = {
        "passed": not failures,
        "checks": checks,
        "failures": failures,
        "aggregation_max_absolute_difference": max_difference,
        "hash_checks": hashes,
        "visual_review": "pending; contact sheets generated",
        "generator_sha256": digest(Path(__file__)),
    }
    (DEST / "table_export_verification.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(
        json.dumps(
            {
                "passed": report["passed"],
                "failures": failures,
                "hash_checks": len(hashes),
                "exports": len(exported),
                "max_difference": max_difference,
            }
        )
    )
    if failures:
        raise SystemExit(1)


if __name__ == "__main__":
    run()
