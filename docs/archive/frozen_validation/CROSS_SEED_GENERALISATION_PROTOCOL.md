# Phase 3 Protocol — Cross-Seed Generalisation

**Protocol ID:** `cross_seed_generalisation_v1`
**Status:** preregistered before Phase 3 generation or result inspection
**Frozen parent commit:** `4dcb9acf52f769b55a61ffd2b5972b4ed7fa753c`
**Frozen date:** 2026-07-13
**Output boundary:** `results/next_phase/cross_seed_generalisation_v1/`

## Scientific question

Do the conclusions from the grouped calibration/test evaluation protocol survive
genuinely independent synthetic network and scenario seeds?

Phase 3 is generalisation evidence, not a tuning phase. Calibration labels may
select a policy within a generated seed, but test labels may not modify a
parameter, candidate rule, threshold, solver, dataset, denominator, or stopping
decision. Test-label-selected rows are retained only as oracle diagnostics.

## Parent evidence and reason for a new experiment

The Phase 0 grouped protocol evaluates 16 sensor-density configurations, but
those configurations contain only five distinct hydraulic topologies. All n45,
n60, n75, and n100 configurations use network/scenario seed `20260606`; all n150
configurations use `20260609`. Sensor-count variants at one size share an
identical hydraulic projection. Scenario-row grouping supports an honest
within-dataset calibration/test comparison, but it is not cross-seed evidence.

Phase 3 therefore preserves all 16 configuration roles while regenerating the
five topology families under five previously unused seeds.

## Frozen source contract

| Source | SHA-256 |
| --- | --- |
| `scripts/generate_realistic_map_network.py` | `925ddcfb943a753d5d5af7bceb7f238f89816444396ce68eb4fe3959147558e0` |
| `data/real_life_like/generate_scenario_from_real.py` | `5d2046bd9ec6ff3c954af0e6ba304d9a9ce8f2f83ae477e245f2a074e0cd45f5` |
| `scripts/build_evaluation_protocol.py` | `c4c1943cc4f2aa635530631d851253dd88777fcbbe89ea6c7cbca803136ca8d4` |
| `scripts/build_methodology_deep_dive.py` | `73e2f79584b34f4f872c2f471d025a2b68cbac26e3e35737ff30597e62c805ee` |
| `scripts/research_pipeline/research_analysis.py` | `ec3d6927e7f37a928681f54d02307574e2ad73a8be894d463d67a07c8294b5b9` |
| `forward-model-refined/core/solver.py` | `bb863322df76d3c4e4b829c72608e61aa048ce5e863f2bca2a4b79525cb1a73f` |
| `forward-model-refined/core/hydraulics.py` | `55caaebfbab6f0b61d31e0e02a4b070dd90632995c6e8c3921fa623d28b9931d` |
| `forward-model-refined/core/sensitivity.py` | `e464561b6edb95dbb6c2504fc0008d785f75ba04a4d92cfadd10d085e2b24837` |

The local GIS snapshot is
`data/previous_generated/map_backed_titahi_bay_20260613/raw_gis/`. Its five
source-file hashes remain those frozen in Phase 2. Live GIS, OSM, and fallback
network generation are prohibited.

Primary environment:

- Python 3.11.5;
- NumPy 2.4.6;
- SciPy 1.17.1;
- pandas 3.0.3;
- NetworkX 3.6.1;
- scikit-learn 1.9.0;
- Matplotlib 3.11.0.

## Independent seed list

The five network seeds are frozen as:

`20260721`, `20260722`, `20260723`, `20260724`, `20260725`.

Every stochastic substream is derived with SHA-256 from protocol ID, network
seed, network size, sensor count, role, and scenario index. Sequential reuse of
one random-number generator across roles is prohibited. The prior seeds
`20260606`, `20260609`, `20260711`, and Phase 2 seed `20260606` are not Phase 3
test seeds.

## Network families and sensor configurations

All configurations in the prior sensor-density grid are retained:

| Nodes | Sensor counts | Leak-candidate count |
| ---: | --- | ---: |
| 45 | 6, 8, 12, 15 | 15 |
| 60 | 8, 12, 16 | 16 |
| 75 | 10, 15, 20 | 20 |
| 100 | 12, 20, 25 | 25 |
| 150 | 18, 30, 36 | 36 |

This gives 16 configurations per seed and 80 expected seed/configuration
datasets. Configurations at one seed and size share the same hydraulic network
and candidate table; sensor sets are recomputed by the frozen topology-aware
placement rule for each count. They are different measurement designs, not
independent topology replicates. The seed is the uncertainty cluster.

Frozen network settings match the existing grid:

- local GIS snapshot only;
- population equivalent 270;
- two true leak markers for visual provenance;
- target leakage fraction 0.08;
- candidate leak-rate minimum/median/maximum 0.002/0.018/0.08 L/s;
- source node 0 excluded from sensors and leak candidates;
- topology target sizes as listed above;
- no live basemap or network fallback is permitted.

Only compact generated hydraulic artifacts are retained. Repeated copies of the
shared frozen raw GIS snapshot are not evidence and remain temporary; its source
hashes are recorded once in the manifest.

## Hydraulic generation policy

The unchanged zero-head solve remains a diagnostic comparator. The Phase 2
flow-derived initialization is the frozen generation policy:

1. compute the continuity-feasible pseudoinverse flow;
2. propagate initial heads with the existing tree helper;
3. solve the no-leak baseline with MINPACK `hybr`, root tolerance `1e-9`,
   maximum 4,000 function evaluations, and project tolerance `1e-6 m^3/s`;
4. warm-start each `1e-5 m^3/s` forward-difference column from the converged
   baseline heads.

The intervention changes initialization only. Hydraulic equations, Hazen–
Williams constants, source reference, demands, finite-difference epsilon, and
acceptance thresholds remain unchanged. Zero-start and initialized statuses,
residuals, function evaluations, and failures are persisted.

If initialized baseline or any required sensitivity column fails, the affected
seed/size remains in the expected denominator and every dependent configuration
is marked `hydraulic_generation_failed`. No new retry, seed replacement, epsilon
change, tolerance relaxation, or case substitution is allowed.

## Scenario roles and counts

Each seed/configuration contains exactly:

- 13 labelled calibration scenarios;
- 12 untouched test scenarios;
- two leak locations per scenario, sampled without replacement from the frozen
  generated candidate table;
- clean residual measurements;
- a grouped scenario-noisy view with relative noise scale `1e-3`;
- nominal leak-rate jitter `Normal(1, 0.08)`, truncated below at zero.

Expected totals are:

- 400 scenarios per seed;
- 2,000 scenarios across five seeds;
- 1,040 calibration scenarios;
- 960 untouched test scenarios;
- 4,000 measurement views across clean and scenario-noisy modes.

Calibration and test use separate deterministic random substreams. Every
scenario and all measurement modes, solvers, lambdas, candidate rules, and
oracle variants inherit one immutable group ID. The generated test rows are not
read by selection code until the corresponding calibration selections have been
written and hashed.

## Frozen inverse-policy contract

Models:

- Ridge;
- positive LASSO;
- positive Elastic Net with `l1_ratio=0.5`.

Lambda grid: 80 values, log-spaced from `1e-10` through `1e3`, in ascending
order. Objective scaling and implementations remain those used by the grouped
Phase 0 protocol.

The following selections are made independently for each
seed/configuration/model/measurement mode using calibration data only:

1. residual-minimum lambda;
2. L-curve lambda;
3. graph-primary lambda;
4. coverage/burden-primary lambda at complete-support Top-5 target 0.80.

The graph-primary order is frozen as:

1. minimise mean Top-1 graph distance;
2. maximise within-2-hop Top-1 success;
3. maximise complete-support Top-5 coverage;
4. minimise mean candidates required to contain the complete support;
5. ascending lambda order.

The coverage/burden-primary order is frozen as:

1. achieve calibration complete-support Top-5 coverage 0.80;
2. minimise p90 candidate burden;
3. minimise mean candidate burden;
4. minimise mean graph distance;
5. ascending lambda order.

If no calibration lambda reaches 0.80, the method is `calibration_infeasible`
and has no deployable test row. No substitute is chosen. A retrospective
test-best graph-primary lambda is computed separately as `oracle_diagnostic`,
`is_deployable=false`.

## Candidate-set policy

Candidate rules use the calibration graph-primary lambda for the same
seed/configuration/model/mode. The frozen rule grid is:

- fixed Top-k: 1, 3, 5, 10, 15, 20;
- cumulative positive-score mass: 0.80, 0.90, 0.95;
- sensitivity ambiguity expansion at absolute column correlation 0.98 from
  Top-1, Top-3, and Top-5 seeds.

For target complete-support coverage 0.80 and 0.90, calibration selects the
lowest-burden feasible rule using p90 count, mean count, mean graph error, then
the frozen rule order. Infeasible targets remain infeasible. Test labels cannot
revise the selected rule. Test-best rules are oracle diagnostics only.

## Primary and secondary metrics

Primary localisation metrics:

- mean and median Top-1 graph distance;
- within-1-hop and within-2-hop Top-1 success;
- complete-support Top-1, Top-3, and Top-5 recovery;
- residual norm reported beside localisation metrics.

Candidate metrics:

- complete-support and any-hit coverage;
- mean, median, and p90 candidate count;
- mean Top-1 candidate graph error;
- within-2-hop Top-1 candidate success.

Ambiguity metrics:

- sensitivity matrix rank and condition number;
- pairwise absolute column-correlation distribution;
- ambiguity-family size at threshold 0.98;
- candidate versus all-node ambiguity summaries.

Transfer contrasts:

- residual-minimum minus graph-primary mean graph distance (positive favours
  graph-primary);
- graph-primary test mean minus oracle mean graph distance;
- calibration coverage minus test coverage;
- solver/model rank under graph-primary;
- residual-versus-graph-distance Spearman correlation;
- test candidate coverage and burden at each frozen target.

## Cross-seed synthesis and uncertainty

Every metric is reported first by seed. Pooled case-level estimates are
secondary and cannot replace seed-level results.

Uncertainty uses 5,000 deterministic percentile-bootstrap resamples of complete
seeds. All rows from a sampled seed travel together. The stable bootstrap seed
is derived from protocol ID and metric key. Report:

- seed-level estimates and denominators;
- pooled estimate;
- seed-clustered 95% interval;
- sample variance and standard deviation between seed estimates;
- number and fraction of seeds with the same contrast direction;
- calibration feasibility and test-transfer counts;
- failures and missing configurations.

Forest plots display every seed and the pooled seed-clustered interval. Heatmaps
may show configuration-level results but cannot replace forest plots.

For the residual-minimum versus graph-primary contrast, transfer is classified:

- `strong_consistent_transfer` when at least four of five seed contrasts favour
  graph-primary and the seed-clustered 95% interval excludes zero in that
  direction;
- `directionally_consistent_uncertain` when at least three of five favour the
  same direction but the interval includes zero;
- `not_consistent` otherwise.

This classification threshold is frozen before results and is not a requirement
for Phase 3 completion. A negative or mixed result remains scientifically
complete.

## Failure and exclusion rules

- All 80 seed/configuration datasets remain in generation denominators.
- All 1,040 calibration and 960 expected test scenarios remain in scenario
  denominators unless their parent hydraulic dataset failed.
- Nonfinite predictions are failures, never zeros or successes.
- A solver exception is retained with model, lambda, group ID, exception type,
  and message.
- Test rows are never excluded using residual size or localisation outcome.
- A failed calibration selection produces no deployable test estimate for that
  policy and is counted as calibration infeasibility.
- Missing seed/configuration results are not mean-imputed.
- Material-label nondeterminism is nonhydraulic only if the complete hydraulic
  projection is identical; both full and hydraulic hashes are recorded.

## Expected outputs

1. `protocol_snapshot.yaml`;
2. `source_manifest.json`;
3. `network_manifest.csv`;
4. `dataset_manifest.csv`;
5. `scenario_manifest.csv`;
6. compact `networks/` and `datasets/` evidence;
7. `hydraulic_generation_diagnostics.csv`;
8. `calibration_selections.csv` plus a hash snapshot written before test;
9. `test_results.csv`;
10. `oracle_diagnostics.csv`;
11. `candidate_results.csv`;
12. `ambiguity_diagnostics.csv`;
13. `seed_level_summary.csv`;
14. `pooled_summary.csv`;
15. `cross_seed_contrasts.csv`;
16. `failure_manifest.csv`;
17. forest plots and configuration heatmaps in `figures/`;
18. `PHASE3_READOUT.md`;
19. `phase3_summary.json`;
20. `artifact_manifest.json`;
21. `reproduction_audit.json` after a clean temporary reproduction.

## Stage gates

1. Protocol and source hashes must exist before generation.
2. All expected network attempts and generation failures must be manifested
   before calibration selection.
3. Calibration selections must be written and hashed before test data are read
   by evaluation code.
4. Test evaluation must complete before oracle rows are generated.
5. Seed-level tables must exist before pooled synthesis.
6. Clean reproduction and tests are required before Phase 3 closeout.

Phase 4 must not begin until `docs/PHASE3_CLOSEOUT.md` records either completion
or a no-go decision and the Phase 3 result has been reviewed.

## Claim boundary

Phase 3 can support cross-seed transfer claims for the controlled synthetic,
zero-elevation, steady-state, two-leak, fixed-withdrawal, residual-measurement
families above. It does not establish field, SCADA, real-elevation,
absolute-pressure, pressure-dependent-leak, transient, multiple-source, or
operational generalisation.
