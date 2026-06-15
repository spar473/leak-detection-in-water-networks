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

## Assumptions

- The inverse measurement model is linearised as `y = A x`, where `A` is the finite-difference hydraulic sensitivity matrix and `x` is the leak vector.
- Sensor nodes are chosen deterministically using a graph-spread heuristic when explicit sensor lists are not supplied.
- Ridge and LASSO are constrained to non-negative leak magnitudes; OLS is left unconstrained to expose instability.
- Geographic clustering uses stored projected `x/y` coordinates. Map-backed plots use stored `lon/lat` coordinates.
- Cluster-level effective-network columns are mean sensitivity columns for nodes in each cluster, so the reduced leak parameter represents an average cluster response rather than a full hydraulic aggregation.
