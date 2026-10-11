# Review, recommendations and integration limits

Use **F2 B and F5 A** for the constrained report. F2 B communicates hydraulic
fidelity and three distinct measured timing workloads directly. F5 A improves
the endpoint contrast and interval meanings while retaining a compact two-panel
layout. F5 B is the clearest metric-separated alternative if another 24 mm
relative to A is acceptable.

## Scientific and visual problems found

**F2:** The reference combines two-state reduction-prefix errors, E5 sensor
identity checks and 336-state network comparisons in one panel. Long annotations
spill into the adjacent panel at 144 mm, and its smallest labels are 7.5 pt.
The three timing series represent different units of work. A common seconds
axis can encourage an incorrect end-to-end interpretation. Map is a separate
controlled comparator, not a smaller Exact rung.

**F5:** Analytic random-pool expectations, the all-nine-truth policy and retained
seeded candidate pools are different comparisons. The headline H1 contrast is
the seeded fixed-nine endpoint contrast; subtracting the random177 pessimistic
curve endpoints would change the estimand. Pale confidence envelopes, tie
intervals and candidate-chain bars need separate visual meanings. P=1 is
trivial, and larger candidate pools do not expand the nine-site truth population.

**F8:** Sparse high-SNR bins require the existing count strips. There is no
verified threshold to add. The truth-type panel and pooled curves describe
different conditional populations. At 128 mm height it merits later layout
review; it was not rebuilt.

**F6:** Incident-pipe-length burden is a proxy, not an excavation cost or route
distance. Endpoint hierarchical confidence intervals differ from intermediate
chain percentiles. Its five series place demands on grayscale reading. It was
not rebuilt. The user's main-Results scope takes precedence over the older
caption's appendix placement.

The complete pre-render audit and declared changes are in
[STAGE_A_AUDIT.md](STAGE_A_AUDIT.md). F5/F8/F6 are absent from `main-7.pdf`, so
claims about their existing paragraph integration or caption duplication cannot
be made.

## A versus B

| Figure | A: conservative | B: more substantial | Recommendation |
|---|---|---|---|
| F2 | 336 state dots for each arm; all intermediate timing rungs retained in separate workload rows. Same graphic height as reference. | Descriptive minimum–maximum ranges, not CIs; compact time table for Parent/Exact and measured Map forward time. Unmeasured Map inversion times explicitly dashed. Saves 8 mm of graphic height. | **B**, with the full reference retained as supporting material. |
| F5 | Two estimator panels; solid circles versus dashed open triangles separate metrics. Top-1 hierarchical CI envelope, hatched tie bounds, dash-dot fixed-nine policy and seeded-chain squares/bars. Adds 8 mm of graphic height. | Four panels separate metric rows and estimator columns. Retains the approved hierarchical envelope for each metric. Chain ranges remain in the Top-1 row. Adds 32 mm of graphic height. | **A** for the page budget; **B** if separating the metrics is the overriding priority. |

E5 gates and full ladders were moved out of the revised main F2, not deleted.
P=1–8 were moved out of the main F5 view, not removed from the retained source.
No trial was excluded. Neither figure uses smoothed or newly fitted curves.
Titles inside the plots are limited to panel/scope identification; explanatory
prose and qualifiers sit in the captions.

## Claims and captions

F2's approved plotted Exact state errors are maxima at **45 comparison anchors**.
The separate all-179-retained-node check has the same overall maximum,
2.6020852139652106e-18 m, but differs in 15 individual state maxima. The revised
caption distinguishes these checks rather than relabelling the approved marks.
Map's state-maximum range is 0.015541003421013725–0.3819234696722226 m. Exactness
is conditional on the tested synthetic model and protected roles, not field
accuracy or global minimality.

F2 explicitly separates: the matched 40-forward-solve suite (median of three
runs), the sequential full linear sweep (matrix construction, clean-truth
generation and 1,728 scored trials), and sequential nonlinear one-sparse
estimation (mean per trial, nine clean trials per rung). Their Parent/Exact
ratios are approximately 76.0, 90.7 and 139.9 respectively. No timing uncertainty
or unmeasured Map inverse cost was invented.

F5 preserves the nine fixed truths, 12 inherited sensors, three selected demand
states, 5/10/20% headline leaks and 1,296 trials per estimator. Random177 means
truth plus P−1 draws from the other 177 nodes. The fixed-nine policy means all
nine truths plus P−9 draws from the remaining 169. Hierarchical CI envelopes
are the retained B=2,000, seed-20260802 intervals; hatching shows tie endpoints,
and intermediate p5–p95 bars describe 50 candidate chains, not confidence
intervals. Endpoint pools have n=1. No independent-binomial intervals were used.

H1 annotations retain the seeded fixed-nine P178−P9 Top-1 contrast:

| Estimator | Change | Paired hierarchical 95% CI |
|---|---:|---:|
| Nearest signature | −25.5 pp | [−37.8, −13.3] pp |
| Nonlinear one-sparse | −19.1 pp | [−28.7, −10.0] pp |

These are rounded displays of `source/primary_claim.json`, not new estimates.
Both retain the declared CI-upper-bound-below−5-pp decision. The captions
identify every interval type and selection policy. Essential qualifications make
them relatively substantial; F2 avoids repeating the body’s individual timing
values. F5 caption/body duplication cannot be assessed until Section 4.4 exists.

## Measured A4 footprint

All graphics print at 144 mm width. Graphic plus caption heights below were
measured in the actual **12 pt Times New Roman** manuscript variants; constant
caption gaps and surrounding float glue are excluded. Relative differences
therefore measure the comparable graphic/caption blocks, not guaranteed page
savings.

| Figure/version | Graphic height | Caption height | Graphic + caption | Change from reference |
|---|---:|---:|---:|---:|
| F2 reference | 66.0 mm | 60.3 mm | 126.3 mm | — |
| F2 A | 66.0 mm | 65.4 mm | 131.4 mm | +5.1 mm |
| **F2 B** | **58.0 mm** | **60.3 mm** | **118.3 mm** | **−8.0 mm** |
| F5 reference | 68.0 mm | 70.6 mm | 138.6 mm | — |
| **F5 A** | **76.0 mm** | **65.4 mm** | **141.4 mm** | **+2.7 mm** |
| F5 B | 100.0 mm | 65.4 mm | 165.4 mm | +26.7 mm |

Recommended B/A: **134 mm total graphic height, unchanged; 259.7 mm graphic plus
caption versus 264.9 mm reference, saving 5.3 mm**. Both-A adds approximately
7.8 mm including captions; both-B adds approximately 18.7 mm. No label was
reduced below 8 pt to obtain these changes.

## Actual manuscript test

Seven full staging builds succeeded: reference/A/B in the supplied 11 pt Latin
Modern profile; reference/A/B and recommended B/A in 12 pt Times New Roman.
The Times profile also explicitly uses 12 pt captions. PDF inspection confirms
embedded Times New Roman for body/captions and Inter for figures. A nominal
12 TeX pt appears as approximately 11.955 PDF pt because the point units differ.

All 11 pt builds have 25 total PDF pages; all 12 pt builds have 27. These counts
include front matter, references and appendices, and are not the user's
Introduction-to-Conclusions limit. In the 12 pt staging, F2 is on PDF page 21
(printed 15) and F5 on PDF page 22 (printed 16), for every alternative and the
recommended pairing. No alternative adds a page relative to its style-matched
reference. Figure/caption blocks are intact, legible and unclipped.

The original top-only preference could put F2 before a continued paragraph.
The explicit staging `[!htbp]` preference puts F2 after the complete discussion.
F5 occupies a dedicated float page in these incomplete builds; default float-page
centering leaves white space. Its placement must be rechecked with completed
Section 4.4 text. No prose was invented to fill that space.

The source confirmed by the user still has placeholder Results. Staging restores
the actual Section 4.1 and 4.2 wording from `main-7.pdf`, inserts the F2/F5
figure/caption slots, and retains Section 4.4's visible placeholder. Every edit
is recorded in `integration/*/changes.patch`; other chapter content and external
source files are unchanged. The explicit font profile applies only to staging.
Consequently the test establishes renderability, typography, footprint and
provisional floats; **completed F5 paragraph flow and final 25-page compliance
remain unverified**.

The missing `methodology_workflow.pdf` in `main-7.pdf` has a real PDF/SVG and
generator in the confirmed source tree. They were copied byte-for-byte into
`staging_asset_repair/`. The newer source already references the existing
`methodology_workflow_v5.pdf`, which builds successfully. The two assets are not
silently substituted or renamed. No missing-file or missing-glyph warnings
remain in the seven builds. Existing methodology overfull-box warnings are
recorded in `qa/integration_measurements.json`; their prose was not changed.

## Verification and stopping point

Original-package, upstream-input and external-manuscript hashes pass. Every
ledger row reconciles to approved data; the reference re-render matches the
approved plotted values. All four final SVGs contain only guide-palette colours
and vector marks. All figure PDFs embed Inter, and canvas checks find no clipped
text. Grayscale PDF renders were inspected at final size; marker fill, dashes,
panel positions and hatching preserve distinctions.

The 21 targeted visual tests pass. Pilot Ruff and `git diff --check` pass.
Repository-wide Ruff reports 623 existing errors outside these scripts; the full
record is retained. Full pytest was excluded to respect the prohibition on
hydraulic/inverse reruns. No claim of a clean full suite or numerical
reproduction is made.

**Stop after this F2/F5 pilot.** F6/F8 and the appendix suite were not rebuilt.
The main manuscript and original A4 package were not edited; no commit or push
was made.
