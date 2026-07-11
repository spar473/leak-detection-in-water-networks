# Experiment Design

## Scope

The experiments evaluate a simplified physics-based inverse problem:

```text
y = A @ x + noise
```

All current results are synthetic research evidence. The public map geometry gives realistic context for Titahi Bay / Gloaming Hill, but the networks, demands, sensors, and leaks are not field-validated operational data.

## Current Datasets

| Group | Dataset roots | Purpose |
| --- | --- | --- |
| Fixed-network baselines | `data/current/titahi_bay_gloaming_hill_n45_sensors8`, `data/current/titahi_bay_gloaming_hill_n45_sensors12`, `data/current/titahi_bay_gloaming_hill_n60_sensors12` | Controlled comparisons on current reference networks |
| Sensor-density scenario grid | `data/current/sensor_density_full_scenario_grid_v1/` | Cross-network and sensor-density stress testing |

Observed network sizes in the current baseline are 45, 60, 75, 100, and 150 nodes. Current fixed-network sensor counts are 8 and 12. The scenario grid includes sensor counts 6, 8, 10, 12, 15, 16, 18, 20, 25, 30, and 36 depending on network size.

## Evaluation Roles

The authoritative role and selection rules are in
`docs/EVALUATION_PROTOCOL.md`. Active roles are `development`, `training`,
`calibration`, `test`, and `oracle_diagnostic`. Calibration labels may select a
parameter or policy. Test labels may only measure a frozen choice or create an
explicitly non-deployable oracle diagnostic.

For the July 2026 sensor-density re-evaluation, each dataset's 150 existing
training rows remain training data. Its 25 evaluation scenarios are grouped by
original scenario row and split into 13 calibration and 12 test scenarios.
Clean/noisy views and all solver/parameter variants of one scenario inherit the
same role. Fixed-network and canonical nonlinear datasets retain separate roles
and are not pooled into a universal solver ranking.

## Scenario Types

| Scenario type | Current implementation | Interpretation |
| --- | --- | --- |
| `scenario_2leaks` | Synthetic two-leak scenarios generated from each network folder | Main generated-scenario baseline |
| Full experiment sweeps | `scripts/run_full_experiment.py` supports leak-count and noise sweeps | Controlled solver comparison |
| Sensor-placement sweeps | Current/reference plus generated placements and diagnostic placements | Placement sensitivity and identifiability analysis |
| Robustness experiment | Noise and reduced demand-perturbation stress test | Model-mismatch diagnostic, not a full demand hydraulic rerun |
| Regional refinement validation | Same-sample direct versus refined comparisons | Refinement diagnostic and validation path |

Most current scenario folders use two leaks. Full-experiment commands include one-leak and two-leak settings where configured.

## Noise And Demand Perturbation

Common current modes are:

- `clean`: residuals generated directly from the sensitivity matrix or clean scenario columns;
- `scenario_noisy`: residuals read from scenario noisy columns where available;
- `demand_perturbed`: reduced perturbation mode used by robustness experiments where available;
- `demand_perturbed_plus_noise`: robustness rows with both demand perturbation and noise.

The robustness summary currently documents noise levels and demand perturbation levels in `results/current/robustness/n45_sensors12/robustness_summary.csv`. The demand perturbation mode is a reduced model-mismatch stress test and does not recompute the hydraulic baseline or `A`.

The completed sensor-density methodology deep dive is under
`results/current/methodology_deep_dive_20260710/`. Its robustness design uses
five representative grid cases, six Gaussian noise levels, four
leak-magnitude-proxy levels, and NNLS/Ridge/Positive Ridge/LASSO. Four cases
use 25 repeats and `n75_sensors15` uses 10, for 10,560 repeat-condition-model
rows. The noise scale is the per-scenario standard deviation of the clean
linear sensor residual. Per-dataset checkpoints and condition seeds make the
run resumable and auditable.

The `demand_perturbation_level` label in these deep-dive outputs is retained
for schema compatibility, but
`demand_perturbation_implementation=leak_magnitude_proxy` is the precise
implementation. It must not be described as a hydraulic demand rerun.

## Methodology Deep-Dive Evidence Classes

- Residual-minimum and L-curve lambda rows are label-free measurement-space diagnostics.
- Best-graph, best-within-hop, and best-Top-k lambda rows are retrospective oracle benchmarks because they use leak labels.
- Uncertainty operating points are same-grid descriptive synthetic calibration, not independent field calibration.
- Local-linearity summaries include accepted hydraulic comparisons only; failed nonlinear solves are retained as failures.
- Candidate/regional refinement remains a structured shortlist diagnostic, not a graph-penalised inverse objective.

## Solver List

Current solver families include:

- OLS / pseudoinverse;
- Ridge;
- LASSO;
- NNLS;
- TSVD;
- Positive Ridge;
- Positive Elastic Net where used;
- candidate and regional refinement helpers.

Use `docs/archive/SOLVER_AUDIT.md` for the distinction between unconstrained, post-hoc clipped, and true constrained solvers.

## Sensor-Placement Strategies

Current placement labels include:

- `current`;
- `random`;
- `degree`;
- `spread` / `topology_spread`;
- `greedy_condition`;
- `greedy_rank`;
- `ambiguity_nodeXX` or `ambiguity_node56`;
- `ambiguity_family_cover` / `node56_family_cover`.

Generated sensor placements must exclude fixed source/reference node `0`.

## Evidence Classes

Evidence class must be kept explicit:

| Evidence class | Meaning |
| --- | --- |
| `current_reference` | Existing/current sensor set used as a reference row |
| `deployable_generated` | Generated placement that may support deployable comparison under fair grouping |
| `diagnostic_ambiguity_targeted` | Diagnostic placement aimed at a specific ambiguity target |
| `diagnostic_oracle` | Oracle-style diagnostic upper-bound row, not deployable evidence |
| `legacy_unclear` | Older or unclassified row that should not be used for deployment claims without manual review |

Diagnostic and oracle rows must stay separate from deployable evidence.

## Measurement Modes

Measurement mode must be kept explicit:

| Measurement mode | Meaning |
| --- | --- |
| `clean` | Clean model-generated residuals |
| `scenario_noisy` | Scenario noisy measurement columns |
| `demand_perturbed` | Reduced demand/model-mismatch perturbation where available |
| `demand_perturbed_plus_noise` | Demand perturbation plus noise in robustness diagnostics |
| `synthetic_noise` | Legacy placement-sweep noise mode; keep separate from `scenario_noisy` |

Do not compare clean alternative-placement rows directly against noisy current-reference rows.

## Metric Hierarchy

Primary engineering metrics should include:

- mean graph distance;
- median graph distance;
- within-1-hop, within-2-hop, and within-3-hop success;
- geographic error in metres where coordinates are available;
- Top-3 and Top-5 shortlist success;
- inspection-cost metrics;
- ambiguity-aware metrics where available.

Secondary diagnostics include:

- exact Top-1 success;
- residual norm;
- prediction sparsity;
- rank, nullity, condition number, effective rank, and column-correlation summaries.

Residual norm is a fit diagnostic, not the headline localisation metric.

## Random Seeds

Current baseline generation and benchmark scripts use deterministic seeds. Common seeds include `20260606`, `20260609`, and `42`, depending on dataset generation, scenario generation, and analysis scripts. New experiments should write the seed to CSV/JSON outputs whenever practical.

## Fairness Rules

- Compare rows only within the same dataset, dataset role, node count, sensor count, model, measurement mode, and evidence class unless the report explicitly says it is a cross-network trend.
- Do not mix clean generated-placement rows with scenario-noisy current-reference rows.
- Keep `diagnostic_ambiguity_targeted` and `diagnostic_oracle` rows out of deployable rankings.
- Keep node `0` out of generated sensor placements and generated leak candidates.
- Report missing metrics as missing rather than filling them with misleading values.
- Write new outputs to a new named folder when an experiment changes assumptions or invalidates old outputs.
- Distinguish `fixed-baseline n45_sensors12` from `grid n45_sensors12`; the same short dataset label can appear in both roles.
- Treat full-experiment rows that combine noise levels as explicit mixed-mode summaries, not as clean or scenario-noisy rows.
- Do not select a lambda, candidate threshold, shortlist size, or stopping rule on the same labelled rows used for the final performance claim unless the result is explicitly classified as retrospective/oracle evidence.
- For final-report calibration claims, define training, calibration, and untouched test roles and record the selection metric and tie-breaking rule.
- Treat current deep-dive candidate operating points as same-grid descriptive calibration until they are evaluated on an untouched split.
- Apply deterministic scenario grouping before selection; never split clean/noisy views or solver/parameter variants of one underlying scenario across calibration and test.
- If a candidate-set coverage target is not achieved on calibration data, report `target_not_achieved` and leave the frozen test metrics missing rather than selecting the nearest rule.

## Controlled Fixed-Network Comparisons

Controlled fixed-network comparisons use the three current baseline folders:

- `titahi_bay_gloaming_hill_n45_sensors8`;
- `titahi_bay_gloaming_hill_n45_sensors12`;
- `titahi_bay_gloaming_hill_n60_sensors12`.

These comparisons are best for solver choice, OLS instability, clean/noisy robustness on the same graph, and same-dataset placement diagnostics. They should be the default evidence for statements such as "solver A is more stable than solver B under this current network and scenario setup."

## Cross-Network Benchmark Comparisons

Cross-network comparisons use the sensor-density scenario grid under:

- `data/current/sensor_density_full_scenario_grid_v1/`;
- `results/current/sensor_density_full_scenario_grid_v1/`;
- `results/current/sensor_density_full_scenario_grid_v1_visual_summary/`;
- `results/current/sensor_density_full_scenario_grid_v1_engineering_metric_visual_summary/`.

These comparisons are useful for trends with network size and sensor density. They should be described as scenario-grid trends rather than strict controlled comparisons, because each node/sensor-count pair has its own generated network and scenario.

## Current Consolidation Outputs

The next-phase consolidation outputs are produced by:

```bash
python scripts/build_next_phase_research_outputs.py
```

Expected outputs:

- `results/current/final_benchmark_scorecard.csv`;
- `results/current/regional_refinement_validation.csv`;
- `results/current/ambiguity_threshold_sweep.csv`;
- `results/current/sensor_placement_fairness_audit.csv`.

These tables are designed for final-report evidence selection. They preserve `dataset_role`, `measurement_mode`, `evidence_class`, and source-file pointers so comparisons remain auditable.
