# Result Schemas

## Purpose

This file documents expected schemas for important result artifacts. Some files are optional because older runs did not produce every artifact. Tests should parse and validate present outputs without failing when optional folders are absent.

All new benchmark-style outputs should keep `dataset`, `model`, `measurement_mode`, and evidence labels explicit where they apply.

## Common Labels

### `measurement_mode`

Expected values include:

- `clean`;
- `scenario_noisy`;
- `demand_perturbed`;
- `demand_perturbed_plus_noise`;
- legacy `synthetic_noise` in older placement sweeps.

### `evidence_class`

Canonical values are:

- `current_reference`;
- `deployable_generated`;
- `diagnostic_ambiguity_targeted`;
- `diagnostic_oracle`;
- `unknown` for unclassified legacy rows.

Some legacy placement tables use `placement_evidence_class`; consolidated scorecards should expose canonical `evidence_class`.

## `metric_summary.csv`

Status: expected for future consolidated experiment outputs; not present in every current result folder.

Expected columns:

- `dataset`;
- `model`;
- `measurement_mode`;
- `evidence_class` where placement evidence applies;
- `mean_graph_distance`;
- `median_graph_distance`;
- `within_1_hop_accuracy`;
- `within_2_hop_accuracy`;
- `within_3_hop_accuracy`;
- `mean_geographic_error_m`;
- `median_geographic_error_m`;
- `top_1_accuracy`;
- `top_3_accuracy`;
- `top_5_accuracy`;
- `average_inspection_nodes_until_hit`;
- `mean_residual_norm`;
- `mean_sparsity`;
- `sample_count`;
- `seed`.

Current related outputs:

- `results/current/engineering_metric_visual_summary/engineering_metric_bundle.csv`;
- `results/current/engineering_metric_visual_summary/engineering_metric_per_case.csv`.

## `analysis_config.json`

Status: present for regional-refinement validation and expected for new analysis runs.

Expected fields:

- `timestamp_utc`;
- `network`;
- `scenario_dir`;
- `output_dir`;
- `dataset`;
- `seed`;
- `models`;
- `measurement_modes`;
- analysis-specific configuration blocks;
- optional `git` block with `branch` and `commit`.

## `failure_cases.csv`

Status: expected name for future consolidated failure outputs. Current runs may use names such as `lasso_failure_cases.csv`, `worsened_cases.csv`, `worst_degradations.csv`, or OLS-stage failure tables.

Expected columns:

- `dataset`;
- `model`;
- `measurement_mode`;
- `sample_id`;
- `true_leak_nodes`;
- `predicted_top_nodes`;
- `graph_error`;
- `geographic_error_m`;
- `top_3_hit`;
- `top_5_hit`;
- `residual_norm`;
- `failure_reason` or `case_status`;
- `evidence_class` where placement evidence applies.

## `sensor_placement_strategy_summary.csv`

Status: present in current sensor-placement and sensor-density outputs.

Expected columns:

- `dataset` for consolidated/new outputs;
- `sensor_count`;
- `placement`;
- `measurement_mode`;
- `model`;
- `placement_evidence_class` or `evidence_class`;
- `rank`;
- `nullity`;
- `effective_rank`;
- `condition_number`;
- `max_abs_column_correlation`;
- `mean_abs_column_correlation`;
- `mean_graph_localisation_error`;
- `median_graph_localisation_error`;
- `top1_any_hit_rate`;
- `top3_any_hit_rate`;
- `top5_any_hit_rate`;
- `top3_all_hit_rate`;
- `mean_residual_norm`;
- `mean_prediction_sparsity`;
- `eligible_sensor_candidate_count`;
- `fixed_source_reference_node`;
- `includes_fixed_source_reference_node0`;
- `sensor_nodes`.

Legacy per-dataset tables may lack `dataset` and use only `placement_evidence_class`.

## `sensor_sweep_summary.csv`

Status: present in current sensor-placement and sensor-density outputs.

Expected columns:

- `dataset` for consolidated/new outputs;
- `sensor_count`;
- `placement`;
- `repeat`;
- `sensor_nodes`;
- `placement_evidence_class` or `evidence_class`;
- `measurement_mode`;
- `model`;
- `rank`;
- `nullity`;
- `effective_rank`;
- `condition_number`;
- `singular_value_1`;
- `singular_value_last`;
- `max_abs_column_correlation`;
- `mean_abs_column_correlation`;
- `mean_graph_localisation_error`;
- `median_graph_localisation_error`;
- `top1_any_hit_rate`;
- `top3_any_hit_rate`;
- `top5_any_hit_rate`;
- `mean_residual_norm`;
- `median_residual_norm`;
- `mean_prediction_sparsity`;
- `includes_fixed_source_reference_node0`.

## `robustness_summary.csv`

Status: present under `results/current/robustness/n45_sensors12/`.

Expected columns:

- `dataset`;
- `model`;
- `measurement_mode`;
- `noise_level`;
- `demand_perturbation_level`;
- `mean_graph_error`;
- `median_graph_error`;
- `within_1_hop_accuracy`;
- `within_2_hop_accuracy`;
- `within_3_hop_accuracy`;
- `top_1_accuracy`;
- `top_3_accuracy`;
- `top_5_accuracy`;
- `mean_geographic_error_m`;
- `residual_norm`;
- `sparsity`;
- `ambiguity_top1`;
- `ambiguity_top3`;
- `ambiguity_top5`.

## `ambiguity_families.csv`

Status: expected for future consolidated ambiguity-family exports; not present in every current result folder.

Expected columns:

- `dataset`;
- `measurement_mode`;
- `threshold`;
- `family_id`;
- `family_nodes`;
- `family_size`;
- `max_abs_correlation`;
- `mean_abs_correlation`;
- `representative_node`;
- `nearest_sensor_distance_hops` where available;
- `evidence_class` if produced from a placement analysis.

Current ambiguity logic is implemented in `inverse-model/metrics/ambiguity.py`.

## `regional_refinement_summary.csv`

Status: present under regional-refinement validation outputs.

Expected columns:

- `dataset`;
- `model`;
- `measurement_mode`;
- `refinement_method`;
- `top_k`;
- `samples`;
- `mean_direct_graph_error`;
- `median_direct_graph_error`;
- `mean_refined_graph_error`;
- `median_refined_graph_error`;
- `mean_delta_graph_error`;
- `median_delta_graph_error`;
- `percent_improved`;
- `percent_unchanged`;
- `percent_worsened`;
- `worst_degradation`;
- `best_improvement`;
- `mean_direct_geographic_error_m`;
- `mean_refined_geographic_error_m`;
- `mean_delta_geographic_error_m`;
- `direct_within_1_hop`;
- `refined_within_1_hop`;
- `direct_within_2_hop`;
- `refined_within_2_hop`;
- `direct_within_3_hop`;
- `refined_within_3_hop`;
- `direct_top3`;
- `refined_top3`;
- `direct_top5`;
- `refined_top5`;
- `mean_direct_inspection_count`;
- `mean_refined_inspection_count`;
- `mean_direct_residual_norm`;
- `mean_refined_residual_norm`.

## `baseline_manifest.json`

Status: present at `results/current/baseline_manifest.json`.

Expected fields:

- `baseline_date`;
- `created_at`;
- `branch`;
- `commit`;
- `python_version`;
- `requirements_file`;
- `requirements_lock_file`;
- `test_command`;
- `working_tree_status_at_creation`;
- `datasets`;
- `results`;
- optional `reproduction_command`;
- `known_assumptions`;
- `known_limitations`;
- `missing_information`.

The manifest is an inventory and interpretation aid. It is not a substitute for result CSVs.
