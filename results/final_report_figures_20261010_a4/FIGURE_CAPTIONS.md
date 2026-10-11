# Figure captions, alt text and insertion snippets

Captions follow FIGURE_GUIDE's order: what is compared, marks, denominators, uncertainty, supported result, claim boundary. Numbers come from the plotted-value CSVs or the cited retained tables; tag them with claim IDs when you paste them into the report. Arm labels follow claim-control rule 15.

Paths are relative to the repository root. All nine figures below are in `results/final_report_figures_20261010_a4/figures/`; only sfig01–06 still come from `results/report_support_20260928/figures/paper/`.

**A4 LaTeX profile.** Every export is drawn on an exact 144 mm canvas (0.9 × a 160 mm `\textwidth`, i.e. A4 with 25 mm margins) in Inter at FIGURE_GUIDE's paper sizes: 7.5 pt ticks and legends, 8.5 pt axis labels, 9 pt panel headings with a bold (a). Insert at **natural size** so the type prints at exactly those sizes:

```latex
% preamble
\usepackage{graphicx}
\usepackage[a4paper,margin=25mm]{geometry}   % text width 160 mm
\graphicspath{{results/final_report_figures_20261010_a4/figures/}}

% body: no width argument = 144 mm, 100 % scale
\begin{figure}[tbp]\centering
\includegraphics{fig02_exactness_and_cost}
\caption{...}\label{fig:exactness}
\end{figure}
```

If your margins differ, keep `\includegraphics{...}` without a width (do not scale to `\textwidth`); a 144 mm figure fits any text width ≥ 144 mm. Heights: 66–68 mm (fig02, fig05, fig06, fig07, fig09), 118 mm (fig04), 124 mm (fig01), 126 mm (sfig07), 128 mm (fig08). Two row-height figures plus captions fit on one A4 page; the tall ones take most of a page with `[p]` or `[tbp]` placement. Panel headings are short and neutral; the detail lives in the captions below.

---

## Figure 1 — `fig01_network_and_reduction` · §3.3.1 · 144 × 124 mm

**Caption.** Study network and its two reductions. (a) The Parent network, built from public GIS asset geometry (770 nodes, 869 pipes; pipes drawn along their GIS routes), with the 179 nodes retained by exact reduction. The 608 dark pipes are represented inside one of the 259 exact-reduced edges; the 261 light pipes are removed as provably zero-flow dead ends. (b) The map-reduced network (45 nodes, 61 edges), an approximate topology heuristic applied to the same Parent. Its edges are drawn as straight chords between retained nodes and are not pipe routes. In both maps, squares mark the 12 pressure sensors (the inherited reference layout), circles the nine original truth sites (four of them on sensor nodes) and the triangle the fixed-head source. (c) Node count over the 610 exact operations, with the six E5 rungs circled; the rug along the bottom marks each operation by type (230 dead-end prunes, 361 series contractions, 19 reduction-created parallel merges). Reduction stops at 179 nodes: the remaining unprotected nodes are 134 junctions of degree three or more, which only a star–mesh transform could eliminate, and that transform is not exact for the Hazen–Williams exponent 1.852. The map-reduced network is not a step of this sequence. Exactness holds for the stated steady-state model, demand assignment and protected roles. Geometry is representative public-GIS context, not a calibrated utility model.

**Alt text.** Two maps of the same water network and a staircase chart. The left map shows the 770-node Parent pipes along their routes, with the 179 nodes kept by exact reduction. The right map shows a 45-node approximate network drawn with straight lines. Both mark 12 sensors, nine truth sites and the source. Below, node count falls from 770 to 179 over 610 exact operations, with six rungs circled.

```latex
\begin{figure}[tbp]\centering
\includegraphics{fig01_network_and_reduction}
\caption{Study network and its two reductions. ...}\label{fig:network}
\end{figure}
```

## Figure 2 — `fig02_exactness_and_cost` · §4.2 · 144 × 66 mm

**Caption.** Exactness and cost of network reduction. (a) Maximum head difference from the Parent at every retained node, on a logarithmic scale.
- *Exact ladder:* lines give demand states 0 and 114 at each of the 610 exact-operation prefixes (770 → 179 nodes). Diamonds give the E5 forward-map identity check: the maximum sensor-head difference against the 179-node rung over 1,296 values per rung.
- *336 demand states:* the lilac strip at 179 nodes is the exact-reduced network (maximum 2.6 × 10⁻¹⁸ m). The coral strip at 45 nodes is the map-reduced network at the 45 common anchors (0.016–0.382 m).
- *Reference lines:* the dotted line is the E5 identity gate (10⁻⁹ m); the dashed line is the Phase-8 numerical-precision acceptance bound (1,000 ULP of the head scale, 1.4 × 10⁻¹⁵ m).
- *Omitted:* the self-comparisons (179 against itself, Parent against Parent), which are identically zero.

(b) Wall time for three different workloads, plotted separately and never combined:
- mean nonlinear one-sparse time per trial (9 clean trials per rung; 9.77 s → 1,366 s; 140×);
- the sequential linear full sweep (matrix build, clean-truth generation and 1,728 scored trials; 4.96 s → 450.1 s; 90.7×);
- the matched forward 40-solve suite (median of three runs; Parent 44.7 s, Exact 0.589 s, Map 0.242 s; 75.95× and 184.84×, shown rounded to 76× and 185× in the panel).

Ratios are Parent over arm, from single-machine runs, and specific to each workload. Panel (a) is a set of validation gates; panel (b) is post-hoc descriptive. The figure shows hydraulic exactness and cost only. Localisation invariance across the rungs is reported in the text (E5, P = 9 closed world).

**Alt text.** Two log-scale panels. Left: head differences between reduced networks and the Parent. Exact reductions stay near 10⁻¹⁷ to 10⁻¹⁹ m at every step from 770 to 179 nodes, far below a 10⁻⁹ m gate. The approximate 45-node network differs by 0.016 to 0.38 m. Right: wall time falls with node count for three separately labelled workloads, with ratios of 140, 90.7, 76 and 185 times.

## Figure 3 — `fig05_candidate_density` (re-rendered, values unchanged) · §4.3 · 144 × 68 mm

**Caption.** Accuracy against candidate-pool size P (Exact→Exact; 12-sensor reference layout; nine original truth sites, four on sensor nodes; 1,296 headline trials per pool and estimator). (a) Nearest-signature (linear); (b) nonlinear one-sparse. Random pools hold the truth plus P − 1 nodes drawn from the other 177 retained nodes; curves are exact expectations over draws. The solid line is Top-1 at the pessimistic tie endpoint; the dark band extends to the optimistic endpoint (tie interval) and the light band is the hierarchical 95% bootstrap envelope (B = 2,000, seed 20260802, state → case → (σ, repeat)). The dashed line is within 500 m (pessimistic endpoint). The thin lilac line is Top-1 for the fixed-nine pool (the nine original truths plus random fill). Squares are retained nested-chain means; their bars are 5th–95th percentiles over 50 chains, not confidence intervals. The grey curve is chance, 1/P (0.111 at P = 9; 0.0056 at P = 178). The pre-declared H1 contrast (P = 178 minus P = 9) is supported for both estimators. Because the pools are nested, the direction of the decrease is guaranteed by design and only its size is measured. P = 9 is a closed world; P = 178 is the full retained-node pool, not network-wide accuracy.

**Alt text.** Two panels, one per estimator, of accuracy falling as the candidate pool grows from 1 to 178 nodes on a log axis. Top-1 falls from 100% to about 29% (linear) and 35% (nonlinear); within 500 m falls more slowly to about 50%. Both stay far above the chance curve 1/P. Nested-chain markers sit on the random-pool curves.

## Figure 4 — `fig04_accuracy_by_truth_group` (re-rendered, values unchanged) · §4.3 · 144 × 118 mm

**Caption.** Accuracy by noise level for the four original sensor-node truths, the five original non-sensor truths and 12 newly sampled retained truths (P = 178; headline magnitudes; original truths Exact→Exact, new truths Parent→Exact). Rows are metrics (Top-1, within 500 m) and columns are estimators (nearest-signature, nonlinear one-sparse). Points are seeded values with hierarchical 95% CIs computed within each group, σ and estimator; points are offset horizontally within each σ for legibility. The noiseless condition is plotted separately at "0", left of the dotted divider, and is not joined to the noisy curves. Per σ there are 108 (sensor-node), 135 (non-sensor) and 108 (new) trials. The original groups have three repeats per noisy condition; the follow-up has one. The new group includes one sensor node (PN0082). Post-hoc descriptive; the groups are not a matched comparison.

**Alt text.** Four panels, two metrics by two estimators, of accuracy against noise from 0.05 to 1 mm. Sensor-node truths stay well above non-sensor and newly sampled truths at every noise level, most clearly for top-1.

## Figure 5 — `fig07_magnitude_error` (re-rendered, values unchanged) · §4.4 · 144 × 68 mm

**Caption.** Leak-magnitude error at σ = 0.1 mm, headline magnitudes, P = 178 (Parent→Exact; 243 trials per estimator), as empirical CDFs of (a) relative and (b) absolute error. Colour gives the estimator (navy nearest-signature, blue nonlinear one-sparse); solid lines are trials whose seeded Top-1 location was correct and dotted lines those where it was wrong (nearest-signature 72 correct / 171 wrong; nonlinear 87 / 156). Open circles mark the 90th percentile and crosses the 95th. The dashed line at relative error 1 is where collapsed fits (q̂ < 10⁻⁹ m³ s⁻¹) sit. Median relative error given a correct location is 0.014 (nonlinear) and 0.67 (nearest-signature). The ECDFs carry no bands; hierarchical CIs for each quantile are in `tables/magnitude_tables.csv`. Post-hoc descriptive.

**Alt text.** Two cumulative-distribution panels of magnitude error on log axes, relative and in litres per second, split by estimator and by correct or wrong location. The nonlinear correct-location curve rises well over an order of magnitude earlier than the others (median relative error 0.014 versus 0.67); the linear curves sit to the right.

## Figure 6 — `fig08_snr_accuracy` (re-rendered, values unchanged) · §4.5 · 144 × 128 mm

**Caption.** Accuracy against sensor SNR (‖Δh_clean‖₂ / (σ√12)) on the SNR grid (P = 178; Parent→Exact; 8 leak sizes × 9 truths × 3 states × [noiseless + 7 σ × 3 repeats] = 4,752 trials per estimator). (a) Top-1 and (b) within 500 m, pooled in fixed SNR bins, with both estimators overlaid (navy solid circles nearest-signature; blue dashed squares nonlinear one-sparse). Lines are the pessimistic tie endpoint, the darker band the optimistic endpoint and the light band the hierarchical 95% CI envelope. Noiseless trials (216 per estimator) are the markers at ∞, right of the dotted divider. Strips below give trials per bin, identical for both estimators (4,536 noisy trials); the four highest-SNR bins hold 48, 39, 12 and 9 trials from 6, 6, 2 and 2 sites. (c) Seeded Top-1 by truth type with hierarchical 95% CIs: colour gives truth type, filled markers and solid lines nearest-signature, open markers and dashed lines nonlinear. Bins share common random numbers and are not independent. No detection threshold is implied. Panels (a, b) are an approved descriptive characterisation; panel (c) is post-hoc.

**Alt text.** Top: Top-1 and within-500-m accuracy against SNR on a log axis for both estimators, with bin counts below. Accuracy is low below SNR 0.5 and rises steeply between 1 and 10. Bottom: Top-1 by truth type; sensor-node truths score higher, and non-sensor nearest-signature accuracy levels off at roughly 35–40% while nonlinear keeps rising.

## Figure 7 — `fig09_sensor_count` · §4.6 · 144 × 68 mm

**Caption (corrected).** Sensor-count mechanism (nearest-signature; Parent→Exact; P = 178; σ = 0.1 mm; headline magnitudes). Each count is split by whether the truth lies on one of that configuration's active sensors. The share of trials with an on-sensor truth is 44.4% (12 sensors), 31.1% (9), 24.4% (6) and 8.9% (3). Lines pool the five sampled subsets with hierarchical 95% CIs from common trial resamples; dots are individual subsets. Twelve sensors (shaded column) is the inherited reference layout (243 trials). Nine, six and three are seeded random subsets (1,215 trials each). Top-1 for off-sensor truths is low and nearly flat, so pooled Top-1 mostly tracks how many truth-site sensors survive subsetting. Within 500 m for off-sensor truths shows the cleaner count effect. Count and placement vary together. Post-hoc descriptive (subsets fixed before scoring); linear only.

**Alt text.** Two panels of accuracy against 12, 9, 6 and 3 sensors, split by whether the truth is on an active sensor. On-sensor accuracy is high and variable. Off-sensor top-1 stays near zero, and off-sensor within-500 m falls from about 47% to about 22–24%.

---

## Figure D7 — `sfig07_method_shortlist` · Appendix D · 144 × 126 mm

**Caption.** Point estimate versus ranked shortlist for five linear-model estimators, in two separate experimental scopes. k is the number of locations returned. Panels (a, c) are the historical 45-node benchmark: all 44 non-source junctions eligible; repaired solver route; 42,840 retained locked-test trials per method out of 47,520 planned (one unusable state and 24 failed scenarios excluded); 5/10/20% leaks; 0.1 mm noise; common-seed tie order, seed 20260917. Panels (b, d) are the exact-reduced 179-node network: P = 178 retained nodes; Parent→Exact; 243 observations per method; states 195/34/114 × nine original truths × 5/10/20% × three noise replicates at 0.1 mm. These are the same observations as Figures 5–7 at 0.1 mm. (a, b) Coverage (truth in the shortlist) against k = 1–10, markers at k = 1, 3, 5, 10; the grey line is random selection, k/P. (c, d) Coverage against the mean burden proxy: total Parent (or n45) pipe length incident to the shortlisted nodes. This is not crew travel, excavation cost or a connected search zone. LASSO and NNLS/BVLS return only their active support (median three nodes), so their shortlist is capped at the support. Positions filled by the seeded tie order among zero coefficients are not counted. Retained Top-10 including tie-fill is historical LASSO 38.8% versus 27.7% support-only, and NNLS 40.5% versus 26.2%. Oracle MF uses the true magnitude and is a non-deployable diagnostic, not an upper bound. Blue squares in (b) are nonlinear one-sparse seeded Top-k on the same 243 observations, with capped tie-interval bars; the capped navy bars just left of each nearest-signature marker are its tie intervals. Nearest-signature: 32.4% → 62.8% → 75.2% → 89.0% (historical) and 29.6% → 44.0% → 47.7% → 54.7% (P = 178) at k = 1/3/5/10. Its retained 12-sensor hierarchical 95% CIs at P = 178 are [17.7%, 41.2%] (Top-1) and [33.3%, 77.4%] (Top-10). The two scopes differ in network, truth population, states and trial count, so the difference between panels is not a network-size effect. Historical values are retained (pre-declared claims at k = 5 and 10). The P = 178 five-method evaluation was run on 2026-10-07, after the experiment freeze, and is post-hoc descriptive.

**Alt text.** Four panels comparing five estimators. Top row: coverage against shortlist size from 1 to 10. On the historical 45-node network nearest-signature rises from 32% to 89%; on the 179-node network it rises from 30% to 55%, with nonlinear points slightly higher. Sparse estimators plateau near 26–31%. Bottom row: the same coverage against mean incident pipe length.

---

## Figure D-coverage — `fig06_coverage_burden` (re-rendered, values unchanged) · Appendix D · 144 × 68 mm

**Caption.** Top-k coverage against mean burden (mean Parent pipe length incident to the returned nodes) for k = 1–10, by pool size P, for (a) nearest-signature and (b) nonlinear one-sparse (Exact→Exact; same trials as Figure 3). Colour runs from azure (P = 9) to navy (P = 178), with a different marker per P. Shaded bands at P = 9 and P = 178 are hierarchical 95% CIs on coverage; grey bars at P = 20, 45 and 90 are 5th–95th percentiles over nested chains, in both coverage and burden. The burden proxy is not crew travel, excavation cost or a connected search zone.

## Appendix D (reused, captions as in their caption JSON)

`sfig01_site_map`, `sfig02_site_heterogeneity`, `sfig03_pool_conditions`, `sfig04_warm_start`, `sfig05_accuracy_by_noise`, `sfig06_density_by_noise`: use the `caption` field of each `results/report_support_20260928/figures/paper/<stem>.caption.json` unchanged. They are drawn in the 29 Sep style (DejaVu, earlier sizes), so they will look slightly different from the rebuilt suite; they are appendix-only. One edit to sfig01: it calls sensors "coral squares", which is right for that figure but opposite to Figure 1. Say "squares" without a colour, or rebuild it.

## Word insertion (if a Word draft is still used)

Insert the PDF where Word accepts it (or SVG in Microsoft 365), otherwise the 400-dpi PNG, at **14.4 cm width, 100% scale, no cropping**. Put the caption in Word's caption field, and the alt text in Format Picture → Alt Text.
