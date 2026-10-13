# Verification boundary

Full repository pytest is deliberately not run: it executes hydraulic solvers and estimators and writes beyond this package, contrary to this task's hard rules. This package is checked by retained-input hashes, source-to-artist ledgers, independent numeric checks, PDF/SVG inspection, rendering, syntax compilation and targeted Ruff. No scientific tests, scoring, resampling or experiments are invoked.

Phase 0: numerical inputs matched applicable retained registers. Previously unregistered resources are explicitly CAPTURED. Syntax compilation and targeted Ruff passed; git diff --check passed. The report ZIP is read directly from Downloads and main.tex is retained byte-for-byte under reference/; the requested extracted directory is absent.

New dependencies pypdf 6.20.1 and pypdfium2 5.14.0 were installed only into ignored report_figures/_vendor for PDF QA. The project environment was not modified.

Phase 1: discharge-error pilot passed PDF/SVG jargon lint, embedded Times New Roman TrueType checks, 144 × 70 mm dimensions, minimum 8 pt text, canvas clipping and all 988 retained plotted-coordinate comparisons. The PDF was rasterised and visually inspected. Colour and grayscale contact sheets were written. Zero-valued and very small errors remain visible on symmetric-log axes, with linear neighbourhoods at zero; no retained observation is dropped.

Final check: nine delivered PDF/SVG/PNG figures pass package QA; all are 144 mm wide, with heights 55, 70 or 118 mm, minimum 8 pt text, and only embedded Times New Roman TrueType fonts. All delivered PDFs were rasterised and inspected; the grayscale sheet was reviewed. All 44 pinned inputs verify. There are 106 matching numerical comparisons, including both report tables; the only mismatch is the signature-input contract (10 columns versus 178). Three requested signature summaries remain unavailable because that figure is stopped.

The attached FINAL-ENGSCI700-Report-ESB-formatted.zip is authoritative and its main.tex is byte-identical to the earlier ESB ZIP. The original seven-box workflow was checked directly from the attached PDF; the final restyle preserves that content and arrangement using the manifest-verified v5 SVG. The exact v5 generator was NOT FOUND, so this provenance limitation is explicit in INVENTORY.md.

A separate build under ignored report_figures/.cache/repro_check produced byte-identical figure_values.csv, artist ledgers and all nine 300-dpi PNG previews. Both runs returned the expected exit code 2 for the stopped signature figure. A deliberate in-memory bad-hash check rejected the input before plotting. No source file was changed by this negative check.

Package Ruff and syntax compilation pass. Repository-wide Ruff reports 623 findings outside report_figures; the retained log is out/repository_ruff.txt. Full pytest is not run because it would execute solvers/estimators and write beyond this package. This is retained-data figure verification, not scientific reproduction. pdfLaTeX and Biber are absent from PATH; no optional compile, page count or section-page budget is claimed.

Only report_figures/ is staged. The starting untracked evidence ZIPs, _evidence_second_pass/, the untracked pass02 package and all .pytest-tmp* folders remain untouched. No push or archive move is performed.
