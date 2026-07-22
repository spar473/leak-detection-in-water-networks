# Next-Phase Research Roadmap

Date: 2026-06-29  
Scope: synthesis of the completed baseline contract, node-56 ambiguity case study, regional-refinement v2 experiment, sensor-placement sweep, current project documentation, and engineering stabilization pass.

## Executive Summary

The current evidence supports a clear next-phase direction: stop treating exact node top-1 reconstruction or residual minimisation as the main research objective, and instead evaluate leak localisation as an underdetermined, ambiguity-aware, graph-localisation problem.

The strongest stress-test evidence comes from `titahi_bay_gloaming_hill_n60_sensors12`. It has 60 candidate leak nodes, 12 sensors, nullity 48, effective rank about 1.11, and the strongest observed OLS failure. Raw OLS can fit the measured residual almost exactly while localising poorly and spreading mass across nearly every candidate node. Residual norm is therefore useful only as a fit sanity check, not as a localisation objective.

The node-56 case shows why this matters. Node 56 is not a true leak in the selected n60 test samples, yet raw least-squares-family solvers repeatedly predict it because several graph-distant nodes have near-duplicate measured sensitivity signatures. This is partly solver behavior, partly sensor placement, and partly genuine identifiability ambiguity.

Regional refinement is the most promising current modelling direction. On the n60 diagnostic sample set, selected geographic regional refinement improves direct NNLS from mean graph error 5.06 to 2.24 to 2.26 while preserving top-3 regional recall. The v2 ambiguity-aware reporting variants can reduce mean graph error further by returning compact candidate sets, but those are not exact node localisations and must be reported with candidate count and all-hit rates.

Sensor placement appears capable of changing localisation performance more than solver choice in the current sweep, but the existing sweep output is diagnostic rather than final design evidence. Some preserved rows include node 0, the fixed source/reference node, and the best `ambiguity_family_cover` row directly instruments the known ambiguity family. Future placement sweeps must exclude node 0 and separate deployable placement strategies from oracle/diagnostic probes.

## Evidence Base

Primary inputs:

- `results/current/baseline_evaluation_contract.md`
- `results/current/titahi_bay_gloaming_hill_n60_sensors12/inverse_diagnostics/node56_confusion_case_study.md`
- `results/current/titahi_bay_gloaming_hill_n60_sensors12/inverse_diagnostics/regional_refinement_v2/regional_refinement_v2_interpretation.md`
- `results/current/titahi_bay_gloaming_hill_n60_sensors12/inverse_diagnostics/sensor_placement_sweep/sensor_placement_report.md`
- `docs/COMPLETE_DOCUMENTATION.md`
- `docs/research_pipeline.md`
- `results/current/engineering_stabilization_note.md`

The current generated datasets are synthetic map-backed research scenarios. They use public GIS-derived Titahi Bay / Gloaming Hill geometry, synthetic demands, synthetic leaks, and hypothetical sensors. They do not represent field-verified leaks, deployed utility sensors, SCADA, valve states, or operational utility hydraulics.

## Frozen Benchmark Roles

| Dataset | Role for next phase | Why it matters |
|---|---|---|
| `n45_sensors12` | Canonical comparability set | Main easier current dataset; useful for regression and continuity with existing documentation. |
| `n45_sensors8` | Sparse-sensor ablation | Same 45-node topology with fewer sensors; tests sensor-density sensitivity. |
| `n60_sensors12` | Primary stress test | More unknown leak nodes at the same sensor count; largest null space, lowest effective rank, strongest OLS failure, and clearest regional tradeoffs. |

Primary model-selection metric: mean graph localisation error on `n60_sensors12`, using the fixed inverse-diagnostics sample set unless the benchmark is intentionally refreshed.

Secondary metrics that must travel with the primary metric:

- median graph localisation error;
- node top-1, top-3, and top-5 any-hit rates;
- node top-3 all-hit rate for two-leak samples;
- regional top-k rates when regional methods are used;
- local search-space reduction;
- candidate count for ambiguity-aware reporting;
- residual norm as a fit sanity check;
- sparsity or active candidate count;
- dominant failure modes.

## OLS Instability and Residual Norm

| Dataset | Rank / unknowns | Nullity | Effective rank | Condition number | Raw OLS median residual | Raw OLS mean graph error | Raw OLS top-3 any-hit | Raw OLS median sparsity |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| `n45_sensors8` | 8 / 45 | 37 | 1.53 | 1,722.73 | `7.81e-17` | 2.94 | 0.88 | 40 / 45 |
| `n45_sensors12` | 12 / 45 | 33 | 1.54 | 4,688.50 | `4.61e-16` | 1.76 | 0.96 | 43 / 45 |
| `n60_sensors12` | 12 / 60 | 48 | 1.11 | 143,864.94 | `2.86e-15` | 6.08 | 0.32 | 59 / 60 |

What this proves:

- The inverse matrices are underdetermined: there are many more candidate leak nodes than sensor equations.
- Algebraic rank is not enough; effective rank is very low, especially for n60.
- Raw OLS exploits the null space and unstable singular directions.
- A low residual in sensor space does not imply a unique or physically useful leak-node estimate.
- Residual norm can identify gross misfit, but it cannot rank localisation quality.

The most direct contradiction is in `n60_sensors12`: direct NNLS has residual about `6.82e-16`, but mean graph error 5.06 and node top-3 any-hit 0.08. The selected regional baseline has worse residual, about `0.0166`, but much better localisation: graph error 2.26 and node top-3 any-hit 0.84. That is enough to reject residual-only success claims.

## Why n60_sensors12 Is the Stress Test

`n60_sensors12` is not just larger. It changes the inverse problem structure:

- 60 unknown leak nodes are inferred from 12 sensor measurements.
- Nullity increases to 48.
- Effective rank drops to about 1.11.
- Condition number rises to about 143,865.
- Raw OLS predicts node 56 as top-1 in 18 of 25 diagnostic samples.
- Regional methods show large possible gains, but also expose selection and reporting tradeoffs.

Use `n45_sensors12` and `n45_sensors8` for cross-checks. Use `n60_sensors12` for deciding whether a method is actually robust.

## Node 56 Ambiguity

Node 56 is not a true leak node in the selected n60 test samples, yet it is a repeated prediction target. The case study shows three overlapping causes:

- Solver behavior: raw OLS and Ridge-family objectives can make node 56 an attractor.
- Sensor placement: node 56 has no sensor within 1 hop and only one sensor within 2 hops.
- Genuine ambiguity: several true leak nodes have sensitivity columns almost collinear with node 56.

| Method | Top-1 node-56 samples | Mean graph error | Top-3 any-hit | Median residual | Median sparsity |
|---|---:|---:|---:|---:|---:|
| `ols_pinv_raw` | 18 / 25 | 6.08 | 0.32 | `2.86e-15` | 59 |
| `ols_pinv_clipped` | 9 / 25 | 5.60 | 0.56 | 0.090983 | 27 |
| `ridge_alpha_0.001` | 9 / 25 | 5.64 | 0.56 | 0.089703 | 27 |
| `lasso_alpha_1e-05` | 0 / 25 | 3.32 | 0.32 | 0.000242 | 6 |
| `tsvd_k8_clipped` | 0 / 25 | 4.16 | 0.84 | 0.020955 | 16 |

| Node | Abs. corr. to node 56 | Graph distance to 56 | Nearest sensor hops | True leak frequency |
|---:|---:|---:|---:|---:|
| 43 | 0.999993 | 7 | 1 | 5 |
| 17 | 0.999987 | 10 | 1 | 3 |
| 10 | 0.999984 | 12 | 1 | 2 |
| 21 | 0.999984 | 11 | 1 | 6 |
| 19 | 0.999937 | 7 | 1 | 7 |
| 58 | 0.999912 | 7 | 3 | 2 |
| 8 | 0.999855 | 14 | 1 | 2 |
| 55 | 0.997330 | 3 | 0 | 4 |
| 35 | 0.980362 | 4 | 1 | 3 |

The practical implication is that exact node top-1 reporting is too brittle for this stress test. A node-56-like prediction should be treated as an ambiguity warning unless it is supported by regional consistency, top-k candidates, or additional measurements.

## Regional Refinement v2

Regional refinement improves the question being asked. Instead of forcing the full 60-node inverse problem immediately, it first estimates likely regions, then refines locally inside selected regions.

| Row | Mean graph error | Node top-3 any-hit | Region top-3 any-hit | Local search reduction | Residual |
|---|---:|---:|---:|---:|---:|
| Direct full-network NNLS | 5.06 | 0.08 | n/a | 0.00 | `6.82e-16` |
| Frozen selected regional baseline: geographic k=12 sum/NNLS | 2.26 | 0.84 | 0.96 | 0.73 | 0.0166 |
| V2 selected config: geographic k=12 sum/NNLS, top-3 regions, local NNLS | 2.24 | 0.84 | 0.96 | 0.73 | 0.0166 |
| Frozen primary-metric-best reference: geographic k=8 mean/NNLS | 1.58 | 0.72 | 0.96 | 0.63 | `9.62e-05` |
| V2 primary config: geographic k=8 mean/NNLS, top-3 regions, local NNLS | 1.58 | 0.64 | 0.96 | 0.63 | `9.62e-05` |

What v2 improves:

- Confirms that region-first inference can beat direct full-network NNLS on the fixed n60 diagnostic samples.
- Makes the top-region-count tradeoff explicit: fewer selected regions improve search reduction but rely more heavily on region top-1 quality.
- Makes local solver behavior visible: NNLS remains strongest among the forced-node local baselines in these geographic configs.
- Separates forced-node reporting from ambiguity-aware candidate-set reporting.

What v2 does not prove:

- It does not prove regional refinement is uniformly better across all datasets or all sampled experiments.
- It does not solve exact node-level ambiguity.
- It does not replace the need for cross-dataset validation, because older full-experiment summaries had negative effective-network graph-error improvement on average.

## Ambiguity-Aware Reporting

Ambiguity-aware reporting expands local top candidates to nearby sensitivity-signature neighbours within the selected regional search space. It changes the claim from "this exact node is the leak" to "this compact candidate set contains the plausible high-correlation alternatives."

| Ambiguity-aware v2 row | Mean graph error | Node top-3 any-hit | Reported all-hit | Mean reported candidates | Node-56-family any-hit | Node-56-family all-hit |
|---|---:|---:|---:|---:|---:|---:|
| `primary_metric_geographic_k8_mean_nnls_top_regions3_nnls_ambiguity_corr` | 0.66 | 0.72 | 0.48 | 19.2 | 0.96 | 0.50 |
| `selected_geographic_k12_sum_nnls_top_regions3_nnls_ambiguity_corr` | 0.80 | 0.88 | 0.36 | 14.4 | 0.96 | 0.38 |

This is useful because the system is often not identifiable enough to justify a single-node answer. It is not exact localisation, and it must always be reported with candidate count and all-hit/any-hit rates. A 19-node candidate set with better graph error is a better operational search aid than a false single-node claim, but it is still a candidate set.

## Sensor-Placement Sweep

The sensor-placement sweep shows that placement can matter more than solver choice in the current n60 stress test.

| Placement / mode / solver | Mean graph error | Top-3 any-hit | Effective rank | Condition number | Node-56-family max corr. | Notes |
|---|---:|---:|---:|---:|---:|---|
| Current clean NNLS | 1.84 | 0.48 | 1.11 | 143,864.75 | 0.999993 | Recomputed clean measurements for current sensors. |
| Current scenario-noisy NNLS | 5.08 | 0.08 | 1.11 | 143,864.75 | 0.999993 | Actual scenario noisy current-placement measurements. |
| Historical `ambiguity_family_cover` clean NNLS | 0.30 | 1.00 | 1.11 | `inf` | 0.999982 | Diagnostic/oracle-like row; existing preserved output includes node 0. |
| Lowest-correlation clean row: `greedy_condition` + NNLS | 2.60 | 0.36 | 1.20 | 1,953.42 | 0.999958 | Correlation reduction is tiny and shifts attractor to node 26. |

Interpretation:

- Recomputed clean measurements make the current placement look much better than actual scenario noisy measurements, so noise/model consistency matters.
- The best historical placement row is not deployable evidence because it directly covers the known node-56 ambiguity family and includes node 0 in the preserved output.
- Reducing the node-56-family correlation from 0.999993 to 0.999958 is not enough to say the ambiguity is solved.
- A new sweep is required under the stabilized candidate policy: generated candidates must exclude node 0, and oracle rows must be labelled separately from feasible deployment strategies.

## Source/Reference Node 0

Node 0 is the fixed head/reference and demand-imbalance compensating source. It has zero leak sensitivity and is excluded from scenario leak candidates. It should not be treated as a deployable leak-localisation sensor candidate in next-phase placement optimization.

The task-5 stabilization pass changed future generated placement candidates to exclude node 0 and added output flags for any placement that includes it. Existing sensor-sweep CSVs were intentionally preserved, and some historical rows still include node 0:

| Dataset | Rows including node 0 | Historical placements affected |
|---|---:|---|
| `n45_sensors8` | 45 | `degree`, `random` |
| `n45_sensors12` | 70 | `degree`, `random` |
| `n60_sensors12` | 65 | `ambiguity_family_cover`, `degree`, `random`, `spread` |

Those rows are diagnostic-only unless rerun under the stabilized candidate policy and confirmed to exclude node 0.

## Safe Claims vs Not-Yet-Safe Claims

### Safe Claims

| Claim | Status | Evidence |
|---|---|---|
| The current inverse problem is underdetermined and low effective-rank. | Safe | Rank/unknown counts, nullity, effective rank, condition numbers across all three datasets. |
| Raw OLS is unstable for localisation, even with near-zero residual. | Safe | OLS residual/error/sparsity tables and node-56 attractor behavior. |
| Residual norm is not a defensible localisation objective. | Safe | Direct NNLS residual near zero but poor n60 localisation; regional rows localise better with larger residuals. |
| `n60_sensors12` is the correct stress test. | Safe | Largest nullity, lowest effective rank, strongest node-56 and OLS failure signals. |
| Node 56 represents a real ambiguity pattern amplified by solver behavior. | Safe | Repeated node-56 top-1 predictions plus near-collinear sensitivity signatures for graph-distant true nodes. |
| Regional refinement is a promising direction for n60. | Safe with scope | It improves the fixed n60 diagnostic sample set and reduces search space, but has not yet been proven universal. |
| Ambiguity-aware reporting is more honest than forced exact-node reporting in high-correlation cases. | Safe | Candidate-set rows improve graph-error/candidate inclusion but require candidate-count reporting. |
| Historical source-node placement rows should be treated as diagnostic-only. | Safe | Node 0 is fixed reference/source and is now excluded from generated candidates. |

### Not-Yet-Safe Claims

| Claim | Why premature |
|---|---|
| OLS is a validated leak-localisation method. | OLS often fits residuals while spreading mass and mislocalising. |
| Residual-minimising methods are operationally best. | Residual and graph localisation are demonstrably misaligned. |
| Regional refinement is uniformly better. | Older full-experiment summaries showed negative effective-network improvement on average. |
| Exact top-1 node localisation is the right headline metric. | Current matrices contain high-correlation node families and low effective rank. |
| The best ambiguity-aware row is an exact localiser. | It returns candidate sets; mean reported count can be large. |
| The historical best sensor-placement row is deployment-ready. | It includes node 0 in preserved output and directly covers the known ambiguity family. |
| The map-backed prototype represents live utility hydraulics. | Sensors, leaks, demands, and operational states are synthetic or simplified. |

## Prioritized Roadmap

### 1. Freeze the Benchmark and Reporting Contract

Use the baseline contract as the scoring standard:

- primary decision metric: mean graph localisation error on `n60_sensors12`;
- required supporting metrics: top-k, all-hit, residual, sparsity/candidate count, search reduction, and failure modes;
- required cross-checks: `n45_sensors12` and `n45_sensors8`;
- required caveat: residual norm is a diagnostic only.

Deliverable: one benchmark table per method with direct baseline, selected regional baseline, primary-metric-best regional baseline, and new method rows.

### 2. Rerun Sensor Placement Under the Stabilized Candidate Policy

Repeat the sensor-placement sweep after excluding node 0 from generated candidates.

Separate placement families:

- deployable heuristics: current, degree, greedy-rank, greedy-condition, spread;
- ambiguity-targeted but non-oracle heuristics: optimize to reduce node-56-family correlation without directly placing every known ambiguity-family node;
- diagnostic/oracle probes: direct ambiguity-family-cover rows, labelled explicitly.

Score placements by graph error, top-k hit rates, node-56-family correlation, nearest-sensor distance, condition number, and effective rank. Do not choose by residual alone.

### 3. Validate Regional Refinement Across All Three Datasets

The n60 v2 result is promising, but next-phase claims need all-dataset validation.

Run a compact regional v2 sweep on:

- `n45_sensors8`
- `n45_sensors12`
- `n60_sensors12`

Keep the same metrics, sample selection, and failure-mode taxonomy. Report whether each row beats direct full-network baselines and whether it avoids the older full-experiment negative-improvement pattern.

### 4. Calibrate Ambiguity-Aware Candidate Sets

Ambiguity reporting should become a controlled output mode rather than an ad hoc improvement.

Experiments:

- sweep correlation thresholds such as 0.95, 0.98, 0.995, and 0.999;
- cap candidate-set sizes and report coverage tradeoffs;
- compare graph error, reported-any-hit, reported-all-hit, and candidate count;
- report node-56-family performance separately.

Target outcome: a defensible candidate-set policy with explicit operational interpretation.

### 5. Improve Local Solvers Inside Regions

Current v2 results suggest local candidate set quality matters more than solver choice, but local solving still needs tightening.

Candidate experiments:

- constrained NNLS and non-negative Ridge as primary local solvers;
- truncated-SVD rank selection inside regions;
- spatial or graph smoothness priors for local candidate ranking;
- support-size penalties calibrated by top-k rather than residual.

Reject any solver that mainly improves residual without improving graph localisation and top-k coverage.

### 6. Stress-Test Against Noise and Demand/Model Mismatch

The clean-vs-scenario-noisy sensor-placement contrast is large. The next phase should isolate whether performance drops are caused by measurement noise, demand mismatch, sensitivity linearization, or solver brittleness.

Experiments:

- clean, synthetic-noise, and scenario-noisy comparisons for current placement;
- demand-uncertainty sweeps with fixed leak samples;
- larger leak-rate perturbations to test sensitivity linearity;
- repeated seeds and larger sample counts for confidence intervals.

### 7. Strengthen Engineering Contracts

The task-5 stabilization pass fixed the immediate unittest discovery issue and moved bulky sensor-placement helpers into a dedicated module. Next engineering work should focus on:

- versioned result schemas for CSV/JSON outputs;
- CI for `python -m unittest discover` and `python -m pytest -q`;
- package/import cleanup to reduce script-level `sys.path` manipulation;
- sensitivity-cache metadata validation;
- tests for regional grouping, sensor-placement candidate generation, and summary-table contracts.

## Next Iteration Definition of Done

The next research iteration should be considered complete only if it produces:

1. A rerun sensor-placement sweep with node 0 excluded from generated candidates.
2. A regional-refinement validation table across all three current datasets.
3. A calibrated ambiguity-aware reporting policy with candidate-count tradeoffs.
4. A node-56-family-specific before/after table.
5. A clear statement of which baselines are beaten: direct full-network, selected regional, primary-metric-best regional, or only diagnostic/oracle rows.
6. Updated safe/not-safe claims that do not rely on residual norm as the headline objective.
