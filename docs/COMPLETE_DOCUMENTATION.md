# P4P Water Leak Localisation: Complete Documentation

> **Current scope and freshness (audited 2026-07-22):** This is the
> intentionally comprehensive repository reference. The audit covered the
> tracked project source, tests, configuration, canonical documentation, data
> layout, result layout, frozen validation packages, and closed research
> workstreams on the `kevin-test` branch. It deliberately excludes
> `mid-year-report/`, `mid-year-report-revised/`, and every file below those
> directories, as requested. Nothing in those report trees is described or
> treated as an implementation or evidence authority here.
>
> The **Current research update** and **Current repository implementation
> reference** below describe the active tree. The numbered Sections 1-14 later
> in this file preserve the April 2026 implementation narrative and are
> explicitly historical; they must not override the current reference. For a
> concise orientation start with `PROJECT_GUIDE.md`; for executable commands
> use `REPRODUCTION.md`; for dated decisions and failed approaches use
> `RESEARCH_LOG.md`; and for frozen gates use `VALIDATION_CONTRACTS.md`. The
> July 2 branch snapshot remains at `archive/COMPLETE_DOCUMENTATION.md`.

## Current-reference contents

1. Current research update and evidence summaries.
2. Current architecture and repository layout.
3. Forward, inverse, metrics, and shared research-module reference.
4. Maintained command and script inventory.
5. Data formats, provenance, active datasets, and evidence packages.
6. Automated tests, environments, CI, and documentation preservation.
7. Current limitations and non-claims.
8. Repository migration record and historical April implementation appendix.

The numbered Table of Contents later in the file applies only to the historical
appendix.

## Current research update

Since the implementation snapshot below, the repository has added a grouped
calibration/test protocol, independent EPANET equation and sensitivity checks,
a controlled hydraulic numerical-stability study, cross-seed generalisation,
and a preregistered Graph Positive Ridge comparison followed by a formal
numerical audit and frozen replication. It has also closed the matched-equation
EPANET large-network, datum-invariance, and numerical-fragility workstreams.
Phase 4's bounded-solver conclusions were numerically invalidated on
2026-07-18. The supported headline conclusion remains bounded:
regularisation, non-negativity, nonlinear refinement, and topology can improve
specific synthetic localisation tasks, but structural ambiguity, noise,
hydraulic convergence, seed transfer, and the absence of field data prevent an
operational exact-node claim.

Canonical evidence locations are:

- `results/next_phase/evaluation_protocol_20260711/`;
- `results/next_phase/external_hydraulic_validation_v1*/`;
- `results/next_phase/hydraulic_numerical_stability_v1/`;
- `results/next_phase/cross_seed_generalisation_v1/`;
- `results/next_phase/graph_structured_inverse_v1/`;
- `results/workstreams/numerically_verified_topology_prior_replication_v1/`;
- `results/workstreams/epanet_large_network_closure_v1/`;
- `results/workstreams/epanet_large_network_closure_v2/`;
- `results/workstreams/epanet_datum_and_fragility_validation_v1/`;
- `results/current/titahi_bay_gloaming_hill_n45_sensors12/` for the canonical
  nonlinear and ML benchmark track.

### Current Phase 0-4 evidence summary

**Grouped Phase 0 evaluation.** The 16-case linear grid used 13 calibration and
12 untouched test scenarios per dataset, with all views of one scenario kept in
the same group. Calibration graph-primary selection did not consistently beat
residual-minimum selection on test: 30 comparisons improved, 34 tied, and 32
worsened. Scenario-noisy candidate rules often lost their calibration coverage
on test and feasible groups commonly required roughly 58-64 inspected
candidates. The independent CPython 3.12 audit passed 144 tests but changed 179
of 864 selected-parameter rows relative to the Python 3.11 authority. The
original and audit packages are both retained with distinct environment labels.

**Phase 1 external hydraulic validation.** Under matched demand-driven,
zero-elevation, source-referenced Hazen-Williams assumptions, the micro-network
and canonical n45 network agreed closely with EPANET 2.2 through WNTR 1.5.0.
Canonical transformed-head normalised MAE was 0.146%, flow normalised L1 error
was 0.0045%, and all 61 active pipe directions agreed. Fresh 12-by-44 local and
EPANET sensitivity matrices differed by 0.201% in relative Frobenius norm and
had minimum column cosine similarity 0.999999998. The historical cache missed
the strict `1e-8` reproduction threshold by `1.36e-7`; it was preserved and a
separate versioned current-solver matrix was used. With EPANET-generated
noiseless single-leak observations, all-node NNLS Top-1 was 43.2% using the
local matrix and 68.2% using the EPANET matrix. External physics reduced
model-form error but did not remove structural ambiguity.

**Phase 2 hydraulic numerical stability.** The frozen family contained 77
retry-disabled cases across seven sizes. Zero-start convergence was complete
through n75, first degraded at n90, and fell to 1/11 at n150. All 18 failures
were finite optimizer stagnations on connected, balanced, source-reachable
graphs; EPANET converged on all 77. Flow-derived initial heads recovered all 18
failures without losing a previous success. Explicit MINPACK scaling recovered
four failures but lost eight successes, while zero-start trust-region least
squares recovered none and took about 865 seconds. Flow-derived initialisation
remains a labelled intervention pending independent-family transfer and a
cyclic-tree head-propagation audit.

**Phase 3 cross-seed generalisation.** Five independent seeds and 25 planned
networks were frozen before execution. Only 12 networks and 40 of 80 sensor
configurations completed; every n100 and n150 sensitivity generation failed,
triggering the preregistered full-family no-go. On the successful n45-n75 scope,
the pooled residual-minimum minus graph-primary mean-distance contrast was
`-0.047` hops with seed-clustered 95% interval `[-0.241, 0.167]`. The
deployable test-to-oracle gap was positive in every seed. A failed candidate
test attempt with inconsistent paths was retained. Claims are restricted to
successful generated n45-n75 families and may not be extrapolated to the failed
large networks.

**Phase 4 graph-structured inverse method and numerical invalidation.** Phase 4
reported conditional derived one-leak improvements from a preregistered Graph
Positive Ridge comparison. A later audit showed that its bounded TRF solver
could report success while returning materially inaccurate solutions. In the
formal replay, all 23,040 selected solves reported backend success but 15,081
failed the frozen numerical contract; 19,248 coefficient vectors and 13,312
Top-1 rankings materially changed. The Phase 4 figures and closeout remain
historical provenance and are not current scientific evidence.

**Numerically verified topology-prior replication.** Dedicated NNLS,
independent common-scaled BVLS, and common-scaled QR/SVD unrestricted Ridge were
validated on 79,450 pre-test cases. Both calibration views passed with zero
invalid solves and froze 640 selections before test. Two primary noisy all-node
baseline test solves later failed the frozen KKT criterion and were retained
without retuning or rerun; the derived test was fully valid. Against matched
Positive Ridge, Graph Positive Ridge was worse in both clean spaces and noisy
all-node inversion. Noisy candidate-space matched distance improved only 0.203
hops, below the frozen 0.25 threshold and in three of five seeds. Gate 2 passed,
Gate 3 failed, and the authoritative outcome is **No Defensible Graph-Prior
Benefit**. A separate finite-difference robustness study also found four
hydraulic generation failures, up to 29.9% local-linearity mismatch, and
size/step/operating-condition effect reversals. The authoritative versioned
completion supplement adds the required 25-section final report, completion
audit, all five complete main figures, and the five missing supplementary
families using only frozen outputs; the separate sensitivity study supplies the
sixth supplementary family. It explicitly records that neither corrected test
nor any experiment output was rerun.

**EPANET full-family closure and datum/fragility validation.** The v1 pilot is
closed as selected-network infrastructure evidence. Its separately frozen v2
successor completed all 25 Phase 3 networks and all 2,125 declared
perturbation columns under the matched steady-state, demand-driven,
zero-elevation Hazen-Williams contract. All 2,150 original states carried
EPANET warning code 6; deterministic positive source-head shifts cleared the
warning without material flow or selected sensitivity change, establishing a
reference-datum result rather than calibrated pressure realism. Exact-matrix
clean localisation is an identifiability ceiling: the numerical-observation
perturbation stress materially degraded Top-1 from `1e-8 m` in every network
size. These workstreams close the matched-equation algebraic and numerical
sensitivity questions only; they do not revise frozen Phase 3, provide
independent nonlinear truth, or support operational claims.

### Current nonlinear and ML evidence summary

The historical same-model nonlinear benchmark improved exact support from
39.7% for Ridge to 66.1% after nonlinear hydraulic refinement. A hardened
150-case benchmark added independent demand/roughness mismatch, an absolute
sensor-noise floor, common pressure drift, runtime accounting, and
seed-clustered uncertainty. It found a small inconclusive exact-support change
but about a 0.21-hop spatial-error improvement at roughly 4.5 times the runtime.
Unknown-count tuning reached 35.0% exact support and 65.0% count accuracy on 60
held-out cases with a graph-error trade-off. A preliminary 30-case stacked
reranker improved exact support from 30.0% to 50.0% but continued to
under-detect second leaks. These remain synthetic case studies, separate from
the frozen Phase 0-4 linear track, and do not override the failed-large-family
or no-field-data boundaries.

## Current repository implementation reference (audited 2026-07-22)

This section is the current long-form implementation authority for the
in-scope repository. It supersedes any
conflicting path, API, test, packaging, or maturity statement in the historical
April snapshot later in this document. Frozen protocols and generated evidence
remain authoritative for their own exact hashes, thresholds, denominators, and
results.

### Current system boundary and data flow

The maintained system is a CPython 3.12 research prototype with three related
execution tracks:

1. A reusable local forward/inverse modelling stack for controlled synthetic
   networks and map-backed Titahi Bay / Gloaming Hill datasets.
2. Frozen Phase 0-4 and numerically verified topology-prior workflows, where
   preregistered order, hashes, failures, and evidence roles are part of the
   contract.
3. Matched-equation EPANET workstreams used to validate hydraulic equations,
   close a large-network matrix-generation gap, and characterize numerical
   fragility without making field or operational claims.

```text
public-GIS or synthetic network generation
-> network.json plus demand/sensor/candidate metadata
-> WaterNetwork validation and Hazen-Williams hydraulic solve
-> finite-difference all-node or sensor-row sensitivity matrix A
-> generated leak vectors or retained scenario CSVs
-> clean, noisy, drifted, or nonlinear hydraulic observations
-> linear solver, constrained solver, regional method, or nonlinear reranker
-> localisation, support, burden, fit, stability, and uncertainty metrics
-> versioned tables, figures, manifests, reports, and frozen decisions
```

The core linear relation remains `y = A @ x + noise`, with row-batch code often
written as `y = x @ A.T + noise`. Candidate node `0` is normally excluded from
new leak and sensor designs because it is the source/reference node. Historical
diagnostics that intentionally include it remain labelled evidence rather than
a new default.

### Current repository layout

| Path | Current responsibility |
| --- | --- |
| `.github/workflows/ci.yml` | CPython 3.12 CI: full pytest, source compilation, and the focused clean Ruff/Pyright regression surface |
| `forward-model-refined/` | Local network, Hazen-Williams, hydraulic-solver, sensitivity, measurement, loading, and plotting implementation |
| `inverse-model/` | Linear/constrained inverse solvers, metrics, analysis helpers, full-experiment engine, and exploratory notebooks |
| `scripts/` | Maintained generation, benchmark, diagnostic, validation, audit, synthesis, and report entry points plus shared research modules |
| `tests/` | Pytest regression and scientific-contract suite |
| `data/current/` | Active fixed networks and the 16-configuration sensor-density grid |
| `results/current/` | Active benchmark, diagnostic, robustness, refinement, placement, and visual-summary outputs |
| `results/next_phase/` | Frozen Phase 0-4 evidence and publication figures; the name is historical |
| `results/workstreams/` | Versioned verified-topology and EPANET workstreams with result indexes |
| `docs/` | Canonical guides, validation map, maintenance rules, closeout report, and tracked archives |
| `data/previous_generated/`, `results/previous_generated/` | Retained earlier generated material used only for comparison/provenance |
| `data/archive/`, `results/archive/` | Obsolete or historical evidence that must not drive new claims |

The root contains no Python source. `AGENTS.md` is a discovery shim for
`docs/REPOSITORY_MAINTENANCE.md`; `pyproject.toml` is the build and tool
configuration; the five requirements files retain distinct environment and
historical roles; and `.gitattributes` assigns high-volume verified-topology
evidence to Git LFS while keeping hash-addressed workstream bytes stable.

### Forward-model implementation

#### `forward-model-refined/core/hydraulics.py`

`HeadLossModel` implements signed Hazen-Williams resistance, head loss, and a
near-zero-clamped derivative. `ContinuityConstraint` and
`HydraulicEquations` expose continuity and vectorized hydraulic residual
helpers. The current constants are implementation details and must be read from
this module or a frozen protocol when exact reproduction matters.

#### `forward-model-refined/core/network.py`

`WaterNetwork(nodes, edges, demands, params)` stores node IDs, edge endpoints,
nodal demands, pipe `roughness`, `diameter`, and `length`, and a sparse
node-edge incidence matrix. Current public behaviour includes:

- `validate(source_node=0, require_connected=True)`, which checks non-empty and
  finite arrays, unique IDs, edge endpoints, positive pipe attributes, source
  presence, and undirected connectivity;
- `set_leak_vector()` and `get_total_demands()`;
- incidence and size accessors; and
- `from_json()`, a compatibility wrapper around the maintained loader.

The incidence convention is `+1` at an edge source and `-1` at its target.

#### `forward-model-refined/core/solver.py`

`HydraulicSolver(network, max_iterations=200, tolerance=1e-3, relax=0.4,
root_tolerance=1e-9, source_index=0)` performs a head-based nonlinear solve.
Unlike the earliest implementation, the fixed source index is configurable and
`solve()` accepts optional full-vector `initial_heads`. The active steps are:

1. validate demand, leak, source-index, and initial-head shapes;
2. balance total withdrawal at `source_index`;
3. fix that source head to zero and solve normalized non-source continuity with
   SciPy's hybrid root method;
4. recover pipe flows by inverse Hazen-Williams; and
5. return heads, flows, convergence, function evaluations, combined residual,
   balanced demands, and the backend message.

Convergence requires both backend success and the configured combined
continuity/energy residual threshold. `_init_flows`, `_project_continuity`, and
`_heads_from_flows` remain compatibility helpers; flow-derived heads are an
explicit experimental intervention, not an implicit replacement for frozen
zero-start evidence.

#### `forward-model-refined/core/sensitivity.py`

The module provides `hash_array()`, `hash_file()`,
`build_sensitivity_cache_metadata()`, and
`validate_sensitivity_cache_metadata()` so a stored matrix can be checked
against its network hash, ordered sensors, epsilon, demand hash, source,
dimensions, timestamp, and code version.

`SensitivityAnalyzer(solver, epsilon=1e-5, method="forward",
one_sided_if_negative=True)` supports forward and central finite differences.
Central differences fall back to a forward step when the negative perturbation
would create an inadmissible negative baseline leak and the one-sided option is
enabled. `compute_A()` rejects a failed baseline or perturbation solve and
returns the matrix, sensors, baseline solution, epsilon, per-column method,
residual/iteration diagnostics, and failed-column ledger. The method named
`compute_A_cached()` still recomputes; actual persistent caching and metadata
validation live in higher-level data/research helpers.

#### Simulation, loading, and plotting

| Module | Current interface and role |
| --- | --- |
| `simulation/measurement.py` | `MeasurementModel` selects sensor heads and applies absolute plus relative heteroscedastic Gaussian noise, with optional per-sensor scale variability and deterministic seeds. |
| `utils/loaders.py` | `load_network_from_json()` accepts current generated JSON and older edge-list variants; `load_network_simple()` creates small ring fixtures. |
| `utils/plotting.py` | Headless topology, head-comparison, leak-heatmap, convergence, and console-summary plots, plus compatibility aliases. |
| `utils/plotting_research.py` | Paper-oriented L-curve, lambda, model-comparison, reconstruction, and topology-diagnostic figures. |

There is no current `forward-model-refined/generate_scenarios.py`,
`forward-model-refined/simulation/scenarios.py`, or active forward-model test
directory. References to those paths later in this document belong only to the
historical April snapshot. Scenario generation is maintained at
`data/real_life_like/generate_scenario_from_real.py`, and automated tests live
under root `tests/`.

The same historical-only rule applies to
`forward-model-refined/utils/metrics.py`, `inverse-model/data_loaders/`,
`inverse-model/experiments/exp_baseline_comparison.py`,
`inverse-model/tests/`, root `run_forward_model.py`, and the formerly local-only
root/misc archive commands described in the April narrative. They are not part
of the tracked active tree in this audit. Their retained descriptions explain
the earlier design; current replacements are catalogued below.

### Inverse-model implementation

#### Solver layer

All maintained solver classes implement the `InverseSolver` contract:
`fit(A, y_train, val_data=None)`, `solve(A, y)`, `get_info()`, input
validation, and standardized solution diagnostics.

| Module / class | Current numerical role |
| --- | --- |
| `solvers/base.py` / `InverseSolver` | Abstract fit/solve/info contract, shared input validation, single-versus-batch handling, and residual/rank/conditioning diagnostics. |
| `solvers/ols.py` / `OlsSolver` | `lstsq` or Moore-Penrose pseudoinverse diagnostic baseline for underdetermined systems; optionally clips after solving. |
| `solvers/ridge.py` / `RidgeSolver` | L2-regularized estimator with scenario-level validation support, scikit-learn or closed-form/pseudoinverse paths, caller-specified lambda, and diagnostics. |
| `solvers/lasso.py` / `LassoSolver` | Column-scaled sparse L1 estimator with scenario-level validation, explicit-lambda solves, diagnostics, and L-curve support. |
| `solvers/nnls.py` / `NNLSSolver` | True non-negative least squares using SciPy NNLS with bounded least-squares fallback and backend diagnostics. |
| `solvers/positive_ridge.py` / `PositiveRidgeSolver` | True non-negative Ridge through an augmented bounded least-squares system. |
| `solvers/elastic_net.py` / `PositiveElasticNetSolver` | Positive Elastic Net using scikit-learn's native coefficient constraint. |

Clipping an unrestricted OLS, Ridge, or LASSO vector is not equivalent to a
true constrained solve. Scientific comparisons must preserve that distinction.
The separately validated topology-prior implementation is not one of these
generic classes; it lives under `scripts/research_pipeline/` because its
objective, KKT checks, independent references, and gates are workstream
specific.

#### Analysis and experiment layer

| Module | Current public role |
| --- | --- |
| `analysis/measurements.py` | Builds clean linear observations and absolute/relative/per-sensor noise. |
| `analysis/scenario_generation.py` | Generates controlled random or graph-clustered multi-leak matrices. |
| `analysis/sensor_selection.py` | Builds a NetworkX view and selects random, high-degree, centrality, or clustered sensors. |
| `analysis/model_evaluator.py` | Uses `ModelSpec` and `ModelEvaluator` for shared validation selection and fair held-out comparison of OLS, Ridge, and LASSO. |
| `analysis/lambda_sweep.py` | Runs lambda sweeps, selects an L-curve corner, and writes plots/animations. |
| `analysis/topology_diagnostics.py` | Computes rank, condition, singular, column-correlation, indistinguishable-pair, and rank-versus-sensor diagnostics. |
| `experiments/full_experiment.py` | `ExperimentConfig` and `run_full_experiment()` implement the standardized end-to-end synthetic experiment and artifact schema. |
| `experiments/exp_accuracy_sweep.py` | Decision-aware sensor/noise/leak sweep retained as a direct experiment entry point. |
| `refinement.py` | Sensor-space demeaning and linear candidate-set NNLS refinement, with `CandidateTrial` records and CSV conversion. |

`ExperimentConfig` currently controls the network/output paths, sensor count and
strategy, split sizes, absolute/relative/sensor noise, leak sampling and range,
model list, lambda grid, seed, post-solve non-negativity settings, and OLS
method. The default model set is LASSO, Ridge, and OLS. The full experiment
writes configuration, per-model metrics and validation scores, prediction and
topology plots, lambda sweeps, and breakdowns by leak count and sparsity.

#### Metrics layer

`LeakLocalizationMetrics` provides stable ranking, Top-k all-leak success,
recall/precision/F1/Jaccard at k, exact-set recovery, symmetric support error,
leak-rate error, NRMSE, sparsity, and an engineering metric bundle. The
engineering bundle supports graph distance, matched multi-leak distance,
geographic/haversine error, within-hop rates, support/count correctness, and
related summaries.

`LeakClassificationMetrics` supplies thresholded confusion counts, derived
classification metrics, threshold grids, and validation-based threshold
selection. Module-level helpers build threshold, ROC, precision-recall, and
risk curves.

`metrics/ambiguity.py` computes sensitivity-column correlations, ambiguity
families, family membership and hits, candidate-family coverage, and
sample/batch ambiguity-aware metrics. Ambiguity coverage supplements rather
than replaces direct localisation and burden reporting.

### Shared research-pipeline modules

The `scripts/research_pipeline/` package is the reusable implementation behind
many top-level runners:

| Module | Responsibility |
| --- | --- |
| `common.py` | `NetworkData`, network/coordinate loading, deterministic sensors and IDs, hash-aware all-node sensitivity caching, leak simulation/candidates/ranges, and graph/geographic distances. |
| `benchmark.py` | Deterministic ordinary or seed-clustered bootstrap intervals and multi-leak localisation evaluation. |
| `benchmark_realism.py` | Positive demand/pipe-parameter perturbations and sensor observations with absolute noise, relative noise, and common bias without oracle weights. |
| `inverse_solvers.py` | Lightweight OLS, Ridge, LASSO, and Elastic Net helpers used by the research analysis scripts. |
| `diagnostics.py` | Rank, conditioning, singular spectrum, and sensitivity-correlation diagnostics. |
| `effective_network.py` | Graph clustering and reduced effective-network inverse solves. |
| `effective_network_deep_analysis.py` | Detailed regional/effective-network study and artifacts. |
| `regional_search.py` | Within-cluster and hierarchical regional candidate searches. |
| `sensor_placement.py` | Deployable and diagnostic placement policies, source exclusion, ambiguity targeting, matrix/localisation metrics, and sweep reports. |
| `fair_sensor_placement.py` | Normalizes legacy placement schemas and ranks comparable deployable rows. |
| `node_importance.py` | Graph importance and sensitivity redundancy analysis. |
| `ols_instability_analysis.py` | Matrix, prediction, failure-case, and plot analysis for OLS instability. |
| `topology_localisation_analysis.py` | Joins observability/topology features to node-level localisation failures. |
| `pca_signature_analysis.py` | PCA projections and full-space configuration ambiguity diagnostics. |
| `research_analysis.py` | Shared loading, solver, metric, parsing, graph, and plotting helpers for dissertation-oriented analyses. |
| `nonlinear_refinement.py` | `NonlinearHydraulicRefiner` and candidate-fit records for direct hydraulic reranking of a linear shortlist. |
| `stacked_reranker.py` | Candidate/count feature construction, logistic pipelines, learned ranking, and count-threshold calibration. |
| `graph_structured_inverse.py` | Historical Graph Positive Ridge implementation used by Phase 4 reconstruction; its old bounded evidence is invalidated. |
| `verified_topology_prior.py` | Scaled augmented systems, independent bounded/unrestricted solvers, objective/KKT/stationarity diagnostics, solution comparisons, and hard validity decisions. |
| `verified_topology_metrics.py` | Stable per-case and aggregate metrics for the corrected topology-prior replication. |
| `maintenance_strategy.py` | Prototype maintenance recommendations derived from leak-model outputs; not an operational work-order system. |
| `visualisation.py` | Topology/map overlays, comparisons, distributions, success curves, error maps, and optional HTML outputs. |
| `legacy_scenario_evaluator.py` | Maintained compatibility implementation for older scenario-file evaluation; not the preferred new benchmark architecture. |

The five tracked notebooks under `inverse-model/notebooks/` cover OLS
identifiability, topology versus failure, effective-network refinement, deeper
result investigation, and the original Phase 2 exploration. They are
exploratory records, not automated validation or current numerical authorities.

### Maintained command and script inventory

`docs/REPRODUCTION.md` is the authority for safe command order and exact
examples. The catalog below records the purpose and status of every current
script family outside the excluded report directories. Any command that writes
research outputs must target a fresh named directory unless its documented
post-processing mode explicitly validates or refreshes derived exports.

#### Path support, generation, and scenario construction

| Script | Role and status |
| --- | --- |
| `scripts/project_paths.py` | Import/path support module used by maintained scripts; not a research experiment. |
| `scripts/network_generator.py` | Reusable synthetic random/scale-free topology and demand generator with an optional CLI. |
| `scripts/generate_realistic_map_network.py` | Preferred public-GIS/map-backed generator with explicit OSM/offline fallback policy, hydraulic validation, optional HTML, candidates, events, and metadata. |
| `scripts/generate_real_life_like_network.py` | Fully synthetic Titahi Bay / Porirua-style spatial asset and demand generator retained for controlled non-GIS studies. |
| `scripts/generate_core_dataset.py` | Controlled direct-nodal regression-data generator with random non-source sensors, sensitivity validation, deterministic zero-noise handling, and fresh output roots. |
| `data/real_life_like/generate_scenario_from_real.py` | Maintained scenario generator. It resolves a network run, converts demand/event L/s values to m3/s, chooses network/random/even sensors, writes residual or legacy absolute measurements, and persists `A`, baseline heads, sensors, and metadata. |
| `scripts/reproduce_current_baseline.py` | Dry-run dependency-ordered command map. Execution and overwrite options are deliberately guarded. |
| `scripts/evaluate_generated_scenarios.py` | Compatibility entry point for older generated scenario CSV evaluation; use the canonical or research-suite runners for new headline work. |
| `scripts/archive/visualize_single_leak_results.py` | Tracked historical visualization runner retained under `scripts/archive/`; it is not the preferred new workflow. |

The map-backed generator writes `network.json`, `nodes.csv`, `pipes.csv`,
`sensor_nodes.csv`, `demand_timeseries.csv`, `leak_candidates.csv`,
`leak_events.csv`, `asset_markers.csv`, `valves_hydrants.csv`, `metadata.json`,
`validation_summary.json`, a static topology image, and optional Folium HTML.
Its public-GIS geometry and generated hydraulic attributes remain contextual,
not a calibrated operational network.

#### Current benchmark and analysis entry points

| Script | Role |
| --- | --- |
| `scripts/run_canonical_benchmark.py` | Multi-seed canonical linear benchmark with bootstrap summaries and provenance, without per-case plotting overhead. |
| `scripts/run_defensible_inverse_workflow.py` | One-command controlled regression surface: scenario-level validation, OLS/LASSO/Ridge, support refinement, L-curves, and sensitivity diagnostics. |
| `scripts/compare_lasso_ridge_classification.py` | Scenario-level validation and held-out comparison of unconstrained OLS, LASSO, Ridge, and optional Elastic Net, including candidate-support refinement. |
| `scripts/run_full_experiment.py` | CLI wrapper around `ExperimentConfig` and `run_full_experiment()`. |
| `scripts/run_inverse_diagnostics.py` | Runs selected OLS, topology, and effective-network diagnostic stages across current datasets. |
| `scripts/run_research_analysis_suite.py` | Single maintained entry point for scenario-file identifiability, regularisation, topology, regional, iterative, and placement analyses. |
| `scripts/run_nonlinear_refinement_benchmark.py` | Generates nonlinear hydraulic observations and compares Ridge, linear candidate refinement, and direct nonlinear reranking. |
| `scripts/run_optuna_tuning.py` | Tunes the mismatched-hydraulic nonlinear pipeline and evaluates leak-count behaviour on held-out data. |
| `scripts/run_stacked_reranker_benchmark.py` | Fits and evaluates the learned leak-count classifier and candidate-set reranker. |
| `scripts/run_pca_signature_analysis.py` | Visualizes sensitivity-signature ambiguity in PCA and checks the same configurations in full sensor space. |
| `scripts/run_robustness_experiment.py` | Studies localisation under measurement noise and demand perturbation. |
| `inverse-model/experiments/exp_accuracy_sweep.py` | Direct decision-aware sensor/noise/leak-count sweep with CSV and plot outputs. |

These general runners are distinct from the frozen Phase 0-4 evidence chain.
Their outputs are synthetic case studies unless a named protocol says
otherwise.

#### Benchmark orchestration under `scripts/benchmarks/`

| Script | Role |
| --- | --- |
| `run_fixed_network_sensor_sweep.py` | Compares placement policies on one fixed network/scenario. |
| `run_sensor_density_full_scenario_grid.py` | Generates and evaluates the current 16-case node/sensor-count grid. |
| `run_sensor_count_sweep.py` | Repeats the controlled nodal regression comparison across sensor counts without including source node 0 by default. |
| `run_rank_sweep_40node_networks.py` | Sweeps hard rank, effective-rank families, conditioning, nullity, and column correlation across generated networks and sensor counts. |
| `run_expanded_sensor_density_benchmark.py` | Versioned expanded network/sensor-density benchmark. |
| `create_fair_sensor_placement_benchmark.py` | Builds a deployable-only ranking after normalizing source schemas. |
| `create_sensor_density_full_scenario_grid_visuals.py` | Builds plots and scorecards from the full grid. |
| `create_expanded_sensor_density_visuals.py` | Builds expanded-grid scorecards, controls, heatmaps, and report. |
| `create_stabilized_sensor_placement_visuals.py` | Produces presentation-ready stabilized placement visuals. |

#### Focused diagnostics under `scripts/diagnostics/`

| Script | Role |
| --- | --- |
| `analyze_ambiguity_families.py` | Sensitivity-signature family membership and coverage. |
| `analyze_sensitivity_correlation.py` | Controlled sensitivity correlation, singular spectrum, hard rank, nullity, condition, and entropy effective-rank report. |
| `analyze_ridge_lasso_correlation_hypothesis.py` | Post-processes saved controlled predictions to test whether correlated signatures explain Ridge/LASSO ranking behaviour. |
| `analyze_sensitivity_epsilon_stability.py` | Finite-difference step-size stability and matrix comparison. |
| `analyze_ols_instability.py` | CLI for OLS rank/conditioning and localisation failure analysis. |
| `analyze_topology_vs_error.py` | CLI for node topology/observability versus localisation error. |
| `analyze_effective_network.py` | CLI for reduced regional/effective-network inversion. |
| `analyze_regional_refinement_v2.py` | Narrow controlled regional-refinement v2 comparison, kept separate from earlier diagnostics. |

#### Grouped evaluation and Phase 1 external validation

| Script | Role and contract status |
| --- | --- |
| `scripts/build_evaluation_protocol.py` | Builds a fresh grouped Phase 0 calibration/test package; never overwrite the frozen authority. |
| `scripts/audit_phase0_py312_reproduction.py` | Compares an independent CPython 3.12 package with the frozen Python 3.11 Phase 0 authority. |
| `scripts/validate_external_hydraulics.py` | Phase 1 micro and canonical EPANET equation/head/flow gates. |
| `scripts/validate_external_leak_sensitivity.py` | Phase 1 representative and full leak-response/sensitivity gates; the full legacy-cache mismatch is an expected retained nonzero boundary. |
| `scripts/validate_external_inverse_localisation.py` | Phase 1 EPANET-generated truth comparison using local versus external matrices. |
| `scripts/build_phase1_ambiguity_supplement.py` | Post-hoc pairwise ambiguity geometry supplement; it does not alter frozen gates. |
| `scripts/build_phase1_publication_figures.py` | Derives Phase 1 figures from retained evidence. |

#### Phase 2-4 runners, audits, and synthesis

| Script | Role and status |
| --- | --- |
| `scripts/run_phase2_numerical_stability.py` | Frozen `generate`, `baseline`, `interventions`, `epanet`, `epanet-full`, `finalize`, and guarded `all` stages. |
| `scripts/audit_phase2_reproduction.py` | Scientific-field comparison of a fresh Phase 2 reproduction with retained authority. |
| `scripts/build_phase2_publication_figures.py` | Derives Phase 2 stability/intervention figures. |
| `scripts/run_phase3_cross_seed_validation.py` | Frozen generation, failure audit, calibration, untouched test, candidate calibration/test, ambiguity, and synthesis stages. |
| `scripts/audit_phase3_reproduction.py` | Compares Phase 3 CSV/array outputs with frozen evidence. |
| `scripts/build_phase3_publication_figures.py` | Derives Phase 3 generalisation figures. |
| `scripts/run_phase4_graph_structured_inverse.py` | Historical prepare/calibrate/test and derived-one-leak runner. Use only for reconstruction/audit because the bounded evidence is invalidated. |
| `scripts/audit_phase4_reproduction.py` | Compares deterministic historical Phase 4 science fields. |
| `scripts/build_phase4_evidence.py` | Reconstructs/synthesizes the historical Phase 4 package and figures for provenance. |
| `scripts/build_next_phase_research_outputs.py` | Consolidates retained current-baseline artifacts into scorecards and research-roadmap outputs. |
| `scripts/build_methodology_deep_dive.py` | Builds the cross-grid regularisation, robustness, uncertainty, linearity, identifiability, regional, and budget study. |
| `scripts/build_validation_improvements.py` | Builds additional uncertainty and validation summaries from existing evidence. |
| `scripts/validate_regional_refinement.py` | Controlled comparison harness for direct versus regional/effective-network refinement. |

Exact Phase 0-4 stage order and output contracts are in
`docs/REPRODUCTION.md`; exact frozen rules are under
`docs/archive/frozen_validation/` and mapped by
`docs/VALIDATION_CONTRACTS.md`.

#### Numerically verified topology-prior workstream

| Script | Role |
| --- | --- |
| `scripts/audit_topology_prior_freeze.py` | Hashes and classifies frozen inputs without opening corrected test outputs. |
| `scripts/run_topology_prior_solver_validation.py` | Runs the pre-test Gate 1 bounded/unrestricted/exact-fit/adversarial validation surface. |
| `scripts/run_verified_topology_prior_replication.py` | Runs frozen prepare, two-/one-leak calibration, and two-/one-leak test stages with hard validity guards. |
| `scripts/analyse_verified_topology_prior_replication.py` | Produces aggregate effects, mechanism, selection-transfer, and figures from the completed replication. |
| `scripts/audit_invalidated_vs_corrected_topology_prior.py` | Reconstructs the invalidated solver outputs and compares vectors, rankings, selections, and claim directions. |
| `scripts/run_topology_prior_sensitivity_robustness.py` | Separate finite-difference step and operating-condition robustness study; it never replaces the primary matrices. |
| `scripts/build_topology_prior_replication_reports.py` | Builds gate decisions, scientific reports, and the authoritative result index. |
| `scripts/build_topology_prior_completion_supplement.py` | Builds a new non-overwriting completion supplement from frozen outputs only. |

`scripts/research_pipeline/verified_topology_prior.py` and
`verified_topology_metrics.py` are the numerical and metric libraries behind
these commands. The primary test's two KKT failures are part of the result and
must not be repaired through a test-informed rerun.

#### EPANET large-network closure and datum/fragility workstreams

| Script | Role and status |
| --- | --- |
| `scripts/epanet_large_network_closure.py` | Shared frozen-family inventory, matched EPANET/local hydraulic generation, matrices, identifiability, inverse, manifests, and atomic-write infrastructure for v1. |
| `scripts/run_epanet_large_network_closure.py` | Resumable v1 pilot stages: inventory, three hydraulic engines, comparison, identifiability, inverse, figures, tables, and synthesis. V1 is closed as pilot evidence. |
| `scripts/build_epanet_large_network_closure_figures.py` | Rebuilds v1 figures/tables from retained evidence only. |
| `scripts/epanet_large_network_closure_v2.py` | V2 alignment, reconstruction, negative controls, clean/noise inverse, summaries, and finalization helpers. |
| `scripts/run_epanet_large_network_closure_v2.py` | Resumable v2 initialize, inventory, v1 verification, EPANET, identifiability, audit, inverse, figures, tables, and finalization stages. V2 is closed as full-family matched-equation evidence. |
| `scripts/build_epanet_large_network_closure_v2_figures.py` | Rebuilds v2 figures/tables from retained machine-readable evidence. |
| `scripts/epanet_datum_and_fragility_validation.py` | Isolated source-datum invariance and numerical-observation perturbation study. `--postprocess` validates/refreshes retained derived exports without rerunning hydraulics. |

The v1/v2 execution runners remain versioned for reproducibility but are not
ordinary current-data refresh commands. Never rerun them into their closed
evidence roots.

#### Derived reports and visual summaries

| Script | Role |
| --- | --- |
| `scripts/create_inverse_diagnostics_presentation_plots.py` | Simplified annotated plots for the inverse-diagnostics summary. |
| `scripts/visual_reports/plot_lambda_sweep.py` | Builds localisation-vs-lambda, residual, support-size, and L-curve diagnostics from the controlled comparison ledger. |
| `scripts/visual_reports/plot_lasso_ridge_ls_reconstruction.py` | Builds separate LASSO, Ridge, and single-node least-squares reconstruction figures from a saved controlled run. |
| `scripts/visual_reports/create_engineering_metric_visual_summary.py` | Engineering-aware summaries from current fixed-network full-experiment outputs. |
| `scripts/visual_reports/create_sensor_density_engineering_metric_visuals.py` | Engineering-aware summaries across the sensor-density grid. |

All report/figure builders consume retained machine-readable data. A generated
figure or narrative is not a substitute for its source CSV/JSON/NPY/NPZ ledger,
protocol, or hash manifest.

### Current data formats and provenance contracts

#### Network package

The active map-backed dataset package contains:

- `network.json`: node records, pipe records, source/sensor metadata, balanced
  demands, and generator provenance;
- `nodes.csv` and `pipes.csv`: rich graph/asset tables;
- `sensor_nodes.csv`: ordered hypothetical pressure-sensor nodes;
- `demand_timeseries.csv`: generated nodal demand time series in L/s;
- `leak_candidates.csv` and `leak_events.csv`: candidate and marked-event
  tables with explicit rate fields;
- asset-marker and valve/hydrant tables;
- `metadata.json` and `validation_summary.json`; and
- static topology and optional interactive map outputs.

The loader converts the hydraulic fields expected by `WaterNetwork`; generation
metadata records the public-GIS/fallback path and synthetic assumptions.

#### Scenario package

The maintained scenario generator writes `train.csv`, `test.csv`,
`sensor_nodes.csv`, `baseline_heads.csv`, `sensitivity_A.npy`,
`sensitivity_A.csv`, and `metadata.json`. Scenario rows contain all `demand_i`
and `leak_i` columns and `head_i`/`head_noisy_i` columns only for the selected
sensors. Residual mode records approximately
`head_noisy = A @ leak + noise`; legacy absolute mode adds the baseline sensor
head. Metadata records measurement mode, node/sensor lists, source exclusion,
candidate origin, epsilon, units, split sizes, seed, and input paths.

#### Sensitivity cache

Current persistent caches should place a JSON provenance sidecar beside the
NumPy matrix and validate network/demand hashes, ordered sensor rows, epsilon,
source, node/sensor counts, matrix shape, timestamp, and code version before
reuse. A shape match alone is only a legacy compatibility path and is not
sufficient for new frozen evidence.

#### Result package

New result packages should retain input paths/hashes, environment, command,
seed, split/evidence roles, candidate policy, measurement mode, solver and
regularisation metadata, convergence/validity ledgers, row-level metrics,
aggregate summaries, and derivation manifests. Exact Phase 0-4 fields are in
`docs/archive/frozen_validation/RESULT_SCHEMAS.md`; workstream-specific indexes
and manifests extend that schema without rewriting the frozen document.

### Current data inventory

The three fixed active packages are:

| Dataset | Purpose |
| --- | --- |
| `data/current/titahi_bay_gloaming_hill_n45_sensors12/` | Canonical 45-node, 61-pipe, 12-sensor dataset and nonlinear/ML reference scenario. |
| `data/current/titahi_bay_gloaming_hill_n45_sensors8/` | Same 45-node topology with a conservative 8-sensor layout. |
| `data/current/titahi_bay_gloaming_hill_n60_sensors12/` | Higher-detail 60-node topology for transfer and sensitivity checks. |

`data/current/sensor_density_full_scenario_grid_v1/` contains 16 active
node/sensor configurations:

- n45 with 6, 8, 12, and 15 sensors;
- n60 with 8, 12, and 16 sensors;
- n75 with 10, 15, and 20 sensors;
- n100 with 12, 20, and 25 sensors; and
- n150 with 18, 30, and 36 sensors.

Each grid folder has a dataset card and metadata, and each scenario folder has
its own measurement/generation metadata. The active grid is a controlled
synthetic stress surface; its inclusion under `current` does not imply every
large-network local hydraulic path converged in later frozen phases.

Other tracked data have narrower roles:

| Path | Role |
| --- | --- |
| `data/core_nodal/` | Historical direct-nodal April dataset retained for provenance and compatibility. |
| `data/real_life_like/networks/` and `scenarios/` | Earlier real-life-like generated fixtures and scenario packages. |
| `data/previous_generated/` | Earlier map-backed, offline proxy, and synthetic Titahi-style runs. |
| `data/archive/obsolete_real_life_like_40node/` | Obsolete 40-node evidence; never substitute it for a current input. |

`data/README.md` is the concise data index. New generation must use a fresh
directory, preserve its card/metadata, and never silently replace a current or
frozen package.

### Current results and evidence inventory

#### `results/current/`

The current tree contains fixed-network result folders for n45/12, n45/8, and
n60/12 plus these cross-network or derived packages:

| Package | Contents |
| --- | --- |
| `sensor_density_full_scenario_grid_v1/` | Full grid scenario/placement outputs and manifests. |
| `methodology_deep_dive_20260710/` | Regularisation, robustness, candidate uncertainty, local linearity, identifiability, regional, and budget evidence. |
| `regional_refinement_validation/` | Controlled direct-versus-regional comparison. |
| `robustness/` | Measurement/demand robustness artifacts. |
| `sensitivity_epsilon_stability/` | Finite-difference epsilon diagnostics. |
| `fair_sensor_placement_benchmark/` | Deployable-only normalized sensor-placement scorecard. |
| `engineering_metric_visual_summary/` | Fixed-network engineering metric figures and summaries. |
| `sensor_density_full_scenario_grid_v1_visual_summary/` | Grid presentation figures. |
| `sensor_density_full_scenario_grid_v1_engineering_metric_visual_summary/` | Grid engineering metric figures. |
| `stabilized_sensor_placement_visual_summary/` | Stabilized placement presentation figures. |
| `inverse_diagnostics_presentation/` | Annotated inverse-diagnostics presentation plots. |

Top-level current CSV/JSON/Markdown artifacts include the baseline manifest and
evaluation contract, final benchmark scorecard, inverse-diagnostics summaries,
ambiguity threshold policy/sweep, regional-refinement comparison, sensor-
placement fairness audit, validation intervals, engineering stabilization note,
and next-phase research roadmap. These are derived indexes and readouts; source
experiment folders remain the evidence.

Within a fixed-network result folder, `model_run/` is historical scenario-backed
LASSO/Ridge output, `research_analysis/` is the scenario-file analysis suite,
`full_experiment/` is the standardized synthetic experiment, and the canonical
n45/12 folder additionally hosts the canonical benchmark, nonlinear refinement,
Optuna, and stacked-reranker evidence.

#### `results/next_phase/`

Despite its name, this directory is the frozen Phase 0-4 evidence surface:

- grouped Phase 0 authority and separate Python 3.12 audit;
- Phase 1 hydraulic, leak-sensitivity, inverse, ambiguity, and publication
  packages;
- Phase 2 numerical-stability evidence and figures;
- Phase 3 cross-seed generalisation evidence; and
- historical Phase 4 Graph Positive Ridge evidence, retained after numerical
  invalidation.

Failed or superseded attempts remain part of their phase provenance and must
not be removed from denominators or rewritten as successes.

#### `results/workstreams/`

| Workstream | Authoritative status and reading path |
| --- | --- |
| `numerically_verified_topology_prior_replication_v1/` | Scientific contract complete; **No Defensible Graph-Prior Benefit**. Read `RESULT_INDEX.md`, then `completion_supplement_v3/FINAL_WORKSTREAM_REPORT.md`. |
| `epanet_large_network_closure_v1/` | Closed pilot evidence for selected n45/n100/n150 engines. Read `RESULT_INDEX.md`; do not generalize pilot figures to the full family. |
| `epanet_large_network_closure_v2/` | Closed full-family matched-equation evidence: 25/25 networks and 2,125/2,125 columns. Read `RESULT_INDEX.md` and its warning audit. |
| `epanet_datum_and_fragility_validation_v1/` | Closed reference-invariance and numerical-fragility evidence. Read `RESULT_INDEX.md`. |

The combined EPANET narrative is
`docs/reports/EPANET_MATCHED_EQUATION_VALIDATION_REPORT.md`; its five report
figures are under `docs/reports/figures/epanet_matched_equation_validation/`.

`results/previous_generated/` holds earlier map-backed and pipeline-validation
outputs. `results/archive/obsolete_real_life_like_results/` is obsolete
evidence. Neither is a current claim source unless a historical comparison
names it explicitly.

### Automated test inventory

Pytest discovers the root `tests/` directory through `pyproject.toml`.
`tests/conftest.py` supplies shared import paths and headless cache setup; it is
not itself a test. The current regression surface contains these 46 test
modules:

**Forward model, inputs, measurement, and sensitivity**

- `test_hydraulics.py`
- `test_hydraulic_solver.py`
- `test_hydraulic_solver_inputs.py`
- `test_network_validation.py`
- `test_measurement_model.py`
- `test_scenario_demand_units.py`
- `test_sensitivity_cache_metadata.py`
- `test_sensitivity_stability.py`

**Inverse solvers, metrics, benchmarks, and research helpers**

- `test_ambiguity_metrics.py`
- `test_benchmark_metrics.py`
- `test_constrained_solvers.py`
- `test_decision_metrics.py`
- `test_engineering_localisation_metrics.py`
- `test_full_experiment_summary.py`
- `test_defensible_workflow_regressions.py`
- `test_inverse_diagnostics.py`
- `test_lasso_l_curve.py`
- `test_nonlinear_refinement.py`
- `test_ols_solver.py`
- `test_pca_signature_analysis.py`
- `test_regional_refinement_validation.py`
- `test_regularisation_metadata.py`
- `test_research_stabilization.py`
- `test_sensor_placement_fairness.py`
- `test_stacked_reranker.py`

**Frozen protocols, external validation, phases, and workstreams**

- `test_evaluation_protocol.py`
- `test_phase0_reproduction_audit.py`
- `test_external_hydraulic_validation.py`
- `test_external_leak_sensitivity_validation.py`
- `test_external_inverse_localisation.py`
- `test_phase1_ambiguity_supplement.py`
- `test_phase2_numerical_stability.py`
- `test_phase2_publication_figures.py`
- `test_phase2_reproduction_audit.py`
- `test_phase3_cross_seed_validation.py`
- `test_graph_structured_inverse.py`
- `test_methodology_deep_dive.py`
- `test_next_phase_research_outputs.py`
- `test_result_schemas.py`
- `test_topology_prior_analysis.py`
- `test_topology_prior_completion_contract.py`
- `test_verified_topology_metrics.py`
- `test_verified_topology_prior.py`
- `test_epanet_large_network_closure.py`
- `test_epanet_large_network_closure_v2.py`
- `test_epanet_datum_and_fragility_validation.py`

These files remain separate because they protect different equations, solver
contracts, split rules, schemas, failure boundaries, scientific claims, and
evidence packages. Reducing the file count would not be a valid cleanup goal.

### Environment, packaging, and continuous integration

`pyproject.toml` declares package metadata for
`p4p-water-leak-localisation==0.1.0`, requires CPython `>=3.12,<3.13`, and
exposes only `project_paths` and `network_generator` as setuptools modules from
the `scripts/` directory. The broader tree is still a source-layout research
repository rather than a conventional installable package; maintained scripts
use the shared path helper for the hyphenated implementation directories.

Runtime dependencies are NumPy, SciPy, NetworkX, scikit-learn, joblib, pandas,
Optuna, requests, Matplotlib, seaborn, Pillow, and Folium. Notebook/IPython are
also listed in `requirements.txt` and exposed as an optional dependency group
in `pyproject.toml`. Pytest, Pyright, and Ruff are development tools.

The root dependency contracts have distinct roles:

| File | Role |
| --- | --- |
| `requirements.txt` | Supported runtime minimums. |
| `requirements-dev.txt` | Runtime requirements plus pinned pytest/Pyright/Ruff development tools. |
| `requirements-lock.txt` | Isolated CPython 3.12 benchmark reproduction environment. |
| `requirements-external-validation.lock.txt` | WNTR/EPANET and numerical authority for full tests and external validation. |
| `requirements.lock.txt` | Historical broad environment snapshot cited by retained manifests; do not regenerate in place. |

Ruff targets Python 3.12, selects `E`, `F`, and `I`, uses a 140-character line
limit, and excludes data, results, and notebooks. Pyright includes scripts,
tests, inverse, and forward source; excludes data, results, and notebooks; and
uses the same three source roots as extra import paths.

CI installs the external-validation lock and development requirements, then
runs full pytest, compiles `scripts`, `inverse-model`, and
`forward-model-refined`, and checks a focused clean Ruff/Pyright surface around
the canonical/nonlinear benchmark. Repository maintenance additionally requires
the broader local commands:

```bash
python -m pytest
python -m ruff check .
git diff --check
```

The 2026-07-18 research log records 212 passing tests for the verified-topology
completion surface and separately records inherited repository-wide Ruff and
Pyright debt. That dated record is not a substitute for rerunning verification
after future changes.

### Documentation and preservation map

The active reading path is:

1. root `README.md` for orientation and primary commands;
2. `docs/PROJECT_GUIDE.md` for method, current conclusions, limitations, and
   next decisions;
3. `docs/REPRODUCTION.md` for environments, safe output rules, and exact
   commands;
4. `docs/RESEARCH_LOG.md` for chronology, failures, and decisions;
5. this comprehensive document; and
6. optional `docs/VALIDATION_CONTRACTS.md` when exact validation mapping is
   needed.

`docs/REPOSITORY_MAINTENANCE.md` is operational infrastructure loaded through
root `AGENTS.md`. `docs/reports/EPANET_MATCHED_EQUATION_VALIDATION_REPORT.md`
is the concise closed EPANET workstream report, not an additional general
guide.

The tracked `docs/archive/frozen_validation/` directory holds the Phase 0
evaluation protocol/freeze, Phase 1 external validation protocol, Phase 2
stability protocol, Phase 3 generalisation protocol, historical Phase 4 graph
protocol, corrected topology-prior protocol, Phase 1-4 closeouts, and exact
result schemas. Other tracked archive documents preserve the July 2 baseline,
long-form snapshot, research reports, audits, public-source review, solver and
sensor-placement reviews, and earlier research-pipeline narratives. Archived
bytes and historical result path strings are provenance and must not be
silently modernized.

The exact frozen filenames are `EVALUATION_PROTOCOL.md`,
`EVALUATION_BASELINE_FREEZE.md`,
`EXTERNAL_HYDRAULIC_VALIDATION_PROTOCOL.md`,
`HYDRAULIC_NUMERICAL_STABILITY_PROTOCOL.md`,
`CROSS_SEED_GENERALISATION_PROTOCOL.md`,
`GRAPH_STRUCTURED_INVERSE_PROTOCOL.md`,
`NUMERICALLY_VERIFIED_TOPOLOGY_PRIOR_REPLICATION_PROTOCOL.md`,
`PHASE1_CLOSEOUT.md`, `PHASE2_CLOSEOUT.md`, `PHASE3_CLOSEOUT.md`,
`PHASE4_CLOSEOUT.md`, and
`RESULT_SCHEMAS.md`.

Those non-frozen archive files are `BASELINE_2026_07_02.md`, the July 2
`COMPLETE_DOCUMENTATION.md`, `deep-research-report.md`,
`ENGSCI721_METHODOLOGY_ALIGNMENT.md`, `NEXT_PHASE_IMPLEMENTATION_READOUT.md`,
`REGIONAL_REFINEMENT_AUDIT.md`, `research_pipeline.md`,
`SENSOR_PLACEMENT_AUDIT.md`, `SOLVER_AUDIT.md`,
`TITAHI_BAY_PUBLIC_SOURCE_REVIEW.md`, and
`water-leak-localization-research.md`. They are historical sources, not
parallel active guides.

### Current limitations and non-claims

- Measurements, leaks, demands, sensor layouts, and most hydraulic attributes
  are synthetic or hypothetical. Public GIS contributes context and geometry,
  not an operationally calibrated network.
- The local solver is steady-state and demand-driven with Hazen-Williams pipes.
  It omits stored elevations in its reference formulation, pumps, valves,
  tanks, controls, transients, pressure-dependent demand/leaks, and multiple
  fixed-head boundaries.
- A finite-difference matrix is local to one operating point and step. The
  robustness work found failed columns, mismatch, and effect reversals under
  changed steps/conditions.
- Sensor scarcity and correlated columns make the inverse problem
  underdetermined. Fit and backend success do not prove numerical validity or
  correct localisation.
- Frozen Phase 3 claims stop at successful n45-n75 families. The later EPANET
  completion is a separate matched-equation exact-matrix diagnostic, not a
  retroactive repair.
- EPANET warning code 6 was removable by a source datum shift under the matched
  zero-elevation contract. That does not establish calibrated pressures.
- The clean large-network EPANET result is an exact-matrix noiseless
  identifiability ceiling and becomes materially fragile at `1e-8 m`; it is
  not a sensor-performance or field result.
- The historical Phase 4 bounded solver is invalidated. Only the numerically
  verified workstream supports current topology-prior conclusions.
- Candidate-constrained methods assume a usable asset shortlist already
  exists; regional methods can lower burden while excluding the correct
  family.
- Bootstrap intervals describe variation in controlled synthetic experiments,
  not field confidence or Bayesian posterior uncertainty.
- The source tree still depends on path setup around hyphenated directories and
  is not a normal end-user package or service. There is no SCADA integration,
  calibrated alarm threshold, field-validation dataset, or deployment API.

Field pressure data, confirmed leaks, calibrated elevations/source heads, and
independent nonlinear operating states are prerequisites for operational
claims.

## Repository consolidation and path migration (2026-07-18)

### EPANET matched-equation closeout (2026-07-22)

The completed v1 pilot, v2 full-family, and datum/fragility workstreams preserve
the frozen Phase 3 inputs but use a matched steady-state DD, zero-elevation,
Hazen-Williams EPANET contract. V2 completed 25/25 networks and 2,125/2,125
columns. The datum validation retained all 2,150 code-6 states and demonstrated
that a constant source-head increment clears the warning while preserving flows
and source-referenced sensitivities. Clean inverse rows are an
`exact_matrix_noiseless_identifiability_ceiling`; the
`numerical_observation_perturbation_stress` materially degrades Top-1 at
`1e-8 m`. This is not calibrated-pressure, nonlinear-truth, field, or
operational evidence. See `reports/EPANET_MATCHED_EQUATION_VALIDATION_REPORT.md`.

The active repository root is now deliberately free of Python source files.
Only repository control, orientation, build/tool configuration, and dependency
contract files remain there. This is the final disposition of the former loose
root files:

Root `AGENTS.md` remains as a short automatic-discovery shim. Its full prompt
and maintenance rules moved to `docs/REPOSITORY_MAINTENANCE.md`, keeping the
root readable without losing reliable future-agent instruction loading.

| Former root file | Final disposition | Reason or maintained successor |
| --- | --- | --- |
| `project_paths.py` | `scripts/project_paths.py` | Still used by maintained scripts; repository-root calculation updated for the new location |
| `network_generator.py` | `scripts/network_generator.py` | Still used by both maintained map/network generators and retained as an optional CLI |
| `generate_core_dataset.py` | `scripts/generate_core_dataset.py` | Restored as a maintained controlled regression-data generator with stronger validation and source-sensor policy |
| `compare_lasso_ridge_classification.py` | `scripts/compare_lasso_ridge_classification.py` | Restored as a maintained scenario-level validation and OLS/LASSO/Ridge comparison surface |
| `run_sensor_count_sweep.py` | `scripts/benchmarks/run_sensor_count_sweep.py` | Restored as a controlled regression sweep; the current full-grid benchmark remains separate |
| `analyze_sensitivity_correlation.py` | `scripts/diagnostics/analyze_sensitivity_correlation.py` | Restored for rank, effective-rank, singular-spectrum, and correlation diagnostics |
| `plot_lambda_sweep.py` | `scripts/visual_reports/plot_lambda_sweep.py` | Restored for validation-lambda and L-curve regression reporting |
| `export_network_topology_svg.py` | ignored local `archive/export_network_topology_svg.py` | Unreferenced one-off export utility; maintained generators and reports produce topology figures |
| `run_real_life_ridge_pipeline.py` | ignored local `archive/run_real_life_ridge_pipeline.py` | Broken legacy wrapper; it called a generator at a path that no longer existed |
| `pyrightconfig.json` | ignored local `archive/pyrightconfig.json` | Duplicate of the authoritative `[tool.pyright]` configuration in `pyproject.toml` |
| `requirements-external-validation.txt` | ignored local `archive/requirements-external-validation.txt` | Unreferenced minimal file superseded by the frozen external-validation lock |
| `misc/run_leak_detection_batch.py` | ignored local `misc/archive/run_leak_detection_batch.py` | Explicitly legacy batch workflow, superseded by maintained benchmark entry points |
| `EXPERIMENT_LOG.md` | ignored local `docs/archive/EXPERIMENT_LOG.md` | Original April narrative retained locally; durable findings are consolidated into this document and `RESEARCH_LOG.md` |

The dependency files remain at root intentionally. Their exact paths are read
by CI and cited or hashed by frozen protocols and result manifests. The Phase
0-4 protocols, closeouts, freeze note, and schema were subsequently consolidated
under `docs/archive/frozen_validation/` on 2026-07-19 without content changes.
Maintained runners now resolve the archived authorities, while historical
manifests retain their pre-migration path strings.

Existing tracked archive trees containing unique research evidence remain in
Git. Files newly retired during this cleanup may remain local-only under ignored
`archive/` directories; excluding those local moves from publication leaves the
previously tracked result evidence at its established paths.

### Documentation validation-contract consolidation (2026-07-19)

The normal reader-facing path is now exactly `README.md`, `PROJECT_GUIDE.md`,
`REPRODUCTION.md`, `RESEARCH_LOG.md`, and this comprehensive document.
`VALIDATION_CONTRACTS.md` is the one optional active validation guide. It
combines the shared evidence rules, phase sequence, gate meanings, outcomes, and
an exact map to the archived authorities.

The source protocols and closeouts were moved rather than deleted. Their names
and contents remain unchanged under `docs/archive/frozen_validation/`, and that
tracked directory also preserves the baseline freeze and detailed result schema.
`REPOSITORY_MAINTENANCE.md` remains active only because root `AGENTS.md` uses it
as repository-maintenance infrastructure. No frozen result package or generated
report was rewritten to disguise its original path references.

The historical detail below is kept rather than silently rewritten because it
documents earlier APIs, assumptions, and commands. Confirm any command against
`REPRODUCTION.md` and the current filesystem before running it.

## Historical appendix: April 2026 implementation snapshot

**Project**: Physics-based water distribution network simulation and inverse leak localization

**Component**: Forward hydraulic model, sensitivity analysis, synthetic data generation, and inverse ML pipeline

**Date**: 2026-04-30

**Status**: In Progress - core workflows are implemented and testable, but the system remains research/prototype grade because validation is script-based, numerical assumptions are simplified, and production packaging is not yet present.

---

### Historical table of contents

1. [Executive Summary](#1-executive-summary)
2. [System Overview](#2-system-overview)
3. [Core Concepts / Theory](#3-core-concepts--theory)
4. [System Architecture](#4-system-architecture)
5. [Data Structures & Representations](#5-data-structures--representations)
6. [Core Modules](#6-core-modules)
7. [Algorithms & Workflows](#7-algorithms--workflows)
8. [Implementation Details](#8-implementation-details)
9. [Validation & Testing](#9-validation--testing)
10. [Known Issues & Limitations](#10-known-issues--limitations)
11. [Usage Guide](#11-usage-guide)
12. [API Reference](#12-api-reference)
13. [Directory Structure](#13-directory-structure)
14. [Future Work / Next Steps](#14-future-work--next-steps)

---

## 1. Executive Summary

P4P is a two-phase water leak detection project. The forward phase simulates hydraulic heads and pipe flows for water distribution networks using Hazen-Williams pipe physics. The inverse phase uses a finite-difference sensitivity matrix and regularized regression models to estimate sparse leak locations from noisy pressure measurements.

The system exists to answer a practical infrastructure question: given a network layout and pressure sensor readings, which nodes are most likely leaking, and at what approximate rates? Inputs are network JSON files, nodal demand vectors, leak scenarios, and sensor configurations. Outputs are hydraulic solutions, sensitivity matrices, predicted leak vectors, metrics, CSV summaries, and plots.

Key strengths:

- Clear separation between network generation, forward simulation, sensitivity analysis, inverse solving, and evaluation.
- Reproducible synthetic experiments through seeded network and leak generation.
- Physically meaningful model structure: leaks are represented as extra nodal demand, and pressure changes are derived from hydraulic solves.
- Robust baseline comparison between sparse LASSO and smooth Ridge inverse models.
- Scriptable workflows for single-network runs, batch leak detection, scenario generation, and accuracy sweeps.
- Recent additions include direct nodal-leak dataset generation, sensor-space demeaning, candidate refinement, validation-based lambda selection, and sensor-count sweep automation.

---

## 2. System Overview

At a high level, the system turns network topology and demand assumptions into pressure/flow predictions, then uses those predictions to solve a linearized inverse problem.

Pipeline:

```text
Network JSON
  -> WaterNetwork graph representation
  -> HydraulicSolver forward solve
  -> SensitivityAnalyzer finite-difference Jacobian A
  -> Synthetic leaks x
  -> Measurements y = x @ A.T + noise
  -> LASSO / Ridge inverse solver
  -> Leak predictions and evaluation metrics
```

Inputs:

- Network files: JSON with `nodes`, `edges`, pipe parameters, and optional demand metadata.
- Demands: one value per node. Positive values are withdrawals; negative values are supply.
- Leaks: non-negative extra nodal withdrawals.
- Sensors: list of node indices where head measurements are observed.
- Experiment settings: noise level, train/test sample counts, regularization grid, maximum number of leaks.

Outputs:

- Forward results: nodal heads, pipe flows, convergence flag, residuals, iteration/function-evaluation count.
- Sensitivity matrix: `A`, shape `(num_sensors, num_nodes)`.
- Inverse predictions: leak vectors, shape `(num_nodes,)` or `(num_scenarios, num_nodes)`.
- Metrics: top-k accuracy, localization error, L2 error, normalized RMSE, sparsity.
- Artifacts: generated network JSONs, scenario CSVs, cached `.npy` matrices, PNG plots, summary CSVs.

Assumptions:

- Networks are connected.
- Node `0` is the reference head and compensating source.
- Demands are expected to balance, but the solver adjusts node `0` if total demand plus leaks is imbalanced.
- Leaks are small enough for linear sensitivity approximation to be useful.
- Leak rates are physically non-negative; negative inverse estimates are clipped to zero after solving.
- The current inverse model uses linearized pressure deltas rather than a full nonlinear inverse solve.

---

## 3. Core Concepts / Theory

### 3.1 Network Hydraulics

The network is modeled as a graph:

- Nodes are junctions or source/sink points.
- Edges are pipes.
- Each pipe has length, diameter, and Hazen-Williams roughness.
- Each node has a demand. Positive demand means flow leaves the network at that node.

### 3.2 Hazen-Williams Head Loss

Pipe head loss is modeled with Hazen-Williams physics:

```text
h_f = r * |Q|^alpha * sign(Q)
alpha = 1.852
r = 10.67 * C^(-1.852) * L / D^4.87
```

Where:

- `h_f` is head loss across the pipe.
- `Q` is pipe flow rate in cubic meters per second.
- `C` is roughness coefficient.
- `L` is pipe length in meters.
- `D` is pipe diameter in meters after converting from millimeters.
- `r` is the pipe resistance coefficient.

Plain-English interpretation: larger flows, longer pipes, smaller diameters, and lower roughness all increase pressure loss.

### 3.3 Continuity

For each node, conservation of flow is:

```text
B @ q = d
```

Where:

- `B` is the node-edge incidence matrix, shape `(num_nodes, num_edges)`.
- `q` is the pipe flow vector, shape `(num_edges,)`.
- `d` is the total nodal demand vector, shape `(num_nodes,)`.

The implementation uses an incidence convention where each edge contributes `+1` at the source node and `-1` at the target node. This sign convention is internal; the solver consistently uses it to compute continuity residuals.

### 3.4 Head-Based Forward Solve

The current solver fixes node `0` to reference head `0` and solves for all other node heads. Flows are recovered from head differences using inverse Hazen-Williams:

```text
Q_ij = sign(h_i - h_j) * (|h_i - h_j| / r_ij)^(1 / alpha)
```

The nonlinear root problem is:

```text
Find h[1:] such that (B @ q(h) - d)[1:] = 0
```

Node `0` is excluded from the root equations because it acts as the reference and compensating source.

### 3.5 Sensitivity Matrix

The inverse model uses a linearized pressure response:

```text
y = A @ x + epsilon
```

In implementation, batches are often written as:

```text
y = x @ A.T + noise
```

Where:

- `x` is a leak vector, shape `(num_nodes,)`.
- `y` is a pressure/head change vector at sensors, shape `(num_sensors,)`.
- `A` is the sensitivity matrix, shape `(num_sensors, num_nodes)`.

Each entry is approximated by finite difference:

```text
A[i, j] ~= (h_i(leak_j + delta) - h_i(baseline)) / delta
```

### 3.6 Inverse Regularization

The inverse problem is ill-conditioned when there are fewer sensors than possible leak locations or when sensitivity columns are correlated. The current core workflow uses ordinary least squares as the unregularised baseline, then compares regularised LASSO and Ridge solvers.

OLS baseline:

```text
min_x ||A x - y||_2^2
```

OLS is useful because it shows what the inverse problem does without a penalty term. In sparse-sensor cases it is often unstable or non-unique, which motivates regularisation.

LASSO:

```text
min_x ||A x - y||_2^2 + lambda ||x||_1
```

LASSO encourages sparse leak vectors, which matches the assumption that only a few nodes leak at once.

Ridge:

```text
min_x ||A x - y||_2^2 + lambda ||x||_2^2
```

Ridge provides a smooth, stable baseline and can be solved in closed form:

```text
x = (A.T A + lambda I)^(-1) A.T y
```

Regularization parameter selection:

- Generic solver classes generate a log-spaced lambda grid, defaulting to 25
  values over a typical `(1e-4, 1e-1)` range, and retain their historical
  row-wise sensor-equation cross-validation path.
- The controlled regression workflow instead holds out complete scenarios from
  `train.csv` and scores each LASSO, Ridge, and optional Elastic Net setting by
  F1, Top-1, Top-3, expected cost, recall, or precision.
- The final test set is evaluated only after lambda and candidate-refinement
  settings have been selected on validation scenarios.
- `lambda_selection.csv` records localisation metrics plus residual norm,
  solution L1/L2 norm, and non-zero node count for lambda-sweep and L-curve
  diagnostics.

### 3.7 Recent Workflow Updates

The newer core modelling workflow adds a controlled direct-nodal dataset path and stronger inverse-model selection logic.

Historical direct nodal dataset generation:

- `scripts/generate_core_dataset.py` builds a network, computes a generation-time sensitivity matrix, samples sparse direct leak vectors, and writes train/test CSVs.
- Leaks are direct nodal outflows rather than pipe events mapped back onto nodes.
- The measurement relation is recorded as pressure residuals with `head_noisy ~= A @ leak + noise`.
- The generated sensitivity matrix is saved as `sensitivity_A.npy` and `sensitivity_A.csv` alongside `metadata.json` and `baseline_heads.csv`.

Sensor-space preprocessing and refinement:

- `inverse-model/refinement.py` provides `preprocess_sensor_space(..., method="demean")`, `refine_prediction_dict(...)`, and CSV-friendly candidate trial summaries.
- Demeaning removes the common pressure-drop mode by centering each sensor sample and each sensitivity column.
- Candidate refinement treats LASSO, Ridge, or Elastic Net as candidate generators, then re-tests the top-ranked nodes with direct forward-model consistency checks.
- Single-leak refinement uses a scalar least-squares estimate; multi-leak refinement uses a small active-set NNLS search when non-negative refinement is enabled.

Validation-based selection and sweeps:

- `scripts/compare_lasso_ridge_classification.py` selects lambda and threshold values using validation classification metrics rather than reconstruction error alone.
- Supported selection metrics are `f1`, `expected_cost`, `recall`, `precision`, `top1`, and `top3`.
- `scripts/benchmarks/run_sensor_count_sweep.py` regenerates controlled datasets for multiple sensor counts and aggregates top-1, top-3, NRMSE, selected lambda, and refinement settings.
- `scripts/archive/visualize_single_leak_results.py` preserves the same preprocessing and candidate-refinement path for historical single-scenario inspection.

---

## 4. System Architecture

The codebase is organized into five functional layers.

```text
Generation layer
  scripts/network_generator.py
  scripts/generate_realistic_map_network.py
  data/real_life_like/generate_scenario_from_real.py

Forward physics layer
  forward-model-refined/core/network.py
  forward-model-refined/core/hydraulics.py
  forward-model-refined/core/solver.py
  forward-model-refined/core/sensitivity.py

Simulation and utilities layer
  forward-model-refined/simulation/
  forward-model-refined/utils/

Inverse modeling layer
  inverse-model/data_loaders/
  inverse-model/solvers/
  inverse-model/metrics/

Experiment and orchestration layer
  scripts/run_canonical_benchmark.py
  scripts/run_inverse_diagnostics.py
  scripts/run_research_analysis_suite.py
  scripts/run_nonlinear_refinement_benchmark.py
  scripts/run_phase2_numerical_stability.py
  scripts/run_phase3_cross_seed_validation.py
  scripts/run_phase4_graph_structured_inverse.py
  archive/ (local-only historical entry points)
  inverse-model/experiments/
  forward-model-refined/tests/
  inverse-model/tests/
  inverse-model/refinement.py
```

Data flow:

```text
NetworkTopologyGenerator
  -> NetworkExporter.to_json
  -> load_network_from_json / WaterNetwork.from_json
  -> HydraulicSolver.solve
  -> SensitivityAnalyzer.compute_A
  -> build_synthetic_leaks / ScenarioLoader
  -> make_measurements / DataManager.get_measurements
  -> LassoSolver.fit / RidgeSolver.fit
  -> LassoSolver.solve / RidgeSolver.solve
  -> preprocess_sensor_space / refine_prediction_dict
  -> validation-based lambda / threshold selection
  -> LeakLocalizationMetrics.all_metrics
  -> plots and summary CSVs
```

Why the architecture is designed this way:

- The forward model is reusable: it supports direct hydraulic simulation, sensitivity computation, and scenario generation.
- The inverse model depends only on `A` and measurements, so solvers are decoupled from graph details.
- Network generation is separate from solving, allowing reproducible topologies and experiment fixtures.
- Scripts are thin orchestration layers around reusable classes, which makes batch experiments straightforward.
- Shared path helpers in `scripts/project_paths.py` reduce hardcoded absolute paths.

---

## 5. Data Structures & Representations

### 5.1 Network JSON

Generated network files use this shape:

```json
{
  "nodes": [
    {"id": 0, "demand": -0.45},
    {"id": 1, "demand": 0.05}
  ],
  "edges": [
    {
      "source": 0,
      "target": 1,
      "length": 1000.0,
      "diameter": 250.0,
      "roughness": 130.0
    }
  ],
  "directed": false,
  "num_nodes": 2,
  "num_edges": 1,
  "metadata": {
    "generated": true,
    "demands": [-0.45, 0.05]
  }
}
```

The loader also supports older list-based edge formats.

### 5.2 `WaterNetwork`

Key fields:

| Field | Type | Shape | Meaning |
|---|---:|---:|---|
| `nodes` | `np.ndarray` | `(num_nodes,)` | Node IDs |
| `edges` | `np.ndarray` | `(num_edges, 2)` | Source/target pairs |
| `demands` | `np.ndarray` | `(num_nodes,)` | Baseline nodal demand |
| `params["roughness"]` | `np.ndarray` | `(num_edges,)` | Hazen-Williams roughness |
| `params["diameter"]` | `np.ndarray` | `(num_edges,)` | Pipe diameter in mm |
| `params["length"]` | `np.ndarray` | `(num_edges,)` | Pipe length in m |
| `B` | `scipy.sparse.csr_matrix` | `(num_nodes, num_edges)` | Incidence matrix |

### 5.3 Demand and Leak Vectors

Demands:

- Shape: `(num_nodes,)`
- Positive values consume water.
- Negative values supply water.
- The generator balances demands by making node `0` negative.

Leaks:

- Shape: `(num_nodes,)`
- Non-negative values represent additional withdrawal.
- Solvers can accept no leak vector, which is equivalent to zeros.

### 5.4 Forward Solver Result

`HydraulicSolver.solve()` returns a dictionary:

| Key | Type | Meaning |
|---|---|---|
| `heads` | `np.ndarray` | Nodal hydraulic heads |
| `flows` | `np.ndarray` | Pipe flows |
| `converged` | `bool` | Whether SciPy root succeeded and residual is below tolerance |
| `iterations` | `int` | Function evaluations from SciPy root |
| `residual` | `float` | Max of continuity and energy residual |
| `residuals` | `list[float]` | Compatibility list containing final residual |

### 5.5 Sensitivity Matrix

`A` has shape:

```text
(num_sensors, num_nodes)
```

Rows correspond to sensor locations. Columns correspond to possible leak locations.

### 5.6 Scenario CSV

Scenario CSVs are written as:

```text
demand_0, ..., demand_n, leak_0, ..., leak_n, head_0, ..., head_n, head_noisy_0, ..., head_noisy_n
```

The inverse data loader requires `demand_*` and `leak_*` columns and tolerates additional `head_*` columns.

### 5.7 Measurements

For inverse experiments:

```text
y_clean = x_true @ A.T
noise_scale = noise_level * max(abs(y_clean), 1e-10)
y_noisy = y_clean + Normal(0, noise_scale)
```

Shape:

- `x_true`: `(num_scenarios, num_nodes)`
- `A`: `(num_sensors, num_nodes)`
- `y_clean`, `y_noisy`: `(num_scenarios, num_sensors)`

---

## 6. Core Modules

### `scripts/project_paths.py` - Shared Paths

**Responsibility**: Provides repository-relative path constants and import-path setup helpers.

**Key Functions**:

- `add_project_paths(include_root=True) -> None`
  - Adds project root, forward model directory, and inverse model directory to `sys.path`.
- `default_network_dir(prefer_mixed=False) -> Path`
  - Chooses the most useful available generated-network directory.

### `scripts/network_generator.py` - Network Generation

**Responsibility**: Generates synthetic water network topologies and exports compatible JSON.

**Key Classes/Functions**:

- `NetworkTopologyGenerator.random_network(num_nodes, num_edges, ...) -> nx.Graph`
  - Creates a connected random graph with an exact pipe count.
- `NetworkTopologyGenerator.scale_free_network(num_nodes, num_edges, attachment_edges, ...) -> nx.Graph`
  - Creates a Barabasi-Albert graph and adjusts it to the requested pipe count.
- `DemandProfileGenerator.choose_source_and_demand_nodes(num_nodes, num_sources, num_demand_nodes, seed) -> tuple`
  - Selects non-overlapping source and demand nodes, keeping node `0` as a source.
- `DemandProfileGenerator.generate_demands(...) -> np.ndarray`
  - Creates balanced uniform, random, or peak-valley demands across explicit source/demand nodes.
- `NetworkExporter.to_json(G, demands, filename, output_dir) -> dict`
  - Serializes graph and pipe metadata to disk.
- `build_connected_topology(args, seed) -> nx.Graph`
  - Retries random generation until a connected graph is found.

**Example Usage**:

```bash
python scripts/network_generator.py --type random --nodes 15 --sources 2 --demand-nodes 10 --edges 24 --seed 42
python scripts/network_generator.py --type scale-free --nodes 20 --sources 3 --demand-nodes 12 --edges 35 --seed 42
```

### `forward-model-refined/core/hydraulics.py` - Hydraulic Equations

**Responsibility**: Implements Hazen-Williams resistance, head loss, derivatives, and continuity residual helpers.

**Key Classes/Functions**:

- `HeadLossModel.compute_resistance_coefficient(roughness, diameter, length) -> np.ndarray`
  - Computes pipe resistance coefficient `r`.
- `HeadLossModel.head_loss(q, r) -> np.ndarray`
  - Computes signed head loss.
- `HeadLossModel.head_loss_derivative(q, r) -> np.ndarray`
  - Computes derivative with a small flow clamp near zero.
- `ContinuityConstraint.residual(B, q, demands) -> np.ndarray`
  - Computes `B @ q - demands`.
- `HydraulicEquations.compute_head_loss_vector(q, resistance) -> np.ndarray`
  - Vectorized head-loss wrapper.
- `HydraulicEquations.compute_head_loss_jacobian(q, resistance) -> np.ndarray`
  - Vectorized derivative wrapper.

### `forward-model-refined/core/network.py` - Network Model

**Responsibility**: Represents the hydraulic network and builds the sparse incidence matrix.

**Key Classes/Functions**:

- `WaterNetwork(nodes, edges, demands, params)`
  - Stores topology, demand, and pipe parameters.
- `WaterNetwork.set_leak_vector(leak_vector) -> None`
  - Stores leak vector on the network.
- `WaterNetwork.get_total_demands() -> np.ndarray`
  - Returns baseline demands plus leaks if present.
- `WaterNetwork.get_incidence_matrix() -> csr_matrix`
  - Returns sparse node-edge incidence matrix.
- `WaterNetwork.from_json(json_path) -> WaterNetwork`
  - Compatibility wrapper around `utils.loaders.load_network_from_json`.

### `forward-model-refined/core/solver.py` - Forward Solver

**Responsibility**: Solves nonlinear hydraulic equations and returns heads and flows.

**Key Classes/Functions**:

- `HydraulicSolver(network, max_iterations=200, tolerance=1e-3, relax=0.4)`
  - Initializes pipe resistances, dense incidence matrix, and edge endpoint index arrays.
- `solve(demands, leaks=None) -> dict`
  - Balances total demand at node `0`, solves node heads using `scipy.optimize.root`, recovers flows, and reports residuals.
- `_flows_from_heads(heads) -> np.ndarray`
  - Converts head differences to signed flows with inverse Hazen-Williams.
- `_init_flows(d)`, `_project_continuity(q_trial, d)`, `_heads_from_flows(q)`
  - Legacy compatibility helpers retained for exploratory scripts.

### `forward-model-refined/core/sensitivity.py` - Sensitivity Analysis

**Responsibility**: Computes finite-difference Jacobian from leaks to sensor head changes.

**Key Classes/Functions**:

- `SensitivityAnalyzer(solver, epsilon=1e-5)`
  - Binds to a forward solver and perturbation size.
- `compute_A(demands, baseline_leaks=None, sensor_nodes=None) -> dict`
  - Computes baseline heads and then perturbs every possible leak node.
- `compute_A_cached(...) -> dict`
  - Currently delegates to `compute_A`; cache reuse is not implemented here.
- `analytical_sensitivity_test(...) -> dict`
  - Diagnostic wrapper returning finite-difference sensitivity for one sensor.

### `forward-model-refined/simulation/measurement.py` - Measurement Model

**Responsibility**: Adds optional Gaussian noise to head readings at selected sensor nodes.

**Key Classes/Functions**:

- `MeasurementModel(sensor_nodes, noise_std=0.0)`
  - Stores sensor list and absolute noise standard deviation.
- `measure(heads, seed=None) -> np.ndarray`
  - Returns `heads[sensor_nodes]` plus Gaussian noise if enabled.

### `forward-model-refined/simulation/scenarios.py` - Leak Scenario Generator

**Responsibility**: Generates sparse synthetic leak vectors.

**Key Classes/Functions**:

- `LeakScenario(num_nodes, num_leaks=1, max_leak_rate=0.1, seed=None)`
  - Configures leak count and maximum rate.
- `generate(seed=None) -> np.ndarray`
  - Samples leak locations without replacement and assigns uniform random leak rates.

### `forward-model-refined/utils/loaders.py` - Network Loaders

**Responsibility**: Loads JSON network formats into `WaterNetwork`.

**Key Functions**:

- `load_network_from_json(json_path, roughness=130.0, diameter_mm=250.0) -> WaterNetwork`
  - Supports generated JSON and older edge-list formats.
- `load_network_simple(num_nodes=4, num_edges=None, seed=None) -> WaterNetwork`
  - Creates simple ring networks for tests.

### `forward-model-refined/utils/plotting.py` - Plotting Utilities

**Responsibility**: Generates non-interactive Matplotlib figures for network topology, heads, leaks, and convergence.

**Key Functions**:

- `plot_network_topology(network, heads=None, flows=None, ...)`
- `plot_heads_comparison(sensor_nodes, y_true, y_pred=None, ...)`
- `plot_leaks_heatmap(network, leaks_true, leaks_pred=None, ...)`
- `plot_convergence(iterations_list, residuals_list, ...)`
- `print_summary(network, result, leaks=None, ...)`
- Backward-compatible aliases: `plot_network`, `plot_heads`.

### `forward-model-refined/utils/metrics.py` - Forward Summary Metrics

**Responsibility**: Provides compact descriptive metrics for exploratory forward-model checks.

**Key Functions**:

- `compute_metrics(heads, flows, demands=None) -> dict`
  - Returns min/max/mean head, flow range, flow norm, and optional demand sum.

### `forward-model-refined/generate_scenarios.py` - Scenario CSV Generation

**Responsibility**: Runs forward solves for random leak scenarios and exports train/val/test CSV files.

**Key Functions**:

- `generate_scenarios(network_path, output_dir, n_scenarios=200, n_train=150, n_val=25, n_test=25, ...) -> dict`
  - Loads a network, samples leaks, solves hydraulics, measures noisy heads, and writes CSV splits.

### `scripts/generate_core_dataset.py` - Controlled Nodal Regression Dataset Generation

**Responsibility**: Builds a direct nodal-leak dataset with generation-time sensitivity caching.

**Key Functions**:

- `generate_core_dataset(args: argparse.Namespace) -> None`
  - Creates a synthetic network, computes `A`, samples sparse direct nodal leaks, and writes train/test scenario CSVs plus metadata and cached sensitivity matrices.

### `inverse-model/refinement.py` - Sensor Preprocessing and Candidate Refinement

**Responsibility**: Preprocesses sensor space and refines candidate leak predictions by direct residual checks.

**Key Classes/Functions**:

- `preprocess_sensor_space(A, *sensor_arrays, method="none") -> tuple[np.ndarray, ...]`
  - Returns the original arrays unchanged for `none`, or demeans `A` across sensors and each measurement matrix across samples for `demean`.
- `refine_candidates(A, y, x_pred, k, leak_count=1, non_negative=True, source_model="model") -> tuple[np.ndarray, list[CandidateTrial]]`
  - Re-tests the top-k predicted nodes and keeps the candidate set with the smallest residual norm.
- `refine_prediction_dict(A, y, predictions, k, leak_count=1, non_negative=True) -> tuple[dict[str, np.ndarray], list[CandidateTrial]]`
  - Applies candidate refinement to every model in a prediction dictionary.
- `candidate_trials_to_rows(trials) -> list[dict[str, object]]`
  - Converts refinement diagnostics into CSV rows.

### `scripts/compare_lasso_ridge_classification.py` - Validation-Based Model Comparison

**Responsibility**: Compares inverse models using leak-localization classification metrics instead of reconstruction-only tuning.

**Key Functions**:

- `run(args: argparse.Namespace) -> None`
  - Loads train/test CSVs, optionally reuses `sensitivity_A.npy`, applies sensor preprocessing, selects lambda/threshold values from validation metrics, optionally refines predictions, and writes summary CSVs.
- `predict_with_validation(A, x_validation, y_validation, y_test, args) -> tuple[dict[str, np.ndarray], dict[str, dict], pd.DataFrame]`
  - Tunes LASSO, Ridge, and optional Elastic Net by classification metrics.

### `scripts/benchmarks/run_sensor_count_sweep.py` - Controlled Sensor Sweep Orchestration

**Responsibility**: Repeats the controlled dataset and comparison workflow across multiple sensor counts.

**Key Functions**:

- `run_sweep(args: argparse.Namespace) -> None`
  - Regenerates datasets for each sensor count, runs the classification comparison, and writes a combined summary CSV.

### `inverse-model/solvers/base.py` - Inverse Solver Interface

**Responsibility**: Defines the abstract interface and input validation for inverse solvers.

**Key Classes/Functions**:

- `InverseSolver.fit(A, y_train, val_data=None) -> dict`
- `InverseSolver.solve(A, y) -> np.ndarray`
- `InverseSolver.get_info() -> dict`
- `InverseSolver.validate_inputs(A, y) -> None`

### `inverse-model/solvers/lasso.py` - Sparse LASSO Solver

**Responsibility**: Solves sparse inverse leak localization with scikit-learn LASSO.

**Key Classes/Functions**:

- `LassoSolver(lambda_range=(1e-4, 1e-1), cv_folds=5, n_lambdas=25, non_negative=True, normalize_columns=True, ...)`
  - Configures regularization search and output clipping.
- `fit(A, y_train, val_data=None) -> dict`
  - Normalizes columns if enabled, cross-validates lambda, and stores `lambda_`.
- `solve(A, y) -> np.ndarray`
  - Fits one fixed-lambda LASSO per scenario and clips negative predicted leaks to zero.
- `solve_with_lambda(A, y, lambda_) -> np.ndarray`
  - Runs prediction with a caller-specified lambda.

Implementation note: non-negativity is post-processing via `np.clip`, not an optimization constraint.

### `inverse-model/solvers/ridge.py` - Ridge Baseline Solver

**Responsibility**: Solves smooth regularized inverse leak localization.

**Key Classes/Functions**:

- `RidgeSolver(lambda_range=(1e-4, 1e-1), cv_folds=5, use_closed_form=False, n_lambdas=25, non_negative=True, ...)`
  - Configures Ridge mode and regularization search.
- `fit(A, y_train, val_data=None) -> dict`
  - Selects lambda by row-wise CV.
- `solve(A, y) -> np.ndarray`
  - Uses either closed-form Ridge or scikit-learn Ridge per scenario.
- `solve_with_lambda(A, y, lambda_) -> np.ndarray`
  - Runs prediction with a caller-specified lambda.
- `solve_closed_form(A, y, lambda_) -> np.ndarray`
  - Static direct closed-form Ridge solver.

### `inverse-model/metrics/__init__.py` - Inverse Metrics

**Responsibility**: Evaluates localization and reconstruction quality.

**Key Classes/Functions**:

- `LeakLocalizationMetrics.top_k_accuracy(x_true, x_pred, k=3) -> float`
  - Fraction of scenarios where all true leak nodes are in the predicted top-k set.
- `localization_error(x_true, x_pred) -> float`
  - Mean symmetric-difference count between true and predicted nonzero node sets.
- `l2_error(x_true, x_pred) -> float`
  - RMSE over leak rates.
- `normalized_rmse(y_true, y_pred) -> float`
  - RMSE normalized by mean absolute true measurement magnitude.
- `sparsity(x, threshold=1e-6) -> float`
  - Mean fraction of nodes considered nonzero.
- `all_metrics(x_true, x_pred, A, y_true=None) -> dict`
  - Computes all standard metrics.
- `print_metrics(metrics, prefix="") -> None`
  - Prints metrics to console.

### `inverse-model/data_loaders/__init__.py` - Data Management

**Responsibility**: Loads scenario CSVs, computes or caches sensitivity matrices, and produces inverse measurements.

**Key Classes/Functions**:

- `ScenarioLoader(data_dir, network_name)`
  - Loads `train.csv`, `val.csv`, and `test.csv`.
- `ScenarioLoader.load_single_split(split="train") -> tuple[np.ndarray, np.ndarray]`
  - Returns demands and leaks.
- `SensitivityMatrixBuilder(network_path)`
  - Computes `A` from a network JSON and nominal demands.
- `DataManager(network_path, scenario_dir, sensor_nodes, cache_A=True)`
  - Unifies scenario loading and sensitivity caching.
- `DataManager.get_measurements(split="train", noise_level=0.0, seed=None) -> tuple[np.ndarray, np.ndarray]`
  - Returns `(y_measurements, x_true)`.

### Historical `run_forward_model.py` - Retired Forward CLI Runner

**Responsibility**: Provides single-network and batch forward simulation workflows.

**Key Functions**:

- `ensure_connected(network) -> None`
- `run_single_network(network_path, demands_per_node=None, leak_nodes=None, leak_rates=None, plot=False, ...) -> dict`
- `run_batch(network_dir, max_networks=None, plot=False, ...) -> list[dict]`

### Local `misc/archive/run_leak_detection_batch.py` - Historical End-to-End Batch Pipeline

**Responsibility**: Runs generated or existing networks through sensitivity analysis, synthetic inverse data generation, solver fitting, evaluation, and plotting.

**Key Functions**:

- `choose_sensor_nodes(num_nodes, sensor_count) -> list[int]`
- `generate_networks(...) -> list[Path]`
  - Generates random or scale-free networks with exact node, edge, source, and demand-node counts.
- `build_synthetic_leaks(...) -> np.ndarray`
- `make_measurements(x_true, A, noise_level, rng) -> tuple[np.ndarray, np.ndarray]`
- `run_one_network(...) -> dict`
- `plot_overall_summary(summary_df, out_dir) -> None`

### `inverse-model/experiments/exp_baseline_comparison.py` - Solver Comparison

**Responsibility**: Compares LASSO and Ridge on one or more networks using synthetic leaks.

**Key Functions**:

- `run_comparison_on_network(network_path, network_name) -> dict`
  - Computes `A`, generates train/test leaks, adds noise, fits solvers, prints metrics.

### `inverse-model/experiments/exp_accuracy_sweep.py` - Robustness Sweep

**Responsibility**: Sweeps sensor counts and noise levels, writes summary CSV, and plots aggregate metrics.

**Key Functions**:

- `run_case(...) -> dict`
  - Executes one network/sensor/noise experiment.
- `plot_metric_grid(summary, out_dir, metric, title) -> None`
  - Plots metric vs number of sensors grouped by noise.

---

## 7. Algorithms & Workflows

### 7.1 Network Generation Workflow

```text
Step 1: Parse CLI topology, size, pipe, demand, seed, and output options.
Step 2: Generate a NetworkX graph.
Step 3: For random topologies, retry until connected.
Step 4: Attach pipe attributes to every edge.
Step 5: Generate balanced demand vector.
Step 6: Export JSON with nodes, edges, parameters, and metadata.
```

Why it works:

- A connected graph is required for a meaningful hydraulic solve.
- Demand balancing at generation time reduces the chance of inconsistent fixtures.
- Pipe attributes are included per edge, so downstream solvers do not need external configuration.

### 7.2 Forward Hydraulic Solve

Pseudocode:

```text
Input: WaterNetwork, demands, optional leaks

Step 1: Store leak vector on the network.
Step 2: Compute total demand d = demands + leaks.
Step 3: If sum(d) is not zero, subtract imbalance from d[0].
Step 4: Fix head[0] = 0.
Step 5: Define residual over unknown heads h[1:]:
        a. Build full head vector.
        b. Recover pipe flows from head differences.
        c. Compute continuity residual B @ flows - d.
        d. Return residual entries for nodes 1..n-1.
Step 6: Call scipy.optimize.root(method="hybr").
Step 7: Recover full heads and flows.
Step 8: Compute continuity residual and energy residual.
Step 9: Mark converged if root succeeds and residual < tolerance.
Step 10: Return heads, flows, residuals, convergence metadata.
```

Convergence logic:

- `scipy.optimize.root` drives non-reference-node continuity residuals to zero.
- The solver then computes a combined residual:
  - Continuity error: `max(abs(B @ flows - d))`
  - Energy error: `max(abs(head_diff - head_loss(flows)))`
- `converged` is `True` only if SciPy reports success and combined residual is below tolerance.

Numerical tricks:

- Node `0` is used as a fixed reference head to remove the arbitrary pressure offset.
- Node `0` also absorbs demand imbalance created by leaks or unbalanced inputs.
- Pipe resistance denominators are clamped with `max(r, 1e-12)` when recovering flows.
- The derivative helper clamps near-zero flow, though the current root solve does not directly use that derivative.

Why it works:

- If heads are known, Hazen-Williams gives flows directly.
- Solving continuity in terms of heads ensures energy consistency by construction because flows are derived from head losses.
- Removing node `0` from the nonlinear system avoids singularity associated with absolute head reference.

### 7.3 Sensitivity Matrix Workflow

Pseudocode:

```text
Input: solver, demands, baseline leaks, sensor nodes, epsilon

Step 1: Use zero baseline leaks if none are provided.
Step 2: Use all nodes as sensors if no sensor list is provided.
Step 3: Solve the baseline hydraulic system.
Step 4: For each candidate leak node j:
        a. Copy baseline leak vector.
        b. Add epsilon to leak[j].
        c. Solve the perturbed hydraulic system.
        d. Compute head_change = (perturbed_heads - baseline_heads) / epsilon.
        e. Store head_change at sensor nodes in column j of A.
Step 5: Return A, sensor nodes, baseline heads, baseline solution, epsilon.
```

Why it works:

- The finite-difference column approximates the local derivative of sensor head with respect to leak rate at one node.
- For small leaks around the baseline operating point, nonlinear hydraulic response can be approximated as linear.

Important limitation:

- `compute_A_cached()` does not currently reuse a stored matrix; it calls `compute_A()` either way. Caching is implemented in `DataManager`, not inside `SensitivityAnalyzer`.

### 7.4 Scenario CSV Generation

Pseudocode:

```text
Input: network path, output directory, split sizes, max leak rate, noise std, seed

Step 1: Load network.
Step 2: Create HydraulicSolver and MeasurementModel.
Step 3: For each scenario:
        a. Copy baseline demands.
        b. Sample number of leak nodes from 0..n_test_leaks.
        c. Sample leak locations and rates.
        d. Solve forward hydraulics.
        e. If solve converged, store demands, leaks, heads, noisy heads, flows.
Step 4: Shuffle converged scenarios.
Step 5: Slice train, val, and test splits.
Step 6: Write each split as CSV.
```

Why it works:

- The CSV format preserves the true leak vector and hydraulic outputs, enabling repeatable inverse experiments.
- Noisy measurements emulate imperfect pressure sensors.

### 7.5 Inverse Measurement Generation

Pseudocode:

```text
Input: leak matrix x_true, sensitivity matrix A, noise level

Step 1: Compute y_clean = x_true @ A.T.
Step 2: Compute per-measurement noise scale.
Step 3: Draw Gaussian noise.
Step 4: Return y_noisy and y_clean.
```

Why it works:

- The sensitivity matrix maps leak rate vectors into expected pressure deltas.
- Relative noise scales uncertainty with signal magnitude while avoiding exact zero scale.

### 7.6 LASSO Fitting Workflow

Pseudocode:

```text
Input: A, y_train

Step 1: Validate dimensions.
Step 2: Convert single scenario to batch shape if needed.
Step 3: Optionally normalize columns of A:
        scale_j = ||A[:, j]||_2
        A_scaled[:, j] = A[:, j] / scale_j
Step 4: Generate log-spaced lambda grid.
Step 5: For each lambda:
        a. Split sensor rows into deterministic CV folds.
        b. For each scenario and fold:
             i. Fit sklearn Lasso on training sensor rows.
             ii. Clip negative coefficients if non_negative is enabled.
             iii. Predict held-out sensor rows.
             iv. Record MSE.
        c. Average fold MSE.
Step 6: Select lambda with lowest average MSE.
Step 7: Store lambda_, lambdas_tested, cv_scores, and fit_info.
```

Prediction:

```text
Step 1: Scale A using fitted column scales.
Step 2: For each scenario:
        a. Fit sklearn Lasso with selected lambda.
        b. Unscale coefficients.
        c. Clip negative leaks to zero.
Step 3: Return leak predictions.
```

Why it works:

- L1 regularization tends to set many coefficients exactly to zero, which matches sparse leaks.
- Column normalization prevents high-sensitivity columns from being penalized unfairly relative to low-sensitivity columns.
- Row-wise CV estimates how well a lambda reconstructs held-out sensor observations.

### 7.7 Ridge Fitting Workflow

Pseudocode:

```text
Input: A, y_train

Step 1: Validate dimensions.
Step 2: Generate log-spaced lambda grid.
Step 3: For each lambda:
        a. Split sensor rows into deterministic CV folds.
        b. For each scenario and fold:
             i. Solve closed-form Ridge using training sensor rows.
             ii. Clip negative coefficients if enabled.
             iii. Predict held-out sensor rows.
             iv. Record MSE.
        c. Average fold MSE.
Step 4: Select lambda with lowest average MSE.
Step 5: Store lambda_ and cv_scores.
```

Closed-form prediction:

```text
ATA_reg = A.T @ A + lambda * I
x = pinv(ATA_reg) @ A.T @ y
x = max(x, 0)
```

Why it works:

- Ridge stabilizes inverse solutions when `A.T @ A` is ill-conditioned.
- The pseudoinverse avoids failure on singular or near-singular systems.
- Ridge does not impose sparsity; it is a useful baseline and often reconstructs measurements smoothly.

### 7.8 Candidate Refinement Workflow

The candidate-refinement workflow treats LASSO/Ridge as candidate generators
rather than final leak-location deciders.

Pseudocode:

```text
Input: A, validation measurements, test measurements, selected LASSO/Ridge predictions

Step 1: Select lambda using validation data.
Step 2: For each candidate_refine_k in the validation grid:
        a. Rank nodes by |x_pred|.
        b. Keep the top k candidate nodes.
        c. Test candidate singletons or pairs using:
             y ~= A[:, candidate_nodes] @ q
        d. Solve q by least squares on that fixed support.
        e. Reject supports that require negative leak rates when non-negativity is enabled.
        f. Select the candidate set with the lowest residual.
        g. Score support recovery on validation data.
Step 3: Choose k using validation only.
Step 4: Apply the selected k once to the held-out test set.
```

Important:

- This is a linear sensitivity residual refinement, not a fresh nonlinear
  hydraulic forward solve.
- `--candidate-refine-k-values` should be preferred over manually picking
  `--candidate-refine-k`, because it avoids choosing k from test performance.
- For multi-leak cases, report exact support accuracy and partial support
  accuracy rather than only top-k rankings.
- OLS can be included with `--include-ols`; it is a baseline, not the preferred
  sparse final model.

### 7.9 End-to-End Batch Leak Detection

Pseudocode:

```text
Input: network directory, experiment settings

Step 1: Optionally generate new network JSON files.
Step 2: Collect network JSON files.
Step 3: For each network:
        a. Load and validate connectivity.
        b. Run baseline hydraulic solve as a stability gate.
        c. Choose sensor nodes.
        d. Compute sensitivity matrix A.
        e. Generate train and test leak matrices.
        f. Generate noisy measurements.
        g. Fit LASSO and Ridge.
        h. Solve test measurements.
        i. Compute metrics.
        j. Save sensitivity heatmap, metric plot, and reconstruction plot.
Step 4: Write summary CSV.
Step 5: Save overall top-1 and NRMSE plots.
```

### 7.9 Controlled Classification Workflow

```text
Input: core nodal dataset, validation metric, preprocessing choice, refinement settings

Step 1: Load train/test scenario CSVs and sensor metadata.
Step 2: Reuse saved sensitivity_A.npy if the shape matches the sensor layout.
Step 3: Apply optional sensor-space preprocessing.
Step 4: Split training rows into validation and fitting subsets.
Step 5: Tune lambda and threshold values with classification metrics.
Step 6: Predict the test scenarios with LASSO, Ridge, and optional Elastic Net.
Step 7: Optionally refine top-k candidates by forward-model residual checks.
Step 8: Write lambda_selection.csv, classification_thresholds.csv, reconstruction_summary.csv, node_predictions.csv, and optional candidate_refinement.csv.
```

Why it works:

- The validation objective is aligned with localization quality rather than only pressure reconstruction.
- Demeaning suppresses the common-mode pressure drop that can dominate correlated sensitivity columns.
- Candidate refinement resolves ties and near-ties by checking which candidate set best fits the forward model.

---

## 8. Implementation Details

### 8.1 Dependencies

From `requirements.txt`:

- `numpy`: vectorized arrays and numerical operations.
- `scipy`: sparse matrices and nonlinear root solving.
- `networkx`: graph generation, connectivity checks, plotting layouts.
- `scikit-learn`: LASSO and optional Ridge regression.
- `pandas`: CSV scenario loading and experiment summaries.
- `matplotlib`: non-interactive plotting.
- `seaborn`, `notebook`, `ipython`: exploratory analysis support.

### 8.2 Numerical Stability

Implemented safeguards:

- Demand imbalance is absorbed at node `0`.
- Reference head is fixed at node `0`.
- Flow recovery clamps resistance denominator with `1e-12`.
- Head-loss derivative clamps very small flows with `1e-10`.
- Ridge uses `np.linalg.pinv` rather than direct inverse.
- LASSO column normalization reduces scale bias.
- Noise generation uses `max(abs(y_clean), 1e-10)` in batch pipelines.
- Baseline solve gates reject networks with non-convergence or residual above `1e-2` in batch experiments.

### 8.3 Performance Characteristics

Dominant costs:

- Forward solve: one nonlinear root solve per baseline or perturbed leak configuration.
- Sensitivity matrix: `num_nodes + 1` forward solves per sensor configuration.
- LASSO CV: `n_lambdas * num_scenarios * cv_folds` scikit-learn fits.
- Ridge CV: `n_lambdas * num_scenarios * cv_folds` closed-form solves on row subsets.

Scaling considerations:

- Sensitivity computation scales linearly with number of candidate leak nodes.
- Dense `B` is used in the solver even though the network stores sparse `B`; this is acceptable for small experiments but may become expensive for large networks.
- Inverse experiments are practical for small to moderate networks but not optimized for very large systems.

### 8.4 Design Patterns

- Abstract base class for inverse solvers.
- Thin CLI scripts over reusable modules.
- Repository-relative path helper to avoid absolute-path coupling.
- Deterministic experiments through `numpy.random.RandomState`.
- Cache-on-demand for sensitivity matrices via `DataManager`.
- Validation-driven tuning and candidate refinement remain layered on top of the same `A`/measurement contract.

### 8.5 Non-Negativity Handling

Both inverse solvers default to `non_negative=True`, but the constraint is applied after fitting:

```text
LASSO: x_hat = np.clip(x_hat, 0.0, None)
Ridge: x_hat = np.maximum(x_hat, 0.0)
```

This reflects the physical assumption that leaks are extra outflow. It is not a true constrained optimization solve.

---

## 9. Validation & Testing

### 9.1 Forward Model Tests

`forward-model-refined/tests/validate_final.py`

- Runs simple ring networks with 4, 6, and 8 nodes.
- Runs all bundled generated JSON networks.
- Reports convergence, iterations, residual, and continuity error.
- Computes a sensitivity matrix on one representative network.
- Compares linearized leak response `A @ leaks` against actual head delta.

`forward-model-refined/tests/test_suite.py`

- Smoke tests simple networks with and without leaks.
- Tests first few bundled JSON networks.
- Computes sensitivity matrix for selected sensors.
- Sweeps leak sizes to inspect convergence behavior.

`forward-model-refined/tests/test_detailed.py`

- Checks solver physics with balanced demands.
- Explicitly compares pipe head differences against Hazen-Williams head losses.
- Reports continuity error.
- Tests sensitivity matrix shape, norm, condition number, and linearity error.
- Runs robustness scenarios with different demand distributions.

`forward-model-refined/tests/example_forward_model.py`

- Builds a minimal 4-node network in code.
- Runs baseline and leak solves.
- Computes sensitivity matrix.
- Compares measured head delta to linearized prediction.
- Calls plotting helpers.

### 9.2 Inverse Model Tests

`inverse-model/tests/test_simple.py`

- Builds a 4-node ring network.
- Computes all-node sensitivity matrix.
- Generates 50 sparse leak scenarios.
- Adds 2 percent relative Gaussian noise.
- Uses 40 scenarios for training and 10 for testing.
- Fits LASSO and Ridge.
- Prints top-k, localization, L2, NRMSE, and sparsity metrics.

### 9.3 Experiment Scripts

`inverse-model/experiments/exp_baseline_comparison.py`

- Compares LASSO vs Ridge across one or more networks.
- Generates train/test leaks internally.
- Prints per-metric winner.

`inverse-model/experiments/exp_accuracy_sweep.py`

- Sweeps sensor counts and noise levels.
- Uses configurable lambda range, CV folds, train/test sizes, and leak rates.
- Writes `summary.csv`.
- Plots selected LASSO and Ridge metrics.

`scripts/compare_lasso_ridge_classification.py`

- Loads the controlled nodal dataset and selects lambda and threshold values from classification metrics.
- Optionally applies sensor-space demeaning and candidate refinement.
- Writes validation scores, classification thresholds, reconstruction summaries, and prediction tables.

`scripts/benchmarks/run_sensor_count_sweep.py`

- Regenerates controlled datasets across sensor counts.
- Reuses the comparison harness for each case.
- Aggregates top-1, top-3, NRMSE, and selected hyperparameters into one CSV.

### 9.4 Expected Validation Signals

Healthy runs should show:

- `converged=True` for connected, well-conditioned networks.
- Forward residual below solver tolerance, typically `1e-3` unless a script uses a looser stability gate.
- Continuity error near zero after accounting for demand balancing behavior.
- Sensitivity matrix shape equal to `(num_sensors, num_nodes)`.
- Lower linearization error for smaller leaks.
- LASSO predictions sparser than Ridge predictions in most settings.

---

## 10. Known Issues & Limitations

### 10.1 Forward Model

- The solver uses node `0` as both reference head and imbalance compensator. This is convenient but embeds a single-source assumption.
- Absolute heads are relative to node `0 = 0`; there is no reservoir/tank pressure boundary condition model beyond this reference.
- The current model does not include pumps, valves, tanks, time dynamics, pressure-dependent demands, or multiple fixed-head sources.
- Network connectivity is checked in runners and experiments, but not inside `HydraulicSolver`.
- The solver stores a dense incidence matrix internally, limiting scalability for large sparse networks.
- `max_iterations` and `relax` are accepted by `HydraulicSolver`, but the current SciPy root path primarily uses `maxfev`; `relax` is retained for compatibility and is not part of the current nonlinear update.

### 10.2 Sensitivity and Linearization

- `A` is local to the baseline operating point. Large leaks can violate the linear approximation.
- Finite-difference epsilon is fixed by caller defaults, typically `1e-4`; poor epsilon choices can cause truncation or numerical noise.
- `compute_A_cached()` does not implement actual cache reuse.
- The sensitivity matrix may be ill-conditioned, especially with few sensors or highly correlated network responses.

### 10.3 Inverse Solvers

- Non-negativity is applied by clipping after solve, not as a constrained optimization problem.
- LASSO uses scikit-learn `Lasso` without `positive=True`; negative coefficients can influence fit before clipping.
- Row-wise CV over sensors is a pragmatic heuristic, not a full held-out-scenario validation strategy.
- LASSO `alpha` is used as the project lambda, but scikit-learn's objective has its own scaling convention. Comparisons should be interpreted consistently within this codebase.
- Ridge closed-form solve uses pseudoinverse, which is robust but may hide severe identifiability issues.

### 10.4 Data and Experiments

- Synthetic leaks are sampled independently of realistic pressure-dependent hydraulic constraints.
- Scenario CSV generation can include scenarios with zero leaks, while batch inverse generation creates at least one leak.
- Some outputs are plots and CSVs without a formal result schema version.
- There is no package installation metadata or test runner configuration.
- The notebook is exploratory and not part of automated validation.
- The controlled nodal dataset path now stores `sensitivity_A.npy` and `metadata.json` so the comparison harness can reuse the generation-time linearization.
- The validation-based comparison path still depends on the linearized `A @ x` model, so large leaks can reduce refinement quality.

### 10.5 Code Quality / Production Readiness

- Tests are executable scripts rather than a formal pytest suite.
- There is limited exception taxonomy; scripts often print and skip failures.
- Plotting functions contain terminal text with encoding artifacts in some legacy strings.
- There is no CI/CD, logging framework, configuration management layer, or model registry.

---

## 11. Usage Guide

Sections 11.2-11.3 and the controlled commands in Sections 11.7-11.9 are
maintained regression workflows. Other commands in this historical appendix
describe the April implementation and may no longer exist. Use
`REPRODUCTION.md` for the authoritative current command set.

### 11.1 Install Dependencies

```bash
pip install -r requirements.txt
```

### 11.2 Run the Core Defensible Workflow

For the current project direction, this is the recommended starting command:

```bash
python scripts/run_defensible_inverse_workflow.py --nodes 40 --sensor-count 10 --leak-count 1 --noise-scale 0.001
```

It runs the core nodal-leak workflow:

- random sparse junction sensors,
- OLS baseline,
- validation-selected LASSO and Ridge,
- candidate refinement using validation-selected `k`,
- lambda sweep and L-curve plots,
- sensitivity correlation, rank, and singular-value diagnostics.

Main outputs:

```text
results/defensible_inverse_workflow/reconstruction_summary.csv
results/defensible_inverse_workflow/lambda_selection.csv
results/defensible_inverse_workflow/leak_reconstruction.png
results/defensible_inverse_workflow/l_curve_l2_solution_norm.png
results/defensible_inverse_workflow/sensitivity_diagnostics/sensitivity_correlation_summary.csv
results/defensible_inverse_workflow/sensitivity_diagnostics/sensitivity_singular_values.png
```

### 11.3 Run Multi-Network Rank Sweep

To estimate how many leak parameters are actually identifiable across many
40-node network topologies:

```bash
python scripts/benchmarks/run_rank_sweep_40node_networks.py --networks 20 --nodes 40 --sensor-counts 5,10,20,39 --sensor-preprocess demean
```

This reports hard rank and softer effective-parameter metrics:

```text
matrix_rank
nullity_candidate_space
numerical_rank_relative
entropy_effective_rank
stable_rank
participation_rank
energy_rank_95
mean/p95 sensitivity-column correlation
```

Main outputs:

```text
results/rank_sweep_40node_networks/rank_sweep_summary.csv
results/rank_sweep_40node_networks/rank_sweep_by_sensor_count.csv
results/rank_sweep_40node_networks/rank_sweep_singular_values.csv
results/rank_sweep_40node_networks/entropy_effective_rank_by_sensor_count.png
results/rank_sweep_40node_networks/singular_value_spectra.png
```

### 11.4 Generate a Network

Random connected network:

```bash
python scripts/network_generator.py --type random --nodes 15 --sources 2 --demand-nodes 10 --edges 24 --seed 42
```

If `--demand-type` is omitted, generated networks use random demand magnitudes by default.

Scale-free network:

```bash
python scripts/network_generator.py --type scale-free --nodes 20 --sources 3 --demand-nodes 12 --edges 35 --seed 42
```

Typical output:

```text
data/networks_generated/network_n{nodes}_e{edges}_{random}.json
```

### 11.5 Run the Forward Model

Historical only: the original `run_forward_model.py` is not part of the final
active tree. Use `scripts/run_canonical_benchmark.py` or the phase-specific
commands in `REPRODUCTION.md` for maintained runs.

Single network:

```bash
python run_forward_model.py --network data/networks_generated/network_n10_e10_42.json
```

With plots:

```bash
python run_forward_model.py --network data/networks_generated/network_n10_e10_42.json --plot
```

Batch:

```bash
python run_forward_model.py --batch data/networks_generated --plot
```

With explicit leaks:

```bash
python run_forward_model.py --network data/networks_generated/network_n10_e10_42.json --leak-nodes 2,5 --leak-rates 0.01,0.01
```

### 11.6 Generate Scenario CSVs

Historical only: the former forward-model scenario script is no longer an
active entry point. The maintained scenario generator is
`data/real_life_like/generate_scenario_from_real.py`.

```bash
python forward-model-refined/generate_scenarios.py \
  --network data/networks_generated/network_n10_e10_42.json \
  --output data/synthetic/network_n10 \
  --n-scenarios 200 \
  --n-train 150 \
  --n-val 25 \
  --n-test 25
```

Outputs:

```text
data/synthetic/network_n10/train.csv
data/synthetic/network_n10/val.csv
data/synthetic/network_n10/test.csv
```

### 11.7 Generate Controlled Nodal Datasets

```bash
python scripts/generate_core_dataset.py \
  --nodes 40 \
  --sensor-count 10 \
  --sensor-placement random \
  --leak-count 1 \
  --train-samples 150 \
  --test-samples 25
```

Outputs:

```text
data/core_nodal/network/network.json
data/core_nodal/scenario/train.csv
data/core_nodal/scenario/test.csv
data/core_nodal/scenario/sensitivity_A.npy
data/core_nodal/scenario/metadata.json
```

### 11.8 Run Validation-Based Comparison

```bash
python scripts/compare_lasso_ridge_classification.py \
  --network data/core_nodal/network/network.json \
  --scenario-dir data/core_nodal/scenario \
  --output-dir results/core_nodal_lasso_ridge \
  --lambda-selection-metric f1 \
  --sensor-preprocess demean \
  --candidate-refine-k 3 \
  --candidate-refine-leaks 1
```

Outputs:

```text
results/core_nodal_lasso_ridge/lambda_selection.csv
results/core_nodal_lasso_ridge/classification_thresholds.csv
results/core_nodal_lasso_ridge/reconstruction_summary.csv
results/core_nodal_lasso_ridge/node_predictions.csv
results/core_nodal_lasso_ridge/classification_metadata.json
```

### 11.9 Run Sensor Count Sweeps

```bash
python scripts/benchmarks/run_sensor_count_sweep.py \
  --sensor-counts 5,10,15,20,39 \
  --sensor-preprocess demean \
  --candidate-refine-k 3 \
  --candidate-refine-leaks 1
```

Outputs:

```text
results/sensor_count_sweep/sensor_count_sweep_summary.csv
```

### 11.10 Run End-to-End Leak Detection

Historical local-only workflow: the script is retained at
`misc/archive/run_leak_detection_batch.py`. Prefer the canonical benchmark and
diagnostic commands in `REPRODUCTION.md`.

```bash
python misc/archive/run_leak_detection_batch.py \
  --networks-dir data/networks_generated \
  --sensor-count 8 \
  --train-samples 160 \
  --test-samples 60 \
  --noise-level 0.02 \
  --output-dir results/leak_detection_run
```

Outputs:

```text
results/leak_detection_run/summary.csv
results/leak_detection_run/overall_top1_accuracy.png
results/leak_detection_run/overall_nrmse.png
results/leak_detection_run/<network>/sensitivity_heatmap.png
results/leak_detection_run/<network>/metrics_comparison.png
results/leak_detection_run/<network>/example_reconstruction.png
```

### 11.11 Run Baseline Comparison

```bash
python inverse-model/experiments/exp_baseline_comparison.py
```

Single network:

```bash
python inverse-model/experiments/exp_baseline_comparison.py --network data/networks_generated/network_n10_e10_42.json
```

### 11.12 Run Accuracy Sweep

```bash
python inverse-model/experiments/exp_accuracy_sweep.py \
  --networks-dir data/networks_generated \
  --sensor-counts 4,8,all \
  --noise-levels 0,0.01,0.02,0.05 \
  --output-dir results/accuracy_sweep
```

### 11.13 Run Single-Scenario Visualization

```bash
python scripts/archive/visualize_single_leak_results.py \
  --network data/core_nodal/network/network.json \
  --scenario-dir data/core_nodal/scenario \
  --sensor-preprocess demean \
  --candidate-refine-k 3 \
  --candidate-refine-leaks 1
```

This script uses the same preprocessing and candidate-refinement helpers as the validation-based comparison path and writes the same candidate-refinement diagnostics when enabled.

### 11.14 Run Validation Scripts

Forward final validation:

```bash
python forward-model-refined/tests/validate_final.py
```

Forward smoke suite:

```bash
python forward-model-refined/tests/test_suite.py
```

Detailed forward checks:

```bash
python forward-model-refined/tests/test_detailed.py
```

Inverse simple test:

```bash
python inverse-model/tests/test_simple.py
```

---

## 12. API Reference

### `WaterNetwork(nodes, edges, demands, params)`

Description: Graph-backed water network representation.

Inputs:

- `nodes`: node IDs.
- `edges`: edge pairs.
- `demands`: nodal demands.
- `params`: dict with `roughness`, `diameter`, `length`.

Outputs:

- Object with network attributes and sparse incidence matrix.

### `WaterNetwork.from_json(json_path) -> WaterNetwork`

Description: Load network from JSON using the project loader.

Inputs:

- `json_path`: network JSON path.

Outputs:

- `WaterNetwork`.

### `HeadLossModel.compute_resistance_coefficient(roughness, diameter, length) -> np.ndarray`

Description: Compute Hazen-Williams resistance coefficient.

Inputs:

- `roughness`: scalar or array.
- `diameter`: scalar or array in mm.
- `length`: scalar or array in m.

Outputs:

- Resistance coefficient array.

### `HeadLossModel.head_loss(q, r) -> np.ndarray`

Description: Compute signed head loss for pipe flows.

Inputs:

- `q`: flow rate.
- `r`: resistance coefficient.

Outputs:

- Head loss.

### `HydraulicSolver(network, max_iterations=200, tolerance=1e-3, relax=0.4)`

Description: Nonlinear hydraulic solver.

Inputs:

- `network`: `WaterNetwork`.
- `max_iterations`: compatibility/control parameter used to set SciPy max function evaluations.
- `tolerance`: residual threshold.
- `relax`: legacy compatibility parameter.

Outputs:

- Solver object.

### `HydraulicSolver.solve(demands, leaks=None) -> dict`

Description: Solve hydraulic heads and flows.

Inputs:

- `demands`: baseline nodal demands, shape `(num_nodes,)`.
- `leaks`: optional leak vector, shape `(num_nodes,)`.

Outputs:

- Dict with `heads`, `flows`, `converged`, `iterations`, `residual`, `residuals`.

### `SensitivityAnalyzer(solver, epsilon=1e-5)`

Description: Finite-difference sensitivity builder.

Inputs:

- `solver`: `HydraulicSolver`.
- `epsilon`: perturbation size.

Outputs:

- Analyzer object.

### `SensitivityAnalyzer.compute_A(demands, baseline_leaks=None, sensor_nodes=None) -> dict`

Description: Compute leak-to-head Jacobian.

Inputs:

- `demands`: nominal demand vector.
- `baseline_leaks`: optional baseline leak vector.
- `sensor_nodes`: optional sensor node indices.

Outputs:

- Dict with `A`, `sensor_nodes`, `baseline_heads`, `baseline_solution`, `epsilon`.

### `MeasurementModel(sensor_nodes, noise_std=0.0)`

Description: Pressure sensor measurement simulator.

Inputs:

- `sensor_nodes`: list of node indices.
- `noise_std`: absolute Gaussian noise standard deviation.

Outputs:

- Measurement model object.

### `MeasurementModel.measure(heads, seed=None) -> np.ndarray`

Description: Select sensor heads and add optional noise.

Inputs:

- `heads`: full head vector.
- `seed`: optional random seed.

Outputs:

- Measurement vector, shape `(num_sensors,)`.

### `LeakScenario(num_nodes, num_leaks=1, max_leak_rate=0.1, seed=None)`

Description: Sparse leak vector generator.

Inputs:

- `num_nodes`: number of network nodes.
- `num_leaks`: number of active leak locations.
- `max_leak_rate`: maximum sampled leak rate.
- `seed`: optional seed.

Outputs:

- Scenario generator object.

### `LeakScenario.generate(seed=None) -> np.ndarray`

Description: Generate one sparse leak vector.

Inputs:

- `seed`: optional override seed.

Outputs:

- Leak vector, shape `(num_nodes,)`.

### `load_network_from_json(json_path, roughness=130.0, diameter_mm=250.0) -> WaterNetwork`

Description: Load generated or legacy JSON network.

Inputs:

- `json_path`: file path.
- `roughness`: fallback roughness.
- `diameter_mm`: fallback diameter.

Outputs:

- `WaterNetwork`.

### `load_network_simple(num_nodes=4, num_edges=None, seed=None) -> WaterNetwork`

Description: Create a small ring network for tests.

Inputs:

- `num_nodes`: number of nodes.
- `num_edges`: optional edge limit.
- `seed`: optional seed.

Outputs:

- `WaterNetwork`.

### `InverseSolver.validate_inputs(A, y) -> None`

Description: Validate inverse matrix/measurement dimensions.

Inputs:

- `A`: sensitivity matrix, shape `(num_sensors, num_nodes)`.
- `y`: measurement vector or matrix.

Outputs:

- Raises `ValueError` on mismatch.

### `LassoSolver.fit(A, y_train, val_data=None) -> dict`

Description: Select LASSO lambda by row-wise CV.

Inputs:

- `A`: sensitivity matrix.
- `y_train`: training measurements.
- `val_data`: currently unused.

Outputs:

- Fit metadata including selected lambda.

### `LassoSolver.solve(A, y) -> np.ndarray`

Description: Predict leak vector using selected LASSO lambda.

Inputs:

- `A`: sensitivity matrix.
- `y`: measurement vector or matrix.

Outputs:

- Predicted leak vector(s).

### `LassoSolver.solve_with_lambda(A, y, lambda_) -> np.ndarray`

Description: Predict with explicit lambda.

Inputs:

- `A`: sensitivity matrix.
- `y`: measurement vector or matrix.
- `lambda_`: regularization parameter.

Outputs:

- Predicted leak vector(s).

### `RidgeSolver.fit(A, y_train, val_data=None) -> dict`

Description: Select Ridge lambda by row-wise CV.

Inputs:

- `A`: sensitivity matrix.
- `y_train`: training measurements.
- `val_data`: currently unused.

Outputs:

- Fit metadata including selected lambda.

### `RidgeSolver.solve(A, y) -> np.ndarray`

Description: Predict leak vector using selected Ridge lambda.

Inputs:

- `A`: sensitivity matrix.
- `y`: measurement vector or matrix.

Outputs:

- Predicted leak vector(s).

### `RidgeSolver.solve_closed_form(A, y, lambda_) -> np.ndarray`

Description: Static closed-form Ridge solve.

Inputs:

- `A`: sensitivity matrix.
- `y`: measurement vector or matrix.
- `lambda_`: regularization parameter.

Outputs:

- Predicted leak vector(s).

### `preprocess_sensor_space(A, *sensor_arrays, method="none") -> tuple[np.ndarray, ...]`

Description: Apply an optional shared sensor-space transform before inverse fitting.

Inputs:

- `A`: sensitivity matrix.
- `sensor_arrays`: measurement matrices such as train, validation, and test heads.
- `method`: `none` or `demean`.

Outputs:

- Tuple containing the transformed arrays.

### `refine_prediction_dict(A, y, predictions, k, leak_count=1, non_negative=True) -> tuple[dict[str, np.ndarray], list[CandidateTrial]]`

Description: Refine model predictions by re-testing the top-k candidate nodes against the forward model.

Inputs:

- `A`: sensitivity matrix.
- `y`: measurement matrix.
- `predictions`: dictionary of model score arrays.
- `k`: candidate count.
- `leak_count`: expected number of active leaks to test.

Outputs:

- Refined prediction dictionary and candidate-trial diagnostics.

### `LeakLocalizationMetrics.all_metrics(x_true, x_pred, A, y_true=None) -> dict`

Description: Compute standard inverse-model metrics.

Inputs:

- `x_true`: true leak vector(s).
- `x_pred`: predicted leak vector(s).
- `A`: sensitivity matrix.
- `y_true`: optional clean measurements.

Outputs:

- Dict with L2 error, localization error, top-k accuracy, sparsity, and NRMSE.

### `DataManager.get_measurements(split="train", noise_level=0.0, seed=None) -> tuple[np.ndarray, np.ndarray]`

Description: Load leaks for a split, compute linearized measurements, and add optional noise.

Inputs:

- `split`: `train`, `val`, or `test`.
- `noise_level`: relative Gaussian noise scale.
- `seed`: optional seed.

Outputs:

- `(y_measurements, x_true)`.

---

## 13. Directory Structure

Current maintained and evidence structure after the 2026-07-18 cleanup:

```text
P4P/
|-- README.md
|-- AGENTS.md
|-- pyproject.toml
|-- requirements*.txt
|-- scripts/
|   |-- project_paths.py
|   |-- network_generator.py
|   |-- research_pipeline/
|   |-- benchmarks/
|   |-- diagnostics/
|   |-- visual_reports/
|   `-- maintained run/build/validate entry points
|-- forward-model-refined/
|   |-- core/
|   |-- simulation/
|   `-- utils/
|-- inverse-model/
|   |-- analysis/
|   |-- experiments/
|   |-- metrics/
|   |-- notebooks/
|   `-- solvers/
|-- tests/
|-- docs/
|   |-- PROJECT_GUIDE.md
|   |-- REPRODUCTION.md
|   |-- RESEARCH_LOG.md
|   |-- COMPLETE_DOCUMENTATION.md
|   |-- VALIDATION_CONTRACTS.md
|   |-- REPOSITORY_MAINTENANCE.md
|   `-- archive/
|       |-- frozen_validation/ (tracked protocols, closeouts, freeze, schemas)
|       `-- other tracked historical evidence plus ignored local additions
|-- data/
|   |-- current/
|   |-- previous_generated/
|   `-- archive/
|-- results/
|   |-- current/
|   |-- next_phase/
|   |-- previous_generated/
|   `-- archive/
`-- archive/ (ignored local-only retired root files)
```

The only root files are repository control/orientation files and dependency
contracts that must stay at fixed paths. There are no active root-level Python
files. `scripts/` holds maintained commands and their shared support modules;
`forward-model-refined/` and `inverse-model/` hold implementation code;
`tests/` holds the maintained regression suite; `docs/` holds the canonical
guides, the combined validation map, maintenance instructions, and archived
research contracts; `data/` and `results/` separate active, previously
generated, and archival evidence.

The following tree is retained as the historical April implementation snapshot
described by the original body of this document. Its root paths are not the
current active layout:

```text
P4P/
├── COMPLETE_DOCUMENTATION.md
├── compare_lasso_ridge_classification.py
├── generate_core_dataset.py
├── network_generator.py
├── project_paths.py
├── requirements.txt
├── run_forward_model.py
├── run_leak_detection_batch.py
├── run_sensor_count_sweep.py
├── scripts/
│   └── visualize_single_leak_results.py
├── data/
│   └── synthetic/
│       └── smoke_n15/
│           └── A_matrix.npy
├── forward-model-refined/
│   ├── generate_scenarios.py
│   ├── core/
│   │   ├── __init__.py
│   │   ├── hydraulics.py
│   │   ├── network.py
│   │   ├── sensitivity.py
│   │   └── solver.py
│   ├── simulation/
│   │   ├── __init__.py
│   │   ├── measurement.py
│   │   └── scenarios.py
│   ├── tests/
│   │   ├── __init__.py
│   │   ├── example_forward_model.py
│   │   ├── test_detailed.py
│   │   ├── test_suite.py
│   │   └── validate_final.py
│   └── utils/
│       ├── __init__.py
│       ├── loaders.py
│       ├── metrics.py
│       └── plotting.py
├── inverse-model/
│   ├── __init__.py
│   ├── refinement.py
│   ├── data_loaders/
│   │   └── __init__.py
│   ├── experiments/
│   │   ├── exp_accuracy_sweep.py
│   │   └── exp_baseline_comparison.py
│   ├── metrics/
│   │   └── __init__.py
│   ├── notebooks/
│   │   └── phase2_exploration.ipynb
│   ├── solvers/
│   │   ├── __init__.py
│   │   ├── base.py
│   │   ├── lasso.py
│   │   └── ridge.py
│   └── tests/
│       ├── __init__.py
│       └── test_simple.py
├── plots/
└── results/
```

Historical folder-purpose notes:

- `forward-model-refined/core`: hydraulic physics, network representation, nonlinear solve, sensitivity analysis.
- `forward-model-refined/simulation`: synthetic measurement and leak scenario helpers.
- `forward-model-refined/utils`: JSON loading, plotting, and summary metrics.
- `forward-model-refined/tests`: executable validation scripts for forward model behavior.
- `inverse-model/solvers`: LASSO and Ridge inverse estimators.
- `inverse-model/metrics`: leak-localization evaluation metrics.
- `inverse-model/data_loaders`: scenario CSV loading and sensitivity matrix caching.
- `inverse-model/experiments`: benchmark and sweep scripts.
- `data`: generated or cached input data.
- `plots`: generated visualization outputs.
- `results`: experiment summaries and plots.

---

## 14. Future Work / Next Steps

### Hydraulic Model Improvements

- Add support for fixed-head reservoirs, pumps, valves, tanks, and multiple sources.
- Preserve sparse linear algebra in the solver for larger networks.
- Add explicit pressure units and boundary-condition documentation.
- Expose solver diagnostics from SciPy root more directly.
- Add configurable source/compensation node instead of hardcoding node `0`.

### Sensitivity and Inverse Modeling

- Implement true constrained non-negative LASSO/Ridge or use `positive=True` where appropriate.
- Add nonlinear inverse refinement after the linearized estimate.
- Add adaptive finite-difference epsilon selection.
- Cache sensitivity matrices with metadata including network hash, sensors, demands, epsilon, and solver version.
- Add sensor placement optimization.
- Add confidence scores or uncertainty intervals for predicted leak locations.

### Data and Experimentation

- Convert script-style tests to pytest with assertions and fixtures.
- Add reproducible benchmark datasets and expected metric thresholds.
- Version scenario CSV schema and result summary schema.
- Add train/validation/test split objects instead of ad hoc CSV slicing.
- Expand experiments to larger and more realistic network topologies.

### Production Engineering

- Package the project as an installable Python package.
- Replace `sys.path` manipulation with package imports.
- Add structured logging.
- Add configuration files for experiments.
- Add CI checks for linting, formatting, tests, and documentation freshness.
- Add type checking with `mypy` or `pyright`.
- Add API or CLI entry points for common workflows.

### Visualization and UX

- Add standardized report generation for experiment runs.
- Add interactive plots for network topology and leak predictions.
- Add a dashboard or notebook template for comparing networks, sensors, and solvers.

### Key Design Decisions to Preserve

- Keep forward physics independent from inverse solvers.
- Keep sensitivity matrix as the explicit contract between phases.
- Keep network generation reproducible through seeds.
- Keep LASSO and Ridge side by side for sparse-vs-smooth comparison.
- Keep metrics focused on both localization quality and measurement reconstruction.
