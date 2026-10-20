# Research Log

This log is the chronological research and maintenance record. It captures the
purpose of each phase, work performed, important numerical outcomes, failed or
infeasible approaches, decisions made, and the retained evidence location.
Frozen protocols under `archive/frozen_validation/` and generated result reports
remain the numerical authority; `VALIDATION_CONTRACTS.md` is their combined
active guide. This document explains how those artifacts relate and why the
repository is in its current state.

Latest follow-up: see the 2026-09-23 candidate-density blindspot pass at the end
of this log. The 2026-09-12 representation execution and blindspot audit
precede it. Historical counts and branch names below remain
dated records, not statements about the current checkout.

## 2026-04-30 — Initial forward/inverse prototype

**Purpose and implementation boundary**

- Implemented graph-based water networks, Hazen-Williams steady-state solving,
  finite-difference sensitivity matrices, synthetic leak scenarios, and LASSO
  and Ridge inverse baselines.
- Added controlled nodal dataset generation, sensor-space demeaning, validation-
  based lambda/threshold selection, candidate refinement, and sensor-count
  sweeps.
- Early experiments showed the central identifiability problem: a very small
  measurement residual did not imply correct leak localisation.
- Single-node least-squares and sensitivity-correlation diagnostics confirmed
  that multiple nodes could have nearly indistinguishable sensor signatures.
- Two-leak candidate refinement improved some cases but did not resolve
  shortlist misses or correlated-node ambiguity.
- The exact contemporary narrative, diagnostic values, and commands are kept
  in the ignored local file `archive/EXPERIMENT_LOG.md`; its durable findings
  are consolidated here and in `COMPLETE_DOCUMENTATION.md`.
- The restored `COMPLETE_DOCUMENTATION.md` preserves the long-form API,
  architecture, and early-workflow narrative from this period.

**Workflow details**

- Synthetic connected networks were generated with balanced nodal demands,
  node `0` acting as source/reference, and per-pipe length, diameter, and
  Hazen-Williams roughness.
- The forward solver fixed the source head, solved non-reference continuity
  equations, recovered flows from head differences, and checked continuity and
  energy residuals.
- Sensitivities were computed by perturbing each candidate leak node and
  recording the finite-difference head response at selected sensors.
- Training/test leak vectors were generated sparsely and mapped to sensor
  residuals through `A`. LASSO and Ridge used regularisation grids; early
  selection logic emphasised measurement fit before later work established a
  localisation-first metric hierarchy.
- The controlled-nodal workflow wrote network JSON, train/test CSVs, sensor
  lists, baseline heads, sensitivity matrices, selection tables, prediction
  tables, and sensor-count summaries under `data/core_nodal/` and related
  result folders.

**Decision retained from the prototype**

- Treat sensitivity correlation and non-uniqueness as central scientific
  findings, not implementation defects to hide. A low sensor residual can be
  achieved by a spatially wrong solution when columns of `A` are nearly
  interchangeable.
- The April controlled-nodal scripts are now local archives, not maintained
  entry points. Their algorithms and historical commands remain documented in
  `COMPLETE_DOCUMENTATION.md`; current research uses the map-backed and frozen
  benchmark workflows.

## 2026-06 to 2026-07-02 — Map-backed baseline and inverse diagnostics

**Purpose**

- Added public-GIS-backed Titahi Bay / Gloaming Hill network generation and the
  three fixed current datasets.
- Added OLS/NNLS/TSVD/Positive Ridge diagnostics, graph/geographic/within-hop
  metrics, regional/effective-network refinement, sensor-placement studies,
  robustness experiments, and engineering visual summaries.
- Built the 16-case sensor-density grid across n45, n60, n75, n100, and n150.
- Classified sensor-placement rows by measurement mode and evidence class so
  clean or oracle rows could not be mixed into deployable comparisons.
- Historical audits and the July 2 long-form snapshot remain under
  `docs/archive/`; active evidence is indexed in `PROJECT_GUIDE.md`.

**Implementation and evidence details**

- `scripts/generate_realistic_map_network.py` introduced the maintained
  Titahi Bay / Gloaming Hill generator using public water-asset geometry where
  available, with explicit fallback behaviour and synthetic hydraulic
  attributes. The geometry is contextual rather than an operational asset
  model.
- Three fixed datasets became the stable comparison set: n45/8 sensors,
  n45/12 sensors, and n60/12 sensors. The n45/12 dataset became the canonical
  network for benchmark and nonlinear/ML work.
- The full sensor-density grid expanded coverage across n45, n60, n75, n100,
  and n150 and multiple sensor counts. Dataset cards and metadata captured
  generator assumptions, sensor lists, candidates, demands, and sensitivity
  provenance.
- Diagnostics expanded beyond reconstruction error to graph distance,
  geographic distance, within-hop success, Top-k coverage, candidate burden,
  ambiguity families, singular values, rank/effective rank, and condition
  measures.
- OLS was retained as an identifiability diagnostic; constrained and
  non-negative methods were separated from post-hoc clipping so their physical
  interpretation was not overstated.

**Decisions**

- Keep fixed current datasets separate from `previous_generated/` and archive
  trees. Historical folders remain evidence but may not silently replace the
  current reference set.
- Keep placement and measurement labels explicit so oracle or clean rows cannot
  be presented as deployment-like evidence.

## 2026-07-10 — Methodology deep dive

- Completed regularisation-choice, robustness, candidate-uncertainty,
  local-linearity, identifiability, regional-refinement, and iterative-budget
  studies across the sensor-density grid.
- Residual-minimum lambda choice was worse than the retrospective best-graph
  lambda in 83.3% of 48 comparisons. The best-graph row was explicitly labelled
  as an oracle rather than a deployable rule.
- Only 46% of attempted local-linearity comparisons were accepted because
  larger hydraulic cases often failed to converge.
- Retained the full evidence and figure guide under
  `results/current/methodology_deep_dive_20260710/`.

**Study design and interpretation**

- Regularisation choice compared deployable residual-based rules with
  retrospective graph-error optima. The retrospective optimum was retained only
  as a diagnostic ceiling because it uses leak-location truth unavailable at
  deployment.
- Robustness work varied measurement conditions and tracked localisation as
  well as residual fit. Candidate-uncertainty work measured how large a
  shortlist was required to cover the true leak family rather than reporting a
  single confident node without support.
- Local-linearity studies compared finite perturbations against the local
  Jacobian only when both hydraulic solves met the acceptance gate. Rejected
  larger-network cases remained in the attempt counts.
- Regional/effective-network and iterative-budget studies showed that topology
  can reduce search burden in some cases but can also exclude the correct
  family. They were retained as bounded strategies, not universal solutions.

**Decision**

- Move from residual-first reporting to a hierarchy led by graph/geographic
  localisation, within-hop and Top-k coverage, support/count correctness, and
  inspection burden. Residual, rank, condition number, sparsity, and runtime
  remain supporting diagnostics.

## 2026-07-11 — Grouped Phase 0 evaluation

- Froze scenario-level grouped calibration/test roles: 13 calibration and 12
  untouched test scenarios per grid dataset.
- Graph-primary selection did not consistently beat residual-minimum on test
  (30 better, 34 tied, 32 worse across 96 comparisons).
- Candidate policies frequently lost calibration coverage on test and retained
  high inspection burden.
- An independent CPython 3.12.13 audit passed 144 tests but changed 179/864
  selected-parameter rows relative to the Python 3.11 authority. The audit was
  retained rather than substituted.
- Evidence: `results/next_phase/evaluation_protocol_20260711/` and the separate
  `_py312_audit/` package.

**Protocol details**

- All views of one underlying scenario were assigned to the same group so
  parameter selection could not see an alternate representation of a test
  case. Calibration selections were persisted before untouched test labels were
  read.
- Dataset, measurement mode, placement class, candidate rule, parameter grid,
  and selection objective were kept explicit in the row schema. Oracle and
  ambiguity-targeted placements remained diagnostic.
- The calibration target could be declared infeasible; the workflow was not
  allowed to choose a test-performing fallback after looking at test outcomes.
- Candidate-rule results demonstrated that nominal coverage alone was
  insufficient: several feasible calibration rules required roughly 58-64
  inspected candidates and lost coverage on test.

**Reproduction decision**

- The Python 3.11 package remains the frozen authority. The Python 3.12 package
  is an environment-sensitivity audit because 179 of 864 selected rows changed
  even though all 144 audit tests passed. Neither package silently replaces the
  other.

## 2026-07-11 — Phase 1 external hydraulic validation

- The micro-network and canonical n45 baseline passed the preregistered EPANET
  2.2 equivalence gates under zero-elevation, source-referenced assumptions.
- Representative leak responses and the fresh 12-by-44 sensitivity matrix also
  passed the external-physics gates.
- The legacy sensitivity cache missed its strict reproduction threshold by
  `1.36e-7` versus `1e-8`. Decision: preserve it, classify the issue as cache
  provenance, and use a separate versioned current-solver matrix.
- External-truth inverse evaluation completed 216 rows. Exact EPANET
  sensitivities improved all-node NNLS Top-1 but did not remove ambiguity.
- A post-hoc pairwise ambiguity supplement confirmed that local and EPANET
  sensitivity geometry is effectively the same; it did not alter any frozen
  gate.
- Evidence: `results/next_phase/external_hydraulic_validation_v1*/` and
  `archive/frozen_validation/PHASE1_CLOSEOUT.md`.

**Gate sequence and outcomes**

- The micro-network gate checked equation/sign conventions before the canonical
  network was attempted. The canonical gate compared transformed source-
  referenced heads, pipe flows, and directions under matched demand-driven,
  zero-elevation Hazen-Williams assumptions.
- Canonical transformed-head normalised MAE was 0.146%, flow normalised L1
  error was 0.0045%, and all 61 active pipe directions agreed.
- Fresh local and EPANET 12-by-44 sensitivity matrices differed by 0.201% in
  relative Frobenius norm, with minimum column cosine similarity
  0.999999998.
- With EPANET-generated noiseless single-leak observations, all-node NNLS Top-1
  rose from 43.2% with the local matrix to 68.2% with the EPANET matrix. The
  remaining errors supported the structural-ambiguity conclusion.

**Failure and provenance handling**

- The historical saved matrix exceeded the strict cache-reproduction tolerance
  by `1.36e-7` against a `1e-8` gate. The cache was not overwritten and the gate
  was not relaxed; a separately versioned current-solver matrix carried the
  external-physics analysis.

## 2026-07-12 — Phase 2 hydraulic numerical stability

- Ran 77 retry-disabled baseline cases across n45-n150 and retained all
  failures. Convergence first degraded at n90 and fell to 1/11 at n150.
- Diagnosed all 18 failures as finite local stagnation on connected, balanced,
  source-reachable graphs. EPANET converged on all 77 cases.
- Flow-derived initial heads recovered all failures without losing successes.
  Explicit scaling was inconsistent; zero-start trust-region least squares
  failed all cases and cost about 865 seconds.
- Failed generation attempt 1 was caused by a missing `requests` dependency.
  Failed EPANET attempt 1 was caused by a standalone import path. Both were
  retained and fixed without changing scientific settings.
- Decision: keep flow-derived initialization as a separately labelled
  intervention pending cross-seed transfer and implementation audit.
- Evidence: `results/next_phase/hydraulic_numerical_stability_v1/` and
  `archive/frozen_validation/PHASE2_CLOSEOUT.md`.

**Controlled comparison details**

- The frozen family covered seven network sizes with 11 cases each. Topology,
  balancing, source reachability, solver status, residuals, and intervention
  results were recorded for every attempt.
- Zero-start convergence remained complete through n75, first degraded at n90,
  and reached only 1/11 at n150. All 18 failures returned finite iterates and
  were classified as local optimizer stagnation rather than disconnected or
  unbalanced input failures.
- EPANET converged on all 77 matched cases. Flow-derived initial heads recovered
  all 18 local failures and preserved every previous success.
- Explicit MINPACK scaling recovered four failures but lost eight former
  successes. Zero-start trust-region least squares recovered none of 77 and
  required approximately 865 seconds, so neither became the default.

**Decision boundary**

- Flow-derived initialisation remains a named intervention. It must transfer
  across independent generator families and pass a cyclic-tree propagation
  audit before replacing the historical zero-start comparator.

## 2026-07-13 — Phase 3 cross-seed generalisation

- Froze five independent generator seeds and retained all 25 planned network
  attempts in the denominator.
- Sensitivity generation succeeded for 12 networks and failed for 13,
  including every n100 and n150 network. Full-family inverse generalisation was
  therefore a no-go.
- On the successful n45-n75 scope, residual-minimum versus graph-primary
  differences were mixed and the deployable-to-oracle gap remained positive in
  every seed.
- An initial candidate-test attempt exposed a path inconsistency and was
  retained as failed evidence rather than overwritten.
- Decision: do not replace seeds, relax hydraulic gates, or infer large-family
  inverse performance from successful small networks.
- Evidence: `results/next_phase/cross_seed_generalisation_v1/` and
  `archive/frozen_validation/PHASE3_CLOSEOUT.md`.

**Stage and scope details**

- Generation, failure audit, calibration, untouched test, candidate
  calibration/test, ambiguity analysis, and synthesis were separate stages.
  Protocol and selection hashes protected the order.
- Twelve of 25 planned networks and 40 of 80 sensor configurations completed.
  Every n100 and n150 sensitivity generation failed, so the preregistered
  full-family inverse analysis stopped at its no-go boundary.
- On successful n45-n75 cases, the pooled residual-minimum minus graph-primary
  mean-distance contrast was `-0.047` hops with seed-clustered 95% interval
  `[-0.241, 0.167]`. The deployable test-to-oracle gap was positive in every
  seed.
- The failed candidate-test attempt with inconsistent paths was retained as an
  attempt artifact. Correcting the path did not authorise seed replacement,
  threshold relaxation, or substitution of failed large families.

**Decision boundary**

- Phase 3 supports only successful generated n45-n75 families. It provides no
  evidence that the inverse conclusions transfer to n100/n150 networks.

## 2026-07-13 — Phase 4 graph-structured inverse method

- Preregistered one formal graph-Laplacian Positive Ridge objective and compared
  it with controlled Ridge, NNLS, and Positive Ridge baselines on the frozen
  Phase 3 successful subset.
- Graph regularisation improved all-node derived one-leak mean distance under
  clean and scenario-noisy measurements, but no primary two-leak interval
  excluded zero and candidate-clean performance was worse on average.
- Recorded 469 wins, 4,925 ties, 366 losses, and 183 oversmoothing-pattern cases
  across 5,760 paired comparisons.
- Calibration attempt 1 had a restricted-space metric embedding error. Test
  attempt 1 had a zero Ridge-runtime placeholder. Both attempts were preserved;
  corrections did not change cases, parameters, predictions, or denominators.
- Evidence: `results/next_phase/graph_structured_inverse_v1/` and
  `archive/frozen_validation/PHASE4_CLOSEOUT.md`.

**Method and result details**

- The graph method added a Laplacian smoothness term to Positive Ridge and used
  the same frozen successful Phase 3 cases, splits, measurement modes, and
  primary metrics as the controlled baselines.
- Calibration selections were written before the corresponding test stage.
  Separate stages covered two-leak and derived one-leak analyses.
- All-node one-leak mean graph distance improved by 0.269 hops under clean data
  and 0.123 hops under scenario noise; both seed-clustered intervals excluded
  zero. All primary two-leak intervals crossed zero, and candidate-clean mean
  distance was 0.115 hops worse.
- The paired ledger contained 5,760 cases: 469 wins, 4,925 ties, 366 losses,
  and 183 oversmoothing-pattern cases.

**Corrections and final claim**

- Calibration attempt 1 embedded restricted predictions in the wrong metric
  space. Test attempt 1 stored a zero Ridge-runtime placeholder. Corrected
  packages preserved cases, parameters, predictions, and denominators while
  fixing only the affected calculations/metadata.
- Final claim: graph regularisation can help the derived one-leak all-node
  problem, but it is not a universal two-leak or candidate-space improvement.

**Later validity status:** numerically invalidated by the 2026-07-18 verified
topology-prior workstream below. This entry remains the historical record of
what Phase 4 reported, not current scientific evidence.

## 2026-07-18 — Numerically verified topology-prior replication

**Freeze audit and formal contract**

- Froze Phase 4 parent `c9320bd6a15d17dca6d21f505f8db74ae90aa6a6`,
  invalidated implementation `27ce09c028bbace14d2264b4b4467f042617e5ea`,
  committed Phase 3 inputs, environment, solver equations, diagnostics,
  parameter grids, selection order, and practical thresholds before corrected
  test access.
- Recorded that the Phase 4 closeout's named CSV/JSON outputs were absent and
  that its expected Phase 3 dataset/scenario hashes did not match the committed
  bytes. Preserved both expected and actual provenance rather than rewriting
  frozen inputs.
- The old bounded TRF backend reported success on all 1,040 clean calibration
  cases but had median relative residual 0.485, p95 93.14, and 1,039 cases above
  `1e-3`. Dedicated NNLS fit the same exact cases to at most `4.03e-14` relative
  residual.

**Pre-test numerical amendments**

- Added a common positive scale to the independent BVLS reference after its
  absolute stopping rule was shown to be scale-sensitive. The bounded objective
  and production solver did not change.
- Two calibration-only unrestricted Ridge audits exposed numerical-rank
  sensitivity at zero penalty. Before test, froze common-scaled pivoted QR and
  divide-and-conquer SVD with `cond=1e-10`, expanded Gate 1 across both leak
  views, and added a hard guard preventing selection snapshots when any
  calibration solve is invalid.
- Preserved every failed/superseded validation and calibration attempt in a new
  versioned directory with an attempt readout. No corrected test file was read
  during amendments.

**Frozen replication and gates**

- Gate 1 passed 79,450/79,450 bounded, unrestricted, exact-fit, retained-grid,
  and adversarial cases. Both final calibrations passed exactly:
  230,880/230,880 two-leak and 461,760/461,760 derived one-leak solves, with
  640 hash-frozen selections per view.
- The primary corrected test retained 7,678 valid and two invalid solves. Both
  failures were one noisy n45/s15 all-node scenario under NNLS and zero-penalty
  Positive Ridge (`1.94e-7` KKT stationarity versus the frozen `1e-8` limit).
  The test was not tuned or rerun. The derived test passed 15,360/15,360.
- Against Positive Ridge, primary matched-distance effects were `-2.240` hops
  (all-node clean), `-0.428` (all-node noisy), `-0.639` (candidate clean), and
  `+0.203` (candidate noisy). The only positive effect missed the frozen
  `+0.25` threshold, was positive in three of five seeds, and its descriptive
  interval included zero. The noisy candidate Top-5 effect was +7.24 percentage
  points but did not satisfy the joint contract.
- Gate 2 passed because role separation, evidence retention, hashes, failures,
  and output contracts were complete with no test-informed retuning. Gate 3
  failed. Outcome: **No Defensible Graph-Prior Benefit**.

**Invalidated replay and sensitivity robustness**

- Reconstructed missing Phase 4 machine outputs for diagnosis only. Although
  all 23,040 selected replays reported backend success, 15,081 failed the frozen
  numerical contract; 19,248 coefficient vectors, 13,312 Top-1 rankings, and
  736/1,280 selections materially changed; 28 aggregate effect directions
  reversed.
- The separate finite-difference study retained 45 alternative matrices across
  n45/n60/n75, five steps (0.001--0.1 L/s), and demand multipliers 0.8/1.0/1.2.
  Four hydraulic column generations failed, median independent-response
  mismatch was 2.51%, maximum mismatch was 29.93%, and frozen-selection effects
  changed direction in multiple size/space groups. Primary matrices were not
  replaced.
- Evidence: `results/workstreams/numerically_verified_topology_prior_replication_v1/RESULT_INDEX.md`.

**Completion-contract audit**

- A requirement-by-requirement audit found that the frozen science was
  complete, but the interpretation report did not use the protocol's exact
  25-section structure, five supplementary figure families were absent, and
  the existing main figures omitted explicitly required facets.
- Preserved `archive/completion_supplement_v1/` and
  `archive/completion_supplement_v2/` as superseded reporting attempts with
  explanatory readouts. Added authoritative
  `completion_supplement_v3/` from frozen outputs only: the exact final report,
  five complete main figures, five missing supplementary figures, a formal
  completion audit, and a source/output hash manifest. The separate
  sensitivity-step convergence figure completes the sixth supplementary family.
- No calibration, test, hydraulic, solver, selection, statistic, gate, or
  scientific conclusion was changed or rerun. External branch publication
  remains pending explicit authorization because it includes large LFS evidence.
- Final local verification collected 212 passing tests. The complete 14-file
  workstream surface passed Ruff and Pyright with zero findings. Repository-wide
  Ruff still reports 421 historical findings and repository-wide Pyright reports
  2,641 historical errors across 162 files; neither backlog was introduced by
  this workstream or altered to make the research record appear cleaner.

## Parallel canonical nonlinear and ML track

**Purpose and separation from Phase 0-4**

- The historical same-model nonlinear benchmark improved exact support from
  39.7% for Ridge to 66.1% after nonlinear refinement.
- The hardened benchmark added independent demand/roughness perturbation,
  absolute sensor-noise floor, common pressure drift, and seed-clustered
  uncertainty. Its preliminary Optuna configuration improved spatial error but
  did not establish an exact-support gain.
- Unknown-count tuning reached 35.0% exact support and 65.0% count accuracy on
  60 held-out cases, with a graph-error trade-off.
- The preliminary stacked reranker improved exact support from 30.0% to 50.0%
  on 30 held-out cases but continued to under-detect second leaks.
- Evidence remains under the canonical n45/12 result folder and is separate from
  the frozen Phase 0-4 linear track.

**Implementation details and claim boundary**

- Nonlinear refinement used a linear inverse shortlist followed by direct
  hydraulic consistency checks. The hardened benchmark added independent
  demand/roughness mismatch, an absolute sensor-noise floor, common pressure
  drift, runtime accounting, and seed-clustered intervals.
- The historical same-model benchmark improved exact leak-set recovery from
  39.7% for Ridge to 66.1% after refinement. Under the hardened 150-case setup,
  exact-set change was small and inconclusive, while spatial error improved by
  about 0.21 hops at roughly 4.5 times the runtime.
- Optuna tuning and the unknown-count model were evaluated with held-out cases;
  the 35.0% exact-support and 65.0% count-accuracy result carried an explicit
  graph-error trade-off.
- The 30-case stacked-reranker result was treated as preliminary because the
  sample was small and second leaks remained systematically under-detected.
- None of these synthetic results override Phase 3's failed-large-family scope
  boundary or establish field performance.

## 2026-07-18 — Repository consolidation

**Objective**

- Reduce navigation cost and duplicate prose while preserving scientific
  provenance, executable current commands, frozen protocol paths, canonical
  data/results, failed attempts, and the comprehensive documentation requested
  by the user.

**Documentation consolidation**

- Established `README.md`, `PROJECT_GUIDE.md`, `REPRODUCTION.md`, and this file
  as the normal reading path. `README.md` now provides a detailed orientation,
  method summary, evidence boundary, commands, directory policy, verification,
  and limitations.
- Kept `COMPLETE_DOCUMENTATION.md` as the intentionally comprehensive reference
  even where it duplicates the concise guides. Added the final root-file
  disposition, historical-to-current path mapping, supported-versus-local
  command status, and current directory tree.
- Reduced root `AGENTS.md` to a small automatic-discovery shim and moved its
  detailed maintenance, evidence-preservation, Git-safety, cleanup, verification,
  and reporting rules to `docs/REPOSITORY_MAINTENANCE.md`. The root shim remains
  because coding agents discover repository instructions there.
- Removed superseded active prose after its unique content was captured:
  `docs/README.md`, `CURRENT_STATUS.md`, `METHOD.md`, `RESULTS_SUMMARY.md`,
  `RUNBOOK.md`, `LIMITATIONS.md`, `EXPERIMENT_DESIGN.md`,
  `METHODOLOGY_REVIEW.md`, and `SUPERVISOR_MEETING_READOUT.md`.
- Moved the original April `EXPERIMENT_LOG.md` to the ignored local
  `docs/archive/EXPERIMENT_LOG.md`. Its durable scientific findings are now
  represented in this log and `COMPLETE_DOCUMENTATION.md`.
- Retained `EVALUATION_PROTOCOL.md`, `EVALUATION_BASELINE_FREEZE.md`, the Phase
  1-4 protocol documents, `PHASE1_CLOSEOUT.md` through `PHASE4_CLOSEOUT.md`, and
  `RESULT_SCHEMAS.md`. These are frozen research contracts/evidence rather than
  duplicate user guides; phase runners and result packages reference their
  exact paths and several runners verify their hashes.
- These files were consolidated into `archive/frozen_validation/` on
  2026-07-19; see the later migration entry for the preserved-path policy.

**Root-file audit and final disposition**

- The root now contains no Python source files. Repository-standard files remain
  there only when tools or evidence contracts require the location: README, the
  small `AGENTS.md` discovery shim, Git rules, `pyproject.toml`, and the five
  dependency files.
- Moved maintained `project_paths.py` and `network_generator.py` into `scripts/`.
  Updated the helper's repository-root calculation, the notebook import, and
  setuptools' module directory while preserving the import names used by
  maintained scripts.
- Moved the superseded controlled-nodal entry points
  `generate_core_dataset.py`, `compare_lasso_ridge_classification.py`, and
  `run_sensor_count_sweep.py` into ignored local root `archive/`. Their April
  algorithms, outputs, and commands remain described in the comprehensive
  documentation.
- Moved unreferenced or superseded root utilities
  `analyze_sensitivity_correlation.py`, `plot_lambda_sweep.py`, and
  `export_network_topology_svg.py` into the same local archive. Maintained
  ambiguity, research-analysis, map-generation, and report tools cover their
  active responsibilities.
- Archived the broken `run_real_life_ridge_pipeline.py`, which invoked a
  generator at a removed root path. Current map/scenario generation and
  canonical benchmarks replace that wrapper.
- Archived duplicate `pyrightconfig.json`; `[tool.pyright]` in
  `pyproject.toml` is authoritative. Archived the unreferenced minimal
  `requirements-external-validation.txt`; the frozen lock remains authoritative.
- Moved the explicitly legacy `misc/run_leak_detection_batch.py` to ignored
  local `misc/archive/`.
- Kept dependency locks at root because CI, `README.md`, `REPRODUCTION.md`,
  Phase 0/2 protocols, reproduction summaries, baseline manifests, and source
  hashes address those exact filenames.

**Code, test, and CI consolidation**

- Added `tests/conftest.py` as the single pytest import-path and headless-cache
  setup, removing repeated boilerplate from 27 test modules without merging
  tests that protect different equations, solvers, schemas, phases, failure
  modes, or scientific claims.
- Kept the full maintained test inventory because file count is not a valid
  cleanup target when tests guard distinct research boundaries.
- Consolidated two overlapping GitHub Actions workflows into one CPython 3.12
  workflow with the external-validation numerical environment, full pytest,
  compilation, and a focused clean Ruff/Pyright surface.
- Normalised repository text handling and fixed small cleanup regressions in the
  Phase 2 path hashing and legacy scenario evaluator without changing retained
  numerical outputs.
- A Windows-friendly Matplotlib cache-path edit was attempted in the map
  generator after its `--help` command emitted a harmless cache warning. The
  full suite immediately rejected the change because Phase 2 and Phase 3 freeze
  that source file at SHA-256
  `925ddcfb943a753d5d5af7bceb7f238f89816444396ce68eb4fe3959147558e0`.
  The edit was reverted and both frozen-source tests passed. This confirmed that
  cleanup convenience does not override preregistered source authority.

**Data, results, and archive decisions**

- Made no changes to active or frozen data/result artifacts. `data/current/`,
  `results/current/`, and `results/next_phase/` remain the evidence authorities.
- Retained `previous_generated/` and existing tracked archive trees because
  they contain historical datasets, reports, failed attempts, or provenance
  that cannot be discarded merely for a smaller file count.
- Files newly retired by this cleanup are local-only and ignored. Existing
  tracked archive evidence remains versioned; the cleanup does not rewrite
  history or remove frozen artifacts.

**Environment and verification record**

- Installed CPython 3.12.10 in the new VS Code environment, created the root
  `.venv`, installed the external-validation lock plus development requirements,
  and confirmed `pip check` reported no broken requirements.
- Confirmed the VS Code Python, Pylance, debugger, Python environments, Ruff,
  and Jupyter extensions are installed.
- Full pytest result after consolidation: 187 passed.
- Maintained CI Ruff surface passed; focused Pyright reported zero errors;
  compilation passed; `git diff --check` passed. No dataset or result artifact
  changed; only `data/README.md` and `results/README.md` were updated to index
  the final archive and command policy.
- Direct import verification confirmed that `scripts/project_paths.py` resolves
  the repository root correctly and that `scripts/network_generator.py` still
  exposes `NetworkTopologyGenerator` under the preserved import name.
- The repository-wide Ruff run reported 421 inherited style findings (275
  `E501`, 68 `I001`, 49 `E402`, 17 `F401`, 9 `F841`, and 3 `F541`). It is a
  separately approved future option rather than grounds for a wholesale rewrite
  during evidence-preserving cleanup.

**Git decision**

- All work remains on `kevin-test`. No cleanup commit or push is made until the
  user reviews this final structure and explicitly authorises publication.

## 2026-07-19 - Documentation validation-contract consolidation

**Objective**

- Keep the normal reading path to `README.md`, `PROJECT_GUIDE.md`,
  `REPRODUCTION.md`, `RESEARCH_LOG.md`, and `COMPLETE_DOCUMENTATION.md` while
  preserving every unique protocol, closeout, freeze record, and schema.

**Migration**

- Added `VALIDATION_CONTRACTS.md` as the single active explanation of the Phase
  0-4 validation sequence, the corrected topology-prior gates, shared evidence
  rules, and exact archive mapping.
- Moved the seven protocol/freeze files, four phase closeouts, and
  `RESULT_SCHEMAS.md` into the tracked
  `docs/archive/frozen_validation/` directory without changing their contents.
- Updated maintained Phase 2, Phase 3, historical Phase 4, and verified
  topology-prior runners to resolve the archived protocol copies directly.
- Kept `REPOSITORY_MAINTENANCE.md` active because root `AGENTS.md` loads that
  exact file for repository safety and evidence-preservation instructions. It is
  infrastructure rather than an additional reader-facing research document.

**Research-preservation boundary**

- Historical result manifests, generated reports, and archived protocols were
  not rewritten. They may still record the former `docs/<filename>` paths,
  which remain provenance for the layout used when those artifacts were frozen.
- The combined guide explains the deterministic path mapping. The archived
  filenames and bytes remain unchanged, so their scientific content and hash
  identity are preserved.
- No dataset, experiment output, metric, gate, or scientific conclusion changed
  as part of the documentation migration.

## 2026-07-20 - EPANET full-family closure and fixed-noise stress

- Preserved the three-network `epanet_large_network_closure_v1` pilot and
  created a separate v2 evidence root for the full frozen Phase 3 family.
- Matched EPANET generation completed 25/25 baselines and 2,125/2,125
  perturbation columns across five seeds and sizes n45, n60, n75, n100, and
  n150. All 80 frozen sensor slices passed row/column/node alignment checks.
- All 2,150 solve rows retained EPANET warning code 6 (negative pressure at one
  or more positive-demand junctions). They were finite and passed the frozen
  continuity gate, but this is a material physical-feasibility limitation and
  rules out operational interpretation of the completion result.
- Highest-count exact-matrix noiseless NNLS reproduced the pilot's strong n150
  result across seeds (mean Top-1 0.981; seed range 0.940-1.000; 745 candidate
  cases over five networks). This is an identifiability ceiling because the
  EPANET matrix generates and inverts each observation.
- The preregistered 0.1 mm fixed linear perturbations showed severe fragility:
  n150 mean Top-1 was 0.078 under independent sensor noise and 0.060 under
  combined noise and common drift at highest sensor count. This is not
  independent nonlinear leak truth and does not revise frozen Phase 3.
- Retained deterministic sensor-fraction bands, seed-paired summaries, column
  magnitude/margin and ambiguity diagnostics, negative alignment controls,
  10 evidence-backed figures, and 11 executed tables. The targeted local
  warm-start/continuation intervention remains design-only and unexecuted.

## Open decisions

- Final report framing and primary metric hierarchy.
- Acceptable candidate coverage versus inspection burden.
- Additional independent seeds beyond the completed Phase 3 scope.
- Whether flow-derived initialization should become the default after transfer
  and cyclic-graph audits.
- Defensible full-hydraulic mismatch ranges.
- Larger cross-fitted leak-count calibration and test sets.
- Access to field pressure and confirmed-leak data for any operational claim.

## 2026-07-22 - EPANET matched-equation closeout

- Formally closed the v1 pilot, v2 full-family, and datum/fragility workstreams.
  V2 retained 25/25 matrices and 2,125/2,125 perturbation columns across five
  sizes and seeds; the original 2,150 code-6 rows remain preserved.
- Deterministic positive source-head shifts cleared code 6 in all 25 baselines
  without material flow or selected sensitivity changes. This is a zero-datum
  result under the matched DD/zero-elevation contract, not pressure calibration.
- The `numerical_observation_perturbation_stress` materially degraded NNLS
  Top-1 at `1e-8 m` for every size. The clean n150 result is therefore an
  identifiability ceiling, not robust operational performance.
- See `reports/EPANET_MATCHED_EQUATION_VALIDATION_REPORT.md`. The next work,
  if authorised, is separate stored-elevation and nonlinear held-out EPANET
  modelling; it was not begun here.

## 2026-07-24 - Node-sensor density scaling: pilot and tier sign-off

**Purpose**

- Preregistered `node_sensor_density_scaling_v1` (Protocol A of a
  three-protocol node-sensor-leak-scaling initiative) freezes a densified
  45-90 node grid (10 sizes x 10 seeds, 2,200 primary attempts) and a
  separate real-DMA-scale 150-700 node tier (5 sizes x 5 seeds, 550 primary
  attempts). Its frozen pilot dependency required a 110-attempt combined
  pilot and the user's explicit, separately recorded sign-off per tier before
  either tier's remaining cells could be generated.
- Verified all 7 frozen source hashes, all 5 GIS snapshot hashes, and the
  protocol document hash before generation. The repository's single `.venv`
  held the independent-engine EPANET sub-environment stack at session start
  (NumPy 2.5.1/SciPy 1.18.0/pandas 3.0.3/Matplotlib 3.11.0); `requirements-lock.txt`
  (NumPy 2.0.0/SciPy 1.14.0/pandas 2.2.2/Matplotlib 3.9.0) was reinstalled
  into the same environment before any generation or solving.

**Pilot outcome**

- Densification probe (n45, n90 x seeds 20260801/20260802, both
  initialization policies, 11 cases): 88 primary attempts. `flow_derived`
  converged 44/44; `zero_start` converged 39/44. `flow_derived` recovered
  every `zero_start` failure without losing a success, reproducing Phase 2's
  intervention on independent seeds at a finer size step.
- Sensitivity-eligibility pass ran on all 4 densification cells (all 4
  `flow_derived` baselines converged). Only 1 of 4 cells reached full
  column-level B-eligibility (44/44 columns at n45/seed20260801); the other
  three converged on 7/44, 80/89, and 15/89 columns respectively. Baseline
  convergence therefore does not imply B-eligibility; the observed 25% rate
  is directional only (4 trials, grid extremes only, 8 interior sizes
  unsampled).
- Large-scale probe (n400 x seed 20260801, both policies, 11 cases): 22
  primary attempts, 0 converged under either policy. `flow_derived` did not
  rescue a single case; failures were finite optimizer stagnations and
  `maxfev` exhaustion, the same signature Phase 2 classified at n150. The
  `flow_derived` baseline never converged, so its sensitivity-eligibility
  pass was correctly skipped and recorded as `hydraulic_generation_failed`.
- Measured wall-clock and CPU-hour projections: remaining densification grid
  (2,112 attempts, 96 networks) projects to about 0.19 CPU-hours; remaining
  large-scale tier (528 attempts, 24 networks) projects to about 0.32-0.33
  CPU-hours. Compute cost is not the constraint for either tier.
- Full pilot evidence, projections, and both draft recommendations:
  `results/next_phase/node_sensor_density_scaling_v1_pilot/NSDS_PILOT_READOUT.md`.

**Tier sign-off (recorded per the frozen stage-gate contract)**

- **Densification grid: GO.** Authorised to generate the remaining 2,112
  attempts across the remaining 96 networks. Compute cost is negligible and
  `flow_derived` remains an effective rescue at these sizes on independent
  seeds; the low, uncertain pilot B-eligibility rate is itself a reason to
  complete the full grid rather than stop at a 4-cell sample.
- **Large-scale tier: NO-GO for this session.** Not authorised to generate
  the remaining 528 attempts. The single probed cell (n400) failed primary
  convergence under both policies on all 11 cases, including the
  intervention that fully rescued the densification tier; proceeding under
  the current frozen zero-retry, zero-continuation contract has a real
  prospect of returning 0 B-eligible cells across the entire tier. Deferred
  pending a contract redesign (e.g. retry/continuation or a different
  intervention) rather than run under the current definition.
- Protocol B1 and B2 remain untouched; they may not begin generation until
  Protocol A records a closeout, which requires the large-scale tier's
  disposition to be resolved (authorised or explicitly closed as a no-go),
  not merely deferred silently.

## 2026-07-24 - Node-sensor density scaling: densification-grid closeout

**Purpose**

- Following the same-day tier sign-off above, generated and solved the
  full authorised densification grid: 10 sizes (45-90, step 5) x 10 seeds
  (`20260801`-`20260810`), 100 independently generated networks, 2,200
  primary attempts (`zero_start`/`flow_derived` x 11 cases per network),
  plus the sensitivity-eligibility pass on every cell whose `flow_derived`
  baseline converged. The large-scale tier remains deferred and was not run.
- All 7 frozen source hashes and all 5 GIS snapshot hashes were reverified
  before generation; the primary environment (NumPy 2.0.0/SciPy 1.14.0/
  pandas 2.2.2/Matplotlib 3.9.0) was confirmed installed.

**Outcome**

- All 100 networks generated successfully (connected, source-reachable);
  none dropped or regenerated with a different seed.
- `flow_derived` converged on **all 1,100/1,100** primary attempts across
  every size and every seed — a complete rescue, not merely a partial one:
  it recovered all 161 `zero_start` failures with zero lost successes.
  `zero_start` converged on 939/1,100 (85.4%) and first degrades (frozen
  definition) at size 65.
- Sensitivity-eligibility pass: all 100 cells reached a converged
  `flow_derived` baseline and were attempted; **61/100 cells (61%) are
  B-eligible** (every non-source candidate-node finite-difference column
  converged). This materially supersedes the pilot's 4-cell, 25% estimate.
  The rate by size is non-monotonic rather than a smooth decline (8/10 at
  n45, 10/10 at n60, dropping to 3/10 at n65, recovering to 9/10 at n70,
  then falling to 1/10 by n85-n90), consistent with Phase 2's finding that
  topology and size interact rather than size acting alone.
- Full evidence: `results/next_phase/node_sensor_density_scaling_v1/`
  (`NSDS_READOUT.md`, `nsds_summary.json`, `b_eligibility_manifest.csv`,
  `convergence_by_size_and_policy.csv`, `rescue_analysis.csv`, five figures).

**Decision**

- Densification tier: **closed out, B-eligible subset certified.** The
  61 B-eligible (size, seed) cells are available for Protocol B1/B2 to
  consume once those protocols are separately authorised to begin; the
  other 39 cells remain `hydraulic_generation_failed` for Protocol B
  purposes and are retained in the denominator, not dropped.
- Large-scale tier: unchanged from the same-day sign-off above — still
  deferred, not run.
- Protocol A's overall closeout (both tiers resolved) is still open pending
  the large-scale tier's disposition; this entry closes only the
  densification tier per the protocol's explicit allowance for a
  per-tier partial closeout.

## 2026-07-24 - Large-scale tier: intervention probe (exploratory, not a protocol stage)

**Purpose**

- Explicitly NOT part of the frozen `node_sensor_density_scaling_v1`
  protocol. A small exploratory diagnostic, requested after the densification
  closeout, to test whether a redesigned contract could rescue the deferred
  large-scale tier before committing further compute or a formal redesign.
  Reused the pilot's already-generated n400/seed20260801 network read-only;
  wrote new evidence only to
  `results/next_phase/node_sensor_density_scaling_v1_large_scale_intervention_probe/`.

**Candidates and outcome**

- Tried five candidates on the same 11 cases, all starting from `flow_derived`
  heads: 5x `maxfev` budget; a 10-step demand/leak continuation ramp;
  `scipy.optimize.root(method="krylov")`; a two-stage ladder
  (`higher_maxfev` then `krylov` on failure); and a three-stage ladder adding
  a tight-tolerance `hybr` polish.
- None reached full strict convergence (0/11 for every candidate, matching
  the pilot's frozen-contract result). The naive continuation ramp performed
  *worse* than doing nothing extra, landing on the same fixed point
  `zero_start` finds. `higher_maxfev` alone captured most of the achievable
  residual improvement (~6x) at near-baseline cost; escalating to `krylov`
  and then a polish step bought only marginal further improvement at 20-30x
  the cost.
- Surfaced a definitional nuance: one case (`three_stage_polish`/`single_q50`)
  landed within all four independent numeric tolerances (continuity `3.5e-7`
  under the `1e-6` limit, energy at machine precision) but was still blocked
  by MINPACK's own non-success flag. Added a second, explicitly separate
  `residual_passed` criterion (numeric tolerances only, backend self-report
  ignored) to test this directly; under it, only 1 of 11 n400 cases passes.
  This is a labelled alternate lens for this exploratory probe only — it does
  not revise the strict definition used by the already-recorded densification
  grid (2,200 attempts) or by Protocol A generally.
- Full comparison table and reasoning: `PROBE_NOTE.md` in the probe's output
  directory.

**Decision**

- The "try harder with the existing dense-Jacobian `hybr`/`krylov` backend"
  option space is now reasonably well explored and does not look promising:
  cost grows much faster than convergence, and even the best combination
  converts only 1 of 11 cases under a relaxed criterion. A viable fix likely
  needs either an analytic/sparse Jacobian with a proper large-scale
  Newton-Krylov solver and preconditioning, a revisited tier size floor, or
  continued deferral pending dedicated follow-up work — this probe narrows
  the option space but does not itself pick one.
- Large-scale tier remains deferred; no change to its earlier no-go
  disposition. This entry is retained as evidence for whoever picks up the
  redesign next, not as a closeout.

## 2026-08-02 - Sensor-placement rejection pilot v2 (n45/12): no objective passed

**Purpose**

Decide, before committing to a full `[10,12,15,20]` x `{n45,n60}` sweep, whether
any information-theoretic sensor-placement objective is worth carrying forward.
Structured deliberately as a *rejection* pilot: the question was which candidates
to discard, not which to crown.

**Design**

- Scope deliberately narrow: `titahi_bay_gloaming_hill_n45_sensors12` only, 12
  sensors only, independent noise only. The full sweep, `n60`, criticality
  weighting, and correlated/common-mode noise were gated out.
- Five selection strategies compared against two baselines (the existing
  `greedy_condition` heuristic, and a 30-layout random ensemble): six-state
  averaged log-det (`d_optimal`), mean-absolute coherence, max-pairwise
  coherence, amplitude-adjusted nearest-competitor separation, plus the current
  deployed layout as a reference.
- 6 design / 6 validation / 12 locked-test independent hydraulic states, each
  with its own spatial demand pattern across low/medium/high periods. Half the
  locked-test states are model-mismatch states, with `theta_true` enforced
  type-separately from `theta_nominal` so the design matrix can never be built
  from the perturbed truth.
- 10,330 locked-test trials per method per solver. All intervals use a clustered
  bootstrap over states, because the rows are nested and an IID bootstrap on
  ~10k nested rows would be far too narrow for what is really 12 states.

**Outcome: nothing passed**

| Method | Within-2-hop | Median GD | p90 GD | Percentile vs random | Final verdict |
|---|---:|---:|---:|---:|---|
| `current_reference` | 0.670 | 2.0 | 7.0 | 93rd | pareto/inconclusive |
| `greedy_condition` (baseline) | 0.626 | 2.0 | 6.0 | 73rd | baseline |
| `d_optimal` | 0.626 | 2.0 | 6.0 | 73rd | pareto/inconclusive |
| `min_max_coherence` | 0.407 | 3.0 | 8.0 | 0th | **reject** |
| `min_mean_coherence` | 0.294 | 6.0 | 12.0 | 0th | **reject** |
| `nearest_competitor` | 0.477 | 3.0 | 11.0 | 3rd | pareto (solver-sensitive) |

- **The log-det objective selected exactly the same 12 sensors as the existing
  condition-number heuristic.** Every contrast between them is identically zero.
  On this network D-optimality is not a new design, it is a re-derivation of what
  the repository already had.
- **Both coherence objectives are decisively worse than doing nothing clever.**
  They sit at the 0th percentile of the 30-layout random ensemble on within-2-hop:
  worse than every random layout drawn. Rejected under both solvers.
- `nearest_competitor` is the one genuinely interesting case. It is worst-in-class
  under NNLS (within-2-hop `-0.148` vs baseline, p90 `+5` hops) but *best* in class
  under the amplitude-adjusted nearest-signature matcher (0.857 vs 0.809). The
  objective helps precisely the solver whose assumptions it encodes. Solver staging
  correctly downgraded it from reject to Pareto rather than discarding it.
- **The currently deployed 12-sensor layout is hard to beat.** It sits at the 93rd
  percentile of random on within-2-hop and beats `greedy_condition` there
  (0.670 vs 0.626), while losing on exact top-1 (0.199 vs 0.260). The two are
  trading "get close" against "get it exactly right", not dominating each other.
- **Solver choice mattered far more than placement.** Swapping NNLS for the
  nearest-signature matcher moved within-2-hop from 0.626 to 0.809 on the same
  sensors -- a larger effect than any placement change measured here.
- Per-state spread confirms these are not one-state artefacts: the ordering holds
  across all 12 locked-test states, and matched-vs-mismatch states differ only
  slightly (e.g. `d_optimal` 0.657 vs 0.595).

**Incidental findings worth keeping**

- The repository's documented candidate leak range (1e-3 to 5e-2 m3/s) is **1x to
  72x this network's entire total consumer demand** (~0.70 L/s). At those sizes
  the steady-state solve fails for a large share of candidates (26/44 at 1e-2) and
  the linearisation error exceeds 90%. The pilot therefore expresses leak size as
  a fraction of total demand. The documented absolute range should not be used on
  this network.
- Across the tested leak sizes the linear model preserves signature *direction*
  (cosine similarity >= 0.985) but not *amplitude*. Magnitude-sensitive readings of
  linear-inverse results are not supported; direction-based ones are.
- 30,389 non-negative solves hit a singular active set in `scipy.optimize.nnls`
  and fell back to bounded least squares. `research_analysis.solve_nnls_batch`
  guards only the max-iteration `RuntimeError`, not `LinAlgError`; the pilot uses
  its own guarded wrapper rather than modifying a function on the frozen-evidence
  path. A pre-existing test, `test_phase1e_integration_writes_exact_inventory`,
  fails on the same root cause and was left untouched.
- 46 of 1,056 leak scenarios failed to converge and were dropped; all 24 generated
  states were usable. Both are retained in their denominators.

**Decision**

- Do **not** proceed to the full `[10,12,15,20]` x `{n45,n60}` sweep on the
  strength of these objectives. Both coherence variants are dead. `d_optimal` is
  redundant with the existing heuristic.
- The live question this pilot surfaced is not placement but **solver choice**,
  and specifically whether the amplitude-adjusted nearest-signature matcher
  generalises. That is the cheaper and higher-yield next experiment.
- Thresholds in the rejection rule are defaults and were not ratified with
  supervisors before the locked test was opened. They should be agreed before any
  verdict here is treated as settled.
- Evidence: `results/current/sensor_placement_rejection_pilot_v2/`, report
  `rejection_pilot_v2_report.md`.

## 2026-08-04 - Solver–placement generalisation pilot: direction and pre-test freeze

**Decision**

- The rejection-pilot v2 package is frozen as exploratory evidence. It does
  not authorise the planned full sensor-count/objective sweep.
- `min_mean_coherence` and `min_max_coherence` are retired from active
  follow-on work. Their implementation and the v2 records remain so the
  rejection is reproducible.
- `d_optimal` is retained only as a labelled diagnostic. It selected exactly
  the `greedy_condition` layout on n45/12, so it is not treated as an
  independent placement result there.

**Next experiment (preregistered, not yet run)**

- The next experiment is the solver–placement generalisation pilot defined in
  `results/current/solver_placement_generalisation_pilot_v1/PREREGISTRATION.md`.
  It uses fresh hydraulic states on n45/12 and n60/12. Every retained placement
  is crossed with both NNLS with BVLS fallback/checks and amplitude-adjusted
  nearest-signature inversion.
- Its primary estimands are the solver main effect and solver-by-placement
  interaction, reported separately by network with state-clustered intervals.
  It is explicitly not a mechanism for choosing, promoting, or extending a
  placement objective.
- Practical effect thresholds, the interaction rule, failure denominators,
  retained placements, solver definitions, partitions, and reporting rules are
  fixed in the preregistration before any locked-test state is generated.

## 2026-08-10 - Solver–placement generalisation pilot: run, results, and what it settles

**What was run**

- The preregistered pilot was implemented and executed under its frozen protocol
  on both datasets. `PREREGISTRATION.sha256` was verified at run time by the
  runner itself, which refuses to generate any state if the protocol has drifted.
  This closes the `REPRODUCTION.md` gate that required checksum-enforcing code
  before the locked test could be opened.
- New code: `scripts/research_pipeline/pilot_solver_contrasts.py` (estimands and
  the frozen decision rule), `scripts/benchmarks/run_solver_placement_pilot.py`
  (staged runner), `scripts/benchmarks/write_solver_placement_pilot_report.py`
  (report generated from the artefacts, not hand-typed),
  `tests/test_solver_placement_pilot.py` (17 tests).
- `tau=1.0` and `prior_variance=0.1` were fixed constants, not selections. The
  validation partition was generated for partition integrity and used to tune
  nothing, so no locked-test information could reach a design choice.

**Results**

- **The solver main effect replicates.** Within-two-hop success rises by
  `+0.209` `[+0.169, +0.241]` on n45/12 and `+0.209` `[+0.138, +0.282]` on
  n60/12. Adverse tail improves by `-4.0` `[-5.33, -3.00]` and `-5.67`
  `[-7.67, -4.00]` hops. Both clear both thresholds on both networks.
- **No layout favours NNLS.** Every placement's solver contrast is positive on
  both networks and clears the primary threshold.
- **`greedy_condition` is a trade-off, not a clear win.** Its p90 interval is
  `[-3.0, 0.0]` on n45 and `[-4.0, +1.0]` on n60; neither clears `-0.5`. The
  co-primary safeguard is what separates this from the three other layouts, and
  a primary-only rule would have reported four clean wins instead of two.
- **One interaction replicates: `nearest_competitor` × solver**, `+0.220`
  `[+0.166, +0.258]` on n45 and `+0.157` `[+0.115, +0.196]` on n60. The
  amplitude-adjusted separation objective helps specifically the solver whose
  assumptions it encodes. This confirms on fresh states and a second network what
  the rejection pilot v2 could only hypothesise from a single downgraded verdict.
- **The other interaction does not replicate.** `current_reference` × solver is
  `-0.034` `[-0.066, -0.005]` on n45 and `+0.037` `[-0.010, +0.080]` on n60 — the
  sign flips. The n45 interval excludes zero while sitting far below `+0.05`,
  which is precisely the case the practical-effect rule exists to catch.

**Incidental findings worth keeping**

- **The v2 D-optimality duplication is network- and state-dependent.** On fresh
  n45/12 states `d_optimal` did *not* reproduce the `greedy_condition` layout; it
  differed by one sensor (node 14 versus node 27). On n60/12 it duplicated the
  layout exactly, giving an identically zero interaction. v2's "log-det is a
  re-derivation of the condition-number heuristic" claim was therefore a property
  of that network *and those states*, not a stable fact about the objective.
- **Both datasets landed exactly on the feasibility floor**: 10 usable
  locked-test states of 12 attempted, against a floor of 10. n45 also lost one
  validation state. All failures were retained in their denominators and none was
  replaced. n45's two failures were baseline-solve non-convergence, n60's were
  sensitivity-column non-convergence.
- The state losses disturbed the matched/mismatch balance in **opposite**
  directions — n45 lost two mismatch states, n60 lost two matched states — and
  the two networks still agree. That makes the agreement more convincing, not
  less.
- NNLS-to-BVLS fallbacks: 1,972 on n45 and 4,668 on n60, recorded as the protocol
  requires. The underlying `scipy.optimize.nnls` singular-active-set issue noted
  in v2 is unchanged.
- Abstention is identical across solvers within a placement by construction: it is
  decided from the observed residual norm against the detection floor before any
  solver runs.

**Decision**

- The pilot's estimates are final. Its **verdicts** carry the label "threshold
  rule not yet ratified" until the sign-off block in
  `results/current/solver_placement_generalisation_pilot_v1/THRESHOLD_RATIFICATION.md`
  is completed. The estimates and intervals do not carry that label: the rule is
  applied as a separate layer, so any revised threshold re-applies to the stored
  contrasts in seconds without re-running the pilot.
- The thresholds were frozen and checksummed *before* any locked-test state
  existed, which is the statistical requirement v2 failed. Ratification here is
  governance, not validity.
- This pilot does **not** rank placements, promote an objective, revive the
  coherence objectives, or authorise the sensor-count/objective sweep. A
  placement decision still requires a separate protocol.
- The live research axis is the solver, specifically the amplitude-adjusted
  nearest-signature matcher and its coupling to the separation objective. That
  coupling is now the only replicated interaction in the evidence base.
- Evidence: `results/current/solver_placement_generalisation_pilot_v1/`, report
  `solver_placement_pilot_v1_report.md`.

## 2026-08-26 — Canonical parent network for the Option B reduction study

**Purpose**

Build the common, provenance-preserving parent representation that
`map_reduced`, `exact_reduced` and `heuristic_reduced` must all descend from,
so reduction methods can later be compared without confounding them with
different source assumptions. Deliberately **no** hydraulic reduction: no
degree-2 contraction, parallel equivalence, dead-end pruning, demand
aggregation, sensor mapping or leak-candidate mapping.

**Source and experimental arms**

- Built only from the frozen snapshot `map_backed_titahi_bay_20260613`
  (`data/previous_generated/.../raw_gis/`), sha256-verified against its own
  `PROVENANCE.md` on every build. No live GIS fetch.
- The snapshot reproduces every raw/pre-reduction statistic in the checked-in
  n45/s12 `metadata.json` exactly, but is **not** a proven byte-exact ancestor
  of that dataset's 45-node/12-sensor selection. The two are therefore kept as
  separate arms: `data/current/...n45_sensors12/` remains the historical
  project baseline, and only the parent tree's own reductions are eligible for
  strictly controlled reduction-method comparisons.

**Pre-parent topology audit**

- *Parallel records.* 22 endpoint pairs carry more than one source record (2
  each). **None is a byte or geometry duplicate** — all 22 have distinct
  geometry, distinct asset IDs and distinct attribute payloads. Ten differ in
  GIS diameter, material or install year (distinct physical parallel records);
  twelve differ only in geometry and asset ID (undetermined). Three fall inside
  the study component, and all three differ in diameter: 150/100 mm STCL,
  250/50 mm PE100+PE80, and 250/180 mm PE100. The existing generator keeps only
  the shorter record, which for `PP0197` would discard the 250 mm record in
  favour of a 180 mm one — a materially different Hazen-Williams resistance,
  since `r ∝ D^-4.87`. The parent now retains **all** records under one
  `parent_pipe_id`; nothing is dropped.
- *Snapped self-loops.* All 426 records whose endpoints collapse to one node
  are sub-tolerance geometry fragments: median geometric length 0.49 m, max
  1.37 m, 423 of 426 under 1 m, total 215.71 m. All 426 have **distinct**
  geometries and **distinct** asset IDs, so they are short real connector
  segments (valve spool pieces, hydrant tees, short crossings), not repeated
  geometry. 188 land on parent nodes (144 distinct nodes) totalling 108.05 m —
  0.273% of the parent's 39,569.62 m. 194 create isolated raw nodes and are the
  sole cause of all 194 singleton components. Cleaning rule **CR-1** excludes
  them: their head difference is identically zero so they can carry no flow;
  they remove no connectivity (merging endpoints can only add it); and giving
  them distinct endpoints would fabricate a sub-tolerance node split producing
  pathological near-zero-length resistances. Every one is retained in
  `excluded_source_records.csv` with geometry and attributes.

**Component-selection verdict: A**

The 770-node component remains justified as the parent study network; no
fragment is merged. 1841 of the raw graph's edges lie outside it, but 1807 are
under 50 mm with a mean length of 4.6 m — property service laterals — against a
study component whose median diameter is 100 mm and mean pipe length 45.5 m.
Only 21 discarded edges are ≥100 mm, in 12 components. Of the 169 multi-node
components within 5 m of the study component, only 4 contain any pipe ≥50 mm.

Two source/boundary assets were found outside the study component and both are
recorded rather than merged:

- The **Gloaming Hill reservoir's own outlet manifold** (`PCC_PWRS261`) is a
  separate 7-node / 7-edge cluster of 150–250 mm CI/DI pipe, 18.55 m from the
  study component across a stretch the public GIS does not digitise. The
  canonical source node sits at a *Dead End* fitting 9.76 m from the tank. The
  manifold is **upstream of the fixed-head source boundary**, so under this
  project's single-source fixed-head model it is hydraulically inert; merging it
  would require fabricating a connector asset that does not exist in the source.
- The **Tuna Terrace reservoir** (`PCC_PWRS263`) cluster is only 1.52 m from the
  study component but belongs to the **Pikarere** DMA. Merging it would
  introduce a second source and change the stated single-source research scope.

This is a defensibility verdict for the stated research scope, not a claim that
the public GIS is complete or that the study component is the true DMA extent.

**Parent identities and provenance**

- `parent_node_id` `PN0000`–`PN0769` (source at index 0, remainder ordered by
  latitude then longitude) and `parent_pipe_id` `PP0001`–`PP0869` (ordered by
  node-index pair). Both deterministic for this frozen snapshot and independent
  of any reduced-network numbering. A `coordinate_key` (lat_lon at 7 dp) gives a
  numbering-independent cross-check. Wellington Water asset IDs are kept in
  separate columns and never overloaded as parent identities. Stability is
  claimed only within this frozen source, not across future live fetches.
- Record accounting closes exactly: 3158 raw line-part records = 872 mapped into
  the parent + 426 excluded (CR-1) + 1860 excluded (CR-3, outside the study
  component).

**Outcome**

770 nodes, 869 pipes, connected, 100 independent loops, 39,569.62 m of water
main. Attribute coverage: length and diameter 100% real, material 96.1% real,
install year 42.9% real, Hazen-Williams C 100% imputed from material profile.
Only the source/boundary node is protected; `PN0000` has **degree 1** and is
protected regardless, and every node's `hydraulic_reduction_eligibility` is
`undetermined_parent_roles_not_yet_defined` because parent demand/sensor/leak
roles do not exist yet. No demands, sensors or leak candidates were invented,
and zero demand was deliberately not assigned as a placeholder.

24 package validation checks pass; two independent builds from the frozen source
produce byte-identical artefacts and identical identities. The full regression
suite is unchanged against its pre-change baseline in this environment (25
failed / 380 passed / 11 skipped before; 25 failed / 397 passed / 11 skipped
after — byte-identical failure set, plus 17 new parent contract tests).

- Evidence: `data/network_design/titahi_bay_gloaming_hill/parent/`, dataset card
  `DATASET_CARD.md`, builder `scripts/network_design/build_parent_network.py`,
  contract tests `tests/test_canonical_parent_network.py`.

## 2026-08-26 — Controlled map_reduced arm and shared parent-coordinate roles

**Purpose**

Build the CONTROL experiment for the Option B reduction study: the existing
map-reduction methodology applied to the frozen canonical parent, plus the
shared experimental roles expressed in parent coordinates so every later arm
faces the same spatial support. Deliberately stops before any exact hydraulic
contraction.

**Locked hydraulic parent semantics**

The canonical parent's solver-facing graph carries exactly one hydraulic
representative per endpoint pair. That representative-only parallel handling is
recorded as a **canonical-parent modelling assumption for the core experiment**
and is shared identically by `map_reduced`, `exact_reduced` and
`heuristic_reduced`. `PP0197`'s representative was deliberately **not** switched
to its 250 mm alternate record: changing it would move the shared hydraulic
parent underneath every arm and would let `exact_reduced` use parallel-aware
physics while `map_reduced` used representative-only physics. The
non-representative records remain fully retained in parent provenance, and a
parallel-aware sensitivity study is left as possible future work.

**Controlled arm**

45 nodes / 61 pipes / 12 sensors / 10 leak candidates on 9 distinct nodes;
0.721273 L/s total base demand; hydraulic solve converges at residual
2.69e-13 in 188 iterations. The canonical parent is the only graph input and is
re-verified against its own `MANIFEST.json` before anything is produced; no GIS
reconstruction and no live ArcGIS access occur.

Scientific behaviour is unchanged because every step calls the existing
generator functions directly — `reduce_asset_graph_if_needed`,
`choose_sensor_nodes`, `build_nodes_dataframe`, `build_pipes_dataframe`,
`generate_demand_timeseries`, `generate_leak_tables` — in the generator's own
order at seed 20260606 with the historical package's configuration. The single
edit to the generator is additive: `attrs_from_path` now also records the
ordered path (`path_node_indices`, `path_parent_node_ids`,
`path_parent_pipe_ids`). No aggregated value changes and every existing output
column is untouched, because all consumers read edge attributes by explicit key.

**Parent identity carried, not inferred**

`parent_node_id` travels as a node attribute through the reducer's node copy and
through `relabel_nodes`, so the 0..44 relabelling never loses it. All 45 reduced
nodes resolve to exactly one `PN####` with no duplicates, and all 61 reduced
pipes carry an ordered parent path whose contiguity, endpoint agreement,
`PP####` resolution and summed length are validated against the canonical
parent. Nothing is matched geometrically.

**Shared roles in parent coordinates**

Roles were lifted through the crosswalk only: 45 comparison anchors, 44
experimental-demand nodes, 12 sensors, 9 leak-candidate nodes (10 candidate
records; `PN0466` carries two), 1 source/boundary. The protected set is exactly
the union of those roles — **45 protected, 725 not protected** — and every
applicable reason is recorded rather than only the first. No node is marked
exact-reduction eligible; all 770 record
`exact_reduction_eligibility = not_yet_determined_next_phase`. Topological class
is carried through from the parent package unchanged and kept separate.

**Demand semantics**

The lifted demands are **experimental control demands**, not a claim about real
water demand in Titahi Bay / Gloaming Hill. `experimental_demand = 0` on 726
parent nodes means no load was assigned under this controlled synthetic
experiment, not that true physical demand is zero. Totals reconcile exactly:
0.721273 L/s in both arms with 0.0 difference, and 0.0 maximum absolute
difference across all 336 demand states.

**Relationship to the historical n45/s12 package**

Distinct datasets, and deliberately not forced to match. The historical package
came from an uncommitted live GIS fetch and remains prior-project continuity
evidence; it is not the controlled arm's parent. The controlled arm's shared RNG
stream starts fresh because the raw-GIS ingestion draws now happen during parent
construction — the documented reason the two selections differ. Descriptively:
45/45 nodes, 61/61 pipes, 12/12 sensors, 12 vs 10 leak candidates, and by exact
coordinate 42 of 45 retained nodes, 11 of 12 sensor locations and 4
leak-candidate locations coincide. Node indices are meaningless across arms
since each relabels 0..44 independently. All of this is documentation only; no
geometric matching was used to define any controlled role.

**Outcome**

32 package validation checks pass; two probe builds with a pinned timestamp
produce byte-identical artefacts across every file, including `metadata.json`
and `network.json`. The canonical parent package, `data/current/**` and the
frozen raw GIS are unchanged.

- Evidence: `data/network_design/titahi_bay_gloaming_hill/map_reduced/` and
  `.../parent_experiment/`, builder
  `scripts/network_design/build_map_reduced_controlled.py`, contract tests
  `tests/test_controlled_map_reduced_arm.py`.

## 2026-08-28 — Controlled leak-localisation estimator validation (Phase 8)

**Question and frozen protocol**

Test whether network representation alone changes leak localisation when every
arm receives exactly the same canonical-parent nonlinear truth and noise. The
preregistration was written before gates or results and is retained as
`localisation_validation/PREREGISTRATION.json` with SHA-256
`2F9973CD6448B6EE2550920BC9512DD0E7B07F14A3CAE3894CA862C10F0E93B4`.
The five existing estimators were NNLS/BVLS, nearest signature, Ridge, LASSO,
and the known-magnitude Oracle matched filter. Ridge and LASSO kept the frozen
raw-column settings of relative alpha `1e-4` and alpha `1e-6`; no column
normalisation or estimator redesign was introduced.

**Scope and gates**

- 336 controlled demand states; 9 unique parent locations and 10 raw candidate
  records; 12 sensors.
- Single leaks at 5%, 10%, and 20% of each state's total controlled
  consumption.
- No-noise observations plus 30 replicates of 0.1 mm Gaussian sensor noise,
  generated once and shared across Parent, Exact, and Map.
- 9,072 canonical-parent nonlinear leak scenarios, 281,232 primary
  unique-location observations, and 4,218,480 raw estimator rows.
- Gates A, B, and C passed; the full Parent/Exact equivalence audit passed.

NNLS and LASSO sometimes split coefficients differently across raw duplicate
records C6/C9, both at `PN0466`. Singleton scores, duplicate-class totals,
unique-location rankings, supports, and metrics matched. Treating the arbitrary
duplicate allocation as a raw-rank failure would have contradicted the frozen
equivalence-aware primary estimand, so the raw mismatch is retained as audit
evidence rather than promoted into an artificial gate failure.

**Headline unique-location Top-1 at 0.1 mm noise**

| Estimator | Parent | Exact | Map | Map minus Parent |
| --- | ---: | ---: | ---: | ---: |
| NNLS/BVLS | 0.529 | 0.529 | 0.327 | -0.202 |
| Nearest signature | 0.598 | 0.598 | 0.436 | -0.162 |
| Ridge | 0.302 | 0.302 | 0.361 | +0.059 |
| LASSO | 0.531 | 0.531 | 0.326 | -0.206 |
| Oracle matched filter | 0.666 | 0.666 | 0.133 | -0.533 |

H2 (nearest signature is most robust) was not supported because Ridge improved
more. H3 (all amplitude-sensitive methods degrade under Map) was not supported
because Ridge improved. H4 was supported: Map C1 Top-1 was 0.118 versus 0.341
for the other locations. H5 was supported: Map C2/C8 cross-confusion was
0.00739 versus 0.000112 for Parent. H6 was supported: Map was below Parent in
1,427 of 1,680 state-estimator rows.

**Runtime, determinism, and boundary**

Parent truth generation took 10,552.1 measured seconds and the inverse stage
took 785.7 seconds. The retained raw arrays have the declared shapes and finite
sample checks, every solver arm reports zero fallbacks and zero unconverged
cases, and the independent determinism check passed for noise plus the base and
five selected truth states. The optional within-arm nonlinear diagnostic was
deferred because it would require 18,144 additional non-primary solves; inverse
runtime is not a substitute because every inverse matrix is 12 x 10.

At the Phase 8 boundary this evidence supplied decision inputs but made no
heuristic-reduction go/no-go decision. It did not modify the canonical parent,
the controlled Map/Exact arms, frozen protocols, or `data/current/**`. The
Phase 9 entry below records the subsequent Outcome A decision.

- Evidence:
  `data/network_design/titahi_bay_gloaming_hill/localisation_validation/`.
- Builder: `scripts/network_design/build_localisation_validation.py`.
- Shared methods: `scripts/network_design/localisation_validation.py`.
- Contract tests: `tests/test_localisation_validation.py`.

## 2026-08-28 — Exact-sufficiency closeout (Phase 9)

**Decision criteria and evidence gap**

The fidelity, runtime/manageability, complexity, and research-value criteria
were written to `phase9_decision/DECISION_CRITERIA.json` before the supplemental
benchmark. All eight upstream evidence manifests verified. Phase 8 had measured
canonical-Parent truth generation (10,552.1 s for 9,072 scenarios) and inverse
evaluation, but its 12 x 10 inverse timings could not answer the hydraulic
network-speed question and it had no matched Exact/Map truth timing.

**Small matched benchmark**

Phase 9 reused the frozen arm loaders and changed no scientific input. It timed
base plus states 195 (minimum demand), 34 (upper-middle/median demand), and 114
(peak demand), with one baseline and nine unique-location 10%-leak solves per
state. Three repetitions used a monotonic wall clock, one unmeasured warm-up per
arm, and deterministic arm-order rotation. Median 40-solve suite times were
44.739 s for Parent, 0.589 s for Exact, and 0.242 s for Map: observed speed-ups
of 75.95x and 184.84x relative to Parent. These are empirical ratios, not
asymptotic claims. An Exact 337 x 11-solve planning projection is 54.2 s; it is
not a measured full sweep.

**Scientific closeout and Ridge interpretation**

Exact passes hydraulic, sensitivity, ambiguity, deduplicated rank, primary
point and shortlist/set localisation, magnitude, state, and noise checks.
Secondary raw-record LASSO/NNLS summaries can differ because coefficient mass
between C6 and C9 at the same Parent node is non-identifiable; primary
unique-location rankings and metrics match.

Ridge's noisy Map-minus-Parent Top-1 gain (+0.059) is not broad: C2, C8,
C6/C9, and C7 improve while C1, C3, C4, C5, and C10 deteriorate. Across states,
253 improve and 83 deteriorate, but no-noise Top-1 falls from 0.889 to 0.444,
Top-5 under noise falls from 0.787 to 0.701, and median relative coefficient
error worsens from 0.770 to 0.957. Physical-distance summaries improve, showing
that different metrics can move in different directions. The evidence supports
an estimator-dependent interaction with the misspecified matrix but does not
isolate one causal mechanism.

**Decision**

Outcome A: stop at exact reduction. The 179-node `exact_reduced` arm is the
recommended representation for downstream controlled work. No remaining
workflow is materially blocked, and the approximation, objective-selection,
ordering/search, validation, and reporting burden of a new heuristic arm is not
justified. Phase 10 is neither scientifically nor computationally necessary for
the stated project objective and was not implemented.

- Evidence: `data/network_design/titahi_bay_gloaming_hill/phase9_decision/`.
- Builder: `scripts/network_design/build_phase9_decision.py`.
- Pure helpers: `scripts/network_design/phase9_decision.py`.
- Contract tests: `tests/test_phase9_decision.py`.
- Workstream index:
  `data/network_design/titahi_bay_gloaming_hill/NETWORK_REDESIGN_MANIFEST.json`.
  Its companion `NETWORK_REDESIGN_CLOSEOUT.csv` is the final report-ready
  Parent/Exact/Map table. The `heuristic_reduced/` directory contains only an
  inactive explanatory README; no Phase 10 scientific output exists.

## 2026-09-07 — S2 final integration and locked Phase 6 evaluation

**Integration**

`s2-research-final` was created directly from `main` and merged the network
exact-reduction and point-estimation validation workstreams. During integration,
3,893 inherited deletion paths were restored from `main`; frozen research
evidence remains present and was not rewritten. The integrated source commit
for the locked run is `c3c1ddfa34b3c5e7dd9d5a8eda793c4fa6494800`.

**Single authorized locked run**

The post-merge evaluation was invoked exactly once on 2026-09-07, starting at
13:06:48 +12:00 and completing at 16:55:16 +12:00 (13,706.6 seconds):

`python scripts/benchmarks/run_point_estimation_matrix.py --full --output-root results/workstreams/s2_research_final_locked_evaluation_20260907 --phase phase6_merge --workers 24`

It generated 1,227,600 raw rows across 2,325 work units and 167,501,799
hydraulic evaluations. The run manifest records a 45-node network, 12 sensors,
44 candidates, and passing noise-pairing, case-identity, tie-RNG, and
parameter-mismatch controls. The retained compressed raw result is
`results/workstreams/s2_research_final_locked_evaluation_20260907/titahi_bay_gloaming_hill_n45_sensors12/raw/phase6_merge/point_estimation_matrix_raw.csv.gz`
with SHA-256
`BC649BF310AB245A3359CEBFF3245BB7219B68FA6A87E65EDEC9071B000EF725`.

**Delta handling**

The rerun summary differs from the earlier Phase 6 output in 185 selected
summary fields (largest absolute delta 0.238484848484848). These deltas are
retained for follow-up review and were not incorporated into existing headline
claims, result indices, or correction records. In particular, the standing
`k=4` versus `k=10` support-size question remains unresolved and unchanged by
this integration.

## 2026-09-07 — Packed-network nonlinear versus linear comparison

A separate exploratory post-merge package combined the two S2 workstreams
without altering either frozen evidence source. Retained nonlinear observations
from the 770-node / 869-edge canonical Parent were evaluated with the
`s2-research` exhaustive nonlinear one-sparse estimator on the proven equivalent
179-node / 259-edge Exact representation. The linear comparator was the retained
Parent-arm exhaustive nearest-signature ranking. Both methods received the same
observation and retained noise realization for every paired case.

The comparison covered the Phase-9 minimum-, median-, and peak-demand states
(`195`, `34`, `114`), all nine distinct leak locations, 5%, 10%, and 20% demand
fractions, one clean case, and three retained 0.1 mm noise realizations per
state/location/magnitude combination. It produced 324 cases per estimator and
52,106 nonlinear hydraulic evaluations in 1,972.2 seconds. No nonlinear fit
failed the relative hydraulic-continuity contract.

Both methods achieved 1.000 exact-location and within-one-hop accuracy without
noise. With 0.1 mm noise, exact-location accuracy was 0.630 for linear nearest
signature and 0.626 for nonlinear one-sparse; within-one-hop accuracy was the
same as exact accuracy for each method in this three-state sample. Median
relative magnitude error was 0.102 versus approximately zero without noise and
0.450 versus 0.091 with noise, for linear versus nonlinear respectively. These
are exploratory representative-state results, not a replacement for the locked
matrix or a new headline claim.

- Evidence and figures:
  `results/final/nonlinear_vs_linear_packed_network/`.
- Reproduction entry point:
  `scripts/benchmarks/run_final_packed_network_comparison.py`.
- Source commit recorded at run time:
  `09b4e546f9cfa4243c94ee44f0e39e256d2460f6`.
- The standing `k=4`/`k=10` and support-threshold questions remain untouched.

## 2026-09-07 — Post-merge blindspot pass on `s2-research-final`

A read-only audit of the merged branch (three parallel reviews covering the
network-redesign workstream, the point-estimation-validation document and
final packed-network deliverable, and repository/test hygiene) found nine
issues, ranked by severity, and fixes were applied for all but the two most
severe gated behind further triage:

- **Test-count claims corrected.**
  `docs/NETWORK_REDESIGN_COMPLETE_RESEARCH.md`'s Phase-9 closeout table
  claimed "17 passed" / "169 passed" for `tests/test_phase9_decision.py` and
  the combined six-file Phase-8/9 regression; a live rerun of the doc's own
  §14.3 commands on unchanged test files gives 20 and 189. Corrected in
  place with a dated provenance note. The full-suite row was refreshed
  (707 passed / 7 pre-existing failures / 0 skipped, from 570/21/11) with an
  explanation that the branch has since merged in the
  point-estimation-model-validation workstream's five additional test files;
  the original snapshot predates that merge rather than being wrong when
  written.
- **Self-flagged correction threaded through to the conclusion.**
  `docs/Point-Estimation Model Validation.md` correctly recorded (§115's
  correction box, ~line 3344) that the validated Jacobian moves NNLS/BVLS's
  `N2` (nonlinear-clean) arm by −22.5%, not just the `N3` (clean-linear) arm
  — but §116, §137 item 15, and the one-paragraph final conclusion (§138)
  still described the withdrawal as clean-linear-only. All three now state
  the corrected scope. A one-decimal rounding slip in the same correction
  table (−22.6% against a source CSV value of −22.5%) was fixed in the same
  pass.
- **`raw_exact_accuracy` vs. `top_1_recall` divergence documented.** The
  `NN0` cell (matched, no-noise) shows a 9-point gap between these two
  metrics, caused by tie-broken prediction scoring versus rank-inclusive
  scoring on a cell with a 29.5% structural-tie rate
  (`experiment_matrix.py:994-1025`). Confirmed the workstream's own
  `analysis/RESULTS.md` already cites the correct, more conservative
  `raw_exact_accuracy` for this cell — no report change needed — and added
  an explanatory note at §76 in the validation doc so a future citation
  does not use the inflated figure instead.
- **Reading-path links added.** `docs/Point-Estimation Model Validation.md`
  (spaced filename, previously unlinked from any canonical document) is now
  referenced from root `README.md`'s Documentation list and
  `PROJECT_GUIDE.md`'s Detailed records.
- **Reproduction note added.** `docs/REPRODUCTION.md` now documents that a
  poisoned local temp directory (leftover unreadable sibling entries under
  `%TEMP%\pytest-of-<user>` on the machine this audit ran on) can produce
  dozens of spurious `PermissionError` failures, and recommends
  `--basetemp` on a full run before treating a high failure count as a
  regression.
- **Non-portable hardcoded path removed.**
  `scripts/generate_realistic_map_network.py` set a macOS/Linux-style
  `/private/tmp/...` `MPLCONFIGDIR` default; replaced with
  `tempfile.gettempdir()`.
- **Large non-LFS binaries — decision: accept, do not rewrite history.**
  `results/workstreams/point_vs_set_estimation_v1*/`,
  `results/workstreams/point_estimation_model_validation_v1/`, and
  `results/workstreams/s2_research_final_locked_evaluation_20260907/`
  together hold roughly 980MB of `.npy`/`.csv.gz` evidence committed as
  plain Git blobs rather than LFS objects, inflating `.git` to ~3.8GB. All
  commits at and before `cbe9635` (current HEAD at the time of this audit)
  predate this rule. Not rewritten: the branch is already pushed to
  `origin/s2-research-final`, no blob exceeds GitHub's hard size limit, the
  data is byte-correct regardless of storage backend, and a history rewrite
  this close to submission risks the evidence-preservation guarantees the
  `s2-research-final` merge itself protected, for a purely operational
  payoff — and would force anyone else's clone to be redone. `.gitattributes`
  now routes matching future files under these three paths through LFS so
  the gap does not grow further. Flagged to Tharun as a heads-up (his clone
  is affected by the existing blobs regardless of any future rewrite), not
  as a blocking research decision. Candidate for a post-submission history
  rewrite if repository size becomes a practical problem.

**Both remaining gate items were investigated and written up as diagnostics.
Kevin's decision, given the two findings below: close out k=3 now and write
the network-redesign, point-vs-set, and final packed-network sections of
`PROJECT_GUIDE.md`/`README.md`; hold only the point-estimation-model-
validation section until Tharun rules on the 185-field delta, since that is
the section actually exposed to that open number.**

- **`phase6_merge` 185-field delta — still open, blocks the point-
  estimation-model-validation section only.** Not reproducible from retained
  evidence. Four independent comparison methodologies against the original
  Phase 6 tables all found genuine differences in the same broad area (a few
  hundred to several thousand fields, depending on which columns and tables
  are included) but none matches "185 fields, largest absolute delta
  0.238484848484848" exactly, and no comparison script or output backing
  that specific number is retained anywhere in the repository. Not shown to
  be wrong — shown to be currently unverifiable. Full writeup:
  `results/workstreams/s2_research_final_locked_evaluation_20260907/phase6_merge_delta_diagnostic.md`.
- **`OPERATING_KS`/k=3 — closed out.** `OPERATING_KS` changed from
  `(1, 5, 10)` to `(1, 3, 5, 10)` in commit `0bc29a5` (2026-08-20), 51
  minutes after the constant and its guarding test were first introduced, in
  the same working session the whole figure suite was authored in — reading
  as a figure-design decision made once, not a later selective edit. The
  regression test guarding the constant then silently disagreed with it (and
  would have failed if run) for about two and a half weeks until the
  `s2-research-final` merge commit (`c3c1ddf`) quietly updated the test to
  match, with no note; that silent-drift *process* gap is flagged separately
  in `docs/REPOSITORY_MAINTENANCE.md` as a standing-rule candidate, since it
  is the second instance of this exact pattern on this branch (the other
  being the NETWORK_REDESIGN test-pass-count finding above). The content
  question is resolved: `OPERATING_KS` is a denser reporting sweep across the
  coverage-burden trade-off curve, additive only and applied uniformly
  across `dfig05`/`FIGURE_04`/`PFIGURE_04` — it does not alter any existing
  k's reported value. Full writeup:
  `results/workstreams/point_vs_set_estimation_v1/operating_ks_k3_diagnostic.md`.


## 2026-09-12 - Representation execution and blindspot audit

**Executed scope and provenance**

E1-E4 completed on `s2-research-final`, source HEAD
`d176f7c465571ed03884227adfb0fd51ba0dde32` plus recorded working-tree hashes.
There was no staging, commit, or push. The user's execution brief requested
Phases 1-3, followed by a broad document/results audit and paper figures.

- Both toy estimators recovered 12/12 locations. E2 is 179-to-179, including
  the original 1,296-row pilot prefix; the pilot was already the same-network
  baseline, despite the initial brief's suggestion that it had not started.
- The first extension attempt used a different numerical environment and was
  stopped after 260 additional rows. Those rows remain in the unchanged aborted
  `results/representation/E2_extended_20260912/case_results.csv` and separately
  in `results/representation/execution_20260912/excluded_extension_rows.csv`
  (SHA-256 `acc738e7073f8c4e725301268d8a41e0270ef93233024e489f8b5a624495ee67`).
  They are excluded from all completed-study results.
- The user approved `e3_equivalence` and `resume_environment_changed`. The
  replacement `E2_matched_20260912/` used the pilot's CPython 3.12.10,
  NumPy 2.5.1 / SciPy 1.18.1 environment and retained its original rows exactly.
- E2, E3, and E4 each contain 3,456 rows, with 108 cases, two estimators,
  one noiseless observation and three replicates at five positive noise levels.
  All arms share candidate identities, 12 sensors, and paired noise hashes.
- E2/E3 recover 81/81 retained noiseless cases per estimator; E4 recovers
  54/81. E3 passes 3,456 paired equivalence comparisons, with no mismatch
  outside permitted mutual ties and clean-signal error at most
  `4.163336342344337e-17 m`. The full results and denominator-labelled metrics
  are in `PROJECT_GUIDE.md`; source hashes are in
  `results/representation/execution_20260912/phase2_completion_audit.json`.
- The staircase plots all 610 retained structural operations and keeps Map
  outside the exact ladder. Crosswalks explicitly cover all 770 Parent nodes
  for each comparison. The broader predeclared E5 hydraulic/rung sweep remains
  unexecuted; the narrower execution brief did not request that sweep.
- Phase 3 postprocessed saved rows only. Parent pipe-path distance, Top-3,
  supplementary Top-5, existing cosine-0.98 signature families, magnitude error,
  and runtime are saved. Signature families are post-hoc diagnostics, not
  reduction-node clusters. Candidate headline claims remain labelled as such.

**Blindspot findings and supported corrections**

The audit inventoried all 232 tracked Markdown documents and scanned explicit
local Markdown links and literal repository paths. Active guides and the
representation result chain were reviewed in depth; historical appendices and
other workstream reports were sampled, not independently revalidated claim by
claim. Existing reports/protocols and Stage-0 inventory remain historical
snapshots. Missing local-only archive paths are not silently reconstructed.

Independent recomputation of all 10,368 E2/E3/E4 rows found no missing or
repeated keys, noise-pairing discrepancies, or exact/Top-3 scoring disagreements.
Graph distances recomputed directly from Parent pipes and magnitude summaries
agree within floating-point rounding. The audit is reproducible with
`scripts/representation_study/audit_execution.py`; its JSON/CSV evidence is
under `results/representation/audit_20260912/`.

Two metadata statements were overbroad: inner `CountingSolver` calls are not
individually gated, and `n_solver_calls_total` counts search-probe calls without
separate winning-fit verifier calls. Completed manifests were preserved;
`metadata_clarifications.json` records the correction. Future manifest wording
is corrected. Winning-fit checks, numerical thresholds, and acceptance rules
are unchanged. Per-trial elapsed runtime includes verification but carries host-
load effects, so these data are not a controlled cross-arm speedup benchmark.

The fresh `e2-precision` CLI route previously tried to read a required cache
before generating one. It now calls the existing precision routine into its
own `E2/` package, keeping the E2 inverse manifest separate. Tests verify fresh
routing and gate-failure recording without rerunning numerical experiments.

Documentation now distinguishes the historical n45 benchmark from controlled
Map, incorporates completed E1-E4 results, records the excluded attempt, labels
historical S2/Regression scope, and provides executable fresh-run and read-only
postprocessing commands. No frozen protocol or result report was rewritten.

Nine additional paper candidates cover confusion matrices, distance and signed-
magnitude ECDFs, noise-by-magnitude heatmaps, state variation, projected spatial
accuracy, and SNR. They reuse design ideas from the packed-network and point-vs-
set figure folders, retain P4P styling, and export PDF/SVG/350-dpi PNG with
on-disk source tables, full captions, and hashes under
`results/representation/publication_20260912/`. They are manuscript candidates,
not journal-final assets or new pre-registered claims.

**Verification and unresolved boundaries**

Targeted CLI/gate/cross-runner tests: 10 passed. Full audit suite: 751 passed,
7 failed (missing WNTR, missing EPANET v1 evidence, and existing frozen Phase-2/3
source mismatches), compared with 749 passed / the same seven failures before
the two new routing tests. No recorded assertion was changed to hide failures.
The current test log is `results/representation/audit_20260912/full_pytest.log`.

The older k=4/k=10 operating-point inconsistency, unverifiable exact 185-field
locked Phase-6 delta claim, unratified solver-placement thresholds, and deferred
large-scale tier remain open. This audit neither chooses a new threshold nor
reruns any locked partition to settle them. All protected file hashes recorded
at representation-session start remain unchanged. Full audit coverage and
remaining findings are recorded beside the audit outputs.

## 2026-09-15/16 - Predeclared E5 exact-reduction staircase, Stage 1

E5 was predeclared alongside E1-E4 but the 2026-09-12 execution brief did not
request it, so four documents recorded it as outstanding. This session executed
Stage 1 (A-G). It closes a declared gap rather than adding scope: a
pre-registered experiment run late. `docs/STAGE1_PREDECLARATION.md` was not
edited; its SHA-256
`b4ce5b62caeec3d533a26bc8e4242400bc2d3c8f8ae6acce9d9c646c606ac88d` was verified
before and after. Evidence is in `results/representation/e5_20260915/`; the
execution record is `docs/E5_CLOSEOUT.md`. Stage 2 diagnostics are outstanding,
so E5 is executed, not closed.

**Order of work, and what each stop decided**

- The brief was staged with hard stops, and two of them changed what ran next.
  Read-only feasibility scoping came first and caught a design error before any
  code was written: the intended plan assumed the reduction ran as three
  sequential passes and would have snapshotted at phase boundaries.
  `ExactReducer.run()` is one repeating loop that re-checks four operations in
  priority order, so the types interleave throughout - 50 maximal same-type runs
  across the 610-operation log - and no phase boundary exists. Rungs were
  therefore resolved by node count, as the predeclaration already specifies.
- Rung resolution used `node_count(k) = 770 - (prunes + series in the first k
  operations)`, verified for all 610 steps, reading the existing operation log
  with no re-run. All six declared targets were hit exactly, and in each case
  the first prefix reaching the target was already a non-`merge_parallel`
  prefix, so the interior-rung exclusion never had to skip anything: k = 0, 209,
  312, 413, 512, 610 for 770, 561, 466, 370, 275, 179 nodes.
- Implementation was one guard in `ExactReducer.run()`:
  `stop_after_operations: int | None = None`, 12 insertions and 2 deletions in
  `scripts/network_design/exact_reduction.py`. Default `None` preserves prior
  behaviour; `run(stop_after_operations=610)` returns nodes, edges, operations
  and `final_node_status` identical to `run()`, and the existing 66 tests in
  `tests/test_exact_network_reduction.py` pass unchanged. Breaking the loop
  externally and calling private methods was rejected: snapshots had to come
  from the same machinery that produced the validated 179-node network.
- A cost probe preceded the full sweep and paid for itself twice. It established
  by code reading that noise replicates add zero hydraulic solves for the linear
  estimator, which settled the broad-versus-narrow grid question at no cost, and
  it surfaced the k=0 nonlinear problem - one trial unfinished at 19+ minutes -
  before an unbounded overnight run could consume it.

**What ran, and the results**

- Stage 1C wrote six rung packages with node and edge lists and a 770-row
  parent-to-rung crosswalk each. Per-rung assertions - 9 candidates, 12 sensors
  and the source alive, 770 crosswalk rows without duplicates - passed at every
  rung. All candidates and sensors are in the protected set and appear in no
  removal operation, so there is no candidate-coverage loss anywhere on the
  exact ladder. That inverted the expected result before anything was solved:
  E5 became a verification experiment, not a tradeoff curve.
- Stage 1D, the predeclared forward-map identity gate, passed at all six rungs.
  Worst case `4.163e-17 m` against the `1e-9 m` threshold over 7,776
  comparisons; wall-clock 819.6 s. The k=0 value `4.163336342344337e-17 m` is
  bit-identical to the `maximum_clean_error_m` already recorded by the approved
  `e3_equivalence` gate, computed there by a different implementation.
- Stage 1F-a ran the linear broad grid at 1,728 trials per rung, 10,368 total,
  in 1,165.2 s. Every metric is identical across the six rungs to 12-13
  significant figures, and joining the per-trial tables on
  `(case_id, sigma_mm, replicate)` gives 1,728 of 1,728 identical predicted
  locations at every rung. This follows directly from the gate: the linear
  estimator scores only against sensor delta-H, so identical delta-H gives
  identical ranks. Pipeline cost fell 658.2 s to 4.8 s, 137x, measured
  sequentially, while accuracy did not move.
  [2026-09-16] The k=0 end of this timing (658.2 s) is superseded by the
  retained-noise-bank rerun's 450.1 s (90.7x overall) — this run's k=0
  overlapped the 1F-b sequential runner as a competing process, while the
  rerun was the sole workload; see E5_CLOSEOUT.md §6.3.1.
- Stage 1G solved all 611 prefixes at demand states 0 and 114 in 637.7 s. Max
  retained-node head error versus parent is `1.08e-19 m` and `3.47e-18 m` - the
  same family of quantity as the historical full-state `2.602e-18 m`, not the
  case-specific sensor-delta-H figure. Exactness therefore holds at every
  prefix, not only at the six sampled rungs. `map_reduced` sits at `0.382 m` on
  the same axes, read from existing locked evidence and not recomputed.

**k=0 non-convergence and the retained timeouts**

The nonlinear spot-check completed 9/9 trials at k=610 (mean 9.3 s of estimator
time), 9/9 at k=512, 9/9 at k=413, 8/9 at k=312, 3/9 at k=209, and **0/9 at
k=0**, where all nine trials hit a declared 45-minute per-trial cap. Every trial
that returned a prediction recovered the true location. The defensible wording
is about the budget tested, not convergence in principle: exhaustive nonlinear
one-sparse search did not complete within a 45-minute per-trial budget at parent
scale in 9 of 9 trials. The k=0 timeouts reached 223-249 evaluations against
170.4 for a completed k=610 trial, so they were still searching, not merely slow
per evaluation.

> **Superseded 2026-09-21.** Both claims in this paragraph are withdrawn. Every
> rung was re-measured sequentially, BLAS-pinned, with no cap: **9/9 complete at
> all six rungs**, 54/54 clean, 54/54 correct. The completion figures above were
> artefacts of a 45-minute cap applied to trials running 24-at-a-time on a
> 20-core machine. The "still searching" inference compared two non-equivalent
> counters (kept-fit residual calls vs. all solver calls); evaluation counts are
> in fact flat across the ladder, 172–223. See the 2026-09-21 entry.

Retention discipline held. All 16 timed-out trials stay in the denominator with
their elapsed time and the evaluation count reached; none was retried, no
tolerance was lowered, no case or network was substituted, and the unflattering
magnitude-error mean (6.59 against a median of 0.70) is reported rather than
smoothed.

**Execution-mode caveat on the nonlinear timings**

k=610, k=512, k=413 and the first three k=312 trials ran sequentially. The
remaining 24 trials - k=312's last six, all of k=209, all of k=0 - ran 24-way
concurrent after the sequential runner was stopped, to finish inside a
requested window. At k=312 the same rung averaged 289.7 s sequential against
938-2,702 s concurrent, roughly 5x inflation from CPU and cache contention on 28
logical cores. The sequential rows are usable as per-network runtimes; k=209 and
k=0 have none. Re-measuring those two sequentially is a Stage 2 item.

**Interpretation decisions and comparability**

E5's text is silent on four points, and the decisions taken are recorded in
`docs/E5_INTERPRETATION_NOTE.md`, written 2026-09-16 after execution and
explicitly not presented as pre-registered: gate aggregation (max over all 1,296
values per rung), the scope of "the full section 2 grid" (broad, 1,728 trials),
the empty-k edge case (never fired), and the treatment of the budget overrun
(recorded as a finding, bounded by the declared 45-minute cap).

One comparability limit must travel with every E5 accuracy number. E5
re-implements the trial loop because `study_context()` knows only the three
named arms, and it drew its own sigma = 0.1 mm noise from the exploratory
generator instead of the retained Phase-8 `noise_realizations.npy` bank, with
linear tie priorities keyed differently from `estimators.linear_priorities()`.
In the one directly comparable cell - k=610, 0.1 mm, retained magnitudes, 243
trials - E5 records 143/243 exact hits against the published 153/243. E5's
absolute accuracy figures are a different noise realisation of the same grid and
must not be differenced against E2/E3/E4. The invariance finding is unaffected:
every rung consumed identical noise vectors and identical tie keys.

**Outstanding**

Stage 2 diagnostics are listed in `docs/E5_CLOSEOUT.md` section 8: the magnitude
relative-error tail, reconciling the Stage 1D and 1G error floors, the state-114
versus state-0 ratio, and the nonlinear runtime re-measurement. The first could
still change how a declared metric is reported, so E5 must not be cited as
closed. No staging, commit, or push was performed in this session.

## 2026-09-16 — E5 retained-noise-bank comparability rerun

This entry supersedes only the preceding E5 **linear comparability** caveat.
The original package at `results/representation/e5_20260915/` remains intact
historical evidence; the new linear authority is
`results/representation/e5_rerun_noisebank_20260916/`.
**Stage 1 (A–G) executed; Stage 2 diagnostics outstanding.**

The rerun started from source HEAD
`3837559464247e6601c7b1c0a8c240742140a558` on `s2-research-final`, using
CPython 3.12.10, NumPy 2.5.1, and SciPy 1.18.1. The frozen predeclaration hash
was unchanged before and after:
`b4ce5b62caeec3d533a26bc8e4242400bc2d3c8f8ae6acce9d9c646c606ac88d`.
The retained noise bank had shape `(336, 30, 27, 12)`, dtype `float32`, and
SHA-256
`819943fda9cfd29390c4655b35cf8a72794de7f2077f9744e0cf0c32386ddcf6`.
The runner validated the complete state/scenario/replicate mapping and all 243
unique retained trial indices before any solve.

The six rungs then ran sequentially in the declared order. Pooled Top-1 macro
was `0.4739583333333333`, Top-3 was `0.6643518518518519`, pipe-path distance
median/p90 was `146.72 / 2362.85 m`, and magnitude relative-error mean/median
was approximately `6.655812 / 0.703815` at every rung. Rung wall-clock times
were 450.1, 282.5, 239.8, 148.1, 14.7, and 5.0 seconds from k=0 through k=610,
a 90.7× endpoint pipeline-cost ratio. All 1,728 trial predictions, flags, and
ranked decisions were invariant across all six rungs; estimated magnitudes
differed by at most `7.97e-16` from the k=0 rows.

At k=610, the retained 0.1 mm, retained-magnitude subset reproduces E3:
243/243 predicted locations, exact flags, Top-3 flags, and distances match;
both have 153 exact hits and 197 Top-3 hits. The rerun's mean distance is
`501.4708230452675 m` versus E3's separately reduced
`501.47082304526754 m`, a one-ULP aggregation-order difference with identical
trial distances. The classification is **REPRODUCES**.

The original 143-hit result was decomposed without new nonlinear or E1–E4
solves. Retained noise plus the original E5 tie key yields 152 hits (+9); using
the E3 tie key then yields 153 (+1). The reverse-order decomposition cannot be
recovered because the original run did not save candidate scores. The shared
estimator helper now drives both the E3 production path and E5 rung loop, and
the rerun saves full candidate scores, near-tie IDs, tie keys, and priorities.

The nonlinear trials were not rerun. Their summary was regenerated from the
retained JSONL rows with the misleading
`mean_wall_clock_completed_seconds` key renamed to
`mean_estimator_internal_seconds_completed`; an automated comparison confirms
that all other fields and values are unchanged.

A saved-data-only diagnostic tested the two visible `efig05` runtime steps.
The k=245→246 and k=463→464 transitions are both `contract_series` operations
inside uninterrupted `contract_series` runs, with state-paired runtime ratios
0.736/0.789 and 0.417/0.443. The steps therefore do not align with
operation-family boundaries and are most consistent with solver-internal
behaviour. No supplementary figure was made; only the existing catalog caption
was corrected, and the original image bytes were unchanged.

No Stage 2 analysis was begun. No file was staged, committed, or pushed.

Verification used the maintained `.venv`: the E5/representation regression
subset passed 9/9, changed-file Ruff passed, and `git diff --check` passed. The
full repository run was 756 passed / 5 failed. Those failures are outside E5:
two require the intentionally absent EPANET-v1 evidence package, two are the
recorded frozen Phase-2/3 source-hash mismatches, and one is the existing SciPy
NNLS iteration-limit failure. The count improves on the documented 7-failure
baseline because WNTR is available in this environment; no frozen expectation
was altered. Full-tree Ruff reports the documented legacy surface (621
findings), while every file changed for this rerun is clean.

## 2026-09-16 — E5 Stage 2 tail diagnosis and k=0 tractability check

Stage 2 followed the required order. Decisions 5 and 6 were first appended to
`docs/E5_INTERPRETATION_NOTE.md`; the existing Stage 1 timeline was then
classified before any conditional compute, and the saved-artifact tail analysis
ran only after the required k=0 sequential measurement had started. All new
evidence is under `results/representation/e5_stage2_20260916/`; no existing E5
artifact or frozen authority was changed.

The Stage 1 nonlinear timeline classifies every one of the nine k=0 and nine
k=209 trials as `CONTENDED`, because they overlapped the recorded 24-way run.
The first three k=0 trials in original manifest order were therefore measured
once, strictly sequentially, with the unchanged worker and 45-minute cap.
PN0399 completed in 1951.7 s estimator time (252 evaluations), PN0048 completed
in 866.1 s (97 evaluations), and PN0609 timed out after 2732.6 s wall time and
663 evaluations. No other Python experiment process was observed, but 13
system-CPU samples reached at least 25%; the precommitted outcome is
`NOT_CLEAN`. It was not rerun. Item B remains unresolved.

The magnitude analysis retained all 1,728 k=610 trials and preserved the
unconditional headline: mean 6.655812, median 0.703815, IQR 1.356619. The top
decile contributes 86.1% of the total relative-error sum and is jointly
concentrated in wrong-location, high-noise, and smallest-magnitude cases; both
large absolute error and small true magnitude contribute. E2, E3, and E5 share
the tail, E4's is more severe, and E5 k=610 matches E3 trial-for-trial, rejecting
exact reduction as the cause. Saved sensitivity matrices support weak-column
compensation specifically in the tail. Item A is resolved; Stage 2 is partially
complete and E5 remains not closed.

## 2026-09-16 — E5 final read-only checks and closeout

Four saved-artifact checks completed without a hydraulic solve or experiment
rerun. New JSON evidence is under
`results/representation/e5_closeout_20260916/`; the Stage 1, retained-bank, and
Stage 2 packages remain unchanged.

- **CPU attribution:** `UNDETERMINABLE`. The retained telemetry contains 89
  system-wide CPU samples, including the 13 samples at or above 25%, but no
  runner/worker per-process CPU. The run also did not record OMP, MKL,
  OpenBLAS, or NumExpr thread variables or the BLAS backend. No residual CPU
  attribution is possible. The recorded Stage 2 outcome remains `NOT_CLEAN`.
- **Magnitude designation:** `PREDECLARED_EXPLORATORY`.
  `STAGE1_PREDECLARATION.md` lines 62–63 explicitly distinguish retained 5%,
  10%, and 20% magnitudes from the exploratory 1% level. Decision 5's full
  1,728-trial mean/median/IQR remains the headline (`6.655812 / 0.703815 /
  1.356619`). The separately labelled 1,296-trial predeclared headline subset
  is `2.363293 / 0.615738 / 1.038528`.
- **State 195:** `WEAK_SIGNAL`. It contributes 124/173 top-decile trials. Its
  mean linear signature scale is 19.6% of state 34 and 5.27% of state 114; at
  10% magnitude and 0.1 mm noise the mean expected-L2 SNR is 0.622, compared
  with 3.172 and 11.805. The evidence includes baseline sensor heads, total
  demand, all candidate sensitivity norms, and the full magnitude/noise grid.
- **E4 magnitude bias:** `MIXED`, dominated by collapse toward zero. E4's
  median `q_hat/q_true` is 0.0411; 61.1% are below 0.1, 63.6% below 0.5, 11.5%
  exactly zero, and 25.9% exceed 2. E3's median ratio is 1.229 and 8.68% are
  below 0.1. E4's median relative error near one chiefly reflects collapsed
  estimates, while its large mean is driven by the opposite overestimation
  tail.

Claim 3's artifact checks all passed. The 179-node run completed 9/9 correctly
at mean estimator time 9.2584 s; the original contended parent run completed
0/9; the later sequential check completed two correctly in 866.1 s and
1951.7 s, while the third timed out after 663 evaluations. The completed
parent-to-179-node time ratios are 93.6× and 210.8×, within the approved
“roughly two orders of magnitude” range.

The superseded claim was: “Exact reduction is what makes nonlinear
localisation tractable. Seconds at 179 nodes; 0 of 9 trials completing within a
45-minute budget at 770.” It was replaced in `docs/E5_CLOSEOUT.md` §7 by the
approved wording beginning “Exact reduction substantially lowers the cost of
exhaustive nonlinear one-sparse inversion without changing its answer.” The
cause is that the original parent 0/9 result was collected under 24-way
contention, while the later sequential check—although still `NOT_CLEAN`—showed
that two of three parent trials completed correctly. No project-wide numbered
corrections-and-retractions register exists in the tracked tree or Git path
history, so no register was created and no numbered entry was invented.

E5 is now complete: Stage 1 A–G and Stage 2 were executed. A clean parent-scale
runtime was not established and is not required for the revised claim. The
frozen predeclaration and all retained evidence packages remain unchanged.

## 2026-09-21 — Multi-rung nonlinear runtime audit: the ladder is filled, and
## the parent-scale tractability claim is withdrawn

**What was run.** All five previously unaudited rungs (561, 466, 370, 275, 179)
were re-measured under the current protocol: strictly sequential one trial at a
time, BLAS pinned to one thread via shell environment, **no timeout at any
rung**, per-trial CPU-sample cleanliness classification, both evaluation
counters recorded and labelled separately, every trial retained in the
denominator. 2 h 40 min total on an Intel i7-14700K. The 770-node parent rung
was already clean from 2026-09-19 and was not re-run.

Runner: `scripts/representation_study/run_rung_nonlinear_clean.py`, a
rung-generalised sibling of `run_k0_parent_clean.py`. The latter is left
byte-for-byte unchanged (sha256 `c005392c…`) because its hash is recorded in the
retained k=0 manifest. Validated before use by reproducing the retained k=610
results bit-identically — same eval counts, same solver calls, same `q_hat` to
the last bit, same predictions.

**Result: 54/54 trials completed, 54/54 clean, 54/54 recovered the true
location.** Nothing timed out, because nothing was capped.

| nodes | k | mean estimator | evals | solver calls | calls/eval | s/eval |
|------:|--:|---------------:|------:|-------------:|-----------:|-------:|
| 179 | 610 | 9.77 s | 172.1 | 196.4 | 1.14× | 0.057 |
| 275 | 512 | 23.81 s | 172.9 | 217.2 | 1.26× | 0.138 |
| 370 | 413 | 231.30 s | 207.1 | 527.4 | 2.55× | 1.117 |
| 466 | 312 | 283.61 s | 208.6 | 502.3 | 2.41× | 1.360 |
| 561 | 209 | 497.96 s | 223.1 | 557.1 | 2.50× | 2.232 |
| 770 | 0 | 1366.01 s | 212.2 | 666.1 | 3.14× | 6.437 |

**Withdrawn.** The claim "exhaustive nonlinear one-sparse search did not
complete within a 45-minute per-trial budget at parent scale in 9 of 9 trials"
was true of the run it described but is not a property of the estimator. Run
uncapped and uncontended, all nine parent trials complete in a mean of 22 m 46 s.
The budget-bounded wording was the correct hedge on the evidence then available;
it is now simply superseded. Also withdrawn: the inference that capped parent
trials were "still searching, not merely slow per evaluation". That compared
kept-fit residual calls against all-solver-calls — two different quantities.
Evaluation counts are flat across the whole ladder (172–223, no trend against
node count), so the entire 140× parent-scale per-trial cost is per-evaluation
cost, not search effort. This is the same counter conflation already recorded
against E5 closeout §6.4.

**New finding — the warm start fails at a threshold, not gradually.** The
baseline-head warm start in `full_heads` changes character between **275 and
370 nodes**. Below it the failure is sporadic and node-specific: 8.9% of calls
at 179 nodes, 15.6% at 275, confined to a few candidates and scattered across
magnitudes. Above it it is universal and magnitude-independent: 100% at every
candidate and every leak magnitude from 0.01 to 0.30 of total demand, at 370
nodes and every rung beyond. Two independent lines of evidence agree on the
boundary — a read-only probe replicating `full_heads`' control flow over a
9-candidate × 5-magnitude grid per rung, and the production runs' own two
counters, where solver calls per kept evaluation steps 1.26× → 2.55× across the
identical gap. The second needs no probe at all. The six rungs bracket the
threshold to 275–370 nodes but do not resolve where inside that interval it
falls.

One earlier reading is retracted: a first probe sampling only the true magnitude
suggested 370 nodes cost more per call than 466. Across the full magnitude grid
and in the production runs no such inversion survives; cost per kept evaluation
is monotone in node count at every rung.

**Figures.** `results/representation/e5_rungs_clean_20260921/figures/` supersedes
efig03 and efig04 and adds efig06. The 2026-09-15 versions are left in place as
the record of what was originally reported; nothing in
`results/representation/e5_20260915/` was modified. efig01, efig02 and efig05
are built from the forward-solve prefix curve, not the rung trials, and are
unaffected.

**Unchanged.** The 243-trial locked evaluation partition, the frozen
predeclaration (`b4ce5b62…`), and every retained evidence package. The two
deferred defects — `--pin-blas` being a no-op, and the pre-registration gate
counting its own output directory — remain unfixed by agreement; the new runner
works around the first by recording the observed thread environment rather than
the flag value.

## 2026-09-21/22 — Candidate-density study: pre-declaration, Stage 1, Stage 2

**Question.** On `exact_reduced` (179 nodes), with truth, sensors, noise and
hydraulics fixed, does localisation depend on the candidate pool size (P = 9,
20, 45, 90, 178)?

**Why it was needed.** Every E-series number searched over the 9 truth sites
only, so every leak was guaranteed to be one of the candidates. The count of 9
was an inherited `--leak-candidate-count` default (10 records, deduplicated to
9), never a design choice.

**Protocol.** `docs/CANDIDATE_DENSITY_PREDECLARATION.md` plus two additive
addenda, all hashed before any inference.
- **Addendum 1.** Written after G0 failed on bit identity. The retained tensor
  was built in `.venv`; the drift was at most 2.6e-13.
- **Addendum 2.** Written after the `.venv` rebuild proved impossible, because
  the retained manifest records no SciPy version. It moves every step to
  system Python, takes P = 9 from the study's own run, and splits G0 into G0a
  (determinism) and G0b (relative ≤ 1e-10).

**Execution.**
- Stage 1: tensor, selection-purity replay, chains, pilot, and G1/G2.
- Stage 2: one full inference at P = 178. 3,456 rows and 615,168 per-candidate
  records, 0 winner-gate failures. Smaller pools were derived by slicing.
- All gates passed:
  - G0a: 534/534 bit-identical.
  - G0b: 1.4e-13.
  - G1 full grid: 0 of 3,246 untied comparisons mismatched.
  - G2: 0 of 216 mismatched.

**Result.** H1 is supported for both estimators, headline magnitudes:

| Estimator | P = 9 | P = 178 | Difference | 95% CI |
| --- | ---: | ---: | ---: | --- |
| Linear | 0.542 | 0.288 | −0.255 | [−0.378, −0.133] |
| Nonlinear | 0.539 | 0.349 | −0.191 | [−0.287, −0.100] |

- H2 (descriptive): ρ = −0.66 and −0.59, confounded with P.
- **Recorded:**
  - The low-demand stratum selects zero-demand nodes by an ID tie-break.
  - 115 unacceptable fits out of 307,584 candidate fits.
  - A `.gitignore` gap had silently dropped Stage 1's JSON/CSV evidence from
    the first commit. It was repaired in `608f1af`.
- **Figures:** F1–F7 and S1–S5 in `07_figures/` (commit `71956e9`).
- **Evidence:** `results/candidate_density_20260921/`, with a `README.md`
  index added 2026-09-23.

## 2026-09-23 — Candidate-density blindspot pass: post-hoc analyses and a pre-declared follow-up

**Post-hoc analyses (A1–A8).**
- Computed from the retained Stage 2 records, after the results had been seen.
  Nothing was re-run.
- Script: `scripts/representation_study/candidate_density/posthoc_blindspot.py`.
- Output: `results/candidate_density_20260921/08_posthoc_blindspot/`.

Findings:

- **H1's direction was guaranteed by design.** With nested pools that always
  contain the truth, a hit can only become a miss.
  - Observed: 0 trials wrong at P = 9 but right at P = 178.
  - All 701 nested-chain violations involve ties.
  - A hypergeometric formula using only the P = 178 truth ranks predicts every
    chain-mean top-1 within 0.011.
  - The confirmatory test measured the size of the loss.
- **Two sensor-node truths carry the P = 178 headline.**
  - PN0019 and PN0048 hold about 0.93.
  - The five non-sensor truths drop to 0.089 (linear) and 0.196 (nonlinear).
  - Median noisy truth rank for non-sensor sites is 19–24 of 178.
  - Leave-one-location-out never overturns H1.
- **The linear≈nonlinear parity was a 9-candidate artefact.**
  - Noiseless linear top-1 at P = 178 is 0.889, 0.778 and 0.630 by magnitude.
    The 19 misses are untied, about 44 m from the truth, and concentrated at
    PN0609 and PN0061.
  - Noiseless nonlinear is 1.000.
- **Nearby candidates cause the loss.**
  - Adding the 11 nearest pipe-neighbours alone (P = 20) removes about the whole
    P = 178 loss.
  - Adding the farthest nodes costs little.
  - Wrong answers move closer: at σ = 0.1 the median goes from about 1,450 m to
    about 790 m. Within-500 m accuracy still falls, 0.73 → 0.57.
- **The P = 9 coverage-burden frontier is a closed-world artefact.** At a
  500 m survey budget, coverage is 0.65 at P = 9 but 0.35–0.41 at P = 178.
- **H2 holds at fixed P**, across chains within each location
  (ρ = −0.16 to −0.24).
- **Correction to an initial review statement.** It was first stated that
  P = 178 misses are "far, not neighbours". The structured-pool analysis shows
  the reverse for the cause of the loss. The broad miss distribution reflects
  noise-driven misses, not the density effect.

**Pre-declared follow-up.**
- Protocol: `docs/CANDIDATE_DENSITY_FOLLOWUP_PREDECLARATION.md` (SHA-256
  `636ee0b3…4091`). It was written after the post-hoc review and says what had
  been seen.
- Design: 36 new truth nodes solved on the Parent and inverted on
  `exact_reduced` at P = 178. Three strata: retained (R), pruned dead end (D)
  and series interior (S), 12 each.
- It also tests the exactness prediction H4: a removed truth with one boundary
  node equals a leak at that node.
- Addendum 1 (`43b0e136…077a`) adds a linear-only re-test of the primary claim
  over 40 random demand states.
- Runners: `followup.py` and `state_diversity.py`. Tests:
  `tests/test_candidate_density_followup.py`.
- Design finding, before any inference:
  - 11 of the 12 sampled dead-end nodes have **two** boundary nodes.
  - Most dead-end trees hang off series interiors, so "pruned" does not imply
    "exactly representable".
  - Only one sampled node, PN0646, can test H4 as declared.

**Addendum 1 result: state diversity, linear only.**
- Output: `results/candidate_density_followup_20260923/05_state_diversity/`.
- Gates: GQ0 (tensor rebuilt bit-identically for 195/34/114) and GQ1 (0 of
  396 untied comparisons mismatched against Stage 2) passed.
- C3 over 40 random new demand states: linear top-1 0.602 → 0.356, a
  difference of −0.246 with 95% CI [−0.273, −0.221]. Verdict: supported.
- Every one of the 40 states is negative (−0.12 to −0.38).
- The 3-state limitation on the primary claim is resolved for the linear
  estimator. Nonlinear state diversity remains untested.
- PN0019/PN0048: 0.974 → 0.966. The other seven: 0.495 → 0.181.
- Noiseless linear top-1 at P = 178 is 0.78–0.81 across states, so the
  linearisation misses are not specific to the original 3 states.

**GF1 failed, and Addendum 2 was written.**
- GF1 (Parent truth vs Stage 2 for the original nine, 324 comparisons):
  - noise matched everywhere;
  - all 322 comparisons untied in both runs agreed on the prediction;
  - one nonlinear comparison differed in truth rank, 33 vs 35
    (`s195_PN0061_f0.05`, σ = 0.1).
- The study stopped as declared. The main run had not started.
- **Diagnosis.**
  - The truth's fit had collapsed to zero magnitude, inside a 153-member tie
    block that was identical in both runs.
  - Three members moved from exactly 1.0 to 1 ULP below, because Parent and
    exact truth differ at the 1e-17 m level. Raw floating-point order inside
    the block then shifted the truth's position.
  - A position inside a declared tie block is not an estimator property. The
    §5 criterion was mis-specified by the agent who wrote it.
- **Addendum 2** (`e02095d8…b60d`) replaces the nonlinear rank test with the
  truth's tie-block rank interval, which is exactly the rank when the block is
  a singleton.
  - Re-evaluated from stored records with nothing re-run, it passes 322/322.
  - The original failed verdict is retained in
    `02_gf1_anchor/gf1_summary.json`.
- No new-stratum result existed when Addendum 2 was written.
- **Same caveat for reported ranks.** Nonlinear ranks and coverage at k inside
  large collapsed-fit tie blocks are float-order dependent. This applies to
  the Stage 2 tables and the follow-up alike, and is flagged wherever reported.

## 2026-09-24 — Candidate-density follow-up: results

**Run.**
- Main inference: 1,944 trials × 2 estimators, 3,888 rows, 692,064
  per-candidate records.
- Truth was solved on the Parent and inverted on `exact_reduced` at P = 178.
- 0 winner-gate failures.
- Gates passed: GF0 and GF3 at design; GF1 under Addendum 2 (§5 verdict
  retained as failed); GF2 noise pairing 3,888/3,888.
- Output: `results/candidate_density_followup_20260923/`. Its `README.md` is
  the results index.

**C1, truth diversity: inconclusive** under the declared rule.
- Random retained nodes minus the original nine, top-1 at P = 178:
  - linear −0.202, 95% CI [−0.458, +0.008];
  - nonlinear −0.191, 95% CI [−0.410, −0.002].
- The unit is the location: 9 vs 12, with the original nine bimodal.
- Descriptively, the original five non-sensor sites (0.13 linear, 0.27
  nonlinear) resemble the new non-sensor nodes (0.12, 0.22). The two sensor
  sites raised the headline.
- The one new sensor node, PN0082, scores only 0.35–0.37.

**C2/H4, dead-end exactness: passed.** Across 18 eligible trials, the Parent
leak at a pruned node equals the `exact_reduced` leak at its attachment node
to 2.6e-18 m.

**Descriptive.**
- **Leaks at removed nodes localise as well, by distance, as leaks at
  retained nodes.** Within 500 m: dead end 0.41–0.44, series 0.40–0.42,
  retained 0.40.
- **Without noise, nonlinear inversion names a boundary node:**
  - series-interior leaks: 0.852 (top-5 1.000, median excess 0 m);
  - dead-end leaks: 0.731 (top-5 0.972).
- **Random retained nodes under noise:** nonlinear top-1 at σ = 0.1 mm is
  0.093 (original nine: 0.37).
- **Noiseless linear top-1 at random retained nodes is 0.519.**
- **Parent-uniform weighted estimate:** nonlinear hit 0.256, within 500 m
  0.422.

**Interpretation.**
- Exact reduction is faithful for retained-node leaks, and remains a usable
  search model for leaks at the nodes it removed. The off-network penalty is
  small next to the noise penalty.
- The 9-site accuracies overstate typical performance.
- The binding constraint at 12 sensors is noise relative to a sub-millimetre
  leak signal. Neither the reduction nor the candidate count is.

**Not tested:**
- nonlinear state diversity;
- C1 with enough locations to be decisive;
- rank metrics free of the float-order sensitivity inside tie blocks
  (Addendum 2 caveat).

## 2026-09-26 — Stored-score wrap-up (Stage 1)

**Authority and scope.** Kevin's superseding Stage 0 approval fixes A1a
(truth + random from 177), validation-only A1b (nine fixed truths + random from
169), Parent pipe-path nearest pools, average-linkage partition zones, all five
metrics and the 45-site map. Everything is post-hoc descriptive; no inference,
Parent solve or existing evidence edit. Stayed on `s2-research-final`, base
`4d77c84b10f6a401baa38acd08235a4df3d80e55`; no staging/commit/push.

**Packages and provenance.**
- `results/candidate_density_wrapup_20260926/` retains an incomplete attempt:
  both scientific gates passed, then SciPy rejected tiny floating-point
  asymmetry in an undirected shortest-path matrix. The execution error and
  successful gate verdicts remain. This was not a failed acceptance gate.
- `results/candidate_density_wrapup_20260926_v2/` reused hash-identical analytic
  raw values, mirrored each distance pair from its smaller node ID, and
  completed A1/A2/A3/A4/A5. The clustering rule was fixed before scoring.
- `results/candidate_density_wrapup_20260926_completion/` completes the original
  A3 k=1..20 requirement, adds the noiseless-miss rank audit and CSV source
  inventory, and retains the reviewed report/slides suite in
  `figures_reviewed/`. Earlier figure directories retain layout attempts.
  Use `delivery.json` as the final index; `proposed_claim_rows.csv` is a proposed
  claim table, not an amendment to PROJECT_GUIDE.
- Source snapshots include the hash-exact analysis runner version as well as
  the current runners. Raw analytic/zone values, mean and per-site curves,
  partition membership/linkage/sizes, map trials, ECDF and exhaustive changed
  rank cells are retained. System Python 3.12.10 / NumPy 2.5.1 / SciPy 1.18.1.

**Approved gates.** P1/P178 checks passed for all 3,456 primary trial records.
All 30 A1b chain-sampling checks passed: maximum absolute distance of an empirical
mean from its analytic tie interval 0.00156618; maximum |z|=0.468187, using chain
SD(ddof=1)/sqrt(50). Both differences to interval ends, SE and signed z at every
point are in `chain_validation.csv`. P9 is a reference, not a new gate.

**Descriptive outcomes.** Headline denominators are 1,296 trials per estimator
(three selected states, nine sites, 5/10/20% magnitudes). CIs use the density
hierarchical bootstrap: 2,000 draws, seed20260802, state/case/(sigma,repeat).
- Actual seeded P178 within100/250/500 m: linear 0.331019 / 0.369599 / 0.502315;
  nonlinear 0.391204 / 0.429012 / 0.500000. Within500 CIs are
  [0.320216,0.682890] / [0.311728,0.685185]. All threshold CIs are retained.
- Nearest P9 top1 is 0.334877 [0.240741,0.429012] linear and
  0.397377 [0.281617,0.509279] nonlinear. This truth-centred pool is a hard case;
  its near-unit within500 rate is a consequence of its geographic construction.
- Retained-rank top20 coverage is 0.569444 [0.386574,0.744599] linear and
  0.635802 [0.499209,0.767747] nonlinear; truth-rank interval ends are separate.
- Partition zone mean/min/max sizes for Z2/4/8/16/32:
  89/32/146; 44.5/3/107; 22.25/1/48; 11.125/1/25; 5.5625/1/21.
- The map uses 54 matched trials per site/estimator, all 45 truth sites.
- No rejected winners in the new nearest/partition replays. All 115 retained
  unacceptable nonlinear candidate fits remain in evidence; the failed
  verified candidate cannot win these truth-forced pools.

**Tie audit and labels.** There are 1,526 changed reported cells, exhaustively
listed with source/key/column, old value, endpoint scenarios and signed changes
in completion `tie_order_audit.csv`. At P9/k8, coverage spans 0.877315–0.993056
linear and 0.874228–0.989198 nonlinear (stored 0.972222/0.976852). Follow-up R
median representative rank 30 becomes 22–31 linear / 22–30.5 nonlinear.
Burden scenarios move truth first/last while preserving other stored order;
they are not global burden extrema. Seeded point accuracy/distance and existing
H1/H2/C1/C2/C3 claims are unaffected. Forty-state raw ranks have no retained full
score vectors and cannot be interval-audited without inference; the reported
state-diversity point claim does not use them. No existing retained figure or
caption was found to call intermediate chain percentiles CIs; F1 labels them
correctly. New figures keep chain bars separate from bootstrap CIs.

**Verification and limits.** 51 targeted candidate-density tests passed. Full
pytest: 812 passed, 7 failed (WNTR absent; two required retained EPANET v1 files
absent; old Phase2/3 frozen source/GIS hashes differ). Those source files were
untouched. New scripts pass Ruff; full repository Ruff reports 623 existing
errors. All 40 manifest input hash comparisons match. PNG figure assets were
visually reviewed and corrected in fresh suites; no embedding report/deck or
PDF rasteriser was available for placed-PDF/deck review. Runtime is not citable.

## 2026-09-26 — Sensor-count characterisation (authorised Stage 4)

Kevin explicitly approved execution after Stage 1, without waiting for Stage 2.
Output `results/candidate_density/sensor_count_20260926/` (relocated; originally written as `results/sensor_count_20260926/`). Linear only, Parent retained truth,
P178, current sigma0.1mm, original nine sites, states195/34/114, headline
5/10/20%, three repeats. The 12-sensor anchor and five distinct subsets each at
9/6/3 sensors were selected before scoring using seed20260926 and canonical
sensor-index combinations, without replacement. Retained sensitivity rows,
clean residuals and noise vectors were sliced; zero hydraulic solves or
sensitivity rebuilds. 3,888 trials / 692,064 candidate records; zero failed
winners. The GF1 diagnostic agrees on prediction and rank in all 81 anchor
comparisons; no new acceptance gate was introduced.

| Sensors | Subsets | Trials | Top1 [95% CI] | Within500 [95% CI] |
| --- | --- | --- | --- | --- |
| 12 | 1 | 243 | 0.296296 [0.176955,0.411523] | 0.567901 [0.283951,0.843621] |
| 9 | 5 | 1,215 | 0.160494 [0.078189,0.246091] | 0.423045 [0.148971,0.710309] |
| 6 | 5 | 1,215 | 0.176132 [0.113580,0.241975] | 0.333333 [0.200000,0.489733] |
| 3 | 5 | 1,215 | 0.076543 [0.041975,0.110288] | 0.288066 [0.158848,0.417284] |

All five metric means, rank intervals and CIs are in `summary.csv`; individual
subset means, identities, trial outputs and full candidate records are retained.
CIs use the approved density hierarchical bootstrap and are conditional on the
five sampled subsets; subset spread is shown separately. The small 6-vs-9 top1
reversal does not establish a sensor-count law. Full pytest overlapped this
sequential sensor run; scoring used one BLAS thread and summary operations used
environment defaults. No runtime comparison or citable timing claim.
Report/slides exports are in `figures/`, with separate surface manifests.

## 2026-09-26 — SNR pre-declaration draft (Stage 2 stop)

Draft: `docs/CANDIDATE_DENSITY_SNR_PREDECLARATION.md`, SHA-256
`e156b891b478f8c0454def67f3bf6788cb41f4c08640405fac9a145f9c024b68`.
No SNR pilot or new SNR inference run. The draft fixes the superseding eight
magnitudes/eight sigma levels, Parent truth, GF1-only anchor reuse, retained-bank
common random numbers, five metrics, pilot, full candidate records, SNR-collapse
analysis, fixed bins and density hierarchical CIs. It discloses the enlarged
4,752 trials/estimator (4,590 new after GF1 reuse) and scheduling-only estimate
of 17.20 h incremental at historical 22-worker throughput, before unknown
head-certification overhead. The pilot uses 36 new paired trials at six workers.

The approved G-head requirement is preserved literally. The existing solver
does not expose an absolute head tolerance in metres; flow/mixed residual and
relative root-step tolerances cannot be substituted. A units-correct head
certificate/solver contract needs approval before the pilot. The draft does not
silently turn cross-profile head stability into a guaranteed error bound. Stop
for Kevin's review of the hashed draft and that implementation decision.

## 2026-09-26 — wrap-up review corrections and SNR V2 G-head

Kevin authorised the six review items and a new units-correct SNR declaration.
New review evidence is in
`results/candidate_density/candidate_density_review_20260926_v2/`.
The approved claim table in the completion package was updated, with its exact
previous bytes saved as `proposed_claim_rows_before_review.csv` in the review
package. The old completion delivery hashes describe the pre-review table;
the review manifest records this authorised before/after change. The original
tie audit did not cover the 32 new claim rows. The extended review audit adds
claim-specific endpoints and distinguishes raw-rank order sensitivity from
the winning-block choice envelope. All 32 report-facing numbers now use
intervals; original seeded point estimates and point CIs remain separately
identified. Endpoint CIs use the approved 2,000 hierarchical bootstrap draws,
seed 20260802. No retained scientific records were altered.

Partition analysis uses the existing average-linkage assignments unchanged.
All five metrics, both estimators, and Z=2/4/8/16/32 are reported, including
separate actual-truth-zone-size groups within each Z. Every trial has an
explicit singleton flag. None of the nine primary truth sites belongs to a
singleton zone, so singleton-excluded results equal the inclusive results.
There are 1,296 headline trials per estimator/Z: 9 truths, 3 states,
5/10/20% magnitudes and 16 noise/repeat conditions. The full P178 package has
1,728 per estimator; its other 432 are exploratory 1% trials. Nothing was
excluded for a solver failure, truth site, state, sigma or repeat.

The hash inventory is 40 input comparisons plus 79 output comparisons, all
checked; subtracting these counts does not identify 39 unchecked hashes.
The earlier integrity result precedes the authorised claim-table edit above.
The review CSV preserves the exact comparison inventory. During this review,
the result packages were concurrently relocated under `results/candidate_density/`.
Historical manifest paths were preserved and resolved to their new locations;
all 40 original input comparisons still matched. This interrupted a new review
setup at `results/candidate_density_review_20260926/`: that attempt retains its
plan and path error, with no computed tables or claim changes. The successful
review uses the distinct nested `_v2` package.

For clarity, the original wrap-up attempt failed SciPy's exact symmetry check
on pipe-distance summation roundoff and is preserved. The wrap-up `_v2` is the
successful main analysis, using the mirrored upper triangle of the same
distances with the clustering rule unchanged. `_completion` supplements that
successful analysis with the requested k=1..20 coverage, audit inventory and
figure layout corrections; it does not represent an abandoned `_v2` analysis.

New review paper and presentation figures were inspected. The sensor caption
explicitly states that 12 sensors are the designed placement, whereas 9/6/3
are random subsets; the 12-to-9 drop combines sensor count and placement.
Existing figure packages remain byte-preserved.

The new declaration `docs/CANDIDATE_DENSITY_SNR_PREDECLARATION_V2.md` has SHA-256
`2201647c92f041946d763f7d00dd1f5fd90a13306351d0ea859217bb58b2ba03`, sent to Kevin
before execution. The original draft remains unchanged. G-head passed all
54 comparisons: 9 truths × 3 states × Parent/exact_reduced, at 0.1% of Parent
consumer demand, production versus both tolerances tightened by 1,000.
The two physical signal vectors and diagnostics are saved under
`results/candidate_density/snr_detectability_20260926_v2/01_g_head/`.
This is the approved convergence contract, with larger magnitudes covered by
the approved worst-case assumption. It is not an absolute head-error proof.
The GF1 anchor integrity/forward cross-check is executing before the fixed
six-worker pilot. Full-grid execution follows only if every pilot gate passes;
no additional approval stop is required. No commit or push was performed.

Review verification: targeted candidate-density tests returned 48 passed and
3 failures, all in retained figure loading because the concurrent relocation
left legacy source constants pointing at the old result paths. Full pytest
returned 809 passed and 10 failed in 280.46 s: those 3 path failures plus the
7 previously observed EPANET/WNTR environment, missing EPANET v1 evidence and
Phase2/3 frozen-source hash failures. Tests and frozen expectations were not
changed. Repository-wide Ruff returned the existing 623 findings; the new
review and SNR execution scripts are clean. `git diff --check` passed.
Pytest overlapped the non-citable anchor forward cross-check; no timing
conclusion is drawn. The new review's 22 declared output checks and six
historical delivery entries passed, using the preserved old claim-table
snapshot for the authorised edit. `delivery_review.json` records the inventory.

G-anchor passed all 162 reused paired trials, including current tensor/noise
and GF1 input/output hashes, Parent clean/noisy observation norm cross-checks,
canonical candidate identity/order, unchanged point selections and the retained
linear rank/nonlinear Addendum02 rank-interval rule. Retained GF1 records do
not contain clean/noisy observation vector hashes: current vectors and their
hashes are stored in the derivative bundles, while the available retained
norms and noise-vector hashes are the cross-source references. No unavailable
historical vector-hash comparison is claimed. No GF1 inference was refitted.
The fixed pilot is executing its 36 new paired trials at six workers, one
BLAS thread each; the 18 covered pilot cases use these GF1 records.

The pilot completed all 36 new paired trials (72 estimator rows) with passing
hydraulic gates. It took 1,229.91 s at six workers; nonlinear fit/verification
work averaged 180.434 s per trial, range 65.550–325.427 s. Total nonlinear
candidate evaluations were 124,577; there were zero bounded fallbacks,
unacceptable fits and candidate verification failures. The corrected winner's
largest relative continuity residual was 1.688292e-10, below the unchanged
1e-9 gate. These timings are scheduling diagnostics, not citable research
latencies. The remaining 4,554 paired trials project to 37,349.8 s (10.375 h)
using the selected pilot mean and 22 workers; other magnitudes/sites may differ.

Before the full run, review found that the inherited nonlinear key helper used
state/source-scenario/repeat rather than the unique new-magnitude case ID.
The SNR wrapper now implements the declared unique keys. Winner selection was
replayed from the pilot's stored, independently verified candidate fits:
27 new-magnitude nonlinear rows were rekeyed, six seeded tie winners changed,
and every corrected winner passed the same hydraulic gate. No fit or forward
solve was rerun. The original pilot journal, code snapshot and completion
manifest are preserved; `03_pilot/key_replay/` is the authoritative pilot prefix.
GF1 anchors were not rekeyed or refitted. Full execution uses the corrected
wrapper; its numerical fitter calls, bounds and tolerances are unchanged.

The inherited recorder kept candidate verification residuals, evaluation
counts, fallback/refit flags and hydraulic acceptability, but omitted raw
optimiser statuses/messages and per-verification backend flags. Those fields
cannot be reconstructed for the 36 completed pilot fits or 162 GF1 anchors
without forbidden refits; their missingness will be explicit. The remaining
4,554 paired trials capture all returned CandidateFit diagnostics and observe
independent re-solve diagnostics without changing their inputs/results. This
repairs future recording rather than inventing retrospective statuses.

Full-grid execution started with 22 workers and one BLAS thread per worker,
reusing the 162 GF1 and 36 corrected pilot paired trials. Every started attempt
is journalled; on a failure, scheduling stops and already-started attempts are
preserved. The new code also records worker PIDs and numerical dependency
hashes. No inference result has yet been claimed for uncompleted cells.

Narrative erratum: the SNR declaration copied prose saying two sensor sites.
The authoritative configured identifiers actually overlap at four primary
truths: PN0019, PN0048, PN0466 and PN0520. The nine truth IDs and twelve sensor
IDs, verified against the physical context, were executed unchanged. This is
a prose error, not a change to design, gates or analysis. The hashed declaration
is preserved; `narrative_errata.json` records the correction and its source.
The selected-site results must not be represented as random-network accuracy.

### SNR live dashboard (2026-09-26)

At the user's request, added `scripts/representation_study/candidate_density/watch_snr.ps1` and stopped routine chat progress updates. The dashboard reads only complete, newline-terminated paired-trial checkpoint records through a shared read-only stream, incrementally tails subsequent writes, and displays progress, failed gates, the last committed key, live observed throughput/approximate ETA, and analysis/figure status. It does not alter, start, stop or resume inference; closing it leaves the run active. A one-shot check against the live journal counted 745 completed full-stage pairs, zero failures, and passed G-head/anchor/pilot/key-replay gates. The launch command uses process-scoped `-ExecutionPolicy Bypass`, without changing the machine's execution policy. No research result or hashed declaration was changed.

### SNR interruption and checkpoint resume (2026-09-27)

The user's status check at approximately 03:44 local found no active Python process. The full-stage journal held 2,213 complete passed paired attempts, no failed gate, and its last checkpoint was 2026-09-26 22:32 local. No full verdict or recorded execution error existed; the cause of process termination is undetermined. The inference source still matched `snr_inference_at_full.py` exactly, and the approved V2 declaration SHA-256 remained `2201647c92f041946d763f7d00dd1f5fd90a13306351d0ea859217bb58b2ba03`.

Resumed only the 2,341 remaining full-stage pairs using the existing complete-line, unique-key, all-passed checkpoint validation and input/hash checks. Preserved the previous inference manifest in `results/candidate_density/snr_runtime_20260927_034747/inference_manifest_before_resume.json`. Added a hidden background PowerShell runner (`continue_snr.ps1`), with separate runtime logs outside the hashed numerical package. Its full step retains the unchanged 22-worker numerical entry point; derivation and figure generation run only after a passed full verdict and successful preceding exits. A failed gate or execution step stops the pipeline. No completed fit is rerun. Visual review remains pending after rendering.

The dashboard now reports the registered child process's existence and start-time identity, rather than treating absence of a final verdict as proof that inference is active. At restart, the registered Python parent and 22 workers were observed consuming CPU. The runtime state is `results/candidate_density/snr_runtime_current.json`; logs and the runner source snapshot are in the dated runtime directory. Resumed wall-time values describe the resumed segment, not a continuous cold run or benchmark timing. No commit, push, frozen-package edit or protocol amendment was performed.

Resume dependency review found one byte-hash change since the first full segment: the concurrently maintained `stage1.py` module docstring now mentions the relocated result directory. Its previous hash `2d5b26d95206e72f365ceb70524622658ce9152b9e9a72a96b6a3d19f5b89bf9` matches the original commit blob; its current hash is `83a666563b8024d16c3dfdac99c9234a44e3a3220e4bfc1b6b84194dce1ba7e2`. ASTs are identical after removing that module docstring. All other recorded numerical dependencies retain their previous hashes. Preserved this segment-specific provenance in the runtime `source_review.json`; did not undo the concurrent documentation edit. The first two newly resumed attempts (2,214 and 2,215) passed.

Precision correction to the preceding dependency note: the Git blob uses LF and has SHA-256 `3e57678c10682c1430c79e462a0f28b724ba0ae7658e48e7341de0c856fc6ff5`. Restoring its original working-file CRLF line endings reproduces the recorded first-segment SHA-256 `2d5b26d95206e72f365ceb70524622658ce9152b9e9a72a96b6a3d19f5b89bf9` exactly. The unchanged-executable AST conclusion stands; the source review stores both byte representations explicitly.

### SNR completion and independent delivery verification (2026-09-27)

Full inference completed at approximately 16:32 local: all 4,554 full-stage paired attempts passed, with 162 reused GF1 anchors and 36 corrected pilot pairs accounting for the approved 4,752 trials per estimator / 9,504 estimator rows. All selected winners passed. The completed full verdict and inference manifest remain unchanged during verification; no inference, fit or forward solve was rerun. Resume segment wall time is 45,873.28 seconds and is not a continuous cold-run benchmark.

The subsequent PowerShell launcher stopped because Start-Process lost its ExitCode after waiting, not because inference failed. Retaining the child process handle before waiting (and avoiding Refresh) fixed the wrapper; native exit-code probes at 0 and 3 passed. Derivation then completed from saved candidate records. Its calculation-time source is retained in snr_runtime_verify_20260927_214539/snr_derive.py; a later Ruff line-wrap edit changed source bytes only, with identical AST and calculation snapshot hash checked against the analysis manifest.

First figure export failed because decimal magnitude names were truncated by Path.with_suffix, causing output collisions. Decimal identifiers now use p (e.g. 0p1pct). The initial partial 06_figures and completed 06_figures_v2 are preserved. Visual review found overlapping long SNR labels in v2 slides; shortened labels were exported to fresh 06_figures_v3 without recomputing analysis. Final delivery has four paper figures and 22 presentation figures, 56 total exports. All 26 PNGs were inspected through contact sheets; paper and representative presentation originals were also inspected individually. All PDF headers/EOF markers and SVG XML documents passed, but PDF/SVG were not separately rendered for visual review. Final original PNGs showed no observed label overlap or clipping.

Independent stored-record audit passed the exact approved grid, 178 ordered unique candidates per trial, clean/noise/observation hashes, retained common draws with the bank's actual [state_position, replicate, source_scenario] indexing, SNR units, metric point/tie intervals, paired observations, winner gates and inference manifest hashes. Earlier verifier implementations failed on omitted GF1 bank-state metadata, inapplicable linear continuity residuals, an initially wrong bank axis assumption and top-1 raw-rank assumptions inside ties. Their attempts/reports are preserved. These were verifier implementation errors corrected against authoritative source records; final validated/inference_verification.json has no failures. Seeded top-1 correctness follows the selected winner, while top-k retains recorded truth-rank semantics.

Table/export verification passed 91 hash comparisons. Independently recomputed cell/SNR/collapse means differ by at most 1.11e-16; all 8,458,560 stored analytic density rows were accounted for and their 113,920 averaged curve rows match within 7.78e-16. Every P1/P178 trial endpoint passed. All group counts, sites/states, tie intervals, supported bootstrap draws, exact density grid and 56 unique export paths passed. No bootstrap or inference rerun was required.

Limitations are explicit in 07_verification/delivery_verification.json: 35,244 reused nonlinear candidate records lack auxiliary raw optimizer status/messages/backend flags; no retrospective fields were invented. Across stored nonlinear search diagnostics there are 453 hydraulically unacceptable fits, two independent candidate verification failures and three bounded fallbacks. Every selected winner passed, with maximum winner relative continuity 9.925676561711304e-10 below 1e-9. Selected-site descriptive characterisation does not imply random-network accuracy. The original declaration SHA-256 remains 2201647c92f041946d763f7d00dd1f5fd90a13306351d0ea859217bb58b2ba03.

The dashboard now reads the final passed delivery report and displays VERIFIED COMPLETE. Its one-shot invocation confirmed 4,752/4,752 pairs, all gates PASS, no registered child process active, analysis complete and both final figure manifests present. Focused Ruff checks passed for the SNR verification/derivation/figure scripts. This is run-specific verification, not a clean full-repository pytest/Ruff claim. No commit or push was performed by this agent; concurrent documentation and result-path maintenance was preserved.

### Research delivery commit without oversized new payloads (2026-09-27)

The user explicitly authorised committing the reviewed density, sensor and SNR delivery while excluding large files. Four new payloads of at least 50 MiB remain local and are explicitly ignored; commit_preparation_20260927/excluded_large_files.json records their exact paths, bytes and SHA-256 values. Two relocated historical large JSONL files retain their already-versioned LFS pointer blobs unchanged; no new ordinary Git payload is introduced for them. Generated package files use -text attributes so committed evidence retains its original bytes. The package README explains that raw-record audits require the separately supplied excluded files after cloning. Unrelated E5 source changes and repository-closeout scratch are not staged.

Fresh full pytest: 811 passed, eight failed in 196.45 seconds. One failure was Git LFS metadata access denied inside the sandbox; its single-test rerun with metadata access passed (1 passed in 2.43 seconds). The seven remaining failures concern EPANET dependencies/missing retained evidence and historical Phase 2/3 frozen-source hashes. Full Ruff still reports 623 findings; focused Ruff for the new density/sensor/SNR scripts passes. Staged diff and blob-size checks are required immediately before the requested commit. This records current check results without altering expected hashes or claiming clean full-suite verification. No push is authorised.

### Remaining E5 provenance and closeout-review commit (2026-09-27)

The user authorised committing the remaining project changes and updating ignores for large files. Reviewed and retained the eight pending E5 audit/closeout/figure/runner edits: current full-ladder completion wording, superseded capped-run captions, archived documentation references, workload-specific 90.7x labels and observed BLAS environment reporting. The --pin-blas option remains a compatibility no-op; no solver, fitter or retained numerical output was changed. The dated repo_closeout_audit_20260926/README.md remains its historical review snapshot, including then-current SNR status; final SNR completion is governed by the newer delivery verification report.

Added .pytest-tmp*/ to ignore dated scratch without deleting it. Reconfirmed all four oversized new SNR files are explicitly ignored and remain local with recorded hashes. No additional oversized untracked project artifacts were found. Fresh Ruff and syntax checks pass for all eight pending scripts; unset/all-one/all-two BLAS observer checks passed, both archived document paths exist, and git diff --check passed. The immediately preceding full pytest/Ruff checks already covered these unchanged script versions: 811 tests passed / eight failed, the sandbox-only provenance failure passed separately, seven historical failures remain, and full Ruff has 623 findings. No redundant full-suite, hydraulic or figure rerun was performed. Verification receipt and focused Ruff output are retained beside the closeout review. No push is authorised.

## 2026-09-28 — Report-support tables and figures from stored rows

Brief: `report_kit/code_agent_brief_2026-09-28.md` (project report kit). Package:
`results/report_support_20260928/`. Everything in it is post-hoc descriptive
and built from stored rows only: no inference, hydraulic solve, refit or rerun,
and no retained package was modified. Generators are
`scripts/representation_study/candidate_density/report_support.py` (tables) and
`report_support_figures.py` (figures).

- **Approved decisions (Kevin, 2026-09-28).** Run on Linux with the pinned
  CPython 3.12.10, NumPy 2.5.1 and SciPy 1.18.1 (platform recorded in the
  manifest); report the collapse rate for both the 0.1 mm slice and all noisy
  σ; derive P=178 and follow-up tie intervals from the retained wrap-up tie
  file; map the hierarchical bootstrap onto the retained helpers; treat the
  follow-up's new truths as stratum R in F4; label chain bands as chain
  percentiles and the two F2 runtime workloads separately.
- **Checks.** All control totals asserted. The stored `accuracy_by_snr.csv`
  pooled-bin values and CIs were reproduced to < 1e-12, which verifies the
  bootstrap mapping. Derived P=178 tie intervals match the SNR grid at 0.1 mm
  (linear 72–75/243, nonlinear 87–90/243). The 67 expected values from the
  recount in the brief all agree within rounding. Every figure's drawn values
  equal its source CSV (maximum difference 0). The manifest records 26 input
  and 75 output SHA-256 values.
- **Tables.** T-a sensor-node versus non-sensor split at 0.1 mm; T-b split by
  SNR bin and band; T-c SNR bin support; T-d sensor-node attractor; T-e
  sensor-count mechanism; T-f magnitude (relative, L/s, p90/p95, collapse,
  q̂/q); T-g H1 by truth type (copied verbatim); T-h assumptions and units;
  T-i numerical gates.
- **Definitions fixed.** Collapse is q̂ < 1e-9 m³/s, and its rate depends on
  the σ scope: SNR grid, headline sizes, 1.2% for both estimators at 0.1 mm
  and 1.4% / 1.7% over all noisy σ. The earlier 2–3% matches the P=178 density
  grid's noisy σ set (3.0% / 3.5%). The linear q̂/q median is 1.67 over all
  correctly located trials at 0.1 mm and 2.01 over correctly located
  sensor-node trials; the subset must be named.
- **Findings recorded, not new claims.** Follow-up stratum R contains one
  sensor node (PN0082), so the 12 new truths are not all non-sensor sites. The
  nonlinear P=178 top-1 at 0.1 mm is tie-sensitive (87–90/243), like the
  linear value. The P=178 maximum relative continuity of 3.22e-9 is over all
  candidate search evaluations, not winners; no winner failed its gate.
- **Figures.** F2, F4, F6, F7, F8 and F9 were built new, plus fixed appendix
  versions of S2, F6 conditions, F_map, efig06, F_sigma and F_dens_snr.
  F_snr_collapse is a byte copy with a corrected caption: its magnitude
  ordering is a site-composition artefact.
- **Erratum.** efig03 (`e5_rungs_clean_20260921`) plots the withdrawn 658.2 s
  and a flat 0.46875 while its caption states 450.1 s / 90.7×. It is retained,
  marked superseded and replaced by F2 (`docs/CORRECTIONS.md`, 2026-09-28).
- **Documentation fixes.** CORRECTIONS RESULTS.md path (three occurrences) and
  the SNR tie-key row closed; E1–E5 weekly-record wording; PROJECT_GUIDE C3
  label and SNR section; REPRODUCTION known-failing tests and package commands;
  FIGURE_GUIDE register; the relocated sensor-count path in this log;
  `results/README.md`; a `.gitattributes` `-text` rule for the package.
- **Verification.** Four focused tests
  (`tests/test_report_support_20260928.py`) and focused Ruff pass. No clean
  full-suite result is claimed. The agent did not commit or stage anything.

## 2026-09-29 — Large-file storage method (D13) and paper figure suite

**D13, local storage with a verified backup and a committed regeneration
method.** The four SNR payloads of 50 MiB or more stay local, out of Git and
Git LFS. Adding about 3.2 GB to LFS was rejected: GitHub's personal-account
allowance is 10 GiB of storage and 10 GiB of monthly bandwidth, and the
repository already uses LFS. A DVC remote was also rejected as a new tool for
four files.

New tool: `scripts/representation_study/candidate_density/snr_large_files.py`.

- `verify` hash-checks the payloads in place or in a backup.
- `pin` writes, once, `results/candidate_density/snr_large_files_register.json`,
  which adds the decompressed-content SHA-256 of each `.csv.gz`. Gzip headers
  store a timestamp and filename, so a faithful regeneration matches in content
  but not in raw bytes.
- `backup` copies the payloads to a second location outside the repository,
  refuses to overwrite a different file, and re-hashes the copies.
- `regenerate` reruns the unchanged `snr_derive.py` into a Git-ignored scratch
  package under `.tmp/`. It first requires the three trial journals to match
  the analysis manifest's input hashes. It then compares every regenerated
  output with the manifest's `output_sha256`, and `--restore` fills only empty
  paths.

`04_full/trial_bundles.jsonl` is primary inference output: it is recoverable
only from a copy or by rerunning the approved full stage. The three
`05_analysis` payloads are derived from it.

Testing so far used synthetic files only (four tests in
`tests/test_snr_large_files.py`); the real payloads were not read in this
session. The first real `verify`, `pin`, `backup` and `regenerate` run is for
Kevin on the original machine. The original derivation took about six minutes.
A public DOI deposit (Zenodo, or the University of Auckland's institutional
Figshare) stays open for publication.

**Paper figure suite.** `scripts/representation_study/candidate_density/report_paper_figures.py`
writes `results/report_support_20260928/figures/paper/`. It contains 14
figures: fig01, fig02 and fig04–fig09, named after the report register, and
sfig01–sfig06 for appendix D. The style follows the FIGURE_GUIDE final-paper
standard at 144 mm, with DejaVu Sans embedded as TrueType.

- **Reused figures.** The reviewed builders are reused unchanged in content;
  a restyle pass changes panel labels, line and marker weights and axis wording
  only. Figure-level notes move into captions.
- **New F1** (network and exact reduction). The replayed 610-operation node and
  edge staircase is asserted equal to the stored E5 prefix curve.
- **New F5** (density curves). Top-1 and within 500 m only, with tie and CI
  bands and the retained nested-chain markers.
- **Redrawn F2 and F8.** F8 keeps top-1 and within 500 m; top-3/5/10 stay in
  `accuracy_by_snr.csv`.
- **Left out.** F_snr_collapse is not carried into the paper suite (X-024).
- **Checks.** Every drawn value equals its source CSV (maximum difference 0).
  The package manifest gains a `figures_paper` section and 70 hashed outputs.
  All 145 recorded output hashes re-verify.
- **Tests.** Two tests (`tests/test_report_paper_figures.py`) check that the
  restyle leaves data unchanged and does not double panel letters. Focused
  Ruff passes.

The agent did not commit or stage anything.

## 2026-10-04 — Report-kit pre-writing consolidation (documentation only)

No hydraulic solve, estimator run, new condition or new hypothesis. The
experiment freeze of 1 October 2026 and the frozen literature review stand.
Every value below is read from retained rows.

**Wording clarifications.** Three clarifications are indexed in
`docs/CORRECTIONS.md` under 2026-10-04:

- *Head sign.* The solver variable `h` is the source-referenced head drop,
  `h_i = H_src - H_i` with `h_src = 0`. A leak increases `h` and lowers the
  absolute head `H`. The retained T1 (`results/report_support_20260928/tables/
  t1_assumptions_units.csv`) and the sensitivity-validation README stay
  byte-preserved; the report uses a report-kit T1 with explicit `H` and `h`.
- *Density H1 interval.* The H1 interval is a hierarchical paired bootstrap
  (B = 2,000, seed 20260802, state -> case -> (sigma, replicate)), not the
  E-series paired case bootstrap. `docs/PROJECT_GUIDE.md` now says so.
- *Sensor count.* The status is post-hoc descriptive characterisation (subsets
  fixed before scoring). The 12-sensor layout is the inherited reference layout
  from `choose_sensor_nodes` in `scripts/generate_realistic_map_network.py`,
  not a designed or localisation-optimised placement. `docs/PROJECT_GUIDE.md`
  and `docs/FIGURE_GUIDE.md` now say so. The source was inspected:
  length-weighted normalised betweenness picks the first sensor, then a greedy
  rule maximises minimum distance times (1 + betweenness), with jitter from
  `rng(seed + 17)` and the source node excluded. No other criterion is coded.

Earlier entries in this log keep their original wording, including "designed
placement" in the 2026-09-26 review notes; this entry and the register supersede
it for reporting.

**Tie-key scope (report-kit decision D21).** Whether the inherited SNR tie-key
collision affected packages earlier than the SNR grid was not analysed. The
question is closed without analysis because of the experiment freeze; it is
listed as an open item in `docs/CORRECTIONS.md`.

**Stored-row extractions for the report claim table.**

- E3 and E4 within 500 m (0.1 mm, retained magnitudes, P = 9, 243 trials per
  estimator) from `results/representation/execution_20260912/metrics/
  case_metrics.csv` (`graph_distance_m_recomputed <= 500`). The same filter
  reproduces the stored exact-hit counts and Wilson intervals. Post-hoc
  descriptive; not pre-declared.
- SNR declared descriptive readouts (36 of 36 reached) from
  `results/candidate_density/snr_detectability_20260926_v2/05_analysis/
  descriptive_readouts.json`. Appendix only: "Descriptive readout, not a
  threshold."
- The post-hoc linear-minus-nonlinear top-1 contrast at P = 178 (-0.061,
  95% hierarchical bootstrap CI [-0.117, -0.019]) traced to
  `results/candidate_density/candidate_density_20260921/07_figures/posthoc_data/
  linear_nonlinear_top1_contrast.csv`.

**Repository hygiene.** `.gitignore` gains explicit exceptions for
`docs/archive/E5_CLOSEOUT.md` and `docs/archive/E5_INTERPRETATION_NOTE.md`,
which `docs/CORRECTIONS.md` cites but `**/archive/**` ignored. Checked with
`git check-ignore` against a copy of `.gitignore`; the files still need
`git add`. Retained result packages, LFS rules and stashes are unchanged.


## 2026-10-17 - Final branch consolidation

Consolidated the current research/report-figure baseline with the adaptive ML
pipeline and the independently packaged localisation extensions. The latter
retains its complete source tree and baseline history under
`extensions/localisation/`, with a separate environment and CI job.
No new research experiments or numerical results were produced; unit and
integration verification passed 24 focused ML tests and 141 localisation tests.
All 6,305 existing data, result, frozen-protocol and report-figure Git blobs
and modes remain unchanged. Full research-suite and lint failures are
explicitly retained, with a pre-merge comparison. Source commits, conflict
decisions, test results and evidence-distribution limitations are recorded in
`docs/BRANCH_CONSOLIDATION_20261017.md`. Local revised-report work, large SNR
payloads, both stashes and all source branches are preserved.

## 2026-10-20 - Compendium submission layout

Reorganised the repository for the joint research-compendium submission. No new
experiments were run and no numerical result was changed.

- The report figure and report-support packages (`final_report_figures_*`,
  `report_support_20260928/`) moved from `results/` to
  `results/additional_report_figures/`. All 632 files from the former locations
  are present at the new paths. The final-report figure package moved to
  `canvas-submissions-spar473/report_figures/`; its root resolution and
  `input_lock.json` paths were updated, and all 67 locked inputs still match
  their recorded SHA-256 values (`verify_all()` passes). The
  `scripts/visual_reports/` and report-support generators were repointed to the
  new paths, and the poster pipeline resolves the original paths still recorded
  in retained captions.
- `canvas-submissions-spar473/` holds the files `spar473` submitted on Canvas
  (literature review, mid-year report, final report and declaration), the joint
  Display Day poster, and the course handbook as reference material. The
  compendium builder files them under `07_Canvas_Submissions/` by author.
- Loose report-development records formerly at the repository root are in
  `docs/archive/report_development/`, with an index from former to current
  paths. Older provenance records keep their original path strings.
- Completed work in the main documents is tagged with the author's UPI
  (`spar473`, `tpil529`). The compiled project meeting notes are in
  `compendium/project-records/meetings/`.
- Three hash-locked inputs under `results/representation/` are stored in Git
  with normalised line endings, so their committed bytes differ from the lock;
  the files on disk match it. They were left unchanged because existing
  evidence blobs are not rewritten.
