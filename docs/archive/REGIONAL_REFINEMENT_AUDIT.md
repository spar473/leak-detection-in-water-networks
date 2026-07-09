# Regional Refinement Audit

This audit covers the current regional and effective-network refinement paths in the P4P leak-localisation repository. The core comparison remains:

`y = A @ x + noise`

where `A` is the sensor sensitivity matrix, `x` is a sparse non-negative nodal leak vector, and `y` is the sensor residual vector.

## Current Refinement Methods

### Top-k residual refinement

- Implementation: `inverse-model/refinement.py`.
- Entry points: `refine_candidates`, `refine_prediction_dict`, `candidate_trials_to_rows`.
- Method type: direct solver refinement.
- Required inputs: full sensitivity matrix `A`, sample residual matrix/vector `y`, direct model prediction `x_pred`, candidate count `k`, leak count, and non-negativity setting.
- Operation: treat the direct model as a candidate generator, enumerate candidate node sets from the top-k predicted nodes, fit leak rates with least squares or a tiny active-set NNLS solve, and select the set with lowest residual norm.
- Outputs produced: refined nodal prediction array and candidate-trial diagnostics containing candidate nodes, candidate rates, source scores, and residual norm.
- Measurement mode: operates on whatever `y` is passed. Existing callers must preserve whether `y` is clean, scenario-noisy, or demand-perturbed.
- Caveat: residual fit can improve while graph localisation worsens. This path must be evaluated with before/after localisation metrics, not residual norm alone.

### Effective-network clustering

- Implementation: `scripts/research_pipeline/effective_network.py` and `scripts/research_pipeline/effective_network_deep_analysis.py`.
- CLI entry: `scripts/diagnostics/analyze_effective_network.py`.
- Method type: cluster-level/effective-network prediction with optional local refinement inside selected regions.
- Required inputs: parsed `NetworkData`, sensitivity matrix `A`, measurements `y`, truth `x_true`, node ids, sensor nodes, grouping method, cluster count, aggregation mode, solver, and selected top-region count.
- Operation: build node-to-region groupings, reduce `A` into region columns using mean or sum aggregation, solve the reduced inverse problem, select top regions, solve locally within the selected node set, and compare against direct full-network baselines.
- Outputs produced by the current deep analysis: `effective_network_summary.csv`, `effective_network_per_sample.csv`, `direct_baseline_metrics.csv`, `region_assignments.csv`, `region_confusion_matrix.csv`, plots, and config JSON.
- Measurement mode: current loader defaults to noisy columns when `head_noisy_*` exists. Older outputs therefore need their config inspected before comparing with clean rows.
- Caveat: existing summaries rank configurations by top-k hit rates and graph error, but they do not by themselves prove a refinement method is uniformly beneficial. Per-sample worsened cases must remain visible.

### Recursive regional search

- Implementation: `scripts/research_pipeline/regional_search.py`.
- Method type: recursive regional search.
- Required inputs: network, `A`, one measurement vector `y`, cluster count, top-k regions, max depth, minimum region size, solver type, and seed.
- Operation: repeatedly cluster the active candidate node set, solve a reduced inverse problem, keep the top regions, and finally solve locally within the remaining candidates.
- Outputs produced: in-memory result containing predicted node, final candidate nodes, selected-region steps, and solver type; plotting helper can create a regional search map.
- Measurement mode: operates on the supplied `y`; it does not label clean/noisy mode internally.
- Caveat: the current helper is narrower than the deep-analysis scripts and is not yet a full benchmark harness.

### Regional refinement v2

- Implementation: `scripts/diagnostics/analyze_regional_refinement_v2.py`.
- Method type: cluster-level regional refinement plus local candidate reporting.
- Required inputs: network JSON, scenario directory with `sensitivity_A.npy` and `test.csv`, region configs, local solvers, reporting modes, top-region counts, ambiguity correlation thresholds, and optional reference effective-network summary.
- Operation: recompute two geographic NNLS region configs, evaluate direct baselines, vary selected top-region count and local solver, and optionally expand reported candidates using sensitivity-column correlation.
- Outputs produced: `regional_refinement_v2_per_sample.csv`, `regional_refinement_v2_summary.csv`, `regional_refinement_v2_result_table.csv`, `failure_mode_breakdown.csv`, `node56_ambiguity_summary.csv`, `config.json`, and `regional_refinement_v2_interpretation.md`.
- Measurement mode: current script uses the shared scenario loader, which chooses `head_noisy_*` when present. Results should be treated as scenario-noisy unless a config proves otherwise.
- Caveat: ambiguity-aware rows change the claim from forced-node localisation to candidate-set reporting. They are diagnostic and should not be mixed with forced exact-node results.

### Research orchestration

- Implementation: `scripts/run_inverse_diagnostics.py`.
- Method type: orchestration of OLS instability, topology analysis, and effective-network diagnostics.
- Required inputs: data root, results root, dataset names, stage list, model lists, cluster config, seed, and optional max sample count.
- Outputs produced: per-dataset inverse diagnostics under `results/current/<dataset>/inverse_diagnostics/` and a generated `inverse_diagnostics_summary.md`.
- Measurement mode: inherited from the stage scripts. Effective-network and regional outputs need explicit config review before clean/noisy comparisons.
- Caveat: this script summarizes existing stage outputs. It is not a controlled before/after regional-refinement validation protocol by itself.

## Existing Result Caveats

- Existing effective-network and regional-v2 diagnostics under `results/current/*/inverse_diagnostics/` include useful evidence, but not every row is a clean same-sample before/after validation.
- Some current loaders prefer `head_noisy_*` over `head_*` when both exist. Clean rows must not be compared directly against scenario-noisy rows.
- Regional methods can reduce search space and improve mean graph error while still worsening individual cases.
- Ambiguity-aware reporting may reduce graph distance by returning larger candidate sets. That is useful diagnostic evidence, not deployable forced-node evidence unless candidate count and inspection cost are included.
- Residual norm is a fit diagnostic. It is not the headline localisation metric.
- Exact Top-1 is strict and useful, but engineering assessment should include graph/geographic error, within-hop success, Top-3/Top-5 shortlist success, inspection cost, and ambiguity-aware success where available.

## Validation Protocol

The validation protocol added in `scripts/validate_regional_refinement.py` compares:

1. Direct inverse prediction.
2. Top-k residual candidate refinement.
3. Effective-network/cluster-level regional refinement.
4. Regional refinement v2-style candidate-restricted local solve.
5. Optional ambiguity-family candidate expansion when requested.

For each row, the script keeps the same:

- dataset;
- sample id;
- model;
- measurement mode;
- current sensor placement;
- leak count.

The script records:

- mean and median graph error before/after;
- mean geographic error before/after;
- within-1-hop, within-2-hop, and within-3-hop success;
- Top-3 and Top-5 success;
- inspection count before/after;
- residual norm before/after;
- percent improved, unchanged, and worsened;
- worst degradation and best improvement;
- explicit improved, worsened, and unchanged case files.

## What Would Count As Success

Regional refinement should only be called successful for a specific dataset/model/measurement-mode/refinement configuration when:

- mean and median graph-error deltas are non-positive and preferably clearly negative;
- percent improved is materially larger than percent worsened;
- worst degradations are small or explainable;
- geographic error and within-hop success do not contradict the graph-error conclusion;
- Top-3/Top-5 shortlist success and inspection count improve or remain acceptable;
- residual norm is interpreted only as supporting diagnostic evidence;
- diagnostic/oracle ambiguity rows are reported separately from deployable forced-node rows.

If a method improves the mean but worsens a large minority of samples, the correct conclusion is mixed performance, not validated improvement.
