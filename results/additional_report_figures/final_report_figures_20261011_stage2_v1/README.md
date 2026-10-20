# Section 4 controlled figure refinement — stage 2

Review package, 11 October 2026, branch `s2-research-final`.
F2 B and F5 A carry the user's approvals with the requested minor changes.
F8 and F6 are proposals. **Stop here for review: no final manuscript assets or
source have been replaced.** No experiments, fits, scoring or uncertainty
calculations were rerun. No commits or pushes were made.

## Open for review

- [True-size colour comparison](TRUE_SIZE_COMPARISON_A3.pdf): four A3 landscape
  pages, reference left and proposal right, each graphic at its natural 144 mm
  width. Print on A3 at **100%**, without fit-to-page. Comparison-sheet captions
  are 10 pt; they are 12 pt Times New Roman in both placement tests below.
- [Grayscale comparison](GRAYSCALE_PROOF_A3.pdf): identical physical placement,
  with 350 dpi grayscale proofs made from the exported PDFs. The production
  figures remain vector assets.
- [A4 placement sheets](PLACEMENT_A4_12pt_TIMES.pdf): eight reference/proposal
  pages with 144 mm graphics and 12 pt Times New Roman captions.
- [Proposed Section 4 manuscript excerpt](integration/proposed/SECTION4.pdf),
  [approved-adjusted control](integration/approved_adjusted/SECTION4.pdf), and
  [reference control](integration/reference/SECTION4.pdf).
- [Updated manuscript captions](CAPTIONS.md), with separate LaTeX files in
  `captions/`. [Machine-readable measurements](MEASUREMENTS.csv) and
  [approval/status record](APPROVAL_STATUS.json).

## Production assets and changes

| Slot | PDF | SVG | Review status and change |
| --- | --- | --- | --- |
| F2 | [Version B](figures/fig02_exactness_and_cost_B_approved.pdf) | [SVG](figures/fig02_exactness_and_cost_B_approved.svg) | Approved B graphic copied byte-for-byte; caption explicitly calls the hydraulic marks descriptive minimum–maximum values, not confidence intervals. Forward-suite, linear-sweep and nonlinear-per-trial timing workloads remain separate. |
| F5 | [Version A, minor refinement](figures/fig05_candidate_density_A_final.pdf) | [SVG](figures/fig05_candidate_density_A_final.svg) | Two technical footer lines move to the caption. Axes gain 4.56 mm within the same canvas. The seeded H1 contrasts and paired hierarchical 95% CIs remain on the graphic. |
| F8 | [Proposed refinement](figures/fig08_snr_accuracy_refined.pdf) | [SVG](figures/fig08_snr_accuracy_refined.svg) | Two pooled metric panels, one exact shared noisy-bin support table, and separate linear/nonlinear truth-type panels. |
| F6 | [Proposed refinement](figures/fig06_coverage_burden_refined.pdf) | [SVG](figures/fig06_coverage_burden_refined.svg) | Five pool curves gain separate shapes and dash patterns, with sparse endpoint k labels. Endpoint CI bands and intermediate chain percentile crosses remain distinct. |

All graphics use the UoA/P4P palette from `docs/FIGURE_GUIDE.md`, a 144 mm
placement width and selectable vector text. Figure text uses the guide's
compact Inter profile, minimum 8 pt; body text and captions in manuscript
staging use 12 pt Times New Roman. Matching PNG previews are in `figures/`.

## Measured size and layout

The following values are measured from the actual temporary LaTeX PDFs, with
12 pt Times New Roman captions. Float height spans the graphic canvas through
the bottom of the complete caption, including the intervening gap; it excludes
surrounding float glue. Reference inline mathematics is included even where it
splits a caption into multiple PDF text blocks.

| Slot | Graphic height, before → after | Graphic change | Full float, before → after | Full float change |
| --- | --- | --- | --- | --- |
| F2 | 58 → 58 mm | 0 | 122.1 → 127.2 mm | +5.1 mm |
| F5 | 76 → 76 mm | 0 | 145.2 → 145.2 mm | 0 |
| F8 | 128 → 104 mm | −24 mm (−18.75%) | 192.4 → 183.4 mm | −9.0 mm |
| F6 | 68 → 76 mm | +8 mm (+11.76%) | 106.7 → 130.0 mm | +23.3 mm |

F8/F6 graphics together save 16 mm, but their complete captioned floats use
14.3 mm more space. F2's clarified caption wraps onto one additional line,
adding a further 5.1 mm. The entire four-float package therefore uses 19.4 mm
more vertical space than the before-minor-change reference. This is a
legibility and scientific-definition refinement, not a net page-saving claim.

All three manuscript profiles compile successfully to 28 PDF pages. F2, F5,
F8 and F6 remain on PDF pages 21, 22, 23 and 24 respectively. No figure/caption
is split. F6 falls to a separate float page in this incomplete source, so its
page has visible whitespace. The same placement occurs in the controls; no
page-count saving is demonstrated. Existing overfull boxes outside the
inserted figures remain recorded in `integration/build_results.json`.

The Downloads source still has Results placeholders. Staging restores the
supplied `main-7.pdf` Section 4.1/4.2 wording and inserts figure slots; other
Results body text remains absent. These are actual source builds with visible
limitations. Final paragraph flow and the 25-page Introduction-to-Conclusions
limit cannot be established until the missing prose is supplied. All staging
edits are reviewable in each profile's `changes.patch`; the source snapshot and
all 266 external manuscript files remain unchanged.

## Scientific trade-offs and retained boundaries

**F8.** The shared table replaces two identical count histograms. Exact trial
counts and site support for all 17 fixed bins remain, including the sparse
upper bins (48/6, 39/6, 12/2 and 9/2 trials/sites). The table is ordered by SNR
upper bound, rather than horizontal plot position; its final upper bound ∞ is
an unbounded noisy bin. The separate plotted ∞ condition remains the 216
noiseless trials per estimator. The caption explains the two meanings.

All 136 scientific point/interval rows, pessimistic/optimistic tie endpoints,
4,752-trial grid and noise-repeat structure remain. Truth-type faceting removes
four-curve overlap; comparisons between estimators now require looking across
the two lower panels. Their x positions are the unchanged geometric means;
the small display offsets used to separate overlaid truth-type curves are no
longer needed. Eight-point type, two compressed plot rows and a wider support
table are the space/readability compromise. Grayscale proofs retain method
and truth identity through shapes, filling and dash patterns. The upper pooled
panels and lower seeded panels retain their different scoring roles. No new
threshold or causal truth-type claim is supported.

**F6.** P identifies a candidate-pool curve; k increases along each curve.
All 98 plotted points remain: k=1–9 for P9 and k=1–10 for the other pools, for
both estimators. The x limit increases from 2,000 to 2,250 m, showing the full
retained intermediate burden p95 maximum of 2,090.35 m. This compresses the
horizontal scale slightly while avoiding truncation of a retained range.
Five distinct markers and dash patterns distinguish the curves in grayscale;
the extra 8 mm of canvas supports this separation. Intermediate crosses are
shared neutral grey and can overlap, but their means remain identifiable.

P9/P178 bands retain the original hierarchical 95% coverage CIs. P20/P45/P90
crosses retain both coverage and burden p5–p95 across 50 chains; these ranges
are descriptive percentiles, not CIs. Burden remains total Parent incident-pipe
length, counting each pipe once. It does not define travel, excavation cost or
a connected search zone. No operating k is selected.

The retained nonlinear k=1 coverage differs slightly from the formal F5 H1
endpoints; both sources are deliberately preserved:

| Nonlinear endpoint | F6 retained k=1 coverage | F5 formal H1 Top-1 |
| --- | --- | --- |
| P9 | 54.4753% | 53.9352% |
| P178 | 35.5710% | 34.8765% |

F6 follows `true_location_rank` / `covered_curve_k` from the retained coverage
curve; F5 follows its approved `primary_claim.json`. The caption states this
scoring distinction. It does not establish why every difference occurred or
resolve the earlier tie-key collision scope, which `docs/CORRECTIONS.md`
records as closed without analysis after the experiment freeze. No scoring
reconciliation or tie-order rerun was attempted.

F5 retains H1 changes of −25.5 pp [−37.8, −13.3] and −19.1 pp [−28.7, −10.0],
with their original paired hierarchical uncertainty and declared −5 pp rule.

## Validation and reproduction

`qa/final_checks.json` records 368 unchanged protected package files, 20
verified retained input records, all 266 external manuscript files unchanged,
all four plotted-source CSVs byte-identical, unchanged F2 B PDF, reconciled
F8/F6 points and intervals, all 17 support rows, formal H1 values, vector/palette
checks, minimum 8 pt figure text, no detected text overlap/clipping, and three
successful 12 pt Times manuscript builds. The review also includes visual
inspection of colour/grayscale exports and the actual figure pages.

The existing visual tests passed: `python -m pytest
tests/test_p4p_figure_style.py tests/test_report_paper_figures.py -q` — **21
passed**. Ruff passes for both new scripts. Full-repository Ruff still reports
623 findings outside these scripts (`qa/ruff_full.json`), matching the prior
pilot's count. `git diff --check` passes. Full pytest was not run because it
exercises hydraulic/inverse calculations and the user prohibited experiment
reruns; no clean full-suite claim is made.

The maintained entry points are
`scripts/visual_reports/refine_section4_figures.py` and
`scripts/visual_reports/review_section4_figures.py`, reusing prior plotting and
manuscript helpers. `--rerender` archives only this stage's own drafts and
replots retained rows; it never replaces the protected packages. The review
script modes `prepare`, `compile` and `verify` reproduce the proofs, staging
and validation. The local PDF/TeX tools under `.tmp/figure_pilot_tools` and
`.tmp/figure_pilot_tex/bin` require the previously verified Windows environment;
TeX uses the sibling Biber 2.17. No scientific builder is invoked.

`manifest.json` records retained inputs, production dependencies, source and
output hashes. `source/` contains byte-preserved plotted CSVs, retained caption
metadata, point/interval and complete source-row ledgers, support and H1 data,
and protected-package hashes. `reference/` holds unchanged comparison exports.
Only the versioned package and the two new stage scripts were added.
