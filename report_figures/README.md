# Final report figure package

All fourteen figures are rendered from retained data. f04_signatures uses the user-specified top-level Exact-network sensitivity tensor of shape (3, 12, 178), verified against its G0 summary and manifest. The package never calls a solver, estimator, scoring routine, refit or bootstrap. No report text or retained result is edited.

## Run

From the repository root, using Python 3.12 and the existing .venv:

```powershell
.venv/Scripts/python.exe -m pip install --target report_figures/_vendor -r report_figures/requirements-qa.txt
.venv/Scripts/python.exe report_figures/make_all.py
.venv/Scripts/python.exe report_figures/qa.py
```

The PDF QA dependencies are package-local and ignored by Git; they do not modify .venv. Existing NumPy, pandas, Matplotlib and Pillow are used. Times New Roman files are read from their existing hash-checked repository location. No fallback font is allowed.

make_all.py overwrites only its declared outputs within report_figures/out/. It verifies pinned inputs before writing. Exit code 0 means all fourteen figures built. Exit code 2 means a declared figure stop was encountered; other supported figures and QA are still delivered. Any changed input hash fails loudly before an export is overwritten. Do not refresh input_lock.json to bypass drift. inventory_sources.py is the one-time capture utility, not a build prerequisite.

For a separate reproducibility check:

```powershell
.venv/Scripts/python.exe report_figures/make_all.py --out report_figures/repro_check
```

The report authority is the user-attached FINAL-ENGSCI700-Report-ESB-formatted.zip. Its main.tex is byte-identical to the earlier ESB ZIP and is retained at reference/report_main.tex. input_lock.json records both the attached archive hash and member name. The requested final_report/ extraction is absent; no original report directory was created or edited.

## Figure mapping

All stems below have a same-named .py file exposing build(out_dir). Full input paths, SHA-256 values and retained generator functions are in INVENTORY.md and input_lock.json. The numerical outputs are PDF/SVG/300-dpi PNG under out/ with matching stems.

| Figure | Script | Inputs (lock keys) | Output |
|---|---|---|---|
| Workflow | f02_methodology_workflow.py | workflow drawing source | f02_methodology_workflow |
| Networks | f03_networks.py | nodes, pipes, exact_nodes, exact_pipes, map_nodes, map_paths, sensors, truths | f03_networks |
| Signatures | f04_signatures.py | signature_tensor, signature_states, signature_columns, signature_sensors, signature_diagnostics, signature_gate | f04_signatures |
| Fidelity and cost | f05_fidelity_cost.py | fidelity | f05_fidelity_cost |
| Discharge error | f06_discharge_error.py | discharge; magnitude and p9_metrics for checks | f06_discharge_error |
| Candidate pool | f07_candidate_pool.py | pool, contrast | f07_candidate_pool |
| Truth groups | f08_truth_groups.py | groups | f08_truth_groups |
| SNR accuracy | f09_snr_accuracy.py | snr, support; attractor for checks | f09_snr_accuracy |
| Sensor subsets | f10_sensor_subsets.py | subsets; sensor_mechanism, sensor_summary, sensor_claims for checks | f10_sensor_subsets |
| Coverage and burden | f11_coverage_burden.py | coverage | f11_coverage_burden |
| Reduction sequence | f12_reduction_sequence.py | reduction_operations, reduction_statistics, reduction_curve, reduction_gate, hydraulic_summary, exact_nodes, exact_pipes | f12_reduction_sequence |
| Forward verification | f13_forward_verification.py | epanet_heads, epanet_columns, epanet_summary, epanet_sensitivity_summary, epanet_inverse | f13_forward_verification |
| Leak size | f14_leak_size.py | leak_accuracy, leak_signals, leak_trials, signature_tensor, signature_states, signature_columns | f14_leak_size |
| Literature evaluation design | f15_lit_evaluation_design.py | literature_design | f15_lit_evaluation_design |

## QA and integration

out/qa_report.md reports every requested number comparison and both report-table checks. figure_values.csv identifies source rows, rounding tolerance and whether each number is plotted, report context or a source-validation comparison. Signature statistics for all three demand states are recorded as DESCRIPTIVE. External rounded preview values are compared separately. Bound checks use BOUND OK rather than equality matches.

qa.py independently reads PDF fonts and page geometry, extracts PDF and SVG text for jargon lint, verifies font sizes and clipping metadata, and compares recorded plotted coordinates with their retained CSV rows. Contact sheets are rasterised from delivered PDFs, with individual pdf_preview.png files for inspection. out/output_manifest.json hashes the delivered files; output timestamps can vary without changing plotted data. Exact figure dimensions are 144 mm wide, 55 mm high for the workflow, 70 mm for other single-row figures, 90 mm for signatures, 118 mm for the two tall figures, and 75 mm for the literature comparison.

captions_draft.tex contains one caption draft per figure. integration_snippets.tex has all fourteen ready-to-paste figure environments, including the resolved signature figure. It preserves existing labels and gives suggested references for all eight added figures. Check placement and references manually before integration. No final-report compile or section-page count is claimed: pdfLaTeX and Biber are unavailable on PATH.

ARCHIVE_PLAN.md and archive_references.csv are proposals only. Several superseded visual packages remain active data/font dependencies and cannot be moved while these pinned paths are in use.

## 14 October 2026 refinement

The signature plot uses only top-level files in 01_sensitivity_pool178, never attempt_01 files. Panels (a), (b) and (c) show tensor position 0 (demand state 195); other-state summaries remain in the CSVs. Panel (b) shows two ECDFs with an explicitly labelled 1e-12 display floor and upper limit 1. Panel (c) contrasts the least-similar sensor-node truth and most-similar non-sensor truth with their own nearest competitors. f04_truth_nearest.csv lists all nine truths in all three states. The uncensored values are unchanged. Very small separations describe computed directions, without independently resolving physical differences.

f05 uses Times mathtext powers; 10 pt base glyphs preserve 7 pt exponents. f06 removes the original genuine-zero tick labels without censoring observations or changing the symmetric-log transform. f07 contrasts are inside the panels, and f08 noisy tick labels have leading zeros. PDF QA checks actual glyph sizes, including exponents, and numerical minus signs.

## Additional retained-data figures

f12 ports operation-sequence and head-prefix plotting from the a4 generator, verifying operation counts and the final graph's 45 protected nodes plus 134 unprotected junctions of degree at least three. The head curves use baseline demand states 0 and 114 against Parent; they do not reuse the distinct finite-leak gate values as head differences.

f13 ports the development-network parity design from legacy_poster_package/render.py and uses original comparison CSV/JSON files directly. The report's head statistic is normalised MAE, whereas relative L1 describes flow. The sensitivity summary's saved-cache provenance failure is disclosed in qa_report.md; no old inverse cache is treated as verified.

f14 shows existing noiseless Top-1 summaries and a post-hoc linearisation-error calculation from existing finite-leak responses, true discharges and matching Exact secant columns. No solves or estimator/scoring calls occur. f14_linearisation_error.csv identifies the state, candidate position and source trial row for every point.

f15 reads only the author's supplied inputs_external/lit_evaluation_design.csv. The original CSV is byte-preserved and pinned; no studies or values are added. Every caption is at most 60 words. The four f08 panels remain intact.
