# Historical and Exact figure package — 7 October 2026

Eight approved figures, exported separately for report (144 mm width, 350 dpi) and poster (240 mm width, 300 dpi).
Existing result packages, datasets, protocols and plotting files were not overwritten. No commit or push.

## Files

- `file_index.csv`: exact paths for every PNG/PDF/SVG, plotted CSV, caption and metadata.
- `saved_paths.md`: clickable absolute paths for all report/poster exports and plotted CSVs.
- `contact_sheet.png` and `contact_sheet_grayscale.png`: comparison previews.
- `05_plotted_data/`: self-contained plot inputs; rendering never reruns experiments.
- `06_captions/`: scientific interpretation and denominator qualifications.
- `07_metadata/`: sources, hashes, numerical gates and rendering/data QA.
- `computations/`: the three approved computations and retained audit readings.
- `evidence_sources.csv`, `computation_summary.json`, `MANIFEST.json`: provenance and computation accounting.
- `figure_companion.ipynb`: executed notebook with editable data-only plotting functions and all eight embedded figures.

## Figure status

| Figure | Status |
|---|---|
| network_45 | COMPLETE |
| epanet_validation_45 | COMPLETE |
| shortlist_coverage_45 | COMPLETE WITH CAVEAT |
| candidate_pool_45 | COMPLETE WITH CAVEAT |
| network_179 | COMPLETE |
| epanet_validation_179 | COMPLETE WITH CAVEAT |
| shortlist_coverage_179 | COMPLETE |
| candidate_pool_179 | COMPLETE WITH CAVEAT |

## Scientific boundaries

Historical n45/s12 and controlled Exact are distinct datasets and experimental scopes; absolute shortlist percentages are not a controlled network-size comparison.
Historical coverage uses the repaired authoritative route and 42,840 retained trials per method from 47,520 planned slots. Exclusions remain explicit.
Oracle MF is known-magnitude diagnostic ranking, non-deployable and not an accuracy ceiling or general upper bound.
The new P178 evaluation retains all 243 observations per method. All 1,215 method-observations pass the corrected numerical checks and overlapping nearest scores/ranks match. Ranking dtype is uint16.
BVLS audit initially flagged 94 rows by treating bound-roundoff coefficients as active. The initial reading is preserved in `computations/shortlist_179/initial_strict_support_audit/`; the corrected numerical activity test changes no fitted coefficients or rankings.
Independent Exact/EPANET resistance and head/flow gates pass. EPANET warning 6 (negative pressure under source-zero/elevation-zero assumptions) is retained: the no-warning gate fails. This is matched-equation algebraic validation, not physical pressure validation.
P is searched candidates; k is returned locations. P45 within the Exact pool study is not the historical n45 network. Every pool guarantees truth inclusion.
The historical pool figure uses nearest signature/Oracle; the Exact pool figure uses nearest signature/nonlinear one-sparse. No historical nonlinear pool experiment was performed.
Exact pool main curves display the explicitly optimistic tie endpoint. Fixed-nine references and retained seeded markers are distinct. Shading is the retained hierarchical 95% CI; marker bars are chain 5th–95th percentiles, not CIs.
No new bootstrap or nonlinear candidate-density run. Within-500-m values remain in plotted data only.

## Reproduce figures without experiments

```powershell
python scripts/visual_reports/build_legacy_poster_package.py --output results/final_report_figures_20261007_v1
```

The notebook uses the same CSV-only renderer. Use round-trip float parsing for EPANET values; errors are near floating-point precision.

## Reproduce approved computations into a new package

```powershell
python scripts/visual_reports/build_legacy_poster_package.py --compute --output results/<new-name> --epanet-python .tmp/legacy_epanet_env_20261007/Scripts/python.exe
```

The EPANET environment installs `requirements-external-validation.lock.txt` separately from the inverse/plot environment. Windows CPython 3.12.10 differs from the lock's original macOS CPython 3.12.13 reference; both actual environment records are retained.

## Recommended use

Poster: network_179, epanet_validation_179 (with warning caveat in caption), shortlist_coverage_179, candidate_pool_179. Add the historical shortlist if space permits or if continuity is central.
Final report: all eight, placed in historical/current sections with separate scope captions. Historical pool derivation is descriptive supplementary evidence; all raw numerical diagnostics belong in the appendix.

## Final-size review

PDF/SVG are vectors with embedded PDF TrueType fonts. PNGs were inspected in colour and grayscale; report minimum text is 7.5 pt, poster minimum 13 pt at the declared dimensions. Use the provided dimensions when inserting assets; regenerate for materially smaller boxes.
`07_metadata/qa_checks.json` reconciles plot data, annotations, ties/CIs, markers, topology, permutations, input hashes and output presence. Scientific warning/exclusion caveats remain even when package QA passes.
