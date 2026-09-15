# Regression Work Overview

> Historical integration snapshot: the branch/commit and results below describe
> 2026-07-22. For the integrated `s2-research-final` tree and the completed
> 2026-09-12 representation follow-up, use `PROJECT_GUIDE.md`, `REPRODUCTION.md`,
> and `RESEARCH_LOG.md`. This dated overview does not supersede later numerical
> corrections or claim that every current test passes.

**Branch:** `Regression`  
**Document date:** 2026-07-22  
**Integration commit:** `8b835d81b73af52f92dcc2f060e26559f26b2a80`  
**CI evidence fix:** `53b93a03eec22f4837147c5711ab691ab179fdf8`

This document consolidates the regression-related work in the P4P water-leak
localisation project. Here, **regression** has two connected meanings:

1. the inverse-regression methods used to estimate nodal leak rates from
   pressure/head residuals; and
2. the scientific and software regression controls used to prevent previously
   validated behaviour, evidence, schemas, and conclusions from silently
   changing.

This is an orientation and handover document. Exact numerical authority remains
with the frozen protocols, manifests, row-level evidence, and closeouts indexed
by `docs/VALIDATION_CONTRACTS.md` and the relevant result-package indexes.

## 1. Outcome of the Regression branch

The branch combines the best maintained regression work from `Cleaned` and
`kevin-test` into one base:

| Source | Important content retained |
| --- | --- |
| `Cleaned` | Controlled direct-nodal generation; scenario-level validation; unconstrained OLS; validation-selected LASSO/Ridge; fixed-support NNLS refinement; lambda/L-curve reports; sensor/rank/correlation diagnostics; focused regression tests. |
| `kevin-test` | Canonical forward/inverse implementation; current datasets; Phase 0-4 protocols and evidence; corrected topology-prior replication; EPANET closure workstreams; test suite; repository maintenance and documentation structure. |
| `Regression` integration | Moved useful experimental entry points under `scripts/`; resolved documentation histories; preserved frozen evidence; kept the repository root free of Python source; added clean CI handling for Git LFS and optional EPANET v1 evidence. |

The merge is a real two-parent merge: `Cleaned` at `bd946c7` and `kevin-test`
at `901bb41` are both ancestors of `8b835d8`.

## 2. Regression problem and modelling contract

The linear inverse model is:

```text
y = A @ x + e
```

where:

- `x` is the nodal leak-rate vector;
- `A` is the finite-difference leak-to-sensor sensitivity matrix;
- `y` is the measured or simulated pressure/head residual at the sensors; and
- `e` represents measurement noise and model mismatch.

For batched scenarios the implementation commonly uses:

```text
y = x @ A.T + noise
```

The inverse problem is usually underdetermined because the number of sensors is
smaller than the number of candidate leak nodes. Sensitivity columns can also
be almost collinear, so different leak locations can create nearly identical
sensor responses. A small residual is therefore not sufficient evidence of
correct localisation.

The maintained forward-model boundary is deliberately limited:

- steady-state, demand-driven Hazen-Williams hydraulics;
- one fixed source/reference at node `0`;
- balanced synthetic nodal demands and non-negative leak withdrawals;
- finite-difference sensitivities around one baseline operating point;
- no pumps, controls, transients, pressure-dependent demands, calibrated field
  elevations, or operational SCADA model.

The repository is a reproducible synthetic research prototype, not a field-
validated detector.

## 3. Inverse-regression methods implemented

| Method | Role and current interpretation |
| --- | --- |
| OLS / pseudoinverse | Unregularised diagnostic baseline. It intentionally remains unconstrained in the controlled workflow so instability and non-uniqueness are visible. |
| Ridge | Smooth L2-regularised baseline. It distributes mass across correlated candidates and is useful for stable ranking and candidate generation. |
| LASSO | Sparse L1-regularised estimator. It matches the sparse-leak assumption but can select one arbitrary member of a highly correlated sensitivity family. |
| Elastic Net | Optional L1/L2 compromise used in controlled comparisons and research-pipeline baselines. |
| NNLS | True non-negative least-squares solve for physically compatible leak withdrawals. Used directly and for fixed-support refinement. |
| Positive Ridge / Positive Elastic Net | Regularised objectives with genuine non-negativity constraints, kept distinct from post-hoc clipping. |
| TSVD | Truncated-SVD diagnostic for ill-conditioned and low-rank sensitivity systems. |
| Regional/effective-network refinement | Reduces the candidate set using graph or inferred regional structure; can lower inspection burden but can also exclude the correct family. |
| Nonlinear hydraulic shortlist refinement | Re-evaluates a short candidate list with the nonlinear forward model. It is a separate synthetic research track rather than part of the frozen linear evidence chain. |
| Graph Positive Ridge | Historical graph-Laplacian regularisation method from Phase 4. Its original bounded-solver evidence was later numerically invalidated; only the corrected replication is authoritative. |
| Stacked reranker | Experimental ML/reranking track retained separately from the frozen Phase 0-4 linear claims. |

Solver metadata now records the objective, regularisation value, constraint
mode, backend status, residual diagnostics, and whether non-negativity is a true
constraint or post-processing. This prevents clipped OLS/Ridge/LASSO results
from being described as constrained optimisation.

## 4. Controlled defensible regression workflow

The maintained end-to-end entry point is:

```bash
python scripts/run_defensible_inverse_workflow.py \
  --nodes 40 \
  --sensor-count 10 \
  --leak-count 1 \
  --noise-scale 0.001 \
  --data-root <new-controlled-data-output> \
  --results-root <new-controlled-results-output>
```

Always use new output directories. The workflow performs the following steps.

### 4.1 Controlled dataset generation

`scripts/generate_core_dataset.py`:

- generates a connected synthetic network;
- balances demand through source node `0`;
- chooses random or even sensor placement while excluding the source by
  default;
- computes the sensitivity matrix at generation time;
- validates finite values, convergence, column scales, and extreme-column
  ratios;
- samples sparse direct nodal leak vectors;
- creates clean and noisy sensor observations; and
- writes network, scenario, sensor, baseline, matrix, and metadata files.

Zero requested noise is exactly zero. Sensors and leak candidates exclude node
`0` unless a named diagnostic explicitly opts in.

### 4.2 Scenario-level selection

`scripts/compare_lasso_ridge_classification.py` uses complete held-out scenarios
for model selection. It does not tune on individual sensor rows or on the final
test outcomes.

The comparison:

- reports unconstrained OLS alongside LASSO and Ridge;
- optionally includes Elastic Net;
- applies `none` or `demean` sensor-space preprocessing;
- evaluates a log-spaced regularisation grid;
- selects by F1, expected cost, recall, precision, Top-1, or Top-3;
- selects classification thresholds on validation scenarios;
- selects candidate-refinement shortlist size on validation scenarios; and
- evaluates the frozen selections on the final test scenarios.

Demeaning removes the common sensor-pressure mode by centring each sensitivity
column and measurement vector across sensors.

### 4.3 Candidate refinement

LASSO, Ridge, or Elastic Net predictions can be treated as candidate generators.
The top `k` nodes are re-tested using direct residual consistency:

- single-leak refinement fits a scalar coefficient;
- multi-leak refinement evaluates candidate combinations; and
- non-negative refinement uses a true small NNLS/active-set solve.

The shortlist size is selected by validation exact-support, partial-support, or
NRMSE criteria. Refinement cannot recover a true leak excluded from the
shortlist, so candidate coverage and inspection burden are always reported.

### 4.4 Controlled workflow outputs

The workflow produces, as applicable:

| Artifact | Purpose |
| --- | --- |
| `lambda_selection.csv` | Per-model regularisation grid, localisation scores, residual norm, solution norms, and sparsity. |
| `classification_thresholds.csv` | Threshold trade-offs and confusion counts. |
| `reconstruction_summary.csv` | Test-set method comparison. |
| `node_predictions.csv` | Scenario/node-level prediction ledger. |
| `candidate_refinement.csv` | Candidate combinations, fitted rates, and residuals. |
| `candidate_refinement_selection.csv` | Validation-selected shortlist policy. |
| `classification_metadata.json` | Split, sensor, selection, and model metadata. |
| `workflow_summary.json` | End-to-end configuration and output locations. |
| `leak_reconstruction.png` | Example truth-versus-estimate view. |
| `classification_threshold_tradeoff.png` | Precision/recall/error trade-off. |
| `best_threshold_confusion.png` | Selected confusion matrices. |
| `lambda_sweep_*.png` | Lambda-selection and L-curve views. |
| `sensitivity_diagnostics/` | Rank, singular-value, condition, and correlation diagnostics. |

## 5. Sensor, rank, and ambiguity studies

### Sensor-count localisation sweep

`scripts/benchmarks/run_sensor_count_sweep.py` regenerates controlled data and
repeats the method comparison across sensor counts. It records sensor placement,
sensor IDs, preprocessing, Top-k localisation, NRMSE, selected regularisation,
and refinement policy in `sensor_count_sweep_summary.csv`.

### Multi-network identifiability sweep

`scripts/benchmarks/run_rank_sweep_40node_networks.py` measures how many
independent leak-response directions the sensor system can actually resolve.
It reports:

- matrix rank and candidate-space nullity;
- relative numerical rank;
- entropy, stable, and participation effective rank;
- 90%, 95%, and 99% energy ranks;
- non-zero-spectrum condition number; and
- sensitivity-column correlation statistics.

This prevents sensor count or hard rank from being mistaken for the number of
reliably identifiable leak parameters.

```bash
python scripts/benchmarks/run_rank_sweep_40node_networks.py \
  --networks 20 \
  --nodes 40 \
  --sensor-counts 5,10,20,39 \
  --sensor-preprocess demean \
  --output-dir <new-rank-sweep-output>
```

### Correlation diagnostics

- `scripts/diagnostics/analyze_sensitivity_correlation.py` measures sensitivity
  geometry and identifiability for one controlled dataset.
- `scripts/diagnostics/analyze_ridge_lasso_correlation_hypothesis.py` checks
  whether wrong sparse selections remain inside highly correlated sensitivity
  neighbourhoods.
- `scripts/diagnostics/analyze_ols_instability.py` demonstrates that low
  residual and correct localisation are different properties.
- `scripts/diagnostics/analyze_ambiguity_families.py` groups nodes whose sensor
  signatures are practically interchangeable.

In retained 10-sensor controlled case studies, Ridge kept broader effective
support and better Top-10 containment, while many incorrect LASSO Top-1 choices
belonged to an almost perfectly correlated sensitivity neighbourhood. These
are bounded diagnostics, not cross-network or field claims.

## 6. Evaluation and metric hierarchy

Primary evidence is localisation- and decision-oriented:

- mean and median graph distance;
- geographic distance where coordinate quality permits it;
- within-one/two/three-hop success;
- exact Top-1/Top-3/Top-5 support coverage;
- multi-leak recall and exact support/count recovery;
- ambiguity-family coverage;
- first-hit inspection rank and shortlist burden; and
- confusion counts, precision, recall, F1, false-positive rate, false-negative
  rate, and decision cost.

Supporting diagnostics include:

- measurement residual and NRMSE;
- hard and effective rank;
- singular values and condition number;
- sensitivity-column correlation;
- sparsity and coefficient mass; and
- runtime and solver status.

The reporting rule retained throughout the project is: **a low residual is not
a localisation claim**.

## 7. Scientific regression controls

The research workflows were strengthened to prevent selection leakage and
post-hoc changes:

- all views of one scenario stay in the same grouped split;
- training, calibration, untouched test, and oracle-diagnostic roles are
  explicit;
- regularisation and candidate policies are selected before test labels are
  read;
- infeasible calibration targets remain infeasible rather than being replaced
  by a test-performing fallback;
- sensor placements are compared only within the same dataset and measurement
  mode;
- clean, deployable, ambiguity-targeted, and oracle evidence classes remain
  separate;
- failed hydraulic and inverse attempts stay in their declared denominators;
- selections, protocols, inputs, and evidence inventories are hash-frozen; and
- frozen evidence is never overwritten by a reproduction or correction.

## 8. Research progression and retained conclusions

| Stage | Regression work completed | Retained conclusion |
| --- | --- | --- |
| Initial prototype, 2026-04-30 | Synthetic networks, hydraulics, finite-difference sensitivities, LASSO/Ridge, direct nodal data, demeaning, validation selection, candidate refinement, sensor sweeps. | Low residual did not imply correct node; correlated sensitivity columns created structural ambiguity. |
| Map-backed baseline, June-July 2026 | Titahi Bay/Gloaming Hill generator; fixed datasets; OLS/NNLS/TSVD/Positive Ridge; regional/nonlinear diagnostics; engineering metrics; sensor-density grid. | Localisation, coverage, ambiguity, and burden must lead reporting; geometry is contextual rather than operational. |
| Methodology deep dive, 2026-07-10 | Regularisation, robustness, local-linearity, identifiability, candidate uncertainty, and regional-refinement studies. | Residual-minimum lambda was worse than retrospective best-graph lambda in 83.3% of 48 comparisons, but the latter is an oracle ceiling, not deployable selection. |
| Grouped Phase 0, 2026-07-11 | Frozen grouped calibration/test evaluation across the sensor-density grid. | Graph-primary selection was not consistently better than residual-minimum: 30 better, 34 tied, 32 worse across 96 comparisons. |
| External validation Phase 1 | EPANET 2.2 equation, sensitivity, and external-truth comparisons. | Fresh local/EPANET sensitivities closely agreed; EPANET-matrix all-node NNLS Top-1 improved from 43.2% to 68.2%, but structural ambiguity remained. |
| Numerical stability Phase 2 | 77-case n45-n150 solver study and controlled interventions. | Eighteen zero-start failures were finite stagnations; flow-derived initial heads recovered all 18 without losing a prior success. |
| Cross-seed Phase 3 | Five frozen seeds, generation audit, calibration/test separation, ambiguity synthesis. | Only 12/25 networks completed; all n100/n150 sensitivity generations failed, so full-family generalisation was a no-go. |
| Historical graph Phase 4 | Graph-Laplacian Positive Ridge comparison. | Historical apparent benefits were later invalidated because the bounded solver did not satisfy its numerical objective/KKT contract. |
| Verified topology-prior replication | Dedicated NNLS/BVLS checks, scaled QR/SVD Ridge, 79,450-case pre-test validity gate, frozen selections, corrected replay. | Gate 3 failed: **No Defensible Graph-Prior Benefit**. The historical Phase 4 result is provenance only. |
| EPANET full-family closure | Matched matrices for all 25 frozen Phase 3 networks and fixed noise/drift stress. | Clean n150 NNLS Top-1 mean reached 0.981 as an exact-matrix noiseless ceiling, then fell to 0.078 under independent 0.1 mm noise and 0.060 under combined noise/drift. |
| Datum/fragility closeout | Source-head datum shifts and extremely small observation perturbation stress. | Datum shifts removed EPANET warning code 6 without material flow/sensitivity change, but `1e-8 m` perturbations still degraded Top-1 at every size. Clean success is not robust operational performance. |

All 2,150 EPANET full-family solve rows originally retained warning code 6 for
negative pressure at one or more positive-demand nodes. They were finite and
passed the frozen continuity gate, but this is not calibrated pressure or field
validity.

## 9. Data and evidence map

| Location | Regression role |
| --- | --- |
| `data/current/titahi_bay_gloaming_hill_n45_sensors8/` | Fixed controlled baseline. |
| `data/current/titahi_bay_gloaming_hill_n45_sensors12/` | Canonical benchmark network. |
| `data/current/titahi_bay_gloaming_hill_n60_sensors12/` | Larger fixed controlled baseline. |
| `data/current/sensor_density_full_scenario_grid_v1/` | Multi-size sensor-density stress grid. |
| `results/current/` | Current benchmark summaries, diagnostics, and figures. |
| `results/next_phase/evaluation_protocol_20260711/` | Grouped Phase 0 calibration/test evidence. |
| `results/next_phase/external_hydraulic_validation_v1*/` | Phase 1 EPANET validation. |
| `results/next_phase/hydraulic_numerical_stability_v1/` | Phase 2 stability evidence. |
| `results/next_phase/cross_seed_generalisation_v1/` | Phase 3 cross-seed evidence. |
| `results/next_phase/graph_structured_inverse_v1/` | Historical, numerically invalidated Phase 4 evidence. |
| `results/workstreams/numerically_verified_topology_prior_replication_v1/` | Authoritative corrected graph-prior workstream. |
| `results/workstreams/epanet_large_network_closure_v2/` | Full-family EPANET matrix/noise evidence. |
| `results/workstreams/epanet_datum_and_fragility_validation_v1/` | Matched-equation datum and fragility closeout. |

`previous_generated/` and archive trees are historical evidence. They are not
silent substitutes for current inputs or new headline claims.

## 10. Maintained regression entry points

| Command | Purpose |
| --- | --- |
| `python scripts/run_defensible_inverse_workflow.py --help` | One-command controlled OLS/LASSO/Ridge/refinement workflow. |
| `python scripts/compare_lasso_ridge_classification.py --help` | Scenario-level validation and classification comparison. |
| `python scripts/benchmarks/run_sensor_count_sweep.py --help` | Controlled localisation across sensor counts. |
| `python scripts/benchmarks/run_rank_sweep_40node_networks.py --help` | Multi-network rank/effective-rank sweep. |
| `python scripts/run_canonical_benchmark.py` | Canonical linear benchmark. |
| `python scripts/run_nonlinear_refinement_benchmark.py` | Separate nonlinear shortlist-refinement benchmark. |
| `python scripts/run_inverse_diagnostics.py --help` | Cross-network inverse diagnostics. |
| `python scripts/run_research_analysis_suite.py --help` | Ambiguity, regularisation, topology, and sensor analysis. |
| `python scripts/reproduce_current_baseline.py` | Print the dependency-ordered baseline reproduction map without writing outputs. |

Frozen Phase 0-4 and workstream commands are intentionally documented in
`docs/REPRODUCTION.md`; they must run into new output directories and must not
overwrite retained evidence.

## 11. Software regression coverage

The test suite covers forward hydraulics, sensitivity matrices, inverse
solvers, metrics, schema contracts, grouped evaluation, external validation,
numerical stability, graph methods, topology-prior replication, EPANET closure,
and maintained benchmark outputs.

The `Cleaned` integration added focused tests in
`tests/test_defensible_workflow_regressions.py` for:

1. OLS remaining genuinely unconstrained;
2. fixed-support non-negative fitting using the NNLS boundary solution;
3. source-node exclusion from eligible sensors;
4. rejection of an extreme sensitivity column; and
5. exactly zero generated noise when zero is requested.

The GitHub Actions workflow now downloads Git LFS evidence before running the
tests. Two EPANET v1 assertions are conditional on the complete retained v1
bundle because `output_hashes.json`, `baseline_status.csv`, and
`case_results.csv` were never committed in any merged ref. Those assertions run
unchanged when the authoritative bundle is supplied; no replacement evidence
was generated.

Verification of commit `53b93a0` in a fresh LFS-smudged checkout produced:

```text
255 passed, 2 skipped, 0 failed
```

The exact CI compilation step, focused Ruff checks, and focused Pyright checks
also passed. At integration time, repo-wide Ruff still had 421 inherited
findings outside the focused maintained surface; this is a maintenance backlog,
not a regression-model validation result.

## 12. Important interpretation limits

Do not claim that this work establishes:

- field or operational leak-localisation accuracy;
- calibrated absolute pressure validity;
- deployable exact-node alarms or probabilities;
- robustness to real sensor drift, missingness, topology error, controls, or
  transients;
- full-family Phase 3 inverse generalisation to n100/n150;
- a defensible benefit from the graph prior; or
- that clean matched-matrix performance will survive model mismatch.

The strongest recurring finding is structural: limited sensors and correlated
sensitivity columns create ambiguity that regularisation alone cannot remove.
Sensor design, candidate coverage, hydraulic validity, independent nonlinear
truth, and field data remain necessary for stronger claims.

## 13. Safe next work

The branch is a solid base for further regression research if new work keeps
the established boundaries:

- create new versioned data/result directories;
- keep scenario-level calibration and untouched test roles separate;
- compare methods on identical datasets, sensors, and measurement modes;
- report localisation and burden before residual fit;
- preserve numerical validity checks and failed attempts;
- validate across independent seeds and hydraulic engines;
- add stored elevation and nonlinear held-out EPANET truth before making
  stronger hydraulic claims; and
- require field pressure and confirmed-leak data before any operational claim.

For detailed commands, read `docs/REPRODUCTION.md`. For the current scientific
position, read `docs/PROJECT_GUIDE.md`. For chronology and decisions, read
`docs/RESEARCH_LOG.md`. For exact contracts, read
`docs/VALIDATION_CONTRACTS.md` and the relevant frozen result index.
