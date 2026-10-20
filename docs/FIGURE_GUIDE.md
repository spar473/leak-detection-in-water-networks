# P4P figure design guide

## Purpose and status

This is the project-wide design and quality guide for **new** P4P figures. It
combines the colour identity and clear visual language of the latest mid-year
presentation series with the compact typography, grayscale redundancy, and
export discipline of the mid-year report candidates.

Use it for:

- detailed figures for supervisor, team, and research discussions;
- final figures for papers, technical reports, posters, and theses;
- final figures for presentations;
- figure-specific guides and manifests stored beside new result packages.

This is a design standard, not a scientific authority. A frozen protocol,
retained result package, or workstream report always takes precedence for
values, evidence roles, denominators, uncertainty, and claim boundaries.
Existing frozen figures do not need to be restyled in place.

## Quick navigation

- [Visual sources and precedence](#visual-sources-and-precedence)
- [The three figure modes](#the-three-figure-modes)
- [Start with a figure contract](#start-with-a-figure-contract)
- [Core colour system](#core-colour-system)
- [Typography](#typography)
- [Figure scaffolding](#figure-scaffolding)
- [Canvas and export profiles](#canvas-and-export-profiles)
- [Scientific integrity rules](#scientific-integrity-rules)
- [Chart selection](#chart-selection)
- [Detailed discussion-figure standard](#detailed-discussion-figure-standard)
- [Final paper and report standard](#final-paper-and-report-standard)
- [Final presentation standard](#final-presentation-standard)
- [Reusable Matplotlib foundation](#reusable-matplotlib-foundation)
- [Naming, storage, and provenance](#naming-storage-and-provenance)
- [Quality assurance](#quality-assurance)
- [Exemplars and how to use them](#exemplars-and-how-to-use-them)

## Visual sources and precedence

The guide is based on five complementary sources:

1. The [complete conference series](../mid-year-report/figures/conference_series_complete/README.md)
   and its [manifest](../mid-year-report/figures/conference_series_complete/figure_manifest.json)
   define the University of Auckland colour system, white-canvas presentation
   language, direct-labelling approach, and 300 dpi plus vector export pattern.
2. The [conference-series generator](../mid-year-report/figure_work/conference_series_generator.ipynb)
   contains the exact palette and shared Matplotlib settings used by that
   series. Its canonical manifest contains 27 figure records, including three
   composites relative to the split-panel assets.
3. The [v3 report candidate builder](../mid-year-report/figure_work/build_midyear_figures.py) and
   [v3 readout](../mid-year-report/figure_work/figure_v3_readout.md) define the compact
   print-oriented dimensions, 8-9 pt typography, line/marker redundancy, vector
   PDF, and 350 dpi PNG pattern.
4. The [revised report record](../mid-year-report/mid-year-report-revised/REVISION_REPORT.md)
   supplies the caption, qualification, denominator, and page-layout standard.
5. The [placement-refinement notebook](../mid-year-report/figure_work/new_conference_series_generator.ipynb)
   records same-commit slide-placement refinements and six split-panel assets.
   Those split assets are useful layout precedents but are not entries in the
   canonical 27-figure manifest.

When these sources differ, apply this order:

1. scientific evidence and the frozen protocol;
2. the target journal, report, or presentation template;
3. the surface-specific rules in this guide;
4. a visual precedent from the mid-year assets.

Do not copy a visual choice that weakens the evidence contract. In particular,
the conference series mixes evidence-backed, conceptual, illustrative, and
script-transcribed figures in one visual language. Matching its appearance does
not make every plotted value publication-ready.

### Related evidence-specific guides

The 2026-09-12 representation follow-up adds a paper-format example suite at
[publication_20260912](../results/representation/publication_20260912/figure_catalog.json).
It uses the existing P4P paper profile: vector PDF, editable SVG, and 350-dpi
PNG, with source tables and full manuscript-caption candidates in `captions.csv`.
The suite is designed from saved rows, rather than shrinking the discussion
dashboard. Its varied forms answer distinct questions:

| Question | Candidate asset | Reading caveat |
| --- | --- | --- |
| Which locations are confused? | `pfig01_confusion_linear`, `pfig01_confusion_nonlinear` | Row-normalised counts; 27 trials per true location at retained noise/magnitudes |
| Are mistakes near or far? | `pfig02_distance_ecdf` | Full empirical distribution on the common Parent pipe graph; not a confidence band |
| Does magnitude error hide bias or extreme tails? | `pfig02_magnitude_error_ecdf` | Signed errors; symmetric-log axis keeps zero and every tail |
| How do leak size and noise interact? | `pfig03_regimes_linear`, `pfig03_regimes_nonlinear` | 1% leaks are exploratory; clean/noisy denominators differ |
| Does pooling hide selected-state variation? | `pfig04_state_accuracy` | Three selected states, not independent network replicates |
| Where are the affected candidate locations? | `pfig05_spatial_accuracy` | Projected Parent topology; representative-only GIS context |
| How did the earlier exploratory signal-to-noise display vary? | `pfig06_snr_accuracy` | Historical post-hoc bins only; it is not output from the currently running SNR grid and does not support a current SNR claim |

### Candidate-density wrap-up, review and sensor-count figures

These are the approved completed wrap-up, review and sensor-count figure
families. Use the reviewed files below; the earlier unreviewed layouts are
retained for provenance. Each claim's pool, denominator, uncertainty and
pre-registration status is recorded in
`results/candidate_density/candidate_density_wrapup_20260926_completion/proposed_claim_rows.csv`.
The tie-order audit is
`results/candidate_density/candidate_density_review_20260926_v2/tie_order_audit.csv`.

| Figure family and assets | Pool and denominator | Uncertainty and claim status |
| --- | --- | --- |
| Wrap-up report: [`F_dens`](../results/candidate_density/candidate_density_wrapup_20260926_completion/figures_reviewed/report/F_dens_report.pdf), [`F_dist`](../results/candidate_density/candidate_density_wrapup_20260926_completion/figures_reviewed/report/F_dist_report.pdf), [`F_map`](../results/candidate_density/candidate_density_wrapup_20260926_completion/figures_reviewed/report/F_map_report.pdf), [`F_partition`](../results/candidate_density/candidate_density_wrapup_20260926_completion/figures_reviewed/report/F_partition_report.pdf), [`F_topk`](../results/candidate_density/candidate_density_wrapup_20260926_completion/figures_reviewed/report/F_topk_report.pdf), [`F_zone`](../results/candidate_density/candidate_density_wrapup_20260926_completion/figures_reviewed/report/F_zone_report.pdf); same six stems have report-ready slide PDFs in `figures_reviewed/slides/` | P=178 full pool; 1,296 headline trials per estimator; 1,728 total per estimator includes 432 exploratory 1% trials. P=9 truth-centred hard-case results are closed-world: the truth is guaranteed to be in the 9-site pool; n=1,296 trials. | Report-facing values are post-hoc descriptive. Use reviewed tie/rank intervals and hierarchical 95% CIs (2,000 draws, seed 20260802); P=20/45/90 p5–p95 bands are chain percentiles, not CIs. |
| Review paper/presentation: [`F_sensor_review`](../results/candidate_density/candidate_density_review_20260926_v2/figures/paper/F_sensor_review.pdf), [`F_zone_size`](../results/candidate_density/candidate_density_review_20260926_v2/figures/paper/F_zone_size.pdf), [presentation `F_sensor_review`](../results/candidate_density/candidate_density_review_20260926_v2/figures/presentation/F_sensor_review.pdf) | P=178; 1,296 headline trials per estimator and each partition cut Z=2/4/8/16/32. Full P=178 package has 1,728 per estimator including the separate 432 exploratory 1% trials. | Reviewed claims are post-hoc descriptive; intervals and CIs are in the claim table and tie audit. No singleton primary truth site was observed; zone-size comparisons are conditional on these truths. |
| Sensor-count report/slides: [`F_sensor_report`](../results/candidate_density/sensor_count_20260926/figures/report/F_sensor_report.pdf), [`F_sensor_slides`](../results/candidate_density/sensor_count_20260926/figures/slides/F_sensor_slides.pdf) | P=178; 12 sensors: the inherited reference layout, n=243. 9/6/3 sensors: five sampled subsets each, n=1,215 per count. | Post-hoc descriptive characterisation, subsets fixed before scoring; not pre-registered. Top-1 uses tie intervals and hierarchical 95% CI envelopes conditional on sampled subsets (2,000 draws, seed 20260802); all five metric intervals are in the reviewed claim table. |

The sensor-count figure does not establish a monotone sensor-count law: the
12-sensor result uses the inherited reference layout, while 9/6/3 use random subsets.
The overlap is 4 of 9 primary truth sites (PN0019, PN0048, PN0466 and PN0520).
The SNR grid completed and passed delivery verification on 2026-09-27; its
active figures are `results/candidate_density/snr_detectability_20260926_v2/06_figures_v3/`
(`06_figures/` and `06_figures_v2/` are retained failed/superseded exports).

Use the original structural staircase and paired-contrast discussion figures
alongside these assets when those questions matter. Exact/E2 and Parent-to-Exact/E3
curves overlap where their numerical results coincide; do not offset the data
to make duplicate curves look different. A figure candidate does not resolve
the project's open k=4/k=10 or Phase-6 delta questions, approve a new headline
claim, or substitute for the completed E5 hydraulic/rung evidence. k=4/k=10
and Phase-6 delta remain pending Tharun sign-off; the delta is unverifiable
until then.

This guide does not replace the figure guide and manifest beside each result
package. Useful examples include:

- the [Phase 1 publication guide](../results/next_phase/phase1_publication_figures/FIGURE_GUIDE.md)
  for compact paper/slide selection and caption qualifications;
- the [Phase 2 publication guide](../results/next_phase/phase2_publication_figures/FIGURE_GUIDE.md)
  for deterministic generation, complete denominators, and main-versus-
  supplementary placement;
- the [cross-seed guide](../results/next_phase/cross_seed_generalisation_v1/FIGURE_GUIDE.md)
  for partial-evidence and missingness conventions;
- the [sensor-placement rejection-pilot guide](../results/current/sensor_placement_rejection_pilot_v2/figures/FIGURE_GUIDE.md)
  for detailed discussion notes about what each figure supports and does not
  prove;
- the [methodology deep-dive guide](../results/current/methodology_deep_dive_20260710/figures/FIGURE_GUIDE.md)
  for diagnostic/oracle qualifications.

The historical Phase 4 graph-prior guide is provenance only because its
bounded-solver evidence was numerically invalidated. It must not be used as a
current scientific authority.

For quantitative scientific content, the authority order is retained
machine-readable evidence and the defining protocol, then the result-specific
manifest/guide, then this general design guide. For conceptual/method content,
the defining protocol, equations, definitions, or code replace the quantitative
evidence source at the first level.

### Report-support figures (2026-09-28)

`results/additional_report_figures/report_support_20260928/figures/` holds new and fixed report figures
built from stored rows only, at the paper profile and the final printed width
(0.9 × 16 cm = 144 mm): PDF, SVG and 350-dpi PNG, each with a source CSV of the
exact plotted values (`figures/source/`) and a caption JSON with sources,
denominators, uncertainty and qualifications. The package `manifest.json`
records every input and output hash. All values are post-hoc descriptive unless
the caption says otherwise; CIs are hierarchical 95% percentile bootstrap
(B=2,000, seed 20260802, state → case → (σ, repeat)). The originals remain
byte-preserved.

| Slot | Asset | Pool and denominator | Status |
| --- | --- | --- | --- |
| F2 | `F2_exactness_and_cost` | Six rungs 179–770 nodes; 1,296 sensor values per rung (exactness); 9 nonlinear trials per rung; one sequential linear sweep per rung (16 Sep rerun) | Validation gate (a); descriptive runtime (b), two workloads never merged |
| F4 | `F4_truth_groups_vs_sigma` | P=178, headline magnitudes; original sensor-node 108 / non-sensor 135 trials per σ; 12 new retained truths 108 per σ (one repeat; includes sensor node PN0082) | Post-hoc descriptive |
| F6 | `F6_coverage_burden` | P=178 headline, 1,296 trials per estimator; P=9/178 CIs; P=20/45/90 chain means with p5–p95 (not CIs); seeded tie order | Declared metrics, post-hoc interpretation |
| F7 | `F7_magnitude_error` | SNR grid σ=0.1 mm, headline, 243 trials per estimator split by seeded location | Post-hoc descriptive |
| F8 | `F8_snr_accuracy` | SNR grid, 4,752 trials per estimator; 9–678 per bin; noiseless 216 separate | Approved descriptive characterisation; panel (c) post-hoc |
| F9 | `F9_sensor_count_mechanism` | Linear, P=178, σ=0.1 mm; 243 per subset; 12 reference layout, 9/6/3 five seeded subsets | Post-hoc descriptive |
| Appendix | `S2_location_heterogeneity_fixed`, `F6_conditions_fixed`, `F_map_fixed`, `efig06_warm_start_threshold_fixed`, `F_snr_collapse_copy` (caption-only fix, byte copy), `F_sigma_trimmed`, `F_dens_snr_trimmed` | As the originals; see each caption JSON | As the originals |

**Final paper suite (2026-09-29).** `results/additional_report_figures/report_support_20260928/figures/paper/`
is the set to place in the report. It follows the final-paper standard above:
neutral headings with bold `(a)` labels, at most four legend entries, thin
lines, DejaVu Sans embedded as TrueType, notes moved into captions. File
numbers follow the report register (`figNN` = FNN; `sfigNN` = appendix D); the
compiled report renumbers figures in order of appearance. Each figure has a
source CSV and a caption JSON with a neutral `title`; drawn values reconcile
exactly with the CSV. Generator:
`scripts/representation_study/candidate_density/report_paper_figures.py`.

| File | Register slot | Content |
| --- | --- | --- |
| `fig01_network_and_reduction` | F1 | Parent with exact-reduced pipes and nodes; map-reduced network; 610-operation reduction staircase with E5 rungs (design facts) |
| `fig02_exactness_and_cost` | F2 | Exactness per rung; two runtime workloads, labelled separately |
| `fig04_accuracy_by_truth_group` | F4 | Top-1 and within 500 m by σ for sensor-node, non-sensor and new retained truths |
| `fig05_candidate_density` | F5 | Top-1 and within 500 m against pool size P, tie and CI bands, retained chain markers |
| `fig06_coverage_burden` | F6 | Top-k coverage against the burden proxy |
| `fig07_magnitude_error` | F7 | Magnitude-error CDFs by location correctness; collapse rates in the caption |
| `fig08_snr_accuracy` | F8 | Top-1 and within 500 m against SNR with bin support; top-1 by truth type |
| `fig09_sensor_count` | F9 | Sensor count split by truth on or off an active sensor |
| `sfig01`–`sfig06` | Appendix D | Site map, site heterogeneity, pool conditions, warm-start threshold, accuracy by noise, density by noise |

`F_snr_collapse_copy` is deliberately not in the paper suite (X-024).

**Superseded:** `results/representation/e5_rungs_clean_20260921/figures/efig03_speed_vs_accuracy`
plots the withdrawn 658.2 s and a flat top-1 of 0.46875 while its caption states
450.1 s / 90.7× / 0.47396. Do not use it; use `F2_exactness_and_cost` (see
`docs/CORRECTIONS.md`, 2026-09-28).

## The three figure modes

Choose the mode before plotting. A paper figure should be redesigned from the
discussion figure rather than made by shrinking it. A presentation figure
should likewise be rebuilt for the exact slide box.

| Mode | Primary job | Information density | Titles and explanation | Required output |
| --- | --- | --- | --- | --- |
| Discussion | Expose the result, mechanism, uncertainty, failure modes, and open decision | High; usually 2-4 coordinated views | Standalone descriptive title, evidence-status label, detailed notes, and decision prompt | PNG or PDF preview plus reproducible source |
| Final paper/report | Support one defensible scientific claim at final print size | Medium; normally 1-3 panels | Neutral panel headings; manuscript caption carries the full explanation | Vector PDF and SVG where supported; 350 dpi or higher PNG fallback |
| Final presentation | Make one takeaway readable from the back of a room | Low to medium; normally 1-2 views | Slide supplies the main title; concise direct labels and a short evidence footer | Exact-canvas 300 dpi PNG plus vector PDF |

### Minimum definition of done

- A **discussion-ready quantitative figure** is reproducible, exposes the
  denominator and uncertainty, distinguishes evidence roles, and states the
  question that the group needs to decide. A conceptual or method figure uses
  `N/A` for inapplicable quantitative fields and cites its defining protocol,
  equations, or code.
- A **paper-ready quantitative figure** is generated only from retained
  machine-readable evidence. A paper-ready conceptual or method figure is
  traceable to protocol, equations, definitions, or code, contains no
  unsupported quantitative values, and is labelled `ILLUSTRATIVE` when that
  status applies. Every paper-ready figure is legible at final physical size,
  has a complete caption and claim boundary, and passes vector, grayscale, and
  clipping checks.
- A **presentation-ready** figure communicates one message without narration,
  is legible at the actual slide size, does not duplicate the slide title, and
  retains a concise evidence-status or provenance line.

## Start with a figure contract

Write this compact contract before choosing plotting code. Store it in the
workstream notes, figure guide, notebook, or generator docstring.

~~~text
Figure ID:
Mode and final container:
Analytical question:
One-sentence supported takeaway:
Evidence status and role:
Data grain and filters:
Source files:
Attempted / valid / failed denominator:
Primary metric and unit:
Uncertainty method and clustering unit:
Chart family and panel plan:
Colour policy and non-colour distinctions:
Required qualifications:
Export paths and final inspection surface:
~~~

If the takeaway cannot yet be written without words such as “appears”,
“possibly”, or “might”, keep the figure in discussion mode and label it
accordingly.

## Core colour system

Use the exact tokens below. Do not substitute a plotting library's default
cycle in a final figure.

| Token | Hex | RGB | Canonical role | Typical use | Do not use for |
| --- | --- | --- | --- | --- | --- |
| Navy | <code>#0C0C48</code> | 12, 12, 72 | Primary ink, structure, neutral reference, outlines | Titles, important labels, network outlines, observed points, keylines | A large solid background in ordinary charts |
| Blue | <code>#1F2BD4</code> | 31, 43, 212 | Strong secondary series | A second focal method, prediction, selected path | Small distinction from Navy without another cue |
| Azure | <code>#00CAEF</code> | 0, 202, 239 | Focal/current method or selected response | Sensors on network views, focal bars/lines, prediction, positive side of a scale | Normal-size text on white |
| Mahina | <code>#A5AAEE</code> | 165, 170, 238 | Comparator, baseline, secondary method, source | Baseline fills, comparator bands, source symbol | Normal-size text on white |
| Pale cyan | <code>#E5FAFD</code> | 229, 250, 253 | Quiet field or interval | Uncertainty band, accepted/recovered region, subtle panel emphasis | Text, outlines, or data requiring precise discrimination |
| Grey navy | <code>#62627A</code> | 98, 98, 122 | Supporting text and axes | Axis labels, ticks, notes, identity/reference lines | Primary headline text when Navy is available |
| Coral | <code>#D8572A</code> | 216, 87, 42 | One deliberate attention role per figure | Truth **or** failure/warning/threshold/adverse delta, chosen explicitly | A general categorical series, multiple competing meanings, or small text on white |
| Pipe grey | <code>#C8C8D8</code> | 200, 200, 216 | De-emphasised context | Pipes, grids, separators, unselected cases | Important data or normal text |
| White | <code>#FFFFFF</code> | 255, 255, 255 | Default background and open fill | Canvas, hollow markers, neutral midpoint | Data marks without a Navy outline |

The conference maps also use off-white <code>#F9FCFD</code> for a map field and
warm neutral <code>#F1EEE8</code> for an illustrative soil fill. Treat these as
figure-specific contextual fills, not additional categorical colours.

### Stable semantic mappings

Use the following mappings unless the chart family has a stronger domain
convention:

- **Neutral structure or reference:** Navy.
- **Focal/current method:** Azure with a Navy outline.
- **Comparator, baseline, or secondary method:** Mahina with a Navy outline.
- **Truth versus prediction:** Coral for truth, Azure or Blue for prediction,
  Navy for a neutral reference.
- **Failure, warning, or practical threshold:** Coral only when Coral is not
  already encoding truth; otherwise use a Grey-navy `X`, a distinct dash, and
  a direct label.
- **Uncertainty or accepted region:** Pale cyan, or Mahina at low opacity.
- **De-emphasised cases, grid, or topology:** Pipe grey.

Within network figures the domain mapping is fixed:

- candidate node: hollow white circle with Navy edge;
- pressure sensor: Azure square with Navy edge;
- source/reference: Mahina triangle with Navy edge;
- true leak: Coral circle or diamond with a Navy edge; on a busy map, add a
  wider White under-halo beneath that edge;
- failed or invalid location: Grey-navy `X` with a direct label;
- predicted location: Azure or Blue marker with Navy edge;
- ordinary pipe: Pipe grey;
- highlighted route or zone: coloured line plus a distinct dash pattern.

The conference source used a White true-leak edge. The Navy outer edge above is
an intentional accessibility refinement so the marker remains defined on both
map fields and white canvases; the White layer is retained as an under-halo on
busy maps.

Once a method or category is assigned a colour, marker, line style, and display
order, keep that complete identity fixed across the figure suite, report, and
deck. Do not recolour a method because its narrative role changes. The network
symbols above likewise remain fixed between panels and surfaces.

### Contrast and text safety

On white, Navy, Blue, and Grey navy are suitable for normal text. Their
white-background contrast ratios are approximately 18.1:1, 8.9:1, and 5.9:1.
Azure, Mahina, Pale cyan, and Pipe grey are fills or context colours, not text
colours on white. Coral is approximately 4.0:1 on white, so use it for large
labels or marks and repeat its meaning with a symbol, line style, or direct
annotation.

Use Navy text or outlines on Azure, Mahina, Pale cyan, and Pipe grey. Keep
labels outside Coral marks where possible.

### Colour recipes

Use the smallest palette that expresses the comparison.

| Comparison | Preferred recipe |
| --- | --- |
| One series | Navy for a neutral/observed series; Azure when the sole series is explicitly the focal/current method |
| Focal versus baseline | Azure focal, Mahina baseline, Navy outlines and labels |
| Observed versus predicted | Navy observed, Azure predicted, dashed Grey-navy identity/reference line |
| Positive versus negative effect | Azure/Blue versus Coral, with signed labels and a visible zero line |
| Three methods | Navy, Azure, Mahina; distinguish with marker and line style |
| Four categories | Navy, Azure, Blue, Mahina; direct labels and stable order; reserve Coral for attention |
| More than four categories | Prefer facets, ordering, or top-N plus Other instead of adding colours |
| Non-negative magnitude | White -> Azure -> Navy (the canonical conference-series map) |
| Signed quantity | Coral -> White at zero -> Azure -> Navy, with a symmetric or explicitly justified domain |
| Uncertainty | Navy line or point with Pale-cyan band; band must not hide raw data |

The white-Azure-Navy sequential map is only for ordered non-negative
magnitudes. Similarity, effect differences, residual sign, and any scale that
crosses zero require a zero-centred diverging map. Missing or invalid cells use
light neutral grey with an explicit legend entry; they are never assigned the
lowest data colour.

### Colour is never the only encoding

For final figures, pair colour with at least one of:

- open versus filled markers;
- circle, square, triangle, or diamond markers;
- solid, dashed, or dotted lines;
- hatching for filled bars;
- direct labels;
- spatial separation or faceting;
- explicit ordering.

Print the figure in grayscale or preview it with a grayscale filter. If two
series become indistinguishable, the figure is not finished.

## Typography

Use one sans-serif family within a figure suite:

1. Inter when it is installed and embedded successfully;
2. DejaVu Sans as the deterministic fallback.

Use sentence case. Keep mathematical symbols in the document's math font, but
do not mix multiple sans-serif families for ordinary labels.

| Element | Discussion | Paper/report at final size | Presentation at exact slide size |
| --- | ---: | ---: | ---: |
| Base text | 10-11 pt | 8.5-9 pt | 14-16 pt |
| Axis label | 10-11 pt | 8.5-9 pt | 16-18 pt |
| Tick label | 9-10 pt | 7.5-8 pt | 13-15 pt |
| Legend/direct label | 9-10 pt | 7.5-8 pt | 13-16 pt |
| Panel heading | 11-12 pt | 9-10 pt | 18-22 pt |
| Figure/slide headline | 13-16 pt | Put in the manuscript caption | 22-28 pt in the slide, not the asset |
| Provenance/qualification | 8-9 pt | Put in the caption or 7-8 pt note | 10-12 pt |

The conference notebook's final presentation override uses 12 pt body text,
13 pt axis labels, and 11 pt ticks/legends. The profile above deliberately
raises the starting sizes for new slides. Every figure must also pass the
projected-room test: if exact insertion or slide scaling makes a label smaller
than the presentation minimum, rebuild it at the final box size.

Avoid:

- all-capital headings;
- vertical text except a conventional y-axis label;
- labels smaller than the profile minimum;
- bolding every value;
- decimal precision that exceeds the evidence.

Use tabular numerals when supported. Align decimal places in tables and repeated
annotations.

## Figure scaffolding

### Background, axes, and grid

- Use a white canvas and white plotting area.
- Hide top and right spines by default.
- Keep left and bottom axes visible in Grey navy when labels depend on them.
- Use Pipe-grey grid lines only on the comparison axis. Do not add both x and y
  grids unless a matrix-like reading genuinely needs them.
- Do not add decorative borders, rounded cards, gradients, shadows, or coloured
  panel backgrounds.
- Use Pale cyan only for a meaningful interval, accepted region, or focal field.

### Lines, markers, and bars

| Property | Discussion | Paper/report | Presentation |
| --- | ---: | ---: | ---: |
| Main line | 1.4-1.8 pt | 1.2-1.4 pt | 2.0-2.6 pt |
| Axis spine | 0.8-1.0 pt | 0.6-0.75 pt | 0.9 pt |
| Grid/reference | 0.6-0.9 pt | 0.5-0.65 pt | 0.8-1.2 pt |
| Marker diameter | 5-7 pt | 3.5-5.5 pt | 7-11 pt |
| Bar keyline | 0.7-1.0 pt | 0.6-0.8 pt | 1.0-1.4 pt |

- Give filled marks a Navy keyline when the fill is Azure, Mahina, Coral, or
  white.
- Use one stroke-width hierarchy throughout the figure.
- Do not use thickness as the only emphasis channel.
- For dense scatter plots, reduce point size and opacity before removing
  observations. Keep a high-opacity outline or summary mark.

### Legends and direct labels

Prefer direct labels when they fit without crossing data. Otherwise use a
compact, frameless legend above or inside unused plot space.

- Limit a presentation legend to roughly three entries and a paper legend to
  four.
- Never repeat the x-axis category as a redundant colour legend.
- State line and marker meanings, not just colours.
- Directly label thresholds, pooled effects, identity lines, and unusual
  regions; do not make the reader infer them from a caption alone.

### Titles and panel labels

- Discussion figures have a neutral descriptive title and may have a separate
  one-sentence takeaway.
- Paper figures normally omit an internal super-title. The manuscript caption
  supplies it.
- Presentation assets omit the slide title. Use only concise panel headings.
- Use bold Navy panel labels <code>(a)</code>, <code>(b)</code>, and so on in a
  consistent top-left position.
- Panel headings name the content; they do not overclaim the result.

### Alt text and long descriptions

Every final digital figure needs alt text in both its manifest and the document
or slide that embeds it. State the chart/diagram type, what is compared, the
main visual finding, and any qualification whose omission would change the
meaning. Do not spend space saying "image of", repeat the full caption, or infer
beyond the plotted evidence.

Add a long description for dense multi-panel figures, network maps, matrices,
case atlases, or diagrams whose relationships cannot be conveyed briefly.
Follow the intended reading order and include axes and units, panel structure,
major comparisons, missing/failure marks, and evidence status. A long
description complements rather than replaces the scientific caption and source
record. For slides, store alt text in the deck and the longer description in
speaker notes or an accessible appendix when the authoring software permits it.

## Canvas and export profiles

Design at the final physical size. Never create a large default figure and
shrink it until the labels happen to fit.

### Discussion

- Typical canvas: 9-12 in wide by 5-8 in high.
- Use 160-200 dpi PNG for rapid review and vector PDF when line work matters.
- Tight cropping is allowed if it does not detach notes or legends.
- Keep the generator or notebook beside the workstream, not only the rendered
  image.

### Paper and technical report

| Placement | Width | Typical use |
| --- | ---: | --- |
| Single column | 85-90 mm (3.35-3.54 in) | One compact chart or small network view |
| One-and-a-half column | 125-140 mm (4.92-5.51 in) | Venue-dependent intermediate layout |
| Full width | 174-180 mm (6.85-7.09 in) | Two or three panels, matrices, or network plus result |

- The v3 candidate-builder precedent is 180 mm or 7.09 in full width; the
  revised mid-year report's single inline figure is approximately 160 mm wide.
- Prefer vector PDF; also export SVG when the publication workflow supports it.
- Export a 350 dpi minimum PNG preview. Use 450 dpi when matching the retained
  Phase 1-3 publication builders, and 600 dpi for rasterised line art if
  required by the venue.
- Embed fonts; for Matplotlib PDF/PS use TrueType font type 42.
- Use a white, opaque background and sRGB colours.
- A small tight-crop pad such as 0.06 in is acceptable after visual inspection.
- Inspect the actual PDF, not only the notebook rendering.

### Presentation

Build the asset at the exact placeholder size and save without tight-bbox
resizing. Useful precedents from the conference series are:

| Slide role | Starting canvas |
| --- | ---: |
| Wide content beneath a slide title | 9.0 x 4.2 in |
| Half-slide comparison | 4.3 x 4.2 in |
| Compact paired asset | 4.55 x 2.84 in |
| Legacy common conference box | 7.3 x 3.85 in |

These are starting points, not mandatory aspect ratios. Measure the real slide
placeholder first.

- Export an exact-canvas 300 dpi PNG and a vector PDF.
- Do not use <code>bbox_inches="tight"</code> for an exact slide canvas.
- Keep a white background so the asset matches the latest series.
- Insert at 100% native size; if the placeholder requires scaling, rebuild the
  asset to that measured box. Prefer the vector PDF where the slide software
  supports it and use the PNG as the fallback.
- Inspect at 100% and in slideshow mode using the actual deck aspect ratio. The
  latest placement notebook used a 10 x 7.5 in 4:3 deck; a future 16:9 deck
  needs a new measured placeholder rather than inherited dimensions.
- Rebuild a paper figure for the slide; do not paste and enlarge it.

## Scientific integrity rules

### Evidence status must be explicit

Use one or more of these labels as applicable in discussion figures and
internal slide footers. Origin and analytical role are orthogonal: for example,
a figure may be both `SYNTHETIC` and `DIAGNOSTIC`, or both `MATCHED-EQUATION`
and `DIAGNOSTIC`. Preserve the exact stored evidence class and status in the
manifest rather than collapsing repository-specific terms into this display
vocabulary. In paper figures, express the same status in the caption rather
than as a badge.

| Label | Meaning |
| --- | --- |
| SYNTHETIC | Generated network, demand, sensor, leak, or observation evidence |
| PUBLIC GIS / INDICATIVE ASSET LAYOUT | Public-geodata or indicative asset context; neither field-verified construction nor a calibrated hydraulic model |
| MATCHED-EQUATION | Local/EPANET comparison under a specified matched hydraulic contract |
| DIAGNOSTIC | Mechanism or identifiability analysis, not deployment-like performance |
| ORACLE | Uses truth or information unavailable at deployment |
| ILLUSTRATIVE | Conceptual or pedagogical construction, not measured evidence |
| PROVISIONAL / TRANSCRIBED | Value is not yet reconciled to retained machine-readable evidence |
| FIELD | Observed field evidence; use only if provenance and validation support it |

Never let an illustrative or transcribed figure lose its label when copied to a
new surface. The conference-series README specifically requires reconciliation
before external publication for figures whose values were transcribed from the
presentation script.

### Preserve all denominators

Every result figure must make it possible to recover:

- attempted cases;
- valid/converged cases;
- failed or excluded cases;
- the unit of independence, such as network, seed, state, scenario, or solve;
- the number of repeats and sensors where relevant.

Show failures as marks, a companion strip, a denominator annotation, or a
caption statement. Do not remove them to make the visual cleaner.

### Keep evidence roles separate

Do not combine these in one unlabelled series:

- calibration and untouched test;
- clean and scenario-noisy observations;
- local and exact-matrix observations;
- deployable and oracle/diagnostic selections;
- current and invalidated historical evidence;
- matched-equation and field evidence.

Use facets, line style, or separate panels. If two roles are intentionally
overlaid, state the reason and label every role directly.

### Metric hierarchy

For inverse-localisation result figures, lead with localisation and burden
evidence:

- graph or geographic distance;
- within-one/two/three-hop success;
- Top-k support coverage;
- exact support and leak-count correctness;
- ambiguity-family or inspection-zone coverage;
- candidate or inspection burden.

Residual norm, rank, condition number, singular values, sparsity, and runtime
are supporting diagnostics. A low residual is not a localisation claim.
For hydraulic validation, convergence, scaling, or method figures, lead with
the metric that directly answers that figure's declared analytical question;
do not force the inverse-localisation hierarchy onto a different claim.

### Uncertainty

- Name the interval type, confidence level, resampling unit, and repeat count.
- Use clustered intervals when observations are nested within seed, state, or
  network.
- In discussion mode, show raw seed/state points behind the interval whenever
  legible.
- In final figures, use point-and-interval views rather than bars with hidden
  error bars when the interval is the main evidence.
- Do not present synthetic bootstrap intervals as field confidence or posterior
  probability.
- Distinguish a practical-effect threshold from a statistical zero line.

### Units and notation

Use units on every quantitative axis and in every table header. Preferred
forms include:

- head: m;
- pipe flow: L/s or m³/s, never mixed within one figure;
- leak rate: L/s, m³/s, or fraction of total demand, with the convention stated;
- sensitivity derivative: s m⁻² when representing m/(m³/s);
- graph distance: hops;
- geographic distance: m or km;
- success/coverage: %;
- runtime: s/case or ms/case;
- observation perturbation: m, mm, or µm, with a labelled log scale if used.

Define every normalisation. “Relative response”, “normalised error”, and “score”
are incomplete labels unless the denominator or transformation is stated.

### Scale integrity

- Absolute-magnitude bars start at zero.
- Effect, difference, and residual plots show a visible zero line.
- A focused non-zero range is allowed for paired deltas or waterfall-style
  movement only when exact values and a focused-scale cue are present.
- Percent success or coverage uses 0-100% when absolute magnitude matters.
- Comparable panels use the same limits.
- Log axes name the base through conventional ticks and never contain zero or
  silently dropped values.
- Similarity spanning -1 to 1 uses a zero-centred scale with the full domain
  unless a narrower domain is explicitly justified.
- Network and geographic plots use equal x/y scaling. Include a scale bar when
  coordinates have physical units.
- Basemaps require attribution and a clear statement that public GIS context is
  not an operationally calibrated hydraulic model.

## Chart selection

Choose the form from the reader's comparison, not from a preferred chart type.

| Analytical question | Default form | Useful discussion extension | Final simplification |
| --- | --- | --- | --- |
| How does performance change with ordered size, noise, or sensor count? | Line or point-and-line | Raw seed traces, failure strip, intervention facet, threshold band | One or two directly labelled lines with interval or denominator note |
| Which method performs better and by how much? | Dot-and-interval or paired slope | Raw state points, metric facet, practical threshold | Ordered effect plot around zero |
| How do categories rank? | Horizontal bar or dot plot | Exact values, uncertainty, alternative ordering | Top categories only, direct labels, no redundant legend |
| What is the burden/coverage trade-off? | Scatter or Pareto frontier | Candidate policies, uncertainty ellipses/intervals, rejected points | Labelled frontier with one reference operating point |
| What is the distribution or tail risk? | ECDF, violin plus points, or box plot | Full raw distribution and failed-case rug | ECDF or interval summary with tail marker |
| Are two numerical engines or formulations equivalent? | Parity scatter with identity line | Difference/residual panel and case labels | Parity plus compact residual or direct error annotation |
| Where does ambiguity arise? | Similarity matrix plus spectrum | Highlighted pairs, network inset, response-difference strip | Matrix plus one mechanism panel |
| Where are failures located on the network? | Equal-aspect topology map | Linked case table, route/zone overlays, interactive labels | Cropped vector map plus compact outcome panel |
| How does a pipeline or model operate? | Process diagram | Equations, alternative branches, failure gates | Minimal left-to-right flow with definitions in caption |
| How do factors interact? | Faceted point-and-interval plot | Per-state lines and interaction contrasts | One interaction panel per network or condition |
| How robust is a conclusion? | Heatmap or small multiples | Alternate metrics, regimes, and missing cells | One primary robustness matrix with explicit missingness |
| What happened in individual cases? | Case atlas or aligned small multiples | Prediction, truth, residual, ambiguity family, solver status | One representative case plus a supplementary atlas |

Additional selection rules:

- Use a line only when the ordered axis has enough observations to show shape.
  Four to seven ordered points are acceptable when they are the complete
  designed sequence, such as seven network sizes; aim for at least eight for a
  densely sampled trend. With only two or three settings, use paired dots,
  grouped bars, or a slope chart.
- Use a scatter only when there are enough same-grain observations to reveal a
  relationship; aim for at least 12-20. With fewer than eight meaningful
  points, label every point or use a dot plot/table.
- Use horizontal bars for long method, placement, or failure labels.
- Prefer a dot-and-interval plot over grouped bars when uncertainty is the
  scientific message.
- Avoid pies. Use 100% stacked bars only when part-to-whole composition is the
  actual question.
- Do not use a bubble chart unless the size variable materially changes the
  interpretation and has a clear legend.

## Detailed discussion-figure standard

Discussion figures are reasoning tools, not unfinished publication figures.
They should make assumptions, variation, and disagreement visible.

### Recommended anatomy

A strong discussion figure uses a **result -> mechanism -> robustness** order:

1. **Result panel:** the primary metric and comparison.
2. **Mechanism panel:** why the result may have occurred, such as sensitivity
   overlap, spatial confusion, residual difference, or active constraint.
3. **Robustness panel:** whether it persists by seed, state, noise regime,
   network, solver, or evidence role.
4. **Decision footer:** what is settled, what remains open, and which next
   experiment or design choice the figure informs.

Not every figure needs four panels. Use the smallest subset that exposes the
reasoning surface.

### Required discussion features

Only interpretation-critical content must be on the canvas. Detailed source,
filter, interval, and decision metadata may sit immediately below the figure in
the same notebook or Markdown discussion record, where it remains visible with
the plot when shared.

- A descriptive title phrased as the question or comparison.
- A one-sentence supported read, visually separated from the title.
- Evidence-status label and experiment role.
- Attempted/valid/failed denominator.
- Raw seed/state/network points when feasible.
- Interval and clustering method.
- Direct labels for thresholds, reference lines, and focal cases.
- A source footer naming the primary CSV, JSON, NPY, or manifest.
- An explicit “decision informed” or “question remaining” note.

### Optional high-value features

Use these when they help the discussion:

- linked brushing or hover in an internal notebook/HTML view;
- small multiples by network, noise regime, leak count, or solver;
- a companion residual/difference strip;
- highlighted ambiguity families or spatial zones;
- marginal distributions;
- rejected/invalid cases shown in a separate lane;
- a parameter or threshold sensitivity inset;
- a small exact-value table beside a shape-oriented chart;
- alternative metric tabs or panels;
- callouts for cases that could falsify the working explanation.

Richness must remain purposeful. If a secondary panel does not change the
interpretation or decision, remove it.

### Discussion figure recipes for P4P

#### 1. Localisation result plus mechanism

- **Left:** method effect on within-two-hop success or graph distance with
  per-seed/state points and clustered interval.
- **Middle:** sensitivity similarity or nearest-competitor margin for the same
  cases.
- **Right:** spatial map of the two or three most informative confusions.
- **Discussion enabled:** whether an aggregate gain is broad, driven by one
  family, or explained by signature geometry.

#### 2. Coverage versus inspection burden

- Plot coverage on y and candidates/pipes/zones inspected on x.
- Show calibration and untouched test with different marker fill.
- Add the target coverage and maximum-burden lines.
- Label infeasible policies and keep them in a separate margin rather than
  dropping them.
- **Discussion enabled:** which operating point is defensible and whether the
  calibration choice transfers.

#### 3. Solver-by-placement interaction

- Use one panel per network.
- Show the matched solver contrast for every placement, its interval, and the
  practical threshold.
- Add faint per-state paired lines in discussion mode.
- State whether the threshold is ratified or provisional.
- **Discussion enabled:** main solver effect versus genuine interaction.

#### 4. Hydraulic convergence and completion

- Primary panel: convergence rate by network size and policy.
- Secondary strip: attempted, converged, and failed counts.
- Diagnostic panel: residual or function-evaluation distribution for failed
  cases.
- Directly annotate overlapping complete series instead of hiding one trace.
- **Discussion enabled:** where degradation begins and whether an intervention
  is a rescue, a trade-off, or merely more compute.

#### 5. Identifiability and ambiguity

- Pair a column-similarity matrix with a singular-value spectrum.
- Highlight the top ambiguity pairs and connect them to a network inset or
  response-difference strip.
- Mask the diagonal and label the missing-cell colour.
- **Discussion enabled:** whether poor exact-node recovery is structural rather
  than a solver bug.

#### 6. Robustness matrix

- Rows: network or evidence regime.
- Columns: noise, drift, mismatch, or finite-difference step.
- Cell: primary localisation effect or success rate.
- Overlay a small invalid/failure symbol; never encode invalid as zero.
- Add one marginal panel for the primary scenario.
- **Discussion enabled:** where the conclusion changes direction and where no
  valid evidence exists.

#### 7. Parity plus residual

- Primary: local versus external result with an identity line.
- Secondary: signed difference versus magnitude, node, or pipe.
- Annotate worst cases and the preregistered tolerance.
- State matched assumptions above or below the panels.
- **Discussion enabled:** close equation agreement versus systematic bias or
  isolated discrepancy.

#### 8. Case atlas

- Use a repeated panel template showing true leak, prediction, Top-k region,
  graph error, residual, solver status, and ambiguity family.
- Sort by outcome class rather than cherry-picking.
- Include successes, near misses, gross failures, and invalid cases.
- **Discussion enabled:** which failure taxonomy is actionable.

#### 9. Metric trade-off view

- Pair exact support, graph distance, and burden without combining them into an
  unexplained composite score.
- Use aligned dot plots or a parallel small-multiple layout.
- Mark Pareto-efficient methods.
- **Discussion enabled:** whether a method improves the metric hierarchy or
  moves the trade-off.

#### 10. Evidence-boundary diagram

- Separate “tested”, “diagnostic only”, “not yet tested”, and “out of scope”.
- Use structure and labels first; colour is secondary.
- Connect each tested block to a retained result package.
- **Discussion enabled:** which next experiment expands the claim boundary.

### Discussion note template

Store this note in the figure guide or immediately below the notebook output:

~~~text
Question:
What the figure currently supports:
What varies and what is held fixed:
Attempted / valid / failed:
Uncertainty:
Most important counterexample:
Alternative explanation:
Evidence and claim boundary:
Decision this informs:
Next plot or experiment if unresolved:
Source files and generator:
~~~

## Final paper and report standard

### Editorial rule

One final figure supports one main claim. A mechanism panel may explain that
claim and a robustness panel may qualify it, but unrelated secondary results
belong in another figure or the supplement.

### Converting a discussion figure

1. Freeze the analytical question and evidence package.
2. For a quantitative result, remove provisional/transcribed values or
   regenerate them from retained machine-readable evidence. For a conceptual
   or method figure, replace unsupported values with traceable definitions or
   remove them.
3. Select the primary result and at most two panels needed to interpret it.
4. Replace exploratory text boxes with direct labels and a complete caption.
5. Retain applicable uncertainty, denominator, and material failure
   information; mark quantitative fields `N/A` when they genuinely do not
   apply to a conceptual/method figure.
6. Set the exact journal/report width before final typography.
7. Export vector and raster versions.
8. Inspect the placed figure in the actual PDF.

### Paper figure requirements

- Normally one to three panels; four only when full-width and tightly related.
- Formal <code>(a)</code>, <code>(b)</code>, and <code>(c)</code> labels.
- Units on every quantitative axis.
- Neutral panel headings, with the main title in the caption.
- No script-transcribed or manually retyped values.
- No result from an invalidated evidence package presented as current evidence.
- Non-colour distinction for every important series.
- Exact uncertainty method and independent unit in the caption for quantitative
  result figures.
- Attempted/valid/failed denominator in the plot or caption for quantitative
  result figures.
- Traceable protocol, equation, definition, or code sources for conceptual or
  method figures, with `ILLUSTRATIVE` status when applicable.
- Source and claim boundary in the figure guide/manifest.
- Vector text remains selectable in the PDF.

### Main text versus supplement

Use the main text for:

- the primary result;
- the minimum mechanism needed to interpret it;
- the decisive uncertainty or practical threshold when relevant;
- one representative, non-cherry-picked spatial example when necessary.

Use the supplement for:

- complete case atlases;
- every parameter or robustness setting;
- failure taxonomies and residual histories;
- alternative metric definitions;
- full network or seed facets;
- provenance and sensitivity details that remain necessary for audit.

Moving detail to the supplement must not remove a failure denominator or change
the apparent conclusion of the main figure.

### Caption template

A quantitative-result caption should stand alone and normally follow this
order:

1. what is compared and under which experiment role;
2. what each panel, mark, line, band, and threshold means;
3. data grain, sample size, and attempted/valid/failed denominator;
4. uncertainty method and clustering unit;
5. the exact result the figure supports;
6. the material qualification or claim boundary;
7. source package or evidence class when required by the venue.

Example structure:

~~~text
Figure X. [Neutral description of the comparison]. (a) [...]. (b) [...].
Points are [grain]; lines/bands show [summary and interval] clustered by
[unit]. Results include [valid] of [attempted] cases, with [failed] retained
as [...]. The figure supports [bounded claim]. It does not establish
[material limitation].
~~~

For a conceptual or method figure, replace items 3-4 with the defining
assumptions, equations/definitions, and traceable protocol or code source. State
that the figure is illustrative when it is not measured evidence.

## Final presentation standard

### Editorial rule

One slide figure makes one visible point. The audience should understand the
comparison, direction, and qualification before the presenter finishes one
sentence.

### Slide figure requirements

- Slide title carries the takeaway; the asset does not repeat it.
- Use one primary view and at most one mechanism/qualifier view.
- Prefer direct labels to a legend.
- Keep at most three active series or six visible categories.
- Put the most important number next to the corresponding mark.
- Use a short evidence footer such as:
  <code>Synthetic | 5 seeds | 12/25 complete matrices | clustered 95% CI</code>.
- Put the full method and source in speaker notes or an appendix slide.
- Keep caveats visible when omission would change the claim.
- Use consistent canvas size across a slide series.
- Check from a distance and on the actual projector/display if possible.

### Slide conversions

| Paper form | Presentation form |
| --- | --- |
| Three-panel parity figure | One parity panel plus two direct error metrics |
| Dense matrix and spectrum | Crop to focal matrix region or show one highlighted pair, with the spectrum on the next slide |
| Dot-and-interval forest | Highlight the focal comparison; grey or remove non-essential rows |
| Full case atlas | One representative case, then a small outcome-count strip |
| Complex network map | Crop to the relevant zone and increase node/pipe strokes |
| Detailed caption | One-line evidence footer plus speaker-note provenance |

Do not animate values in a way that changes axes or denominators between steps.
If animation is useful, reveal fixed layers on a fixed scale.

## Reusable Matplotlib foundation

The following foundation encodes the new common standard. Adapt sizes to the
final container; do not copy a profile blindly. In a non-interactive script or
CI job, select Matplotlib's `Agg` backend before importing `pyplot`. Leave an
interactive notebook on its notebook backend.

~~~python
from pathlib import Path

import matplotlib
# In a non-interactive script or CI job, uncomment before importing pyplot:
# matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.colors import LinearSegmentedColormap
from cycler import cycler

P4P = {
    "navy": "#0C0C48",
    "blue": "#1F2BD4",
    "azure": "#00CAEF",
    "mahina": "#A5AAEE",
    "pale_cyan": "#E5FAFD",
    "grey_navy": "#62627A",
    "coral": "#D8572A",
    "pipe_grey": "#C8C8D8",
    "white": "#FFFFFF",
}

P4P_SEQUENTIAL = LinearSegmentedColormap.from_list(
    "p4p_sequential",
    [P4P["white"], P4P["azure"], P4P["navy"]],
)

P4P_DIVERGING = LinearSegmentedColormap.from_list(
    "p4p_diverging",
    [
        (0.00, P4P["coral"]),
        (0.50, P4P["white"]),
        (0.75, P4P["azure"]),
        (1.00, P4P["navy"]),
    ],
)

PROFILES = {
    "discussion": {
        "font.size": 10.5,
        "axes.labelsize": 10.5,
        "axes.titlesize": 11.5,
        "axes.titlepad": 8.0,
        "xtick.labelsize": 9.5,
        "ytick.labelsize": 9.5,
        "xtick.major.width": 0.8,
        "ytick.major.width": 0.8,
        "xtick.major.size": 3.5,
        "ytick.major.size": 3.5,
        "legend.fontsize": 9.5,
        "axes.linewidth": 0.9,
        "lines.linewidth": 1.6,
    },
    "paper": {
        "font.size": 8.7,
        "axes.labelsize": 8.7,
        "axes.titlesize": 9.5,
        "axes.titlepad": 6.0,
        "xtick.labelsize": 8.0,
        "ytick.labelsize": 8.0,
        "xtick.major.width": 0.65,
        "ytick.major.width": 0.65,
        "xtick.major.size": 3.0,
        "ytick.major.size": 3.0,
        "legend.fontsize": 7.8,
        "axes.linewidth": 0.65,
        "lines.linewidth": 1.25,
    },
    "presentation": {
        "font.size": 14,
        "axes.labelsize": 16,
        "axes.titlesize": 18,
        "axes.titlepad": 8.0,
        "xtick.labelsize": 13,
        "ytick.labelsize": 13,
        "xtick.major.width": 0.9,
        "ytick.major.width": 0.9,
        "xtick.major.size": 4.0,
        "ytick.major.size": 4.0,
        "legend.fontsize": 13,
        "axes.linewidth": 0.9,
        "lines.linewidth": 2.2,
    },
}

GRID_WIDTHS = {
    "discussion": 0.70,
    "paper": 0.55,
    "presentation": 0.80,
}


def apply_p4p_style(surface: str) -> None:
    if surface not in PROFILES:
        raise ValueError(f"Unknown figure surface: {surface}")
    plt.rcdefaults()
    shared = {
        "font.family": "sans-serif",
        "font.sans-serif": ["Inter", "DejaVu Sans"],
        "axes.labelcolor": P4P["grey_navy"],
        "axes.edgecolor": P4P["grey_navy"],
        "axes.titlecolor": P4P["navy"],
        "axes.titleweight": "bold",
        "axes.grid": False,
        "axes.prop_cycle": cycler(
            color=[P4P["navy"], P4P["azure"], P4P["blue"], P4P["mahina"]]
        ),
        "xtick.color": P4P["grey_navy"],
        "ytick.color": P4P["grey_navy"],
        "legend.frameon": False,
        "text.color": P4P["navy"],
        "figure.facecolor": P4P["white"],
        "axes.facecolor": P4P["white"],
        "savefig.facecolor": P4P["white"],
        "savefig.edgecolor": P4P["white"],
        "savefig.transparent": False,
        "pdf.fonttype": 42,
        "ps.fonttype": 42,
        "svg.fonttype": "none",
        "svg.hashsalt": "p4p",
    }
    shared.update(PROFILES[surface])
    plt.rcParams.update(shared)


def finish_axis(
    axis: plt.Axes,
    *,
    surface: str,
    grid_axis: str | None = None,
) -> None:
    if surface not in GRID_WIDTHS:
        raise ValueError(f"Unknown figure surface: {surface}")
    axis.spines["top"].set_visible(False)
    axis.spines["right"].set_visible(False)
    if grid_axis is not None:
        axis.grid(
            axis=grid_axis,
            color=P4P["pipe_grey"],
            linewidth=GRID_WIDTHS[surface],
            alpha=0.55,
            zorder=0,
        )
    axis.set_axisbelow(True)


def export_figure(
    figure: plt.Figure,
    stem: Path,
    surface: str,
    *,
    expected_canvas: tuple[float, float] | None = None,
    overwrite: bool = False,
) -> list[Path]:
    if surface not in PROFILES:
        raise ValueError(f"Unknown figure surface: {surface}")

    if surface == "presentation":
        if expected_canvas is None:
            raise ValueError("Presentation export requires the measured canvas")
        actual_canvas = tuple(float(value) for value in figure.get_size_inches())
        if any(
            abs(actual - expected) > 0.02
            for actual, expected in zip(actual_canvas, expected_canvas, strict=True)
        ):
            raise ValueError(
                f"Canvas {actual_canvas} differs from {expected_canvas} by >0.02 in"
            )
        exports = [
            (".pdf", {}),
            (".png", {"dpi": 300}),
        ]
    else:
        dpi = 350 if surface == "paper" else 180
        suffixes = (
            [".pdf", ".svg", ".png"]
            if surface == "paper"
            else [".pdf", ".png"]
        )
        exports = []
        for suffix in suffixes:
            options = {"bbox_inches": "tight", "pad_inches": 0.06}
            if suffix == ".png":
                options["dpi"] = dpi
            exports.append((suffix, options))

    outputs = [stem.with_suffix(suffix) for suffix, _ in exports]
    existing = [path for path in outputs if path.exists()]
    if existing and not overwrite:
        joined = ", ".join(str(path) for path in existing)
        raise FileExistsError(f"Refusing to overwrite existing figure(s): {joined}")

    stem.parent.mkdir(parents=True, exist_ok=True)
    for path, (_, options) in zip(outputs, exports, strict=True):
        figure.savefig(path, facecolor=P4P["white"], **options)
    return outputs
~~~

`apply_p4p_style()` deliberately resets inherited notebook/library styles so a
previous Seaborn or Matplotlib style cannot leak grids or colours into the
output. The P4P cycle is only a safeguard; final figures still assign colours
from the declared semantic mapping explicitly.

The 0.02 in presentation tolerance follows the latest placement refinement.
Set `overwrite=True` only for an explicitly authorised scratch/candidate
replacement; never use it to replace current or frozen evidence outputs.

For a signed heatmap, pair <code>P4P_DIVERGING</code> with a zero-centred
normalisation such as Matplotlib's <code>TwoSlopeNorm</code>. For missing cells,
copy the colormap and assign a neutral “bad” colour rather than mapping them to
zero.

## Naming, storage, and provenance

### New result packages

Store new figures beside their machine-readable evidence:

~~~text
results/<workstream>/
  figures/
    discussion/
      dfig01_<topic>_v01.png
    paper/
      fig01_<topic>.pdf
      fig01_<topic>.svg
      fig01_<topic>.png
    presentation/
      fig01_<topic>.pdf
      fig01_<topic>.png
    FIGURE_GUIDE.md
    figure_manifest_discussion.json  # when discussion figures inform a decision
    figure_manifest_paper.json
    figure_manifest_presentation.json
    source_data/              # only when a reviewed derived table is needed
  <machine-readable result files>
~~~

Do not reorganise an existing frozen package merely to match this layout.
Copies embedded under a report directory are portability copies only; they do
not replace the authoritative workstream figure, manifest, or source data.
Figure generation reads retained outputs; it must not rerun locked tests or
modify current/frozen evidence. Write a fresh named output suite and record the
no-rerun and no-modification flags when those protections apply.

Keep one surface per manifest so its general cropping, resolution, and format
contract is unambiguous. Store nominal canvas, placed size, scale, and realised
export dimensions per figure/output because those may vary within one surface.
Paper and presentation redesigns use separate directories even when they
communicate the same numbered result.

### Naming rules

- Discussion files use <code>dfigNN_topic_vNN</code>.
- Final files use <code>figNN_topic</code>.
- Supplementary files use <code>sfigNN_topic</code>.
- Use lower-case snake case, stable numbering, and a descriptive topic.
- Do not use names such as <code>final2</code>, <code>latest</code>, or
  <code>new_new</code>.
- Preserve earlier discussion versions when they informed a recorded decision.

### Figure manifest

Every final suite, and any discussion suite that informs a recorded decision,
should contain suite metadata plus one record per figure. Use the exact evidence
class/status terms stored by the source workstream. This paper-suite example is
a compact minimum:

~~~json
{
  "figure_suite": "workstream_paper_figures_v1",
  "surface": "paper",
  "suite_claim_boundary": "",
  "expected_formats": ["pdf", "svg", "png"],
  "design_contract": {
    "dpi_png": 350,
    "background": "#FFFFFF",
    "bbox_policy": "tight_with_0.06_in_pad",
    "title_caption_responsibility": "neutral panel headings; caption carries claim",
    "palette": "P4P mid-year conference palette"
  },
  "generators": [
    {"path": "scripts/build_example_figures.py", "sha256": ""}
  ],
  "no_rerun_of_locked_tests": true,
  "no_modification_of_retained_evidence": true,
  "figures": [
    {
      "figure_id": "FIGURE_01",
      "status": "candidate | final",
      "analytical_question": "",
      "supported_takeaway": "",
      "claim_boundary": "",
      "display_evidence_labels": ["SYNTHETIC", "DIAGNOSTIC"],
      "evidence_class_exact": "",
      "evidence_status_exact": "",
      "experiment_role": "",
      "layout_contract": {
        "nominal_figure_inches": [7.09, 4.20],
        "target_placed_width_mm": 180,
        "placement_scale": null
      },
      "source_files": [
        {"path": "", "sha256": ""}
      ],
      "plotted_values": {"path": "", "sha256": ""},
      "manual_values_used": false,
      "reconciliation_status": "not_applicable | pending | reconciled",
      "filters_and_transforms": {},
      "denominators": {
        "attempted": null,
        "valid": null,
        "failed": null,
        "independent_unit": ""
      },
      "uncertainty": {
        "method": "",
        "level": "",
        "cluster_unit": ""
      },
      "generator_ref": "scripts/build_example_figures.py",
      "outputs": [
        {
          "path": "figures/paper/fig01_example.pdf",
          "format": "pdf",
          "exported_bbox_inches": [null, null]
        },
        {
          "path": "figures/paper/fig01_example.svg",
          "format": "svg",
          "exported_bbox_inches": [null, null]
        },
        {
          "path": "figures/paper/fig01_example.png",
          "format": "png",
          "pixel_dimensions": [null, null],
          "dpi": 350
        }
      ],
      "alt_text": "",
      "long_description": "",
      "qualifications": []
    }
  ]
}
~~~

For conceptual figures, quantitative-only fields may be `null` or `N/A`, but
the defining protocol, equations, definitions, or code remain required source
references. Hashes should be calculated from the actual retained inputs. Never
invent or manually transcribe them into a guide.

A presentation manifest instead declares `surface: presentation`, 300 dpi, and
`bbox_policy: exact_canvas`; each figure's layout contract records its measured
canvas and `placement_scale: 1.0`. Populate realised dimensions in every output
record after rendering rather than assuming a tight-cropped paper export
retains its nominal source canvas.

## Quality assurance

### Analytical and evidence check

- [ ] The analytical question and one-sentence takeaway are written.
- [ ] The chart family matches the comparison.
- [ ] Data grain, filters, units, and evidence role match the claim.
- [ ] Calibration/test, diagnostic/deployable, and clean/noisy roles are not
      silently mixed.
- [ ] Attempted, valid, and failed denominators are present for quantitative
      result figures, or explicitly `N/A` for conceptual/method figures.
- [ ] Uncertainty method and independent unit are stated when applicable.
- [ ] Thresholds are labelled as statistical, practical, ratified, or
      provisional as appropriate.
- [ ] Quantitative values come from retained machine-readable sources.
- [ ] Conceptual/method figures cite traceable protocol, equation, definition,
      or code sources, contain no unsupported quantitative values, and carry
      `ILLUSTRATIVE` status when applicable.
- [ ] Invalidated evidence is either excluded or explicitly historical.

### Visual and accessibility check

- [ ] Palette tokens are explicit; no library default cycle remains.
- [ ] Method/category colour, marker, line-style, and order mappings stay fixed
      across the full suite, report, and deck.
- [ ] Colour has a marker, line-style, hatch, label, order, or facet backup.
- [ ] Azure, Mahina, Pale cyan, and Pipe grey are not used as normal text on
      white.
- [ ] Coral is used for one deliberate attention role and is directly
      explained.
- [ ] Labels, legends, notes, and annotations do not collide or clip.
- [ ] Comparable panels use consistent axes.
- [ ] Absolute bars start at zero; differences show zero.
- [ ] Missing or invalid values cannot be mistaken for low values.
- [ ] The grayscale preview remains understandable.
- [ ] The figure remains clear for common red-green colour-vision deficiencies.
- [ ] Alt text states the figure type, comparison, main finding, and material
      qualification without overclaiming.
- [ ] A long description is supplied for dense multi-panel, map, matrix, atlas,
      or relationship-heavy figures.

### Paper/report check

- [ ] The figure was created and inspected at its final physical width.
- [ ] Typography is at least the paper-profile minimum after placement.
- [ ] No more panels are present than the claim requires.
- [ ] Panel labels and units are complete.
- [ ] The caption is standalone and contains the claim boundary plus denominator
      and uncertainty when the figure is quantitative.
- [ ] PDF/SVG text is vector or embedded and selectable.
- [ ] The raster fallback meets the venue's resolution requirement.
- [ ] The placed manuscript/report PDF has been visually inspected.

### Presentation check

- [ ] The asset matches the exact slide placeholder and was not tight-cropped.
- [ ] The asset is inserted at 100% native size; it was rebuilt rather than
      scaled to fit.
- [ ] The slide supplies the main takeaway title without duplication.
- [ ] Text remains readable in slideshow mode and from a distance.
- [ ] The most important mark or number is directly labelled.
- [ ] No more than one primary and one supporting view compete for attention.
- [ ] Evidence status or provenance is visible in a short footer.
- [ ] Full method/source detail is in speaker notes or an appendix slide.
- [ ] The exact slide deck, not only the standalone PNG, has been inspected.

### Reproducibility and repository check

- [ ] Generator or notebook reads the declared sources; plotted values are not
      retyped.
- [ ] Paper, presentation, and decision-bearing discussion variants use
      surface-specific output paths and manifest contracts.
- [ ] Source hashes and output paths are recorded when the workstream requires
      them.
- [ ] The generator writes to a new or authorised output directory.
- [ ] No current or frozen result package is overwritten.
- [ ] Markdown links and figure paths resolve.
- [ ] <code>git diff --check</code> passes before publication.

## Common failure modes

Do not ship a figure that:

- uses a rainbow or default categorical palette;
- assigns a new colour to every method when ordering or faceting would work;
- relies on Azure versus Mahina without outlines or non-colour cues;
- uses Coral decoratively until it no longer signals attention;
- hides failures or changes the denominator between panels;
- reports residual fit as if it were localisation accuracy;
- shows only exact-node accuracy when near-location and burden metrics are
  needed;
- mixes an exact-matrix ceiling with deployment-like performance;
- presents matched-equation parity as field calibration;
- puts a dense slide figure into a paper column by scaling it down;
- pastes a paper figure onto a slide without rebuilding typography;
- repeats a slide title inside the figure;
- uses a heatmap without a numeric scale, normalisation, or missing-value key;
- uses unequal spatial aspect for a network map;
- truncates an absolute bar axis;
- shows a threshold or identity line that is explained only in the legend or
  body text;
- includes more precision than the experimental design supports;
- uses values transcribed from prose or a presentation script in an external
  publication.

## Exemplars and how to use them

These are design references, not templates to copy without checking their
evidence status.

| Exemplar | Reuse this lesson | Adapt before final use |
| --- | --- | --- |
| [Conference network](../mid-year-report/figures/conference_series_complete/fig_01_network.png) | Stable shape/colour roles, equal aspect, white space, scale bar | Qualify it as a reduced research graph derived from retained public-GIS geometry whose hydraulics, sensors, and leaks are synthetic/hypothetical; distinguish it from the full public-GIS asset-layout figures and add a formal paper caption |
| [Conference EPANET parity](../mid-year-report/figures/conference_series_complete/fig_04_epanet_parity.png) | Large direct metrics, identity lines, Navy/Azure language | Use the three-panel print candidate when sensitivity agreement is part of the paper claim |
| [Print validation candidate](../mid-year-report/figures/candidates_v3/figure_02_local_epanet_validation.png) | Compact three-panel publication structure, units, panel labels | Apply the house palette sparingly while retaining grayscale redundancy |
| [Near-twin signatures](../mid-year-report/figures/conference_series_complete/fig_05_near_twin_signatures.png) | Result plus mechanism through aligned responses and a difference strip | Recompose its very wide layout for paper |
| [Inverse-problem diagram](../mid-year-report/figures/conference_series_complete/fig_17_inverse_problem.png) | Clear equation structure and stable colour semantics | Add formal definitions in a paper caption |
| [Asset-prior comparison](../mid-year-report/figures/conference_series_complete/fig_20_asset_prior_performance.png) | Azure focal versus Mahina comparator with Navy outlines | Styling reference only until every value is reconciled to retained evidence |
| [Inspection zones](../mid-year-report/figures/conference_series_complete/fig_23_inspection_zones.png) | Linked spatial and operational views | Styling/discussion reference only until transcribed values are reconciled |
| [Print convergence candidate](../mid-year-report/figures/candidates_v3/figure_04_hydraulic_convergence_network_size.png) | Marker/line redundancy and denominator-complete scope | Directly annotate coincident complete series |

For evidence eligibility and existing figure qualifications, consult the
[mid-year report figure inventory](../mid-year-report/figure_work/figure_inventory.md) before
reusing any earlier result.

## Final handoff standard

A figure handoff is complete when it includes:

1. the rendered outputs for the intended surface;
2. the generator or reproducible notebook;
3. a figure guide entry with intended use and full caption;
4. a manifest with sources, roles, denominators, uncertainty, and
   qualifications;
5. alt text and, when needed, a long description in the manifest and final
   embedding surface; and
6. confirmation that the final report page or slide was visually inspected.

The goal is a consistent visual identity without turning style into decoration:
Navy structure, Azure focus, Mahina comparison, Coral attention, quiet grey
context, explicit evidence, and enough detail for the reader to understand both
the result and its limits.
