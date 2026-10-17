# P4P Branch State Audit

**Audit date:** 2026-08-13
**Remote:** `https://github.com/tpil529/P4P.git`
**Purpose:** establish the factual foundation for a whole-repository cleanup —
what each branch contains, what is unique to it, what is already absorbed
elsewhere, and which branch is authoritative for which concern.

This document is an inventory, not a decision. No branch is deleted, merged, or
rewritten on the strength of it.

---

## 1. Branch inventory at a glance

| Branch | Tip | Date | Author | Commits | Tracked files | Ahead of `main` | Behind `main` | Merged into |
|---|---|---|---|---:|---:|---:|---:|---|
| `main` | `bcc0ca1` | 2026-07-10 | kevinnnpark | 73 | 2,078 | — | — | — |
| `kevin-test` | `ec21aed` | 2026-08-11 | Sooyoung Park | 98 | 4,493 | 25 | 0 | nothing |
| `Regression` | `4ec64ef` | 2026-07-30 | tpil529 | 95 | 3,792 | 22 | 0 | nothing |
| `Cleaned` | `bd946c7` | 2026-07-22 | tpil529 | 51 | 1,063 | 2 | 24 | **`Regression`** |
| `codex/adaptive-ml-pipeline-v2` | `7ffe995` | 2026-07-22 | tpil529 | 53 | 1,178 | 4 | 24 | **nothing** |

All five local branches are in sync with their `origin/` counterparts. The
working tree is clean. `.git` is ~1.5 GB; the working tree is large enough that
a recursive size scan times out (heavy tracked evidence + LFS + ignored local
archives).

There is one stash: `4c6ec5e` — `On codex/adaptive-ml-pipeline-v2: !!GitHub_Desktop<codex/adaptive-ml-pipeline-v2>`,
sitting on `0cdc31a`. It is untriaged.

### Ancestry

```
c990343  (common root of the two lineages: "Add reproducible leak-localisation research benchmarks")
   │
   ├── LINEAGE A ─ Cleaned ──────────────────────── bd946c7   ─┐  (fully absorbed)
   │                                                           │
   ├── LINEAGE A ─ codex/adaptive-ml-pipeline-v2 ── 7ffe995    │  (NOT absorbed anywhere)
   │                                                           │
   └── LINEAGE B ─ …  ── bcc0ca1 (main) ── 901bb41 ──┬─ 8b835d8 ┘ ── 53b93a0 ── 4ec64ef  (Regression)
                                                     │
                                                     └── 0201e70 … ── ec21aed            (kevin-test)
```

Key ancestry facts:

- `main` is a **strict ancestor** of both `kevin-test` and `Regression`. Either
  can fast-forward `main`; neither needs a merge commit to update it.
- `kevin-test` and `Regression` **genuinely diverged** at `901bb41`
  (2026-07-22). 8 commits are unique to `kevin-test`, 5 to `Regression`.
- `Cleaned`'s tip `bd946c7` **is an ancestor of** `Regression`. `Cleaned`
  carries nothing that `Regression` lacks.
- `codex/adaptive-ml-pipeline-v2` is an ancestor of **nothing**. Its four
  commits and its unique modules exist only there.

---

## 2. `kevin-test` — the research head (most up to date scientifically)

**Tip:** `ec21aed` "Add solver-placement generalisation pilot evidence", 2026-08-11.

### What it is

The active research branch. It carries the full current documentation system,
the complete frozen-evidence tree, the full test suite, and the two most recent
pilots — none of which exist on any other branch.

### Model / method status

- **Forward model:** steady-state, demand-driven, Hazen-Williams; node `0` fixed
  source and demand-compensation node; finite-difference Jacobian around one
  baseline state. No pumps, valves, tanks, PDD, multiple sources, transients, or
  controls. Implementation authority is `forward-model-refined/core/`.
- **Inverse solvers present** (`inverse-model/solvers/`): `ols`, `ridge`,
  `lasso`, `elastic_net`, `nnls`, `positive_ridge`, plus `base`. Also
  `inverse-model/metrics/ambiguity.py` and `inverse-model/refinement.py`.
  Research-side solvers (TSVD, Graph Positive Ridge, nearest-signature matcher,
  staged/pilot solvers) live under `scripts/research_pipeline/`.
- **Documented method surface** additionally covers regional/effective-network
  refinement, nonlinear hydraulic shortlist refinement, stacked reranking, and
  the amplitude-adjusted nearest-signature matcher.

### Evidence packages present

`results/next_phase/`: `evaluation_protocol_20260711`,
`evaluation_protocol_20260711_py312_audit`, `external_hydraulic_validation_v1`
(+ `_ambiguity`, `_inverse`, `_leak_sensitivity`), `hydraulic_numerical_stability_v1`,
`cross_seed_generalisation_v1`, `graph_structured_inverse_v1`,
`phase1_publication_figures`, `phase2_publication_figures`, **plus three
kevin-test-only packages**: `node_sensor_density_scaling_v1`,
`node_sensor_density_scaling_v1_pilot`,
`node_sensor_density_scaling_v1_large_scale_intervention_probe`.

`results/workstreams/`: `numerically_verified_topology_prior_replication_v1`
(LFS-backed), `epanet_large_network_closure_v1`, `epanet_large_network_closure_v2`,
`epanet_datum_and_fragility_validation_v1`.

`results/current/`: canonical benchmark, plus the two newest pilots —
`sensor_placement_rejection_pilot_v2/` and
`solver_placement_generalisation_pilot_v1/`.

### Current research position (as recorded in `docs/RESEARCH_LOG.md`)

- **2026-08-02 — sensor-placement rejection pilot v2 (n45/12): nothing passed.**
  Both coherence objectives (`min_max_coherence`, `min_mean_coherence`) sit at
  the 0th percentile of a 30-layout random ensemble on within-2-hop and are
  rejected. `d_optimal` selected *exactly* the existing `greedy_condition`
  layout on that network/state set, so log-det was a re-derivation, not a new
  design. The deployed 12-sensor layout sits at the 93rd percentile of random.
  The planned full `[10,12,15,20] × {n45,n60}` sweep is **not authorised**.
- **2026-08-10 — solver–placement generalisation pilot v1 (n45/12 + n60/12):
  the solver main effect replicates.** Within-two-hop success `+0.209`
  `[+0.169, +0.241]` on n45 and `+0.209` `[+0.138, +0.282]` on n60; adverse tail
  `-4.0` and `-5.67` hops. No layout favours NNLS. The `nearest_competitor ×
  solver` interaction replicates (`+0.220`, `+0.157`); `current_reference ×
  solver` does not and flips sign. `greedy_condition` is a trade-off, not a win
  (p90 safeguard unmet on both networks). Both datasets landed exactly on the
  10-of-12 locked-test feasibility floor. Protocol was checksum-frozen and the
  runner verifies `PREREGISTRATION.sha256` before generating state.
  **Verdicts carry a "threshold rule not yet ratified" label** pending
  `THRESHOLD_RATIFICATION.md` sign-off; estimates and intervals do not.
- **Live research axis is now the solver**, not sensor placement — specifically
  the amplitude-adjusted nearest-signature matcher and its coupling to the
  separation objective. That coupling is the only replicated interaction in the
  evidence base.

### Standing invalidations and non-claims carried on this branch

- Phase 4 Graph Positive Ridge conclusions were **numerically invalidated**
  (2026-07-18): the bounded solver did not satisfy its objective/KKT contract.
  Only the corrected replication under
  `results/workstreams/numerically_verified_topology_prior_replication_v1/` is
  authoritative, and its Gate 3 verdict is **"No Defensible Graph-Prior Benefit"**.
- Phase 3 cross-seed: only 12/25 networks completed; **all n100/n150 sensitivity
  generations failed** → full-family generalisation is a no-go.
- EPANET full-family closure: clean n150 NNLS Top-1 reaches 0.981 as an
  exact-matrix noiseless ceiling, then collapses to 0.078 under 0.1 mm
  independent noise and 0.060 under noise+drift. `1e-8 m` perturbations still
  degrade Top-1 at every size.
- All 2,150 EPANET full-family solve rows retained warning code 6 (negative
  pressure at ≥1 positive-demand node).
- Known open defect: `research_analysis.solve_nnls_batch` guards only the
  max-iteration `RuntimeError`, not `LinAlgError` from a singular active set in
  `scipy.optimize.nnls`. `tests/test_phase1e_integration_writes_exact_inventory`
  fails on this root cause and was deliberately left untouched (frozen-evidence
  path). The pilots use their own guarded wrapper.

### Documentation set

`docs/COMPLETE_DOCUMENTATION.md` (3,978 lines — the comprehensive reference,
audited 2026-07-22, with a module-level deep dive added 2026-08-09),
`PROJECT_GUIDE.md` (385), `RESEARCH_LOG.md` (1,046), `REPRODUCTION.md` (471),
`VALIDATION_CONTRACTS.md` (111), `REPOSITORY_MAINTENANCE.md` (159), plus
`docs/archive/` including `docs/archive/frozen_validation/` (the frozen
protocol/closeout authorities) and `docs/node_sensor_leak_scaling_v1/` and
`docs/reports/`.

### Infrastructure

- 108 files under `scripts/`, 52 under `tests/`.
- `.gitattributes` with Git LFS on the topology-prior workstream
  (`*.npz`, `*.csv`, `*.csv.gz`, `*.svg`) and `-text` on the rest of that tree.
- One CI workflow, `.github/workflows/ci.yml`, with `lfs: true` checkout,
  `requirements-external-validation.lock.txt` + `requirements-dev.txt`, pytest,
  compileall, focused ruff, focused pyright.
- Root has **no Python source files** (deliberate — see `PROJECT_GUIDE.md`).
  `AGENTS.md` at root is an intentional discovery shim.
- Report assets under `mid-year-report/` (LaTeX source, `figure_work/`,
  `figures/conference_series_complete/` with ~30 PDFs, `candidates_v3/`,
  38 PNGs) and the revised report nested at
  `mid-year-report/mid-year-report-revised/`.

### What `kevin-test` is missing

**The entire `Cleaned`-derived controlled/defensible workflow.** Verified absent:

- `scripts/run_defensible_inverse_workflow.py`
- `scripts/generate_core_dataset.py`
- `scripts/compare_lasso_ridge_classification.py`
- `scripts/benchmarks/run_rank_sweep_40node_networks.py`
- `scripts/diagnostics/analyze_sensitivity_correlation.py`
- `tests/test_defensible_workflow_regressions.py`

It also lacks `docs/REGRESSION_OVERVIEW.md` and the CI LFS/optional-v1-test fix.

---

## 3. `Regression` — the integrated foundation (most complete codebase)

**Tip:** `4ec64ef` "huh" (message is `huh` / body `real person push`; content is
the 409-line `docs/REGRESSION_OVERVIEW.md` + README edit), 2026-07-30.

### What it is

A **real two-parent merge** (`8b835d8`) of `Cleaned@bd946c7` and
`kevin-test@901bb41`, plus a CI/evidence fix and an orientation document. It is
the only branch that holds both research lineages simultaneously.

### What the merge brought in from each side

| Source | Retained content |
|---|---|
| `Cleaned` | Controlled direct-nodal generation; scenario-level validation; unconstrained OLS; validation-selected LASSO/Ridge; fixed-support NNLS refinement; lambda/L-curve reports; sensor/rank/correlation diagnostics; focused regression tests. |
| `kevin-test` (@`901bb41`) | Canonical forward/inverse implementation; current datasets; Phase 0–4 protocols and evidence; corrected topology-prior replication; EPANET closure workstreams; test suite; documentation structure. |
| Integration work | Experimental entry points moved under `scripts/`; documentation histories resolved; frozen evidence preserved; repository root kept free of Python source; CI handling for Git LFS and optional EPANET v1 evidence. |

### Model / method status

Same forward model and solver set as `kevin-test`, **plus** the defensible
controlled workflow. `docs/REGRESSION_OVERVIEW.md` documents the full method
table: OLS/pseudoinverse, Ridge, LASSO, Elastic Net, NNLS, Positive Ridge /
Positive Elastic Net, TSVD, regional/effective-network refinement, nonlinear
hydraulic shortlist refinement, Graph Positive Ridge (historical, invalidated),
stacked reranker (experimental, kept out of frozen linear claims).

Notable: **solver metadata now records objective, regularisation value,
constraint mode, backend status, residual diagnostics, and whether
non-negativity is a true constraint or post-processing** — so clipped
OLS/Ridge/LASSO results can no longer be described as constrained optimisation.

### Unique content vs `kevin-test`

- `docs/REGRESSION_OVERVIEW.md` — the single best cross-branch orientation and
  handover document in the repo. Sections cover the modelling contract, method
  table, the controlled workflow, sensor/rank/ambiguity studies, the metric
  hierarchy, scientific regression controls, a dated research-progression table
  with retained conclusions, the data/evidence map, maintained entry points,
  software regression coverage, interpretation limits, and safe next work.
- The five `Cleaned`-derived scripts and `tests/test_defensible_workflow_regressions.py`,
  which asserts: (1) OLS stays genuinely unconstrained, (2) fixed-support
  non-negative fitting uses the NNLS boundary solution, (3) source node excluded
  from eligible sensors, (4) extreme sensitivity columns rejected, (5) requested
  zero noise is exactly zero.
- CI fix `53b93a0`: LFS evidence downloaded before tests; two EPANET v1
  assertions made conditional because `output_hashes.json`,
  `baseline_status.csv`, and `case_results.csv` were **never committed in any
  merged ref**. No replacement evidence was fabricated.
- `mid-year-report-revised/` at repository root (kevin-test nests it under
  `mid-year-report/`).

### Verified state at integration

A fresh LFS-smudged checkout of `53b93a0` produced **`255 passed, 2 skipped, 0 failed`**.
The exact CI compileall, focused ruff, and focused pyright steps also passed.
**Repo-wide ruff still had 421 inherited findings** outside the focused
maintained surface — a maintenance backlog, explicitly not a model-validation
result.

### What `Regression` is missing

Everything `kevin-test` added after `901bb41` (8 commits):

- `0201e70` mid-year report assets
- `3d79d1b` GitHub CI update
- `01069df` node-sensor density scaling evidence + large-scale probe
- `f7095f7` / `2d0c186` presentation / conference figures
- `b4f8cad` sensor-placement rejection pilot v2 evidence
- `ffb4238` `COMPLETE_DOCUMENTATION.md` update
- `ec21aed` solver-placement generalisation pilot evidence

Concretely absent: `results/next_phase/node_sensor_density_scaling_v1*`,
`results/current/sensor_placement_rejection_pilot_v2/`,
`results/current/solver_placement_generalisation_pilot_v1/`,
`docs/node_sensor_leak_scaling_v1/`, and the pilot code/tests
(`scripts/research_pipeline/pilot_*.py`, `scripts/benchmarks/run_rejection_pilot.py`,
`scripts/benchmarks/run_solver_placement_pilot.py`,
`scripts/benchmarks/write_*_pilot_report.py`,
`scripts/run_node_sensor_density_scaling*.py`,
`scripts/probe_large_scale_intervention.py`,
`scripts/visual_reports/create_rejection_pilot_figures.py`,
`tests/pilot_fixtures.py`, `tests/test_pilot_methods.py`,
`tests/test_solver_placement_pilot.py`, `tests/test_sensor_placement_fairness.py`,
`tests/test_model_mismatch_separation.py`).

Overall `Regression → kevin-test` diff: **738 files changed**, dominated by
`results/next_phase` (532 paths) and `mid-year-report/figures` (77 paths).

---

## 4. `main` — stale integration branch

**Tip:** `bcc0ca1` "Merge integrated kevin-test and Cleaned work", 2026-07-10.

- A **strict ancestor** of both `kevin-test` and `Regression`; 25 and 22 commits
  behind respectively. Nothing on `main` is unique.
- Structurally it is the **older layout**: Python source at repository root
  (`network_generator.py`, `generate_core_dataset.py`,
  `compare_lasso_ridge_classification.py`, `analyze_sensitivity_correlation.py`,
  `plot_lambda_sweep.py`, `run_sensor_count_sweep.py`,
  `run_real_life_ridge_pipeline.py`, `export_network_topology_svg.py`,
  `project_paths.py`), plus `EXPERIMENT_LOG.md`, `NETWORK_GENERATION_GUIDE.md`,
  `misc/`, `pyrightconfig.json`.
- Documentation is the **superseded split set**: `CURRENT_STATUS.md` (dated
  **2026-06-30**), `METHOD.md`, `LIMITATIONS.md`, `RUNBOOK.md`,
  `EXPERIMENT_DESIGN.md`, `RESULTS_SUMMARY.md`, `RESULT_SCHEMAS.md`,
  `SUPERVISOR_MEETING_READOUT.md`. No `PROJECT_GUIDE.md`,
  `VALIDATION_CONTRACTS.md`, `REPRODUCTION.md`, `RESEARCH_LOG.md`, or
  `REGRESSION_OVERVIEW.md`.
- **No `results/next_phase/` and no `results/workstreams/`** — none of the
  Phase 0–4 or EPANET/topology-prior frozen evidence is on `main`.
- **No `.gitattributes`** → no LFS configuration.
- Two CI workflows (`ci.yml` **and** `tests.yml`); `ci.yml` has no LFS checkout
  and installs `requirements-lock.txt`.
- Solver set matches `kevin-test` (elastic net, nnls, positive ridge, ambiguity
  metrics all present). 55 files under `scripts/`, 26 under `tests/`.

**Headline numbers still quoted on `main`** (from the 2026-06-30
`CURRENT_STATUS.md`, canonical 1,800-case benchmark, candidate-constrained):
Ridge 49.4% Top-1 / 77.6% Top-3 / 34.1% exact set / 2.24 mean graph edges; OLS
47.2/70.7/29.8/2.60; Elastic Net 47.6/75.9/26.7/3.30; LASSO 43.1/66.6/23.6/3.38.
Unrestricted all-node Ridge is far weaker: 25.3% Top-1, 46.6% Top-3, 4.01 edges.
Nonlinear refinement benchmark (360 cases): Ridge 58.3% Top-1 → linear
refinement 83.1% → nonlinear refinement 83.6%, exact set 39.7% → 62.5% → 66.1%.
These remain valid for the canonical n45/12 benchmark and are reproduced on the
newer branches, but `main` presents them without the later invalidations,
Phase 3 failures, or EPANET fragility findings.

**Cleanup implication:** `main` is currently the least informative branch and
the one a newcomer would land on first. It can fast-forward to either
`kevin-test` or `Regression` with no merge conflict.

---

## 5. `Cleaned` — fully absorbed, safe to retire

**Tip:** `bd946c7` "Fix defensible inverse workflow validation", 2026-07-22.

- Branched from the common root `c990343`; **24 commits behind `main`**, 2 ahead.
- **Its tip is an ancestor of `Regression`** — every commit and every unique file
  it holds is already in `Regression` (relocated under `scripts/` and
  `tests/`).
- Smallest tree (1,063 files). Old layout: Python at root
  (`run_defensible_inverse_workflow.py`, `run_rank_sweep_40node_networks.py`,
  `plot_lasso_ridge_ls_reconstruction.py`,
  `test_ridge_lasso_correlation_hypothesis.py`, etc.).
- **Reduced solver set** relative to the other branches: no `elastic_net.py`, no
  `nnls.py`, no `positive_ridge.py`, no `inverse-model/metrics/ambiguity.py`.
  It also drops the three `inverse-model/notebooks/*.ipynb`.
- Docs are the older flat set; `CURRENT_STATUS.md` is the same 2026-06-30
  snapshot as `main`.
- Second-to-last commit `ca21d24` "Ignore regenerable research artifacts"
  changed `.gitignore` policy — worth reading before any ignore-rule
  consolidation.

**Cleanup implication:** nothing to salvage. Tag it (e.g. `archive/cleaned-final`)
and delete the branch, or leave it as a read-only historical ref.

---

## 6. `codex/adaptive-ml-pipeline-v2` — unmerged, contains unique work

**Tip:** `7ffe995` "Document cross-branch validation and graph-prior findings", 2026-07-22.

**This is the only branch with content that exists nowhere else and has never
been merged.** Verified: not an ancestor of `main`, `kevin-test`, `Regression`,
or `Cleaned`.

- Branched from the same root `c990343` as `Cleaned`; 24 commits behind `main`,
  4 ahead. 1,178 files. Old root-Python layout.
- Four commits: `7979b9f` adaptive staged leak localisation pipeline,
  `0cdc31a` graph-aware leak inspection zones, `5b25d15` linear robustness
  benchmark + artifact tidy, `7ffe995` cross-branch validation and graph-prior
  findings.

### Unique modules (absent from `kevin-test` and `Regression`)

```
scripts/research_pipeline/adaptive_shortlist.py
scripts/research_pipeline/graph_aware_zones.py
scripts/research_pipeline/staged_reranker.py
scripts/research_pipeline/shortlist_recall.py
scripts/research_pipeline/linear_limitations.py
scripts/run_adaptive_shortlist_benchmark.py
scripts/run_adaptive_shortlist_holdout.py
scripts/run_graph_aware_zone_evaluation.py
scripts/run_leak_count_model_comparison.py
scripts/run_linear_limitations_benchmark.py
scripts/run_shortlist_recall_analysis.py
tests/test_adaptive_shortlist.py
tests/test_graph_aware_zones.py
tests/test_linear_limitations.py
tests/test_shortlist_recall.py
tests/test_staged_reranker.py
docs/ML_PIPELINE_RESEARCH_PLAN.md
docs/GRAPH_AWARE_ZONE_RESULTS.md
docs/reports/Mid-Year_Technical_Report.docx
.codex_review_midyear/   (unpacked .docx media — review scratch, not evidence)
```

### Model status on this branch

- **Graph-aware inspection zones (frozen policy, evaluated on 600 unseen cases,
  seeds 17001–17010):** affinity = 0.60 hydraulic (|cosine| of sensor-sensitivity
  signatures) + 0.25 topological (hop distance) + 0.15 geographic; same zone
  requires ≤2 graph hops and affinity ≥0.70. Thresholds calibrated on seeds
  11001–11006. Results: **all true leaks contained in returned zones 96.33%**;
  ≥1 true leak 98.67%; mean 5.04 zones / 9.03 candidate nodes; median 4 nodes
  inspected before all true leaks reached (p90 = 8); all-in-first-zone 50.00%,
  first-two 80.33%, first-three 87.83%; exact node/pair prediction 43.50%.
  Weakest subgroup: two simultaneous leaks at 1% noise, 92% coverage.
- **ML pipeline plan (`ML_PIPELINE_RESEARCH_PLAN.md`, 300 lines):** a
  literature-grounded plan for the leak-**count** problem (1 vs 2 leaks).
  Diagnosis: a 30-case stacker lifts exact support recovery 30% → 50% but
  predicts one leak for 12 of 15 two-leak cases; the count threshold came from
  only 12 calibration cases; true nodes were in the 8-node shortlist in 25/30
  test cases, so failures occur both before and after candidate generation.
  Methods selected for the first count experiment: regularised logistic
  (baseline), shrinkage LDA, distance-weighted k-NN, random forest, nonlinear
  BIC-style rule. SVM deferred (nested probability calibration); NN/GNN deferred
  (36 training cases). Seed-grouped splits mandatory. Cites
  Ferrandez-Gamot 2015, Quiñones-Grueiro 2018, Soldevila 2017, Pérez-Pérez 2023,
  Steffelbauer 2022, Li 2022, Alves 2021, Irofti 2022, Santos-Ruiz 2022,
  Vrachimis (BattLeDIM) 2022, Wee 2025.
- Also modifies `forward-model-refined/core/{network,sensitivity,solver}.py`,
  `inverse-model/solvers/*`, and several `research_pipeline` modules — but from
  the **older pre-`main`-merge baseline**, so those edits are not directly
  comparable to `kevin-test`/`Regression` versions and would need a real
  three-way merge, not a file copy.
- Reduced solver set, same as `Cleaned`: no `elastic_net`, `nnls`,
  `positive_ridge`, or `metrics/ambiguity.py`.
- Lacks `data/current/sensor_density_full_scenario_grid_v1/` and all
  `results/next_phase` / `results/workstreams` evidence.

**Cleanup implication:** this is the one branch that must be triaged before any
deletion. Its ML/zone work is genuinely orthogonal to the placement/solver track
on `kevin-test`, and its `GRAPH_AWARE_ZONE_RESULTS.md` claim (zones rather than
exact nodes) is directly aligned with the structural-ambiguity conclusion the
main lineage keeps reaching. Also triage the stash `4c6ec5e` sitting on it.

---

## 7. Cross-branch state summary

### Which branch is authoritative for what

| Concern | Authoritative branch | Note |
|---|---|---|
| Newest research results | `kevin-test` | Two pilots + density scaling exist nowhere else |
| Most complete code + tests | `Regression` | Superset of `kevin-test@901bb41` and all of `Cleaned` |
| Best single orientation document | `Regression` | `docs/REGRESSION_OVERVIEW.md` |
| Frozen protocol authorities | `kevin-test` / `Regression` | `docs/archive/frozen_validation/` + `VALIDATION_CONTRACTS.md` |
| Controlled defensible workflow | `Regression` only | Absent from `kevin-test` |
| Last known-green full test run | `Regression` @ `53b93a0` | 255 passed, 2 skipped |
| Adaptive shortlist / inspection zones / count models | `codex/adaptive-ml-pipeline-v2` only | Unmerged |
| Nothing | `main`, `Cleaned` | Both strictly subsumed |

### Structural inconsistencies to resolve during cleanup

1. **Two divergent heads.** `kevin-test` (research) and `Regression` (integration)
   both descend from `901bb41` and neither contains the other. Any cleanup must
   pick a direction: merge `kevin-test`'s 8 commits into `Regression`, or port
   the defensible workflow + `REGRESSION_OVERVIEW.md` into `kevin-test`. The
   former is the smaller, cleaner merge (`Regression` already resolved the
   two-lineage conflicts once).
2. **`main` is stale and misleading.** It presents 2026-06-30 numbers with none
   of the later invalidations, and lacks all frozen evidence and LFS config.
3. **Repository layout differs by lineage.** `main`/`Cleaned`/`codex` keep Python
   at the repo root; `kevin-test`/`Regression` enforce "no Python source at
   root". Any file-level cherry-pick across lineages will land in the wrong place.
4. **Solver set differs by lineage.** `Cleaned` and `codex` lack `elastic_net`,
   `nnls`, `positive_ridge`, `metrics/ambiguity.py`, and the notebooks.
5. **LFS is configured on only two branches.** `.gitattributes` exists only on
   `kevin-test` and `Regression`, and is byte-identical between them. Checking
   out `main`/`Cleaned`/`codex` bypasses LFS entirely. `.git` is ~1.5 GB.
6. **CI is inconsistent.** `main` has two workflows and no LFS checkout;
   `kevin-test` and `Regression` have one workflow with `lfs: true`;
   `Regression`'s additionally handles the missing EPANET v1 bundle.
7. **`mid-year-report-revised/` sits at root on `Regression` and nested under
   `mid-year-report/` on `kevin-test`.**
8. **A known-missing evidence bundle.** `output_hashes.json`,
   `baseline_status.csv`, and `case_results.csv` for EPANET external validation
   v1 were never committed in any merged ref; two tests are conditional on them.
9. **421 repo-wide ruff findings** outside the focused maintained surface,
   inherited, unaddressed.
10. **Two commits with non-descriptive messages** on the `Regression` tip line:
    `4ec64ef` "huh" (which actually adds the 409-line overview document).
11. **`.codex_review_midyear/`** on the codex branch is unpacked `.docx` media —
    build scratch that should not survive a cleanup as tracked content.
12. **Untriaged stash** `4c6ec5e` on `codex/adaptive-ml-pipeline-v2`.

### Shared, stable facts across all branches

- Same project: physics-based synthetic leak localisation on a map-backed
  reduced Titahi Bay / Gloaming Hill network (45 nodes, 61 pipes, single fixed
  source `PCC_PWRS261`, 12 topology-aware sensors, 10 asset-informed candidate
  leak nodes, reservoir excluded).
- Same canonical network id `titahi_bay_gloaming_hill_n45_sensors12`.
- Same maturity statement on every branch: **reproducible research prototype;
  not field validated or operational.**
- Same core modelling chain and the same forward-model boundary.
- Same reporting rule, stated independently on multiple branches:
  **a low residual is not a localisation claim.**
- Same recurring structural finding: limited sensors and correlated sensitivity
  columns create ambiguity that regularisation alone cannot remove.
- Python 3.12 locked environment on every branch.

---

## 8. Standing non-claims (consistent across the maintained branches)

Do not state that this work establishes:

- field or operational leak-localisation accuracy;
- calibrated absolute pressure validity;
- deployable exact-node alarms or probabilities;
- robustness to real sensor drift, missingness, topology error, controls, or
  transients;
- full-family Phase 3 inverse generalisation to n100/n150;
- a defensible benefit from the graph prior;
- that clean matched-matrix performance survives model mismatch.
