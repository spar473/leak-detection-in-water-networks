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

### Regularisation-selection metadata

When a table or JSON file reports selected lambdas, TSVD ranks, ambiguity
thresholds, shortlist sizes, or score thresholds, prefer explicit fields such
as:

- `parameter_selection_method`;
- `parameter_selection_metric`;
- `parameter_selection_unit`;
- `parameter_selection_source`;
- `parameter_selection_uses_localisation_metrics`;
- `parameter_selection_noise_model`.

These fields separate residual-space tuning from localisation-validation tuning.
They also make clear that discrepancy-principle choices require an explicit
noise model, while most current P4P choices are validation or engineering-metric
conventions.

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
- `parameter_selection_method` where a selected regularisation or threshold is reported;
- `parameter_selection_metric` where a selected regularisation or threshold is reported;
- `parameter_selection_uses_localisation_metrics` where a selected regularisation or threshold is reported;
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

Status: present under `results/current/robustness/n45_sensors12/` and as the
expanded sensor-density-grid table
`results/current/methodology_deep_dive_20260710/noise_robustness_summary.csv`.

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

The expanded deep-dive summary keeps the metric mean under the base metric
name and adds repeat-distribution fields such as:

- `repeat_count`, `planned_repeats`, and `executed_repeats`;
- `<metric>_repeat_sd`;
- `<metric>_q05` and `<metric>_q95`;
- `noise_distribution` and `noise_scale_basis`;
- `demand_perturbation_implementation`;
- `model_mismatch_scope`.

## Methodology Deep-Dive Tables

Status: present under `results/current/methodology_deep_dive_20260710/`.

Primary tables are:

- `parameter_choice_grid_summary.csv`, including `selection_evidence_class`,
  `deployable_without_leak_labels`, and `selection_interpretation`;
- `uncertainty_calibration_grid.csv`, including candidate-set coverage and
  mean/p90 inspection burden;
- `uncertainty_calibrated_operating_points.csv`, including target coverage,
  target achievement, coverage shortfall, and calibration evidence class;
- `noise_robustness_representative_cases.csv`, including repeat-level seeds,
  solver status, and exact noise/proxy implementation labels;
- `local_linearity_summary.csv`, including accepted/attempted sample counts,
  hydraulic success rate, residual mismatch, Top-1 changes, and linear versus
  hydraulic graph error;
- `regional_refinement_method_summary.csv` and
  `iterative_refinement_interpretation.csv`;
- `methodology_key_findings.csv`, whose rows always include an evidence scope
  and interpretation caveat.

The synthetic uncertainty tables must not be interpreted as Bayesian posterior
or field-confidence outputs. Local-linearity rows with `hydraulic_failed` are
part of the evidence and must not be silently dropped from convergence-rate
reporting.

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

## `final_benchmark_scorecard.csv`

Status: present at `results/current/final_benchmark_scorecard.csv`.

Expected columns:

- `dataset`;
- `dataset_role`;
- `baseline_family`;
- `model`;
- `method_family`;
- `measurement_mode`;
- `evidence_class`;
- `sensor_count`;
- `node_count`;
- `sample_count`;
- `mean_graph_error`;
- `median_graph_error`;
- `within_1_hop`;
- `within_2_hop`;
- `within_3_hop`;
- `top1_hit_rate`;
- `top3_any_hit`;
- `top5_any_hit`;
- `mean_geographic_error_m`;
- `median_geographic_error_m`;
- `mean_residual_norm`;
- `median_residual_norm`;
- `candidate_count_mean`;
- `candidate_count_median`;
- `ambiguity_threshold`;
- `source_file`;
- `notes`.

`dataset_role` must distinguish fixed-baseline rows from sensor-density-grid rows.

## `regional_refinement_validation.csv`

Status: present at `results/current/regional_refinement_validation.csv`.

Expected columns:

- `dataset`;
- `node_count`;
- `sensor_count`;
- `measurement_mode`;
- `direct_model`;
- `regional_model`;
- `sample_count`;
- `mean_graph_error_direct`;
- `mean_graph_error_regional`;
- `median_graph_error_direct`;
- `median_graph_error_regional`;
- `within_2_hop_direct`;
- `within_2_hop_regional`;
- `top3_any_hit_direct`;
- `top3_any_hit_regional`;
- `top5_any_hit_direct`;
- `top5_any_hit_regional`;
- `mean_candidate_count_regional`;
- `true_node_retained_rate`;
- `mean_graph_error_delta`;
- `mean_residual_norm_direct`;
- `mean_residual_norm_regional`;
- `failure_mode_notes`;
- `source_file`.

Missing within-hop columns should remain empty/NaN if they cannot be reconstructed exactly from source rows.

## `ambiguity_threshold_sweep.csv`

Status: present at `results/current/ambiguity_threshold_sweep.csv`.

Expected columns:

- `dataset`;
- `model`;
- `measurement_mode`;
- `threshold`;
- `sample_count`;
- `coverage_rate`;
- `any_hit_rate`;
- `all_hit_rate`;
- `mean_candidate_count`;
- `median_candidate_count`;
- `p90_candidate_count`;
- `mean_graph_error_of_top_candidate`;
- `within_2_hop_of_top_candidate`;
- `notes`.

The current controlled threshold is cumulative absolute model-score mass. Candidate-count metrics must be non-negative.

## `sensor_placement_fairness_audit.csv`

Status: present at `results/current/sensor_placement_fairness_audit.csv`.

Expected columns:

- `dataset`;
- `dataset_dir`;
- `node_count`;
- `sensor_count`;
- `measurement_mode`;
- `model`;
- `placement`;
- `evidence_class`;
- `sensor_nodes`;
- `includes_node0_sensor`;
- `uses_clean_measurements`;
- `uses_scenario_noisy_measurements`;
- `uses_legacy_synthetic_noise`;
- `is_diagnostic_oracle`;
- `is_diagnostic_ambiguity_targeted`;
- `is_deployable_generated`;
- `is_current_reference`;
- `fair_comparison_group_size`;
- `invalid_if_compared_without_measurement_mode`;
- `invalid_if_compared_without_evidence_class`;
- `comparison_warning`;
- `source_file`.

Allowed `evidence_class` values are `current_reference`, `deployable_generated`, `diagnostic_ambiguity_targeted`, `diagnostic_oracle`, and `legacy_unclear`.

## `controlled_regional_refinement_validation.csv`

Status: present at `results/current/controlled_regional_refinement_validation.csv`.

Expected columns:

- `dataset`;
- `node_count`;
- `sensor_count`;
- `measurement_mode`;
- `model`;
- `refinement_method`;
- `top_k`;
- `sample_count`;
- `mean_graph_error_direct`;
- `mean_graph_error_refined`;
- `median_graph_error_direct`;
- `median_graph_error_refined`;
- `mean_delta_graph_error`;
- `mean_delta_graph_error_ci_low`;
- `mean_delta_graph_error_ci_high`;
- `percent_improved`;
- `percent_worsened`;
- `direct_top3`;
- `refined_top3`;
- `top3_delta`;
- `direct_top5`;
- `refined_top5`;
- `top5_delta`;
- `mean_inspection_count_direct`;
- `mean_inspection_count_refined`;
- `mean_delta_inspection_count`;
- `mean_delta_inspection_count_ci_low`;
- `mean_delta_inspection_count_ci_high`;
- `mean_residual_norm_direct`;
- `mean_residual_norm_refined`;
- `source_file`;
- `notes`.

Negative `mean_delta_graph_error` means regional refinement improved mean graph localisation error.

## `validation_confidence_intervals.csv`

Status: present at `results/current/validation_confidence_intervals.csv`.

Expected columns:

- `evidence_table`;
- `dataset`;
- `dataset_role`;
- `model`;
- `measurement_mode`;
- `metric`;
- `estimate`;
- `ci_low`;
- `ci_high`;
- `sample_count`;
- `method`;
- `source_file`;
- `notes`.

Current intervals are non-parametric bootstrap 95% intervals over available synthetic per-case rows.

## `ambiguity_threshold_policy.csv`

Status: present at `results/current/ambiguity_threshold_policy.csv`.

Expected columns:

- `policy_name`;
- `coverage_floor`;
- `candidate_count_cap`;
- `dataset`;
- `model`;
- `selected_threshold`;
- `coverage_rate`;
- `mean_candidate_count`;
- `p90_candidate_count`;
- `status`;
- `notes`.

Status values include `dataset_model_threshold_available`, `no_dataset_model_threshold`, `global_policy_available`, and `no_global_policy`.

## Grouped Evaluation Protocol Outputs

Status: present under
`results/next_phase/evaluation_protocol_20260711/`. The authoritative split and
selection rules are in `docs/EVALUATION_PROTOCOL.md`.

### `evaluation_config.yaml`

Records the protocol ID, split and bootstrap seeds, grouping unit, dataset and
measurement roles, lambda grid, selection policies, candidate targets,
tie-break rules, node-0 exclusion, and hydraulic-retry flag.

### `split_manifest.csv`

Required columns:

- `dataset`, `dataset_role`, `sample_id`, `scenario_id`, and `seed`;
- `measurement_mode` and `assigned_role`;
- `leak_count` and `true_leak_nodes`;
- `grouping_unit` and `split_generation_seed`;
- `source_partition` and `source_file`.

`assigned_role` is `training`, `calibration`, or `test`. Clean/noisy and solver
variants inherit the role of the underlying scenario grouping unit.

### `parameter_selection_results.csv`

Required column groups:

- identity: `dataset`, `dataset_role`, `model`, `measurement_mode`;
- selection: `parameter_selection_method`, `selection_policy`,
  `selected_parameter`, `selected_lambda`, `evaluation_role`,
  `calibration_metric`, `split_seed`, and `grouping_unit`;
- evidence: `leak_labels_used_for_selection`, `deployable_or_oracle`,
  `is_deployable`, and `source_file`;
- performance: sample count, mean/median graph distance, within-1/2/3-hop
  success, Top-1/3/5 complete support, geographic error, mean/p90 candidate
  burden, and residual norm;
- uncertainty and interpretation: graph/coverage confidence bounds,
  `confidence_interval_method`, `oracle_gap`, `calibration_target_status`,
  `target_status`, and `notes`.

`evaluation_role` is `calibration_selection`, `test_evaluation`, or
`oracle_diagnostic`. Oracle rows must have `is_deployable=false`.

### `candidate_uncertainty_results.csv`

Required column groups:

- identity and frozen model parameter;
- `target_coverage`, `rule_type`, `rule_parameter`, `evaluation_role`, and
  selection metadata;
- complete-support and any-hit coverage, coverage shortfall, target status,
  calibration target status, mean/median/p90 candidate count, Top-1 graph
  error, and within-2-hop success;
- deterministic coverage and burden confidence bounds;
- `policy_transferred_across_datasets`, `source_file`, and `notes`.

When calibration does not reach a target, `target_status` is
`target_not_achieved`; rule and test metric values remain missing.

### `hydraulic_failure_audit.csv`

Contains one row per saved representative hydraulic attempt. Required columns
cover dataset/network identity, scenario and leak support, multiplier, original
status, initial/final and scaled residuals, iterations, finite-state and
topology checks, source/demand balance, head extrema, condition number,
warm-start status, failure category, optional retry/result, source file, and
notes. Missing source diagnostics remain missing rather than being imputed.

## Phase 0 Python 3.12 reproduction-audit package

`results/next_phase/evaluation_protocol_20260711_py312_audit/` contains exactly
six artifacts and does not replace the frozen baseline package:

- `reproduction_config.yaml`: baseline commit, original and reproduced
  environments, comparison rules, and decision policy;
- `file_comparison.csv`: byte, parsed, shape, and normalised-path comparisons
  for the six baseline outputs;
- `parameter_selection_changes.csv`: the 179 rows whose selected parameters
  differ, with original and reproduced values;
- `candidate_policy_changes.csv`: original and reproduced feasibility and
  test-target counts for the two coverage levels;
- `reproduction_summary.json`: test status, environment-equivalence status,
  aggregate differences, and baseline-retention decision;
- `REPRODUCTION_READOUT.md`: bounded human-readable interpretation.

The valid terminal status is
`tests_passed_outputs_not_environment_equivalent`: it records a successful
test reproduction and a negative numerical-equivalence result separately.

## External leak and sensitivity validation package

`results/next_phase/external_hydraulic_validation_v1_leak_sensitivity/`
contains exactly 14 preregistered artifacts. The machine-readable core is:

- `validation_config.yaml`: frozen nodes, leak epsilon, thresholds, engine
  translation, expected shapes, and output inventory;
- `representative_cases.csv`: one row per representative leak with convergence,
  continuity, source-supply, head-response, flow-response, and pass fields;
- `representative_sensor_columns.csv`: one row per sensor and representative
  leak with local/EPANET response and sensitivity values;
- `full_sensitivity_local.npy`, `full_sensitivity_epanet.npy`, and
  `full_sensitivity_difference.npy`: aligned finite `12 x 44` arrays;
- `full_column_metrics.csv`: one row per non-source node with normalised MAE,
  normalised maximum error, and cosine similarity;
- `singular_values.csv`: aligned singular values and differences;
- `validation_summary.json`: attempt history, representative checks, full
  metrics, threshold checks, gate state, failure classification, and cache
  provenance;
- `VALIDATION_READOUT.md`: human-readable gate result and decision boundary.

The four files under `figures/` are derived visual checks. A failed
`saved_local_cache_matches_current_solver` check keeps the overall full gate
closed even when every external-engine physics check passes.

## External-truth inverse validation package

`results/next_phase/external_hydraulic_validation_v1_inverse/` contains exactly
12 preregistered artifacts:

- `validation_config.yaml`: frozen cases, scopes, solvers, Ridge alpha, ranking
  rule, row count, and claim boundary;
- `current_solver_sensitivity_A.npy` and `epanet_sensitivity_A.npy`: byte copies
  of the aligned Phase 1D matrices, not replacements for the historical cache;
- `external_measurements.npy`: 44 noiseless EPANET single-leak response columns;
- `matrix_provenance.json`: source and copy hashes, source paths, node/sensor
  alignment, legacy-cache policy, and solver-source hashes;
- `per_case_localisation.csv`: 216 rows covering scope, truth, matrix, method,
  Top-k results, graph error, residual, rate error, and ordered predictions;
- `aggregate_localisation.csv`: eight scope/matrix/method summaries;
- `comparison_summary.json`: completion checks, aggregates, paired local-minus-
  EPANET comparisons, and the claim boundary;
- `PHASE1E_READOUT.md`: human-readable result;
- three figures comparing Top-1 accuracy, graph error, and paired outcomes.

## Phase 1 pairwise ambiguity supplement

`results/next_phase/external_hydraulic_validation_v1_ambiguity/` contains
exactly 11 derived artifacts:

- `analysis_config.yaml`: input package, node alignment, thresholds, evidence
  class, and output inventory;
- `local_pairwise_cosine.npy`, `epanet_pairwise_cosine.npy`, and
  `pairwise_cosine_difference.npy`: aligned `44 x 44` pairwise structures;
- `pairwise_ambiguity_pairs.csv`: one row for each of 946 unique node pairs;
- `nearest_neighbour_comparison.csv`: nearest ambiguity neighbour and cosine
  for each non-source node in both engines;
- `threshold_set_comparison.csv`: pair counts and set overlap at 0.95, 0.98,
  0.995, and 0.999;
- `ambiguity_summary.json`: aggregate differences and diagnostic status;
- `AMBIGUITY_READOUT.md`: human-readable interpretation;
- two figures for heatmaps and difference/threshold summaries.

Its evidence class is `post_hoc_diagnostic`. Thresholds are comparison levels,
not preregistered Phase 1 gates.

## Phase 2 hydraulic numerical-stability package

Status: present under
`results/next_phase/hydraulic_numerical_stability_v1/`. The authoritative
contract is `docs/HYDRAULIC_NUMERICAL_STABILITY_PROTOCOL.md`.

### `network_manifest.csv`

Contains five frozen GIS-snapshot rows and seven generated-network rows. Network
rows include hashes, seed, node/edge/cycle/bridge counts, source-distance and
demand summaries, structural validity, generator baseline status, and bounded
artifact count.

### `case_manifest.csv`

Contains exactly 77 rows: eleven ordered cases for each of seven sizes. Required
fields include `attempt_id`, `network_size`, `case_order`, `case_id`,
`case_type`, support nodes, rates, total rate, source distances, selection rule,
and evidence class.

### `attempt_diagnostics.csv`

Contains one row per frozen baseline attempt. Required field groups cover:

- identity, support, evidence class, and network hash;
- backend success, integer status, message, and function-evaluation count;
- primary convergence and failure taxonomy;
- initial/final raw and scaled continuity residuals;
- energy and source-balance checks;
- finite state, head/flow extrema, and near-zero-flow counts;
- MINPACK R-factor availability, rank, condition, and singular values;
- `qtf` diagnostics;
- elapsed time, warnings, and explicit warm-start/continuation/retry status.

`exact_iteration_count` and `exact_trust_region_step_norm` remain missing because
SciPy MINPACK `hybr` does not expose them.

### Evaluation and state tables

- `function_evaluation_history.csv` retains every residual-function evaluation,
  including trial heads and evaluation-to-evaluation step norms. It must not be
  labelled an iteration history.
- `node_states.csv` retains initial/final heads, demands, continuity residuals,
  support membership, and source distance.
- `pipe_states.csv` retains endpoints, bridge status, resistance, initial/final
  flow and head difference, and finite status.

### Summaries and comparisons

- `convergence_by_size.csv`: exact denominators, convergence rates, nfev,
  residual, condition, runtime, and frozen degradation classification;
- `failure_taxonomy.csv`: size-by-category attempt counts;
- `intervention_attempts.csv`: all 231 one-factor intervention attempts;
- `intervention_comparison.csv`: paired convergence, recovered/lost cases,
  residual, nfev, and runtime summaries;
- `epanet_diagnostic_comparison.csv`: 33 fixed cases with local/EPANET status,
  continuity, classification, agreement, and runtime;
- `epanet_full_size_supplement_protocol.yaml`: frozen post-closeout
  completeness contract, parent hashes, all-size case policy, metrics,
  thresholds, and claim boundary;
- `epanet_full_size_diagnostic_comparison.csv`: 77 all-size cases under the
  unchanged EPANET translation and classification contract;
- `epanet_full_size_summary.json`: all-size counts, classifications, maximum
  continuity residual, and original-table preservation flag;
- `phase2_summary.json`: final decision, best bounded intervention, EPANET
  classification counts, claim boundary, and preservation checks;
- `reproduction_audit.json`: scientific equality, exact-file, hydraulic-network,
  figure, and nonhydraulic material-label comparisons.

### Phase 2 publication figure package

`results/next_phase/phase2_publication_figures/` contains five figure stems in
450-dpi PNG and vector PDF/SVG formats, plus `FIGURE_GUIDE.md` and
`figure_manifest.json`. The manifest records source hashes, controlled
denominators, full-size independent-engine coverage, output formats, and the
claim boundary. The suite is generated only by
`scripts/build_phase2_publication_figures.py`.

## Numerically verified topology-prior workstream

Status: authoritative index under
`results/workstreams/numerically_verified_topology_prior_replication_v1/RESULT_INDEX.json`.
Historical Phase 4 machine outputs are not substituted for these schemas.

### Solver validity cases

`solver_validity_final_v4/solver_validation_cases.csv` contains one row per
retained exact-fit, bounded-grid, unrestricted-grid, or adversarial case.
Required groups are identity and leak view; objective parameters and scaling;
backend/reference status; data and augmented residuals; objective components;
normalised KKT or unrestricted stationarity; projected gradients; coefficient,
prediction, ranking, support, and objective gaps; exact-fit requirement; and
`validity_pass` plus a semicolon-delimited failure reason. The paired NPZ stores
production/reference coefficients, gradients, and truth vectors with explicit
lengths.

### Calibration package

Each view under `replication_final_v3/<view>/calibration/` contains:

- `calibration_grid_summary.csv`: dataset, seed, size, sensor count, inverse
  space, measurement mode, method, lambda/gamma, attempted/valid solve counts,
  and every selection metric;
- `calibration_selections.csv`: exactly one selected configuration for each
  dataset/space/mode/method cell, chosen by the frozen ordering;
- `calibration_validity.json`: attempted, valid, and failed solve totals; a
  nonzero failure count blocks selection freezing;
- `calibration_selection_snapshot.json`: grid, selection, validity, and
  per-dataset artifact hashes with `test_files_read: false`;
- `per_solve/*.csv.gz` and `*.npz`: scalar diagnostics/metrics and aligned
  production/reference coefficient, gradient, and truth vectors.

### Corrected test package

Each view under `replication_final_v3/<view>/test/` contains an authorization
record, compressed per-solve diagnostics/vectors, `test_results.csv.gz`, and a
completion record. Test rows include full identity and selected parameters;
backend/reference status; objective, residual, KKT/stationarity, and comparison
diagnostics; localisation, matched multi-leak, support, reconstruction,
mass-distribution, roughness/entropy, and inspection-burden metrics; and an
explicit validity state. Failed rows remain in attempted denominators.

### Analysis and audit tables

`analysis_final/` contains pooled, dataset, seed, size, and common-support method
summaries; case-, dataset-, seed-, size-, and common-support paired effects;
5,000-replicate seed-cluster descriptive intervals; failure counts;
calibration-transfer and selection-distribution tables; and predeclared
oversmoothing/mechanism cases. Positive paired effects always mean Graph
Positive Ridge is better than the named comparator.

`invalidated_vs_corrected_audit/` retains reconstructed invalidated
coefficients, recomputed validity, coefficient/prediction/ranking/support
differences, selection changes, effect-direction changes, and claim
consequences. These rows have diagnostic evidence status only.

### Separate sensitivity-matrix robustness package

`sensitivity_matrix_robustness_v2/` stores alternative matrix packages keyed by
network, demand multiplier, and finite-difference step; column stability,
matrix norm and correlation changes; hydraulic generation attempts/failures;
independently simulated local-linearity mismatches; and frozen-selection inverse
metrics. Unavailable inversions caused by failed hydraulic columns are explicit
invalid rows and are not mixed into the primary fixed-matrix estimand.

### Completion supplement

`completion_supplement_v3/` is the authoritative non-retuning package derived
only from frozen outputs. `FINAL_WORKSTREAM_REPORT.md` follows the required
25-section report contract exactly. `COMPLETION_AUDIT.csv` maps protocol sections to evidence and
separates scientific completion from pending external publication;
`COMPLETION_AUDIT.json` records counts and no-rerun flags. The `figures/`
directory contains PNG/SVG pairs for all five required main figures and the five
supplementary families absent from the original build. The separate sensitivity
study retains the sixth required supplementary figure.

`SUPPLEMENT_MANIFEST.json` records the builder source hash and each supplement
artifact's byte count and SHA-256. It must declare
`frozen_experiment_outputs_modified: false` and `corrected_test_rerun: false`.

`completion_supplement_v1/` and `completion_supplement_v2/` are preserved,
explicitly superseded reporting attempts. Their `SUPERSEDED_READOUT.md` files
identify the missing main-figure facets and solver-plot display limitation,
respectively; neither directory is an authoritative completion claim.
