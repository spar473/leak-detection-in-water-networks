# P4P Water-Leak Localisation: Complete Project and Experiment Log

**Project period covered:** March 2026 to 20 July 2026

**Last reconstructed from repository evidence:** 20 July 2026, including all local and remote branch tips available in the repository

**Canonical current network:** `data/current/titahi_bay_gloaming_hill_n45_sensors12/`

**Current maturity:** reproducible synthetic research prototype; not field validated or operational

## Purpose of this file

This is the running record of what the project has built, tested, attempted, rejected, and learned. It combines the earlier experiment log with the Git history, current documentation, scripts, compact result summaries, and a read-only audit of the other local and remote branch tips. Branch-only work is labelled explicitly so that it is not mistaken for code or evidence already integrated into the active branch.

This file must be updated after every significant implementation or experiment. Each future entry should state:

- what changed and why;
- the data, seeds, conditions, and metrics used;
- whether the result is exploratory, development-only, or held-out evidence;
- negative results, failures, and invalidated runs;
- the practical interpretation and next decision; and
- the relevant scripts and result paths.

## Executive summary of where the project is now

The project began as a comparison of linear inverse methods for `y = A x`, where pressure residuals at sensors are explained by a hydraulic sensitivity matrix and a sparse nodal leak vector. It evolved into a physics-guided hierarchical pipeline:

```text
pressure measurements
    -> residual calculation
    -> Ridge candidate ranking
    -> nonlinear hydraulic fitting of single nodes and node pairs
    -> adaptive top-8/top-10 shortlist decision
    -> learned one-leak/two-leak decision and candidate reranking
    -> graph-aware, prioritised inspection zones
```

The most defensible current use is not automatic exact-node diagnosis. It is prioritised field inspection:

> The model cannot uniquely distinguish every hydraulically similar node, but it can return a small ordered set of candidate zones in which inspectors should look first.

On the current 600-case synthetic holdout, adaptive v2 achieved 96.3% complete shortlist coverage while using an estimated 42.09 candidate fits per case instead of 50.78 for fixed top-10 processing. Exact node/pair localisation remained 43.5%, and one-versus-two leak accuracy was 73.7%. Graph-aware grouping retained the complete 96.3% shortlist coverage and organised approximately 9 nodes into 5 prioritised zones. This is empirical synthetic evidence, not an unconditional guarantee for the real network.

The central scientific finding is that the problem is strongly ill posed. Different leak locations and leak pairs can create almost identical sensor responses. More complicated classification helps only modestly unless the system receives additional information, such as multiple operating periods or a controlled valve/hydrant test.

A separate research lineage on `main`/`kevin-test` investigated inverse diagnostics, fair sensor placement, grouped calibration/test evaluation, external EPANET checks, numerical stability, cross-seed transfer, and graph-Laplacian regularisation. Its most consequential finding is negative: the first Phase 4 graph-prior result was numerically invalidated, and the corrected frozen replication concluded **No Defensible Graph-Prior Benefit** under its tested assumptions. That lineage also confirmed that the local hydraulic solver's large-network failures were numerical rather than shared EPANET failures, while exposing negative-pressure warnings that prevent operational hydraulic claims.

## Evidence labels used below

- **Held-out:** configuration was frozen before evaluating the stated seeds.
- **Development:** used to choose a method, threshold, or feature set; not a generalisation estimate.
- **Exploratory:** useful for diagnosis or direction, but small, previously inspected, or not preregistered.
- **Invalidated:** retained for provenance but excluded from current claims.
- **Synthetic only:** truth and measurements come from project simulators rather than field/SCADA data.
- **Branch-only:** present on another audited branch, but not merged into the active adaptive-ML branch.

## Current canonical network and assumptions

The active research network is a reduced Titahi Bay/Gloaming Hill graph generated from public PCC/Wellington Water GIS where available:

| Item | Current value |
|---|---:|
| Network nodes | 45 |
| Pipes | 61 |
| Source | `PCC_PWRS261` Gloaming Hill |
| Hypothetical pressure sensors | 12 |
| Asset-informed candidate leak nodes | 10 |
| Candidate leak-rate range | 0.002 to 0.08 L/s |
| Coordinate systems | EPSG:4326 and EPSG:3857 |

Important scope decisions:

- The network is a research reduction, not a utility-grade operational hydraulic model.
- Sensor locations are hypothetical topology-aware logger placements, not deployed instruments.
- The Gloaming Hill boundary is modelled as a single source. Tuna Terrace/Pikarere is reserved for a separate pressure-zone or later multi-boundary extension.
- Public GIS geometry and some asset attributes are real; demands, missing attributes, sensor locations, leak events, and some elevation information are engineering assumptions or synthetic.
- The source node is excluded from leak sampling.
- No field pressure, SCADA, confirmed leak, or operational valve-state validation has been completed.
- The active adaptive-ML branch does not integrate an EPANET backend. Branch-only Phase 1 and closure studies on `kevin-test` completed matched EPANET checks under simplified zero-elevation, demand-driven Hazen-Williams assumptions; those results are summarised in Phase 8 and are not utility-model or field validation.

Reference: `docs/TITAHI_BAY_PUBLIC_SOURCE_REVIEW.md` and the metadata inside the canonical `network.json`.

---

## Phase 1 - Network, hydraulic, and project foundations (March-April 2026)

### Initial network problem and synthetic generation

The earliest commits established the water-network problem, synthetic network generation, and draft scenario generation. The project needed a repeatable graph containing nodes, pipes, demands, and hydraulic parameters before inverse localisation could be studied.

Implemented or attempted:

- network graph generation;
- demand and leak randomisation;
- synthetic scenarios;
- basic result storage and plotting;
- early forward/inverse alignment; and
- later directory cleanup and system documentation.

### Forward hydraulic solver

The forward model was progressively refined into a head-based hydraulic solver using continuity and Hazen-Williams head loss. Supporting work included:

- `WaterNetwork` data structures;
- hydraulic resistance and head-loss calculations;
- iterative forward solves with convergence flags;
- baseline and leak solves;
- finite-difference sensitivity calculation;
- scenario and measurement simulation;
- JSON/CSV loaders; and
- plotting and summary metrics.

The forward solver is the physical foundation for every later inverse experiment. The active branch does not itself establish EPANET equivalence, and no branch establishes equivalence with field behaviour. The narrower branch-only EPANET checks are recorded in Phase 8.

### Initial inverse model and pipeline alignment

The first inverse model introduced LASSO and Ridge-style reconstruction from pressure residuals. April work aligned the forward and inverse file conventions, added batch evaluation, and organised the code into the current `forward-model-refined/`, `inverse-model/`, and script layers.

The core mathematical approximation became:

```text
y ~= A x
```

where `y` is the sensor pressure residual, `A` is the finite-difference hydraulic sensitivity matrix, and `x` is the unknown nodal leak vector.

---

## Phase 2 - Controlled inverse experiments (May 2026)

### Core simplification

The initial real-life-like workflow contained pipe materials, age, soil, valves, hydrants, leakage fractions, and pipe-to-node leak mapping. Those features were useful for realism but made inverse-method debugging difficult.

`generate_core_dataset.py` was added to isolate a controlled nodal problem containing:

- a generated network;
- known demands;
- explicit sensor nodes;
- a no-leak baseline;
- a saved sensitivity matrix;
- direct random nodal leak vectors; and
- `y = A x + noise` sensor residuals.

This made leaks direct nodal outflows and ensured the forward and inverse models used the same saved matrix during debugging.

### Explicit sensor-count and placement experiments

The generator was changed from effectively observing all nodes to supporting explicit sparse sensor layouts:

```text
--sensor-count 0             -> all nodes
--sensor-count 10            -> random 10-node layout
--sensor-placement even      -> evenly spaced control
```

`run_sensor_count_sweep.py` compared 5, 10, 15, 20, and 40 sensors. Later work added deterministic topology-spread placement for the canonical pipeline and scenario analyses comparing random, degree, rank-greedy, and conditioning-greedy placements.

### LASSO, Ridge, and Elastic Net

The first main comparison tested:

- LASSO for sparsity;
- Ridge for stability under correlated columns; and
- Elastic Net as a sparse/stable compromise.

Lambda selection was corrected. The original approach selected regularisation by reconstructing held-out sensor equations, which did not necessarily improve leak localisation. The revised workflow selected lambda and threshold on validation leak-detection metrics such as F1, expected cost, top-1, or top-3, then evaluated a separate test split.

### Reconstruction failure and diagnostics

An early example had a true leak at node 27 while LASSO selected node 1 and Ridge spread mass across nodes. This triggered three checks:

1. **Sensitivity consistency:** datasets now save `sensitivity_A.npy`/CSV, and the inverse comparison uses the saved matrix by default.
2. **One-node residual scan:** trying every node independently showed node 27 was the best match with near-zero relative residual.
3. **LASSO normalisation:** disabling column normalisation did not repair the wrong-node selection.

Conclusion: the data and matrix were internally consistent; the failure came from strong sensitivity-column correlation and the regularised inverse formulation.

### One-sparse least-squares diagnostic

Trying every node as the only leak correctly recovered node 27 and its magnitude. This was retained as a diagnostic rather than the main LASSO/Ridge/Elastic Net comparison. It demonstrated that exact recovery could be possible for an individual noiseless one-leak sample even when the regularised methods failed.

### Sensitivity-correlation diagnosis

`analyze_sensitivity_correlation.py` measured absolute cosine similarity between sensitivity columns. Across the early sensor sweep, mean off-diagonal correlation was approximately 0.95, and almost every node had another node with correlation at or above 0.999.

This explained why:

- LASSO could choose the wrong member of a correlated group;
- Ridge spread estimates over similar nodes; and
- simply adding sensors did not fully solve the ambiguity.

### De-meaning sensor residuals

`--sensor-preprocess demean` removed the common pressure-drop component from `y` and from every sensitivity column. This improved use of the remaining spatial pattern.

Selected early results:

| Sensors | Method | Raw top-1 | De-meaned top-1 | Raw top-3 | De-meaned top-3 |
|---:|---|---:|---:|---:|---:|
| 10 | Ridge | 20% | 24% | 28% | 28% |
| 15 | Ridge | 20% | 20% | 48% | 64% |
| 40 | Ridge | 28% | 60% | 44% | 80% |

De-meaning helped, but the correlation heatmaps remained highly redundant.

### Denser lambda sweep

A 120-value LASSO/Ridge sweep on the 10-sensor de-meaned data selected LASSO lambda 1.0 and Ridge alpha approximately `1e-8`. Test top-1 remained 4% for LASSO and 24% for Ridge. Lambda tuning alone therefore did not rescue exact localisation.

### Candidate refinement

The project shifted from treating Ridge/LASSO as final answers to using them as candidate generators:

```text
linear ranking -> top-k candidates -> fit each candidate hydraulically -> choose smallest residual
```

On the early 10-sensor single-leak data:

| Method | Exact top-1 |
|---|---:|
| Ridge alone | 24% |
| Ridge + top-3 refinement | 28% |
| Ridge + top-5 refinement | 28% |
| Ridge + top-10 refinement | 80% |

LASSO refinement improved from 4% to 48% at top-10. The result showed that linear methods were more useful as shortlist generators than as final estimators.

### Two-leak candidate-pair refinement

The refinement was extended to every node pair in the shortlist, using non-negative least squares for:

```text
y ~= A[:, i] q_i + A[:, j] q_j
```

On a small 10-sensor, two-leak dataset:

| Method | Exact pair | At least one true leak |
|---|---:|---:|
| LASSO | 0% | 4% |
| Ridge | 0% | 32% |
| LASSO top-20 pair refinement | 24% | 44% |
| Ridge top-20 pair refinement | 48% | 80% |

Both true nodes appeared in the Ridge top-20 shortlist in 52% of cases; at least one appeared in 100%. This established shortlist recall as a separate bottleneck from final candidate selection.

### Real-life-like and cleaned workflows

Parallel May work created and cleaned real-life-like scenario generation, randomised sensor selection, result visualisations, batch evaluation, and network generation guides. These outputs are useful historical evidence but do not drive current claims; active experiments now use `data/current/` and `results/current/`.

---

## Phase 3 - Map-backed Titahi Bay research pipeline (June 2026)

### Public-GIS-backed network generation

`scripts/generate_realistic_map_network.py` was developed to obtain public PCC/Wellington Water asset geometry where available, reduce it to manageable research networks, impute missing engineering attributes, select source context, generate hypothetical sensors, and create current datasets.

Three active variants were retained:

- 45 nodes / 12 sensors - canonical;
- 45 nodes / 8 sensors - sparse deployment comparison; and
- 60 nodes / 12 sensors - topology-detail comparison.

Older generated networks were moved into `previous_generated/` or `archive/` so they would not silently drive current results.

### Public-source research decisions

The external/public-source review established:

- Gloaming Hill as the current single-source boundary;
- Tuna Terrace/Pikarere as a separate future scenario;
- static valves/hydrants as context, not known operational states;
- hypothetical rather than claimed real sensor locations; and
- leak-rate bounds scaled to the small reduced graph.

### Consolidated research pipeline

`scripts/run_full_experiment.py` and `scripts/research_pipeline/` added:

- OLS, Ridge, LASSO, and Elastic Net comparisons;
- matrix-rank, conditioning, singular-value, and L-curve diagnostics;
- topology/sensitivity node importance;
- geographic and topology clustering;
- effective-network reduced solves;
- coarse-to-fine regional search;
- failure-case and map-backed visualisations; and
- exploratory maintenance-priority scoring.

The small figure-oriented full experiment reported OLS as the best mean graph-distance method in that run, but also marked OLS unstable. Near-zero residuals did not imply correct localisation, demonstrating that an underdetermined model can fit sensor data almost perfectly while choosing the wrong nodes.

### Identifiability analysis

The canonical sensitivity matrix has shape 12 x 45, algebraic rank 12, entropy effective rank 1.54, and condition number approximately 4,689. Many node pairs have absolute correlation indistinguishable from 1.0.

PCA/signature analysis further found:

- 98.8% of raw node-signature variance in the first principal component;
- 92.3% even after shape normalisation;
- 55 one/two-leak configurations from the ten candidates;
- 45 disjoint configuration pairs separated by less than one assumed noise standard deviation; and
- the closest disjoint pair, node 25 versus nodes 23+28, separated by only 0.042 sigma with cosine similarity 0.999998.

These results provide the main physical/statistical explanation for the low exact-node ceiling.

### Effective-network, regional-search, and maintenance prototypes

The project tested cluster-level localisation and within-cluster refinement, then combined simulated miss frequency, sensor coverage, node importance, uncertainty, and regional error into maintenance recommendations.

These were useful prototypes for translating inverse results into action. However, the canonical full experiment reported an effective-network mean graph-error improvement of -0.2 edges, so clustering did not establish an accuracy improvement. Maintenance rankings are simulation-derived decision-support examples, not asset-management recommendations for a real utility.

---

## Phase 4 - Reproducible statistical and nonlinear benchmarks (late June-July 2026)

### Canonical linear benchmark

`scripts/run_canonical_benchmark.py` created a larger benchmark with:

- 1,800 test cases;
- seeds 42, 314, and 2026;
- 100 trials per one/two-leak and 0%, 1%, 5% noise condition;
- separate validation seed 8,675,309 for regularisation;
- seed-clustered bootstrap confidence intervals; and
- both unrestricted and ten-candidate-constrained metrics.

Ridge was the best method under the preregistered candidate-constrained graph-distance outcome:

| Ridge metric | Result |
|---|---:|
| Candidate top-1 hit | 49.4% |
| Candidate top-3 hit | 77.6% |
| Candidate exact set | 34.1% |
| Mean candidate graph error | 2.24 edges |

Unrestricted exact support was only 12.2%. The gap showed that performance depended strongly on the asset-informed candidate prior.

### Nonlinear hydraulic refinement benchmark

`scripts/run_nonlinear_refinement_benchmark.py` separated truth generation from inference by perturbing demand and pipe roughness, adding an absolute noise floor and common pressure drift, and fitting bounded hydraulic single-node and node-pair hypotheses.

The 360-case top-five benchmark produced:

| Method | Exact set | Mean graph error | Mean runtime/case |
|---|---:|---:|---:|
| Ridge | 39.7% | 1.58 edges | 0.009 s |
| Linear residual refinement | 62.5% | 0.46 edges | 0.002 s |
| Nonlinear refinement | 66.1% | 0.38 edges | 0.215 s |

All-true shortlist coverage was 75.6%, so even perfect reranking could not recover every case. Nonlinear refinement helped most when the true support was already available, but was substantially slower.

### Optuna tuning with oracle leak count

An initial hardened Optuna study tuned shortlist size, Ridge alpha, nonlinear evaluations, and pressure-bias fitting while supplying the true leak count. On 150 held-out cases, top-8 tuning produced:

- exact set 49.3% versus 48.0% for the default;
- graph error 0.72 versus 0.93 edges; and
- runtime 1.49 versus 0.33 seconds per case.

The exact-rate change was not established (`-4.0` to `+6.7` percentage-point interval), while graph-error reduction was positive. The experiment was a useful accuracy/runtime study but not an end-to-end result because the leak count was given.

### Unknown-count Optuna studies

The next studies fitted both single and pair hypotheses and used a BIC-style complexity rule:

- A 60-case tuned unknown-count run achieved 35% exact support, 65% count accuracy, and 0.82-edge mean error.
- Its default unknown-count comparison achieved 26.7% exact support and 56.7% count accuracy.
- An oracle-count control achieved 40% exact support, showing that count inference accounted for some, but not all, of the remaining gap.
- A separate 30-case top-8 reranker attempt achieved only 23.3% exact support and 46.7% count accuracy. It was not adopted.

These small runs motivated a learned, explicitly calibrated leak-count model.

### Preliminary stacked reranker

Candidate-level features from Ridge, linear fits, nonlinear fits, rates, ranks, topology, and solver diagnostics were used to train:

- a one-versus-two leak classifier; and
- an exact-candidate classifier for final reranking.

On only 30 test cases, the stacker achieved 50% exact support versus 30% for the BIC baseline and 60% count accuracy. However, the threshold used only 12 calibration cases, and it predicted one leak for 12 of 15 two-leak cases. This was explicitly treated as preliminary.

---

## Phase 5 - Expanded ML pipeline and adaptive shortlists (July 2026)

### Literature review and method selection

`docs/ML_PIPELINE_RESEARCH_PLAN.md` reviewed residual classification, Bayesian/generative approaches, simultaneous-leak zone classification, hierarchical localisation, graph-aware evidence, sensor placement, BattLeDIM, and split leakage.

The immediate comparison deliberately used small-data tabular models rather than a neural network:

- regularised logistic regression;
- shrinkage LDA;
- distance-weighted k-NN; and
- class-balanced random forest.

Seed-grouped splits were made mandatory because random scenario splits can leak simulator-specific structure.

### Expanded seed-disjoint stacked benchmark

The protocol used 24 mutually disjoint seeds:

| Split | Seeds | Cases |
|---|---:|---:|
| Training | 10001-10008 | 384 |
| Calibration | 11001-11006 | 360 |
| Fresh test | 15001-15010 | 600 |

Four-fold seed-grouped cross-fitting produced auditable out-of-fold probabilities. Calibration selected logistic regression with a two-leak threshold of 0.70; the four methods were close, so no superiority claim was made for more complex models.

Held-out results:

| Method | Exact support | Count accuracy | Mean graph error |
|---|---:|---:|---:|
| Selected stacked model | 40.5% | 71.7% | 0.65 edges |
| Nonlinear BIC baseline | 36.5% | 68.7% | 0.89 edges |

The +4.0-point exact-support difference and 0.23-edge graph improvement had seed-clustered intervals above zero. The +3.0-point count improvement did not. One-leak recall was 90.3%; two-leak recall was 53.0%. Exact two-leak support fell to 7% at 5% noise.

An earlier expanded run reused five preliminary test seeds. It is retained under `stacked_reranker_expanded/` as an **invalidated development audit** and is excluded from current generalisation claims.

### Fixed shortlist recall audit

Maximum top-10 candidate fits enabled an explicit recall/cost comparison:

| k | Calibration recall | Test recall | Mean test fits |
|---:|---:|---:|---:|
| 5 | 58.1% | 63.5% | 14.1 |
| 8 | 83.6% | 85.5% | 33.4 |
| 10 | 100% | 100% | 50.7 |

Top-10 was the complete ten-node asset prior, not a scalable shortlist achievement. The result motivated adaptive top-8 to top-10 escalation.

### Adaptive shortlist v1 - promising development result, failed confirmation

V1 trained a class-balanced logistic model to predict whether top-8 missed any true leak. Calibration selected threshold 0.46:

| Calibration policy | Recall | Expansion | Mean fits | Exact support |
|---|---:|---:|---:|---:|
| Fixed top-8 | 83.6% | 0% | 33.16 | 42.5% |
| Adaptive v1 | 95.6% | 45.6% | 40.76 | 45.6% |
| Fixed top-10 | 100% | 100% | 50.49 | 45.6% |

The policy was frozen and tested on new seeds 16001-16010. It achieved 93.0% recall, missing the 95% target, despite saving 20.2% of candidate fits and nearly matching top-10 downstream metrics.

This negative confirmation was retained. The holdout was not used merely to lower the threshold.

### Conservative adaptive shortlist v2 - successful confirmation

V2 added:

- Ridge rank-8/9/10 boundary evidence;
- pair sensitivity correlation;
- second-leak stability and residual-margin evidence;
- explicit confident/uncertain/highly-uncertain states; and
- a selection rule requiring the seed-bootstrap 95% lower calibration-recall bound to reach 95%.

Calibration selected expansion threshold 0.37 and review threshold 0.75. The complete policy was frozen before testing seeds 17001-17010.

All 600 cases completed with zero truth-generation and nonlinear failures:

| Policy | Shortlist recall | Expansion | Review | Mean fits | Exact support | Count accuracy | Graph error |
|---|---:|---:|---:|---:|---:|---:|---:|
| Fixed top-8 | 86.5% | 0% | 0% | 33.27 | 44.2% | 72.8% | 0.78 |
| Adaptive v2 | **96.3%** | 51.7% | 15.0% | **42.09** | 43.5% | 73.7% | 0.76 |
| Fixed top-10 | 100% | 100% | 0% | 50.78 | 43.8% | 73.8% | 0.76 |

Adaptive v2 saved 8.69 fits per case, or 17.1%, with a seed-clustered 95% interval of 8.27 to 9.16. Differences from fixed top-10 in exact support, count accuracy, and graph error all spanned zero.

The result was not uniform across conditions. Two-leak count recall remained 51%, and complete shortlist recall for two leaks at 1% noise was 92%.

Relative to nonlinear BIC on the same holdout, adaptive v2 improved exact support by 7.7 points, count accuracy by 6.0 points, and graph error by 0.28 edges; the corresponding seed-clustered intervals were above zero.

### True staged fitting

`scripts/research_pipeline/staged_reranker.py` implemented real incremental work:

- top-8 stage: 8 singles plus 28 pairs = 36 hypotheses;
- expansion: only 19 new hypotheses involving ranks 9 or 10; and
- full top-10 total: 55 possible hypotheses before convergence filtering.

The code is unit tested. Confirmation datasets intentionally fitted every top-10 candidate for auditability, so the 17.1% result is a candidate-fit saving rather than a measured end-to-end wall-clock saving. A dedicated runtime benchmark is still required.

---

## Phase 6 - Linearisation and robustness limits (July 2026)

`scripts/run_linear_limitations_benchmark.py` was added to separate model-form error from shortlist and count mistakes.

### Controlled linearisation study

The study compared:

- a fixed baseline sensitivity matrix;
- a tangent recomputed in the true operating regime; and
- matched nonlinear fitting with the true support/count supplied.

Across 112 controlled converged cases:

- median fixed-`A` response error was 8.8%;
- median regime-tangent error was 2.1%;
- at 0.08 L/s per node, tangent error reached 11.3% for one leak and 12.5% for two;
- two-leak superposition error rose from 0.15% at 0.002 L/s to 4.94% at 0.08 L/s;
- oracle-support rate error was 12.9% for fixed `A`, 3.0% for the regime tangent, and effectively numerical precision for matched nonlinear fitting.

Therefore, even perfect node/count knowledge does not remove finite-amplitude and operating-regime error from a fixed linear inverse model.

One 16-case controlled regime was excluded because the regime sensitivity failed to converge; this failure is recorded rather than silently dropped.

### Robust linear baselines

Calibration-only tuning compared Ridge, Huber-Ridge, and non-negative graph-fused LASSO under clean and shifted conditions.

Selected observations from 180 converged held-out cases:

- clean top-1: graph-fused LASSO 66.7% versus Ridge 50.0%;
- one-sensor outlier: Huber-Ridge 45.8% versus Ridge 12.5%;
- combined OOD: graph-fused LASSO and Huber-Ridge 25.0% versus Ridge 12.5%; and
- all methods remained weak under combined shift.

The graph-fused correctness calibrator had the best mean Brier score (0.169) and ROC AUC (0.758), but the sample is preliminary. Twelve of 192 attempted robustness truth cases failed, mainly under demand and combined OOD conditions, and remain in dedicated failure CSVs.

The code and four focused tests pass lint and type checking, but this work is currently an uncommitted local increment pending a separate commit.

---

## Phase 7 - Graph-aware inspection zones (19 July 2026)

### Motivation

Exact localisation remained 43.5% even when shortlist coverage reached 96.3%. This suggested that the operational output should represent hydraulic ambiguity instead of forcing a unique node.

### Graph-aware grouping

The zone layer combines:

- 60% hydraulic signature similarity;
- 25% topological proximity; and
- 15% geographic proximity.

Shortlisted nodes within two graph hops and with combined affinity at least 0.70 are grouped into connected inspection zones. Zones containing final predicted nodes and stronger Ridge evidence are prioritised.

### Pruned-zone attempt - rejected

The first policy limited output to five zones. On the existing 600-case v2 holdout it saved only 0.14 candidate nodes per case but reduced complete coverage from 96.3% to 94.5%. This tradeoff was rejected.

### Conservative zone policy

The final design preserves every adaptive-shortlist node and uses graph structure only to group and prioritise them.

On seeds 17001-17010:

| Metric | Result |
|---|---:|
| All true leaks somewhere in returned zones | 96.33% |
| At least one true leak in returned zones | 98.67% |
| Mean zones | 5.04 |
| Mean candidate nodes | 9.03 |
| Median cumulative nodes to all truth, among covered cases | 4 |
| 90th percentile cumulative nodes to all truth, among covered cases | 8 |
| All truth in first zone | 50.0% |
| All truth within first two zones | 80.3% |
| All truth within first three zones | 87.8% |

The cumulative inspection metric is retrospective. It means that, after ordering zones, the zone containing the final true leak was reached within four cumulative candidate nodes in half of covered cases. It does not guarantee that four inspections solve a new case, and a real inspector may not immediately know that all leaks have been found.

The zone evaluation reused the already-known v2 holdout. Complete coverage is mathematically preserved because no shortlist node is removed. The new evidence is about grouping and ordering, not an independent new confirmation of 96.3% coverage. A future fresh-seed evaluation is needed before making a confirmatory claim about the inspection-order statistics.

Implementation and results were committed as `0cdc31a` on `codex/adaptive-ml-pipeline-v2`.

---

## Phase 8 - Cross-branch validation and graph-prior research lineage (June-20 July 2026)

**Status:** branch-only evidence audited from `kevin-test`; its history contains `main` and `integration/kevin-test-cleaned`. It is not merged into the active `codex/adaptive-ml-pipeline-v2` branch.

### Branch coverage and provenance

The repository branch graph was audited without checking out or merging another branch:

| Ref | Relationship to this log's active branch | Unique contribution audited |
|---|---|---|
| `main` at `bcc0ca1` | Separate 24-commit lineage | Inverse diagnostics, sensor-density work, forward/sensitivity validation, constrained solvers, ambiguity metrics, fair sensor placement, robustness, and regional refinement |
| `integration/kevin-test-cleaned` at `05102e3` | Integration ancestor | Combination of the earlier `main`, `kevin-test`, and cleanup work |
| `kevin-test` at `51911fe` | Descends from `main`; 38 commits not in the active branch | Grouped evaluation, Phases 0-4, corrected topology-prior replication, repository/evidence consolidation, and EPANET full-family closure/noise stress |
| `Cleaned` at `ca21d24` | Separate one-commit tip | `.gitignore` policy for regenerable research artifacts; no additional experiment result |

Because `main` is an ancestor of `kevin-test`, the `kevin-test` audit covers its scientific work as well as the later additions. The result paths below describe that branch's tree; many do not exist on the active branch.

### Inverse diagnostics, sensor density, and regional solving

The branch extended the fixed Titahi Bay/Gloaming Hill comparison to `n45_sensors8`, `n45_sensors12`, and `n60_sensors12`, then built a 16-case grid spanning n45, n60, n75, n100, and n150 with several sensor counts.

Key diagnostic results:

- all three fixed inverse systems were underdetermined, with effective rank only about 1.1-1.5;
- raw OLS obtained nearly zero sensor residual while remaining dense and sometimes spatially wrong;
- on `n60_sensors12`, raw OLS Top-3 hit rate was 0.32 despite residual `2.86e-15`, while clipped truncated SVD with eight components reached 0.84;
- distance to the nearest sensor was strongly associated with error, including Spearman 0.95 with mean graph error on `n45_sensors8` and -0.73 with Top-3 success on `n60_sensors12`; and
- sensitivity-column similarity explained repeated confusion among hydraulically similar nodes.

Regional/effective-network methods grouped nodes by topology, geography, sensor distance, sensitivity signature, or hybrid similarity, then solved coarsely before local refinement. The strongest exploratory result was on `n60_sensors12`: mean graph error fell from 5.06 to 2.26 hops, node Top-3 reached 0.84, and the mean search space fell by 73%. A later controlled 36-row evaluation showed improvement in 22 rows, worsening in 13, and no change in one. The clearest controlled gain was NNLS on `n60_sensors12`, with mean graph-error delta -3.48 hops and interval [-4.70, -2.26]. Decision: regional refinement is promising and configuration-dependent, not universally better.

The fair sensor-placement benchmark retained 1,360 source rows, wrote 800 deployable ranking rows, and formed 160 fair comparison groups. Clean, scenario-noisy, diagnostic, and oracle placements were kept separate so favourable oracle layouts could not be presented as deployable evidence.

### Methodology deep dive and grouped Phase 0 evaluation

The 10 July methodology deep dive evaluated regularisation choice, robustness, shortlist burden, local linearity, regional refinement, and iterative budgets across the sensor-density grid:

- residual-minimum lambda selection disagreed with the retrospective graph-error oracle in 83.3% of 48 comparisons;
- only 46% of attempted local-linearity comparisons were hydraulically accepted; and
- historical candidate coverage and parameter choices were correctly reclassified as descriptive/oracle evidence because the same labelled rows had been used for selection and reporting.

The grouped evaluation protocol then split each dataset by original scenario row so alternate views of one scenario could not straddle calibration and test. It retained 2,400 training, 208 calibration, and 192 test samples with zero overlap. On 96 paired test groups, graph-primary selection beat residual-minimum in 30, tied in 34, and lost in 32; its pooled mean graph error was 2.737 versus 2.632 for residual-minimum. This did not make residual fit a localisation metric; it showed that the small single-seed calibration sets did not reliably select the retrospective opportunity.

Shortlist policies remained expensive. For calibration targets 0.80/0.90, mean test coverage ranged roughly 0.767-0.853 and mean candidate burden roughly 50-64 nodes depending on measurement mode. Many groups had no feasible calibration rule. A CPython 3.12 reproduction passed 144 tests but changed 179 of 864 selected-parameter rows relative to the frozen Python 3.11 authority, so it was retained as an environment-sensitivity audit rather than silently substituted.

### Phase 1 external hydraulic and sensitivity validation

Matched EPANET 2.2/WNTR checks passed first on a micro-network and then on the canonical n45 network under a zero-elevation, source-referenced, demand-driven Hazen-Williams contract. On n45:

- transformed-head normalised MAE was 0.146%;
- flow normalised L1 error was 0.0045%;
- all 61 active-pipe flow directions agreed; and
- both engines satisfied continuity and source-supply checks.

Representative near/middle/far leak responses passed. Fresh local and EPANET 12-by-44 sensitivity matrices differed by 0.201% in relative Frobenius norm and had minimum column cosine similarity 0.999999998. The saved legacy sensitivity cache failed a stricter provenance/reproduction gate (`1.36e-7` error versus `1e-8` threshold), so it was preserved and a separate current-solver matrix was used.

In noiseless single-leak inverse tests, all-node NNLS Top-1 was 43.2% with the current local matrix and 68.2% with the EPANET matrix; candidate-constrained NNLS reached 90% and 100%, respectively. Positive Ridge had different trade-offs, including all-node EPANET Top-3 of 81.8%. These results confirmed implementation alignment and persistent ambiguity; they did not validate field pressures, multiple leaks, pressure-dependent leakage, or operational use.

### Phase 2 hydraulic numerical-stability study

The branch ran 77 retry-disabled cases over n45, n60, n75, n90, n100, n125, and n150. Local zero-start convergence was 11/11 through n75, 9/11 at n90 and n100, 7/11 at n125, and 1/11 at n150. All 18 failures were retained; the graphs were connected, source-reachable, and demand-balanced, and failures were classified as local numerical stagnation.

Intervention results:

| Intervention | Converged | Interpretation |
|---|---:|---|
| Flow-derived initial heads | 77/77 | Recovered all 18 failures and lost no successes |
| MINPACK diagonal scaling | 55/77 | Recovered four failures but lost eight previous successes |
| Zero-start trust-region least squares | 0/77 | Recovered none and took about 865 seconds |
| EPANET matched solver | 77/77 in the completeness supplement | Converged on every local failure |

Decision: the large-network disagreement was a local initialisation/solver failure, not evidence that the saved networks were disconnected or that EPANET shared the failure. Flow-derived initialisation remained a separately labelled intervention pending transfer and cyclic-graph audits.

### Phase 3 cross-seed generalisation

Five generator seeds and 25 planned networks were frozen before evaluation. Sensitivity generation succeeded for only 12 networks and failed for 13, including every n100 and n150 case. The successful n45-n75 subset contained 40 sensor configurations and 1,000 grouped scenarios: 520 calibration and 480 untouched test.

On that partial scope:

- residual-minimum minus graph-primary mean graph-distance contrast was -0.047 hops with seed-clustered 95% interval [-0.241, 0.167];
- graph-primary was favoured in only two of five seeds;
- the deployable test-to-oracle gap was positive in all five seeds and pooled to 0.423 hops [0.230, 0.578];
- Ridge's graph-primary mean was 0.986 hops; and
- shortlist targets 0.80/0.90 transferred at rates 0.598/0.743, with test coverage 0.799/0.886 and burdens of 17.9/20.1 nodes.

Decision: this supports limited n45-n75 synthetic transfer only. Failed n100/n150 families stayed in the denominator and were not replaced with convenient seeds.

### Phase 4 graph-Laplacian inverse method - historical result, then invalidated

The first Phase 4 implementation added non-negative graph-Laplacian Ridge and compared it with Ridge, NNLS, and Positive Ridge on the successful Phase 3 subset. It initially reported benefits for the derived all-node one-leak view: -0.269 hops under clean measurements and -0.123 under scenario noise. All primary two-leak intervals crossed zero, candidate-clean performance was 0.115 hops worse, and 183 paired cases matched an oversmoothing pattern. Even before the validity audit, the result was conditional rather than a general win.

This Phase 4 evidence was later **invalidated**. Its bounded TRF backend could report success while returning materially inaccurate non-negative solutions. In a reconstructed 23,040-solve replay, 15,081 solves failed the frozen numerical contract; correction changed 19,248 coefficient vectors, 13,312 Top-1 rankings, 736 of 1,280 selections, and 28 aggregate effect directions. The historical Phase 4 claims must not be used as current evidence.

### Corrected, frozen topology-prior replication

The follow-up workstream froze equations, data, seeds, roles, grids, solver diagnostics, selection order, hashes, and practical thresholds before corrected test access. Production bounded solves used dedicated SciPy NNLS and independent BVLS references. Gate 1 passed all 79,450 validation cases; calibration passed 230,880/230,880 primary two-leak and 461,760/461,760 derived one-leak solves, with 640 selections frozen per view.

The primary test completed 7,680 solves: 7,678 passed and two retained noisy n45/s15 baseline solves failed the frozen KKT limit. The derived test passed 15,360/15,360. Against matched Positive Ridge, graph-prior distance benefits were:

| Space | Measurement | Positive Ridge minus graph method |
|---|---|---:|
| All-node | Clean | -2.240 hops |
| All-node | Scenario-noisy | -0.428 hops |
| Candidate | Clean | -0.639 hops |
| Candidate | Scenario-noisy | +0.203 hops |

Only noisy candidate inversion had a positive mean, but +0.203 missed the frozen +0.25-hop practical threshold, was positive in only three of five seeds, and had an interval including zero. Noisy candidate Top-5 improved by 7.24 percentage points, but the joint distance, consistency, burden, and spreading contract failed. Gate 2 passed for methodological completeness; Gate 3 failed. Final outcome:

> **No Defensible Graph-Prior Benefit.** The corrected frozen replication did not establish a reproducible and practically meaningful benefit from graph-Laplacian regularisation under the tested assumptions.

A separate sensitivity-matrix study generated 45 matrices across three network sizes, five perturbation steps, and demand multipliers 0.8/1.0/1.2. It retained four hydraulic generation failures; median independent-response mismatch was 2.51%, maximum was 29.93%, and effect direction changed in three of six size/space groups. This reinforced the negative decision and the need to establish Jacobian convergence.

### EPANET full-family closure and fixed-noise stress

The final `kevin-test` workstream preserved a three-network pilot, then generated matched EPANET matrices for the complete frozen 25-network family: five seeds each at n45, n60, n75, n100, and n150. All 25 baselines and all 2,125 perturbation columns completed, and all 80 sensor slices passed alignment checks. This closed the earlier algebraic matrix-generation gap for large networks.

However, every one of the 2,150 EPANET solve rows carried warning code 6: negative pressure at one or more positive-demand junctions. States were finite and continuity residuals were at most `7.37e-14 m3/s`, so they passed the preregistered algebraic gate, but the warning prevents pressure-feasible or operational hydraulic claims.

Under exact-matrix, noiseless NNLS at the highest sensor count, n150 mean Top-1 was 0.981 across five seeds (range 0.940-1.000; 745 node cases). This is an identifiability ceiling because the same EPANET matrix both generated and inverted each linear observation. With fixed 0.1 mm perturbations, n150 mean Top-1 collapsed to 0.078 under independent sensor noise and 0.060 under combined noise and common drift. The result demonstrates severe noise fragility, not independent nonlinear leak-truth performance. A local warm-start/continuation recovery experiment was designed but not executed.

### Repository and evidence consolidation on the separate lineage

The branch reorganised the research repository while preserving frozen evidence:

- reader-facing documentation was consolidated around `README.md`, `docs/PROJECT_GUIDE.md`, `docs/REPRODUCTION.md`, `docs/RESEARCH_LOG.md`, and `docs/VALIDATION_CONTRACTS.md`;
- Phase 0-4 protocols, closeouts, and schemas were moved without content changes to `docs/archive/frozen_validation/`, and maintained runners were updated to resolve those exact copies;
- root Python utilities were moved under `scripts/` or archived when superseded/broken, while stable import names were preserved;
- duplicate CI/test bootstrap logic was consolidated, but distinct scientific tests and failed-attempt artifacts were retained; and
- active, previous-generated, and frozen result authorities were separated instead of deleting inconvenient historical evidence.

One attempted Matplotlib cache-path cleanup changed a source file protected by a frozen SHA-256 contract. The test suite rejected it and the edit was reverted, demonstrating that convenience cleanup could not override preregistered evidence. The separate `Cleaned` tip added only ignore rules for regenerable research artifacts; it contributed no new model result. Later result-folder cleanup preserved indexed/frozen evidence and did not change the scientific decisions summarised above.

### Cross-branch decision

The branch-only validation work strengthens several conclusions already reached by the adaptive-ML track:

- low residual does not establish correct localisation;
- ambiguity is structured by sensor distance and sensitivity similarity;
- more sensors usually help, but operating diversity and physically valid models matter;
- regional outputs are more defensible than forced exact-node answers;
- explicit graph smoothing is not automatically beneficial and may spread coefficient mass; and
- additional independent information, such as multiple operating snapshots or a controlled hydraulic intervention, remains the highest-value next direction.

It also changes one historical statement: an EPANET comparison has been completed on another branch, but only under simplified and, in the full-family run, negative-pressure conditions. The remaining need is pressure-feasible, calibrated, multi-period, and ultimately field-based validation.

Authoritative branch-only narrative: `kevin-test:docs/RESEARCH_LOG.md`. Frozen result authorities include `kevin-test:results/next_phase/`, `kevin-test:results/workstreams/numerically_verified_topology_prior_replication_v1/`, and `kevin-test:results/workstreams/epanet_large_network_closure_v2/`.

---

## Attempt and failure register

This section prevents negative results from disappearing when the project moves on.

| Attempt | Outcome | Decision |
|---|---|---|
| Plain LASSO/Ridge as exact locator | Poor under correlated signatures | Retain as baselines/candidate generators |
| Disable LASSO normalisation | Did not fix wrong-node selection | Rejected as primary explanation |
| Denser lambda sweep | Did not rescue 10-sensor exact localisation | Stop treating hyperparameter search as the main solution |
| More sensors alone | Helped de-meaned ranking, but near-parallel signatures persisted | Sensor placement/operating diversity matters more than count alone |
| Effective-network clustering | No established canonical accuracy gain; mean improvement was negative | Retain as exploratory regional tool |
| Optuna oracle-count tuning | Improved graph error but not exact support; about 4.5x slower | Useful ceiling study, not end-to-end model |
| Top-8 unknown-count reranker | 23.3% exact and 46.7% count accuracy on 30 cases | Not adopted |
| Preliminary stacker | Encouraging 50% exact on 30 cases but severe two-leak under-detection | Expanded substantially before claiming anything |
| First expanded run | Reused five old test seeds | Invalidated for generalisation; retained as development audit |
| Adaptive v1 | Development recall 95.6%, fresh confirmation 93.0% | Failed target; retained as negative confirmation |
| Zone pruning | 94.5% coverage for negligible workload saving | Rejected; preserve full shortlist |
| Fixed linear model under regime shift | Non-negligible model-form and rate errors remain even with oracle support | Use nonlinear/multi-regime evidence where needed |
| Robust methods under combined OOD | Best top-1 only 25% | No robustness claim |
| Residual-minimum vs graph-primary calibration | Mixed across 96 grouped tests; graph-primary won 30, tied 34, lost 32 | Keep residual and localisation selection as separate comparators |
| Historical large-network local solves | 18/77 zero-start failures, falling to 1/11 convergence at n150 | Classify as numerical stagnation; flow-derived starts recovered 18/18 |
| Phase 3 full-family cross-seed inverse run | 13/25 sensitivity generations failed, including all n100/n150 cases | Retain failures; restrict inverse claims to successful n45-n75 scope |
| First Phase 4 graph-prior study | 15,081/23,040 reconstructed solves failed the later numerical contract | Invalidated; do not use its reported benefit |
| Corrected graph-prior replication | Practical/consistency gate failed despite isolated secondary gains | Final decision: No Defensible Graph-Prior Benefit |
| Sensitivity finite-difference robustness | Median response mismatch 2.51%, maximum 29.93%; directions changed | Establish Jacobian convergence before broad method claims |
| Full-family EPANET closure | 25/25 matrices completed, but all 2,150 solves had negative-pressure warning code 6 | Algebraic evidence only; no pressure-feasible/operational claim |
| EPANET fixed-noise stress | n150 Top-1 fell from a 0.981 noiseless ceiling to 0.078/0.060 under noise/combined drift | Exact-matrix clean performance is fragile and not field evidence |
| Local warm-start/continuation closure v2 | Protocol designed but not executed | Remains open work, not a result |

## Current software and research components

### Forward and data generation

- `forward-model-refined/`: hydraulic network, solver, sensitivity, measurements, and scenarios.
- `network_generator.py`: synthetic topology generation.
- `scripts/generate_realistic_map_network.py`: public-GIS-backed map network generation and reduction.
- `generate_core_dataset.py`: controlled nodal inverse datasets.

### Linear and legacy inverse work

- `compare_lasso_ridge_classification.py`: validation-based LASSO/Ridge/Elastic Net comparison and candidate refinement.
- `run_sensor_count_sweep.py`, `plot_lambda_sweep.py`, and `analyze_sensitivity_correlation.py`.
- `inverse-model/`: solvers, metrics, loaders, and refinement helpers.

### Current research pipeline

- `scripts/run_full_experiment.py`: figure-oriented full research workflow.
- `scripts/run_research_analysis_suite.py`: scenario-file diagnostics.
- `scripts/run_canonical_benchmark.py`: primary linear statistical benchmark.
- `scripts/run_nonlinear_refinement_benchmark.py`: realistic nonlinear fitting benchmark.
- `scripts/run_optuna_tuning.py`: persistent Optuna studies.
- `scripts/run_stacked_reranker_benchmark.py`: learned count/candidate stacker.
- `scripts/run_adaptive_shortlist_benchmark.py` and `scripts/run_adaptive_shortlist_holdout.py`.
- `scripts/run_graph_aware_zone_evaluation.py`.
- `scripts/run_linear_limitations_benchmark.py`.

### Branch-only validation stack

The following components were audited on `kevin-test` and are not integrated into the active branch:

- grouped evaluation and frozen Phase 0-4 protocols;
- external hydraulic, leak-response, sensitivity, and inverse checks using EPANET/WNTR;
- numerical-stability, cross-seed, and graph-structured inverse runners;
- dedicated NNLS/BVLS numerical-validity and corrected topology-prior replication tools; and
- full-family EPANET closure, identifiability, and fixed-noise stress workflows.

The branch also reorganises maintained scripts under `scripts/`, consolidates its documentation into `docs/PROJECT_GUIDE.md`, `docs/REPRODUCTION.md`, `docs/RESEARCH_LOG.md`, and `docs/VALIDATION_CONTRACTS.md`, and preserves frozen protocols under `docs/archive/frozen_validation/`.

### Testing and quality status

On the active branch, all 46 repository tests passed as of 19 July 2026. The graph-aware and linear-limitations increments pass focused lint/type checks. A repository-wide Ruff run still reports 72 pre-existing issues in older scripts, mostly import ordering, intentional path/bootstrap imports, long lines, and a small number of unused variables.

The separate `kevin-test` record reports 212 passing tests for the completed corrected topology-prior workstream, with its 14-file workstream surface clean under Ruff and Pyright. Its later repository consolidation reported 187 passing tests, zero findings on the maintained CI lint/type-check surface, and large inherited repository-wide style/type backlogs. These counts describe different branch states and scopes and must not be added together. The project remains reproducible research code, not a packaged production application.

## Current interpretation and supported claims

### Supported by the present synthetic evidence

- The inverse problem is underdetermined and extremely ill conditioned.
- Sensitivity signatures for many nodes and node pairs are almost indistinguishable.
- Ridge is useful as a candidate generator even when it is a weak exact locator.
- Linear or nonlinear candidate refinement materially improves over raw Ridge when truth enters the shortlist.
- Learned count/ranking models improve over the BIC-style baseline on the current synthetic protocol.
- Adaptive v2 preserves approximately 96% complete shortlist coverage while reducing estimated candidate fits by approximately 17% relative to always using top-10.
- Graph-aware zones make the shortlist more honest and operationally interpretable without claiming exact identifiability.
- Branch-only matched-engine tests show that the local and EPANET implementations can agree closely under a simplified equation contract.
- Branch-only numerical evidence shows that zero-head initialisation causes avoidable large-network local-solver failures and that flow-derived initial heads can recover the tested failures.
- The corrected branch-only replication does not support a practically meaningful graph-Laplacian prior benefit under its frozen synthetic protocol.

### Not supported yet

- A guaranteed real-world coverage rate.
- Reliable exact automatic node/pair localisation.
- Reliable noisy two-leak count inference.
- Measured end-to-end runtime savings from staged fitting.
- Generalisation to field pressures, live demands, actual valve states, or confirmed leaks.
- Equivalence with a pressure-feasible, utility-calibrated hydraulic model. The branch-only EPANET checks are narrower implementation/algebraic comparisons.
- Automated valve/hydrant operation or production deployment.

## Recommended operational framing

The current output should be presented as:

```text
Inspect these candidate zones in this order.
The available pressure measurements do not uniquely identify one node.
The returned set had 96.3% complete coverage under the stated synthetic test protocol.
Escalate highly uncertain and two-leak cases for additional measurements or testing.
```

Use “empirical coverage” rather than “guarantee.” Exact-node accuracy, count accuracy, condition-level performance, and inspection workload must be reported beside shortlist coverage.

## Next experiments and decisions

### 1. Multiple operating snapshots - recommended next implementation

Generate the same persistent one/two-leak support under several demand conditions, such as morning, afternoon, and night. Combine the evidence before count and location inference.

Primary questions:

- Does multi-period evidence improve two-leak count recall?
- Can 95% complete zone coverage be maintained with fewer than nine nodes?
- Which aggregation works best: concatenated residuals, joint likelihood, or sequential updating?
- Does the improvement persist under demand/model mismatch and temporal splits?

Use new seeds, not 150xx-170xx, for the final confirmation.

### 2. Controlled hydraulic test recommendation

When several zones remain plausible, simulate operator-approved valve or hydrant tests and choose the intervention with the greatest expected reduction in ambiguity. Collect new pressures, update the ranking, and compare the before/after candidate set.

The initial system should recommend tests only; it must not operate network assets automatically.

### 3. Improve noisy two-leak evidence

- retain one/two-leak recall separately;
- consider graph-aware or joint pair-ranking features;
- add more noisy two-leak calibration cases;
- consider calibrated abstention rather than forcing a count; and
- evaluate zone-level rather than exact-pair targets.

### 4. Confirm staged runtime

Run the true incremental path end to end and report wall-clock, hydraulic evaluations, convergence, and accuracy against exhaustive top-10 processing.

### 5. Independent physical validation

- integrate or reproduce the branch-only EPANET checks in the chosen final code line;
- correct the negative-pressure/zero-elevation model limitations before treating the full-family closure as physically feasible;
- cross-check multiple operating snapshots and nonlinear leak responses, not only exact-matrix linear observations;
- obtain or construct multi-period data;
- seek field pressure and confirmed leak events; and
- separate model calibration from final temporal/site validation.

### 6. Engineering cleanup

- package the research modules cleanly;
- address legacy Ruff issues;
- keep large generated feature tables outside ordinary Git history or use an artifact/data-versioning approach; and
- commit compact summaries, policies, documentation, and reproducible runners.

## Key commands

```powershell
# Canonical linear benchmark
python scripts/run_canonical_benchmark.py

# Nonlinear refinement
python scripts/run_nonlinear_refinement_benchmark.py

# Expanded count/reranking benchmark
python scripts/run_stacked_reranker_benchmark.py

# Adaptive development and frozen holdout
python scripts/run_adaptive_shortlist_benchmark.py
python scripts/run_adaptive_shortlist_holdout.py

# Graph-aware inspection zones
python scripts/run_graph_aware_zone_evaluation.py

# Linearisation and robustness limits
python scripts/run_linear_limitations_benchmark.py
```

## Major repository milestones

| Date | Commit or milestone | Meaning |
|---|---|---|
| 2026-03-23 | `05fd12b` | Initial network problem |
| 2026-03-26 to 2026-04-19 | early network/solver commits | Synthetic data, basic/refined forward model, network generation, initial inverse model |
| 2026-04-22 | `5eed796` | Forward/inverse pipeline alignment and batch evaluation |
| 2026-04-30 | `f5b5a59` | Complete system documentation |
| 2026-05-06 to 2026-05-27 | controlled inverse and refinement work | Sweeps, visualisation, real-life-like scenarios, cleanup, candidate refinement |
| 2026-06-06 | `cc5695a` | Map-backed Titahi Bay workflow |
| 2026-06-09 | `8e9cb7b` | Public-source research updates |
| 2026-06-11 | `dddebde` | Leak-localisation research pipeline |
| 2026-06-14 | `a506f57` | Consolidated research analysis suite |
| 2026-06-16 | `8123859` | Within-cluster search and maintenance outputs |
| 2026-07-08 | `c990343` | Reproducible statistical/nonlinear benchmarks |
| 2026-07-10 | `bcc0ca1` on `main` | Integrated inverse diagnostics, sensor-density, robustness, constrained-solver, and regional-refinement lineage |
| 2026-07-11 | `1975b05` on `kevin-test` | Frozen grouped calibration/test evaluation protocol |
| 2026-07-12 | `bf4ea42` on `kevin-test` | External hydraulic/sensitivity validation and Phase 1 audit |
| 2026-07-13 | `4dcb9ac` and `c9320bd` on `kevin-test` | Numerical-stability and partial cross-seed validation |
| 2026-07-13 | `27ce09c` on `kevin-test` | Historical graph-structured Phase 4; later invalidated |
| 2026-07-18 | `7979b9f` | Adaptive staged ML pipeline v2 |
| 2026-07-18 | `4208fe6` to `9c5b1f3` on `kevin-test` | Corrected, frozen topology-prior replication and reporting; no defensible benefit |
| 2026-07-19 | `0cdc31a` | Graph-aware leak inspection zones |
| 2026-07-20 | `51911fe` on `kevin-test` | EPANET full-family algebraic closure and fixed-noise fragility audit |
| 2026-07-20 | `ca21d24` on `Cleaned` | Ignore policy for regenerable research artifacts; no scientific result |

## Related documentation

- `README.md` - primary usage overview.
- `docs/COMPLETE_DOCUMENTATION.md` - architecture and API reference.
- `docs/CURRENT_STATUS.md` - compact current-state summary.
- `docs/research_pipeline.md` - current research runner documentation.
- `docs/ML_PIPELINE_RESEARCH_PLAN.md` - ML literature review and protocol.
- `docs/GRAPH_AWARE_ZONE_RESULTS.md` - zone method and metrics.
- `docs/TITAHI_BAY_PUBLIC_SOURCE_REVIEW.md` - map/source scope and caveats.
- `docs/water-leak-localization-research.md` and `docs/deep-research-report.md` - research background.
- `kevin-test:docs/RESEARCH_LOG.md` - authoritative chronology for the separate validation lineage.
- `kevin-test:docs/VALIDATION_CONTRACTS.md` - Phase 0-4 and corrected-replication evidence rules.
- `kevin-test:results/workstreams/numerically_verified_topology_prior_replication_v1/completion_supplement_v3/FINAL_WORKSTREAM_REPORT.md` - final corrected graph-prior decision.
- `kevin-test:results/workstreams/epanet_large_network_closure_v2/` - full-family EPANET matrix and noise-stress evidence.

## Running-log rule from this point forward

Do not let this file become a one-off retrospective again. Add a dated section after each substantial task, even when the result is negative. A concise future entry template is:

```markdown
## YYYY-MM-DD - Short experiment or change name

**Status:** exploratory / development / held-out / invalidated

**Question:**

**Changes:**

**Data and seeds:**

**Results:**

**Failures and caveats:**

**Decision:**

**Files/commit:**
```
