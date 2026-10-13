"""Independent export and retained-row QA; uses no scientific execution code."""
# ruff: noqa: E501

import json
import re
import shutil
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

from inputs import HERE, frame, verify_all

sys.path.insert(0, str(HERE / "_vendor"))
import pandas as pd
import pypdfium2
from PIL import Image, ImageDraw, ImageOps
from pypdf import PdfReader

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
]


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
    for stem in STEMS:
        pdf, svg = out / f"{stem}.pdf", out / f"{stem}.svg"
        if not pdf.exists():
            results[stem] = dict(status="FLAGGED", reason=build_status.get(stem, "Not built yet"), width_mm=None, height_mm=None)
            continue
        page = PdfReader(pdf).pages[0]
        width, height = float(page.mediabox.width) * 25.4 / 72, float(page.mediabox.height) * 25.4 / 72
        root = ET.parse(svg).getroot()
        svg_text = " ".join("".join(t.itertext()) for t in root.iter() if t.tag.endswith("}text"))
        pdf_text = page.extract_text()
        (out / f"{stem}.extracted.txt").write_text(pdf_text, encoding="utf-8", newline="\n")
        tokens = BANNED.findall(svg_text + " " + pdf_text + " " + stem)
        fonts = pdf_fonts(page)
        fonts_ok = bool(fonts) and all(f["truetype_embedded"] and "TimesNewRoman" in f["name"].replace("-", "") for f in fonts)
        metadata = json.loads((out / f"{stem}.artists.json").read_text())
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
            not tokens
            and fonts_ok
            and abs(width - 144) <= 0.5
            and height <= 125.001
            and metadata["min_font_pt"] >= 7
            and not metadata["clipped_text"]
            and source_ok
        )
        results[stem] = dict(
            status="OK" if okay else "FLAGGED",
            width_mm=width,
            height_mm=height,
            jargon=tokens,
            fonts=fonts,
            fonts_ok=fonts_ok,
            source_points_match=source_ok,
            source_errors=source_errors,
            min_font_pt=metadata["min_font_pt"],
            clipped_text=metadata["clipped_text"],
            points_checked=len(metadata["points"]),
        )
    contact_sheet(out)
    values = pd.read_csv(out / "figure_values.csv") if (out / "figure_values.csv").exists() else pd.DataFrame()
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
        "Only retained CSV/JSON files were read. No hydraulic solves, estimators, refits, scoring or bootstrap runs were executed.",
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
        "## Known stop",
        "",
        "f04_signatures: the requested reference matrix contains 10 columns / nine unique physical sites, not P=178. No 178-candidate heatmap or nearest-neighbour statistics were fabricated. Provide an existing retained reference-state CSV for the full pool to resolve this.",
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
        f"{int((values.status == 'MISMATCH').sum())} MISMATCH, "
        f"{int((values.status == 'NOT AVAILABLE').sum())} NOT AVAILABLE.",
        f"Caption/snippet jargon lint: {'PASS' if not caption_failures else str(caption_failures)}.",
        f"TeX tools currently found: pdfLaTeX={shutil.which('pdflatex')}; Biber={shutil.which('biber')}.",
        "The exact seven-box workflow generator was NOT FOUND. Its content and arrangement follow the report's manifest-verified v5 SVG, with box/arrow primitives ported from the located earlier generator.",
        "The reviewed sensor table is verified against the explicitly authorised after-change hash; its before hash and preserved snapshot remain in input_lock.json.",
    ]
    (out / "qa_report.md").write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
    (out / "qa_results.json").write_text(json.dumps(dict(integrity=integrity, figures=results), indent=2), encoding="utf-8", newline="\n")
    print({k: v["status"] for k, v in results.items()})
    return results


if __name__ == "__main__":
    run()
