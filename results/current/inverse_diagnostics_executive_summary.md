# Inverse Diagnostics Executive Summary

This summary consolidates Tasks 1-3 across the three current Titahi Bay / Gloaming Hill datasets. The project remains a physics-based inverse problem:

```text
y = A @ x + noise
```

where `A` is the sensitivity matrix, `x` is the nodal leak vector, and `y` is the sensor residual vector.

## Overall Takeaways

1. OLS is not reliable as a localisation method, even when it fits the sensor residual almost perfectly.
   The systems are underdetermined and low effective-rank. Raw OLS often has near-zero residual while spreading leak mass across many nodes.

2. Localisation failure is structured, not random.
   The strongest topology signal is usually distance to sensors. Sensitivity-column similarity also marks nodes that are easy to confuse.

3. Regional/effective-network solving is a useful direction.
   It improves interpretability and reduces the candidate search space. In the hardest dataset, regional refinement materially reduces graph error relative to direct node-level solving.

## Dataset-Level Results

| Dataset | Matrix issue | Raw OLS behaviour | Strongest topology signal | Best regional result |
|---|---:|---:|---:|---:|
| `n45_sensors8` | rank 8 / 45, nullity 37, effective rank 1.53 | residual `7.81e-17`, median graph error 3.0, top-3 hit 0.88 | nearest-sensor distance vs mean graph error, Spearman 0.95 | sensitivity clustering, k=8, mean/Ridge; top-3 hit 0.88; graph error 2.48 vs direct 2.94 |
| `n45_sensors12` | rank 12 / 45, nullity 33, effective rank 1.54 | residual `4.61e-16`, median graph error 0.5, top-3 hit 0.96 | nearest-sensor distance vs top-1 hit, Spearman -0.88 | topology clustering, k=12, mean/NNLS; top-3 hit 1.00; graph error 0.76 vs direct 0.90 |
| `n60_sensors12` | rank 12 / 60, nullity 48, effective rank 1.11 | residual `2.86e-15`, median graph error 5.5, top-3 hit 0.32 | nearest-sensor distance vs top-3 hit, Spearman -0.73 | geographic clustering, k=12, sum/NNLS; top-3 hit 0.84; graph error 2.26 vs direct 5.06 |

## Task 1: OLS Instability / Ill-Posedness

### What Was Tested

The analysis compared raw pseudoinverse OLS, clipped non-negative OLS, truncated SVD variants, Ridge, and LASSO references. It measured residual fit, graph localisation error, top-k hit rate, sparsity, support overlap, and sensitivity-matrix diagnostics.

### Main Observations

- All datasets are underdetermined: there are far fewer sensor equations than leak-node unknowns.
- Effective rank is very low: approximately 1.1-1.5 across all datasets.
- Raw OLS achieves almost zero residual in every dataset, but that does not imply good localisation.
- Raw OLS is dense:
  - `n45_sensors8`: median sparsity 40 of 45 nodes.
  - `n45_sensors12`: median sparsity 43 of 45 nodes.
  - `n60_sensors12`: median sparsity 59 of 60 nodes.
- The hardest case is `n60_sensors12`: raw OLS top-3 hit rate is only 0.32, despite near-zero residual.
- Truncated SVD is strong evidence that suppressing unstable singular directions helps: in `n60_sensors12`, `tsvd_k8_clipped` improves top-3 hit rate to 0.84.

### Interpretation

OLS is fitting the measured sensor subspace, not uniquely identifying leak nodes. Because many sensitivity columns are nearly indistinguishable and the null space is large, many physically different leak vectors can explain the same residual.

## Task 2: Topology vs Localisation Failure

### What Was Tested

The analysis joined node-level topology metrics, sensor-distance metrics, redundancy metrics, sensitivity observability, and model-wise localisation errors.

Metrics included:

- degree and weighted degree;
- betweenness, closeness, eigenvector centrality;
- clustering coefficient;
- articulation and bridge-adjacent indicators;
- distance to nearest sensor;
- sensors within 1, 2, and 3 hops;
- distance to source node 0;
- node/edge connectivity to sensors;
- sensitivity column norm and column-correlation ambiguity.

### Main Observations

- Distance to sensors is the clearest explanatory topology signal.
- In `n45_sensors8`, nearest-sensor hop distance has Spearman 0.95 with mean graph localisation error.
- In `n45_sensors12`, nearest-sensor hop distance has Spearman -0.88 with top-1 hit rate and 0.81 with mean graph error.
- In `n60_sensors12`, nearest-sensor hop distance has Spearman -0.73 with top-3 hit rate.
- High-error nodes often have very high sensitivity-column correlation with other nodes, meaning the sensors see almost the same signature for multiple possible leak locations.

### Example High-Error Nodes

- `n45_sensors8`: nodes 27, 23, 26.
- `n45_sensors12`: nodes 27, 33, 7.
- `n60_sensors12`: nodes 21, 10, 6, 8, 34.

In the `n60_sensors12` case, several high-error nodes are repeatedly confused with node 56, which is a strong example for discussing sensitivity-signature ambiguity.

### Interpretation

Localisation errors are spatially and topologically structured. Sensor distance appears to explain a large share of the error pattern, but sensitivity similarity explains why some nearby or sensor-adjacent nodes still fail.

## Task 3: Effective Network / Regional Inverse Modelling

### What Was Tested

The analysis created regional groupings using:

- topology/community clustering;
- geographic clustering;
- sensor-distance Voronoi-like clustering;
- sensitivity-signature clustering;
- hybrid geographic plus sensitivity clustering.

For each grouping, the analysis swept several cluster counts and tested reduced sensitivity matrices using mean and sum aggregation. It then solved region-level inverse problems and refined locally inside top predicted regions.

### Main Observations

- Region-first solving is not uniformly better, but it is clearly useful.
- It gives a coarse localisation layer that is easier to interpret than dense node-level OLS.
- It reduces the local candidate search space by roughly 47-76% in the best configurations.
- The hardest dataset benefits the most:
  - direct graph error: 5.06;
  - best regional refined graph error: 2.26;
  - node top-3 hit rate: 0.84;
  - mean search-space reduction: 0.73.
- In `n45_sensors12`, topology clustering with NNLS reaches node top-3 hit rate 1.00.
- Failure modes are informative:
  - `correct_region_wrong_node` means the region-level model is useful, but local refinement needs improvement;
  - `true_region_ranked_second_or_third` means top-1 region selection is too strict and top-k regional refinement is justified.

### Interpretation

Regional inverse modelling is worth pursuing as a project direction. Its strongest value is not just accuracy; it also gives interpretable regions, reduces the search space, and separates coarse localisation failure from within-region node ambiguity.

## Recommended Figures To Inspect

For each dataset:

- `inverse_diagnostics/ols_instability/residual_vs_localisation_error.png`
- `inverse_diagnostics/ols_instability/low_residual_bad_localisation_examples.png`
- `inverse_diagnostics/topology_analysis/improved_network_topology_metrics.png`
- `inverse_diagnostics/topology_analysis/confusion_edges_on_network.png`
- `inverse_diagnostics/effective_network/direct_vs_regional_refinement.png`
- `inverse_diagnostics/effective_network/cluster_count_vs_accuracy.png`
- `inverse_diagnostics/effective_network/search_space_reduction.png`

## Discussion Points

1. Residual fit should not be treated as the main success criterion.
   The inverse problem can fit sensors while localising poorly.

2. Evaluation should include graph error, top-k hit rate, sparsity, and ambiguity.
   These show the difference between mathematical fit and useful leak localisation.

3. Sensor placement is likely central.
   Distance-to-sensor metrics are strongly related to localisation success/failure.

4. Sensitivity similarity should be treated as an identifiability limit.
   Some node pairs may be better reported as ambiguous regions rather than forced node-level predictions.

5. Regional modelling is a defensible next direction.
   It provides a region-first interpretation, reduces candidate search, and improves the hardest case.

## Practical Next Steps

1. Pick one primary localisation metric for future comparisons, probably graph localisation error plus top-3 hit rate.
2. Use `n60_sensors12` as the main stress-test dataset because it exposes the OLS failure most clearly.
3. Investigate node 56 confusions in `n60_sensors12` as a concrete ambiguity case.
4. Test sensor placement changes against the topology-error correlations.
5. Improve local refinement inside correct regions, because many failures are region-correct but node-wrong.
