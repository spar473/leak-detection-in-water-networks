# Figure QA — v3 suite (10 October 2026)

`qa/qa_results.json` holds the machine record: **45/45 independent checks passed**. Generator-internal assertions (in `generator/build_figures.py`; a build stops if any fails) add the reconciliations below. "Verified" here means the check was actually run.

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
| fig05 (reused) | P = 9 / 178 markers | `primary_claim.json` | 4/4 exact |
| fig07 (reused) | Correct-location n = 72 / 87 | SNR-grid seeded Top-1 | exact |
| fig08 (reused) | Bin support sums to 4,536 finite-noise trials; 4,752 per estimator | SNR-grid `trial_rows.csv` | exact |

Not re-verified here (already verified in their own packages): fig04, fig06 and sfig01–06 beyond their source CSVs, which were not re-derived. F10 is frozen and has no builder in the repository.

## Visual and format checks (performed)

- **Exact placed width:** all four new PDFs are 144.0 mm wide (fixed canvas, no tight re-crop). Insert them at 100%.
- **Fonts:** DejaVu Sans / DejaVu Sans Bold embedded as CID TrueType in every new PDF. SVG keeps editable text. PNG is 400 dpi.
- **Text size at print size:** tick labels 7.5 pt (fig02 x-ticks 7.0 pt); legends and direct labels 7.0–7.2 pt; axis labels 8.0 pt; panel headings 8.0–8.6 pt. *Deviation:* FIGURE_GUIDE asks for 7.5–8 pt legends; a few labels are 7.0 pt so they fit without collisions.
- **Overlap:** each PNG was inspected at full size after every layout change (four revision rounds). No remaining label, legend or data collisions.
- **Grayscale:** checked on `qa/contact_sheet_grayscale.png`. New figures separate series by line style plus marker (sfig07: solid/dashed/dash-dot/dotted/dash-dot-dot with ●▲◆▽×■; fig02: solid/dashed/dotted with ●■▲; fig01: shape-coded network symbols). The reused fig07 has weak grayscale separation (noted in the audit).
- **Palette and semantics:** FIGURE_GUIDE tokens throughout. Network symbols follow the guide (sensor = Azure square, truth = Coral circle, source = Mahina triangle). Linear = Navy and nonlinear = Blue, matching the reused fig07. Coral appears only as truth sites (fig01) and Map-reduced distortion (fig02).
- **Scale integrity:** coverage axes run 0–100%; log axes cover only positive values; trivially zero self-comparisons are omitted and documented, not plotted at a fake floor.

## Unresolved items

1. sfig07's P = 178 half depends on a post-freeze (2026-10-07) evaluation that has no claim-table rows. Add rows before quoting any number from it.
2. There are no confidence intervals for the five-method P = 178 evaluation. The caption gives the retained 12-sensor nearest-signature CIs as an indication of uncertainty. Running a new bootstrap was out of scope.
3. sfig01 (appendix) still uses the pre-v3 coral-sensor mapping.
4. Draft captions for Figures 2, 3, 5 and 7 must be replaced (see `FIGURE_CAPTIONS.md`).
5. Poster: confirm which 45-node network is shown, and rebuild or footnote the LASSO/NNLS shortlist values (they include tie-fill).
6. Placement was checked against the Claude Doc draft of early October; the structure was being reworked on 9 Oct. **The figures have not been inspected inside a compiled report PDF**, because no compiled manuscript was available. Do that check after insertion.
7. `git status` could not be run (no shell access to your PC); the working-tree state is an index-based estimate.
