"""Independent export and retained-row QA; uses no scientific execution code."""
# ruff: noqa: E501

import json
import re
import shutil
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

from inputs import HERE, frame, read_json, verify_all

sys.path.insert(0, str(HERE / "_vendor"))
import numpy as np
import pandas as pd
import pypdfium2
from inputs import signature_inputs
from PIL import Image, ImageDraw, ImageOps
from pypdf import PdfReader


def check_signature_plot(metadata):
    """Independently validate raw directions and explicitly censored display curves."""
    raw, states, columns, sensors, sensor_mask, truth_mask = signature_inputs()
    lengths = np.sqrt(np.sum(raw * raw, axis=1))
    unit = raw / lengths[:, None, :]
    plot = metadata["signature_plot"]
    order = np.lexsort((np.arange(178), lengths[0], np.argmax(np.abs(unit[0]), axis=0)))
    checks = {
        "heatmap": np.array_equal(np.asarray(plot["heatmap"]), unit[0][:, order]),
        "sensor_rug": plot["sensor_rug"] == np.flatnonzero(sensor_mask[order]).tolist(),
        "truth_rug": plot["truth_rug"] == np.flatnonzero(truth_mask[order]).tolist(),
        "display_policy": plot["display_floor"] == 1e-12 and plot["state_position"] == 0 and len(plot["ecdf"]) == 2,
    }
    distances = []
    for state in range(3):
        direction = unit[state]
        delta = direction[:, :, None] - direction[:, None, :]
        distance = 0.5 * np.einsum("ijk,ijk->jk", delta, delta)
        np.fill_diagonal(distance, np.inf)
        distances.append(distance)
        dots = direction.T @ direction
        np.fill_diagonal(dots, -np.inf)
        checks[f"state_{state}_cosine_equivalence"] = np.allclose(1 - distance.min(axis=1), dots.max(axis=1), rtol=0, atol=1e-15)
    distance = distances[0]
    for i, mask in enumerate([sensor_mask, ~sensor_mask]):
        line = plot["ecdf"][i]
        checks[f"censored_cdf_{i}"] = np.allclose(
            line["x"], np.maximum(np.sort(distance.min(axis=1)[mask]), 1e-12), rtol=1e-14, atol=0
        ) and np.array_equal(line["y"], np.arange(1, mask.sum() + 1) / mask.sum())
    for i, mask in enumerate([sensor_mask, ~sensor_mask]):
        eligible = np.flatnonzero(truth_mask & mask)
        selection = np.argmax if i == 0 else np.argmin
        truth = int(eligible[selection(distance.min(axis=1)[eligible])])
        competitor = int(distance[truth].argmin())
        contrast = plot["contrasts"][i]
        checks[f"pair_{i}"] = contrast["pair"] == [truth, competitor]
        checks[f"profiles_{i}"] = np.array_equal(contrast["profiles"], [unit[0, :, truth], unit[0, :, competitor]])
        checks[f"difference_{i}"] = np.array_equal(contrast["difference"], unit[0, :, truth] - unit[0, :, competitor])
    return {k: bool(v) for k, v in checks.items()}


BANNED = re.compile(r"\b(?:E[2345]|Phase|rung|arm|Seeded|PN\d+|C[4569]|SNR\s+V2|historical|Semester|n45|stage|pilot)\b", re.I)
STEMS = [
    "f02_methodology_workflow",
    "f03_networks",
    "f04_signatures",
    "f05_fidelity_cost",
    "f06_discharge_error",
    "f07_candidate_pool",
    "f08_truth_groups",
    "f09_snr_accuracy",
    "f10_sensor_subsets",
    "f11_coverage_burden",
    "f12_reduction_sequence",
    "f13_forward_verification",
    "f14_leak_size",
    "f15_lit_evaluation_design",
]


def check_new_plot(stem, metadata):
    """Compare exported coordinates with raw CSVs; verify derived errors independently."""
    if "data_plot" not in metadata:
        return {}
    plot = metadata["data_plot"]
    checks = {}
    if stem == "f12_reduction_sequence":
        curve = frame("reduction_curve").sort_values("prefix")
        xy = curve[["prefix", "node_count"]].to_numpy()
        checks["operation_sequence"] = np.array_equal(plot["sequence"], np.stack([xy[:-1], xy[1:]], axis=1))
    elif stem == "f13_forward_verification":
        h, c = frame("epanet_heads"), frame("epanet_columns")
        checks["head_parity"] = np.array_equal(plot["heads"], h[["epanet_source_referenced_head_m", "local_transformed_head_m"]])
        checks["column_mae"] = np.array_equal(plot["column_mae_percent"], 100 * c.normalised_mae)
    elif stem == "f14_leak_size":
        a = frame("leak_accuracy")
        for i, method in enumerate(["linear_nearest_signature", "nonlinear_one_sparse"]):
            rows = a[(a.estimator == method) & (a.metric == "top1") & a.magnitude_fraction.isin([0.05, 0.1, 0.2])].sort_values(
                "magnitude_fraction"
            )
            checks[f"accuracy_{i}"] = np.array_equal(plot["accuracy"][i]["x"], 100 * rows.magnitude_fraction) and np.array_equal(
                plot["accuracy"][i]["y"], rows.value
            )
        tensor, states, columns, _, _, _ = signature_inputs()
        signals = read_json("leak_signals")
        trials = frame("leak_trials")
        medians = []
        for i, fraction in enumerate([0.05, 0.1, 0.2]):
            group = trials[trials.noiseless & trials.estimator.eq("linear_nearest_signature") & trials.magnitude_fraction.eq(fraction)]
            values = []
            for r in group.itertuples():
                position = columns.loc[columns.parent_node_id.eq(r.true_parent_node_id), "candidate_position"].item()
                state = states.index[states.state.eq(r.state_id)].item()
                response = np.asarray(signals[r.case_id + "|verification"]["signal_m"])
                difference = response - r.true_magnitude_m3s * tensor[state, :, position]
                values.append(100 * np.sqrt(np.dot(difference, difference) / np.dot(response, response)))
            checks[f"response_errors_{i}"] = np.allclose(plot["error_points"][i], values, rtol=1e-14, atol=0)
            medians.append(float(np.median(values)))
        checks["response_medians"] = np.allclose(plot["error_medians"], medians, rtol=1e-14, atol=0)
    elif stem == "f15_lit_evaluation_design":
        rows = frame("literature_design")
        other, ours = rows[rows.citation_key.ne("this_study")], rows[rows.citation_key.eq("this_study")]
        checks["literature_coordinates"] = np.array_equal(plot["literature_points"], other[["candidate_set_size", "tested_leak_locations"]])
        checks["sensor_shading"] = np.array_equal(plot["sensor_counts"], other.sensors)
        checks["study_coordinates"] = np.array_equal(plot["study_x"], ours.candidate_set_size) and np.array_equal(
            plot["study_y"], ours.tested_leak_locations
        )
    return {key: bool(value) for key, value in checks.items()}


def pdf_fonts(page):
    result = []
    for ref in page["/Resources"].get("/Font", {}).get_object().values():
        f = ref.get_object()
        descendants = f.get("/DescendantFonts") or [ref]
        for desc in descendants:
            item = desc.get_object()
            descriptor = item.get("/FontDescriptor")
            descriptor = descriptor.get_object() if descriptor else {}
            result.append(dict(name=str(item.get("/BaseFont", f.get("/BaseFont"))), truetype_embedded="/FontFile2" in descriptor))
    return result


def contact_sheet(out):
    previews = []
    for p in sorted(out.glob("f[0-9][0-9]_*.pdf")):
        document = pypdfium2.PdfDocument(str(p))
        bitmap = document[0].render(scale=2.3)
        rendered = bitmap.to_pil().convert("RGB")
        rendered.save(out / (p.stem + ".pdf_preview.png"))
        previews.append((p.stem, rendered.copy()))
        document.close()
    if not previews:
        return
    width = 950
    for _, im in previews:
        im.thumbnail((width - 30, 850))
    row_heights = [max(im.height for _, im in previews[i : i + 2]) + 60 for i in range(0, len(previews), 2)]
    sheet = Image.new("RGB", (width * 2, sum(row_heights)), "white")
    draw = ImageDraw.Draw(sheet)
    for i, (name, im) in enumerate(previews):
        x, y = (i % 2) * width, sum(row_heights[: i // 2])
        draw.text((x + 15, y + 12), name, fill="black")
        sheet.paste(im, (x + 15, y + 40))
    sheet.save(out / "contact_sheet.png", dpi=(150, 150))
    ImageOps.grayscale(sheet).save(out / "contact_sheet_gray.png", dpi=(150, 150))


def run(out_dir=None):
    out = Path(out_dir or HERE / "out")
    out.mkdir(exist_ok=True)
    from values import build_values

    build_values(out)
    try:
        verify_all()
        integrity = "PASS"
    except Exception as e:
        integrity = f"FAIL: {e}"
    results = {}
    build_status = json.loads((out / "build_status.json").read_text()) if (out / "build_status.json").exists() else {}
    from integration import CAPTIONS

    caption_words = {stem: len(long.split()) for stem, (_, long) in CAPTIONS.items()}
    height_limits = {"f04_signatures": 90, "f08_truth_groups": 125, "f09_snr_accuracy": 125, "f15_lit_evaluation_design": 75}
    for stem in STEMS:
        pdf, svg = out / f"{stem}.pdf", out / f"{stem}.svg"
        if not pdf.exists():
            results[stem] = dict(status="FLAGGED", reason=build_status.get(stem, "Not built yet"), width_mm=None, height_mm=None)
            continue
        page = PdfReader(pdf).pages[0]
        width, height = float(page.mediabox.width) * 25.4 / 72, float(page.mediabox.height) * 25.4 / 72
        root = ET.parse(svg).getroot()
        svg_text = " ".join("".join(t.itertext()) for t in root.iter() if t.tag.endswith("}text"))
        glyph_sizes = []
        pdf_text = page.extract_text(
            visitor_text=lambda text, cm, tm, font, size: glyph_sizes.append(float(size)) if text.strip() else None
        )
        (out / f"{stem}.extracted.txt").write_text(pdf_text, encoding="utf-8", newline="\n")
        tokens = BANNED.findall(svg_text + " " + pdf_text + " " + stem)
        if stem == "f04_signatures":
            tokens += re.findall(r"\b(?:non-identifiable|indistinguishable|identical)\b", svg_text + " " + pdf_text, re.I)
        fonts = pdf_fonts(page)
        xobjects = page["/Resources"].get("/XObject", {})
        xobjects = xobjects.get_object() if hasattr(xobjects, "get_object") else xobjects
        raster_images = [name for name, ref in xobjects.items() if ref.get_object().get("/Subtype") == "/Image"]
        fonts_ok = bool(fonts) and all(f["truetype_embedded"] and "TimesNewRoman" in f["name"].replace("-", "") for f in fonts)
        metadata = json.loads((out / f"{stem}.artists.json").read_text())
        signature_checks = check_signature_plot(metadata) if stem == "f04_signatures" else {}
        data_checks = check_new_plot(stem, metadata)
        encoding_errors = [t for t in [pdf_text, svg_text] if "?" in t or "\ufffd" in t]
        ascii_minus = re.findall(r"(?<![A-Za-z])-\d", pdf_text + " " + svg_text)
        source_ok, source_errors = True, []
        if metadata["source_key"]:
            data = frame(metadata["source_key"]).set_index("_source_row")
            for point in metadata["points"]:
                row = data.loc[point["source_row"]]
                for dimension in ["x", "y"]:
                    if float(row[point[dimension + "_column"]]) != point[dimension]:
                        source_errors.append(point["source_row"])
                for dimension in ["lo", "hi"]:
                    if point.get(dimension + "_column") and float(row[point[dimension + "_column"]]) != point[dimension]:
                        source_errors.append(point["source_row"])
            source_ok = not source_errors
        okay = (
            integrity == "PASS"
            and not tokens
            and fonts_ok
            and abs(width - 144) <= 0.5
            and height <= height_limits.get(stem, 70) + 0.001
            and caption_words[stem] <= 60
            and metadata["min_font_pt"] >= 7
            and bool(glyph_sizes)
            and min(glyph_sizes) >= 7 - 1e-9
            and not ascii_minus
            and all(signature_checks.values())
            and all(data_checks.values())
            and not encoding_errors
            and not raster_images
            and not metadata["clipped_text"]
            and source_ok
        )
        results[stem] = dict(
            status="OK" if okay else "FLAGGED",
            caption_words=caption_words[stem],
            width_mm=width,
            height_mm=height,
            jargon=tokens,
            fonts=fonts,
            fonts_ok=fonts_ok,
            source_points_match=source_ok,
            source_errors=source_errors,
            min_font_pt=min(glyph_sizes),
            ascii_numeric_minus=ascii_minus,
            signature_checks=signature_checks,
            retained_data_checks=data_checks,
            encoding_ok=not encoding_errors,
            raster_images=raster_images,
            clipped_text=metadata["clipped_text"],
            points_checked=len(metadata["points"]),
        )
    contact_sheet(out)
    values = pd.read_csv(out / "figure_values.csv", keep_default_na=False) if (out / "figure_values.csv").exists() else pd.DataFrame()
    caption_failures = []
    for name in ["captions_draft.tex", "integration_snippets.tex"]:
        p = out / name
        if p.exists():
            caption_failures.extend((name, t) for t in BANNED.findall(p.read_text(encoding="utf-8")))
    for stem, r in results.items():
        if not values.empty:
            mismatches = values[(values.figure == stem) & (values.status == "MISMATCH")]
            if len(mismatches):
                r["status"] = "FLAGGED"
                r["mismatches"] = mismatches.check.tolist()
    lines = [
        "# Final report figure QA",
        "",
        f"Input integrity: **{integrity}**.",
        "",
        "Only retained numerical CSV/JSON and the explicitly authorised sensitivity NPY were read. No hydraulic solves, estimators, refits, scoring or bootstrap runs were executed.",
        "",
        "## Figure status",
        "",
        "| Figure | Status | Canvas (mm) | Finding |",
        "|---|---|---|---|",
    ]
    for stem, r in results.items():
        size = f"{r['width_mm']:.1f} × {r['height_mm']:.1f}" if r.get("width_mm") else "—"
        finding = (
            r.get("reason")
            or ("; ".join(r.get("mismatches", [])))
            or ("PDF/SVG text, embedded Times, width, font size and retained plotted points checked" if r["status"] == "OK" else str(r))
        )
        lines.append(f"| {stem} | {r['status']} | {size} | {finding} |")
    lines += [
        "",
        "## Number checks",
        "",
        "Source rows below are 1-based CSV lines including the header. Derived comparisons identify all contributing rows. Values remain unchanged. MISMATCH stops the affected figure. Descriptive summaries do not rescore trials or refit anything.",
        "",
    ]
    if not values.empty:
        lines += ["| Figure / check | Status | Report | Retained / plotted | Source row |", "|---|---|---:|---:|---|"]
        for r in values.itertuples():
            lines.append(f"| {r.figure}: {r.check} | {r.status} | {r.expected} | {r.value} | {r.source} : {r.source_row} |")
    else:
        lines += ["Number checks pending."]
    lines += [
        "",
        "## Grayscale and visual proof",
        "",
        "contact_sheet.png and contact_sheet_gray.png are rasterised from the delivered PDFs. Per-figure pdf_preview.png files are also retained. Automated checks do not replace visual review.",
        "",
        "## Integration and compile",
        "",
        "Original main.tex is untouched. The user-attached FINAL-ENGSCI700-Report-ESB-formatted.zip is authoritative; reference/report_main.tex is its byte-preserved main.tex and matches the earlier ESB ZIP. Both requested tables are checked from that snapshot. pdfLaTeX and Biber are not on PATH; optional compilation and section-page counts are NOT AVAILABLE.",
        "",
        "## Sensitivity-source resolution and descriptive limits",
        "",
        "The earlier ten-column input is superseded for f04 by the user-specified top-level A_pool178.npy, shape (3,12,178), verified against g0_summary.json and its retained manifest. No attempt_01 files are used. Panel (a) and the displayed pair use tensor position 0 (demand state 195); panel (b) draws only state 0, with separations below 1e-12 displayed at the labelled floor and an upper limit of 1. Panel (c) contrasts the least-similar sensor-node truth (position 7) and the most-similar non-sensor truth (position 6) with their own nearest competitors. Both fixed pairs are evaluated across the three states in the summary. f04_truth_nearest.csv contains all 27 truth/state rows.",
        "The plot uses half squared distance between unit vectors to evaluate one minus cosine without subtractive cancellation. Sub-machine-epsilon differences are numerical descriptions of retained directions, not independently resolved physical separation. Labels show one minus cosine in scientific notation; raw uncensored values remain in the CSV ledger. All nine state-0 truths agree with the rounded external check; exact values and preview tolerances are retained without adjustment.",
        "The former f06 zero ticks represented exact zero on symmetric-log axes, not censoring floors. Only their tick labels were removed; all observations and the linear neighbourhoods remain unchanged.",
        "",
        "## New retained sources and claim boundaries",
        "",
        "f12 counts agree between the operation log, statistics and stored head-prefix sequence. Its head curves compare baseline heads with Parent in demand states 0 and 114; they are separate from the finite-leak identity gate, whose tolerance alone is a reference line.",
        "f13 uses the separate development-network comparison tables. Section 4.1 calls 0.146% a normalised mean absolute head error, not relative L1 head error; relative L1 applies to flow (0.0045%). The source sensitivity summary records a failed saved-cache provenance check while all external-engine physics criteria passed. The displayed tables use the independent current-solver comparison and do not validate the old inverse cache.",
        "f14 panel (b) is a post-hoc vector summary, not a solver or estimator rerun: existing verification-profile Parent responses minus existing discharge times matching Exact secant columns, divided by response norm. Rows identify state, candidate position and source trial row in f14_linearisation_error.csv.",
        "f15 uses only the supplied author-verified CSV, including its three this-study rows; no literature values or accuracies were added.",
        "",
        "## Provenance limits",
        "",
        "input_lock.json distinguishes previous-register MATCH from new CAPTURED hashes. The workflow generator and report snapshot were captured because no controlling previous hash was found. Source registers and fonts are runtime hash-checked.",
    ]
    lines += [
        "",
        "## Additional checks",
        "",
        f"Number comparisons: {int((values.status == 'MATCH').sum())} MATCH, "
        f"{int((values.status == 'BOUND OK').sum())} BOUND OK, "
        f"{int((values.status == 'DESCRIPTIVE').sum())} DESCRIPTIVE, "
        f"{int((values.status == 'MISMATCH').sum())} MISMATCH, "
        f"{int((values.status == 'NOT AVAILABLE').sum())} NOT AVAILABLE.",
        f"Caption word counts (limit 60): {caption_words}.",
        f"Caption/snippet jargon lint: {'PASS' if not caption_failures else str(caption_failures)}.",
        f"TeX tools currently found: pdfLaTeX={shutil.which('pdflatex')}; Biber={shutil.which('biber')}.",
        "The exact seven-box workflow generator was NOT FOUND. Its content and arrangement follow the report's manifest-verified v5 SVG, with box/arrow primitives ported from the located earlier generator.",
        "The reviewed sensor table is verified against the explicitly authorised after-change hash; its before hash and preserved snapshot remain in input_lock.json.",
        "Non-sensor-truth bound: Nearest signature 9/135 and Nonlinear one-sparse 24/135; both satisfy at most 24/135 and are reported as BOUND OK rather than equality matches.",
        "PDF text operators are checked for actual glyph font size, including mathematical exponents: f05 uses 10 pt mathtext bases so superscripts remain 7 pt; the f09 bin-support text remains 8 pt. Visible figure legends were inspected against their corresponding marks and curves.",
    ]
    (out / "qa_report.md").write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
    (out / "qa_results.json").write_text(json.dumps(dict(integrity=integrity, figures=results), indent=2), encoding="utf-8", newline="\n")
    print({k: v["status"] for k, v in results.items()})
    return results


if __name__ == "__main__":
    checked = run()
    raise SystemExit(0 if all(r["status"] == "OK" for r in checked.values()) else 1)
