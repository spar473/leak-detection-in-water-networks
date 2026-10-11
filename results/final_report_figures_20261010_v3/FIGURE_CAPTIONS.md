# Figure captions, alt text and insertion snippets

Captions follow FIGURE_GUIDE's order: what is compared, marks, denominators, uncertainty, supported result, claim boundary. Numbers come from the plotted-value CSVs or the cited retained tables; tag them with claim IDs when you paste them into the report. Arm labels follow claim-control rule 15.

Paths are relative to the repository root. New files are in `results/final_report_figures_20261010_v3/figures/`; reused files are in `results/report_support_20260928/figures/paper/`. All exports are drawn at the 144 mm placed width (= 0.9 × 160 mm text width) and should be inserted at 100% scale.

---

## Figure 1 — `fig01_network_and_reduction` (NEW v3) · §3.3.1

**Caption.** Study network and its two reductions. (a) The Parent network, built from public GIS asset geometry (770 nodes, 869 pipes; pipes drawn along their GIS routes), with the 179 nodes retained by exact reduction. The 608 dark pipes are represented inside one of the 259 exact-reduced edges; the 261 light pipes are removed as provably zero-flow dead ends. (b) The map-reduced network (45 nodes, 61 edges), an approximate topology heuristic applied to the same Parent. Its edges are drawn as straight chords between retained nodes and are not pipe routes. In both maps, squares mark the 12 pressure sensors (the inherited reference layout), circles the nine original truth sites (four of them on sensor nodes) and the triangle the fixed-head source. (c) Node count over the 610 exact operations (230 dead-end prunes, 361 series contractions, 19 reduction-created parallel merges; rug at the bottom), with the six E5 rungs circled. Reduction stops at 179 nodes: the remaining unprotected nodes are 134 junctions of degree three or more, which only a star–mesh transform could eliminate, and that transform is not exact for the Hazen–Williams exponent 1.852. The map-reduced network is not a step of this sequence. Exactness holds for the stated steady-state model, demand assignment and protected roles. Geometry is representative public-GIS context, not a calibrated utility model.

**Alt text.** Two maps of the same water network and a staircase chart. The left map shows the 770-node Parent pipes along their routes, with the 179 nodes kept by exact reduction. The right map shows a 45-node approximate network drawn with straight lines. Both mark 12 sensors, nine truth sites and the source. Below, node count falls from 770 to 179 over 610 exact operations, with six rungs circled.

```latex
\begin{figure}[t]\centering
\includegraphics[width=0.9\textwidth]{results/final_report_figures_20261010_v3/figures/fig01_network_and_reduction.pdf}
\caption{Study network and its two reductions. ...}\label{fig:network}
\end{figure}
```

## Figure 2 — `fig02_exactness_and_cost` (NEW v3) · §4.2

**Caption.** Exactness and cost of network reduction. (a) Maximum head difference from the Parent at every retained node, on a logarithmic scale.
- *Exact ladder:* lines give demand states 0 and 114 at each of the 610 exact-operation prefixes (770 → 179 nodes). Diamonds give the E5 forward-map identity check: the maximum sensor-head difference against the 179-node rung over 1,296 values per rung.
- *336 demand states:* the lilac strip at 179 nodes is the exact-reduced network (maximum 2.6 × 10⁻¹⁸ m). The coral strip at 45 nodes is the map-reduced network at the 45 common anchors (0.016–0.382 m; states 0 and 114 highlighted).
- *Reference lines:* the dotted line is the E5 identity gate (10⁻⁹ m); the dashed line is the Phase-8 numerical-precision acceptance bound (1,000 ULP of the head scale, 1.4 × 10⁻¹⁵ m).
- *Omitted:* the self-comparisons (179 against itself, Parent against Parent), which are identically zero.

(b) Wall time for three different workloads, plotted separately and never combined:
- mean nonlinear one-sparse time per trial (9 clean trials per rung; 9.77 s → 1,366 s; 140×);
- the sequential linear full sweep (matrix build, clean-truth generation and 1,728 scored trials; 4.96 s → 450.1 s; 90.7×);
- the matched forward 40-solve suite (median of three runs; Parent 44.7 s, Exact 0.589 s, Map 0.242 s; 75.95× and 184.84×).

Ratios are Parent over arm, from single-machine runs, and specific to each workload. Panel (a) is a set of validation gates; panel (b) is post-hoc descriptive. The figure shows hydraulic exactness and cost only. Localisation invariance across the rungs is reported in the text (E5, P = 9 closed world).

**Alt text.** Two log-scale panels. Left: head differences between reduced networks and the Parent. Exact reductions stay near 10⁻¹⁷ to 10⁻¹⁹ m at every step from 770 to 179 nodes, far below a 10⁻⁹ m gate. The approximate 45-node network differs by 0.016 to 0.38 m. Right: wall time falls with node count for three separately labelled workloads, with ratios of 140, 90.7, 76 and 185 times.

## Figure 3 — `fig05_candidate_density` (REUSED) · §4.3

**Caption (corrected).** Accuracy against candidate-pool size P (Exact→Exact; 12-sensor reference layout; nine original truth sites, four on sensor nodes; 1,296 headline trials per pool and estimator; (a) nearest-signature, (b) nonlinear one-sparse). Random pools hold the truth plus P − 1 nodes drawn from the other 177 retained nodes. Curves are exact expectations over draws. Lines are the pessimistic tie endpoint and the darker band extends to the optimistic endpoint. The light band (Top-1) and thin dotted lines (within 500 m) are the hierarchical 95% bootstrap envelope (B = 2,000, seed 20260802, state → case → (σ, repeat)). The thin lilac line is the fixed-nine pool. Squares are retained nested-chain means; their bars are 5th–95th percentiles over 50 chains, not confidence intervals. P = 9 and P = 178 are single pools. The pre-declared H1 contrast (P = 178 minus P = 9) is supported for both estimators. Because the pools are nested, the direction of the decrease is guaranteed by design and only its size is measured. P = 9 is a closed world; P = 178 is the full retained-node pool, not network-wide accuracy. Chance is 1/P (0.111 at P = 9; 0.0056 at P = 178).

**Alt text.** Two panels of accuracy falling as candidate-pool size grows from 1 to 178, for top-1 and within 500 m, with markers for retained nested chains.

## Figure 4 — `fig04_accuracy_by_truth_group` (REUSED) · §4.3

**Caption.** Accuracy by noise level for the four original sensor-node truths, the five original non-sensor truths and 12 newly sampled retained truths (P = 178; headline magnitudes; original truths Exact→Exact, new truths Parent→Exact). Points are seeded values with hierarchical 95% CIs computed within each group, σ and estimator. The noiseless condition is a separate marker. Per σ there are 108 (sensor-node), 135 (non-sensor) and 108 (new) trials. The original groups have three repeats per noisy condition; the follow-up has one. The new group includes one sensor node (PN0082). Post-hoc descriptive; the groups are not a matched comparison.

**Alt text.** Four panels of top-1 and within-500-m accuracy against noise for two estimators. Sensor-node truths stay well above non-sensor and newly sampled truths at every noise level.

## Figure 5 — `fig07_magnitude_error` (REUSED) · §4.4

**Caption (corrected).** Leak-magnitude error at σ = 0.1 mm, headline magnitudes, P = 178 (Parent→Exact; 243 trials per estimator), as empirical CDFs split by whether the seeded Top-1 location was correct (nearest-signature 72 correct / 171 incorrect; nonlinear 87 / 156). Open circles mark the 90th percentile and crosses the 95th. The dashed line at relative error 1 is where collapsed fits (q̂ < 10⁻⁹ m³ s⁻¹) sit. Median relative error given a correct location is 0.014 (nonlinear) and 0.67 (nearest-signature). The ECDFs carry no bands; hierarchical CIs for each quantile are in `tables/magnitude_tables.csv`. Post-hoc descriptive.

**Alt text.** Two cumulative-distribution panels of magnitude error, relative and in litres per second, split by correct and incorrect location. The nonlinear correct-location curve rises earliest; the linear curves sit to the right.

## Figure 6 — `fig08_snr_accuracy` (REUSED) · §4.5

**Caption.** Accuracy against sensor SNR (‖Δh_clean‖₂ / (σ√12)) on the SNR grid (P = 178; Parent→Exact; 8 leak sizes × 9 truths × 3 states × [noiseless + 7 σ × 3 repeats] = 4,752 trials per estimator). (a, b) Pooled accuracy in fixed SNR bins: lines are the pessimistic tie endpoint, the darker band the optimistic endpoint and the light band the hierarchical 95% CI envelope. Noiseless trials (216 per estimator) are the markers at ∞. Strips give trials per bin; the four highest-SNR bins hold 48, 39, 12 and 9 trials from 6, 6, 2 and 2 sites. (c) Seeded Top-1 by truth type with hierarchical 95% CIs. Bins share common random numbers and are not independent. No detection threshold is implied. Panels (a, b) are an approved descriptive characterisation; panel (c) is post-hoc.

**Alt text.** Accuracy against SNR for two estimators with bin counts, and a lower panel splitting top-1 by truth type. Accuracy is low below SNR 0.5, rises steeply between 1 and 10, and sensor-node truths score higher.

## Figure 7 — `fig09_sensor_count` (NEW v3, label fix) · §4.6

**Caption (corrected).** Sensor-count mechanism (nearest-signature; Parent→Exact; P = 178; σ = 0.1 mm; headline magnitudes). Each count is split by whether the truth lies on one of that configuration's active sensors. The share of trials with an on-sensor truth is 44.4% (12 sensors), 31.1% (9), 24.4% (6) and 8.9% (3). Lines pool the five sampled subsets with hierarchical 95% CIs from common trial resamples; dots are individual subsets. Twelve sensors is the inherited reference layout (243 trials). Nine, six and three are seeded random subsets (1,215 trials each). Top-1 for off-sensor truths is low and nearly flat, so pooled Top-1 mostly tracks how many truth-site sensors survive subsetting. Within 500 m for off-sensor truths shows the cleaner count effect. Count and placement vary together. Post-hoc descriptive (subsets fixed before scoring); linear only.

**Alt text.** Two panels of accuracy against 12, 9, 6 and 3 sensors, split by whether the truth is on an active sensor. On-sensor accuracy is high and variable. Off-sensor top-1 stays near zero, and off-sensor within-500 m falls from about 47% to about 22–24%.

---

## Figure D7 — `sfig07_method_shortlist` (NEW v3) · Appendix D

**Caption.** Point estimate versus ranked shortlist for five linear-model estimators, in two separate experimental scopes. k is the number of locations returned. Panels (a, c) are the historical 45-node benchmark: all 44 non-source junctions eligible; repaired solver route; 42,840 retained locked-test trials per method out of 47,520 planned (one unusable state and 24 failed scenarios excluded); 5/10/20% leaks; 0.1 mm noise; common-seed tie order, seed 20260917. Panels (b, d) are the exact-reduced 179-node network: P = 178 retained nodes; Parent→Exact; 243 observations per method; states 195/34/114 × nine original truths × 5/10/20% × three noise replicates at 0.1 mm. These are the same observations as Figures 5–7 at 0.1 mm. (a, b) Coverage (truth in the shortlist) against k = 1–10, markers at k = 1, 3, 5, 10; the grey line is random selection, k/P. (c, d) Coverage against the mean burden proxy: total Parent (or n45) pipe length incident to the shortlisted nodes. This is not crew travel, excavation cost or a connected search zone. LASSO and NNLS/BVLS return only their active support (median three nodes), so their shortlist is capped at the support. Positions filled by the seeded tie order among zero coefficients are not counted. Retained Top-10 including tie-fill is historical LASSO 38.8% versus 27.7% support-only, and NNLS 40.5% versus 26.2%. Oracle MF uses the true magnitude and is a non-deployable diagnostic, not an upper bound. Blue squares in (b) are nonlinear one-sparse seeded Top-k on the same 243 observations, with tie intervals; the short navy bars are nearest-signature tie intervals. Nearest-signature: 32.4% → 62.8% → 75.2% → 89.0% (historical) and 29.6% → 44.0% → 47.7% → 54.7% (P = 178) at k = 1/3/5/10. Its retained 12-sensor hierarchical 95% CIs at P = 178 are [17.7%, 41.2%] (Top-1) and [33.3%, 77.4%] (Top-10). The two scopes differ in network, truth population, states and trial count, so the difference between panels is not a network-size effect. Historical values are retained (pre-declared claims at k = 5 and 10). The P = 178 five-method evaluation was run on 2026-10-07, after the experiment freeze, and is post-hoc descriptive.

**Alt text.** Four panels comparing five estimators. Top row: coverage against shortlist size from 1 to 10. On the historical 45-node network nearest-signature rises from 32% to 89%; on the 179-node network it rises from 30% to 55%, with nonlinear points slightly higher. Sparse estimators plateau near 26–31%. Bottom row: the same coverage against mean incident pipe length.

---

## Appendix D (reused, captions as in their caption JSON)

`fig06_coverage_burden`, `sfig01_site_map`, `sfig02_site_heterogeneity`, `sfig03_pool_conditions`, `sfig04_warm_start`, `sfig05_accuracy_by_noise`, `sfig06_density_by_noise`: use the `caption` field of each `results/report_support_20260928/figures/paper/<stem>.caption.json` unchanged. One edit to sfig01: it calls sensors "coral squares", which is right for that figure but opposite to Figure 1. Say "squares" without a colour, or rebuild it.

## Word insertion (current drafting medium)

Insert the PDF where Word accepts it (or SVG in Microsoft 365), otherwise the 400-dpi PNG, at **14.4 cm width, 100% scale, no cropping**. Put the caption in Word's caption field, and the alt text in Format Picture → Alt Text.
