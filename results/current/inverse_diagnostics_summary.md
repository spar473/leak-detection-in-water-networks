# Inverse Diagnostics Summary

This summary is generated from the OLS-instability, topology/localisation, and regional inverse diagnostics.

## Key Findings Per Dataset

### titahi_bay_gloaming_hill_n45_sensors8

- OLS: rank `8` over `45` unknowns; nullity `37`; raw median residual `7.81e-17`; raw median graph error `3`.
- Best OLS-stage top-3 method: `ols_pinv_clipped` with hit rate `0.88`.
- OLS failure-case rows saved: `29`.
- Topology: strongest Spearman relation is `nearest_sensor_distance_hops` vs `mean_graph_localisation_error` = `0.95`.
- Highest-error true leak nodes: `27, 23, 26`.
- Regional inverse: best config `sensitivity` k=`8` `mean`/`ridge`; node top-3 hit `0.88`; mean search reduction `0.47`.

### titahi_bay_gloaming_hill_n45_sensors12

- OLS: rank `12` over `45` unknowns; nullity `33`; raw median residual `4.61e-16`; raw median graph error `0.5`.
- Best OLS-stage top-3 method: `ols_pinv_clipped` with hit rate `0.96`.
- OLS failure-case rows saved: `48`.
- Topology: strongest Spearman relation is `nearest_sensor_distance_hops` vs `top1_any_hit_rate` = `-0.88`.
- Highest-error true leak nodes: `27, 33, 7`.
- Regional inverse: best config `topology` k=`12` `mean`/`nnls`; node top-3 hit `1.00`; mean search reduction `0.76`.

### titahi_bay_gloaming_hill_n60_sensors12

- OLS: rank `12` over `60` unknowns; nullity `48`; raw median residual `2.86e-15`; raw median graph error `5.5`.
- Best OLS-stage top-3 method: `tsvd_k8_clipped` with hit rate `0.84`.
- OLS failure-case rows saved: `80`.
- Topology: strongest Spearman relation is `nearest_sensor_distance_hops` vs `top3_any_hit_rate` = `-0.73`.
- Highest-error true leak nodes: `21, 10, 6`.
- Regional inverse: best config `geographic` k=`12` `sum`/`nnls`; node top-3 hit `0.84`; mean search reduction `0.73`.

## Plots To Inspect

- `ols_instability/singular_values.png`
- `ols_instability/cumulative_singular_energy.png`
- `ols_instability/residual_vs_localisation_error.png`
- `ols_instability/method_comparison_boxplots.png`
- `ols_instability/low_residual_bad_localisation_examples.png`
- `topology_analysis/improved_network_topology_metrics.png`
- `topology_analysis/confusion_edges_on_network.png`
- `effective_network/direct_vs_regional_refinement.png`
- `effective_network/cluster_count_vs_accuracy.png`

## Strongest Evidence That OLS Is Unstable

Use the rank/nullity rows, singular-value decay, high column-correlation pairs, and failure cases where raw OLS has low residual but poor graph localisation.

## Topology And Effective-Network Evidence

Use the topology correlations, error-coloured network map, common confusion edges, regional top-k rates, and search-space reduction curves to decide whether the failures are spatially structured.

## Recommended Discussion Questions

- Which singular directions are physically meaningful versus sensor-noise fitting?
- Should evaluation prioritise residual fit, top-k localisation, or graph-distance error?
- Which near-identical sensitivity-column node pairs are acceptable as regional ambiguity?
- Which topology metrics are explanatory rather than incidental?
- Which regional grouping is most defensible physically?

## Next Implementation Priorities

1. Decide the primary evaluation metric for regional refinement.
2. Select a small number of high-error nodes and confusion pairs for deeper case study.
3. Test whether sensor placement changes reduce the strongest topology-error relationships.
