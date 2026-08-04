# Sensor-Placement Rejection Pilot v2

Network: `titahi_bay_gloaming_hill_n45_sensors12`
Git commit: `2d0c1862b418fb525831968ffff43992f9b90489`
Seed: `20260802`
Sensor budget: `12`

This is a **rejection pilot**: its purpose is to decide which placement
objectives are worth carrying into the full sweep, not to declare a winner.
A method passes only if it beats *both* the condition-number baseline and the
random-layout distribution without degrading the adverse tail.

## Scope

- In scope: `n45_sensors12 only; sensor budget 12 only; independent noise only`.
- Out of scope (deliberately gated): `n60_sensors12`, `sensor counts 10/15/20`, `criticality weighting`, `correlated/common-mode noise`, `structural-observability baseline`.

## Design

- Partitions: {'design': 6, 'validation': 6, 'locked_test': 12} usable of 24 attempted (0 failed, retained in the denominator).
- Candidate masks: 44 leak candidates and 44 sensor candidates over 45 nodes; node 0 is the fixed source/reference and is excluded from both.
- Leak sizes: [0.05, 0.2] as a fraction of the state's nominal total consumer demand.
- Sensor noise: 0.0001 m. assumed high-precision logger resolution (1e-4 m head, 0.1 mm, ~1 Pa); matches this repository's EPANET noise-stress level; selected on the validation partition, not a measured device spec
- Noise replicates per scenario: 10.
- Selected hyperparameters (validation partition only): {'prior_variance': 0.1, 'tau': 1.0}.

### Why leak size is expressed as a fraction of demand

network total consumer demand is ~0.70 L/s; the repository's documented 1e-3 to 5e-2 m3/s candidate range is 1x-72x total system demand and does not converge or linearise on this network. This is a property of the canonical
dataset worth recording independently of the pilot: the documented candidate leak
range cannot be used on this network as an absolute rate.

## Selected layouts

| Method | Sensor nodes |
|---|---|
| current_reference | 2;4;8;9;19;20;26;28;35;36;37;43 |
| greedy_condition | 1;4;7;10;20;27;29;31;32;35;41;44 |
| d_optimal | 1;4;7;10;20;27;29;31;32;35;41;44 |
| min_mean_coherence | 4;7;9;14;17;21;23;26;29;30;32;44 |
| min_max_coherence | 1;2;3;4;5;6;10;11;12;13;14;44 |
| nearest_competitor | 1;3;4;7;16;17;20;23;27;32;41;44 |

Plus 30 random layouts drawn as the baseline ensemble.

> **The log-det (D-optimal) objective selected exactly the same 12 sensors as the
> existing condition-number heuristic.** Their contrast is therefore identically zero
> by construction, which is itself the answer to whether D-optimality offers a
> distinct layout on this network: it does not.

## Pooled locked-test metrics

Primary solver: `nnls`.

| Method | Exact top-1 | Within 2 hop | Top-5 hit | Mean GD | Median GD | p90 GD | Burden | Abstain |
|---|---|---|---|---|---|---|---|---|
| current_reference | 0.199 | 0.670 | 0.281 | 2.566 | 2.000 | 7.000 | 18.070 | 0.103 |
| greedy_condition | 0.260 | 0.626 | 0.288 | 2.466 | 2.000 | 6.000 | 17.729 | 0.102 |
| d_optimal | 0.260 | 0.626 | 0.288 | 2.466 | 2.000 | 6.000 | 17.729 | 0.102 |
| min_mean_coherence | 0.159 | 0.294 | 0.262 | 5.839 | 6.000 | 12.000 | 19.418 | 0.096 |
| min_max_coherence | 0.184 | 0.407 | 0.213 | 3.825 | 3.000 | 8.000 | 21.287 | 0.112 |
| nearest_competitor | 0.170 | 0.477 | 0.253 | 4.374 | 3.000 | 11.000 | 19.707 | 0.104 |

`p90 GD` is the 90th percentile of graph distance. Graph distance is an error, so
its adverse tail is the upper percentile.

## Paired contrasts vs the condition-number baseline

Clustered bootstrap over hydraulic states; both arms are recomputed from the same
resampled states, so the difference is paired rather than two independent draws.

| Method | Metric | Delta | 95% CI | CI excludes 0 |
|---|---|---|---|---|
| current_reference | within_2_hop | 0.045 | [-0.002, 0.096] | no |
| current_reference | median_graph_distance | 0.000 | [-1.000, 0.000] | no |
| current_reference | p90_graph_distance | 1.000 | [-1.000, 2.000] | no |
| d_optimal | within_2_hop | 0.000 | [-0.013, 0.013] | no |
| d_optimal | median_graph_distance | 0.000 | [0.000, 0.000] | no |
| d_optimal | p90_graph_distance | 0.000 | [-1.000, 1.000] | no |
| min_max_coherence | within_2_hop | -0.218 | [-0.268, -0.167] | yes |
| min_max_coherence | median_graph_distance | 1.000 | [1.000, 2.000] | yes |
| min_max_coherence | p90_graph_distance | 2.000 | [1.000, 4.000] | yes |
| min_mean_coherence | within_2_hop | -0.332 | [-0.379, -0.285] | yes |
| min_mean_coherence | median_graph_distance | 4.000 | [3.000, 5.000] | yes |
| min_mean_coherence | p90_graph_distance | 6.000 | [4.000, 7.000] | yes |
| nearest_competitor | within_2_hop | -0.148 | [-0.194, -0.101] | yes |
| nearest_competitor | median_graph_distance | 1.000 | [0.000, 1.000] | no |
| nearest_competitor | p90_graph_distance | 5.000 | [4.000, 7.000] | yes |

## Against the random-layout distribution

Random is reported as a distribution, not a single draw. Two uncertainty sources are
kept apart: variation across randomly drawn layouts (below) and variation across
scenarios within a layout (the bootstrap intervals above).

| Method | Metric | Method value | Random mean +/- SD | Percentile beaten |
|---|---|---|---|---|
| current_reference | within_2_hop | 0.670 | 0.586 +/- 0.062 | 93.333 |
| current_reference | median_graph_distance | 2.000 | 2.067 +/- 0.450 | 53.333 |
| d_optimal | within_2_hop | 0.626 | 0.586 +/- 0.062 | 73.333 |
| d_optimal | median_graph_distance | 2.000 | 2.067 +/- 0.450 | 53.333 |
| greedy_condition | within_2_hop | 0.626 | 0.586 +/- 0.062 | 73.333 |
| greedy_condition | median_graph_distance | 2.000 | 2.067 +/- 0.450 | 53.333 |
| min_max_coherence | within_2_hop | 0.407 | 0.586 +/- 0.062 | 0.000 |
| min_max_coherence | median_graph_distance | 3.000 | 2.067 +/- 0.450 | 6.667 |
| min_mean_coherence | within_2_hop | 0.294 | 0.586 +/- 0.062 | 0.000 |
| min_mean_coherence | median_graph_distance | 6.000 | 2.067 +/- 0.450 | 0.000 |
| nearest_competitor | within_2_hop | 0.477 | 0.586 +/- 0.062 | 3.333 |
| nearest_competitor | median_graph_distance | 3.000 | 2.067 +/- 0.450 | 6.667 |

### Random-layout sample size

| Metric | Observed SD | Target half-width | B required | B used |
|---|---|---|---|---|
| within_2_hop | 0.062 | 0.020 | 38.000 | 30 |
| median_graph_distance | 0.450 | 0.250 | 13.000 | 30 |

> Some metrics did not reach the requested precision at the random-layout count used.
> Treat those percentile ranks as indicative, and raise B before relying on them.

## Ambiguity map: does the design diagnostic predict failure?

Share of severe localisation errors (graph distance at or above its 90th percentile)
that fall on candidates in the weakest decile of nearest-competitor separation. If the
diagnostic carried no information this would sit at the unrelated-baseline share.

| Method | Severe errors in weakest decile | Unrelated baseline | Mean separation (severe) | Mean separation (other) |
|---|---|---|---|---|
| current_reference | 0.358 | 0.181 | 42746.778 | 95623.683 |
| d_optimal | 0.148 | 0.101 | 94327.919 | 149477.529 |
| greedy_condition | 0.148 | 0.101 | 94327.919 | 149477.529 |
| min_max_coherence | 0.200 | 0.210 | 20621.765 | 43448.568 |
| min_mean_coherence | 0.449 | 0.275 | 6850367.415 | 14407887.936 |
| nearest_competitor | 0.213 | 0.103 | 16161042.104 | 19918314.913 |

## Per-state variation

With only 12 locked-test states the independent sample size is far smaller than the
trial count suggests. Per-state spread is reported so a pooled difference driven by one
or two states cannot hide behind a pooled interval.

| Method | States | Within-2-hop min | max | Median GD min | max |
|---|---|---|---|---|---|
| current_reference | 12 | 0.552 | 0.763 | 1.000 | 2.000 |
| d_optimal | 12 | 0.489 | 0.686 | 1.000 | 3.000 |
| greedy_condition | 12 | 0.489 | 0.686 | 1.000 | 3.000 |
| min_max_coherence | 12 | 0.346 | 0.469 | 3.000 | 4.000 |
| min_mean_coherence | 12 | 0.255 | 0.358 | 4.000 | 7.000 |
| nearest_competitor | 12 | 0.374 | 0.628 | 2.000 | 4.000 |

## Verdicts

Thresholds applied (defaults, to be ratified):

- `delta_within_2_hop_required`: 0.02
- `delta_median_graph_distance_required_hops`: -0.25
- `delta_p90_graph_distance_unacceptable_hops`: 0.5
- `random_percentile_required`: 90.0
- `confidence`: 0.95
- `note`: defaults, to be ratified with supervisors before the locked test is opened

### By solver

| Method | Solver | Verdict | Reasons |
|---|---|---|---|
| current_reference | nearest_signature | pareto_inconclusive | no meaningful improvement over the condition-number baseline; beats >= 90% of random layouts; mixed evidence against the two baselines |
| current_reference | nnls | reject | no meaningful improvement over the condition-number baseline; beats >= 90% of random layouts; p90 graph distance degrades by >= 0.5 hops |
| d_optimal | nearest_signature | pareto_inconclusive | no meaningful improvement over the condition-number baseline; beats >= 90% of random layouts; mixed evidence against the two baselines |
| d_optimal | nnls | reject | no meaningful improvement over the condition-number baseline; does not beat 90% of random layouts |
| min_max_coherence | nearest_signature | reject | no meaningful improvement over the condition-number baseline; does not beat 90% of random layouts; p90 graph distance degrades by >= 0.5 hops |
| min_max_coherence | nnls | reject | no meaningful improvement over the condition-number baseline; does not beat 90% of random layouts; p90 graph distance degrades by >= 0.5 hops |
| min_mean_coherence | nearest_signature | reject | no meaningful improvement over the condition-number baseline; does not beat 90% of random layouts; p90 graph distance degrades by >= 0.5 hops |
| min_mean_coherence | nnls | reject | no meaningful improvement over the condition-number baseline; does not beat 90% of random layouts; p90 graph distance degrades by >= 0.5 hops |
| nearest_competitor | nearest_signature | pass | meaningful improvement over the condition-number baseline; beats >= 90% of random layouts |
| nearest_competitor | nnls | reject | no meaningful improvement over the condition-number baseline; does not beat 90% of random layouts; p90 graph distance degrades by >= 0.5 hops |

### Final staged verdicts

A method is finally rejected only if it fails under both the primary sparse solver and
the structurally different secondary solver. Disagreement between them is evidence about
solver sensitivity, not proof the objective is worthless.

| Method | Provisional (primary) | Secondary | Final | Note |
|---|---|---|---|---|
| current_reference | reject | pareto_inconclusive | pareto_inconclusive | solver-sensitive: rejected under primary, pareto_inconclusive under secondary |
| d_optimal | reject | pareto_inconclusive | pareto_inconclusive | solver-sensitive: rejected under primary, pareto_inconclusive under secondary |
| min_max_coherence | reject | reject | reject | rejected under both solvers |
| min_mean_coherence | reject | reject | reject | rejected under both solvers |
| nearest_competitor | reject | pass | pareto_inconclusive | solver-sensitive: rejected under primary, pass under secondary |

## Caveats that must travel with these results

1. Only 12 locked-test hydraulic states back every interval here. The trial count is large but nested; the honest sample size is closer to the state count, which is why every interval uses a clustered bootstrap and why per-state spread is reported alongside pooled values.
2. All leaks, demands, sensors, and noise are synthetic. Nothing here is field validation.
3. The sensor noise level and the leak-size fractions are assumptions selected on the validation partition, not instrument or utility specifications.
4. The linear inverse uses a sensitivity matrix built at zero leak. Across the tested leak sizes the signature direction is preserved (cosine similarity above 0.98) but the amplitude is not, so magnitude-sensitive readings of these results are not supported.
5. Thresholds in the rejection rule are defaults, not ratified values. Changing them can change verdicts.
6. 46 leak scenarios failed to converge and were dropped (logged in `failure_log.csv`); 30389 non-negative solves fell back from active-set NNLS to bounded least squares.
7. 0 of 24 generated states were unusable and are retained in the denominator.

## Artefacts

- `config.json`: full run configuration, seeds, thresholds, and provenance.
- `pilot_states.csv`: every generated state, including failures.
- `layouts.csv`: the sensor set chosen by each method.
- `hyperparameter_selection.csv`: validation-partition selection trace.
- `method_summary_pooled.csv` / `method_summary_per_state.csv`: localisation metrics.
- `paired_contrasts.csv`: clustered-bootstrap contrasts with intervals.
- `random_layout_distribution.csv` / `random_baseline_comparison.csv`: random ensemble.
- `ambiguity_map.csv` / `ambiguity_map_analysis.csv`: design diagnostic vs observed failure.
- `verdicts_by_solver.csv` / `staged_verdicts.csv`: rejection-rule output.
- `failure_log.csv`: dropped scenarios and solver fallbacks.
