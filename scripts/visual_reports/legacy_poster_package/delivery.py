"""Package index and manifest; no experiments occur here."""

from __future__ import annotations

import json
from datetime import datetime, timezone

import pandas as pd

from .common import FIGURES, ROOT, environment, git_info, sha256, write_json


def finalize(out):
    sources, files, statuses = [], [], {}
    input_hashes = {}
    for name in FIGURES:
        meta = json.loads((out / "07_metadata" / f"{name}.json").read_text())
        statuses[name] = meta["status"]
        for source, digest in meta["sources"].items():
            input_hashes[source] = digest
            sources.append({"figure": name, "evidence_role": meta["evidence_role"], "source": source, "sha256": digest})
        for surface in ("report", "poster"):
            files.append(
                {
                    "figure": name,
                    "surface": surface,
                    "status": meta["status"],
                    **{ext: f"{surface}/{name}.{ext}" for ext in ("png", "pdf", "svg")},
                    **{f"absolute_{ext}": (out / surface / f"{name}.{ext}").as_posix() for ext in ("png", "pdf", "svg")},
                    "plotted_data_csv": f"05_plotted_data/{name}.csv",
                    "absolute_plotted_data_csv": (out / "05_plotted_data" / f"{name}.csv").as_posix(),
                    "caption": f"06_captions/{name}.md",
                    "metadata": f"07_metadata/{name}.json",
                }
            )
    raw_metadata = out / "raw_networks/metadata.json"
    if raw_metadata.exists():
        for variant in json.loads(raw_metadata.read_text(encoding="utf-8"))["variants"]:
            for source, digest in {variant["source_csv"]: variant["source_sha256"], **variant.get("sources", {})}.items():
                input_hashes[source] = digest
                sources.append(
                    {"figure": variant["name"], "evidence_role": "retained network topology", "source": source, "sha256": digest}
                )
    pd.DataFrame(sources).to_csv(out / "evidence_sources.csv", index=False)
    pd.DataFrame(files).to_csv(out / "file_index.csv", index=False)
    path_lines = ["# Exact saved figure paths", "", "| Figure | Report exports | Poster exports | Plotted data |", "|---|---|---|---|"]
    for name in FIGURES:
        exports = {
            surface: " ".join(f"[{ext.upper()}]({(out / surface / f'{name}.{ext}').as_posix()})" for ext in ("png", "pdf", "svg"))
            for surface in ("report", "poster")
        }
        data_link = f"[CSV]({(out / '05_plotted_data' / f'{name}.csv').as_posix()})"
        path_lines.append(f"| {name} | {exports['report']} | {exports['poster']} | {data_link} |")
    (out / "saved_paths.md").write_text("\n".join(path_lines) + "\n", encoding="utf-8")
    computations = {
        "approved_computations": 3,
        "epanet_179": json.loads((out / "computations/epanet_179/validation_summary.json").read_text()),
        "shortlist_179": json.loads((out / "computations/shortlist_179/summary.json").read_text()),
        "candidate_pool_45": json.loads((out / "07_metadata/candidate_pool_45.json").read_text()),
        "historical_extraction": json.loads((out / "computations/historical_45/extraction_summary.json").read_text()),
        "nonlinear_candidate_density_rerun": False,
        "historical_nonlinear_pool_experiment": False,
        "evaluation_tuning": False,
        "authoring_corrections": [
            "state-index schema uses state/tensor_position; fixed before scoring",
            "reviewed chain table lacks P178; endpoint read from retained primary tables",
            "strict positive-support BVLS audit replaced by floating-bound activity audit; initial reading retained, no fits rerun",
            "CSV round_trip parsing required to preserve tiny matched-equation EPANET discrepancies",
        ],
    }
    write_json(out / "computation_summary.json", computations)
    lines = [
        "# Historical and Exact figure package — 7 October 2026",
        "",
        "Eight approved figures, exported separately for report (144 mm width, 350 dpi) and poster (240 mm width, 300 dpi).",
        "Existing result packages, datasets, protocols and plotting files were not overwritten. No commit or push.",
        "",
        "## Files",
        "",
        "- `file_index.csv`: exact paths for every PNG/PDF/SVG, plotted CSV, caption and metadata.",
        "- `saved_paths.md`: clickable absolute paths for all report/poster exports and plotted CSVs.",
        "- `contact_sheet.png` and `contact_sheet_grayscale.png`: comparison previews.",
        "- `05_plotted_data/`: self-contained plot inputs; rendering never reruns experiments.",
        "- `06_captions/`: scientific interpretation and denominator qualifications.",
        "- `07_metadata/`: sources, hashes, numerical gates and rendering/data QA.",
        "- `computations/`: the three approved computations and retained audit readings.",
        "- `evidence_sources.csv`, `computation_summary.json`, `MANIFEST.json`: provenance and computation accounting.",
        "- `figure_companion.ipynb`: executed notebook with editable data-only plotting functions and all eight embedded figures.",
        "",
        "## Figure status",
        "",
        "| Figure | Status |",
        "|---|---|",
    ]
    lines += [f"| {name} | {status} |" for name, status in statuses.items()]
    lines += [
        "",
        "## Scientific boundaries",
        "",
        "Historical n45/s12 and controlled Exact are distinct datasets and experimental scopes; absolute"
        " shortlist percentages are not a controlled network-size comparison.",
        "Historical coverage uses the repaired authoritative route and 42,840 retained trials per method"
        " from 47,520 planned slots. Exclusions remain explicit.",
        "Oracle MF is known-magnitude diagnostic ranking, non-deployable and not an accuracy ceiling or general upper bound.",
        "The new P178 evaluation retains all 243 observations per method. All 1,215 method-observations "
        "pass the corrected numerical checks and overlapping nearest scores/ranks match. Ranking dtype "
        "is uint16.",
        "BVLS audit initially flagged 94 rows by treating bound-roundoff coefficients as active. The "
        "initial reading is preserved in `computations/shortlist_179/initial_strict_support_audit/`; the"
        " corrected numerical activity test changes no fitted coefficients or rankings.",
        "Independent Exact/EPANET resistance and head/flow gates pass. EPANET warning 6 (negative "
        "pressure under source-zero/elevation-zero assumptions) is retained: the no-warning gate fails. "
        "This is matched-equation algebraic validation, not physical pressure validation.",
        "P is searched candidates; k is returned locations. P45 within the Exact pool study is not the "
        "historical n45 network. Every pool guarantees truth inclusion.",
        "The historical pool figure uses nearest signature/Oracle; the Exact pool figure uses nearest "
        "signature/nonlinear one-sparse. No historical nonlinear pool experiment was performed.",
        "Exact pool main curves display the explicitly optimistic tie endpoint. Fixed-nine references "
        "and retained seeded markers are distinct. Shading is the retained hierarchical 95% CI; marker "
        "bars are chain 5th–95th percentiles, not CIs.",
        "No new bootstrap or nonlinear candidate-density run. Within-500-m values remain in plotted data only.",
        "",
        "## Reproduce figures without experiments",
        "",
        "```powershell",
        f"python scripts/visual_reports/build_legacy_poster_package.py --output {out.relative_to(ROOT).as_posix()}",
        "```",
        "",
        "The notebook uses the same CSV-only renderer. Use round-trip float parsing for EPANET values; "
        "errors are near floating-point precision.",
        "",
        "## Reproduce approved computations into a new package",
        "",
        "```powershell",
        "python scripts/visual_reports/build_legacy_poster_package.py --compute --output "
        "results/<new-name> --epanet-python .tmp/legacy_epanet_env_20261007/Scripts/python.exe",
        "```",
        "",
        "The EPANET environment installs `requirements-external-validation.lock.txt` separately from the"
        " inverse/plot environment. Windows CPython 3.12.10 differs from the lock's original macOS "
        "CPython 3.12.13 reference; both actual environment records are retained.",
        "",
        "## Recommended use",
        "",
        "Poster: network_179, epanet_validation_179 (with warning caveat in caption), "
        "shortlist_coverage_179, candidate_pool_179. Add the historical shortlist if space permits or if"
        " continuity is central.",
        "Final report: all eight, placed in historical/current sections with separate scope captions. "
        "Historical pool derivation is descriptive supplementary evidence; all raw numerical diagnostics"
        " belong in the appendix.",
        "",
        "## Final-size review",
        "",
        "PDF/SVG are vectors with embedded PDF TrueType fonts. PNGs were inspected in colour and "
        "grayscale; report minimum text is 7.5 pt, poster minimum 13 pt at the declared dimensions. Use "
        "the provided dimensions when inserting assets; regenerate for materially smaller boxes.",
        "`07_metadata/qa_checks.json` reconciles plot data, annotations, ties/CIs, markers, topology, "
        "permutations, input hashes and output presence. Scientific warning/exclusion caveats remain "
        "even when package QA passes.",
    ]
    (out / "README.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    code_hashes = {p.relative_to(ROOT).as_posix(): sha256(p) for p in (ROOT / "scripts/visual_reports/legacy_poster_package").glob("*.py")}
    for p in (ROOT / "scripts/visual_reports/build_legacy_poster_package.py", ROOT / "tests/test_legacy_poster_package.py"):
        code_hashes[p.relative_to(ROOT).as_posix()] = sha256(p)
    output_hashes = {
        p.relative_to(out).as_posix(): {"sha256": sha256(p), "bytes": p.stat().st_size}
        for p in out.rglob("*")
        if p.is_file() and p.name != "MANIFEST.json"
    }
    manifest = {
        "package": out.name,
        "created_at_utc": datetime.now(timezone.utc).isoformat(),
        "git": git_info(),
        "environment": environment(),
        "approval": "User Stage 2 approval dated 2026-10-07; exactly three scientific computations, no commit/push",
        "statuses": statuses,
        "input_sha256": input_hashes,
        "code_sha256": code_hashes,
        "outputs": output_hashes,
        "epanet_environment": json.loads((out / "computations/epanet_179/run_config.json").read_text())["environment"],
        "render_requires_experiments": False,
        "qa": json.loads((out / "07_metadata/qa_checks.json").read_text())["passed"],
    }
    write_json(out / "MANIFEST.json", manifest)
    print(f"Manifest: {len(input_hashes)} source paths, {len(output_hashes)} outputs", flush=True)
