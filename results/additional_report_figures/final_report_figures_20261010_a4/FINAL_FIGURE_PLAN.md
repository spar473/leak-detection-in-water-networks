# Final figure plan

The plan follows the six-chapter structure in roadmap v2026-10-04b and the Claude Doc working draft (Figures 1–7 already placed). No chapter needs rewriting. All seven main-text figures, plus fig06 and sfig07 in Appendix D, are now rendered under one A4 LaTeX profile (see below). fig04–fig08 keep their 29 Sep plotted values exactly and change only their layout; fig01, fig02, fig09 and sfig07 are the v3 content re-laid out.

## A4 / FIGURE_GUIDE profile (10 Oct revision)

- **Canvas:** exactly 144 mm wide (0.9 × 160 mm text width), inserted at natural size with `\includegraphics{stem}` so 1 pt in the file is 1 pt on paper.
- **Two heights:** row figures are 66–68 mm (two per page with captions); tall figures are 118–128 mm. There is no tight-bbox re-cropping, so every figure has the same width and margins.
- **Type:** Inter (TrueType, embedded), 7.5 pt ticks, legends and direct labels; 8.5 pt axis labels; 9 pt headings with a bold (a); no super-titles. The only smaller glyphs are the exponents in log ticks (10⁻⁵).
- **Fixed encodings across the suite:**
  - estimator: nearest-signature = navy, solid, ●; nonlinear one-sparse = blue, dashed, ■;
  - truth group: sensor-node = navy ●, non-sensor = azure ■, newly sampled = Mahina ▲;
  - metric: Top-1 solid, within 500 m dashed;
  - network symbols: sensor = azure square, truth = coral circle, source = Mahina triangle;
  - coral appears only as truth sites and Map-reduced distortion.
- **Axes:** every accuracy axis runs 0–100% with the same ticks. Log axes use plain decimals where they fit (0.01, 1, 100, ∞). Noiseless or ∞ conditions sit right or left of a dotted divider and are never joined to the curves.
- **Headings:** short and neutral, naming the panel (metric, estimator or scope). Interpretation, denominators and uncertainty definitions are in the captions.
- **Layout changes:**
  - fig05: shared top legend that explains the tie and CI bands, plus a 1/P chance curve.
  - fig04: each heading names both metric and estimator.
  - fig07: key for the p90/p95 markers.
  - fig08: estimators overlaid per metric, so (a) is Top-1 and (b) is within 500 m; SNR ticks appear only once, on the support strips; the (c) axis uses the same decimal ticks.
  - sfig07: capped tie bars with an in-panel key.
  - fig09: shorter legend so it fits the width.

## Main report (7 figures + frozen F10)

| Draft no. | Section | File (144 mm) | Research question → message | Status |
|---|---|---|---|---|
| (§2) | 2.9 | `fig10_gap_matrix` (frozen §2 package) | Gaps → RQs | Frozen; not re-audited |
| Fig. 1 | 3.3.1 | **`fig01_network_and_reduction`** (124 mm) | RQ2 design: one Parent, two reductions; exact ladder stops at 179 | NEW, A4 |
| Fig. 2 | 4.2 | **`fig02_exactness_and_cost`** (66 mm) | RQ2: exact is 10⁻¹⁷–10⁻¹⁸ m from Parent, Map is 0.016–0.382 m; each workload's cost falls | NEW, A4 |
| Fig. 3 | 4.3 | `fig05_candidate_density` (68 mm) | RQ3: Top-1 falls from P=9 to P=178 (H1) | Re-rendered A4 |
| Fig. 4 | 4.3 | `fig04_accuracy_by_truth_group` (118 mm) | RQ3: sensor-node truths carry the accuracy | Re-rendered A4 |
| Fig. 5 | 4.4 | `fig07_magnitude_error` (68 mm) | RQ4: nonlinear magnitude is accurate when the location is right | Re-rendered A4 |
| Fig. 6 | 4.5 | `fig08_snr_accuracy` (128 mm) | RQ5: steep rise between SNR 1 and 10; linear plateau on non-sensor truths | Re-rendered A4 |
| Fig. 7 | 4.6 | **`fig09_sensor_count`** (68 mm) | RQ6: count effect runs through on-sensor truths; confounded with placement | NEW (label fix), A4 |

The main text stays at seven results/methods figures, inside the 6–8 target and the roadmap's figure budget (≈0.45 pp per Results figure). Swapping in the A4 files changes no paragraph. Only the captions change (see `FIGURE_CAPTIONS.md`); the Figure 2, 3, 5 and 7 draft captions currently describe content the figures don't show.

## Appendix D

`sfig07_method_shortlist` (A4), `fig06_coverage_burden` (A4), `sfig01`–`sfig06` (reused 29 Sep renders, DejaVu styling), and the historical `network_45` / `epanet_validation_45` (7 Oct package, labelled "historical n45 benchmark").

### sfig07: why appendix, and how to promote it

The method comparison (F3/F4/F6 of the brief) is the strongest new figure. The frozen plan keeps it out of the main text for two reasons: roadmap 4.1 lists "NNLS/Ridge/LASSO in the main text" as NOT allowed, and D19 places coverage–burden in App. D by default. Its P=178 half also depends on a post-freeze evaluation that has no claim-table rows.

**Recommendation:** cite it once in §4.3, after the coverage–burden sentence. For example: "Expanding to a ranked shortlist raises coverage strongly on the 44-candidate historical benchmark but only modestly over the full 178-node pool, and sparse estimators cannot form shortlists beyond their active support (Appendix D, Figure D7)". Cite it again in §5.3 (practice).

**Promotion option (your call):** if §4.3 compiles under budget, panels (b) and (d) could replace fig06 in the main text. That needs three things:
1. a D-log entry reversing D19;
2. relaxing the 4.1 rule for this one figure;
3. claim rows for the P=178 five-method values, labelled post-freeze and post-hoc.

Cost is about 0.45 pp. No other figure needs to move.

## Poster / presentation only

- 7 Oct `candidate_pool_45/179`, `network_179`, `poster01_methodology`, `poster02_cost_accuracy`.
- If the poster keeps the shortlist panel, rebuild it from sfig07's source CSV. The current dot strip's LASSO/NNLS Top-5/10 include tie-fill.

## Omit / superseded

- 29 Sep renders of fig01, fig02, fig04–fig09 (replaced by the A4 suite; original files byte-preserved), and the first v3 package (`final_report_figures_20261010_v3`, kept for traceability).
- The whole 7 Oct v2 report set.
- 7 Oct shortlist dot strips and `epanet_validation_179` (post-freeze; warning-6 gate fails; would change the M-009/M-010 scope text).
- `efig03`/`efig04`, `F_snr_collapse`, SNR `06_figures/` and `06_figures_v2/`, Phase-4 figures, `pfig06`, dfig01.

## Coverage of the brief's candidate programme

| Brief item | Disposition |
|---|---|
| F1 network and reduction | fig01 v3 (main) |
| F2 equivalence and cost | fig02 v3 (main) |
| F3 method comparison, Top-1/3/5/10 | sfig07 (App. D; promotion option). 5 linear methods in two scopes plus nonlinear at P=178; Top-10 is not trivial in either scope (P = 44 and 178). The P=9 Top-10 saturation issue doesn't arise because no P=9 panel is used |
| F4 historical vs 179 families | sfig07 keeps them as separate labelled panels; historical network and EPANET figures in App. D; no network-size inference |
| F5 candidate pool | fig05 (main), fig06 and sfig06 (App. D) |
| F6 point vs shortlist | sfig07 (c, d) plus fig06; full k=1–10 curve, burden proxy labelled as a proxy |
| F7 noise, SNR, magnitude | fig08 (main), fig07 (main), sfig05 (App. D) |
| F8 sensor count | fig09 v3 (main). Fallback if §4.6 overruns: a 4-row table from N-001–N-004, with fig09 moved to App. D |
| F9 linear vs nonlinear, magnitude | fig07 (main) carries the separation: location close, magnitude very different. sfig07(b) adds nonlinear Top-k on the same 243 observations |
| F10 pipeline schematic | Not produced. D20 adopted the T-design table instead of a schematic, and a conceptual figure would add a float with no evidence. A worked-case atlas is possible from retained P=178 rankings but is not recommended within the page budget |
| F11 numerical limitations | Table, not figure: the existing T2 numerical gates and T3 verification table (draft Tables 3 and 4). No negative result needs a main-body figure |

## Decisions needed from you

1. Promote sfig07(b, d) or keep it in the appendix (above).
2. Whether to add claim rows for the post-freeze P=178 five-method values, which sfig07 needs even as an appendix figure if any number is quoted.
3. Confirm the poster's 45-node graphic (historical n45 or controlled map_reduced) and fix its subtitle.
4. k=4 vs k=10 for the joint n45 work: unchanged, still pending Tharun. sfig07 avoids the choice.
