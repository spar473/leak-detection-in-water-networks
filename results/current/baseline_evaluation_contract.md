# Baseline Evaluation Contract

Status: frozen benchmark decision note for the next phase.  
Created: 2026-06-29.  
Scope: current Titahi Bay / Gloaming Hill research outputs under `results/current/`.

This note freezes the current benchmark state and defines how the next phase should
evaluate inverse leak-localisation changes. It is based on:

- `results/current/inverse_diagnostics_summary.md`
- `results/current/inverse_diagnostics_executive_summary.md`
- `results/current/*/inverse_diagnostics/**/{*.csv,*.json}`
- `results/current/*/full_experiment/tables/{research_pipeline_run_summary.json,effective_network_results.csv}`
- `docs/COMPLETE_DOCUMENTATION.md`
- `docs/research_pipeline.md`
- `docs/TITAHI_BAY_PUBLIC_SOURCE_REVIEW.md`

## Baseline Decision

Use `titahi_bay_gloaming_hill_n60_sensors12` as the stress-test dataset for the
next phase. Keep `n45_sensors12` as the canonical comparability dataset and
`n45_sensors8` as the conservative sensor-density ablation.

The primary metric for model comparison is mean graph localisation error on the
stress-test dataset. Residual norm is a diagnostic only, not a success metric.

## Dataset Roles

| Dataset | Role | Reason |
|---|---|---|
| `titahi_bay_gloaming_hill_n45_sensors12` | Canonical comparability set | Existing docs identify it as the canonical current result set; it is easier than n60 and useful for regression checks. |
| `titahi_bay_gloaming_hill_n45_sensors8` | Sparse-sensor ablation | Same 45-node topology with fewer sensors, useful for checking sensor-density sensitivity. |
| `titahi_bay_gloaming_hill_n60_sensors12` | Stress test | More candidate nodes with the same 12 sensors; largest null space, lowest effective rank, strongest OLS failure signal, and largest regional-improvement signal in inverse diagnostics. |

## Primary Metric

Primary metric: `mean_graph_localisation_error` / mean graph localisation error
on `titahi_bay_gloaming_hill_n60_sensors12`.

Report it for the final node-level prediction after any refinement. Lower is
better. This metric is preferred because it measures whether the prediction lands
in the right network neighbourhood, which is the operationally meaningful
localisation target for this prototype.

Use the same inverse-diagnostics sample set (`scenario_2leaks` samples 0-24,
seed 42) unless the benchmark is intentionally refreshed and this note is
updated.

Do not choose a method by residual norm. Residual norm can be near zero for
physically different leak vectors in these underdetermined systems.

## Secondary Metrics

Every next-phase result should also report:

- median graph localisation error;
- node top-1, top-3, and top-5 any-hit rates;
- node top-3 all-hit rate for two-leak samples;
- region top-1/top-3 any-hit rate when a regional method is used;
- mean search-space reduction for regional/refinement methods;
- residual norm as a fit sanity check only;
- prediction sparsity or candidate count;
- dominant failure modes, especially `correct_region_wrong_node` and
  `true_region_ranked_second_or_third`;
- per-node high-error/confusion summaries, including the n60 node-56 confusion
  pattern.

## Frozen OLS/Identifiability Evidence

| Dataset | Rank / unknowns | Nullity | Effective rank | Condition number | Raw OLS median residual | Raw OLS mean graph error | Raw OLS top-3 any hit | Raw OLS median sparsity | Failure rows |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `n45_sensors8` | 8 / 45 | 37 | 1.53 | 1722.73 | `7.81e-17` | 2.94 | 0.88 | 40 / 45 | 29 |
| `n45_sensors12` | 12 / 45 | 33 | 1.54 | 4688.50 | `4.61e-16` | 1.76 | 0.96 | 43 / 45 | 48 |
| `n60_sensors12` | 12 / 60 | 48 | 1.11 | 143864.94 | `2.86e-15` | 6.08 | 0.32 | 59 / 60 | 80 |

OLS is unstable because the matrices are underdetermined and low effective-rank.
Raw OLS often fits the sensor residual almost exactly while spreading leak mass
across nearly all candidate nodes. The n60 case is the clearest failure: the
median residual is `2.86e-15`, but mean graph error is 6.08 hops and top-3 any-hit
rate is only 0.32.

## Why Residual Norm Is Not Enough

Residual norm measures fit in sensor space, not uniqueness in leak-node space.
The current tables contain several direct examples:

- Raw OLS reaches near-zero residuals in all three datasets while remaining dense
  and localisation-unstable.
- In `n60_sensors12`, direct NNLS in the regional diagnostics has mean residual
  about `6.82e-16`, but mean graph error 5.06 and node top-3 any-hit rate 0.08.
- The best selected n60 regional diagnostic row has worse residual
  (`0.0166`) than direct NNLS, but much better localisation: graph error 2.26 and
  node top-3 any-hit rate 0.84.

Therefore residual norm can be retained as a sanity check for gross model
misfit, but not as the headline objective.

## Regional/Effective-Network Baseline

Inverse diagnostics show promising regional improvement, especially on n60:

| Dataset | Selected regional config | Direct graph error | Refined graph error | Node top-3 any hit | Mean search reduction | Main failure mode |
|---|---|---:|---:|---:|---:|---|
| `n45_sensors8` | sensitivity, k=8, mean/Ridge | 2.94 | 2.48 | 0.88 | 0.47 | `correct_region_wrong_node` |
| `n45_sensors12` | topology, k=12, mean/NNLS | 0.90 | 0.76 | 1.00 | 0.76 | `correct_region_wrong_node` |
| `n60_sensors12` | geographic, k=12, sum/NNLS | 5.06 | 2.26 | 0.84 | 0.73 | `true_region_ranked_second_or_third` |

There is also a separate primary-metric-best n60 sweep row:
`geographic`, k=8, mean/NNLS gives mean refined graph error 1.58, but lower node
top-3 any-hit rate 0.72 and mean search reduction 0.63. Future reports must state
which criterion selected a method.

## Caveat From Older Full-Experiment Summaries

The older full-experiment summaries warn that effective-network refinement was
worse on average for sampled cases:

| Dataset | Full-experiment best method | Best-method mean graph distance | Effective-network mean graph-error improvement |
|---|---|---:|---:|
| `n45_sensors8` | Ridge | 3.175 | -1.55 |
| `n45_sensors12` | OLS | 3.675 | -0.20 |
| `n60_sensors12` | Ridge | 5.05 | -1.50 |

Negative improvement means the older full-experiment effective-network refinement
was worse than the full-network prediction on average for those sampled cases.
This does not invalidate the newer inverse diagnostics, but it limits the claim:
regional modelling is promising and diagnostic-rich, not yet generally validated
as an always-better refinement method.

The next phase must keep both views visible:

- inverse diagnostics: regional methods can improve localisation, interpretability,
  and search-space reduction under the swept configurations;
- full-experiment summaries: the older sampled effective-network implementation
  was not reliably better and should not be cited as validated improvement.

## Success Criteria For Next Phase

Minimum progress on the stress test:

- beat the inverse-diagnostics direct n60 graph-error baseline of 5.06 mean hops;
- report node top-3 any-hit and top-3 all-hit, with no residual-only success
  claims;
- show the failure-mode breakdown so improvements are not hiding
  region-correct/node-wrong errors.

Strong regional result:

- match or beat the selected n60 regional diagnostic baseline of 2.26 mean graph
  error, 0.84 node top-3 any-hit, and 0.73 mean search-space reduction; or
- beat the primary-metric-best n60 sweep row of 1.58 mean graph error while
  explicitly reporting the top-3 any-hit tradeoff.

General validation claim:

- must hold across all three current datasets;
- must not reproduce the older full-experiment pattern where effective-network
  refinement has negative mean graph-error improvement;
- must include per-node/confusion reporting for high-error nodes.

## Defensible Current Claims

Defensible:

- The current inverse problem is underdetermined and low effective-rank.
- Raw OLS is not a reliable localisation method, even with near-zero residual.
- Residual norm alone is not a defensible leak-localisation objective.
- Localisation failures are spatially structured; nearest-sensor distance is the
  strongest current topology signal in the summaries.
- `n60_sensors12` is the right stress test because it exposes OLS instability and
  regional tradeoffs most clearly.
- Regional/effective-network methods are a promising direction for interpretability
  and search-space reduction.

Not yet defensible:

- That OLS is a validated leak-localisation method.
- That residual-minimising methods are operationally best.
- That regional refinement is uniformly better across all sampled experiments.
- That top-1 exact node accuracy is the right headline metric for this highly
  correlated inverse problem.
- That the map-backed prototype represents live utility hydraulics, deployed
  sensors, valve states, SCADA, or field-verified leak events.

## Next Evaluation Checklist

For every new method or modelling change:

1. Run or compare against all three current datasets.
2. Use `n60_sensors12` as the primary stress-test decision point.
3. Rank methods by mean graph localisation error, then inspect top-k, search-space
   reduction, sparsity, residual, and failure modes.
4. Preserve the n60 node-56/common-confusion case study in reporting.
5. State whether the result beats direct baselines, selected regional baselines,
   or the primary-metric-best sweep row. These are different claims.
