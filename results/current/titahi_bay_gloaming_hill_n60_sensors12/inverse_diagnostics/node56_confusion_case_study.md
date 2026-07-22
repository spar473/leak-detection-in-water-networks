# Node 56 Confusion Case Study

Dataset: `titahi_bay_gloaming_hill_n60_sensors12`  
Scope: existing inverse diagnostics only; no experiments rerun.  
Supporting table: `node56_confusion_case_table.csv`

## Question

The n60 stress-test repeatedly predicts node 56 for leaks whose true nodes are
elsewhere. This case study asks whether that is an algorithmic mistake, a
sensor-placement limitation, or a genuine sensitivity-signature ambiguity.

Short answer: it is all three, but not equally for every row.

- Raw least-squares behaviour makes node 56 a solver attractor.
- The current 12-sensor layout cannot distinguish several node-56-like
  sensitivity signatures.
- Some node-level confusions are genuine sensitivity ambiguities, while others
  are multi-leak attribution artifacts.

## Source Tables

- `ols_instability/ols_per_sample_metrics.csv`
- `ols_instability/most_correlated_nodes.csv`
- `topology_analysis/commonly_confused_node_pairs.csv`
- `topology_analysis/per_true_node_prediction_events.csv`
- `topology_analysis/node_topology_error_analysis.csv`
- `effective_network/effective_network_per_sample.csv`
- `effective_network/region_assignments.csv`
- `data/current/titahi_bay_gloaming_hill_n60_sensors12/network.json`
- `data/current/titahi_bay_gloaming_hill_n60_sensors12/scenario_2leaks/sensitivity_A.npy`

## Node 56 Context

Node 56 is not a true leak node in the selected n60 test samples, but it is a
frequent prediction target.

| Property | Value |
|---|---:|
| True leak frequency in diagnostics | 0 |
| Degree | 2 |
| Articulation point / bridge-adjacent | yes / yes |
| Nearest sensor distance | 2 hops |
| Sensors within 1 / 2 / 3 hops | 0 / 1 / 2 |
| Nearest sensors | 47 at 2 hops, 55 at 3 hops |
| Sensitivity column norm | 5207.85 |
| Max absolute column correlation | 0.999993 |

This is already a warning sign: node 56 is not directly instrumented, has limited
nearby sensor redundancy, and has near-duplicate measured signatures.

## Most Common Confusions

The existing confusion table is method-specific and attaches each sample's top-1
prediction to each true node in a two-leak sample. The `diagnostic_mean_graph_error`
field in the supporting CSV is therefore not always the literal pairwise distance
between `true_node` and `predicted_node`. The case study table adds
`pair_graph_distance_hops` from the network graph.

| Method | True -> Pred | Count | Pair distance | Abs sensitivity corr. | True sensor hops | Pred sensor hops | True region in top-3 regional? |
|---|---:|---:|---:|---:|---:|---:|---:|
| `ols_pinv_raw` | 19 -> 56 | 6 | 7 | 0.999937 | 1 | 2 | 1.00 |
| `lasso_alpha_1e-05` | 19 -> 35 | 6 | 3 | 0.982399 | 1 | 1 | 1.00 |
| `ols_pinv_raw` | 43 -> 56 | 5 | 7 | 0.999993 | 1 | 2 | 0.80 |
| `lasso_alpha_1e-05` | 5 -> 27 | 5 | 3 | 0.920961 | 1 | 1 | 1.00 |
| `ols_pinv_raw` | 21 -> 56 | 3 | 11 | 0.999984 | 1 | 2 | 0.33 |
| `ols_pinv_raw` | 5 -> 56 | 3 | 9 | 0.005039 | 1 | 2 | 1.00 |
| `ols_pinv_raw` | 35 -> 56 | 3 | 4 | 0.980362 | 1 | 2 | 0.00 |
| `ols_pinv_clipped` | 19 -> 56 | 3 | 7 | 0.999937 | 1 | 2 | 1.00 |
| `ridge_alpha_0.001` | 19 -> 56 | 3 | 7 | 0.999937 | 1 | 2 | 1.00 |

Node 56 is the dominant predicted top-1 target in the confusion table:

| Predicted node | Total confusion count |
|---:|---:|
| 56 | 72 |
| 1 | 13 |
| 35 | 13 |
| 19 | 10 |
| 27 | 10 |

Those 72 node-56 events come from raw OLS, clipped OLS, and Ridge:

| Method | Node-56 confusion count |
|---|---:|
| `ols_pinv_raw` | 36 |
| `ols_pinv_clipped` | 18 |
| `ridge_alpha_0.001` | 18 |

LASSO does not use node 56 as a top-1 confusion target in this table, although it
has its own repeated mistakes. This method split is evidence that node 56 is not
only a network/topology issue; it is also an objective/solver issue.

## Solver Behaviour

In `ols_per_sample_metrics.csv`, raw OLS predicts node 56 as top-1 in 18 of 25
samples. Clipped OLS and Ridge each predict node 56 as top-1 in 9 of 25 samples.
LASSO and `tsvd_k8_clipped` do not show the same node-56 top-1 attractor.

| Method | Top-1 node 56 samples | Mean graph error | Top-3 any-hit | Median residual | Median sparsity |
|---|---:|---:|---:|---:|---:|
| `ols_pinv_raw` | 18 / 25 | 6.08 | 0.32 | `2.86e-15` | 59 |
| `ols_pinv_clipped` | 9 / 25 | 5.60 | 0.56 | 0.090983 | 27 |
| `ridge_alpha_0.001` | 9 / 25 | 5.64 | 0.56 | 0.089703 | 27 |
| `lasso_alpha_1e-05` | 0 / 25 | 3.32 | 0.32 | 0.000242 | 6 |
| `tsvd_k8_clipped` | 0 / 25 | 4.16 | 0.84 | 0.020955 | 16 |

Raw OLS is therefore not just making isolated mistakes. It is repeatedly
selecting a dense, low-residual solution whose largest component often lands on
node 56. The `tsvd_k8_clipped` result is important because it reduces the node-56
attractor and raises top-3 hit rate, suggesting that unstable singular directions
are part of the failure.

## Sensitivity-Signature Ambiguity

The node-56 column is almost collinear, often with opposite sign, with many other
columns. Several of those columns correspond to true leak nodes in the diagnostic
samples.

| Node | Corr. to 56 | Abs corr. | Distance to 56 | Nearest sensor hops | True leak freq. |
|---:|---:|---:|---:|---:|---:|
| 43 | -0.999993 | 0.999993 | 7 | 1 | 5 |
| 17 | -0.999987 | 0.999987 | 10 | 1 | 3 |
| 10 | -0.999984 | 0.999984 | 12 | 1 | 2 |
| 21 | -0.999984 | 0.999984 | 11 | 1 | 6 |
| 19 | 0.999937 | 0.999937 | 7 | 1 | 7 |
| 58 | -0.999912 | 0.999912 | 7 | 3 | 2 |
| 8 | -0.999855 | 0.999855 | 14 | 1 | 2 |
| 55 | -0.997330 | 0.997330 | 3 | 0 | 4 |
| 35 | -0.980362 | 0.980362 | 4 | 1 | 3 |

This supports a genuine ambiguity interpretation for nodes such as 43, 21, 17,
10, 19, 58, 8, 55, and 35. The sensors see these locations as almost the same
one-dimensional direction as node 56.

Node 5 is a useful counterexample. The direct sensitivity correlation between
node 5 and node 56 is only 0.005039, yet raw OLS shows a `5 -> 56` confusion. The
underlying samples are multi-leak cases such as `5;43`, `5;35`, and `5;8`; the
co-leak has a much stronger node-56-like signature. That row should be read as a
sample-level ranking artifact, not as evidence that node 5 is itself
indistinguishable from node 56.

## Regional Prediction Check

The selected regional baseline for this dataset is:

```text
geographic, k=12, sum aggregation, NNLS
```

Aggregate regional performance for this configuration:

| Metric | Value |
|---|---:|
| Mean refined graph error | 2.26 |
| Direct graph error baseline | 5.06 |
| Region top-1 any-hit | 0.56 |
| Region top-3 any-hit | 0.96 |
| Region top-3 all-hit | 0.40 |
| Node top-3 any-hit after refinement | 0.84 |
| Node top-3 all-hit after refinement | 0.16 |
| Mean search-space reduction | 0.729 |

For the most important node-56 confusions:

| Method | True -> 56 | Count | True region in top-3 regional? | Main interpretation |
|---|---:|---:|---:|---|
| `ols_pinv_raw` | 19 -> 56 | 6 | 1.00 | Region often recoverable; node-level ranking unstable. |
| `ols_pinv_raw` | 43 -> 56 | 5 | 0.80 | Mostly recoverable region; node-level ambiguity remains. |
| `ols_pinv_raw` | 21 -> 56 | 3 | 0.33 | Hard case; regional and node-level both often fail. |
| `ols_pinv_raw` | 5 -> 56 | 3 | 1.00 | Multi-leak attribution artifact; true region still usually present. |
| `ols_pinv_raw` | 35 -> 56 | 3 | 0.00 | Hard local/refinement failure in this regional configuration. |
| `ols_pinv_clipped` | 19 -> 56 | 3 | 1.00 | Region recoverable; node-level ranking unstable. |
| `ridge_alpha_0.001` | 19 -> 56 | 3 | 1.00 | Region recoverable; node-level ranking unstable. |

The common regional failure modes also support top-k regional reporting:

| Failure mode | Count |
|---|---:|
| `true_region_ranked_second_or_third` | 8 |
| `correct_region_wrong_node` | 6 |
| `partial_region_hit` | 6 |
| `success_different_regions` | 4 |
| `wrong_region` | 1 |

Most regional failures are not complete misses. They are either top-k region
misses by top-1 strictness, partial multi-leak hits, or correct-region/wrong-node
refinement failures.

## Interpretation

These failures should not be described as simple algorithmic mistakes.

Algorithmic component:

- Raw OLS predicts node 56 as top-1 in 18 of 25 samples while fitting residuals
  almost exactly.
- Clipping and Ridge reduce but do not remove the node-56 attractor.
- TSVD suppresses the attractor and improves top-3 any-hit, which points to
  unstable singular directions.

Sensor-placement component:

- The system is 12 measurements over 60 unknowns, with effective rank about 1.11.
- Node 56 has no sensor within 1 hop and only one sensor within 2 hops.
- Many graph-distant nodes have absolute sensitivity correlation above 0.9999
  with node 56 under the current sensor layout.

Genuine ambiguity component:

- True nodes 43, 21, 17, 10, 19, 58, 8, 55, and 35 have node-56-like signatures.
- Some of these are 7-14 graph hops from node 56, so graph distance alone does
  not imply sensor distinguishability.
- The sign of the correlation matters: many node-56 ambiguities are strong
  negative correlations, which is especially dangerous for unconstrained or
  post-clipped linear solvers.

## Reporting Implication

For `n60_sensors12`, exact node-level top-1 claims are not defensible as the main
result. A better reporting contract is:

1. Report top-k regions first.
2. Report node-level top-k candidates inside those regions.
3. Mark high-correlation cases as ambiguous candidate sets, not single-node
   localisations.
4. Treat node 56 predictions from raw OLS/Ridge-family solvers as a diagnostic
   warning unless confirmed by regional/top-k consistency.
5. Evaluate future sensor placement by whether it breaks the node-56 correlation
   family, not just by residual reduction.

The current evidence says node 56 is a sensitivity-signature ambiguity exposed by
the sensor layout and amplified by unstable least-squares objectives. Regional
reporting is more defensible than forced node-level reporting, but the hard cases
around nodes 21, 35, and 10 still need either better sensors or stronger local
refinement.
