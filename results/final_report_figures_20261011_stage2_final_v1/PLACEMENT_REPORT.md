# Final placement and scientific verification

Branch `s2-research-final`; no source files deleted, consolidated, committed or
pushed. Existing untracked work is preserved. Only this versioned package and
one narrow correction entry point were added. The earlier A4, pilot and
stage-2 packages are protected by hashes. The live Downloads manuscript is
unchanged.

## Corrected figures and exact footprints

All LaTeX placements use `\includegraphics[width=144mm]`. Asset canvases are
144 × 58 mm (F2), 144 × 76 mm (F5), 144 × 104 mm (F8), and 144 × 70 mm (F6).
The guide's minimum 8 pt figure labels are preserved; ordinary manuscript
body/caption text is 12 pt Times New Roman. The PDF/SVG figures remain vector.

[MEASUREMENTS.csv](MEASUREMENTS.csv) records full-precision nominal and actual
placed graphic dimensions, caption bounds, caption gap, complete float height,
accepted-stage-2 comparison and PDF page. The register presents measurements
to 0.001 mm. Float height spans the graphic canvas to the complete caption
bottom, including the caption gap and excluding surrounding float glue.
Actual placed width is approximately 144.0115 mm from PDF vector bounds, a
0.0115 mm PDF placement difference from the requested 144 mm TeX width;
this is recorded rather than silently normalised. Asset width remains 144 mm.
Caption measurements include all text blocks and inline mathematics.

Against the accepted stage-2 control, F2, F5 and F8 retain their full float
footprints. F6's graphic changes from 76 to 70 mm, while its 12 pt caption
remains approximately 50.083 mm high. Its complete float decreases from
129.956 to 123.955 mm: approximately **6.000 mm saved**. The actual 38.76 mm
axes height, five pool identities, k labels and font sizes are preserved.
Removing the repeated P/k header and second proxy footer provides this saving;
the caption adds the requested construction and scoring definitions without
adding another caption line. The four complete floats total approximately
579.881 mm, distributed across pages rather than stacked on one page.

The final accepted-stage-2 control reproduces the previous package's recorded
float footprints, with zero drift at retained precision
(`qa/previous_measurement_drift.json`). Final corrected-versus-control
measurements use the same current build settings. There is no numerical
result adjustment to make the layouts agree.

## Float behaviour and remaining page budget

The full temporary manuscript, the accepted-stage-2 control and the duplicated
control retained by the reused review workflow all compile to **28 PDF pages**.
The four slots remain F2/Figure 4.1 on PDF page 21, F5/Figure 4.2 on page 22,
F8/Figure 4.3 on page 23 and F6/Figure 4.4 on page 24. Their figures and
captions stay together. Placement preference remains `[!htbp]`; no forced `H`
placement or manual page break was added.

F2 shares a page with Section 4.2 prose and subsequent headings. F5 remains on
a float-only page after its section heading/placeholder. F8 shares its page
with Section 4.5 and the Section 4.6 heading/placeholder. F6 remains on a
separate float page with visible whitespace, as in the control. Saving 6 mm
does **not** eliminate a page in this incomplete manuscript.

Introduction through the end of Conclusions currently occupies **20 pages**
(PDF pages 7–26, printed pages 1–20); the 28-page total also contains front
matter, references and an appendix. This is nominally five pages below the
25-page body limit. However, Introduction, Literature Review, Results
Sections 4.3–4.6, Discussion and Conclusions still contain placeholders.
Those five pages are not a reliable allowance for the missing text, and final
paragraph flow or page-limit compliance cannot yet be certified. Staging
restores only the supplied PDF's Section 4.1/4.2 wording and inserts these
figure slots. All modifications are visible in `integration/*/changes.patch`.

Eight existing overfull-box warning locations remain in copied methodology
and Section 4.1/4.2 text; the largest is approximately 57.898 pt. No inserted
figure caption raises a new overfull-box warning. The build reports retain
the exact warning locations. These text issues remain for manuscript editing,
outside the authorised figure-only correction scope.

## F8: table semantics and true-size legibility

The table has 17 columns at 8 pt and retains all noisy-bin trial counts and
site counts. The first 16 entries are exclusive upper bounds; the final
entry **≥1000** identifies the open-ended noisy interval. This is the exact
left-closed boundary in `snr_derive.py:33` and `snr_derive.py:149–150`
(`searchsorted(..., side='right')`), rather than a change to the bins. The
last bin still contains nine trials per estimator from two sites. The x-axis
∞ marker is reserved for **216 noiseless trials per estimator**, now stated
directly on the graphic and in its caption.

Wider final columns accommodate ≥1000 without reducing type. Renderer bounds
give a minimum adjacent cell-ink gap of **0.584589 mm** at 144 mm width; all
labels stay within the canvas, with no detected text overlap. Colour/grayscale
PDF proofs and the actual manuscript page were visually inspected. The table
is necessarily dense and should be printed at 100%, not reduced further.

Four panels, all 136 scientific point/interval rows, pooled pessimistic and
optimistic tie endpoints, hierarchical confidence envelopes, seeded truth-type
CIs, noiseless values and the 4,752-trial grid remain intact. The support
table's 4,536 noisy trials plus 216 noiseless trials reconcile per estimator.
The sparse upper-bin counts remain 48/6, 39/6, 12/2 and 9/2 trials/sites.
Truth-type analysis remains post-hoc, bins share common random numbers, and
no detection threshold or causal truth-type effect is inferred.

## F6: definitions and numerical discrepancy retained

Endpoint pools P9/P178 use hierarchical 95% coverage CIs (B=2,000, seed
20260802, state → case → (σ,repeat)). Intermediate P20/P45/P90 whiskers show
coverage and burden p5–p95 across 50 candidate chains; these are not confidence
intervals. All 98 scientific points, every interval and the full 2,250 m
display extent remain unchanged. Pool policies and shortlist definitions are
unchanged. P9 contains all nine truth sites and reaches 100% coverage at k=9
by construction in the retained accepted trials; this is not evidence of
unrestricted localisation success.

Stored-rank Top-k and selected-point Top-1 remain separate, including for
nonlinear near-ties. The frozen source in `derive.py:398–438` records `correct`
from the selected winner, but `covered_curve_k` from `true_location_rank`.
The formal H1 code in `derive.py:839–862` uses `correct`. The following
retained difference is disclosed and **not repaired or silently aligned**:

| Nonlinear endpoint | F6 stored-rank k=1 | F5 selected-point H1 Top-1 |
| --- | ---: | ---: |
| P9 | 54.475309% | 53.935185% |
| P178 | 35.570988% | 34.876543% |

The caption explicitly names the distinction. This source check does not
re-evaluate near-tie ordering or resolve the earlier tie-key collision scope;
`docs/CORRECTIONS.md:52` retains that unresolved question. Burden continues to
count each Parent pipe touching the shortlist once. Mean incident Parent-pipe
length is an inspection-burden proxy, not a survey route, monetary cost or
connected search zone. No operating k is selected.

F2 retains descriptive hydraulic minimum–maximum marks and distinct timing
workloads. F5 retains its exact H1 values and paired hierarchical CIs. Their
PDF/SVG/PNG exports are copied byte-for-byte from accepted stage 2, and their
captions are unchanged. No other numerical or caption discrepancy was found
within this targeted check; this is not a new full scientific audit.

## Verification and reproduction

`qa/final_checks.json`, `qa/scientific_artist_checks.json` and the manifest
record source/package preservation, byte-identical plotted CSVs, matching
artist coordinates/intervals/axis limits before and after corrections, all
support counts, H1 values, vector/palette/font checks, and successful
manuscript builds. The 266 external manuscript files are hash-unchanged.
Source metadata and each figure's upstream hashes appear in the register.
`FREEZE.json` records the final asset hashes; it does not publish or integrate
the suite into the live manuscript.

- `python -m pytest tests/test_p4p_figure_style.py tests/test_report_paper_figures.py -q`:
  **21 passed**; these are visual/helper checks, not scientific reruns.
- Ruff passes for `scripts/visual_reports/finalize_section4_figures.py`.
  Full-repository Ruff retains **623 findings**, with none in this new script;
  `qa/ruff_full.json` records them.
- `git diff --check` passes. Branch remains `s2-research-final`.
- Full pytest was not run because it exercises hydraulic/inverse calculations
  and the user prohibited experiment reruns. No clean full-suite result is claimed.

The correction entry point modes are `build`, `rerender` (unfrozen drafts
only), `prepare`, `compile` and `freeze`. It reuses existing plotting/review
helpers; none of those helper files or earlier packages were edited. Local
PDF tools use `.tmp/figure_pilot_tools`; TeX/Biber use
`.tmp/figure_pilot_tex/bin` (Biber 2.17). This environment needs the already
verified Windows access permissions. For subsequent work use a new versioned
directory: the script refuses mutation once `FREEZE.json` exists.
