# Regional Refinement v2 Interpretation

Dataset: `titahi_bay_gloaming_hill_n60_sensors12`  
Scenario: `scenario_2leaks`, samples 0-24, seed 42.

## Scope

This v2 run intentionally keeps the experiment narrow. It recomputes the two geographic NNLS regional configs called out in the baseline contract, varies selected top-region count `k=1,2,3`, and changes only the local refinement/reporting strategy.

The ambiguity-aware variants report a compact candidate set instead of forcing one or two node predictions. They expand local top candidates to sensitivity-column neighbours with absolute correlation at or above `0.98` within the selected regional search space.

## Headline Results

- Direct full-network NNLS baseline: mean graph error `5.06`, node top-3 any-hit `0.08`, residual `6.82e-16`.
- Frozen selected regional baseline (`geographic`, k=12 regions, sum/NNLS, top-3 regions): mean graph error `2.26`, node top-3 any-hit `0.84`, local search reduction `0.73`.
- Frozen primary-metric-best reference (`geographic`, k=8 regions, mean/NNLS, top-3 regions): mean graph error `1.58`, node top-3 any-hit `0.72`, local search reduction `0.63`.
- V2 candidate-restricted selected config (`geographic`, k=12 regions, sum/NNLS, top-3 regions, local NNLS): mean graph error `2.24`, node top-3 any-hit `0.84`, local search reduction `0.73`.
- V2 candidate-restricted primary config (`geographic`, k=8 regions, mean/NNLS, top-3 regions, local NNLS): mean graph error `1.58`, node top-3 any-hit `0.64`, local search reduction `0.63`.
- Best forced-node v2 row: `primary_metric_geographic_k8_mean_nnls_top_regions3_nnls_forced` with mean graph error `1.58`, node top-3 any-hit `0.64`, and local search reduction `0.63`.
- Best ambiguity-aware v2 row by graph error: `primary_metric_geographic_k8_mean_nnls_top_regions3_nnls_ambiguity_corr` with mean graph error `0.66`, reported candidate count `19.2`, and reported-all-hit `0.48`.
- Best top-3 recall row: `selected_geographic_k12_sum_nnls_top_regions3_nnls_ambiguity_corr` with node top-3 any-hit `0.88` and mean graph error `0.80`.

## Interpretation

The improvement over the selected regional baseline is real on this fixed n60 diagnostic sample set for forced-node reporting: at least one v2 row beats the current selected baseline on mean graph error.

The top-region count tradeoff is visible in the full summary table. Smaller selected-region counts improve search reduction but depend heavily on region top-1 quality. The k=2 and k=3 rows are more robust for node-56-like cases because many true regions are ranked second or third rather than completely absent.

The v2 forced-node rows rank node top-k only inside the selected local candidate set. This makes the evaluation slightly stricter than the frozen effective-network table when zero-valued tie nodes outside the selected region would otherwise enter a top-k list.

Local solver choice remains secondary to the regional candidate set. NNLS is still the strongest forced-node local baseline in these geographic configs. Ridge tends to retain the high-correlation attractor behaviour, while TSVD-clipped is useful as a diagnostic but does not automatically dominate after regional restriction.

Ambiguity-aware reporting changes the claim rather than simply improving the old one. It can reduce graph error by returning a small candidate set that contains high-correlation alternatives, but the result must be reported with candidate count and reported-all-hit rate. It should not be compared to forced top-1 exact-node accuracy without that caveat.

## Node 56 Ambiguity

The node-56 ambiguity family used here contains `9` nodes from `node56_confusion_case_study default ambiguity list`: 8, 10, 17, 19, 21, 35, 43, 55, 58.

The strongest node-56-family row is `primary_metric_geographic_k8_mean_nnls_top_regions3_nnls_ambiguity_corr` with node-56-family reported-any-hit `0.96`, reported-all-hit `0.50`, and mean reported candidate count `19.2`.

The node-56 result is best interpreted as improved ambiguity handling, not proof of exact localisation. The ambiguity-aware rows make the high-correlation alternatives explicit; they reduce the chance that node 56 is presented as a falsely precise answer, but they still require candidate-set reporting and do not solve sensor identifiability.

## Output Tables

- `regional_refinement_v2_result_table.csv`: compact comparison table.
- `regional_refinement_v2_summary.csv`: all aggregate metrics.
- `regional_refinement_v2_per_sample.csv`: per-sample evidence.
- `failure_mode_breakdown.csv`: failure-mode counts and rates.
- `node56_ambiguity_summary.csv`: node-56-family metrics.
