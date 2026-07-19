# Phase 4 Protocol — Graph-Structured Inverse Method

**Protocol ID:** `graph_structured_inverse_v1`  
**Status:** preregistered before implementation or Phase 4 result inspection  
**Frozen parent commit:** `c9320bd6a15d17dca6d21f505f8db74ae90aa6a6`  
**Frozen date:** 2026-07-13  
**Output boundary:** `results/next_phase/graph_structured_inverse_v1/`

## Scientific question

Can an explicit pipe-network topology penalty improve leak localisation under
the grouped calibration/test protocol, and when does it instead oversmooth or
spread estimated leak mass?

The phase tests one formal structured objective. It does not authorize new
hydraulic generation, test-label tuning, retrospective baseline selection, or a
field-readiness claim.

## Frozen evidence boundary

The primary evidence is the complete successful subset of Phase 3:

- source package: `results/next_phase/cross_seed_generalisation_v1/`;
- dataset-manifest SHA-256:
  `7cc0edc8d7c2d1061d248eefa651636a577bae3a4954777d1bc9738d13ea6cd1`;
- scenario-manifest SHA-256:
  `81dbb19ccff7a3f3e63d777cb15ade99a7d14ba89143e7d2d5c8d9df8780f2d3`;
- 40 generated sensor configurations from 12 networks;
- sizes n45, n60, and n75 only;
- five independent seed clusters, with structurally missing configurations
  retained in the Phase 3 25-network denominator;
- 520 calibration and 480 untouched two-leak test scenarios;
- clean and frozen scenario-noisy measurement modes.

Every method uses identical matrices, measurements, sensor placements, truth,
candidate tables, roles, and failure handling. Phase 3 n100/n150 failures are
not regenerated, substituted, or presented as Phase 4 inverse evidence.

## Mathematical contract

For each measurement matrix `A` with `m` rows and `p` active columns, define

```text
s_A = ||A||_F / sqrt(m p)
A_s = A / (sqrt(m) s_A)
y_s = y / (sqrt(m) s_A)
```

The primary graph-structured estimate is

```text
minimise  ||A_s x - y_s||²₂ + lambda ||x||²₂ + gamma xᵀ L_s x
subject to x >= 0.
```

`s_A` must be finite and strictly positive. Scaling is computed from calibration-
independent matrix metadata and applied identically to calibration and test.

### Laplacian

- Type: unweighted combinatorial Laplacian of the physical pipe graph.
- Parallel pipes collapse to one undirected adjacency; self-loops are ignored.
- Source node 0 is removed from the inverse space and graph before construction.
- Edge length, diameter, material, sensitivity correlation, leak labels, and
  sensor locations do not weight the primary Laplacian.
- `L_s = L / rho(L)`, where `rho(L)` is its largest eigenvalue. A zero spectral
  radius is a declared construction failure, not silently replaced.
- The square-root factor is formed by symmetric eigendecomposition with
  eigenvalues below `1e-12 * max_eigenvalue` clipped to zero.

### Inverse spaces

1. **All-node primary:** every non-source node is a variable.
2. **Candidate-restricted secondary:** only the frozen generated leak candidates
   are variables. The objective is the all-node vector with excluded nodes fixed
   to zero, implemented by the corresponding principal submatrix of `L_s`.

The candidate construction therefore includes boundary penalties to excluded
neighbours. It is not described as an induced candidate graph or a deployable
candidate-discovery method.

## Solver contract

The graph objective is solved as bounded linear least squares on

```text
[A_s; sqrt(lambda) I; sqrt(gamma) L_s^(1/2)] x
  ~= [y_s; 0; 0],   x >= 0.
```

- backend: `scipy.optimize.lsq_linear`;
- method: `trf`;
- inner least-squares solver: `exact`;
- tolerance: `1e-10`;
- maximum iterations: 1,000;
- lower/upper bounds: 0 and positive infinity;
- returned solutions are checked for finiteness and minimum coefficient
  `>= -1e-12`, then numerical negatives no smaller than that are clipped to zero;
- unsuccessful, nonfinite, or constraint-violating solves remain explicit
  failures in their method denominator.

No warm-start, retry, alternative backend, or parameter-specific tolerance is
permitted in the primary experiment.

## Parameter grids and selection

Lambda grid:

```text
0, 1e-12, 3.1622776602e-11, 1e-9, 3.1622776602e-8,
1e-6, 3.1622776602e-5, 1e-3, 3.1622776602e-2, 1
```

Gamma uses the identical ten-value grid. The graph method excludes the
`gamma=0` row from its method label because that row is Positive Ridge and is
retained once as a comparator. Thus, 90 graph `(lambda, gamma>0)` combinations
are evaluated per calibration group.

Parameters are selected independently for dataset, inverse space, measurement
mode, and leak-count view using calibration labels only. The order is:

1. minimise mean Top-1 graph distance;
2. maximise within-2-hop Top-1 success;
3. maximise complete-support Top-5 recovery;
4. minimise mean residual norm on the original unscaled system;
5. minimise mean effective support size;
6. smaller gamma, then smaller lambda.

The selected row and its hash are persisted before test files are read. There is
no test-best parameter row in the primary table. Oracle grids, if computed, are
stored separately with `is_deployable=false`.

## Baseline comparators

The controlled primary table contains:

- unconstrained Ridge, using the same scaled data and lambda grid;
- NNLS (`lambda=gamma=0`, true non-negativity);
- Positive Ridge (`gamma=0`, true non-negativity) using the same solver and
  lambda grid;
- Graph Positive Ridge (`gamma>0`, true non-negativity).

Ridge and Positive Ridge lambda selection uses the identical calibration order
above. Post-hoc clipped Ridge is prohibited. Existing regional/effective-network
results are not mixed into the primary comparison because they were produced on
different datasets. A Phase 4 regional row may be included only if it is rerun
from the identical selected baseline, scenarios, spaces, and failure rules; it
must remain separately labelled as candidate refinement rather than a
graph-penalised objective.

## One-leak and two-leak views

Two-leak Phase 3 scenarios are primary. A frozen one-leak diagnostic is derived
without new hydraulics:

- each original scenario yields two component cases, ordered by ascending true
  node ID;
- clean response is `A x_component`;
- scenario-noisy response adds the exact original scenario noise vector
  `y_two_noisy - y_two_clean` to the component clean response;
- calibration/test role, group, seed, and measurement mode remain inherited;
- the two components remain in the same parent scenario group for aggregation
  and resampling.

This isolates leak-count interaction while preserving the recorded noise draw.
It is a derived linear diagnostic, not an independently simulated hydraulic case.

## Model-mismatch diagnostic

The Phase 1E canonical local-versus-EPANET single-leak package is the only
external-engine diagnostic. It remains separate from the Phase 3 primary table.
If used, the 44 non-source nodes are split deterministically by ascending node
ID: odd positions calibrate on local-matrix self-responses, even positions test
on EPANET observations using the local matrix. No EPANET test label may change
the selected parameters. Results are labelled external-engine diagnostic and
retain the Phase 1 zero-elevation, steady-state, single-leak boundary.

## Metrics

Localisation and fit are always reported together:

- mean and median Top-1 graph distance;
- within-1-hop and within-2-hop Top-1 success;
- complete-support Top-1, Top-3, and Top-5 recovery;
- original-system residual norm and relative residual;
- solution L1 and L2 norms;
- nonzero count at `1e-8`;
- effective support size `(||x||_1 / ||x||_2)^2`, zero when `x=0`;
- normalised positive-mass entropy;
- estimated mass within zero, one, and two hops of any true node;
- graph roughness `x^T L_s x`;
- solve status, iteration count when available, and wall time.

Oversmoothing is not inferred from gamma alone. It is reported when localisation
worsens alongside increased effective support or entropy, reduced exact-node
mass, or visibly diffuse topology maps. Configurations where the graph method
hurts remain in paired tables.

## Aggregation and uncertainty

- Report scenario-level paired rows and dataset/seed summaries.
- The seed is the primary uncertainty cluster; both one-leak components of a
  parent scenario travel together.
- Pooled estimates equal-weight seed estimates.
- Confidence intervals use 5,000 deterministic percentile bootstrap resamples
  of complete seeds.
- Report between-seed variance, direction consistency, paired wins/ties/losses,
  calibration feasibility, failures, and missing families.
- No pooled mean may replace the seed-level display.

## Computational budget

- 90 graph combinations plus ten lambda rows for each regularised comparator
  per calibration group;
- 40 datasets, two spaces, two measurement modes, and two leak-count views;
- test evaluation only at frozen selected parameters;
- maximum primary wall-clock budget: four hours on the project workstation;
- maximum retained calibration-grid rows: 640,000 scenario-parameter summaries;
- intermediate coefficient vectors may remain temporary; selected test vectors
  and aggregate diagnostics are retained.

If the budget is exceeded, the phase stops with a documented no-go. The grid,
dataset subset, or thresholds are not reduced after observing results.

## Completion and no-go gates

Phase 4 is complete, regardless of performance direction, when:

1. small-graph analytic and equivalence tests pass;
2. every expected calibration combination has a success or explicit failure;
3. selections are written and hashed before test access;
4. untouched test and separate oracle/diagnostic rows are complete;
5. residual, localisation, spread, failure, and runtime metrics are paired;
6. seed-level and clustered summaries are produced;
7. publication figures include performance, lambda-gamma interaction,
   oversmoothing, runtime, and representative topology maps;
8. the complete workflow reproduces in a fresh temporary directory.

A no-go is required if the solver contract is numerically invalid, calibration
cannot select parameters, the computational budget is exceeded, or output
invariants fail. Worse graph performance is a valid completed scientific result,
not a reason to tune the protocol.

## Output inventory

Permanent output is limited to
`results/next_phase/graph_structured_inverse_v1/`:

1. protocol and source snapshots;
2. inherited dataset/scenario manifest with Phase 3 failure boundary;
3. Laplacian manifest and construction diagnostics;
4. calibration-grid summary and frozen selection snapshot;
5. untouched test results and separate oracle diagnostics;
6. one-leak derived diagnostic results;
7. external-engine diagnostic if compatible;
8. paired, seed-level, pooled, oversmoothing, failure, and runtime summaries;
9. figures in PNG, PDF, and SVG plus a figure guide;
10. reproduction audit and `PHASE4_READOUT.md`.

No file under `data/current/`, `results/current/`, or any Phase 0–3 evidence
package may be overwritten.

## Claim boundary

The primary claim is limited to graph-regularised linear inversion on successful
Phase 3 synthetic n45–n75 networks with frozen clean/scenario-noisy measurements.
The experiment does not establish n100/n150 performance, nonlinear hydraulic
validity, pressure-dependent leakage, field/SCADA transfer, operational
thresholds, or readiness for deployment.
