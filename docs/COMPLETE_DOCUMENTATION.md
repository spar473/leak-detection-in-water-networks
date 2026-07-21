# P4P Water Leak Detection System: Complete Documentation

> **Retention and scope note (2026-07-18):** This is the intentionally
> comprehensive reference retained at the user's request. Its detailed body
> records the early April 2026 implementation and public script surface, so
> some paths and maturity statements are historical rather than current. For
> the evidence current through the numerically verified topology-prior
> replication, start with `PROJECT_GUIDE.md`; for
> supported commands use `REPRODUCTION.md`; for dated decisions and failed
> approaches use `RESEARCH_LOG.md`; for the combined validation map use
> `VALIDATION_CONTRACTS.md`. The shorter guides may duplicate this file by
> design. The July 2 long-form branch snapshot remains separately preserved
> at `archive/COMPLETE_DOCUMENTATION.md` because it contains a different audit
> of the later map-backed pipeline.

## Current research update

Since the implementation snapshot below, the repository has added a grouped
calibration/test protocol, independent EPANET equation and sensitivity checks,
a controlled hydraulic numerical-stability study, cross-seed generalisation,
and a preregistered Graph Positive Ridge comparison followed by a formal
numerical audit and frozen replication. Phase 4's bounded-solver conclusions
were numerically invalidated on 2026-07-18. The supported headline conclusion
remains bounded:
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
| `generate_core_dataset.py` | ignored local `archive/generate_core_dataset.py` | Historical April controlled-nodal generator; current work uses `scripts/generate_realistic_map_network.py` plus the scenario generator |
| `compare_lasso_ridge_classification.py` | ignored local `archive/compare_lasso_ridge_classification.py` | Historical validation/classification harness; current maintained comparisons use canonical benchmark and research-analysis entry points |
| `run_sensor_count_sweep.py` | ignored local `archive/run_sensor_count_sweep.py` | Historical sweep wrapper; current sensor-density work uses `scripts/benchmarks/run_sensor_density_full_scenario_grid.py` |
| `analyze_sensitivity_correlation.py` | ignored local `archive/analyze_sensitivity_correlation.py` | Superseded by ambiguity and research-analysis modules |
| `plot_lambda_sweep.py` | ignored local `archive/plot_lambda_sweep.py` | Superseded by `scripts/run_research_analysis_suite.py` |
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

**Project**: Physics-based water distribution network simulation and inverse leak localization

**Component**: Forward hydraulic model, sensitivity analysis, synthetic data generation, and inverse ML pipeline

**Date**: 2026-04-30

**Status**: In Progress - core workflows are implemented and testable, but the system remains research/prototype grade because validation is script-based, numerical assumptions are simplified, and production packaging is not yet present.

---

## Table of Contents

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

The inverse problem is ill-conditioned when there are fewer sensors than possible leak locations or when sensitivity columns are correlated. The project uses two regularized solvers.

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

- The solvers generate a log-spaced lambda grid.
- Default range is typically `(1e-4, 1e-1)`.
- `n_lambdas` defaults to `25` in solvers.
- Cross-validation is row-wise over sensor equations.
- The best lambda is stored as `lambda_`.

### 3.7 Recent Workflow Updates

The newer core modelling workflow adds a controlled direct-nodal dataset path and stronger inverse-model selection logic.

Historical direct nodal dataset generation:

- Local `archive/generate_core_dataset.py` builds a network, computes a generation-time sensitivity matrix, samples sparse direct leak vectors, and writes train/test CSVs.
- Leaks are direct nodal outflows rather than pipe events mapped back onto nodes.
- The measurement relation is recorded as pressure residuals with `head_noisy ~= A @ leak + noise`.
- The generated sensitivity matrix is saved as `sensitivity_A.npy` and `sensitivity_A.csv` alongside `metadata.json` and `baseline_heads.csv`.

Sensor-space preprocessing and refinement:

- `inverse-model/refinement.py` provides `preprocess_sensor_space(..., method="demean")`, `refine_prediction_dict(...)`, and CSV-friendly candidate trial summaries.
- Demeaning removes the common pressure-drop mode by centering each sensor sample and each sensitivity column.
- Candidate refinement treats LASSO, Ridge, or Elastic Net as candidate generators, then re-tests the top-ranked nodes with direct forward-model consistency checks.
- Single-leak refinement uses a scalar least-squares estimate; multi-leak refinement uses a small active-set NNLS search when non-negative refinement is enabled.

Validation-based selection and sweeps:

- Local `archive/compare_lasso_ridge_classification.py` selects lambda and threshold values using validation classification metrics rather than reconstruction error alone.
- Supported selection metrics are `f1`, `expected_cost`, `recall`, `precision`, `top1`, and `top3`.
- Local `archive/run_sensor_count_sweep.py` regenerates controlled datasets for multiple sensor counts and aggregates top-1, top-3, NRMSE, selected lambda, and refinement settings.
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

### Local `archive/generate_core_dataset.py` - Historical Controlled Nodal Dataset Generation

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

### Local `archive/compare_lasso_ridge_classification.py` - Historical Validation-Based Model Comparison

**Responsibility**: Compares inverse models using leak-localization classification metrics instead of reconstruction-only tuning.

**Key Functions**:

- `run(args: argparse.Namespace) -> None`
  - Loads train/test CSVs, optionally reuses `sensitivity_A.npy`, applies sensor preprocessing, selects lambda/threshold values from validation metrics, optionally refines predictions, and writes summary CSVs.
- `predict_with_validation(A, x_validation, y_validation, y_test, args) -> tuple[dict[str, np.ndarray], dict[str, dict], pd.DataFrame]`
  - Tunes LASSO, Ridge, and optional Elastic Net by classification metrics.

### Local `archive/run_sensor_count_sweep.py` - Historical Sensor Sweep Orchestration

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

### 7.8 End-to-End Batch Leak Detection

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

Local `archive/compare_lasso_ridge_classification.py` (historical)

- Loads the controlled nodal dataset and selects lambda and threshold values from classification metrics.
- Optionally applies sensor-space demeaning and candidate refinement.
- Writes validation scores, classification thresholds, reconstruction summaries, and prediction tables.

Local `archive/run_sensor_count_sweep.py` (historical)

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

The commands in Sections 11.2 and 11.5-11.11 describe the April workflow and
are retained as implementation history. Where a script is under an ignored
`archive/` directory, it is available only in this local checkout and is not a
supported command for a fresh clone. Use `REPRODUCTION.md` for the authoritative
current command set.

### 11.1 Install Dependencies

```bash
pip install -r requirements.txt
```

### 11.2 Generate a Network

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

### 11.3 Run the Forward Model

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

### 11.4 Generate Scenario CSVs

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

### 11.5 Generate Controlled Nodal Datasets

```bash
python archive/generate_core_dataset.py \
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

### 11.6 Run Validation-Based Comparison

```bash
python archive/compare_lasso_ridge_classification.py \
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

### 11.7 Run Sensor Count Sweeps

```bash
python archive/run_sensor_count_sweep.py \
  --sensor-counts 5,10,15,20,40 \
  --sensor-preprocess demean \
  --candidate-refine-k 3 \
  --candidate-refine-leaks 1
```

Outputs:

```text
results/sensor_count_sweep/sensor_count_sweep_summary.csv
```

### 11.8 Run End-to-End Leak Detection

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

### 11.9 Run Baseline Comparison

```bash
python inverse-model/experiments/exp_baseline_comparison.py
```

Single network:

```bash
python inverse-model/experiments/exp_baseline_comparison.py --network data/networks_generated/network_n10_e10_42.json
```

### 11.10 Run Accuracy Sweep

```bash
python inverse-model/experiments/exp_accuracy_sweep.py \
  --networks-dir data/networks_generated \
  --sensor-counts 4,8,all \
  --noise-levels 0,0.01,0.02,0.05 \
  --output-dir results/accuracy_sweep
```

### 11.11 Run Single-Scenario Visualization

```bash
python scripts/archive/visualize_single_leak_results.py \
  --network data/core_nodal/network/network.json \
  --scenario-dir data/core_nodal/scenario \
  --sensor-preprocess demean \
  --candidate-refine-k 3 \
  --candidate-refine-leaks 1
```

This script uses the same preprocessing and candidate-refinement helpers as the validation-based comparison path and writes the same candidate-refinement diagnostics when enabled.

### 11.12 Run Validation Scripts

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
