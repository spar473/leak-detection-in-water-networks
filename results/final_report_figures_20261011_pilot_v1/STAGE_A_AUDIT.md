# F2/F5 refinement pilot: audit and declared changes

Recorded before generating alternatives, 11 October 2026. Scope: audit fig02,
fig05, fig08 and fig06; rebuild only fig02 and fig05. Existing A4 package,
frozen protocols, numerical results and manuscript files remain byte-preserved.

## Evidence and manuscript availability

- Current branch: s2-research-final. Existing untracked audits, notebooks,
  scripts and figure packages were present at start and are preserved.
- Supplied main-7.pdf: 25 PDF pages. Chapter 4 is PDF pages 20–21 (printed
  14–15). Only fig02 is inserted. Sections 4.3–4.6 are placeholders. F5/F8/F6
  cannot be assessed in completed body text that is absent from this PDF.
- Downloads/ENGSCI700-FInal-Research-Report.zip contains the frozen v1.1 plan,
  source sections, figure assets and a methodology-workflow generator. Its
  main.tex still has an entirely placeholder Results chapter. The unpacked
  main.tex is newer but also has placeholder Results. Neither is the exact
  source of main-7.pdf. Document connector discovery returned no sessions.
- PDF page 10 visibly prints the missing methodology_workflow.pdf filename.
  A real source and rendered workflow are available in Downloads. Repair will
  be confined to a separate staging asset; no placeholder will conceal it.
- main-7 uses Latin Modern, with body spans approximately 10.9 pt; available
  source declares 11pt. Neither establishes required 12pt Times New Roman
  compliance. A separate 12pt Times staging test is needed.
- The user's confirmed 25-page Introduction–Conclusions limit supersedes the
  older plan's statement that the limit was unconfirmed. The current PDF has
  incomplete chapters, so its length cannot establish final compliance.
- The CIVIL705 report was inspected as an editorial reference only: simple
  figures, concise captions, and interpretive body paragraphs. Its measurements
  and claims are not evidence for this project. The official 2026 rubric was
  read directly; figures support findings/evaluation and communication.

## Audit of the four approved figures

| Figure | Principal finding / comparison | Scientific and visual issues | Action in this pilot |
|---|---|---|---|
| F2 / fig02 | Exact 179 preserves retained-node heads; controlled Map 45 introduces error; timing reductions depend on workload | At 144 mm, long annotations spill across panel boundaries; 7.5pt labels and math superscripts are small. Three distinct head-error definitions coexist. Node counts are quantitative but Map is not an exact rung. Three timing curves share a seconds axis despite differing units of work. Caption repeats the head-error values and timing message in body text. | Compare Exact/Map against Parent directly; identify 770/179/45 visibly; move E5 prefix and sensor gates to supporting material. A retains three timing ladders in their own rows; B uses an explicit workload-specific time table. |
| F5 / fig05 | Enlarging the search pool lowers Top-1 more than within-500-m success for nine fixed truths | Six legend items, three different pool/selection meanings and two metrics obscure the P9/P178 contrast. Light CI envelope can be confused with darker tie interval or chain bars. Fixed9 line is pale and lacks a grayscale distinction. P1 is trivially 100%. H1 is seeded fixed-nine P9 versus P178, not the displayed random177 pessimistic curve contrast. Endpoint chain n=1, intermediate chain n=50. | A preserves two estimator panels with redundant metric/policy encodings and explicit H1 text. B facets both metrics by estimator, shows retained CI/tie envelopes for each, and confines chain ranges to Top-1. Show P9–178; preserve P1–8 in reference/supporting material and state why P1 is trivial. |
| F8 / fig08 | Accuracy varies with SNR and truth type; no detection threshold is identified | 128 mm tall; top two panels, two count strips and truth-type panel are dense. Highest-SNR bins have very small support; the count strips are scientifically necessary. Conditional truth-type distributions and main pooled curves are different estimands. Navy/blue need shape and dash redundancy; truth-type panel has it. Full placement and caption duplication cannot be assessed because not inserted in main-7. | Audit only. A later approved revision could relocate the truth-type mechanism panel, but retain bin support and noiseless separation. Do not rebuild now. |
| F6 / fig06 | Shortlists trade coverage against mean incident-pipe-length burden | This is a burden proxy, not route distance, excavation cost or connected zone. Endpoint shading is hierarchical CI; intermediate two-axis bars are chain percentiles. Five series in two small panels make grayscale reading demanding, though markers differ. Caption calls it appendix material but user now approves it for main Results: user scope controls pilot audit. No actual placement exists in main-7. | Audit only. Future caption must distinguish interval types, k and P and scope. Do not rebuild now. |

## Figure contracts and exact planned changes

F2: 144 mm width, at least 8pt ordinary text, Inter, vector PDF/SVG and 400dpi
PNG. Source is the A4 plotted CSV reconciled to its retained upstream tables.
336 per-state maxima are descriptive, not uncertainty intervals. Exact's maximum
is 2.6020852139652106e-18 m; Map spans 0.015541003421013725 to approximately
0.3819235 m at 45 common anchors (the exact CSV values control). Parent zero
self-comparison is stated, never assigned an artificial log floor. The main
figure uses the approved CSV's maxima at 45 comparison anchors in both arms.
The separate all-179-retained-node Exact check has the same overall maximum,
but differs in 15 state maxima; it is not substituted for the approved marks.
A retains all six timing rungs, in separate workload rows. B shows only
Parent/Exact endpoints plus the available Map forward time; missing Map inverse
timings are explicitly unmeasured. The full ladders and E5 gates remain in the
reference and supporting exports. No uncertainty is invented for timings.

F5: 144 mm width; nine fixed truths, three selected states, 12 inherited
sensors, headline 5/10/20% magnitudes and 1,296 trials per estimator. No trial is
removed. Random177 means truth + P−1 from 177 other retained nodes; fixed9 means
all nine truths + P−9 from 169 others. Existing curves are exact expectations
over candidate draws, not interpolation fitted to new observations. Existing
hierarchical CI envelopes use B=2,000, seed 20260802, state→case→(sigma,repeat).
Tie endpoints remain distinct from sampling uncertainty. Squares and bars are
the retained seeded nested pools; intermediate bars are descriptive p5–p95 over
50 chains, endpoints have one pool. H1 uses primary_claim.json, including its
paired hierarchical intervals and −0.05 decision margin. Full source CSV is
retained unchanged, including values outside the main displayed P9–178 range.

## Inventory / preservation

Reuse the existing A4 style module and fonts, retain the existing builder as
the reference generator, and add one narrow pilot builder. No deletion or code
consolidation is proposed. Frozen scientific drivers are not executed. The
pilot records source and original-package hashes before/after and a plotted-mark
ledger. It stops after F2/F5 delivery.
