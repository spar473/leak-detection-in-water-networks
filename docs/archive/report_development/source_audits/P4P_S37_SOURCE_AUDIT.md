# P4P ENGSCI 700 — §3.7 Experimental Design, Metrics, Statistics and Numerical Validation: Source Verification Audit

Audit date: 10 October 2026 (Pacific/Auckland). This is a read-only technical evidence audit and handover, not manuscript prose. No source, result, figure, notebook, manuscript or Prism file was modified; no hydraulic simulation, estimator, bootstrap, test suite or figure builder was run. Small read-only inspections of existing tables, manifests and `.npy` headers were made; every number I computed myself is tagged **[R]**.

Evidence-tag legend used throughout:

- **[V]** verified in this audit by reading the cited source lines or opening the cited retained artifact.
- **[R]** audit recomputation from retained rows/tables (arithmetic, counts, group-bys); nothing was refit or re-simulated.
- **[C]** carried forward from the earlier source audits `P4P_S34_SOURCE_AUDIT.md`, `P4P_S35_SOURCE_AUDIT.md`, `P4P_S36_SOURCE_AUDIT.md`. Those files are untracked working documents, not scientific authority; their cited lines were re-read only where this audit tags the same item **[V]**.

## Assessment

**§3.7 can be drafted without new simulations.** Every design value, denominator, metric definition, resampling procedure and numerical gate needed for accurate prose exists in retained code, protocols or result files. What cannot be done honestly is to write one generic “experimental protocol”. The project contains **seventeen distinct experimental families** (matrix in B) that differ in truth network, inversion network, candidate dictionary, truth population, noise generator, ranking rule, uncertainty procedure and numerical gate. The ten hazards that most threaten a coherent §3.7 are:

1. **Three different “Top-1 / Top-k” objects.** Phase 8 and E-series linear scoring use one seeded order, so rank-1 coverage equals the selected point. Nonlinear E-series/density/SNR rows keep a *stored objective-order* rank that is **not** the seeded draw from the winning tie block; k=1 coverage can differ from point accuracy (E.1–E.3).
2. **Closed-world P=9 versus P=178 with a fixed nine-site truth population.** Every one of the nine truths is guaranteed searchable at P=9; at P=178 the dictionary grows but the truth population does not. Four of the nine truths (PN0019, PN0048, PN0466, PN0520) are sensor nodes (B, D).
3. **At least eight different uncertainty or dispersion constructions** (Wilson on pooled dependent trials; 10,000-resample case bootstrap; 4,000-resample row-level bootstrap with replicates as cases; 1,000/2,000-resample state→scenario→replicate bootstrap with as few as 3 state clusters; 2,000-resample location bootstrap; seed-cluster bootstrap with 5 clusters; chain percentiles that are not intervals; Spearman p-values on nested dependent points). No multiplicity control exists anywhere (H).
4. **Three incommensurable speed ratios** (75.95× matched forward 40-solve; 90.7× sequential linear sweep pipeline; 139.9× estimator-internal nonlinear per-trial), each with a different boundary. The 90.7× figure is dominated by truth generation and matrix build, not estimation (J).
5. **At least five distinct “residual” quantities** inside the hydraulic solver and estimator gates, with different units and thresholds (I.1).
6. **“Demand state” is a scale, not a spatial scenario.** The 336 states are one fixed spatial pattern rescaled (σ₂/σ₁ = 2.95×10⁻⁶ **[R]**); the three study states 195/34/114 are the minimum/median/maximum total demand (ranks 1/169/336 **[R]**).
7. **Environment drift across families.** Phase 8/9 and the E5 timing ladder used the `.venv` stack (NumPy 2.0.0, SciPy 1.14.0 where recorded); E2–E4, candidate density, follow-up, SNR and sensor-count used system CPython 3.12.10 / NumPy 2.5.1 / SciPy 1.18.1. The sensitivity tensor was built under Python 3.12.12 (A.5).
8. **SNR V2 uses deliberately correlated noise** (one retained draw scaled across σ and shared by the 5 % magnitude and the five smaller magnitudes) and retains 453 hydraulically unacceptable *losing* fits (G.2, I).
9. **Post-freeze, untracked and git-ignored evidence exists** (7 Oct 2026 Exact-179 EPANET comparison; five-linear-method P=178 shortlist evaluation; `report_support_20260928` tables). It must not be cited as frozen evidence (A.4).
10. **Superseded wording remains in retained files** (sensor-count “design fixed before scoring”; SNR V2 “two sensor sites”; T1 `sign_convention`; density pre-declaration “paired case bootstrap”). The corrections register governs (L).

## A. Repository authority and source inventory

### A.1 State at audit entry

| Item | State |
| --- | --- |
| Branch | `s2-research-final`, tracking `origin/s2-research-final` **[V]** |
| HEAD | `3005cb4f900dd47ac9c7c9f16340a203a2f5b454` (committed Mon 5 Oct 2026 00:06 +13) **[V]** |
| Tracked changes | None (`git diff --stat` empty; `git status` shows only untracked paths) **[V]** |
| Authorised write | This new `P4P_S37_SOURCE_AUDIT.md` only |
| Prohibited and not done | Source/manuscript edits, simulations, result/figure regeneration, test runs, branch change, commit, push |

Pre-existing untracked paths at entry, all preserved untouched (the three prior audits are among them):

```text
P4P_S34_SOURCE_AUDIT.md   P4P_S35_SOURCE_AUDIT.md   P4P_S36_SOURCE_AUDIT.md
inverse-model/notebooks/final_report_poster_figures.ipynb
inverse-model/notebooks/final_report_poster_figures_v2.ipynb
results/final/report_poster_figures_20261007/    results/final/report_poster_figures_20261007_v2/
results/final_report_figures_20261007_v1/        results/final_report_figures_20261010_a4/
results/final_report_figures_20261010_v3/
scripts/visual_reports/build_legacy_poster_package.py
scripts/visual_reports/final_report_poster.py    scripts/visual_reports/legacy_poster_package/
tests/test_final_report_poster_v2.py             tests/test_legacy_poster_package.py
```

Git warns that the global ignore file is inaccessible, so ignored-file completeness is not certified. The maintenance guide’s historical `kevin-test` expectation (`docs/REPOSITORY_MAINTENANCE.md:37–39`) does not authorise leaving the checked-out feature branch. The maintenance guide’s rule that a recorded expectation must not be silently patched to match code (`:152–169`) is respected: this audit changes no expectation. **[V]**

### A.2 Authority order and status taxonomy

Order of authority applied: (1) user scope, `AGENTS.md`, the complete `docs/REPOSITORY_MAINTENANCE.md`; (2) `docs/CORRECTIONS.md` and the superseding `docs/RESEARCH_LOG.md` entries; (3) workload-specific protocols, pre-declarations, addenda, manifests and retained rows; (4) current implementation traced from runner to estimator (current source is not automatically the executable that produced an older package; the manifests’ `code_commit` and source hashes are); (5) active guides (`PROJECT_GUIDE.md`, `REPRODUCTION.md`, `VALIDATION_CONTRACTS.md`); (6) figure/caption/README text, which may never override (2)–(3). `docs/FIGURE_GUIDE.md` is presentation guidance, not evidence (`REPOSITORY_MAINTENANCE.md:87–90`). **[V]**

| Status class | Meaning | Examples in this project | How §3.7 may cite it |
| --- | --- | --- | --- |
| **Frozen / pre-declared** | Protocol hash fixed before the run | `docs/STAGE1_PREDECLARATION.md` (E1–E5); `docs/CANDIDATE_DENSITY_PREDECLARATION.md` + Addenda 01–02; follow-up pre-declaration + Addenda 01–02; SNR V2 pre-declaration; Phase 8 `PREREGISTRATION.json`; Phase 9 `DECISION_CRITERIA.json`; frozen Phase 0–4 protocols | As the declared design; failed gates stay failed |
| **Prospective descriptive** | Fixed grid/analysis, explicitly no hypothesis test | SNR V2 (`§Evidence role`) | As characterisation; no significance language |
| **Post-hoc descriptive extension** | Analysis chosen after seeing results | Map–Exact −19.34 pp contrast; sensor-count; wrap-up tie-interval claims; `08_posthoc_blindspot`; report-support tables; linear−nonlinear contrast at P=178 | Must be labelled post-hoc everywhere |
| **Corrected evaluation** | A frozen verdict re-evaluated under an addendum, original retained | GF1 (failed 1/322 → passes 322/322 under Addendum 02); E5 retained-noise-bank rerun; SNR key replay | Report both verdicts |
| **Historical / invalidated** | Withdrawn or superseded | Phase 4 graph-prior benefit; NNLS/BVLS N2+N3 arms; capped Parent-nonlinear non-completion; E5 `efig03/efig04`; original 143/243 E5 endpoint (comparability only) | Cite only as retracted/superseded |
| **Current implementation** | Working-tree code | e.g. `candidate_density/derive.py` | Never as proof of what a frozen run executed |
| **Post-freeze local computation** | After the 1 Oct 2026 experiment freeze, untracked/ignored | 7 Oct `epanet_179`, `shortlist_179`, `candidate_pool_45` | Not claim-table evidence without a recorded claim row (A.4) |

### A.3 Source inventory (what was read, role, pin)

| Source | Role | Pin / availability |
| --- | --- | --- |
| `AGENTS.md` (12 l.), `docs/REPOSITORY_MAINTENANCE.md` (183 l.) | Repository rules | read in full **[V]** |
| `docs/CORRECTIONS.md` (54 l.) | Superseding register (29 dated rows + 3 open items) | sha256 `c2a6dc03…` **[V]** |
| `docs/PROJECT_GUIDE.md` (947 l.), `docs/VALIDATION_CONTRACTS.md` (198 l.), `docs/REPRODUCTION.md` (874 l.) | Active guides | read; `REPRODUCTION.md` §Representation, §Candidate-density, §SNR read in full **[V]** |
| `docs/STAGE1_PREDECLARATION.md` | E1–E5 contract | sha256 `b4ce5b62…ac88d` = config pin `representation_study/config.py:20` **[V]** |
| `docs/CANDIDATE_DENSITY_PREDECLARATION.md`, `…ADDENDUM_01/02.md` | Density contract | sha256 `221fb390…0e6c`, `83428593…c03e`, `825667f4…c578` = pins in `candidate_density/config.py:29–31` **[V]** |
| `docs/CANDIDATE_DENSITY_FOLLOWUP_PREDECLARATION.md`, `…ADDENDUM_01/02.md` | Follow-up contract | sha256 `636ee0b3…4091`, `43b0e136…077a`, `e02095d8…b60d`; the first matches the `03_inference/manifest.json` pin **[V]** |
| `docs/CANDIDATE_DENSITY_SNR_PREDECLARATION_V2.md` | SNR V2 contract | sha256 `2201647c…ba03` (working-tree file; “a commit is not required”, `:3–6`) **[V]** |
| `docs/archive/frozen_validation/` (Phase 0–4 protocols, `PHASE1_CLOSEOUT.md`, `EXTERNAL_HYDRAULIC_VALIDATION_PROTOCOL.md`) | Historical validation contracts | read Phase 1 closeout and protocol §§tolerances **[V]** |
| `docs/archive/E5_CLOSEOUT.md`, `E5_INTERPRETATION_NOTE.md` | E5 execution record | tracked (via `.gitignore` exceptions) **[V]** |
| `docs/BLAS_MANIFEST_ERRATUM.md` | BLAS metadata erratum | read **[V]** |
| `data/network_design/titahi_bay_gloaming_hill/{localisation_validation,sensitivity_validation,hydraulic_comparison,phase9_decision}/` | Controlled-network evidence | tracked; manifests/summaries/array headers read **[V]** |
| `results/representation/{E2_matched_20260912,execution_20260912,e5_*,parent_nonlinear_clean_20260919,rung*_nonlinear_clean_20260921}/` | E-series, E5 | tracked; case tables and manifests read **[V]** |
| `results/candidate_density/{candidate_density_20260921,…followup_20260923,snr_detectability_20260926_v2,sensor_count_20260926,…wrapup_20260926_completion,…review_20260926_v2}/` | Density, follow-up, SNR, sensor-count | tracked except the four SNR payloads ≥50 MiB (D13: local-only, `docs/REPRODUCTION.md:753–835`) **[V]** |
| `results/workstreams/{point_estimation_model_validation_v1,point_vs_set_estimation_v1_repaired,…}/` | n45 eight-cell, point-vs-set | tracked except `analysis/repair_comparison_metrics.csv` (git-ignored, local only) **[V]** |
| `results/current/{sensor_placement_rejection_pilot_v2,solver_placement_generalisation_pilot_v1}/` | Placement/mismatch pilots | tracked **[V]** |
| `results/report_support_20260928/` | Post-hoc report tables/figures from stored rows | figures tracked; **CSV/JSON tables incl. T1, T2, `manifest.json` are git-ignored (`.gitignore:149–150`), local only** **[V]** |
| Source modules (cited by line below) | Implementation | working-tree HEAD **[V]** |

NOT FOUND in the inspected repository text: the frozen **Report Plan v1.1**, the roadmap/D-log (`roadmap v2026-10-04b`, decisions D13/D19–D21), the Prism manuscript and the “brief 2026-09-28” (`report_kit/…`). The only traces are citations inside `docs/RESEARCH_LOG.md:2519, 2662` and `results/final_report_figures_20261010_a4/FINAL_FIGURE_PLAN.md`. §3.7 section placement in K therefore follows the user’s brief and the six-chapter structure named in that figure plan, not an independently inspected plan.

**Citation convention.** All `file:line` references are repository-relative to this working tree; a range identifies the inspected block, and a later `:line` continues the last named file. Bare module names resolve as follows: `scripts/representation_study/` (`estimators.py`, `noise.py`, `arms.py`, `grid.py`, `probes.py`, `summarize_execution.py`, `build_e5_*.py`, `run_rung_nonlinear_clean.py`; bare `config.py` and `gates.py` mean this directory); `scripts/representation_study/candidate_density/` (`derive.py`, `selection.py`, `chains.py`, `wrapup_density.py`, `wrapup_review.py`, `followup.py`, `state_diversity.py`, `sensor_count.py`, `snr_inference.py`, `snr_derive.py`; its config is always written `candidate_density/config.py`); `scripts/network_design/` (`build_localisation_validation.py`, `localisation_validation.py`); `scripts/research_pipeline/` (`hierarchical_bootstrap.py`, `nonlinear_estimation.py`, `point_set_estimation.py`, `experiment_matrix.py`, `packed_comparison.py`); `scripts/benchmarks/` (`analyse_*.py`); `forward-model-refined/core/solver.py`. Result-file basenames such as `manifest.json` or `summary.csv` continue the package directory named in the same row or sentence. Retained copies of scripts inside result packages are not the cited implementation.

### A.4 Provenance availability and post-freeze material

1. **Local-only evidence.** `results/report_support_20260928/tables/*.csv` and `manifest.json`, and `results/workstreams/point_vs_set_estimation_v1_repaired/analysis/repair_comparison_metrics.csv` exist on disk but are git-ignored and untracked **[V: `git check-ignore`]**. A clone cannot reproduce statements that rest only on T1/T2 or on the repaired coverage table. The four SNR payloads (`04_full/trial_bundles.jsonl` 1.49 GB etc.) are deliberately outside Git (`docs/REPRODUCTION.md:755–766`).
2. **Experiment freeze.** `docs/RESEARCH_LOG.md:2634–2636` records “the experiment freeze of 1 October 2026”. Three computations in `results/final_report_figures_20261007_v1/computations/` post-date it and are untracked/ignored: **(a)** `epanet_179` — a matched-equation EPANET 2.2 comparison of the 179-node Exact network: head normalised MAE 1.18×10⁻¹⁰ %, flow L1 3.16×10⁻⁹ %, continuity 5.3×10⁻¹⁴ m³/s, 11 of 12 gates true; the gate `epanet_no_warning` is **false** (EPANET warning code 6, negative pressure at the zero-datum), so `all_gates_passed=false` and its own status is “COMPLETE WITH CAVEAT” **[V: `computations/epanet_179/validation_summary.json`]**; **(b)** `shortlist_179` — new estimator fits of the five linear methods on 243 retained observations at P=178 (1,215 method-observations, 0 new hydraulic solves, all gates true after an activity-tolerance correction of 94 BVLS floating-bound false failures) **[V: `computation_summary.json`]**; **(c)** `candidate_pool_45` — post-hoc chain derivation on the historical n45 network (chain seed 20261007, 50 chains). The figure plan itself lists the EPANET-179 figure under “Omit / superseded … post-freeze; warning-6 gate fails; would change the M-009/M-010 scope text” and notes that the five-method P=178 values “have no claim-table rows” (`FINAL_FIGURE_PLAN.md`, “Omit / superseded” and “sfig07” sections). Verdict: do not use (a)–(c) as a validated Exact-network EPANET result or as P=178 five-method claims unless the user creates claim rows.
3. **Stale wording in retained files** is catalogued in L-Corrections.

### A.5 Per-family environment and commit provenance **[V]**

| Family | Recorded `code_commit` (ancestor of HEAD **[V]**) | Interpreter / numerics | Workers / concurrency |
| --- | --- | --- | --- |
| n45 eight-cell Phase 6 | `de76b0fc` | Py 3.12.10, NumPy 2.0.0, pandas 2.2.2 | 24 workers, 247 min |
| Phase 8 / hydraulic comparison / Phase 9 | (dataset metadata) | Py 3.12.10, NumPy 2.0.0 (`localisation_validation/metadata.json`; `phase9_decision/runtime_environment.json`) | Phase 8 truth generation single worker (`full_run_summary.json`) |
| Sensitivity tensor | — | **Py 3.12.12**, NumPy 2.0.0, no SciPy recorded (`sensitivity_validation/metadata.json`; `docs/CANDIDATE_DENSITY_ADDENDUM_02.md:14–18`) | — |
| E2/E3/E4 | `d176f7c4` | Py 3.12.10, NumPy 2.5.1, SciPy 1.18.1 | 24 workers |
| E5 retained-bank linear rerun | `38375594` | Py 3.12.10, NumPy 2.5.1, SciPy 1.18.1 | sequential |
| E5 clean nonlinear ladder (timing) | `46785685` | `.venv` Py 3.12.10, **NumPy 2.0.0, SciPy 1.14.0** (`rung179_nonlinear_clean_20260921/manifest.json`) | strictly sequential, BLAS pinned by shell variables |
| Density primary | `02aab4c4` | Py 3.12.10, NumPy 2.5.1, SciPy 1.18.1 | 24 workers, BLAS 1 thread |
| Follow-up inference | `71956e93` | same | 22 workers |
| SNR V2 / sensor-count | base `4d77c84b` | same | pilot 6 workers; full ≤22 |
| Report-support (28 Sep) | — | pinned CPython 3.12.10 / NumPy 2.5.1 / SciPy 1.18.1, run on Linux (approved deviation, `docs/RESEARCH_LOG.md:2526–2530`) | — |

Consequences for §3.7: cross-family timing is never comparable; cross-family numerical equality is tested only by the declared gates (G0a/G0b, G1, GF1, E3≡E2), not assumed.

## B. Master experiment matrix

Notation. **Parent** = canonical 770-node/869-pipe network; **Exact** = 179-node/259-pipe exact reduction; **Map** = controlled 45-node/61-pipe approximate reduction built from the Parent; **n45** = the historical 45-node benchmark `titahi_bay_gloaming_hill_n45_sensors12`, a *different lineage* from Map (`docs/PROJECT_GUIDE.md:8–11, 187–194`). **D** = a state’s total consumer demand (m³/s). **P** = number of searchable candidate sites. “Nine truths” = PN0399, PN0048, PN0609, PN0192, PN0520, PN0466, PN0344, PN0019, PN0061 (`representation_study/config.py:25–27`) — the ten candidate *records* C1–C10 collapse to nine sites because C6 and C9 are both PN0466 **[V: `sensitivity_validation/validation_summary.json`]**. The 12 controlled sensors are PN0019 PN0048 PN0082 PN0097 PN0332 PN0340 PN0466 PN0520 PN0626 PN0654 PN0666 PN0743 (`config.py:21–24`); the sensor∩truth overlap is **4/9** (PN0019, PN0048, PN0466, PN0520) **[R: set intersection]**.

### B.1 Design of each family

| ID | Family — question; **variable deliberately changed** | Truth generated on | Inverted on; searchable candidates | Sensors | Truth locations | States × magnitudes | Observation and noise | Estimators |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| **X1** | Historical n45 baseline: grouped Phase 0–3, Phase 1 EPANET validation, Phase 1E external-truth inverse. *Engine (local vs EPANET 2.2), matrix (local vs EPANET), partition, network size.* | n45 (Phase 0: scenario-generator linear `A·x`; Phase 1: EPANET responses) | n45; 44 non-source (12×44; stored cache 12×45 with zero source column) | 12 inherited (`[2,4,8,9,19,20,26,28,35,36,37,43]`) | Phase 0: asset-derived records (10 distinct nodes/12 records); Phase 1D: nodes 23/41/4 + all 44 columns | Phase 0: 13 calib/12 test scenarios per dataset; Phase 1: fixed 1e-5 m³/s leak | Phase 0 signal-relative noise; Phase 1E noiseless EPANET data | NNLS (all-node and candidate-constrained) in 1E; graded estimators in Phase 0 |
| **X2** | n45 eight-cell model validation. *Generation model (linear `A·x` vs nonlinear hydraulics) × inversion model × noise (0 / 0.1 mm); validated-Jacobian root tolerance 1e-14.* | n45 (linear `Aq` or nonlinear solve) | n45; 44 | 12 | all 44 non-source nodes | 25 states (base + 6 design + 6 validation + 12 locked) × {5,10,20}% D | clean; or 0.1 mm Gaussian × 30 replicates | NS, Oracle MF, NNLS/BVLS, Ridge, LASSO (linear-inversion cells); exhaustive nonlinear one-sparse (nonlinear-inversion cells) |
| **X3** | Controlled hydraulics and sensitivity preservation. *Representation (Parent vs Exact vs Map).* | Parent (reference); Exact and Map solved on the same demands | — (no inversion) | 12 | 9 sites / 10 records | 336 controlled states + base | none | none |
| **X4** | **Phase 8** controlled localisation. *Inverse representation (Parent/Exact/Map matrix) and estimator (5).* | **Parent nonlinear**, shared by all arms | Parent, Exact, Map matrices: raw 12×10, location 12×9 | 12 | 9 sites (10 records) | 336 states × {5,10,20}% D | clean ×1 + 30 noisy at 0.1 mm; same noise tensor for every arm and estimator | NS, Ridge, LASSO (repaired), NNLS/BVLS (repaired), Oracle MF |
| **X5** | Phase 9 decision: matched forward benchmark and fidelity closeout. *Arm at fixed forward workload.* | Parent, Exact, Map solves | — | 12 | 9 sites at 10 % | base + states 195/34/114 | none (timing) | none |
| **X6** | **E1–E4** representation experiments. E1 toy; E2 Exact→Exact; E3 Parent→Exact; E4 Parent→Map. *Inversion network (and for E2 the truth network).* | E1 toy 5-node ring; E2 **Exact**; E3/E4 **Parent** | E2/E3 Exact; E4 Map; P=9 unique sites | E1: 2 (of 4 toy nodes); E2–E4: 12 | 9 sites (E1: toy nodes 1–4) | states 195/34/114 × {1%, 5,10,20}% D (1% exploratory) | clean + σ∈{0.05,0.1,0.2,0.5,1.0} mm × 3 replicates | NS (12×9) + exhaustive nonlinear one-sparse (q ≤ 0.30D) |
| **X7** | **E5** exact-reduction staircase. *Reduction depth k (770→179 nodes).* | each rung’s own network (linear sweep); same rung (nonlinear spot-check) | rung network; P=9 | 12 | 9 sites | linear: 195/34/114 × 4 mags; nonlinear: state 114, 10 %, noiseless | linear: E-series grid (1+5×3); nonlinear: noiseless | NS (all rungs); nonlinear one-sparse (9 trials/rung) |
| **X8** | Packed-network exploratory comparison. *Network for each estimator (linear on Parent, nonlinear on Exact).* | Parent nonlinear | Parent (NS) / Exact (nonlinear); P=9 | 12 | 9 sites | 195/34/114 × {5,10,20}% | clean + 3 retained 0.1 mm | NS, nonlinear one-sparse |
| **X9** | **Candidate density, primary.** *Search-pool size P ∈ {9,20,45,90,178} at fixed network, truth, sensors, noise.* | **Exact** (E2 arrangement) | Exact; P as listed, source excluded; pools nested | 12 | nine fixed truths in every pool | 195/34/114 × {1%, 5,10,20}% | E2 grid (1 + 5×3) | NS, nonlinear one-sparse |
| **X10** | **Follow-up** (pre-declared): GF1 anchor; C1/C2 truth diversity and off-network truth; C3 state diversity. *Truth site population (C1/C2) or demand state (C3).* | **Parent** (GF1, C1, C2); **Exact** (C3) | Exact, P=178 | 12 | GF1: nine; C1/C2: 36 new (12 R retained, 12 D dead-end, 12 S series-interior); C3: nine | GF1/C1/C2: 3 states × {5,10,20}%; C3: 40 random states | σ=0 + five σ at replicate 0 (6 conditions) | NS + nonlinear (GF1, C1, C2); **NS only** (C3) |
| **X11** | **SNR V2** detectability characterisation. *Leak fraction (8 levels) × σ (8 levels).* | Parent | Exact, P=178 | 12 | nine fixed | 195/34/114 × {0.1,0.2,0.5,1,2,5,10,20}% D | σ∈{0,0.01,0.02,0.05,0.1,0.2,0.5,1} mm; scaled retained bank | NS, nonlinear one-sparse |
| **X12** | **Sensor count** (post-hoc). *Row subset of the 12-sensor system (12/9/6/3).* | Parent (retained clean signals) | Exact, P=178 (row slices of the stored 3×12×178 tensor) | 12 reference + 5 sampled subsets each at 9/6/3 | nine fixed | 195/34/114 × {5,10,20}% | 0.1 mm, replicates 0–2, same noise rows projected | NS only |
| **X13** | Placement / solver / model-mismatch pilots (rejection pilot v2; solver–placement v1). *Placement objective; solver; demand/parameter mismatch.* | n45 (and n60) nonlinear, `TruthParameters` on mismatch states | n45 (44) / n60 (59) with nominal parameters | 12 per layout (rejection v2: five objectives + condition-number heuristic + 30 random layouts; solver–placement: four layouts) | all non-source nodes | 24 states (6 design/6 validation/12 locked; half of locked mismatch) × {5,20}% D | independent 0.1 mm, 10 replicates | NNLS(→BVLS) and NS |
| **X14** | Historical point-vs-set (v1, repaired, errsplit). *Estimator route (v1 vs repaired), column scaling, set rule.* | n45 nonlinear (nominal/mismatched states) | n45; 44 | 12 | all 44 | 24 states (6/6/12) × {5,10,20}% | locked 0.1 mm × 30 | NS, Ridge, LASSO, NNLS/BVLS, Oracle MF |
| **X15** | Verified topology-prior replication. *Graph prior vs matched baseline.* | generated n45–n75 families | same | per family | per family | per frozen protocol | clean / noisy | Graph Positive Ridge vs Positive Ridge/NNLS |
| **X16** | Post-freeze local computations (7 Oct). | see A.4 | | | | | | |
| **X17** | Report-support tables/figures (28 Sep). *Re-aggregation of stored rows only.* | none (no solves) | none | | | | | |

### B.2 Counts, pairing, metrics, status and authority

| ID | Conditions, replicates | Valid trials (verified denominators) | Paired? | Primary metrics | Status | Authority (protocol → manifest/results) |
| --- | --- | --- | --- | --- | --- | --- |
| **X1** | Phase 1: 3 representative + 44 columns; 1E: 216 rows; Phase 2: 77 cases/7 sizes; Phase 3: 25 networks planned, 12 completed | 1E 216 finite rows; Phase 3 failures retained (n100/n150 all fail) | Phase 3 seed-clustered | Phase 1: normalised head MAE 0.146 %, flow L1 0.0045 %, sensitivity relative Frobenius 0.201 %, cosine ≥0.999999998 | Frozen protocols; Phase 4 benefit **invalidated**; ambiguity supplement post-hoc | `docs/archive/frozen_validation/*` → `results/next_phase/external_hydraulic_validation_v1*/`; `PHASE1_CLOSEOUT.md` |
| **X2** | 8 cells; 30 noisy replicates | **1,227,600 raw rows** = 5 linear methods × 204,600 + 1 nonlinear × 204,600, where 204,600 = 2 clean cells × 3,300 + 2 noisy cells × 99,000 (3,300 = 25 states × 44 sites × 3 fractions) **[R]** | **Yes**: identical case sets across cells; noise bitwise-identical across the four noisy cells (manifest `controls`) | raw exact, degeneracy-aware, conditioned accuracies, within-2-hop, hop error, true-node rank | Locked partition evaluated in the original Phase 6 run and again in one post-merge rerun (`s2_research_final_locked_evaluation_20260907`); **185 selected summary fields differ (max absolute difference 0.2385), unreconciled and pending sign-off**; historical Jacobian arms corrected | `analysis/EXPERIMENT_MATRIX.md` → `phase6_run_manifest.json` → `tables/phase7/paired_error_decomposition.csv`; correction `docs/CORRECTIONS.md:22` |
| **X3** | 336 states + base | 60,144 retained-node, 15,120 anchor, 4,032 sensor, 3,024 candidate head comparisons per pair **[V]** | within-state pairing | max head error; max `ΔA`; cosine; singular values; rank | Pre-declared thresholds; **passed** | `hydraulic_comparison_summary.json`; `sensitivity_validation/validation_summary.json`; `NETWORK_REDESIGN_MANIFEST.json` |
| **X4** | clean + 30 noisy | **281,232 observations per arm×estimator** = 336×31×27; **4,218,480 rows** = ×15 **[V/R]** | **Yes** (same truth, same noise, same tie priorities per scenario key) | Top-1 (macro over nine sites), Top-3/5 coverage, Parent distance, burden, support, magnitude error | Pre-registered design; hypotheses H1–H6 declared; **no confidence intervals in the Phase 8 package** | `localisation_validation/PREREGISTRATION.json` → `MANIFEST.json` → `point_metrics.csv`, `set_metrics.csv` |
| **X5** | 3 repetitions, arm order rotated | 40-solve suite = 4×(1 baseline + 9 sites at 10 %) **[V]**; Parent 44.739 s, Exact 0.589 s, Map 0.242 s (median of 3) | within repetition | forward wall time; fidelity closeout deltas | Criteria fixed before the benchmark (`DECISION_CRITERIA.json`) | `phase9_decision/{README.md,runtime_summary.csv,decision_summary.json}` |
| **X6** | 108 cases × (1 + 5σ×3) = 16 conditions | **1,728 per estimator per arm**; 3,456 rows per arm; 1,296 retained-magnitude / 432 exploratory 1 %; **243 per estimator at 0.1 mm retained** (81 cases × 3) **[V/R]** | **Yes**: same noise vectors across E2/E3/E4 and both estimators | Parent-node Top-1 (macro), Top-3, pipe-path distance, magnitude error, SNR covariate | Pre-declared (hash `b4ce5b62…`); Top-5, signature-family accuracy, 500 m **post-hoc**; Map−Exact contrast **post-hoc descriptive** | `STAGE1_PREDECLARATION.md` → `E2_matched_20260912/`, `execution_20260912/comparison/E3,E4/`, `…/metrics/` |
| **X7** | 6 rungs (k=0,209,312,413,512,610) | Forward identity **7,776** comparisons (6×108×12); linear **1,728 per rung, 10,368 total** (incl. 432 exploratory 1 %/rung); nonlinear **9/rung, 54** | linear shares E3 noise bank and keys | identity max‖ΔH‖ ≤ 1e-9 m; linear Top-1/Top-3/distance invariance; per-trial runtime | Pre-declared; E5 closed 2026-09-21; original 143/243 endpoint and capped-Parent claims superseded | `STAGE1_PREDECLARATION.md:141–166` → `e5_rerun_noisebank_20260916/`, `e5_rungs_clean_20260921/`; `docs/CORRECTIONS.md:26–31, 43` |
| **X8** | clean + 3 retained 0.1 mm | **324 per estimator** = 3×9×3×4 **[R]** | **Yes** (identical observation/noise) | exact-location accuracy, magnitude error | Exploratory, no gate | `results/final/nonlinear_vs_linear_packed_network/` |
| **X9** | P∈{9,20,45,90,178}; 50 chains for P=20/45/90 | inference once at P=178: **3,456 rows (1,728/est.), 615,168 candidate records**; derived **152 pools × 3,456 = 525,312 slice rows**; headline **1,296 per est. per pool** | **Yes** (slices of one inference; paired across P) | Top-1 vs chance 1/P; Top-k + burden; distance; H1 contrast | H1 **pre-declared**; chains descriptive; H2 descriptive; post-hoc blindspot analyses separate | `CANDIDATE_DENSITY_PREDECLARATION.md` + Addenda 01–02 → `candidate_density_20260921/{04_inference_pool178,05_rung_slices,06_tables}/` |
| **X10** | GF1: σ=0, 0.1 mm rep 0; main/C1/C2: 6 conditions; C3: 6 conditions | GF1 **162/est.** (324 comparisons, 322 untied-in-both); main **1,944/est.** (3,888 rows; 346,032 nonlinear fits); C3 **6,480** linear trials | Paired noise slot per `j mod 9` (C1); C3 paired P=9/178 | representative hit, coverage@k, distance, excess distance, 250/500 m | Follow-up **pre-declared**; GF1 originally **failed**, re-evaluated under Addendum 02; C3 prospectively specified (Add. 01); C1 **inconclusive**; nonlinear state diversity **not run** | `CANDIDATE_DENSITY_FOLLOWUP_PREDECLARATION.md` + Add. 01/02 → `candidate_density_followup_20260923/` |
| **X11** | 8×8 grid; σ=0 once, others ×3 | **4,752 per est.** = 8×9×3×(1+7×3) **[R]**; 162 reused GF1 anchors + 4,590 new; pilot 54 (18+36); G-head 54/54 | Yes: both estimators see identical observations; σ levels share one scaled draw | Top-1/3/5/10, within 500 m vs SNR; magnitude error | **Prospective descriptive**; all gates passed; delivery verified 2026-09-27 | `CANDIDATE_DENSITY_SNR_PREDECLARATION_V2.md` → `snr_detectability_20260926_v2/{01_g_head,02_g_anchor,03_pilot,04_full,05_analysis,07_verification}/` |
| **X12** | 16 subsets (1 anchor + 3×5) | **3,888** = 16×243; 692,064 candidate records; 0 failed | **Yes** (same trials, row-projected) | Top-1/3/5/10, within 500 m | **Post-hoc descriptive**; subsets fixed before scoring | `sensor_count_20260926/{analysis_plan.json,manifest.json}`; `docs/CORRECTIONS.md:46` |
| **X13** | 2 magnitudes × 10 replicates | rejection v2: 24/24 states usable; solver–placement: n45 21/24 usable (10 locked), n60 22/24 (10 locked); locked trials **34,480/solver (n45), 42,960/solver (n60)** **[V]** | Yes (shared noise field across layouts/solvers) | within-2-hop, median/p90 hop, inspection burden | Pilots; thresholds **not ratified**; rejection v2 exploratory | `…/PREREGISTRATION.md`, `THRESHOLD_RATIFICATION.md`, per-dataset `config.json` |
| **X14** | locked: 12 states × 44 × 3 × 30 | planned **47,520**/method → **42,840** usable (−3,960 state, −720 scenarios); design 23,430; validation 23,580; **449,250 rows per arm** **[V/R]** | Yes (paired contrasts) | exact accuracy, within-k hops, Top-k coverage, burden | Evaluation-only; v1 LASSO/NNLS numerically deficient → repaired arm; Phase-6 delta pending | `SCORING_CONFOUND_PREREGISTRATION.md`, `BVLS_AUDIT.md`, `SOLVER_REPAIR.md` |
| **X15** | per frozen protocol | Gate 1 79,450 cases passed; derived test 15,360 solves; legacy replay 15,081/23,040 invalid | seed-clustered | matched-distance and Top-5 effects | Verdict **No Defensible Graph-Prior Benefit** | `…NUMERICALLY_VERIFIED_TOPOLOGY_PRIOR_REPLICATION_PROTOCOL.md` → `results/workstreams/numerically_verified_topology_prior_replication_v1/` |
| **X16** | — | `shortlist_179`: 1,215 method-observations; `epanet_179`: one comparison at the baseline state | — | — | **Post-freeze, untracked** | A.4 |
| **X17** | — | 26 inputs, 75 outputs hashed | — | — | **Post-hoc descriptive**, local-only tables | `results/report_support_20260928/` |

### B.3 Notes that prevent the commonest conflations

1. **n45 ≠ Map.** The historical n45 (44 candidates, 12×44 matrices, own sensors) and the controlled 45-node Map are separate datasets; E4 and Phase 8 “Map” results say nothing about n45 and vice versa (`docs/PROJECT_GUIDE.md:187–194`). “P=45” in density is a pool size on the 179-node Exact network.
2. **Dictionary size ≠ truth population.** At P=178 (X9, X11, X12) the truth population is still the nine inherited sites — four are sensor nodes — and the three demand states. X10 C1 adds 12 retained-site truths but its comparator (original nine, Exact truth) and new arm (Parent truth) differ in truth network, linked only by the GF1 anchor. **[V: `followup.py:644–664`]**
3. **Ten records ≠ ten sites.** Phase 8 raw tensors are ×10 records; physical scoring is ×9 sites. PN0466 is the duplicate (C6=C9, bit-identical columns in all arms **[V]**).
4. **Where the historical 44-site pool matters.** X13/X14/X2 are 44-candidate studies; their Top-10 is non-trivial. For the nine-site pool Top-10 saturates (all candidates), so Top-10 is only reported where k<P (`derive.py` rule “reported only where k < P”, `06_tables/manifest.json` `reporting_rules`).
5. **Phase 8 and the E-series share inputs, not outputs.** Phase 8 (336 states) feeds the E-series only through its noise bank (`noise_realizations.npy`, sha256 `819943fd…ddcf6`) and Parent clean truth; E-series linear scores are recomputed on its own grid (`STAGE1_PREDECLARATION.md:105–107`).
6. **Selected states.** 195, 34, 114 = minimum, median (rank 169 of 336) and maximum total demand (0.2575, 0.6868, 1.4505 L/s) **[R]**. Phase 8 gates add 46 and 126 (ranks 85 and 253, ≈p25/p75).

## C. Controlled comparison logic and experimental factors

### C.1 What each comparison actually answers

| Contrast | Truth → inversion | Held fixed by construction | Varies | Confounded or fixed by design | What it does **not** isolate |
| --- | --- | --- | --- | --- | --- |
| **E2: NL − NS** (X6) | Exact → Exact | network, P=9, sensors, 108 cases, noise vectors, tie seeds | estimator: linear secant `A` (ε=1e-5, forward difference) vs bounded local fit to the full nonlinear hydraulics | the nonlinear estimator also profiles/bounds magnitude (q ≤ 0.30D) and breaks ties by a different seeded rule (block draw vs priority order) | “finite-leak linearisation” alone: the contrast bundles forward-model fidelity, magnitude treatment and tie policy. The pre-declared margin is ±0.05 (`STAGE1_PREDECLARATION.md:200–204`); at 0.1 mm retained, −0.0041 [−0.0247, +0.0123], n=81 cases **[V]** |
| **E3 vs E2** | Parent → Exact vs Exact → Exact | inversion network, estimators, all noise | the *truth generator* (Parent vs Exact) | none; this is a pre-declared equivalence **gate** (clean ‖ΔH‖ ≤ 1e-9 m; predictions equal except mutual tie-block membership) | reduction error; it proves truth-generator equivalence at 108 cases × 12 sensors, not for removed-node leaks (see C2/H4 limit) |
| **E4 vs E3** | Parent → Map vs Parent → Exact | truth, noise, estimators, P=9 | the *inversion representation* | Map changes sensor/candidate matrices, resistances and hydraulic response together | which sub-component (head distortion, `A` distortion, rank loss) drives the loss; 4 E4 trials had the *true* candidate’s fit unacceptable |
| **Phase 8 arms** (X4) | Parent nonlinear → {Parent, Exact, Map} 12×10 matrices | truth, noise tensor, tie priorities per scenario key | inverse matrix (3) and estimator (5) | linear matrices only: the Map arm here is the Map *sensitivity matrix*, not Map hydraulics | estimator × representation interaction beyond five estimators; any nonlinear/exhaustive estimator effect (none run in Phase 8) |
| **E5 ladder** (X7) | rung network → rung network (linear); same (nonlinear) | grid, noise bank, P=9, sensors | reduction depth k | truth is regenerated *on each rung* (matched), so “identical predictions 1,728/1,728” relies on the forward-map identity gate rather than a Parent-truth comparison | a Parent-truth / reduced-inversion contrast (that is E3); Map is not re-run on the ladder |
| **Density H1** (X9) | Exact → Exact | truth, noise, trials, estimators; pools nested within one inference | pool size P | the added candidates are *nearby* pipe neighbours (post-hoc A7); linear tie priorities are pool-width dependent (known, unchanged: `CANDIDATE_DENSITY_PREDECLARATION.md:130–139`); the truth is always inside the pool | accuracy over a random network leak (truth population fixed at nine) |
| **C1** (X10) | Parent (R stratum) vs **Exact** (original nine comparator) → Exact | P=178, 12 sensors, states, magnitudes, 6 conditions | truth-site population | truth network differs between arms, bridged only by the GF1 anchor; arms use 12 vs 9 locations; stratum R includes one sensor node (PN0082) **[R]** | “new sites are harder” cleanly; interval is wide (locations are the unit) |
| **C2/H4** | Parent (D, S strata) → Exact | as above | truth at a removed node | exactness demonstrated on **one** drawn dead-end node with a single boundary member (PN0646; 18 rows = 9 σ=0 cases × 2 estimators); the other 11 drawn D nodes and all S nodes have boundary size 2 **[R]** | a general statement about all removed nodes |
| **C3** (X10) | Exact → Exact | nine truths, magnitudes, P∈{9,178} | demand state (40 random of the 333 not studied) | states are one rescaled spatial pattern; linear estimator only | nonlinear state diversity (not run); spatial demand heterogeneity |
| **SNR V2** (X11) | Parent → Exact | sites, states, P=178, estimators | σ × fraction | one scaled retained draw shared across σ and across the five smaller fractions; SNR = ‖y_clean‖₂/(σ√12) mixes state, site, fraction and σ | an independent-noise curve; the “magnitude collapse” ordering is a site-composition artefact (`docs/RESEARCH_LOG.md:2558–2559`) |
| **Sensor count** (X12) | Parent → Exact | trials, noise rows, tensor | which rows are kept | count and placement change together; 5 sampled subsets per count; NS only | a sensor-count law; the 12→9 step changes both |
| **Eight cells** (X2) | n45 → n45 | 3,300 cases, noise bitwise-paired | generation model, inversion model, noise (full 2×2×2) | one network, one 12-sensor layout, validated Jacobian, no parameter mismatch (asserted) | transfer to controlled Parent/Exact/Map |

### C.2 Factor ledger — which experiments vary which factor

| Factor | Where it is deliberately varied | Where it is fixed | Honest limit |
| --- | --- | --- | --- |
| **1 Representation mismatch** | E4−E3, Phase 8 Map arm, E5 ladder (exact side) | n45 studies, density, SNR (Exact only) | Map is one heuristic reduction; mismatch and information loss are inseparable |
| **2 Finite-leak linearisation (+ secant)** | eight-cell LL0→NL0 (n45 only); E2 NL−NS; P=178 linear−nonlinear −0.061 [−0.117, −0.019] (post-hoc) | Phase 8 (linear only) | secant ε=1e-5; ~40 % of `E_lin` at the smallest n45 magnitude is FD truncation (`CORRECTNESS_VALIDATION.md:150–153`) |
| **3 Estimator / optimisation error** | Phase 8 five estimators; n45 gates LL0/NN0; solver repairs | E-series/density (two estimators) | correct optimisation ≠ correct localisation (NNLS optimal face; Phase 2B) |
| **4 Candidate-space ambiguity** | density P; structural/noise-equivalent classes (n45); separability sets (H2, descriptive); C1 | E-series/Phase 8 (P=9) | P=9 closed world; added candidates are neighbours |
| **5 Measurement noise** | eight-cell LL0→LLN; E-series σ grid; SNR V2 | Phase 8 (0.1 mm only) | no field-device noise specification (0.1 mm is an assumed logger resolution) |
| **6 Demand-state variation** | 336 states (Phase 8); 3 selected; 40 random (C3) | — | scale of one pattern, 5.63× range **[R]** |
| **7 True model/parameter mismatch** | X13 pilots (roughness 10 %, diameter 5 %, demand 15 % SD; lognormal) on n45/n60 | **all controlled Parent/Exact/Map studies** (single parameter set; source-head shift cancels) | the Parent is not field-calibrated; no mismatch result applies to the final controlled studies |
| **8 Sensor layout/count** | X12 (post-hoc); X13 placement pilots | everything else (12 inherited sensors: betweenness + spatial spread, `generate_realistic_map_network.py` `choose_sensor_nodes`; no localisation criterion) | the reference layout is not optimised |

### C.3 Not a factorial decomposition

The programme is a sequence of single-factor contrasts on different dictionaries and truth networks, not a factorial design. The only complete factorial is the eight-cell n45 study (X2). The Stage-1 text says the contrasts are “sequential, not additive, so no claim is made that they sum” (`STAGE1_PREDECLARATION.md:31`). §3.7 should say the same and must not present “noise + linearisation + candidate density + sensor count” as an additive error budget. **[V]**

## D. Trial counts, denominators and exclusions

### D.1 Phase 8 — stored tensor versus published totals **[V/R]**

| Quantity | Stored / manifest value | Check |
| --- | --- | --- |
| `raw_estimator_scores.npy` | shape (3,5,336,31,27,10) float32 | `np.load(mmap_mode='r')` header; 3·5·336·31·27 = 4,218,480 rows |
| `raw_record_order.npy` | (3,5,336,31,27,10) uint8 | header |
| `unique_location_order.npy` | (3,5,336,31,27,9) uint8 | header |
| `noise_realizations.npy` | (336,30,27,12) float32; sha256 `819943fd…ddcf6` | header; the independent noise tensor consumed by every arm |
| `full_run_summary.json` | `primary_unique_observations` 281,232; `raw_estimator_rows` 4,218,480; `nonlinear_leak_scenarios` 9,072 | 336×31×27 = 281,232 per arm×estimator; ×15 = 4,218,480; 336×27 = 9,072 |
| Observation cases | 31 = 1 clean + 30 noisy | 9,072 clean + 272,160 noisy = 281,232 |
| `candidate_level_metrics.csv` | 810 rows, `n_trials` = 336 (clean) or 10,080 (noisy) per site×magnitude cell | 3 arms×5 est.×2 noise×3 mag×9 sites = 810 **[R]** |
| `point_metrics.csv` | 90 rows (3×5×2×3) | |
| `solver_diagnostics.csv` | 5,040 rows; 843,696 rows scored per estimator (=3 arms×281,232); fallbacks 0, unconverged 0; LASSO max KKT 2.3×10⁻¹³ | **[R]** |

The published totals and the stored tensor agree. Two caveats: (a) rankings were computed *before* float32 storage (`build_localisation_validation.py:908–922`), so re-ranking the stored float32 scores need not reproduce the stored orders; frozen outcomes use the stored orders. (b) This audit checked headers/shapes and metric tables, not every element of the order arrays. The Phase-8 package contains no intervals; spread across states is available in `state_level_metrics.csv` (10,080 rows) and H6’s count of 1,427 of 1,680 state×estimator cells with Map below Parent **[V]**.

### D.2 E1–E4 **[V/R]** (`case_results.csv`)

| Arm | Rows | Per estimator | Retained / exploratory rows | 0.1 mm retained (per est.) | Noiseless retained (per est.) | Tolerance profile | Nonlinear rows with ≥1 unacceptable candidate fit | True-candidate unacceptable |
| --- | ---: | ---: | --- | ---: | --- | --- | ---: | ---: |
| E2 (Exact→Exact) | 3,456 | 1,728 | 2,592 / 864 | 243 (153 L, 152 NL exact; 197/199 Top-3) | 81/81 both | 216 verification (σ=0), 3,240 operational | 4 | 0 |
| E3 (Parent→Exact) | 3,456 | 1,728 | 2,592 / 864 | 243 (153, 152; 197/199) | 81/81 both | same | 5 | 0 |
| E4 (Parent→Map) | 3,456 | 1,728 | 2,592 / 864 | 243 (106, 105 exact; 181/177 Top-3) | 54/81 both | same | 22 | 4 |

Design: 108 cases = 3 states × 9 sites × 4 magnitudes; 16 conditions = 1 clean + 5σ × 3 replicates; 1,728 = 108×16. Retained-magnitude trials are 1,296 per estimator; the 1 % magnitude (432 per estimator) is exploratory in every summary. The aborted `E2_extended_20260912` package contributed 260 rows that are excluded (`execution_20260912/excluded_extension_rows.csv`, status `excluded_environment_mismatch`); the original 1,296-row pilot prefix is preserved. E1 is a 12-trial-per-estimator toy gate (4 nodes × 3 magnitudes; `gates.py:42–52`).

### D.3 E5

- Forward-map identity: 6 rungs × 108 cases × 12 sensors = **7,776** comparisons; worst 4.163×10⁻¹⁷ m versus the 10⁻⁹ m gate (verification tolerance 10⁻⁸/10⁻¹⁴) (`docs/VALIDATION_CONTRACTS.md:117–129`; `report_support/…/t2_numerical_gates.csv` row “E5 rungs”).
- Linear sweep: **1,728 trials per rung** (108 cases × 16 conditions, **including** the 432 exploratory 1 % trials), 10,368 total; every rung reports Top-1 macro 0.473958, Top-3 0.664352, pipe-path distance median/p90 146.72 / 2,362.85 m **[V: `1F_linear_summary.json`]**. These are pooled over σ∈{0,…,1.0} mm and four magnitudes. They are **not** the 0.1 mm retained E3 value (153/243 = 0.630).
- Nonlinear: **9 trials/rung** (nine sites × state 114 × 10 % × noiseless), 54/54 complete, 54/54 recover the true site by `estimate.order[0]` (`build_e5_1f_nonlinear.py:53–54, 212–220`) — a stored-order first-rank, **not** a seeded tie draw.
- Rung node counts 770/561/466/370/275/179 resolve from the 610-operation log; `k` rule: smallest k with node count ≤ target that is not a parallel-pair prefix (`STAGE1_PREDECLARATION.md:155`).

### D.4 Candidate density **[V/R]**

- Inference runs once at P=178: 3,456 estimator-trial rows (1,728 per estimator: 1,296 headline + 432 exploratory), 615,168 candidate records (= 3,456×178). `winning_fit_gate_failed` = 0; `disposition_counts` ok = 3,456 (`04_inference_pool178/manifest.json`, `RUN_COMPLETE.json`).
- Derived rungs: 2 fixed pools (P=9, P=178) + 3 sizes × 50 chains = **152 pools**; 3,456 × 152 = **525,312** slice rows (`05_rung_slices/slice_summary.json`; `derive.py:100–116`).
- Primary-claim denominator: headline magnitudes only, `chain == none`, pools {9, 178}: 1,296 trials per estimator per pool (9 truths × 3 states × 3 magnitudes × 16 conditions); macro-average over the nine sites (`derive.py:839–883`).
- Chain tables (P=20/45/90) report mean and 5th–95th percentile *across 50 chains* (`derive.py:462–473, 508–528`); a chain is a randomly drawn set of non-truth candidates added to the nine truths (seed 20260921; increments 11/36/81, `chains.py:15–45`). The percentiles describe variability of pool composition at fixed trials; they are not confidence intervals.
- Tie diagnostics (retained): linear all-tied trials 102/1,728 at P=9 versus 64/1,728 at P=178; nonlinear 108 versus 75 (`06_tables/diagnostic_ties_and_gate_failures.csv`). **[V]**
- Expanded analytic pools (“random177”) condition on the true site and sample P−1 of the other 177 candidates uniformly (`RandomPool(177, 1)`, `snr_derive.py:164`; `wrapup_density.py:158–176`); they are **not** the nine-always-included chains.

### D.5 Follow-up **[V/R]**

GF1: 162 trials per estimator (324 comparisons; 322 untied in both). Main inference: 36 truths × 3 states × 3 magnitudes × 6 conditions = **1,944 per estimator, 3,888 rows**, 346,032 nonlinear candidate fits, all `disposition = ok`; 18 nonlinear trials carry ≥1 unacceptable fit (51 fits). C3: 40 × 9 × 3 × 6 = **6,480** linear trials. Strata sizes drawn: R 12 of 169, D 12 of 230, S 12 of 361 with `default_rng(20260923)`; boundary-set sizes (counts are estimator rows over both estimators): R |B|=1 (1,296 rows); D |B|=2 (1,188 rows, 11 nodes) or |B|=1 (108 rows, one node, PN0646); S |B|=2 (1,296 rows) **[R]**.

### D.6 SNR V2 **[V/R]**

4,752 trials per estimator (9,504 estimator rows; 1,691,712 candidate records): 162 reused GF1 anchors per estimator (324 rows, 57,672 records) + 4,590 new; 216 unique noiseless truth signatures. Pilot gate: 54 paired trials (18 GF1 reused + 36 new; 6 workers). G-head: 54/54 comparisons, max ratio to allowed difference 2.97×10⁻⁷. Delivery verification (2026-09-27): all five gate packages passed; 453 hydraulically unacceptable search fits, 2 candidate verification failures and 3 bounded fallbacks retained; every selected winner passed (max winner continuity 9.926×10⁻¹⁰ vs 10⁻⁹); 35,244 reused anchor/pilot nonlinear records lack auxiliary optimiser fields; the run was interrupted and resumed (`delivery_verification.json`). A failed verification attempt (`07_verification/completed/inference_verification.json`) is retained and superseded by `validated/inference_verification.json`.

### D.7 Sensor count **[V/R]**

Subsets: 1 reference (12) + 5 each at 9, 6, 3, enumerated from all `C(12,k)` combinations with `default_rng(20260926)` (`sensor_count.py:60–64`). Trials: 243 per subset (9 sites × 3 states × 3 magnitudes × 3 replicates at 0.1 mm); 12-sensor 243; others 1,215; total 3,888, 0 failed, 692,064 candidate records, 0 hydraulic solves. The 12-sensor anchor reproduces GF1 rep 0: 81 comparisons, 0 prediction/rank mismatches. Linear estimator only.

### D.8 Historical locked test **[V/R]**

Planned 12 locked states × 44 × 3 × 30 = **47,520** slots per method. One state unusable (`locked_test_01`, “did not converge for sensitivity column 3”): −3,960; 24 failed scenarios: −720; **usable 42,840 per method** (11 states, 1,428 scenarios). Design 23,430 and validation 23,580 per method; 449,250 rows per arm (5 methods) (`failures.csv`, `states.csv`, `SOLVER_REPAIR.md:107–114`). The eight-cell study (X2) *reinstates* `locked_test_01` at validated root tolerance 1e-14 and reports three state populations (all 25; 23 “frozen-compatible”; 24 “hydraulically sound”) (`analyse_point_estimation_matrix.py:102–109`).

### D.9 Eight-cell (X2) **[V/R]**

1,227,600 rows = 5 linear methods × (2 clean cells × 3,300 + 2 noisy cells × 99,000) + 1 nonlinear method × (2 × 3,300 + 2 × 99,000) = 5 × 204,600 + 204,600 **[R]**; per cell 3,300 clean or 99,000 noisy cases. `n_paired_cases` in `tables/phase7/paired_error_decomposition.csv`: 3,300 (clean) or 99,000 (noisy; clean reference broadcast over the 30 replicates).

### D.10 Headline metric → exact denominator

| Headline statement | Denominator | Do not merge with |
| --- | --- | --- |
| Phase 8 Top-1 (e.g. NS 0.5979 at Parent/Exact; Map 0.4358) | macro mean over 27 site×magnitude cells; each noisy cell 10,080 observations (336 states × 30 replicates); total 272,160 noisy per arm×estimator | clean (336/cell); the 10-record raw metric |
| E2/E3 “153/243, 152/243” | 243 = 81 cases × 3 replicates, σ=0.1 mm, retained magnitudes | 1,296 retained-all-σ; 1,728 all conditions |
| Map−Exact −19.34 pp [−27.57, −11.52] | 81 paired case means (each averaging 3 replicates); 243 trials per arm/estimator | any σ≠0.1 mm; exploratory 1 % (27 cases) |
| E5 “0.474 invariant” | 1,728 per rung pooled over σ and four magnitudes | E3’s 0.630 at 0.1 mm retained |
| Density H1 (0.542→0.288 L; 0.539→0.349 NL) | 1,296 per estimator per pool (headline) | 1,728 (adds 1 %); P=178-only 432 exploratory |
| P=178 distance/within-500 m claims | 1,296 per estimator | tie-envelope and CI envelopes (separate fields) |
| Sensor-count Top-1 | 243 (12) vs 1,215 (9/6/3), conditional on 5 subsets | 3,888 pooled |
| SNR cell/bin values | per displayed cell/bin; support counts saved; empty bins missing, never zero | pooled sums across bins |
| Historical coverage (original curve 32.3 % at k=1; repaired common-seed table 32.45 %) | usable locked trials, 42,840 per method; the ≈0.15-pp difference is a tie-order difference (original `tiebreak_seed` 20260815 versus repair common seed 20260917, per S35 F5/G; not re-derived here) | planned 47,520; or mixing the two tie orders |
| 90.7× | one sequential pass: matrix build + 108 clean truths + 1,728 scored trials per rung | the 9-trial nonlinear sweep |
| 139.9× | 9 trials/rung, estimator-internal wall time | 123.6× wall incl. rebuild **[R]** |
| C1 (−0.202 L, −0.191 NL) | unit = truth location (12 R vs 9 original), each averaged over 54 trials | trial-level pooled rates |

### D.11 Failures, exclusions and re-evaluations that must stay visible

| Item | Disposition |
| --- | --- |
| E2_extended: 260 rows | excluded (environment mismatch); package retained |
| E5 original package (143/243 endpoint; 658.2 s; capped Parent) | superseded for comparability/timing; retained |
| GF1 | original failed (1 of 322; rank 33 vs 35 inside a 153-member tie block); Addendum 02 interval criterion passes 322/322; both reported |
| SNR key collision | 27 pilot rows rekeyed; six seeded tie winners changed after replay from stored fits; earlier-package scope **unanalysed** |
| Density G0 | attempt 1 failed (`g0_fail_environment_drift`); retained; Addendum 02 replaces it with G0a (534 bitwise comparisons) / G0b (27 comparisons, max relative 1.399×10⁻¹³ ≤ 10⁻¹⁰) |
| Historical locked_test_01 | excluded in frozen point-vs-set; reinstated in X2 |
| n45 unacceptable fits | 368,748 of 167.9 M evaluations fail the relative criterion; 6,952 inversions still unacceptable after refits (`phase6_run_manifest.json`) |
| E-series unacceptable candidate fits | 4/5/22 rows (E2/E3/E4), 4 true-candidate failures in E4; winners passed |
| Density P=178 | 115 unacceptable candidate fits of 307,584; 704/1,296 headline rows flagged `below_numerical_resolution` (diagnostic, not a gate) |
| SNR | 453 unacceptable fits; 2 verification failures; 3 fallbacks; 0 winner failures |
| Phase 3 | n100/n150 sensitivity generations all failed; kept in denominator |
| Deleted/rejected rows | none found in the controlled studies; no row was removed to improve a metric |

## E. Exact metric definitions and source mapping (localisation performance and error metrics)

Notation. Sensors `S` (m=12), ordered candidate sites `𝒞` (P sites), true site `j*`, true magnitude `q* = f·D` (f the leak fraction, D the state’s total consumer demand, m³/s), selected site `ĵ`, estimated magnitude `q̂`, ranking `π` over `𝒞`, `d_len`, `d_hop` the Parent-graph distances, `1[·]` the indicator. The observation is the leaked-minus-baseline *source-referenced head-drop residual* `y ∈ ℝ^m` in metres (`h = H_src − H`; a leak raises `h` and lowers `H`; `docs/CORRECTIONS.md:44`), so the metric inputs are `y = f_C(q* e_{j*}) + η`, `η ~ N(0, σ² I_m)`. **[V]**

### E.0 Core definitions

\[
\text{SNR}=\frac{\lVert y_{\rm clean}\rVert_2}{\sigma\sqrt{m}},\qquad
A_1=\mathbf 1[\hat j=j^*],\qquad
C_k=\mathbf 1[r^*\le k],\ \ r^*=\text{position of }j^*\text{ in the \emph{stored} order }\pi_s ,
\]
\[
M(v)=\frac1{|J|}\sum_{j\in J}\ \frac1{n_j}\sum_{t:\,j^*(t)=j}v_t\ \ (J=\text{truth sites}),\qquad
B(S)=\sum_{e=\{u,w\}\in E}\ell_e\,\mathbf 1[u\in S\ \lor\ w\in S],
\]
\[
\varepsilon_q=\frac{|\hat q-q^*|}{q^*},\qquad
\text{within-}X:\ \mathbf 1[d_{\rm len}(\hat j,j^*)\le X],\qquad
[\mathrm{lo},\mathrm{hi}]=\Big[1+\#\{b<\beta\},\ \mathrm{lo}+|\text{block }\beta|-\#\{\text{requested sites in block }\beta\}\Big].
\]

### E.1 Metric table

| # | Metric | Definition (what is actually computed) | Implementation | Units | Workload scope |
| --- | --- | --- | --- | --- | --- |
| 1 | **Exact physical-node Top-1 (selected point)** | `A₁ = 1[ĵ = j*]` on the Parent identity of the *selected* site. Linear: `ĵ = π(1)` of the seeded tolerance-block order. Nonlinear: `ĵ` = uniform draw from tie block 0 using `stable_rng(keys)`. A failed winner gate scores 0 in density/SNR. | Phase 8 `build_localisation_validation.py:924–927`; E-series `estimators.py:141` (`correct = winner == true_location`); n45 `experiment_matrix.py:1017`; density `derive.py:425` (`False if failed`); SNR/wrap-up `wrapup_density.py:216–218` (`value[0,0] = winner == truth` only if the gate passed) | 0/1 | X2, X4, X6–X12 |
| 2 | **Macro Top-1** | `M(A₁)` over the nine truth sites (equal weight), after per-site means. Equals the pooled mean when per-site trial counts are equal (`location_denominators.csv` balanced) | Phase 8 `:1085–1112`; density `derive.py:476–494`; Stage-1 §4 `STAGE1_PREDECLARATION.md:171` | proportion | X4, X6, X7, X9 |
| 3 | **Rank-based Top-k coverage** | `C_k = 1[r* ≤ k]`, k∈{1,3,5,10} (k=1..10 for curves). Linear: stored order = seeded tolerance order, so `C₁ = A₁` exactly. Nonlinear: stored order = `lexsort(relative_residual, block)`, i.e. *raw float order inside a block*, so `C₁` can differ from `A₁` (E.3). Reported only where k<P. | Phase 8 `:934–935` (`np.any(location_order[:, :k] == truth)`); E-series `estimators.py:153,168`, `summarize_execution.py:60–61`; density `derive.py:435–438` | proportion | all |
| 4 | **Tie-interval coverage** | pessimistic `1[hi ≤ k]` and optimistic `1[lo ≤ k]` using the truth’s block; within-500 m pessimistic = *all* winning-block sites within 500 m, optimistic = *any*; the observed value uses the actual seeded winner | `wrapup_density.py:140–146` (`interval_for`), `:210–226` (`deterministic_values`), `:123–137` (`blocks_for`, tolerance `1e-12+1e-9·max(\|s\|,1)` for linear, `rank_with_tie_blocks(…,1e-9)` for nonlinear) | proportion pair | X9–X12 post-hoc claims |
| 5 | **Predicted candidate set vs coefficient support** | Phase 8: support `{u : s_u > 1e-12}` of the *aggregated* coefficient vector; `support_recall = 1[s_{j*}>1e-12]`, `support_size = #support`, `support_precision = recall / max(size,1)`; defined only for coefficient methods (Ridge, LASSO, NNLS); distinct from fixed-k shortlists | `build_localisation_validation.py:943–957`; `localisation_validation.py:27` (`SUPPORT_TOL`) | proportion / count | X4 |
| 6 | **Expected credit under tied records** | PN0466 has two records: raw Top-1 credit `1/class_size` if the selected record lies in the correct site’s class; raw Top-k credit = mean over class records of membership. Historical: `uniform_guess_within_set = mean(1/confusable_set_size)`; `expected_uniform_share = 1/n_tied` in the n45 gates | `localisation_validation.py:102–123`; `analyse_point_vs_set_estimation.py:520`; `run_estimator_correctness_gates.py:546` | credit ∈[0,1] | X4 (secondary), X14, X2 |
| 7 | **Ambiguity-family / structural / noise-equivalent coverage** | n45: `degeneracy_aware_correct = 1[fold(ĵ)=fold(j*)]` with `fold` the structural-class map; conditioned accuracies restrict to singleton / structural / noise-equivalent / separable truths. E-series: post-hoc `cluster_correct = label(j*)==label(ĵ)` from greedy-clique families at cosine 0.98 on saved Parent signatures. Density H2: separability set `{k: q·d_{jk} < d_crit}` with α=0.05 and `d_crit` = 3.2897 (= 2·Φ⁻¹(0.95) **[R]**) | `experiment_matrix.py:1019–1024,1187–1208`; `summarize_execution.py:53–55`; `point_set_estimation.py:226–253,283–298` | proportion; set size | X2, X6 (post-hoc), X9 (H2 descriptive) |
| 8 | **Magnitude error** | E-series/density/SNR: `ε_q = \|q̂ − q*\|/q*` (q*>0 always; the smallest leak is 0.1 % of D, so no zero denominator occurs). Phase 8 (coefficient methods only): `\|s_{j*} − q*\| / max(q*, tiny)` with `s` the site-aggregated coefficient. Linear-NS adapters evaluate `q̂ = [aᵀy/‖a‖²]₊` separately; Phase 8 NS/Oracle return no magnitude. “Collapse” = `q̂ < 1e-9 m³/s`. Medians are reported because means are tail-dominated (E5: mean 6.66, median 0.70) | `estimators.py:142,151`; `derive.py:430`; `snr_inference.py:187`; `build_localisation_validation.py:947–948`; RESEARCH_LOG `:2545–2550` | dimensionless | all |
| 9 | **Parent hop distance** | `d_hop(ĵ, j*)`: unweighted shortest path on the canonical Parent graph (parallel edges merged to minimum length) | `localisation_validation.py:203–230`; `derive.py:151–154`; stored `hop` matrices in `representation_study` | hops | all |
| 10 | **Parent pipe-length distance** | `d_len(ĵ, j*)` Dijkstra on edge weights `ℓ_e`; median and p90 over trials (macro: per site, then across sites in Phase 8 `across_locations`) | `localisation_validation.py:219–230`; `derive.py:144–149`; Phase 8 `:928–929,1108–1109` | metres | all (common physical graph for every arm) |
| 11 | **Within-X m success** | `1[d_len ≤ X]`, X∈{100,250,500}; a failed winner counts as beyond any finite threshold | `wrapup_density.py:224–225`; `followup.py:731–732`; E3/E4 500 m extraction `RESEARCH_LOG.md:2669–2673` | 0/1 | X6 (post-hoc), X9–X12 |
| 12 | **Shortlist cardinality** | fixed-size `k` (`fixed_size_sets`); adaptive: relative-threshold `s ≥ τ·max s`, cumulative mass; reported size is k or the realised set size | `point_set_estimation.py:831–870` | sites | X4 (1,3,5), X9 (1,3,5,10), X14 |
| 13 | **Network inspection burden** | `B(S)` over the top-k set `S`, sum of lengths of all pipes with ≥1 endpoint in `S`; burden fraction `B/39,569.62 m`. A proxy: it charges every isolated candidate and is not a crew route | `localisation_validation.py:233–242`; `build_localisation_validation.py:664–684`; `derive.py:156–166`; hist. `point_set_estimation.py:898–950` | m (or fraction) | X4 (k=3,5), X9 (k≤10), X14 |
| 14 | **Hydraulic head and sensitivity differences** | `max_{i∈anchors,s}\|h^{Parent}_i − h^{arm}_i\|` over 336 states; `max\|ΔA\|`, relative Frobenius error, minimum column cosine, singular-value differences; gates in I | `hydraulic_comparison_summary.json`; `sensitivity_validation/validation_summary.json`; `sensitivity_validation.py:338–389` **[C]** | m; m/(m³/s) | X3, X5 |
| 15 | **Spectral / identifiability outcomes** | singular spectrum, numerical rank, entropy effective rank `exp(−Σp log p)`, condition number `s_max/s_min` (∞ if `s_min≤1e-12`); computed for the 10-column and deduplicated 9-column matrices | `sensitivity_validation.py:338–389` **[C]**; `diagnostics.py:12–28` **[C]** | — | X3 (dedup condition 7,100.39 for Parent and Exact; 1.73×10¹⁵ for Map **[V]**) |
| 16 | **Per-trial SNR** | see E.0; `None` at σ=0 in raw rows, +∞ in SNR analysis; binned at `[0,.01,.02,.05,.1,.2,.5,1,2,5,10,20,50,100,200,500,1000,∞]` | `estimators.py:159`; `snr_inference.py:189`; `snr_derive.py:146–150`; `…PREDECLARATION_V2.md:218–221, 241–249` | amplitude ratio (not dB) | X6, X9–X12 |
| 17 | **MRR, median/p90 true rank, mean tie multiplicity** | `mean(1/r*)`, quantiles of `r*`; catastrophic rate `hop > d_cat` | `point_set_estimation.py:982–1027` | — | X14 |
| 18 | **Below-numerical-resolution flag** | `‖y_clean‖∞ / (measured operational-tolerance precision) < 1000`; diagnostic, not a gate | `representation_study/gates.py:36–39`; `STAGE1_PREDECLARATION.md:163–166` | ratio | X6, X9 (704/1,296 headline rows flagged, T2) |

### E.2 Distance scope — one graph for every representation

Every distance in the controlled studies is measured on the **canonical Parent** graph between Parent-node identities, regardless of the inversion arm (`localisation_validation.py:203–230` “used by every inverse arm”). The Exact and Map crosswalks are 1:1 for the nine candidate sites. Hop distances on the Parent are *not* comparable to hop distances on n45 (a different network) or on the reduced graphs. Within-X m metrics and burden are therefore properties of the 770-node pipe geometry (39,569.62 m of main).

### E.3 Selected seeded point versus stored objective-order rank

- **Linear estimators (Phase 8, E-series NS, density NS, sensor-count):** the stored order is the seeded tolerance-block order (`tolerance_rank_order`, block tolerance `1e-12 + 1e-9·max(max|s|,1)` anchored at the block’s first sorted score, ties ordered by a scenario-hashed uniform priority: `localisation_validation.py:126–182`). Hence rank-1 coverage ≡ point accuracy.
- **Nonlinear estimator (E-series, density, SNR, follow-up):** the point is `tie_set[rng.integers(|tie_set|)]` (`selection.py:76–77`) while `true_location_rank` is the position of `j*` in `order = lexsort(values, blocks)` (`nonlinear_estimation.py:594`; “within a block the order … carries no meaning”). Hence `C₁` is *not* guaranteed to equal `A₁`.
- **Retained magnitude of the effect [R]** (density slices, headline magnitudes, `chain == none`): linear — point and k=1 coverage are identical at P=9 (0.5424) and P=178 (0.2878), 0 disagreeing trials; nonlinear P=9 — point 0.5394 vs k=1 0.5448 (4 trials point-correct but not rank-1; 11 rank-1 but not point-correct); nonlinear P=178 — point 0.3488 vs k=1 0.3557 (0 and 9 trials). Exactly equal curve endpoints are therefore **not** established for the nonlinear estimator; the effect is ≤0.7 pp in this grid but can be larger in collapsed-fit tie blocks (GF1: 153-member block).
- **Consequence for §3.7.** Define “Top-1” as *selected-point accuracy* and “Top-k coverage” as *stored-rank inclusion* (k≥1), state that the k=1 value of the latter is not the former for the nonlinear estimator, and give tie intervals for tie-sensitive claims. Do not place a rank-coverage interval on a seeded-point claim unless the two outcome vectors are shown identical (the local poster builder explicitly refuses this transfer for the nonlinear P9 curve: `scripts/visual_reports/final_report_poster.py:1587–1596, 1681–1733` **[C]**).
- **Historical n45.** `raw_exact_accuracy` scores the seeded selected point; the rank-inclusive `top_1_recall` checks `true_node_rank ≤ 1` in the stored objective order. On NN0 matched/no-noise the latter is nine points higher; cite the conservative raw value (`docs/CORRECTIONS.md:23`; `experiment_matrix.py:1017,1025`).

### E.4 Original/repaired historical five-method figures versus Phase 8

| Item | Historical n45 (X14) | Phase 8 (X4) |
| --- | --- | --- |
| Candidates | 44 non-source sites | 9 sites (10 records) |
| Truth | nonlinear n45 states incl. half-mismatched locked states | Parent nonlinear, matched parameters |
| Ranking | original: random permutation + stable descending sort of exact scores (`point_set_estimation.py:782–803`); repaired comparison: common seed 20260917 | scenario-hashed priorities with tolerance blocks |
| LASSO | original raw α=1e-9 (coordinate descent); repaired α=1e-6 active-set (`SOLVER_REPAIR.md:107–114`) | repaired α=1e-6 |
| Denominator | 42,840 usable locked trials per method (47,520 planned) | 281,232 per arm×estimator |
| Top-k | 1,3,5,10 (44 sites) | 1,3,5 (Top-10 saturates) |

## F. Candidate ranking, tie and failure policies

### F.1 Policy by experiment

| Experiment | Score → order | Tie rule | Seeds / keys |
| --- | --- | --- | --- |
| **X14 original** | descending exact score | random permutation then stable sort; only *exactly equal* scores randomised (`ranked_order_with_tiebreak`, `point_set_estimation.py:782–803`); `near_tie_rtol` merely counts near ties | `tiebreak_seed` 20260815 (`run_config.json`) |
| **X14 repaired figure** | stored raw-column scores | re-rank with common seed | 20260917 (`legacy_poster_package/evidence.py:278`, untracked local builder) **[V]** |
| **X4 Phase 8** | aggregate record scores to Parent sites (sum for Ridge/LASSO/NNLS coefficients, max for NS/Oracle fit scores) then rank | tolerance blocks anchored at block’s first sorted score; uniform priority from `sha256("seed:key")` | study 20260814; tie 20260815; key = `(crc32(state) XOR (20260814+9))`×100000 + row (`scenario_keys`, `build_localisation_validation.py:417–419`); priority = permutation seeded by `sha256("20260815:key")` |
| **X6/X7 linear NS** | Phase-8 chain on 12×10 raw matrix, aggregated to nine sites | as Phase 8; `noise_sd` held at 1e-4 m at every σ (`config.py:43`) | key per (state, scenario, replicate, σ) (`estimators.py:20–36`) |
| **X6/X7 nonlinear** | ascending relative residual ρ=‖r‖/‖y‖ | blocks anchored at the block minimum, tolerance **1e-9 absolute in ρ**, no chaining (`nonlinear_estimation.py:562–595`); uniform draw within block 0 | `stable_rng(state, scenario, replicate[, σ id][, magnitude tag])`, run seed 20260907 |
| **X9 density slices** | stored per-candidate records replayed on each pool | `selection.py:67–123`; linear priority permutation has pool width = P (known, unchanged); nonlinear draw indexes the tie set by position (so pool order is preserved as an ordered subsequence) | trial keys stored with each record |
| **X10/X11** | as X9 | GF1 uses Addendum 02 tie-block *rank intervals*; SNR new magnitudes use unique-case-ID keys (`snr_inference.py:229–233`) | `stable_rng("snr", case_id, σ, rep, method, seed)` |
| **X2 n45** | linear: exact score; nonlinear: ρ blocks | `default_rng([tiebreak_seed, crc32(state), node, fraction_index, replicate, method_index])` — deliberately cell-independent | 20260815 |

### F.2 Answers to the specific scenarios

1. **Truth in the first tied block but not the selected point.** The point scores 0; stored-rank coverage may score 1 (E.3). Tie-interval fields (`truth_rank_low/high`) retain both ends; SNR/density report the *observed* seeded value and pessimistic/optimistic bounds separately. No ranking rule credits every tied candidate.
2. **C6 and C9 refer to the same Parent site.** The primary Phase 8 / E-series / density metrics are defined on **unique Parent sites**: one observation per site is generated, scores of duplicate records are summed (coefficients) or maxed (fit scores) *after* fitting, and Top-1 gets full credit for PN0466 (`localisation_validation.py:84–100`). Raw-record metrics give `1/|class|` credit (secondary). Aggregation is an evaluation coordinate; it does not make the raw-coordinate optimisation invariant to duplicates (Ridge splits mass; NNLS/LASSO can be non-unique; Phase 8 records `duplicate_allocation_nonidentifiability_observed = true` for NNLS and LASSO) **[V]**.
3. **An optimisation reports an unacceptable losing fit.** The fit stays in the ranking with `hydraulically_acceptable = False` and is counted (`n_unacceptable_fits`); only the *selected* fit must pass the independent verifier. Unacceptable losers are never silently replaced or dropped (453 in SNR, 115 in density P=178, 51 in the follow-up).
4. **A selected winner fails the independent check.** E-series/E5 estimator code raises (`require("winning_fit_hydraulics")`, `estimators.py:136–140`) and stops; density/follow-up Stage 2 ‘record’ mode scores the trial as incorrect in every denominator and zero for every coverage/within-X metric (`slice_row`, `derive.py:400–442`; `06_tables/manifest.json` `gate_failed_handling`); SNR stops at the first winner failure (`snr_inference.py:246–247`). Retained outcomes: **0 winner failures** in every completed nonlinear package.
5. **A stored fit or observation is non-finite/unavailable.** Slice replay requires finite ranking keys and all fields (`05_rung_slices/integrity.json`: `ranking_keys_finite = true`, `required_fields_present = true`); a candidate with no stored `verified_residual` yields `relative = ∞` and a failed gate (`selection.py:80–94`). Analytic bounds raise if an invalid stored candidate could precede the truth block (`wrapup_density.py:202–205`). Generic nonlinear APIs do not reject zero observations (ρ is NaN at ‖y‖=0); no retained workload has zero observation norm **[C: S35 D2]**.
6. **Denominators, intervals, provenance rules that must travel with these policies:** failed solves stay in denominators (`docs/PROJECT_GUIDE.md:226–239`); gate-failed winners are incorrect, not dropped; tie intervals and CI envelopes are separate fields; chain bands are chain percentiles; figure values are read from saved files (SNR pre-declaration `:266`).

## G. Experimental randomisation and reproducibility

### G.1 What is random, how, and with which seed **[V unless tagged]**

| Element | Procedure | Seed / key | Source |
| --- | --- | --- | --- |
| **336 demand states** | 14 days × 24 h; each hour multiplies the one base vector by `pattern[hour%24] × N(1, 0.035)`, rounded to 6 d.p. L/s | generator seed 20260606 **[C: S34 D, S36 B3]** | `generate_realistic_map_network.py:1331–1338, 1492–1509` **[C]** |
| **Study states 195/34/114** | *selected*, not sampled: minimum, median (rank 169/336) and maximum total consumer demand **[R]**; gate states add 46, 126 | — | `sensitivity_validation/state_index.csv`; `PREREGISTRATION.json` |
| **C3 states** | 40 drawn without replacement from the 333 other states (sorted by ID) | `default_rng(20260924)` | `state_diversity.py:64–69` |
| **Historical states** | 6 design / 6 validation / 12 locked, each with a per-state seed, low/medium/high demand multipliers 0.7/1.0/1.3; half the locked states use truth-parameter mismatch | 20260814 (point-vs-set, eight-cell), 20260802 (rejection pilot), 20260804 (n45) / 20260805 (n60) solver–placement | `states.csv`; pilot `config.json` |
| **Candidate pools (density)** | P=9: nine truths in `candidate_ids` order; P=178: nine truths then the 169 other non-source nodes sorted by ID; P=20/45/90: nine truths + first 11/36/81 of a uniform random permutation of the 169, 50 chains, emitted in canonical order | chain seed 20260921 | `candidate_density/config.py:61–82`; `chains.py:15–45` |
| **Analytic random pools (SNR)** | not sampled: hypergeometric probabilities for “truth + (P−1) of the 177 others”, P=1..178 | — | `wrapup_density.py:158–176`; `snr_derive.py:164` |
| **Follow-up strata** | R (169), D (230), S (361); 12 each, without replacement, eligible sets sorted by ID, drawn in order R, D, S | `default_rng(20260923)` | `CANDIDATE_DENSITY_FOLLOWUP_PREDECLARATION.md:75–85` |
| **Sensor subsets** | all `C(12,k)` index combinations in canonical sensor order; five per k∈{9,6,3} by `rng.choice(len, 5, replace=False)` from one stream (k=9, then 6, then 3) | `default_rng(20260926)` | `sensor_count.py:60–64` |
| **Sensor layout (12 sensors)** | inherited from the Map generator: length-weighted betweenness centrality + greedy spatial spread, source excluded; *not* a localisation criterion | generator seed 20260606 **[C]** | `generate_realistic_map_network.py` `choose_sensor_nodes`; `docs/CORRECTIONS.md:46` |
| **Train/validation/locked partitions** | historical: 6/6/12 states fixed before selection; locked consumed after parameter freezing; Phase 0 grouped: 13 calibration / 12 test scenarios per dataset, all views of a scenario in one split | `SPLIT_SEED` 20260711 | `build_evaluation_protocol.py:52`; `docs/VALIDATION_CONTRACTS.md:20–33` |

### G.2 Noise banks, reuse and cross-σ scaling

| Package | Noise construction | Reuse / pairing |
| --- | --- | --- |
| **Phase 8 bank** | per state `default_rng(crc32(state_id) XOR 20260814).normal(0, 1e-4, (30,27,12))`, stored float32; sha256 `819943fd…ddcf6` | independent across 27 scenarios and 30 replicates; one tensor shared by all arms and estimators (`build_localisation_validation.py:823–835`) |
| **E-series σ=0.1 mm** | bank slice `[state_pos, replicate, source_scenario]` with `source_scenario = 3·site + {0,1,2}` for 5/10/20 %; the 1 % magnitude reuses the 5 % slot (`arms.py:34–38`) | same vectors across E2/E3/E4 and both estimators; 1 % vs 5 % differ only in signal |
| **E-series σ≠0.1 mm** | `stable_rng(state, scenario, replicate, "extra_sensor_noise_mm", σ).normal(0, σ/1000, 12)`, run seed 20260907 | an independent draw per σ; continuity check against the earlier packed package required ‖y_obs‖ agreement ≤1e-12 relative |
| **SNR V2** | `float64(bank[state_pos, repeat, source_scenario]) · (σ/0.1)` for repeats 0–2; 5/10/20 % use slots 3·site+{0,1,2}; the five smaller fractions use slot 3·site+0 | **deliberately correlated**: one draw scaled across all σ, and shared across the six fractions that use the 5 % slot (`snr_inference.py:157–158`; V2 pre-declaration §3) |
| **Sensor count** | the same retained 0.1 mm rows, row-projected | identical noise across subsets (`sensor_count.py:115–117`) |
| **C1 / GF2** | stratum member `j` takes slot `j mod 9`; `source_scenario = slot·3 + magnitude index`; GF2 checks noise sha256 equals Stage 2’s | noise independent of truth location (valid pairing) |
| **C3** | `extra_noise_vector(state, scenario, 0, σ)` for all σ (the retained bank covers only the three original states), so σ=0.1 mm differs from Stage 2’s bank draw; GQ1 excludes σ=0.1 | `state_diversity.py:89–92`; `…FOLLOWUP_ADDENDUM_01.md:29` |
| **Eight-cell n45** | `default_rng([study_seed, crc32(state), true_node, fraction_index, replicate])`, deliberately *not* keyed by cell | noisy cells bitwise-identical on all 99,000 cases (`phase6_run_manifest.json` `controls`) |
| **Solver–placement / rejection pilots** | one all-node noise field per state/scenario/replicate, sliced by layout | shared across layouts and solvers |

Consequence: in SNR V2 the curves at different σ, and the 0.1–5 % fractions at one σ, are **not independent samples**; the “collapse” discussion must acknowledge this, and any aggregate over σ is a dependent-sample summary.

### G.3 Which designs support paired causal contrasts

| Supports a paired contrast within the synthetic world (same cases, same noise, same keys) | Provides only a descriptive or exploratory characterisation |
| --- | --- |
| E3 vs E2 (equivalence gate), E4 vs E3, E2 NL vs NS; Phase 8 arm and estimator contrasts; eight-cell cell contrasts; density P=178 vs P=9 slices (same trials); C3 P=178 vs P=9; sensor-count (same trial rows, different sensor rows — but see below) | SNR V2 (explicitly no hypothesis tests); sensor-count (count and placement confounded; subsets sampled); C1 (unpaired, Exact vs Parent comparator, wide interval); chain bands; wrap-up/tie-interval claims; report-support tables; P13 pilots (thresholds unratified); E5 nonlinear 9-trial ladder; packed-network 324-case comparison |

“Paired” removes shared case and noise variance; it does **not** make 243 trials independent. The independence units are at best the (state, site) clusters: three states × nine sites in the controlled studies (E.0, H.2).

### G.4 Deterministic ordering, source, environment and manifest provenance

- **Tie ordering** is deterministic given (dictionary order, key, seed): Phase 8 priorities are a function of `(seed, key)` only; nonlinear draws index the tie set by *position*, so pool order and candidate order are part of the contract; linear priority width equals pool size (F.1).
- **A seed alone does not reproduce a result.** Reproduction needs the candidate/sensor order, the key construction, the tolerance profile, the noise-bank hash, the source hashes and the environment. “All trials were reproducible using a fixed seed” would overstate: the nonlinear noisy magnitudes are **not bit-deterministic** — a 1-ULP input change moves `q̂` by ~4×10⁻⁹ relative (worst 5.5×10⁻⁸ of the true magnitude over 516 diffed rows) and changes evaluation counts, without changing any prediction, rank or tie block (`docs/E1_E5_WEEKLY_RECORD.md:94–103`; pinned by `tests/test_representation_determinism.py`). Phase 8 determinism was checked by bitwise recomputation of the full noise tensor and of the Parent truth for the base state plus **five** of the 336 controlled states (min, p25, median, p75, max) (`determinism_check.json`: `full_parent_truth_recomputed = false`).
- **Manifest fields to keep distinct:** repository HEAD; run `code_commit`; `code_provenance` (dirty-tree hashes); pre-declaration/addendum sha256; `predeclaration_commit_gate` (density primary: discharged, all three protocol documents committed in the run’s HEAD `02aab4c4`; follow-up and SNR: documents hashed, commit not required); `input_sha256`/`output_sha256`; `package_versions`; `blas_environment_at_launch` (density: MKL/OMP/OpenBLAS threads = 1). A commit hash alone does not identify dirty working-tree code.
- **BLAS record erratum:** `--pin-blas` is a no-op; `blas_threads_pinned: false` in `parent_nonlinear_clean_20260919/manifest.json` records the flag, not the environment; the override file records shell pinning (`docs/BLAS_MANIFEST_ERRATUM.md`; `docs/CORRECTIONS.md:40`). The sensor-count manifest recorded *no* BLAS variables set (`workload_isolation.blas_environment` all null) although `threadpool_limits(limits=1)` is applied in-process (`sensor_count.py:118`).
- **Runtime is not citable** for density (24-way), follow-up (22-way), SNR (interrupted/resumed, up to 22 workers) and, by the same concurrency logic, the eight-cell run (24 workers; no explicit citability statement was found for it) (`docs/REPRODUCTION.md:748`; `delivery_verification.json` limitations).
- **Local-only payloads** (D13) and ignored tables (A.4) limit clone-based reproduction.

## H. Statistical estimands, resampling and confidence intervals

### H.1 Procedure register

All intervals are percentile intervals unless stated. “Unit” is the resampled object. None of these quantifies field confidence or a Bayesian posterior (`docs/PROJECT_GUIDE.md:857–858`).

| # | Procedure | Statistic / estimand | Unit and hierarchy | B, seed | Level / construction | Paired? | Implementation → retained result | Declared status |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| P1 | **Wilson interval, E-series** | proportion of exact hits, Top-3, Top-5, cluster (post-hoc) per (experiment, truth arm, inversion arm, estimator, σ, magnitude label) | pooled *trials* (treated as Bernoulli) | — | 95 %, score interval, `z = Φ⁻¹(0.975)` | unpaired | `summarize_execution.py:21–28, 68–73` → `metrics/metrics_by_noise.csv` (e.g. E2 NS 153/243 [0.567, 0.688]) | pre-declared “single proportions: Wilson 95 %” (`STAGE1_PREDECLARATION.md:191–192`) |
| P2 | **Paired case bootstrap, E-series** | difference of mean exact-hit between arms/estimators (E2 NL−NS; E3−E2; E4−E3) | *case* (location × magnitude × state; 81 retained, 27 exploratory per σ); case value = mean of 3 replicates | **B=10,000** (`config.py:50`), `default_rng(20260814)` re-created for every contrast | 95 % [2.5, 97.5] | **paired** | `summarize_execution.py:86–105` → `metrics/paired_accuracy_contrasts.csv` (Map−Exact −0.1934 [−0.2757, −0.1152], n=81) | pre-declared with a ±0.05 equivalence margin for the linearisation contrast; the 3-state clustered alternative was rejected (“3 states is too few clusters”, `:194`); Map−Exact is **post-hoc** |
| P3 | **Hierarchical paired bootstrap, density H1** | `top1(P=178) − top1(P=9)` per estimator | state → case (scenario) → (σ, replicate); the three states are the top-level clusters | **B=2,000**, seed 20260802 | 95 %; verdict by rule: upper < −0.05 “supported”; within ±0.05 “equivalent” | **paired** (pivot over state/case/replicate × pool, `hierarchical_bootstrap.py:171–181`) | `derive.py:839–904`, `hierarchical_bootstrap.py:83–194` → `06_tables/primary_claim.json` (L −0.2546 [−0.3781, −0.1335]; NL −0.1906 [−0.2870, −0.0995]; `n_states = 3`) | the *pre-declaration text* says “paired case bootstrap” (`:113–117`); the executed hierarchical scheme is recorded in metadata and indexed in `CORRECTIONS.md:45`; H1 pre-declared |
| P4 | **Location bootstrap, C1** | `top1_R − top1_original` | truth *location* (R: 12; original nine), independent resampling within group; value = location mean over 54 trials | B=2,000, seed 20260923 (reinstantiated per estimator) | 95 % | **unpaired** | `followup.py:684–707` → `04_tables/c1_truth_diversity_claim.json` (L −0.2016 [−0.4579, +0.0082]; NL −0.1914 [−0.4100, −0.0015]) | pre-declared confirmatory; verdict **inconclusive** (upper bound ≥ −0.05) |
| P5 | **State-diversity bootstrap, C3** | linear `top1(178) − top1(9)` over 40 states | state → case → σ | B=2,000, seed 20260802 | 95 % | paired | `state_diversity.py:172–199` → `05_state_diversity/c3_state_diversity_claim.json` (−0.2461 [−0.2725, −0.2205]; 40/40 states negative) | prospectively specified follow-up (Addendum 01); linear only |
| P6 | **Wrap-up tie-interval claims** | observed value, tie endpoints, and CIs on each | state → case → (σ, replicate) via `bootstrap_weights`; endpoints resampled separately, claim CI = outer envelope | B=2,000, seed 20260802 | 95 % percentile, weight form | paired across metrics/P | `wrapup_density.py:229–239, 242–274`; `wrapup_review.py:113–159` → `proposed_claim_rows.csv` | **post-hoc descriptive** |
| P7 | **Sensor-count CIs** | per-count mean of each metric/tie endpoint, averaged over the five subsets per trial key | state → case → (σ, replicate) on subset-averaged trials | B=2,000, seed 20260802 | 95 %, **conditional on the five sampled subsets** | paired (common resamples) | `sensor_count.py:154–168` → `summary.csv` | **post-hoc descriptive** (`manifest.json` `evidence_status`) |
| P8 | **SNR V2 cell/bin CIs** | mean per displayed cell/bin; pooled and per-magnitude | state → case → (σ, repeat) *within* the displayed cell; weights shared across estimators/P/metrics | B=2,000, seed 20260802 | 95 %, clipped to [0,1]; empty support is *missing* (supported-draw count saved) | paired across estimators | `snr_derive.py:74–97` → `accuracy_by_snr.csv` | prospective descriptive; “no significance tests” |
| P9 | **Chain bands** | mean and 5th–95th percentile of per-chain macro statistics, P=20/45/90 | the 50 nested chains | 50 chains, seed 20260921 | percentiles of chain means | — | `derive.py:462–473, 508–528` → `06_tables/*.csv` | declared descriptive; **not confidence intervals** |
| P10 | **H2 Spearman ρ** | rank correlation of separability-set size and top-1 | 45 points = 5 pool sizes × 9 sites (nested, dependent) | — | two-sided p-value | — | `derive.py:907–942` → `h2_separability_spearman.json` (ρ = −0.659, p=8.6×10⁻⁷ L; −0.593, 1.8×10⁻⁵ NL) | declared descriptive; the p-values assume independence that nested pools do not provide |
| P11 | **Eight-cell paired bootstrap** | mean paired difference (or difference of medians) between cells, per estimator | *case row* `(state, fraction, node, replicate)`; replicates counted as cases; clean cell broadcast over 30 replicates; **no state clustering** | **B=4,000**, seed 20260828 (reinstantiated per interval) | 95 %; `ci_estimand` column distinguishes mean vs median | paired | `analyse_point_estimation_matrix.py:52–53, 119–161, 183–283` → `tables/phase7/paired_error_decomposition.csv` (n_paired_cases 3,300 or 99,000; e.g. noise LL0→LLN NS −0.4617 [−0.4649, −0.4587]) | specified in `docs/Point-Estimation Model Validation.md:3533–3539, 4744–4749`; pre-specification of B/seed in a separate brief **NOT FOUND** |
| P12 | **Historical point-vs-set bootstrap** | declared paired contrasts (e.g. NS vs others) on the locked partition | state → scenario → replicate (hierarchical) plus a naive IID comparator | B=1,000, seed 20260817 | 95 % | paired | `analyse_point_vs_set_estimation.py:68–69, 564–620` → `bootstrap_contrasts.csv`, `bootstrap_pairing_check.csv` | pre-declared contrasts |
| P13 | **Placement pilots** | hierarchical paired contrasts vs thresholds (within-2-hop lower bound ≥ +0.05; p90 upper bound ≤ −0.5) | state-clustered | rejection v2: B=1,000, seed 20260802; solver–placement: B=2,000, seeds 20260804/05 | 95 % | paired | pilot `config.json` | thresholds frozen but **not ratified** |
| P14 | **Topology-prior replication** | seed-mean effects | independent *seed* (5 clusters) | B=5,000, seed 20260718 per key | 95 % percentile; “descriptive seed-cluster bootstrap” | paired | `analyse_verified_topology_prior_replication.py:29–30, 169–209` | frozen; verdict No Defensible Graph-Prior Benefit |
| P15 | **Phase 0 grouped bootstrap** | calibration/test selection comparisons | values passed to `bootstrap_ci` (unit not traced further) | B=2,000, seed passed per call | 95 % | — | `build_evaluation_protocol.py:53, 237–246` | frozen (historical) |

### H.2 What the procedures do and do not support

1. **Cluster count.** Stage-1 rejected a state-clustered bootstrap because three states are too few clusters; the density H1 interval nevertheless clusters on those same three states (`n_states = 3`). Interpret P3 as an interval *conditional on the three selected states*; P5 (40 states) agrees in direction and size (−0.246 vs −0.255) but is a different design (Exact truth, six conditions, linear only), not a validation of P3’s width.
2. **Dependent trials.** The 243 trials at 0.1 mm are 81 cases × 3 replicates sharing one clean signal; the 1,296 headline trials are 81 cases × 16 conditions. Wilson (P1) and the eight-cell row-level bootstrap (P11) treat these as independent given the case; P11 also ignores the 25-state clustering, which is why its intervals (±0.003) are far narrower than P2–P5. Neither is an interval for “new states, networks or field data” (CORRECTIONS row 32).
3. **σ is a design factor, not a random draw.** In P3/P5–P8 the third-level resampling draws `(σ, replicate)` rows with replacement within each case, so resamples are not stratified by σ and the σ-mixture varies across resamples. This is a property of the retained helper (`hierarchical_bootstrap.py:105–107`), noted here as an audit observation about its mathematics, not a retained finding.
4. **No multiplicity control exists.** There are 6 σ levels × 2 magnitude labels × 5 contrasts in P2 alone, plus many P6–P8 cells. No Bonferroni/Holm/FDR step is implemented anywhere in `scripts/` **[V: repository search]**; verdicts rest on a pre-declared margin rule, not on p-values. Report intervals descriptively and say that no multiplicity adjustment was applied.
5. **Chain percentiles are not CIs.** They describe variation of pool composition at fixed trials and are single deterministic pools at P=9 and P=178.
6. **Only descriptive results exist** for: SNR V2, sensor count, the 28 Sep report-support tables, the post-hoc linear−nonlinear contrast at P=178 (−0.061 [−0.117, −0.019]; `candidate_density_20260921/07_figures/posthoc_data/linear_nonlinear_top1_contrast.csv`, cited in `RESEARCH_LOG.md:2678–2681`), and every unratified operating point (k=4 versus k=10; placement thresholds; Phase-6 delta).

### H.3 Relative versus absolute changes and denominators

Differences in accuracy are in **absolute proportion points** (Map−Exact −19.34 points from 62.96 % at E3 is −30.7 % relative for the linear estimator **[R]**; state which). Reduction percentages use the Parent as base: nodes (770−179)/770 = 76.75 %, edges (869−259)/869 = 70.20 % **[R]**. Ratios of times are ratios of the stated medians or means (J). The `relative_change` column in the eight-cell table divides by the from-cell value (`analyse_point_estimation_matrix.py:278–280`); it is undefined when that value is 0. Equivalence margins are absolute (±0.05).

## I. Numerical validation and acceptance-gate matrix (error controls)

### I.1 Five different “residuals” — never collapse them **[V]**

| Quantity | Definition | Units | Where it is applied |
| --- | --- | --- | --- |
| Root-finder residual | `(B q − d)[unknown] / flow_scale`, `flow_scale = max(Σ\|d_unknown\|, 1e-12)`, passed to `scipy.optimize.root(method="hybr", tol=root_tolerance)` | dimensionless | termination of each hydraulic solve; `root_tolerance` default 1e-9 (`forward-model-refined/core/solver.py:36–38, 130–152`); operational 1e-12, verification 1e-14 (`representation_study/config.py:37–38`) |
| Reported solver residual | `max(‖B q − d‖∞, ‖Δh − hloss(q)‖∞)`, i.e. continuity (m³/s) and energy (m) in **one** maximum | mixed (m³/s and m) | `solution['residual']` (`solver.py:158–164`). The energy term is ~10⁻¹⁷ by construction because flows are recovered from heads, so in practice this is a continuity error in m³/s (`CORRECTNESS_VALIDATION.md:25–29`) |
| Solver `converged` flag | `result.success and residual < tolerance`; tolerance default 1e-3, operational 1e-6, verification 1e-8 (absolute) | — | `solver.py:169`. At `root_tolerance` 1e-14 MINPACK reports `xtol too small` on ~30 % of solves whose residual is ~10⁻¹⁷, so the flag is pessimistic, never optimistic (`RESULTS.md:40–47`; `CORRECTNESS_VALIDATION.md:1007–1042`); on the n45 network the production 1e-3 absolute test exceeds the total demand (4.8×10⁻⁴–9.3×10⁻⁴ m³/s) and detected 0 of 48 genuinely failed solves in a 79,332-solve sweep (Parent states: 2.6×10⁻⁴–1.45×10⁻³ m³/s **[R]**) |
| CheckedSolver acceptance | finite heads and `residual < profile tolerance`, one presolve-assisted retry, then a gate failure; MINPACK flag retained as `backend_converged` | m³/s-dominated | truth and verifier solves (`representation_study/probes.py:15–50, 115–123`) |
| Nonlinear “relative continuity” | `solution['residual'] / D_state`, accepted only if `< 1e-9` | dimensionless (but its numerator is the mixed maximum above) | per-candidate-fit acceptability and the winner gate (`nonlinear_estimation.py:128, 363–373`; `selection.py:80–94`) |

Report-facing consequence: describe “relative continuity” as the implemented ratio of the solver’s maximum residual to the state’s total consumer demand, not as a pure flow-balance norm or one dimensionless physical-error bound.

### I.2 Gate matrix

| Layer | Gate / check | Acceptance criterion | Workload | Retained result | What passing certifies (and does not) |
| --- | --- | --- | --- | --- | --- |
| **1 Hydraulic forward** | Sign and datum contract | `H_epanet_rel = −h_local`; source head 0, zero elevation | X1 | contract fixed before any EPANET result (`EXTERNAL_HYDRAULIC_VALIDATION_PROTOCOL.md:52–78`) | Equation equivalence under matched assumptions. Not elevation, pressure, leakage laws or field validity; warning code 6 (negative pressure) retained in all EPANET solves |
| | Micro-network | demand/source ≤1e-10 m³/s; flow ≤1e-9; local head ≤1e-8 m; EPANET head ≤1e-5 m (`:168–179`) | X1 | pass; attempt 1 retained (binary-table demand quantisation; interpretation amendment `:184–192`) | Solver arithmetic, not network realism |
| | Canonical n45 baseline | continuity ≤1e-8; head NMAE ≤1 %, max ≤2 %; flow L1 ≤1 %; 100 % active directions (`:227–236`) | X1 | head NMAE 0.146 %; flow L1 0.0045 %; 61/61 directions | Agreement given a known H-W coefficient/exponent difference (10.67/4.87 vs 10.667/4.871) |
| | Full sensitivity (12×44) | relative Frobenius ≤1 %; max entry ≤2 %; min cosine ≥0.999; singular-value L2 ≤1 %; **cache reproduction ≤1e-8** (`:371–390`) | X1 | Frobenius 0.201 %; min cosine 0.999999998; **cache check failed**: 1.36×10⁻⁷ > 1e-8 | The external physics passed; the historical cache did **not** reproduce and was preserved, with a separately versioned fresh matrix used downstream (`PHASE1_CLOSEOUT.md:20–27`). Retrieval amendments (quantised binary results; warning-6 misclassified as failure) kept in the summary |
| | Phase 2 stability | zero-start vs interventions, 77 cases, no retries | X1 | zero-start 100 % through n75, degrades from n90, 1/11 at n150; 18 failures all recovered by flow-derived initialisation | A tested intervention for the generated family; not a silent default |
| | Parent↔Exact↔Map hydraulics | max anchor \|Δh\| ≤ 1,000 ULP of the head scale = **1.386×10⁻¹⁵ m**; flow bound 7.88×10⁻¹¹ m³/s | X3 | Exact: 2.602×10⁻¹⁸ m (1.88 ULP); worst flow check 5.25×10⁻¹² m³/s; Map max 0.382 m = **61.2×** the Parent head range (6.24×10⁻³ m) | Exactness to numerical precision for the studied states/anchors; the Parent head field spans only 6.2 mm, which is the physical scale for σ = 0.05–1 mm |
| | Strict vs operational profiles | operational (tolerance 1e-6, root 1e-12) for every reported noisy result; verification (1e-8, 1e-14) only for exactness gates and σ=0 solves; both asserted at every solver construction (`STAGE1_PREDECLARATION.md:22–25`; `gates.py:27–33`) | X6, X7, X9–X11 | targeted E2 sweep: the warm/cold head gap fell from 5.345×10⁻⁷ m (operational) to 5.42×10⁻²⁰ m (verification), i.e. a numerical-convergence artefact (`STAGE1_PREDECLARATION.md:18–21`); 216 of 3,456 rows per E-series arm ran at verification | The operational floor is ~100× below the 0.05 mm noise level, so it cannot materially bias those noisy grids. SNR V2 extends σ to 0.01 mm (10⁻⁵ m), only ≈19× above the 5.3×10⁻⁷ m floor **[R]**, which is why its signal-level G-head check exists; 704/1,296 headline density rows still have clean signals within 1,000× of the floor (diagnostic flag, not a gate) |
| **2 Sensitivity** | Epsilon / step dependence | ε=1e-5 reproduces the reference matrix to 1.2×10⁻⁶ relative; ε=1e-4 and 1e-6 differ by 56 % and 6.3 % | X1, X3 | recorded (`sensitivity_validation/validation_summary.json`) | `A` is a state-dependent finite secant, not a derivative |
| | Parent↔Exact `A` | max \|ΔA\| ≤ 1.386×10⁻¹⁰ (1000× the single-entry rounding floor) | X3 | 1.085×10⁻¹³; relative 1.8×10⁻¹⁴; min cosine 0.9999999999999997; rank unchanged; deduplicated condition 7,100.39 in both | Preservation of the common-ε secant at 337 states; not convergence to the infinitesimal Jacobian |
| | Validated Jacobian (n45) | `root_tolerance` 1e-14 vs legacy 1e-9 | X2 | legacy tolerance manufactured separability: LL0 raw 0.9545 > structural ceiling 0.8409 | Artefact removed (LL0 0.27 raw at 1e-14); NNLS/BVLS N2+N3 historical arms withdrawn |
| | Deterministic regeneration | second build bitwise-identical | X3 | Exact and Map in full; Parent for 6 states (base, 195, 34, 46, 126, 114) | A stratified, not full, Parent regeneration |
| | Order and shape | sensor rows S1–S12, candidate records C1–C10, state index, unique-site crosswalk | X3, X4 | `sensor_rows.csv`, `candidate_columns.csv`, G0a/G0b for the 178-column tensor (534 bitwise + 27 relative ≤1e-10, max 1.399×10⁻¹³) | Row/column bookkeeping; node IDs ≠ array positions across arms |
| **3 Inverse optimisation** | NNLS/BVLS | relative KKT; objective/feasibility | X2, X4, X14 | BVLS 132/132 converged, max KKT 6.5×10⁻¹⁴ (raw); `scipy.nnls` raw 125/132 (7 RuntimeErrors); Phase 8 repaired route: 0 fallbacks, 0 unconverged | Solves the stated problem. The optimum is a polytope: only 8/44 candidates have a unique optimum; 36/44 admit a zero-true-mass optimum — **optimal ≠ localising** |
| | Repaired LASSO | KKT tolerance 1e-6 | X4, X14 | census 3,111 solves/cell: raw 0.0 % non-converged (max 4.5×10⁻⁹); unit 0.1 % (max 4.3×10⁻⁶); v1 47.6 %/51.2 %; Phase 8 max KKT 2.3×10⁻¹³ | Convergence to the stated objective; the answer depends on the warm start (support differs on 49 % of 1,452 rows with identical objective on 1,441) |
| | Ridge reference | same-α SVD form vs normal equations | X2 | relative coefficient difference 4.0×10⁻¹¹ at α_rel=1e-4; unreliable below α_rel≈1e-9 (cond(AᵀA)≈2.2×10⁷) | Frozen α is numerically sound; no universal stability claim |
| | Nonlinear exhaustive vs independent scans | optimiser vs 12-point grid (0…3q) and 121-point dense scans | X2 (NN0) | 0/1,936 grid-beaten fits; 7/7 dense scans at the minimum; start-independence 44/44; 0 non-convergences in 5,808 fits; 0 solves over 1e-3 in 107,146 | Local bounded scalar minimisation is adequate for the observed unimodal objectives; **not** a proof of global minimality for arbitrary inputs |
| | Search-fit acceptance, retry, fallback | per-fit `hydraulically_acceptable`; retry from default start; `minimize_scalar` fallback on non-finite | X6–X12 | recorded per fit (`n_unacceptable_fits`, `n_bounded_fallbacks`) | Flags; losers are not discarded |
| | CountingSolver vs CheckedSolver | roles `search` vs `truth`/verifier | X6–X12 | inner calls **not** individually gated; `n_solver_calls_total` counts search probes only (`CORRECTIONS.md:24`) | Do not claim every inner solve was gated |
| | Winning-fit verification | strict re-solve; relative continuity <1e-9 | X6–X12 | E-series winners passed; density `winning_fit_gate_failed = 0`; SNR max winner continuity 9.926×10⁻¹⁰; unacceptable losing fits retained (SNR 453/density 115/follow-up 51) | The *reported* fit is hydraulically sound; the stored objective is not independently recomputed at the winner **[C: S35 D3]** |
| **4 Exact reduction** | Protected nodes | 9 candidate sites, 12 sensors and the source alive at every rung; 770-row crosswalk, no duplicates | X7 | pass at all six rungs (`rung_manifest.json`) | Identity bookkeeping |
| | Series / parallel / zero-flow | pruned-branch flows ≤7.88×10⁻¹¹ m³/s | X3 | worst 5.25×10⁻¹²; series members ≤2.2×10⁻¹⁵; parallel ≤3.9×10⁻¹⁶; 261 zero-flow Parent pipes checked in every state | Exactness of the implemented operations for steady-state, fixed-demand, Hazen–Williams hydraulics |
| | E3≡E2 gate | clean ‖ΔH‖ ≤1e-9 m; predictions equal except mutual tie membership | X6 | 4.1633×10⁻¹⁷ m; 3,456 paired comparisons; passes | Case-specific equivalence (108 cases × 12 sensors), distinct from the 2.6×10⁻¹⁸ m full-state head number |
| | E5 forward identity | max \|ΔH\| vs k=610 ≤1e-9 m, 6 rungs | X7 | 4.163×10⁻¹⁷ m over 7,776 comparisons | Sensor responses invariant along the ladder |
| | Removed-node leaks | H4: single-boundary dead-end equals leak at boundary, ≤1e-9 m | X10 | 2.6×10⁻¹⁸ m on **one** node (PN0646) | Not a general statement: series-interior nodes (boundary size 2) have no exact single-node equivalent; the 179-node network is a fixed point of the rules, not a proven minimum **[C: S36 D]** |
| **5 Provenance** | Pre-declaration hash pins | sha256 equality at every stage | X6–X12 | equal (A.3) | Protocol bytes unchanged |
| | Density gates | G0a bitwise; G0b ≤1e-10; G1 untied equality; G2 slice = direct | X9 | G0 attempt 1 failed (`g0_fail_environment_drift`), replaced by G0a/G0b; G1: 3,246 hard comparisons, 0 mismatches (210 tied report-only); G2: 216 comparisons, 0 mismatches | Slicing is faithful to direct search; linear tie width defect recorded, not changed |
| | GF1 | untied rank/prediction equality | X10 | original: 1 of 322 failed (rank 33 vs 35 in a 153-member block); Addendum 02 passes 322/322 | Both verdicts reported; position inside a tie block is not an estimator property |
| | SNR gates | G-head 54/54; G-anchor 162; pilot 54; G-accounting; delivery verification | X11 | all passed; max G-head ratio 2.97×10⁻⁷ | G-head tests the *smallest* (0.1 %) signal at the declared sites/states under operational vs 1000× tighter tolerances; larger magnitudes are an approved worst-case assumption, not independently tested |
| | Environment drift | Phase 0: Python 3.11 original vs 3.12.13 audit | X1 | 144 tests passed but 179 of 864 selected parameters changed; original remains authority | Environment sensitivity is real |
| | Test baseline | focused tests + full run | all | 811 passed / 8 failed (1 sandbox LFS), 7 inherited failures (`REPRODUCTION.md:686–705`) | No clean full-suite claim may be made |
| | BLAS record | actual vs recorded thread policy | X7 | erratum (`BLAS_MANIFEST_ERRATUM.md`) | Read `execution_environment_override.json`, not `blas_threads_pinned` |

### I.3 Failed gates later re-evaluated — preserved, not repaired in place

Phase 1D cache mismatch (1.36×10⁻⁷ vs 1e-8; classified legacy provenance mismatch); GF1 original failure; density G0 attempt 1; SNR failed verification attempts 1–2 (`07_verification/attempt01_error.json`, `attempt02_error.json`) and the superseded `completed/inference_verification.json`; E5 original package; the failed first review run `results/candidate_density_review_20260926/execution_error.json` (relocation interrupted provenance reads; successor `…_v2`). Each stays in the record with its original verdict.

## J. Computational cost and timing definitions

### J.1 Timing quantities and their exact boundaries

| Quantity | What is timed (inside the stopwatch) | Excluded | Concurrency / hardware | Value | Source |
| --- | --- | --- | --- | --- | --- |
| **Matched forward 40-solve suite** (Phase 9) | 40 hydraulic solves = base + states 195/34/114 × (1 baseline + 9 sites at 10 %); `perf_counter` per suite; one unmeasured warm-up base solve per arm; 3 repetitions, arm order rotated | network construction, sensitivity generation, truth generation, estimator fits, verification | one process; Windows, 28 logical CPUs, NumPy 2.0.0, Py 3.12.10 | median of 3 suites: Parent **44.739 s**, Exact **0.589 s**, Map **0.242 s** → **75.95×** and **184.84×** (ratios of medians); per-solve medians: baseline 1.098 s vs 0.0153 s (71.7×), leak 1.115 s vs 0.0146 s (76.2×) **[R]** | `phase9_decision/runtime_summary.csv`, `runtime_environment.json`; `CORRECTIONS.md:41` |
| **E5 full linear sweep pipeline** | per rung: `setup` (build rung arm) + `sensitivity_matrix_build` (3 states × baseline + 10 record leak solves) + `clean_truth_generation` (108 leak solves on the rung network) + `trial_evaluation` (1,728 scored NS trials) | nothing else of the pipeline | strictly sequential rerun, sole workload; NumPy 2.5.1 / SciPy 1.18.1 | **450.065 s** (770 nodes) vs **4.961 s** (179) → **90.73×** (`CORRECTIONS.md:27`) | `e5_rerun_noisebank_20260916/1F_linear/1F_linear_summary.json` `timing_seconds` |
| **E5 nonlinear one-sparse per trial** | `nle.exhaustive_nonlinear_estimate(...)` for one true site: all 9 candidate fits incl. per-fit retries/fallbacks and per-fit final solves | rung construction, `compute_A` start matrix, truth probe and clean truth solve, search-probe construction/baseline, subprocess spawn/imports, any separate winner verification (this worker has none) | strictly sequential, one subprocess per trial, no timeout, BLAS pinned by shell variables, `.venv` NumPy 2.0.0 / SciPy 1.14.0, i7-14700K 20/28 cores; per-trial CPU-sample cleanliness | mean **9.766 s** (179) vs **1,366.008 s** (770) → **139.9×**; 9/9 clean at all six rungs | `rung*_nonlinear_clean_20260921/summary.json` (`mean_estimator_internal_seconds_completed`); `e5_rungs_clean_20260921/figures/tables/nonlinear_tractability.csv`; `CORRECTIONS.md:29` |
| Phase 8 truth generation | 9,072 Parent nonlinear leak scenarios | inverse | 1 worker | 10,552.1 s (1.163 s/scenario) | `runtime_summary.csv` |
| Phase 8 inverse estimators | 281,232 observations per arm×estimator on 12×10 matrices | — | — | e.g. NNLS 40 s, LASSO 123 s, NS 0.08 s per arm | `runtime_summary.csv`; “not evidence of hydraulic network speed-up” (`phase9_decision/README.md`) |
| Density / follow-up / SNR / eight-cell | full study wall times | — | 24-way / 22-way / ≤22-way / 24-way parallel | **not citable** | `REPRODUCTION.md:748`; `delivery_verification.json` |
| Packed-network comparison | 52,106 nonlinear evaluations, 324 cases | — | — | 1,972.2 s | `RESEARCH_LOG.md:1436` |

### J.2 What the E5 numbers actually decompose into **[R]**

- **Linear 90.73× is dominated by hydraulics, not by estimation.** Component ratios (770/179): setup 0.29× (setup is *slower* at 179 nodes), matrix build 64.4×, clean truth generation 102.5×, scoring of 1,728 trials 2.73×. Truth generation is 92.9 % of the 770-node total (418.09 of 450.06 s). The estimator step (`trial_evaluation`) is 0.79 s versus 0.29 s.
- **Nonlinear 139.9× is per evaluation, not extra search.** Mean kept-fit evaluations are flat across rungs (172.1 at 179 nodes; 212.2 at 770); solver calls per evaluation rise 1.14 → 3.14; mean seconds per evaluation 0.0567 → 6.437 (113×). The mechanism is a warm start that fails at a threshold between 275 and 370 nodes (sporadic below, universal above) and its presolve retries (`docs/PROJECT_GUIDE.md:674–681`). Wall-clock including process spawn and rebuild gives 123.6× (1,383.4 s vs 11.195 s).
- **Counter semantics.** `n_hydraulic_evaluations` = residual calls over *kept* fits only; `solver_calls_total_reached` = every `solve()` including presolve retries, final per-fit solves and discarded refits. They must not be compared with each other (`run_rung_nonlinear_clean.py:250–256`).

### J.3 Rules for §3.7

1. Report each ratio with its workload label: *matched forward 40-solve ratio*, *sequential full linear sweep-pipeline ratio*, *full-ladder nonlinear per-trial (estimator-internal) ratio*. They share no numerator or denominator and are never multiplied, averaged or described as “the network-reduction speed-up”.
2. Hardware is the same workstation family (28 logical CPUs) but **not** the same software stack (NumPy 2.0.0/SciPy 1.14.0 for Phase 9 and the E5 ladder, 2.5.1/1.18.1 for the linear rerun) and only the E5 ladder had per-trial cleanliness sampling; these ratios are “empirical for this workload and machine”, not asymptotic claims (`PROJECT_GUIDE.md:405–409`).
3. Preserve the withdrawals: capped Parent-nonlinear non-completion (24-way, 45-min cap), “still searching”, the 137× linear figure (658.2 s overlapped another process), the stale `efig03/efig04` and `speed_vs_accuracy.csv` (CORRECTIONS rows 27–31, 43). The k=0 evaluation counter and the k=610 counter were different quantities.
4. Phase 9’s Exact decision rule (≥1.5× forward speed-up **or** suite ≤300 s and 337×11-solve projection ≤3,600 s) was fixed before the benchmark (`DECISION_CRITERIA.json`); the projection of 54.2 s is a median-solve projection, not a measured sweep.

## K. Recommended compact §3.7 structure

This is a proposed allocation for drafting, not a draft, and not an amendment of Report Plan v1.1 (not found; A.3).

### K.1 Skeleton (one table, six equations, one statistics paragraph, one validation table)

1. **§3.7.1 Experimental programme — the single main comparison table.** One row per *family that supports a Chapter-4 claim*, ordered baseline → controlled → robustness: X3/X5 hydraulic and sensitivity equivalence; X4 Phase 8; X6 E2–E4; X7 E5; X9 density; X10 follow-up; X11 SNR V2; X12 sensor count; with X1/X2/X13–X15 collapsed into one “historical and supporting studies” row (or an appendix table). Recommended columns: *question and deliberately varied factor · truth network → inversion network · sensors (count, provenance) · candidate sites P and truth sites (count, provenance) · states × leak fractions · noise (σ, replicates, shared/independent) · estimators · trials per estimator (verified denominator) · paired? · status (pre-declared / prospective descriptive / post-hoc) · retained authority*. Footnote the nine-site/four-sensor-site overlap and the three selected states once.
2. **§3.7.2 Metrics — six definitions** (E.0): selected-point Top-1; stored-rank Top-k coverage with tie interval; Parent pipe-path distance and within-X; incident-pipe burden; relative magnitude error (and the collapse flag); per-trial SNR. State the nonlinear point-versus-rank distinction in one sentence (E.3). Phase-8-only quantities (coefficient support, raw-record credit) and the n45 structural/degeneracy-aware metrics belong in an appendix definition list.
3. **§3.7.3 Ranking, ties and failure retention.** One paragraph: unique Parent sites; seeded tolerance blocks (linear) versus residual blocks (nonlinear, 1e-9 absolute in ρ); duplicate-record aggregation; failed solves and failed winners remain in denominators as incorrect; unacceptable losing fits are retained and counted.
4. **§3.7.4 Statistical procedures.** Four procedures cover every headline: Wilson 95 % intervals (E-series proportions); paired case bootstrap, B=10,000 (E-series contrasts, with the ±0.05 equivalence margin); hierarchical paired bootstrap, B=2,000, state→case→(σ, replicate) (density family and sensor-count/SNR cell summaries); location bootstrap, B=2,000 (C1). Add: effective independence is at best state×site (three states, nine sites); no multiplicity adjustment; chain bands are percentiles; SNR and sensor-count are descriptive; all intervals are conditional on the synthetic design.
5. **§3.7.5 Numerical validation and reproducibility.** One table of gates by layer (I.2) with the five-residual taxonomy as its first row group; one paragraph on seeds/keys, noise banks, environments and the three evidence-availability limits (A.4).
6. **§3.7.6 Computational cost.** Three workload definitions (J.1) and a sentence forbidding a combined speed-up.

### K.2 Where each detail should live

| Detail | Home |
| --- | --- |
| RQs, attribution of failure to method / reduction / pool / noise / sensors; “not additive” caveat | §3.1 |
| Parent construction, 336 states and their one-pattern structure, sensor and candidate provenance, Map construction | §3.2 (state structure) and §3.6 (Map) |
| `h`/`H` sign, residual observation `y`, finite-difference `A` (ε=1e-5), noise model, SNR definition, cosine/SVD/rank diagnostics | §3.4 |
| Estimator definitions (NS, Ridge, LASSO, NNLS/BVLS, Oracle MF, nonlinear one-sparse), search bounds, retry/fallback, CountingSolver vs CheckedSolver, duplicate aggregation | §3.5 |
| Exact-reduction operations, protected set, equivalence argument, “179 is a fixed point, not a minimum”, head/flow gates | §3.6 |
| Experimental families, denominators, metric definitions, tie/failure policy, statistics, gate matrix, timing definitions | **§3.7** |
| All percentages, intervals, speed-up numbers, failure counts, corrections-bearing contrasts | Chapter 4 |
| Seed/key register, full gate matrix, Phase 8 detail, eight-cell and point-vs-set definitions, placement pilots, topology-prior negative result, corrections ledger | Appendix |

Avoid repeating derivations already in §§3.3–3.6: cite the definitions and spend §3.7 on *which data* each claim stands on.

### K.3 Most defensible progression

1. **Verify the physics and the numerics first** (X1 external hydraulics; X3/X5 Parent–Exact–Map equivalence; n45 estimator-correctness gates as context). These establish what “exact” means and carry the fixed gate thresholds.
2. **Controlled representation comparison** under pre-declared designs (X4, X6, X7), always labelled as the closed-world nine-site pool, with the post-hoc items (Map−Exact contrast, Top-5, family accuracy, 500 m) marked.
3. **Robustness and attribution studies** (X9 pre-declared H1; X10 pre-declared C1/C2 plus the Addendum-01 C3; X11 prospective descriptive; X12 post-hoc), each with its truth population and interval scope stated.
4. **Context only:** historical n45 eight-cell and point-vs-set, placement/mismatch pilots (thresholds unratified), topology-prior negative result.

Label as post-hoc wherever they appear: the Map−Exact contrast; the linear−nonlinear contrast at P=178; Top-5/10, family accuracy and 500 m for E3/E4; sensor-count; wrap-up tie-interval claims; sensor-node versus non-sensor splits; the report-support tables.

## L. PASS / CORRECT / SOURCE NEEDED verdicts

PASS = directly supported within the named workload. CORRECT = replace with the supported wording. SOURCE NEEDED = evidence gap, not a declaration of falsehood.

### L.1 Corrections-register and protocol items

| Proposed statement | Verdict | Supported replacement / evidence |
| --- | --- | --- |
| Two of the nine truth sites are sensor nodes | **CORRECT** | Four: PN0019, PN0048, PN0466, PN0520 (`CORRECTIONS.md:35`; set intersection **[R]**). The SNR V2 declaration (`§1`) still says two; the retained `narrative_errata.json` supersedes it |
| P=178 means 178 random truth locations were evaluated | **CORRECT** | 178 searchable sites; truth stays the nine inherited sites (and three states) in X9, X11, X12 |
| Candidate-density results are network-wide accuracy | **CORRECT** | Closed-world, asset-informed; leak always inside the pool (`CORRECTIONS.md:33,37`) |
| Linear≈nonlinear parity holds | **CORRECT** | P=9 artefact; at P=178 the post-hoc linear−nonlinear contrast is −0.061 [−0.117, −0.019] |
| H1 was tested with a “paired case bootstrap” | **CORRECT** | Hierarchical paired bootstrap, B=2,000, seed 20260802, state→case→(σ, replicate); `n_states=3` (`CORRECTIONS.md:45`; `primary_claim.json`) |
| The GF1 gate passed | **CORRECT** | Original verdict: failed (1 of 322; 153-member tie block); Addendum 02 interval criterion passes 322/322 — report both (`CORRECTIONS.md:36`) |
| Graph-structured regularisation gave a defensible benefit | **CORRECT** | Withdrawn; verified verdict *No Defensible Graph-Prior Benefit* (`CORRECTIONS.md:18`) |
| The NNLS/BVLS correction affects the N3 arm only | **CORRECT** | N2 (nonlinear-clean) and N3 (clean-linear) both withdrawn; frozen `RESULTS.md` retains the narrower wording (`CORRECTIONS.md:22`) |
| Repaired LASSO converged on every solve | **CORRECT** | KKT census: raw 0.0 % / unit 0.1 % non-convergence (max KKT 4.3×10⁻⁶ unit vs 1e-6); Phase 8 0 unconverged; answer depends on the warm start |
| Oracle MF is an upper bound / an estimator | **CORRECT** | Non-deployable known-magnitude reference, not an upper bound (e.g. Map: 0.133 vs NS 0.436 at 0.1 mm) |
| The nonlinear estimator finds global minima | **CORRECT** | Local bounded scalar minimisation, empirically validated on n45 (0/1,936 suspects); no global proof |
| Every inner hydraulic call was individually gated | **CORRECT** | Search uses CountingSolver; truth and verifier use CheckedSolver; winner re-verified (`CORRECTIONS.md:24`) |
| SNR: all candidate fits were valid | **CORRECT** | All selected winners passed (max 9.926×10⁻¹⁰); 453 unacceptable losing fits, 2 candidate verification failures, 3 fallbacks retained |
| G-head certifies precision at every magnitude | **CORRECT** | 54/54 at the smallest (0.1 %) magnitude only; larger magnitudes are an approved assumption |
| 75.95× / 184.84× are localisation or estimation speed-ups | **CORRECT** | Matched forward 40-solve ratios only (`CORRECTIONS.md:41`) |
| 90.7× and 140× describe one “reduction speed-up” | **CORRECT** | Different workloads; 90.7× is dominated by truth/matrix hydraulics (J.2) (`CORRECTIONS.md:27–28`) |
| Parent-scale nonlinear search did not complete / “still searching” | **CORRECT** | Withdrawn (24-way, 45-min cap); uncapped sequential 9/9 clean, correct at every rung (`CORRECTIONS.md:29–30`) |
| E5 reproduces E3 at the 0.1 mm endpoint | **PASS** | 153/243 and 197/243 exact/Top-3 after aligning noise mapping (+9) and tie key (+1); original 143/243 only for its protocol (`CORRECTIONS.md:26`) |
| 658.2 s / 137× is the linear runtime | **CORRECT** | 450.1 s / 90.7× sequential rerun; `efig03` superseded (`CORRECTIONS.md:27, 43`) |
| 179 nodes is the minimal exact representation | **CORRECT** | Fixed point of the implemented rules; no minimality proof (S36 D; Phase 9 states Exact is “sufficient”, not “minimal”) |
| Demand states differ spatially | **CORRECT** | One fixed spatial pattern rescaled (σ₂/σ₁ = 2.95×10⁻⁶; total range 5.63×) **[R]** |
| The Parent is a calibrated / field-verified model | **CORRECT** | Representative public-GIS model; not calibrated; no field data (`PROJECT_GUIDE.md:395–399`) |
| The k=4 versus k=10 operating point has been chosen | **CORRECT** | Open, pending Tharun sign-off (`CORRECTIONS.md:50`) |
| The Phase-6 merge delta changes the headline results | **SOURCE NEEDED** | 185 selected summary fields differ (max 0.2385); unverifiable pending sign-off (`CORRECTIONS.md:51`) |
| Earlier packages are unaffected by the SNR tie-key collision | **SOURCE NEEDED** | Scope not analysed; closed by decision D21 (`CORRECTIONS.md:52`) |
| The Phase-1 external-validation gate passed in full | **CORRECT** | Physics passed; the historical-cache reproduction check failed (1.36×10⁻⁷ vs 1e-8) and was preserved |
| A leak raises head | **CORRECT** | A leak raises `h = H_src − H` and lowers `H` (`CORRECTIONS.md:44`); T1 text retained, superseded |
| The Parent nonlinear run was unpinned (manifest flag) | **CORRECT** | `--pin-blas` is a no-op; shell pinning recorded in the override file (`CORRECTIONS.md:40`) |

### L.2 Design, metrics and statistics

| Proposed statement | Verdict | Supported replacement / evidence |
| --- | --- | --- |
| Phase 8 stored 4,218,480 rows from 336 states, nine sites, three strengths, clean + 30 noisy, three arms, five estimators | **PASS** | Shapes and manifest agree (D.1) **[V/R]** |
| Phase 8 reports confidence intervals | **CORRECT** | None in the package; spread by state is in `state_level_metrics.csv` |
| Phase 8 Exact equals Parent for every estimator | **PASS** | Identical unique-location rankings and metrics; NNLS/LASSO raw-record allocations can differ (duplicate non-identifiability) |
| Map is a general degradation / Ridge is better on Map | **CORRECT** | Estimator-dependent: noisy Top-1 gaps −0.533 (Oracle) … +0.059 (Ridge); Ridge improves in 253 of 336 states, worsens in 83 |
| E2 NL−NS isolates linearisation | **CORRECT** | Bundles forward-model fidelity, magnitude treatment and tie rule (C.1); −0.0041 [−0.0247, +0.0123] at 0.1 mm P=9 |
| The Map−Exact −19.34 pp contrast was pre-declared | **CORRECT** | Post-hoc descriptive, 81 cases, three states, nine sites |
| E-series intervals are paired case bootstraps with B=10,000 | **PASS** | `summarize_execution.py:86–105` |
| Wilson intervals account for replicate dependence | **CORRECT** | Pooled trials treated as Bernoulli; descriptive |
| Chain 5th–95th percentile bands are confidence intervals | **CORRECT** | Chain percentiles of pool composition |
| C1 shows new truth sites are harder | **CORRECT** | Inconclusive: L −0.202 [−0.458, +0.008]; NL −0.191 [−0.410, −0.002]; unpaired, Exact vs Parent comparator, 12 vs 9 locations |
| Removed-node leaks are exactly equivalent to boundary leaks | **CORRECT** | Verified on one dead-end node (PN0646); series-interior nodes have two boundary members |
| Nonlinear state diversity was tested | **CORRECT** | Not run; C3 is linear-only |
| Top-1 equals rank-1 coverage for every estimator | **CORRECT** | True for linear; nonlinear differs by ≤0.7 pp in the density grid and can differ more (E.3) **[R]** |
| Top-10 is an informative shortlist on the nine-site pool | **CORRECT** | Saturates; reported only where k<P |
| Distances are geographic | **CORRECT** | Parent pipe-path metres / hops, common to every arm |
| σ = 0.1 mm is a field-device specification | **CORRECT** | Assumed high-precision logger resolution (0.98 Pa) |
| SNR = ‖y_clean‖₂/(σ√12) | **PASS** | Amplitude ratio, not dB; noiseless SNR = ∞ in analysis |
| SNR-grid σ levels are independent draws | **CORRECT** | One scaled retained draw; shared across the six smallest fractions |
| Sensors were chosen to optimise localisation | **CORRECT** | Inherited betweenness + spatial-spread layout |
| Sensor-count results were a pre-declared designed experiment | **CORRECT** | Post-hoc descriptive characterisation, subsets fixed before scoring; the stale claim-row wording is superseded (`CORRECTIONS.md:46`) |
| Accuracy rises monotonically with sensor count | **CORRECT** | 6 vs 9 sensors reverses in point estimates; count and placement confounded |
| All results are reproducible with a fixed seed | **CORRECT** | Dictionary order, keys, profile, noise hash, source hash and environment are needed; nonlinear magnitudes are not bit-deterministic |
| Replicates are independent trials | **CORRECT** | Share clean signals; effective units are state×site |
| Multiple comparisons were corrected | **CORRECT** | No correction exists |
| Density, follow-up, SNR runtimes can be cited | **CORRECT** | Not citable (concurrent, interrupted/resumed) |
| Historical locked-test n = 47,520 per method | **CORRECT** | 42,840 usable of 47,520 planned |
| The historical n45 is the 45-node Map | **CORRECT** | Separate lineage |
| Ten candidate records are ten physical sites | **CORRECT** | Nine sites; C6=C9 at PN0466 |
| Nine candidates were chosen as a design for the 179-node network | **CORRECT** | The count is the map generator’s `--leak-candidate-count` default of 10 (`generate_realistic_map_network.py:2624`; `build_map_reduced_controlled.py:83`; introduced 2026-06-06, commit `cc5695a`), deduplicated to nine sites; a design rationale for the count was not found in the documents inspected here. Hold-fixed-in-Parent-coordinates is the documented comparability decision |
| Nonlinear tie tolerance 1e-9 is relative on the squared objective | **CORRECT** | Absolute in normalised residual ρ, anchored at the block minimum |
| An Exact-network EPANET comparison passed all gates | **CORRECT** | Post-freeze, untracked; 11/12 gates, `epanet_no_warning` false by the zero-datum design |
| P=178 five-linear-method values are supported report claims | **SOURCE NEEDED** | Post-freeze, local; no claim rows (`FINAL_FIGURE_PLAN.md`) |
| The eight-cell CI width reflects state-to-state uncertainty | **CORRECT** | Row-level resampling over 3,300/99,000 cases; no state clustering |
| Three-state hierarchical intervals establish transfer to new states | **CORRECT** | Conditional on the three selected states; C3 adds 40 random states for the linear estimator |
| The eight-cell B=4,000 / seed were pre-specified in the repository | **SOURCE NEEDED** | Recorded in the documentation and code; a prior specification was not found |

## M. Outstanding evidence questions and whether they block drafting

| # | Question | Evidence state | Blocks §3.7 drafting? |
| --- | --- | --- | --- |
| 1 | Frozen Report Plan v1.1, roadmap, D-log, Prism text | NOT FOUND | No for evidence-based prose. Blocks only certification of numbering/wording against the plan |
| 2 | k=4 versus k=10 operating point | Open, pending Tharun | No. §3.7 should define Top-k generally and avoid an operating point |
| 3 | Phase-6 merge delta (185 fields) | Unverifiable, pending sign-off | No for method; blocks quoting merged-run numbers as headlines |
| 4 | Extent of the SNR tie-key collision beyond the SNR grid | Unanalysed, closed by D21 | No; disclose as a limitation |
| 5 | Claim rows for post-freeze work (P=178 five-method shortlist, EPANET-179) | None | Blocks quoting them; does not block §3.7 |
| 6 | Local-only tables and payloads (T1/T2, repaired coverage table, SNR payloads) | Present locally, not in Git | No; blocks any “reproducible from a clone” statement for those items unless force-added or backed up (D13) |
| 7 | Prior specification of the eight-cell bootstrap constants | Only documentation and code | No; label as implementation constants |
| 8 | 32.3 % versus 32.45 % historical k=1 coverage | Different tie orders (S35 F5/G); not re-derived | No; state which ordering a number uses |
| 9 | Effect of 3-cluster hierarchy on interval width | Not studied | No; keep “conditional on the three states” wording |
| 10 | Whether C1’s Exact-vs-Parent comparator is acceptable to the author | Design is documented | No; disclose the truth-network difference |
| 11 | Design rationale for the nine-site candidate set | Count traced to the generator default (code and commit); no design rationale found | No; do not claim one |
| 12 | Phase 0 grouped-bootstrap resampling unit | `bootstrap_ci` helper only; unit not traced | No; historical context |

### Can §3.7 be drafted without new simulations?

**Yes.** No missing computation prevents an accurate §3.7. The minimum information needed for accurate report prose is: (1) the experimental-family matrix (B) with the verified denominators in D.10; (2) the six metric definitions and the seeded-point versus stored-rank distinction (E.0–E.3); (3) the tie/failure retention rules (F); (4) the four headline statistical procedures with their unit, B and seed, and the dependence/multiplicity/descriptive-only caveats (H); (5) the five-residual taxonomy and the gate matrix with the preserved failed gates (I); (6) the three timing workloads and their boundaries (J); (7) the post-hoc/pre-declared labels (A.2, K.3); (8) the correction verdicts in L. Items that require user decisions rather than computation: whether to create claim rows for post-freeze material, which ordering (original vs repaired) supplies any historical coverage figure, and whether sign-off items (1–3) will be resolved before submission.

## Read-only verification receipt

- Branch, HEAD and `git status` recorded at entry; the only file created by this audit is `P4P_S37_SOURCE_AUDIT.md` (plus scratch files outside the repository). No tracked file changed; no commit, push, branch change, test run, simulation, estimator run, bootstrap run or figure build was performed.
- Opened read-only: `.npy` headers of the four Phase 8 arrays; CSV/JSON/JSONL tables and manifests cited above; the density slice table (point versus rank-1 comparison); `state_index.csv` and the experimental demand time series (rank structure, state ranks); `trial_rows.csv` of the follow-up (boundary sizes, H4 eligibility); eight-cell paired tables (`n_paired_cases`); historical `failures.csv`/`states.csv`/`trials.csv.gz` (planned versus usable); timing JSON/CSV (ratio arithmetic). All such outputs are tagged **[R]**.
- SHA-256 and pin equality were checked for `STAGE1_PREDECLARATION.md`, the density pre-declaration and its two addenda, and the follow-up pre-declaration; the recorded `code_commit` values were confirmed to be ancestors of HEAD.
- Prior audits S34–S36 were consulted for anchors and are labelled **[C]** wherever their lines were not re-read. Their mathematical statements about estimator internals (S35) are carried forward, not re-derived.
- Not done: no independent replay of the 1.69 million SNR candidate records, no full-array census of stored rank orders, no re-execution of any gate, no check of the Prism manuscript or frozen Report Plan (not available), no external-literature lookup.
- Git warned that the user’s global ignore file is inaccessible; ignored-file completeness is not certified.
