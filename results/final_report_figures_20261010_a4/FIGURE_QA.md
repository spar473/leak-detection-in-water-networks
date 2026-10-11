# Figure QA — A4 suite (10 October 2026)

`qa/qa_results.json` holds the machine record: **69/69 independent checks passed**. Generator-internal assertions (in `generator/build_figures.py`; a build stops if any fails) add the reconciliations below. "Verified" here means the check was actually run.

## Numerical reconciliation

| Figure | Check | Independent source | Result |
|---|---|---|---|
| sfig07 | All 40 retained Top-k hit counts (5 methods × k = 1/3/5/10 × 2 scopes) recomputed from rankings and the common-seed order | 7 Oct plotted CSVs `shortlist_coverage_45/179.csv` | exact (in build) |
| sfig07 | All 40 retained mean-burden values recomputed from n45 `pipes.csv` / Parent `parent_pipes.csv` incidence | same | exact to 1e-6 m (in build) |
| sfig07 | Historical nearest-signature, Ridge and Oracle Top-1/3/5/10 | `point_vs_set_estimation_v1_repaired/analysis/repair_comparison_metrics.csv` | 12/12 exact |
| sfig07 | Historical LASSO / NNLS retained Top-k including tie-fill | same | 8/8 exact (plotted support-only values are lower; both kept in the CSV) |
| sfig07 | P = 178 nearest-signature Top-1/3/5/10 | `sensor_count_20260926/summary.csv` (12-sensor seeded values) | 4/4 exact |
| sfig07 | SNR-grid nearest-signature seeded Top-k equals five-method nearest signature; 243/243 noise SHA-256 match; tie flags equal truth-rank-interval definitions | SNR grid `trial_rows.csv` | exact (in build) |
| fig02 | E5 sensor-gate values and both runtime ladders equal the reused report_support source | `report_support/.../source/fig02_exactness_and_cost.csv` | exact (in build; relative ≤1e-12) |
| fig02 | Exact 336-state maximum = 2.602e-18 m; Map maximum = 0.3819 m | `hydraulic_comparison_summary.json` | exact (in build) |
| fig02 | Ratios 139.9× (140×), 90.73× (90.7×), 75.95×, 184.84× | CORRECTIONS register values | pass |
| fig01 | 608 represented + 261 removed Parent pipes; staircase replay = stored E5 prefix curve (nodes and edges); 45 protected + 134 degree-≥3 | `reduction_statistics.json`, `head_error_curve.csv` | exact (in build) |
| fig01 | lon/lat → local-metre affine fit for pipe polylines | Parent node coordinates | max error 0.093 m (display only) |
| fig09 | Plotted values | report_support source CSV | byte-identical |
| fig04, fig05, fig06, fig07, fig08 (A4 re-render) | Every plotted value in the rebuilt source CSV | report_support source CSVs | 5/5 equal (rel. 1e-12; three fig07 values differ only in the 16th digit from CSV round-trip) |
| fig05 | P = 9 / 178 markers | `primary_claim.json` | 4/4 exact |
| fig07 | Correct-location n = 72 / 87 | SNR-grid seeded Top-1 | exact |
| fig08 | Bin support sums to 4,536 finite-noise trials; 4,752 per estimator | SNR-grid `trial_rows.csv` | exact |

Not re-derived here: the source values of fig04 and fig06 (they come from verified 29 Sep tables and are carried unchanged) and sfig01–06. F10 is frozen and has no builder in the repository.

## Visual and format checks (performed)

- **Exact placed width:** all nine PDFs are 144.0 mm wide (checked with `pdfinfo`). Heights are 66, 68, 68, 68, 68, 118, 124, 126 and 128 mm. Insert at natural size.
- **Fonts:** every PDF embeds only Inter Regular and Inter Bold, as CID TrueType (`pdffonts`). SVG keeps editable text; PNG is 400 dpi.
- **Text size at print size (measured from the SVGs):** every text element is between 7.5 and 9 pt. Ticks and legends are 7.5 pt, axis labels 8.5 pt, headings 9 pt, which is within FIGURE_GUIDE's paper range. *Exception:* the exponents of log-scale tick labels in fig02 and fig07 (10⁻⁵) are 5.25 pt, matplotlib's standard 70 % superscript.
- **Overlap:** each PNG was inspected at full size after every layout change (two to four rounds per figure). Fixed in this round:
  - fig02: legend sitting on the precision-bound label, and the forward-suite note running into the axis;
  - fig04: heading collision between (c) and (d);
  - fig08: duplicated tick labels;
  - fig09: legend wider than the canvas;
  - sfig07: unexplained tie ticks;
  - fig01: stop note on a gridline.
  No label, legend or data collisions remain.
- **Grayscale (`qa/contact_sheet_grayscale.png`):** series separate by line style plus marker everywhere. fig07 is the weakest: correct versus wrong is solid versus dotted, but the two estimators differ only by tone (black versus mid-grey) and the curves' positions. That is legible but relies on lightness.
- **Palette and semantics:** FIGURE_GUIDE tokens and the fixed encodings in `FINAL_FIGURE_PLAN.md` are applied in all nine figures.
- **Scale integrity:** accuracy axes run 0–100% everywhere. Log axes cover only positive values. Noiseless and ∞ conditions are separated by a dotted divider and not joined to curves. Trivially zero self-comparisons are omitted and documented rather than plotted at a fake floor.

## Unresolved items

1. sfig07's P = 178 half depends on a post-freeze (2026-10-07) evaluation that has no claim-table rows. Add rows before quoting any number from it.
2. There are no confidence intervals for the five-method P = 178 evaluation. The caption gives the retained 12-sensor nearest-signature CIs as an indication of uncertainty. Running a new bootstrap was out of scope.
3. sfig01–06 (appendix) are still the 29 Sep renders (DejaVu, earlier sizes); sfig01 uses the pre-v3 coral-sensor mapping. Rebuild them with `p4p_style.py` if the appendix must match exactly.
4. Draft captions for Figures 2, 3, 5 and 7 must be replaced (see `FIGURE_CAPTIONS.md`).
5. Poster: confirm which 45-node network is shown, and rebuild or footnote the LASSO/NNLS shortlist values (they include tie-fill).
6. Placement was checked against the Claude Doc draft of early October; the structure was being reworked on 9 Oct. **The figures have not been inspected inside a compiled LaTeX PDF**, because no compiled manuscript was available. After insertion, check that each figure prints at 144 mm (no `width=` scaling) and that tall figures float sensibly.
7. `git status` could not be run (no shell access to your PC); the working-tree state is an index-based estimate.
