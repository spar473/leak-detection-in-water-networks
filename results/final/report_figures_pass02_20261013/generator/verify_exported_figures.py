#!/usr/bin/env python3
"""Inspect the exported PDFs, render them, and make an independent A4 proof.

Uses PyMuPDF only for retained-PDF inspection and new QA artifacts. Does not
open or alter any manuscript. No hydraulic/inverse implementation imports.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

import numpy as np
import pandas as pd
from PIL import Image, ImageOps


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=Path, required=True)
    parser.add_argument("--package", type=Path, required=True)
    parser.add_argument("--pdf-tools", type=Path, required=True)
    args = parser.parse_args()
    repo, package = args.repo.resolve(), args.package.resolve()
    assert package.is_relative_to(repo / "results")
    sys.path.insert(0, str(args.pdf_tools.resolve()))
    import pymupdf

    report_path = package / "qa/exported_artifact_checks.json"
    if report_path.exists():
        raise FileExistsError("Refusing to overwrite completed export QA")
    manifest = json.loads((package / "figure_manifest_paper.json").read_text(encoding="utf-8"))
    check = {"pdf_tool_version": pymupdf.VersionBind, "figures": {}}
    proof = pymupdf.open()
    mm = 72 / 25.4
    for figure in manifest["figures"]:
        stem = figure["id"]
        pdf_path = package / f"figures/{stem}.pdf"
        with pymupdf.open(pdf_path) as document:
            assert len(document) == 1
            page = document[0]
            size = [page.rect.width / mm, page.rect.height / mm]
            assert np.allclose(size, figure["size_mm"], atol=0.001, rtol=0)
            assert len(page.get_images()) == 0, "Vector figure must not be a flattened raster"
            fonts = []
            for font in page.get_fonts():
                extracted = document.extract_font(font[0])
                assert extracted[-1], f"Font not embedded: {font}"
                fonts.append({"name": font[3], "type": font[2], "embedded_bytes": len(extracted[-1])})
            assert fonts
            words = page.get_text("words")
            assert words and all(pymupdf.Rect(w[:4]).intersects(page.rect) for w in words)
            text = page.get_text()
            required = (
                ["Parent", "Exact", "Map", "770", "869", "179", "259", "45", "61"]
                if stem.startswith("fig01")
                else ["PN0192", "PN0520", "0.997963578386818", "S12"]
            )
            assert all(t in text for t in required), "Missing export text"
            drawings = page.get_drawings()
            role_counts = {}
            if stem.startswith("fig01"):
                coral = np.array([216, 87, 42]) / 255
                count = sum(d["fill"] is not None and np.allclose(d["fill"], coral, atol=1e-5) for d in drawings)
                assert count == 29, f"Expected 27 truth discs + 2 legend discs, found {count}"
                role_counts["truth_discs_including_two_legend_discs"] = count
            svg = ET.parse(package / f"figures/{stem}.svg").getroot()
            svg_text = list(svg.iter("{http://www.w3.org/2000/svg}text"))
            assert svg_text and not list(svg.iter("{http://www.w3.org/2000/svg}image"))
            with Image.open(package / f"figures/{stem}.png") as raster:
                expected_pixels = np.array(figure["size_mm"]) / 25.4 * 350
                assert np.allclose(raster.size, expected_pixels, atol=1, rtol=0)
                if raster.mode == "RGBA":
                    assert raster.getchannel("A").getextrema() == (255, 255)
                assert np.allclose(raster.info["dpi"], [350, 350], atol=0.1)
                pixels = list(raster.size)
            render_path = package / f"qa/{stem}_rendered_from_pdf.png"
            page.get_pixmap(dpi=200, alpha=False).save(render_path)
            with Image.open(render_path) as render:
                ImageOps.grayscale(render).save(package / f"qa/{stem}_pdf_grayscale.png")
            proof_page = proof.new_page(width=210 * mm, height=297 * mm)
            left = (210 - figure["size_mm"][0]) / 2 * mm
            top = 35 * mm
            figure_rect = pymupdf.Rect(left, top, left + page.rect.width, top + page.rect.height)
            proof_page.show_pdf_page(figure_rect, document, 0)
            proof_page.insert_font(fontname="p4p", fontfile=manifest["font"]["path"])
            proof_page.insert_text(
                (25 * mm, 20 * mm), "Independent A4 placement proof — not a manuscript build", fontname="p4p", fontsize=9
            )
            caption_rect = pymupdf.Rect(left, figure_rect.y1 + 4 * mm, left + page.rect.width, figure_rect.y1 + 64 * mm)
            spare = proof_page.insert_textbox(caption_rect, figure["caption"], fontname="p4p", fontsize=9, lineheight=1.25)
            assert spare >= 0, "Caption does not fit proof box"
            check["figures"][stem] = {
                "page_count": 1,
                "size_mm": size,
                "embedded_fonts": fonts,
                "raster_images_in_pdf": 0,
                "vector_drawings": len(drawings),
                "svg_selectable_text_elements": len(svg_text),
                "png_pixels": pixels,
                "png_dpi": 350,
                "required_text_present": True,
                "role_counts": role_counts,
                "caption_and_figure_height_mm_in_proof": figure["size_mm"][1] + 4 + 60 - spare / mm,
            }
    proof.save(package / "qa/placement_proof_A4.pdf")
    for i, page in enumerate(proof):
        page.get_pixmap(dpi=160, alpha=False).save(package / f"qa/placement_proof_page_{i + 1}.png")
    proof.close()
    # Independently verify saved table values against retained tensor, not a plot trace.
    table = pd.read_csv(package / "tables/reference_signature_profiles.csv", float_precision="round_trip")
    retained = np.load(repo / "data/network_design/titahi_bay_gloaming_hill/sensitivity_validation/A_parent.npy")
    for candidate, column in (("C4", 3), ("C5", 4)):
        assert np.array_equal(table[f"{candidate}_raw_m_per_m3s"], retained[0, :, column])
        unit = retained[0, :, column] / np.linalg.norm(retained[0, :, column])
        assert np.allclose(table[f"{candidate}_unit_norm"], unit, atol=2e-16, rtol=0)
    source = json.loads((package / "source_manifest.json").read_text(encoding="utf-8"))
    for name, entry in source["files"].items():
        path = Path(name) if Path(name).is_absolute() else repo / name
        assert hashlib.sha256(path.read_bytes()).hexdigest() == entry["sha256"]
    check["independent_table_vs_retained_tensor_check"] = "PASS"
    check["registered_sources_preserved"] = len(source["files"])
    report_path.write_text(json.dumps(check, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(check, indent=2))


if __name__ == "__main__":
    main()
