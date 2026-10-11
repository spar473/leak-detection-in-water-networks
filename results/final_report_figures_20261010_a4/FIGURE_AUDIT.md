# Figure audit — final report, 10 October 2026

> **Revision 10 Oct (A4 suite):** the selection and findings below are unchanged. All main-text figures plus fig06 and sfig07 were then re-rendered under the A4 LaTeX / FIGURE_GUIDE profile into `results/final_report_figures_20261010_a4/`. Where this audit says fig04–fig08 are "reused", the report now uses the A4 re-renders, whose plotted values are identical to the 29 Sep sources. See `FINAL_FIGURE_PLAN.md` § A4 profile and `FIGURE_QA.md`.


Package: `results/final_report_figures_20261010_v3/`. This was a read-only audit of the P4P repository on Kevin's PC (`C:\Users\User\Documents\P4P`). Files were read by staging copies into an isolated workspace. Nothing in the repository was modified, committed or pushed. No experiment, hydraulic solve, estimator fit or bootstrap was run.

## 1. Repository state at audit time

| Item | Value | How established |
|---|---|---|
| Active branch | `s2-research-final` | `.git/HEAD` |
| HEAD | `3005cb4f900dd47ac9c7c9f16340a203a2f5b454` ("Few docs update for the report writing") | `refs/heads/s2-research-final`, `COMMIT_EDITMSG` |
| Remote tracking | `origin/s2-research-final` = `3005cb4…` (same at last fetch, 2026-10-10 03:14 NZDT) | `refs/remotes/…`, `FETCH_HEAD` |
| Stash | `refs/stash` present (`bbbeefb…`) | `packed-refs` |
| Working tree | **Estimated, not a live `git status`.** There was no shell access to your PC, so I compared the Git index (6,124 tracked paths, sizes and mtimes) with directory listings. `docs/` and `scripts/`: no modified tracked files. **Untracked:** `scripts/visual_reports/build_legacy_poster_package.py`, `final_report_poster.py`, `legacy_poster_package/` (8 files); `results/final/report_poster_figures_20261007/` and `_v2/`; `results/final_report_figures_20261007_v1/`; `.tmp/figure_review_20261007/` and related helpers. `report_support_20260928` tracks only its PDFs (PNG/SVG/JSON/CSV are untracked or ignored). | dulwich index parse vs `device_list_dir` |

Please run `git status --short --branch` yourself before committing. I could not run it from here.

## 2. Authorities read

- **Repository:** `AGENTS.md`, `docs/REPOSITORY_MAINTENANCE.md`, `docs/CORRECTIONS.md`, `docs/PROJECT_GUIDE.md`, `docs/FIGURE_GUIDE.md` (in full), `results/README.md`. Also the package READMEs and manifests listed in §3. `REPRODUCTION.md`, `VALIDATION_CONTRACTS.md` and `RESEARCH_LOG.md` were staged and consulted for specific facts only.
- **Report plan:** I could not find any file named "Frozen Report Plan v1.1" or any `final_report_working.tex`. The repository's only `.tex` manuscripts are the mid-year ones. Since 2026-10-05 the report has been drafted in Word / Claude Doc. I therefore used:
  - `A_PLUS_REPORT_ROADMAP.md` v2026-10-04b (six chapters, page budget, D19 and the "NOT allowed" rules);
  - `report_kit/control_matrices.md` §3 (figure register);
  - the Claude Doc working draft "ENGSCI 700 Project #70 — Final Report (working draft)", Report tab, read-only. It places Figures 1–7 as fig01, fig02, fig05, fig04, fig07, fig08 and fig09.

  Project memory notes that the structure was being reworked on 2026-10-09. **Check the placement map against your current draft.**
- **Rubric:** the 2026 P4P Final Report Rubric (via the roadmap §1 mapping). D + E = 55%.
- **Poster:** Canva "P4P Poster" (`DAHW51p_RD0`), read via its thumbnail and text. It uses the historical-45 shortlist dot strip (32.4% Top-1), the historical candidate-pool panels, the historical EPANET parity plot and a "770 nodes / 45 nodes, simplified approximate network" pair.

## 3. Inventory of existing figure packages

| Package | Status | Contents | Verdict |
|---|---|---|---|
| A. `results/report_support_20260928/figures/paper/` (29 Sep; generator `scripts/representation_study/candidate_density/report_paper_figures.py`) | PDFs tracked; approved paper suite (FIGURE_GUIDE) | fig01, 02, 04–09, sfig01–06; caption JSON and source CSV each | **Foundation.** fig04, fig05, fig06, fig07, fig08 and sfig01–06 reused unchanged. fig01, fig02 and fig09 refined (see §4). |
| B. `results/workstreams/point_vs_set_estimation_synthesis_figures_v1/` | Tracked | dfig01–09, paper fig01–07, presentation set; n45 only | Historical n45 point-vs-set. dfig01 has the k=4 / k=10 inconsistency. Superseded for the report by sfig07, which shows the whole curve with the pre-declared k = 1/3/5/10 marked. |
| C. `results/representation/` (`publication_20260912`, `e5_rungs_clean_20260921`, …) | Tracked | pfig01–06, efig01–06, staircase | Mechanism figures are fine for the appendix but P=9 closed world only. `efig03`/`efig04` (both packages) and `pfig06` are superseded or withdrawn. |
| D. Candidate density, sensor count, SNR (`figures_reviewed/`, `review_v2/figures/`, `sensor_count/figures/`, `snr_…_v2/06_figures_v3/`) | Tracked | F_dens, F_dist, F_map, F_partition, F_topk, F_zone, F_sensor_*, F_snr … | Already distilled into package A. `06_figures/` and `06_figures_v2/` superseded. `F_snr_collapse` excluded (X-024). |
| E. Mid-year `conference_series_complete/`, poster | Tracked; Canva | 27 conference figures; poster | Style precedent only (FIGURE_GUIDE). Several conference values are transcribed and not reconciled. |
| F. `results/final/report_poster_figures_20261007_v2/` (7 Oct) | **Untracked** | Report and poster rebuilds of fig01/02/04/05/07/08/09, sfig01/02/04/05/06, poster01/02; colour-blind QA sheets | Not adopted for the report. fig02 draws exact zeros at a 1e-21 m "display floor". fig09 n-labels collide with error bars. fig05 is marked `partial`. fig08 is 199 mm tall. poster01/02 are usable for the poster. |
| G. `results/final_report_figures_20261007_v1/` (7–8 Oct; `build_legacy_poster_package.py`) | **Untracked** | network_45/179, epanet_validation_45/179, shortlist_coverage_45/179, candidate_pool_45/179; report and poster exports; **three new computations** | Its retained data were the basis for sfig07 (all 80 Top-k and burden values reproduced exactly). The dot-strip figures are superseded. The EPANET-179 and P178 five-method computations post-date the 1 Oct freeze (see §5). |

## 4. Problems found in existing figures

1. **fig01 (A): symbol semantics inverted.** Sensors are coral squares and truths are azure circles, the reverse of FIGURE_GUIDE (sensor = Azure square, truth = Coral). Pipes are drawn as straight endpoint chords, not GIS polylines. The staircase legend sits on the data. → Rebuilt as v3.
2. **fig02 (A): no approximate-reduction comparison.** The brief asks for Map distortion beside exactness. Self-comparisons (the 179 rung against itself, Parent against Parent) are drawn as "0" on a broken log axis. → v3 adds Map-reduced over the same 336 states and the third, matched forward-solve workload (labelled separately), and omits the trivial self-comparisons.
3. **fig09 (A): the tick label "12 (designed)"** contradicts CORRECTIONS 2026-10-04 (inherited reference layout). → v3 label fix; plotted values byte-identical.
4. **Draft captions do not match the exported figures** (Claude Doc report tab):
   - Figure 2 calls panel (b) "per-trial runtime", but the linear series is a full 1,728-trial sweep.
   - Figure 3 calls the shaded bands "5th–95th percentiles of 50 random chains". In fig05 the shading is tie and CI bands, the chain percentiles are the marker bars, and chance 1/P is not drawn.
   - Figure 5 claims "95% hierarchical bootstrap CI". fig07 is a bare ECDF; its CIs are in `magnitude_tables.csv`.
   - Figure 7 says it shows "the share of trials with an on-sensor truth". It does not; those shares belong in the caption text.

   Corrected captions are in `FIGURE_CAPTIONS.md`.
5. **7 Oct shortlist dot strips (G) and the poster:** LASSO and NNLS/BVLS Top-k for k beyond the active support (median 3 nodes) include **seeded tie-fill among zero coefficients**, which is not a legitimate ranking. Historical Top-10: LASSO 38.8% retained vs 27.7% on support only; NNLS 40.5% vs 26.2%. P=178 k=10: 80 hits retained vs 76 on support. → sfig07 plots support-only shortlists.
6. **32.3% vs 32.4% nearest-signature Top-1 (historical n45).** 0.3229 is `point_vs_set_estimation_v1/.../coverage_burden_curve.csv` (the analysis-package ordering, cited in PROJECT_GUIDE). 0.3245 (13,900/42,840) is `repair_comparison_metrics.csv` and `repair_headline_claims.csv` (the pre-declared claim table), and the 7 Oct common-seed order (seed 20260917). sfig07 and the poster use **32.4%**. Quote it with that source. Don't mix in 32.3% unless you label which ordering it uses.
7. **dfig01 k=4 vs k=10.** Neither is a pre-declared headline (claims anchor at k=5 and k=10). sfig07 shows the whole k=1–10 curve with k = 1/3/5/10 (the declared sweep) marked, and does not single out k=4. The decision still belongs to you and Tharun for the joint n45 work.
8. **Poster "45 nodes, 61 pipes — simplified approximate network" next to the 770 Parent.** Both the historical n45 benchmark and the controlled `map_reduced` arm have 45 nodes and 61 pipes. Confirm which graphic the poster uses. If it is the historical `network_45`, it must not be described as a simplification of the 770-node Parent.
9. **sfig01 (A)** still uses the pre-v3 coral-sensor mapping. It is appendix-only, but inconsistent with v3 fig01.
10. **Grayscale (A, fig07):** the linear and nonlinear "correct" curves are both solid, separated only by navy vs blue, which is weak in grayscale. Acceptable because the legend and the n's differ, but a dash on one series would be better in a future rebuild.

## 5. Evidence-status flags

- **Post-freeze computations (7 Oct, package G):** (i) the P=178 five-method evaluation (1,215 new Ridge/LASSO/NNLS/oracle fits on retained observations); (ii) the EPANET comparison on the Exact-179 network, whose no-warning gate fails (warning code 6 retained). Neither appears in the claim table, and the roadmap says nothing new runs after 2026-10-01. sfig07 uses (i) only as **post-hoc descriptive appendix evidence**. (ii) is not used. Citing either in the main text needs your decision and new claim-table rows.
- **Frozen-plan conflict for F3:** roadmap §5 (4.1) lists "NNLS/Ridge/LASSO in the main text" under **NOT allowed**, and D19 keeps the coverage–burden figure in App. D. That is why the method comparison is placed in Appendix D (see `FINAL_FIGURE_PLAN.md` for the promotion option).
- **Nonlinear in the method comparison:** a legitimate match exists. The SNR-grid nonlinear rows at σ = 0.1 mm and headline magnitudes are the same 243 observations: case and replicate identical, all 243 noise SHA-256 values identical, and the nearest-signature seeded Top-1/3/5/10 in the SNR grid equals the five-method nearest signature exactly. Nonlinear is plotted at k = 1/3/5/10 with tie intervals. It has no burden curve because the shortlist identities are not retained. No historical nonlinear experiment exists.
- **12-sensor layout:** the brief calls it "a designed placement". The binding register (2026-10-04) says *inherited reference layout*. The captions use the register wording.
