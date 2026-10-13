# Final report figure QA

Input integrity: **PASS**.

Only retained CSV/JSON files were read. No hydraulic solves, estimators, refits, scoring or bootstrap runs were executed.

## Figure status

| Figure | Status | Canvas (mm) | Finding |
|---|---|---|---|
| f02_methodology_workflow | OK | 144.0 × 70.0 | PDF/SVG text, embedded Times, width, font size and retained plotted points checked |
| f03_networks | OK | 144.0 × 70.0 | PDF/SVG text, embedded Times, width, font size and retained plotted points checked |
| f04_signatures | FLAGGED | — | Not built yet |
| f05_fidelity_cost | OK | 144.0 × 70.0 | PDF/SVG text, embedded Times, width, font size and retained plotted points checked |
| f06_discharge_error | OK | 144.0 × 70.0 | PDF/SVG text, embedded Times, width, font size and retained plotted points checked |
| f07_candidate_pool | OK | 144.0 × 70.0 | PDF/SVG text, embedded Times, width, font size and retained plotted points checked |
| f08_truth_groups | OK | 144.0 × 118.0 | PDF/SVG text, embedded Times, width, font size and retained plotted points checked |
| f09_snr_accuracy | OK | 144.0 × 118.0 | PDF/SVG text, embedded Times, width, font size and retained plotted points checked |
| f10_sensor_subsets | OK | 144.0 × 70.0 | PDF/SVG text, embedded Times, width, font size and retained plotted points checked |
| f11_coverage_burden | OK | 144.0 × 70.0 | PDF/SVG text, embedded Times, width, font size and retained plotted points checked |

## Number checks

Source rows below are 1-based CSV lines including the header. Derived comparisons identify all contributing rows. Values remain unchanged. MISMATCH stops the affected figure. Descriptive summaries do not rescore trials or refit anything.

Number checks pending.

## Grayscale and visual proof

contact_sheet.png and contact_sheet_gray.png are rasterised from the delivered PDFs. Per-figure pdf_preview.png files are also retained. Automated checks do not replace visual review.

## Integration and compile

Original main.tex is untouched. The named ESB ZIP was found in Downloads; reference/report_main.tex is its byte-preserved main.tex. Both requested tables are checked from that snapshot. pdfLaTeX and Biber are not on PATH; optional compilation and section-page counts are NOT AVAILABLE.

## Known stop

f04_signatures: the requested reference matrix contains 10 columns / nine unique physical sites, not P=178. No 178-candidate heatmap or nearest-neighbour statistics were fabricated. Provide an existing retained reference-state CSV for the full pool to resolve this.

## Provenance limits

input_lock.json distinguishes previous-register MATCH from new CAPTURED hashes. The workflow generator and report snapshot were captured because no controlling previous hash was found. Source registers and fonts are runtime hash-checked.
