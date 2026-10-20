# Final four-figure register

Corrected stage-2 package; branch s2-research-final. F2 B/F5 A unchanged; F8/F6 final targeted corrections only. 144 mm placement; guide-compliant UoA palette and Inter figure type ≥8 pt; 12 pt Times New Roman manuscript body/captions. Frozen assets remain separate from the live manuscript.

## Footprints

Measured from actual LaTeX PDFs, in mm. Float = graphic canvas through complete caption bottom including caption gap, excluding surrounding float glue. Full precision is in MEASUREMENTS.csv and integration/build_results.json.

| Slot | Placed graphic | Caption | Complete float | Previous float | Change | PDF page |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| F2 | 58.005 | 65.372 | 127.243 | 127.243 | +0.000 | 21 |
| F5 | 76.006 | 65.372 | 145.244 | 145.244 | +0.000 | 22 |
| F8 | 104.008 | 75.564 | 183.439 | 183.439 | +0.000 | 23 |
| F6 | 70.006 | 50.083 | 123.955 | 129.956 | -6.000 | 24 |

## Figure files, captions and provenance

### F2

[Vector PDF](figures/fig02_exactness_and_cost_B_approved.pdf) · [SVG](figures/fig02_exactness_and_cost_B_approved.svg) · [PNG](figures/fig02_exactness_and_cost_B_approved.png) · [Plotted CSV](source/fig02_exactness_and_cost.csv) · [LaTeX caption](captions/fig02_exactness_and_cost.tex)

**Caption.** Hydraulic fidelity and workload-specific cost relative to the 770-node Parent. (a) Per-state maximum head differences across 336 demand states at 45 comparison anchors for Exact (179 nodes) and Map (45 nodes). The separate all-179-retained-node check has the same worst-case maximum, 2.60e-18 m. Parent self-comparison is exactly zero and omitted from the log axis. Open endpoints and segments show descriptive minimum–maximum values across states, not confidence intervals. (b) Separate timing workloads at Parent/Exact endpoints; Map inversion times were not measured. The matched 40-forward-solve benchmark uses the median of three runs. The linear sweep includes matrix construction, clean-truth generation and 1,728 scored trials; nonlinear times average nine clean trials per rung. Ratios are Parent/arm on one machine, with separate work definitions; no common end-to-end speedup is implied. E5 prefix and sensor-identity gates and the full timing ladders are retained in supporting material. Equivalence is conditional on the tested synthetic model and protected roles.

**Provenance.**

- `results/representation/e5_20260915/figures/tables/head_error_curve.csv` — SHA-256 `0dc79cdf18fd63c9910352bfca5c44e07fdabe30be919ca90205618a43961cee`
- `results/representation/e5_20260915/e5_forward_map_gate.json` — SHA-256 `b4f09c216a2192b5c0a52de2b16dda89e6bb1e5b2e434b79487539c488819353`
- `data/network_design/titahi_bay_gloaming_hill/hydraulic_comparison/parent_vs_exact_reduced_state_errors.csv` — SHA-256 `723b047b0fdcdf4bf0006713aa51ddb589e9fe3f4bccf4d55786a968bb5fb839`
- `data/network_design/titahi_bay_gloaming_hill/hydraulic_comparison/parent_vs_map_reduced_state_errors.csv` — SHA-256 `6832555de5c3086541d35ab6bcb1594b406ecc4b564aa174e0b9802ab61d91c2`
- `data/network_design/titahi_bay_gloaming_hill/hydraulic_comparison/hydraulic_comparison_summary.json` — SHA-256 `7e484af57cdf9004244ca3a082e993f03959ba1e00cc9431ca7514bb7f5d8019`
- `results/representation/e5_rungs_clean_20260921/figures/tables/nonlinear_tractability.csv` — SHA-256 `4ecc1360936c28362533c62cf52b0d43cfdec61475dfae97ee6dc33730b1965e`
- `results/representation/e5_rerun_noisebank_20260916/1F_linear/1F_linear_summary.json` — SHA-256 `cc76ff4a3e41a5b8aaeb892187e998a3f9f8d72f610a9c99de2722473a3ddbf0`
- `data/network_design/titahi_bay_gloaming_hill/phase9_decision/runtime_summary.csv` — SHA-256 `62615902311e019f467f7e451453aa3316d170c94f161e28462816ec0a341894`
- `results/report_support_20260928/figures/paper/source/fig02_exactness_and_cost.csv` — SHA-256 `8d35070b3b8e97a886b5894c9b858c7e7f538d405a05cbd5d2775dbabb9a236e`

**Status.** verified corrected assets, frozen; live integration withheld.

### F5

[Vector PDF](figures/fig05_candidate_density_A_final.pdf) · [SVG](figures/fig05_candidate_density_A_final.svg) · [PNG](figures/fig05_candidate_density_A_final.png) · [Plotted CSV](source/fig05_candidate_density.csv) · [LaTeX caption](captions/fig05_candidate_density.tex)

**Caption.** Candidate-space effects with nine fixed truth sites, 12 inherited sensors and 1,296 headline trials per estimator (Exact-to-Exact, three selected demand states, 5/10/20% leaks). Columns identify estimators. Random-pool curves are exact expectations for the truth plus P−1 candidates drawn from the other 177 retained nodes; lines show pessimistic tie endpoints and hatching extends to optimistic endpoints. Solid circles encode Top-1, dashed open triangles within 500 m. The pale band is the retained hierarchical 95% CI envelope for Top-1 only. The dash-dot Top-1 curve instead contains all nine truths plus random fill from 169 other nodes. Squares show retained seeded pools; bars at P=20,45,90 are p5–p95 over 50 nested chains, not confidence intervals; endpoint pools have n=1. H1 annotations report seeded fixed-nine P178−P9 contrasts with paired hierarchical 95% CIs (B=2,000, seed 20260802; state→case→(noise,repeat)); both satisfy the declared −5 pp upper-bound rule. P=1 is trivially 100% because the truth is forced into the pool; P=1–8 remain in the supporting reference. The truth population never expands; these are not network-wide accuracy estimates.

**Provenance.**

- `results/report_support_20260928/figures/paper/source/fig05_candidate_density.csv` — SHA-256 `12c92ebb524257926dcb97ff5b50dc5a66abb04d686c6d22dfce84a35f2d4ba4`
- `results/candidate_density/candidate_density_wrapup_20260926_v2/curves.csv` — SHA-256 `6cd4a09fac0a9559475a6684ef0f1aa3bd2bb6ebcfecd24d219af43b68295370`
- `results/candidate_density/candidate_density_20260921/06_tables/point_top1_per_chain.csv` — SHA-256 `83591d12427684832e99dbb5d7995e7b78ac60c3f858feb4d6c09925a312d515`
- `results\candidate_density\candidate_density_20260921\06_tables\primary_claim.json` — SHA-256 `630a7be2658142dc61f72f829075463fd82adb1a6c5ec32f302cd27b597186fa`

**Status.** verified corrected assets, frozen; live integration withheld.

### F8

[Vector PDF](figures/fig08_snr_accuracy_refined.pdf) · [SVG](figures/fig08_snr_accuracy_refined.svg) · [PNG](figures/fig08_snr_accuracy_refined.png) · [Plotted CSV](source/fig08_snr_accuracy.csv) · [LaTeX caption](captions/fig08_snr_accuracy.tex)

**Caption.** Accuracy against sensor SNR (RMS clean head signal over 12 sensors divided by noise standard deviation σ), P=178, Parent-to-Exact. The grid contains 4,752 trials per estimator: eight leak sizes × nine truths × three states × [noiseless + seven noise levels × three repeats]; none are excluded. (a,b) Pooled Top-1 and within-500-m accuracy in 17 fixed noisy bins. Lines are pessimistic tie endpoints; hatching extends to optimistic endpoints and pale bands retain the hierarchical 95% CI envelopes. Separate ∞ markers show 216 noiseless trials per estimator. The table gives exclusive upper bounds for the first 16 noisy bins (starting at zero); the last column denotes SNR ≥1000. Counts are trials per estimator and distinct truth sites. (c,d) Seeded Top-1 for four sensor-node and five non-sensor truths, separately by estimator; x is geometric-mean SNR within bin/type and bars are within-bin/type hierarchical 95% CIs. Filled/solid marks identify linear, open/dashed nonlinear; circles identify sensor-node truths and squares non-sensor truths in these lower panels. Retained intervals use B=2,000, seed 20260802, state→case→(σ,repeat). Bins share common random numbers and are not independent. Pooled panels are an approved descriptive characterisation; truth-type splits are post-hoc. No detection threshold or causal truth-type effect is identified.

**Provenance.**

- `results/report_support_20260928/figures/paper/source/fig08_snr_accuracy.csv` — SHA-256 `1f627f91a954bd5b709572da973dce94f2be59dca50cc5911f88598775f0dd07`
- `results/candidate_density/snr_detectability_20260926_v2/05_analysis/accuracy_by_snr.csv` — SHA-256 `cd9b6689527bca6dd8ed5d2cc2a158163c4d398b8cf4de78fba0ae563c3afab7`
- `results/candidate_density/snr_detectability_20260926_v2/05_analysis/trial_rows.csv` — SHA-256 `593d35c14191216a5e381061edc8de6bec685427cc3dbe2a678c6a02135a5c2f`
- `results/report_support_20260928/tables/snr_support.csv` — SHA-256 `966617d23e2f55c7225af77125da6408244cc7e7f8d6a0d8f75dc37bfe273284`
- `results/report_support_20260928/tables/sensor_split_snr.csv` — SHA-256 `98eeb8c8ea05f0d23f26e6913c47fe9d0f360e246f835877480ddeb66a7ecb40`

**Status.** verified corrected assets, frozen; live integration withheld.

### F6

[Vector PDF](figures/fig06_coverage_burden_refined.pdf) · [SVG](figures/fig06_coverage_burden_refined.svg) · [PNG](figures/fig06_coverage_burden_refined.png) · [Plotted CSV](source/fig06_coverage_burden.csv) · [LaTeX caption](captions/fig06_coverage_burden.tex)

**Caption.** Stored-rank Top-k coverage versus mean incident Parent-pipe length (Exact-to-Exact; nine fixed truths, 12 sensors; 1,296 headline trials per estimator: three selected states, 5/10/20% leaks, all declared noise conditions). Curves identify pools P; markers advance k=1 to min(P,10). P=9 reaches 100% at k=9 by construction. Shading at P=9/178: hierarchical 95% coverage CIs (B=2,000, seed 20260802; state→case→(σ,repeat)). Whiskers at P=20/45/90: coverage and burden p5–p95 across 50 candidate chains, not CIs. Stored-rank Top-k and selected-point Top-1 can differ for nonlinear near-ties; formal H1 uses selected-point scoring. Burden counts each Parent pipe incident to the shortlist once: an inspection proxy, not a survey route, monetary cost or connected search zone. Post-hoc; no operating k is selected.

**Provenance.**

- `results/report_support_20260928/figures/paper/source/fig06_coverage_burden.csv` — SHA-256 `259f3a53f704a5388722855f96f9fbaa7a179d80dd054ac0d5d41793c8f1a308`
- `results/candidate_density/candidate_density_20260921/06_tables/set_coverage_burden_curve.csv` — SHA-256 `5b92e92fa7e6d17795a4a591ae90eca71f02effdf480af5646e487f58f86d4a2`
- `results/candidate_density/candidate_density_20260921/05_rung_slices/slices_long.csv.gz` — SHA-256 `fe45422874afa2a003a69df442d56802d4eddd4a6d7f52acadf155601a5a612b`

**Status.** verified corrected assets, frozen; live integration withheld.

## Review and placement

[True-size comparison](TRUE_SIZE_COMPARISON_A3.pdf) · [Grayscale proof](GRAYSCALE_PROOF_A3.pdf) · [A4 12 pt Times sheets](PLACEMENT_A4_12pt_TIMES.pdf) · [Corrected Section 4](integration/proposed/SECTION4.pdf) · [Accepted-stage-2 control](integration/reference/SECTION4.pdf) · [Placement report](PLACEMENT_REPORT.md) · [Verification](qa/final_checks.json). Print A3 comparisons at 100%, without fit-to-page. Comparison captions are 10 pt; manuscript/A4 captions are 12 pt.
