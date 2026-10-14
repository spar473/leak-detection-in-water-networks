# P4P Pass 02A complete handback ? 13 October 2026

**Verdict: primary asset READY FOR PRISM IMPORT at 160 mm width.** Final source-backed vector triptych and previews are in this `release/` directory. No integration has been performed; placed manuscript pagination remains pending.

## Delivered assets and insertion recommendation

| Asset | Files | Print size | Recommendation |
|---|---|---|---|
| Parent / Exact / controlled Map triptych | [PDF](figures/fig01_parent_exact_map.pdf), [SVG](figures/fig01_parent_exact_map.svg), [350 dpi PNG](figures/fig01_parent_exact_map.png) | 160 ? 91 mm | Section 3.2, after the network construction/representation description; refer to it in Section 3.6 |
| Distinct-site reference signatures | [PDF](figures/sfig01_reference_signature_alignment.pdf), [SVG](figures/sfig01_reference_signature_alignment.svg), [350 dpi PNG](figures/sfig01_reference_signature_alignment.png) | 140 ? 89 mm | **APPENDIX**, optional cross-reference from Section 3.4.2 or Discussion |
| A4 proof | [Independent placement PDF](qa/placement_proof_A4.pdf) | A4; figures at stated widths | Size/caption proof only; not a manuscript build |

The primary figure plus supplied 9 pt caption occupies approximately 131.5 mm of vertical space in the independent proof. Avoid shrinking the triptych below its reviewed 160 mm width without repeating print-size QA. The 34-page `main-9.pdf` is the working snapshot; no earlier main-8 layout was assumed authoritative.

## Verified design and identity findings

| Arm | Nodes | Links | Link meaning | Common roles |
|---|---:|---:|---|---|
| Parent | 770 | 869 | physical model pipe representatives; solid retained polylines | source 1, sensors 12, physical truths 9 |
| Exact | 179 | 259 | equivalent hydraulic links; dashed schematic straight chords | source 1, sensors 12, physical truths 9 |
| Map | 45 | 61 | approximate route-derived links; dotted Parent-path segments | source 1, sensors 12, physical truths 9 |

All retained node coordinates and parent indices match their crosswalk identities, all graphs are connected, and all 61 Map paths and 259 Exact provenance trees passed checks. Map routes refer to 282 distinct Parent pipes and may overlap; they are not a partition of all 770 nodes or 869 pipes. Historical Semester 1 n45 was not used.

There are 10 raw candidate records but nine distinct physical sites. C6/C9 share PN0466 and are drawn once. Four combined sensor/truth markers occur at **PN0019, PN0048, PN0466, PN0520**. Each panel has 17 distinct sensor/truth locations plus the source. The exported PDF contains all 27 truth discs across the panels (29 including two legend examples).

Projection: common north-up EPSG:3857 with one Parent origin, equal aspect and shared extents. Distances on the axes are projected offsets. Retained route/node endpoint offsets up to 1.325 projected m are preserved and disclosed; none was silently snapped.

## Primary caption, ready for manuscript use

Controlled network representations of the synthetic, uncalibrated GIS-informed Titahi Bay/Gloaming Hill model: (a) Parent, 770 nodes and 869 physical model pipes; (b) Exact, 179 retained nodes and 259 equivalent hydraulic links, shown schematically as straight lines rather than physical pipe routes; and (c) Map, 45 nodes and 61 approximate route-derived links, drawn using their retained Parent-path crosswalks. All panels share the same Web Mercator projection, extent and orientation. Symbols identify the common source, 12 sensors and nine distinct physical truth sites; the four sensor/truth co-locations use combined square-and-disc symbols. Candidate records C6 and C9 share PN0466, which is displayed once. The controlled Map is distinct from the historical Semester 1 45-node benchmark.

[Plain text caption](fig01_parent_exact_map_caption.txt). Secondary caption is [here](sfig01_reference_signature_alignment_caption.txt).

## Optional diagnostic decision: APPENDIX

The independent retained-data check supports C4/PN0192 versus C5/PN0520 at tensor index 0 / Parent base demand 0.721273 L/s. Stored cosine is **0.997963578386818**; recomputation from individually unit-norm columns across 12 sensors gives **0.9979635783868182**, within floating-point rounding. The tensor contains 40,440/40,440 finite entries; the figure uses exactly two 12-sensor columns at the one reference state. Forward added-demand step is 10?? m?/s; the corrected physical interpretation is model **head-drop secants**, not exact derivatives.

C4/C5 are distinct sites in the nine-site deduplicated identity table. C6/C9 are the same physical location and are not used as an ambiguous pair of locations. Their retained Parent columns are bit-identical in all 337 stored states.

The profile/difference view adds an interpretable example of finite-step alignment but is secondary to the methods narrative. Appendix placement retains that benefit without using main-text space or implying a headline cause. High cosine establishes neither structural non-identifiability nor a causal explanation for missed localisations. No new solves, inference or algorithm changes were used.

## Provenance and reproduction

Branch `s2-research-final`, HEAD `33bde9dfb0c29ff4643a482b08c5eecc50884d73`; nothing committed or pushed. Working manuscript SHA-256: `a2f021967835d92176e3a6c33bfe29740be75832590f6b07790b2b7d976bbb4a`.

[FIGURE_PROVENANCE.md](FIGURE_PROVENANCE.md) records the original paths, projection, identities, geometry caveats, source authority, style, exact generation command and print dimensions. [source_manifest.json](source_manifest.json) records 111 source/code entries with hashes; seven retained manifests verify **91/91 file entries**. [EVIDENCE_MATRIX.md](EVIDENCE_MATRIX.md) / [CSV](evidence_matrix.csv) contain claim-level verification. [VERIFICATION.json](VERIFICATION.json) and [export QA](qa/exported_artifact_checks.json) contain the numerical and artifact checks.

Run from `C:/Users/User/Documents/P4P`, choosing a destination that does not exist:

```powershell
python -B results/final/report_figures_pass02_20261013/release/generator/build_pass02a.py --repo . --out results/final/report_figures_pass02_rebuild_20261013
```

Delivered generation and independent PDF-QA code are under `generator/`. The final generator was replayed to a fresh QA directory: both PNGs and all six derived CSV tables match release bytes. The source repository and retained datasets are required to reproduce the exports; they are not duplicated in the delivery ZIP.

| Reviewed export | SHA-256 |
|---|---|
| `fig01_parent_exact_map.pdf` | `63e8bf008b129c2bb8d55ccc403575002311a55c42fd6c13649e8a9ab794d3ca` |
| `fig01_parent_exact_map.svg` | `e05a81b8fedba9702cf6654697884dfb51af88be80f9f25a9ec298cc70a4db89` |
| `fig01_parent_exact_map.png` | `596e0adc0f9d2f560a5119c5b8be573801af92a51dfdcc3a7e8454c826262846` |
| `sfig01_reference_signature_alignment.pdf` | `ca4d5c25cd1f4e5f1bc4881a681edc2057c6160d13962d300f07d7b4f4bc73b5` |
| `sfig01_reference_signature_alignment.svg` | `f339d8de7771642eff8e68020f9798dda08d4bbca51b5ea1dfe4295389120e1f` |
| `sfig01_reference_signature_alignment.png` | `183c501bfeddf5da896a662f8811bb41dce0bf9313d699972731657c24bef644` |

All substantive output hashes are in [SHA256SUMS.txt](SHA256SUMS.txt) / [output_manifest.json](output_manifest.json); their own self-hashes are intentionally excluded to avoid circularity.

## Verification and material limitations

- Independent exported-PDF inspection: PASS; one page per figure, exact requested dimensions, embedded fonts, selectable text, zero raster images. PDF renders and grayscale renders inspected; combined role markers and line patterns remain distinguishable. No colour-vision simulation was performed; hue-independent encodings were checked.
- SVG: selectable text and vector paths, no embedded raster image; DejaVu Sans is needed for identical external rendering. PDF embeds the fonts and is preferred for import.
- PNG: 350 dpi, opaque white, primary 2204 ? 1253 pixels; secondary 1929 ? 1226.
- Existing figure tests: **19 passed in 2.02 s**. Targeted Ruff on new generator/QA code: PASS. `git diff --check`: PASS; tracked diff is empty.
- Repository-wide Ruff: **623 findings in unchanged files**, recorded in `qa/repository_ruff.txt`; no cleanup was attempted. Full pytest was not run because the research suite can execute numerical solver/experiment paths beyond this authorized figure task. No clean full-suite claim is made.
- The embedded historical Parent-manifest hash in Map metadata differs from the current Parent manifest; its Parent-network JSON hash matches. Direct file-level manifests and identity/path checks passed. This provenance gap is disclosed, not repaired or assigned an unverified cause.
- Final placed Prism layout, page count after insertion and numbering remain **PENDING**. The independent A4 proof is not a manuscript build.

## Scope and preservation

Only new files under `results/final/report_figures_pass02_20261013/` were intentionally added. Existing tracked files, source datasets, frozen figure/evidence manifests and numerical authorities are unchanged; registered source hashes rechecked successfully. The three pre-existing untracked items remain untouched. Parent-level exports are superseded drafts retained for QA; only `release/` and its ZIP are deliverables. No source cleanup/deletion, experiment reruns, accuracy-protocol recalculation, correction/refreeze, manuscript/Prism/bibliography edits, branch switch, commit, push or merge occurred. No integration is requested or attempted; work stops at this handback.
