# Leak Localisation Research Pipeline

This pipeline runs a structured set of experiments for physics-based leak localisation in a water distribution network. It is centred on the map-backed Titahi Bay-style `network.json`, but any generated network JSON in the same project format should work.

## Run

```bash
python scripts/run_full_experiment.py \
  --network data/current/titahi_bay_gloaming_hill_n45_sensors12/network.json \
  --n_trials 50 \
  --sensor_counts 5 10 20 \
  --noise_levels 0.0 0.01 0.05
```

For a quick smoke test:

```bash
python scripts/run_full_experiment.py \
  --network data/current/titahi_bay_gloaming_hill_n45_sensors12/network.json \
  --n_trials 1 \
  --sensor_counts 5 \
  --noise_levels 0.01 \
  --leak_counts 1 \
  --n_clusters 5
```

The first run computes and caches the all-node hydraulic sensitivity matrix under the configured `--cache_dir`. Later runs reuse that cache unless the network file changes.

By default, generated tables, figures, HTML, and cache files are kept under `results/current/manual_full_experiment/` so the project root does not gain separate `figures/` or `html/` folders. For named current datasets, pass `--results_dir`, `--figures_dir`, `--html_dir`, and `--cache_dir` under that dataset's `results/current/<dataset>/full_experiment/` folder.

## Code Layout

The top-level `scripts/` directory keeps runnable entry points and existing project scripts:

- `scripts/run_full_experiment.py` is the command-line runner for this research pipeline.
- `scripts/evaluate_generated_scenarios.py` is the legacy generated-CSV scenario evaluator; it also renders diagnostic plots for those scenarios.
- `scripts/run_research_analysis_suite.py` runs focused scenario-file analyses for existing `sensitivity_A.npy`, `train.csv`, and `test.csv` folders. Use `--only` to run one analysis group instead of the full suite.
- `scripts/research_pipeline/` contains the implementation modules used by that runner.

The helper package is split by responsibility:

- `common.py`: network loading, sensitivity caching, leak simulation, metrics helpers.
- `inverse_solvers.py`: OLS, Ridge, and LASSO linear inverse solvers.
- `diagnostics.py`: rank, conditioning, singular values, and L-curve plotting.
- `research_analysis.py`: shared CSV loading, matrix diagnostics, inverse-solve, metric, and graph helpers for the scenario-file analysis scripts.
- `node_importance.py`: centrality, redundancy, and sensitivity importance.
- `effective_network.py`: geographic/topology clustering and reduced solves.
- `regional_search.py`: hierarchical region refinement.
- `visualisation.py`: topology, map-backed, failure-case, and heatmap plots.
- `legacy_scenario_evaluator.py`: implementation behind `evaluate_generated_scenarios.py` for pre-generated train/test CSV scenarios.
- `maintenance_strategy.py`: prototype maintenance scoring and recommendations.

## What It Does

The runner:

- loads the network graph, coordinates, pipe metadata, and hydraulic model;
- computes or loads the sensitivity matrix;
- simulates sparse single- and multi-leak scenarios;
- solves the inverse problem using OLS, Ridge, and LASSO;
- records localisation, magnitude, residual, sparsity, rank, and conditioning metrics;
- computes node importance and redundancy metrics;
- generates singular-value and L-curve ill-posedness diagnostics;
- clusters the network into geographic and topology-based effective networks;
- performs reduced cluster-level solve plus node-level refinement;
- runs a coarse-to-fine regional search;
- creates LASSO failure-case overlays;
- exports enhanced topology and map-backed visualisations;
- produces a simple maintenance-priority recommendation table.

## Key Outputs

Results:

- `results/ols_ridge_lasso_comparison.csv`
- `results/ols_ridge_lasso_summary.json`
- `results/node_importance.csv`
- `results/node_importance_summary.json`
- `results/ill_posedness_diagnostics.csv`
- `results/effective_network_results.csv`
- `results/node_to_cluster_map.csv`
- `results/regional_search_results.csv`
- `results/lasso_failure_cases.csv`
- `results/maintenance_recommendations.csv`
- `results/current/<dataset>/full_experiment/tables/research_pipeline_run_summary.json`

Figures:

- `figures/model_comparison_all_cases.png`
- `figures/model_comparison_<case>.png`
- `figures/node_importance_heatmap.png`
- `figures/node_importance_ranked.png`
- `figures/singular_values_<case>.png`
- `figures/l_curve_<case>.png`
- `figures/effective_network_clusters.png`
- `figures/effective_network_prediction_<case>.png`
- `figures/regional_search_steps_<case>.png`
- `figures/regional_search_final_<case>.png`
- `figures/lasso_failure_case_<id>.png`
- `figures/model_prediction_overlay_<id>.png`
- `figures/network_topology_enhanced.png`
- `figures/network_topology_enhanced_<case>.png`
- `figures/map_backed_prediction_<case>.png`
- `figures/map_backed_error_heatmap_<case>.png`
- `figures/maintenance_priority_map.png`

HTML:

- `html/map_backed_prediction_<case>.html`

## Scenario-File Research Analyses

These scripts analyse existing generated scenario folders without replacing the current pipeline. They expect the usual files: `sensitivity_A.npy`, `train.csv`, `test.csv`, optional `metadata.json`, and optional `network.json`.

Quick suite run:

```bash
python scripts/run_research_analysis_suite.py \
  --network data/current/titahi_bay_gloaming_hill_n45_sensors12/network.json \
  --scenario-dir data/current/titahi_bay_gloaming_hill_n45_sensors12/scenario_2leaks \
  --output-dir results/current/titahi_bay_gloaming_hill_n45_sensors12/research_analysis \
  --skip-demand-uncertainty \
  --skip-sensor-sweep
```

Single-analysis runs use the same entry point with `--only`:

```bash
python scripts/run_research_analysis_suite.py \
  --network data/current/titahi_bay_gloaming_hill_n45_sensors12/network.json \
  --scenario-dir data/current/titahi_bay_gloaming_hill_n45_sensors12/scenario_2leaks \
  --output-dir results/current/titahi_bay_gloaming_hill_n45_sensors12/research_analysis_identifiability_only \
  --only identifiability

python scripts/run_research_analysis_suite.py \
  --network data/current/titahi_bay_gloaming_hill_n45_sensors12/network.json \
  --scenario-dir data/current/titahi_bay_gloaming_hill_n45_sensors12/scenario_2leaks \
  --output-dir results/current/titahi_bay_gloaming_hill_n45_sensors12/research_analysis_ols_only \
  --only ols

python scripts/run_research_analysis_suite.py \
  --network data/current/titahi_bay_gloaming_hill_n45_sensors12/network.json \
  --scenario-dir data/current/titahi_bay_gloaming_hill_n45_sensors12/scenario_2leaks \
  --output-dir results/current/titahi_bay_gloaming_hill_n45_sensors12/research_analysis_lambda_only \
  --only lambda
```

The analysis outputs support dissertation claims as follows:

- Identifiability analysis reports rank, entropy effective rank, singular values, condition number, column norms, and highly correlated leak-node pairs.
- OLS variant analysis compares pseudoinverse OLS, clipped OLS, non-negative least squares, truncated SVD OLS, and Ridge reference predictions.
- Lambda sweep analysis produces Ridge/LASSO L-curves, accuracy and sparsity curves, and selected-lambda summaries.
- Sensor sweep analysis compares random, degree, greedy-rank, and greedy-conditioning placements.
- Demand uncertainty analysis recomputes `A` under perturbed assumed demands and evaluates robustness on the same test scenarios.
- Topology analysis joins degree, centrality, source distance, articulation status, and clustering coefficient to sensitivity observability and optional prediction errors.
- Refinement analysis evaluates the existing residual-based candidate refinement logic.
- Error-map plotting turns prediction CSVs into confusion, error-frequency, top-k success, and example true-vs-predicted network maps.

Interpretation guide:

- Rank is the number of independent sensor equations available in `A`; if it is much smaller than candidate-node count, the inverse problem is underdetermined.
- Effective rank is entropy-based and shows how many singular directions carry meaningful information, even when algebraic rank is nonzero.
- A large condition number means sensor noise or demand/model mismatch can strongly perturb reconstructed leaks.
- Fast singular-value decay means only a few leak-pattern directions are well observed.
- Low column norms mark weakly observable leak nodes.
- High absolute column correlations mark node pairs that produce similar sensor signatures and are likely to be confused.
- L-curve corners are practical compromises between fitting `Ax ~= y` and controlling the solution norm.
- Topology metrics help explain where poor observability or repeated errors arise, but should be interpreted alongside sensitivity metrics.

## Inverse Diagnostics: OLS Instability

Task 1 of the inverse diagnostics workflow is implemented as a standalone analysis, so it can be run without changing the existing hydraulic or model-evaluation pipeline.

Single dataset:

```bash
python scripts/diagnostics/analyze_ols_instability.py \
  --network data/current/titahi_bay_gloaming_hill_n45_sensors12/network.json \
  --scenario-dir data/current/titahi_bay_gloaming_hill_n45_sensors12/scenario_2leaks \
  --output-dir results/current/titahi_bay_gloaming_hill_n45_sensors12/inverse_diagnostics/ols_instability \
  --make-plots \
  --overwrite
```

All three current datasets:

```bash
python scripts/run_inverse_diagnostics.py \
  --make-plots \
  --overwrite
```

Current default datasets:

- `data/current/titahi_bay_gloaming_hill_n45_sensors8/`
- `data/current/titahi_bay_gloaming_hill_n45_sensors12/`
- `data/current/titahi_bay_gloaming_hill_n60_sensors12/`

The wrapper writes stage outputs under:

```text
results/current/<dataset>/inverse_diagnostics/ols_instability/
results/current/<dataset>/inverse_diagnostics/topology_analysis/
results/current/<dataset>/inverse_diagnostics/effective_network/
```

It also writes:

```text
results/current/inverse_diagnostics_summary.md
```

### OLS Instability Outputs

Tables:

- `config.json`: reproducibility record with dataset paths, seed, selected samples, timestamp, and git branch/hash when available.
- `ols_instability_summary.csv`: method-level residual, localisation, sparsity, rank, nullity, conditioning, and effective-rank summary.
- `ols_instability_summary.json`: matrix diagnostics, method summary, failure-case counts, and interpretation notes.
- `ols_per_sample_metrics.csv`: one row per method and test sample with true nodes, predicted top-k nodes, graph/geographic/euclidean error, residual norm, magnitude error, sparsity, support overlap, and top-k hit flags.
- `singular_values.csv`: singular values, relative singular values, and cumulative energy.
- `most_correlated_nodes.csv`: most similar node pairs by sensitivity-column signature, with graph and coordinate distances.
- `ols_failure_cases.csv`: curated examples where residual fit and localisation disagree.

Plots:

- `singular_values.png`: shows singular-value decay and effective observability.
- `cumulative_singular_energy.png`: shows how many singular directions explain most measured energy.
- `residual_vs_localisation_error.png`: the key plot for showing that low residual can still mean poor localisation.
- `condition_number_summary.png`: compact rank/nullity/effective-rank/conditioning evidence.
- `method_comparison_boxplots.png`: residual, graph-error, and leak-magnitude comparison across OLS variants and regularised references.
- `ols_prediction_sparsity.png`: shows how unstable OLS can spread leak mass over many nodes.
- `low_residual_bad_localisation_examples.png`: concrete sample reconstructions to bring to discussion meetings.

Notebook:

```text
inverse-model/notebooks/01_ols_instability_and_identifiability.ipynb
```

The notebook loads the generated CSVs and focuses the discussion on:

- why OLS is unstable;
- how much of `A` is actually observable;
- whether low residuals are misleading;
- which nodes are nearly indistinguishable;
- which plots and examples are strongest for discussion.

### Interpretation For Meetings

- If `num_unknowns` is much larger than `rank`, the inverse problem has a large null space. Many leak vectors can fit the same sensor residual.
- If entropy effective rank and 95% energy rank are small, most measurable information lives in only a few singular directions.
- If the condition number is large or infinite, small measurement noise and model mismatch can strongly change the OLS reconstruction.
- If `most_correlated_nodes.csv` contains node pairs with correlation near `1`, those nodes have nearly indistinguishable sensor signatures.
- If raw OLS has a lower residual than Ridge/LASSO but worse graph localisation, residual minimisation alone is not a defensible localisation objective.
- If truncated SVD or clipping improves localisation, the improvement is evidence that suppressing unstable directions can be more useful than fitting every measured component.

### Topology vs Localisation Failure

Single dataset:

```bash
python scripts/diagnostics/analyze_topology_vs_error.py \
  --network data/current/titahi_bay_gloaming_hill_n45_sensors12/network.json \
  --scenario-dir data/current/titahi_bay_gloaming_hill_n45_sensors12/scenario_2leaks \
  --output-dir results/current/titahi_bay_gloaming_hill_n45_sensors12/inverse_diagnostics/topology_analysis \
  --make-plots \
  --overwrite
```

Main outputs:

- `node_topology_error_analysis.csv`: one row per node with graph metrics, sensor-distance metrics, redundancy metrics, sensitivity observability, and node-level localisation error aggregates.
- `topology_metric_correlations.csv`: Pearson and Spearman correlations between topology/observability metrics and localisation outcomes.
- `commonly_confused_node_pairs.csv`: common true-node to predicted-node mistakes.
- `topology_error_summary.json`: high-error nodes, strongest correlations, and interpretation notes.
- `improved_network_topology_metrics.png`: topology map coloured by mean localisation error, with sensors, source node, leak candidates, and common confusion edges.
- `confusion_edges_on_network.png`: network plot focused on common confusion pairs.

Notebook:

```text
inverse-model/notebooks/02_topology_vs_localisation_failure.ipynb
```

Use this stage to answer whether high-error nodes are topologically special, whether distance from sensors explains error, whether sensitivity-column similarity explains confusion, and whether redundant regions create ambiguity.

### Effective Network / Regional Inverse

Single dataset:

```bash
python scripts/diagnostics/analyze_effective_network.py \
  --network data/current/titahi_bay_gloaming_hill_n45_sensors12/network.json \
  --scenario-dir data/current/titahi_bay_gloaming_hill_n45_sensors12/scenario_2leaks \
  --output-dir results/current/titahi_bay_gloaming_hill_n45_sensors12/inverse_diagnostics/effective_network \
  --make-plots \
  --overwrite
```

This stage sweeps topology/community, geographic, sensor-distance Voronoi, sensitivity-signature, and hybrid groupings across multiple cluster counts. It builds reduced sensitivity matrices with mean and sum aggregation, solves the region problem, then refines locally inside the top predicted regions.

Main outputs:

- `effective_network_summary.csv`: one row per grouping/count/aggregation/solver configuration.
- `effective_network_summary.json`: best configuration, failure modes, and interpretation notes.
- `effective_network_per_sample.csv`: per-sample regional top-k, local refinement, residual, error, sparsity, search-space reduction, and failure-mode metrics.
- `region_assignments.csv`: node-to-region mappings for every grouping/count.
- `cluster_count_sweep.csv`: same configuration-level sweep table, useful for plotting by cluster count.
- `region_confusion_matrix.csv`: true-region to predicted-region counts for the selected best configuration.
- `region_assignments_map.png`: best region assignment map.
- `cluster_count_vs_accuracy.png`, `cluster_count_vs_error.png`, `search_space_reduction.png`: sweep plots.
- `direct_vs_regional_refinement.png`: direct full-network inverse vs region-then-local refinement.
- `sample_region_refinement_examples.png`: high-error sample comparison examples.

Notebook:

```text
inverse-model/notebooks/03_effective_network_regional_inverse.ipynb
```

Use this stage to decide whether regional solving improves localisation, mainly improves interpretability, or mainly reduces the node-level search space.

## Assumptions

- The inverse measurement model is linearised as `y = A x`, where `A` is the finite-difference hydraulic sensitivity matrix and `x` is the leak vector.
- Sensor nodes are chosen deterministically using a graph-spread heuristic when explicit sensor lists are not supplied.
- Ridge and LASSO are constrained to non-negative leak magnitudes; OLS is left unconstrained to expose instability.
- Geographic clustering uses stored projected `x/y` coordinates. Map-backed plots use stored `lon/lat` coordinates.
- Cluster-level effective-network columns are mean sensitivity columns for nodes in each cluster, so the reduced leak parameter represents an average cluster response rather than a full hydraulic aggregation.
