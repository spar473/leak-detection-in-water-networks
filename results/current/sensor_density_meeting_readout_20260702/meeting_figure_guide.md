# Sensor-Density Meeting Readout Guide

Use this as the figure checklist for the supervisor meeting.

## Headline Results

- Completed scenario datasets: `16`.
- Node counts covered: `45, 60, 75, 100, 150`.
- Sensor-count scenarios: `n45_sensors6, n45_sensors8, n45_sensors12, n45_sensors15, n60_sensors8, n60_sensors12, n60_sensors16, n75_sensors10, n75_sensors15, n75_sensors20, n100_sensors12, n100_sensors20, n100_sensors25, n150_sensors18, n150_sensors30, n150_sensors36`.
- Raw placement rows containing node 0: `0`.
- Hardest current scenario-noisy NNLS case: `n150_sensors18`, mean graph error `8.96`, top-3 any-hit `0.08`.
- Best deployable clean NNLS reaches mean graph error `0.00` and top-3 any-hit `1.00` in `4` scenarios.
- Residual norm is diagnostic only. Do not present it as a localisation metric.
- `ambiguity_family_cover` and other ambiguity-targeted rows are diagnostic/oracle evidence, not deployable evidence.

## Figures

### 1. Scenario grid scope and difficulty

File: `figures/01_scenario_grid_scope_and_difficulty.png`

Purpose: Shows which node/sensor-count scenarios have been generated. Bubble labels are sensor density as a percentage of nodes; color is the current/reference NNLS mean graph error under scenario-noisy measurements.

Key finding: The grid now covers n45, n60, n75, n100, and n150. The n150 low-density case is the clearest stress point, which is useful because it starts to test scaling rather than only the small n45/n60 cases.

### 2. Current scenario-noisy localisation error

File: `figures/02_current_scenario_noisy_mean_graph_error.png`

Purpose: This is the main stress-test figure for the current/reference placement. It uses graph localisation error, not residual norm, so it directly measures how far the predicted leak set is from the true leak set on the network graph.

Key finding: The n150 scenarios dominate the noisy error. The hardest case is n150_sensors18 with mean graph error 8.96 and top-3 any-hit 0.08, showing that larger networks and low density are where the present model is weakest.

### 3. Current scenario-noisy top-3 success

File: `figures/03_current_scenario_noisy_top3_any_hit.png`

Purpose: Shows whether at least one true leak appears somewhere in the top three predicted nodes under noisy conditions. This complements mean graph error by giving an easier-to-explain hit-rate view.

Key finding: Top-3 success is strong in several n45 cases but drops badly in the n150 stress cases. n150_sensors18 reaches only 0.08, so the model is usually not putting either true leak in its top three predictions there.

### 4. Best deployable clean NNLS localisation error

File: `figures/04_best_deployable_clean_nnls_error.png`

Purpose: Compares only deployable placement strategies under clean NNLS. The cell labels name the winning deployable strategy. Diagnostic/oracle placements are excluded.

Key finding: Spread and degree placements produce several zero-error clean rows, especially n45_sensors12, n45_sensors15, n75_sensors15, and n75_sensors20. This is good evidence that sensor placement policy matters, but it still needs noisy validation before claiming deployment benefit.

### 5. Deployable clean gain versus current

File: `figures/05_deployable_clean_gain_vs_current.png`

Purpose: Shows the clean-error improvement from the best deployable placement relative to the current/reference placement. Positive values mean the deployable placement reduced mean graph error.

Key finding: The deployable gain is scenario-dependent. Some cells improve clearly, some are near zero, and some are negative. This is a useful supervisor discussion point: the next experiment should validate deployable placement under noisy conditions, not just clean NNLS.

### 6. Sensor-density trends

File: `figures/06_sensor_density_trends.png`

Purpose: Tracks error against sensor density rather than just raw sensor count. The left panel is current/reference under scenario noise; the right panel is best deployable clean NNLS.

Key finding: More sensors generally help, but the trend is not perfectly monotonic because each sensor count has its own generated network and scenario. This is a caveat to state clearly.

### 7. Deployable strategy family comparison

File: `figures/07_deployable_strategy_family_clean_nnls.png`

Purpose: Aggregates clean NNLS performance by deployable strategy family and node count. It is useful for explaining which placement families are worth deeper validation.

Key finding: Spread and degree are the strongest candidates for discussion. Random is less stable. This figure should be presented as clean-condition evidence, not as final deployment evidence.

### 8. Residual versus localisation diagnostic

File: `figures/08_residual_vs_localisation_diagnostic.png`

Purpose: Checks whether fit residuals align with graph localisation error across solver families. It is included to prevent over-interpreting residual norm.

Key finding: Residual norm does not replace graph localisation error. Keep this as a methodological caveat, especially if someone asks why low residual does not always mean good localisation.

### 9. Node-0 exclusion audit

File: `figures/09_node0_exclusion_audit.png`

Purpose: Verifies that the fixed source/reference node was excluded from generated placement rows after stabilization.

Key finding: All 16 generated scenarios show 0 raw placement rows containing node 0. This closes the known policy gap for the new grid.
