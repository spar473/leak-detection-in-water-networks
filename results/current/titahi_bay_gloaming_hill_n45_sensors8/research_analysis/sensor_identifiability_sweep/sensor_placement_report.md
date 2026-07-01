# Sensor Placement Sweep

This sweep reuses the scenario leak vectors and recomputes ideal clean measurements from the all-node sensitivity matrix for each sensor placement. Optional `scenario_noisy` rows are included only for the current placement because alternative sensor layouts do not have observed test CSV measurements.

## Scope

- Primary dataset: current scenario passed to the runner.
- Current placement is compared with random, degree, greedy-rank, greedy-conditioning, topology-spread, and node-56 ambiguity-reduction placements when requested.
- Generated placement candidates exclude node 0, the fixed source/reference node; current placements are evaluated as-is and explicitly flagged if they include it.
- Placement rows are labelled as `current_reference`, `deployable_generated`, `diagnostic_ambiguity_targeted`, or `diagnostic_oracle`; oracle rows such as `ambiguity_family_cover` are not deployment evidence.
- Graph localisation error and top-k hit rates are computed on the same test leak samples.
- The headline comparison below uses `measurement_mode=clean` unless only another mode is available.

## Key Result

Best NNLS placement by mean graph error across all labelled rows: `greedy_condition` (`deployable_generated`) with mean graph error `0.00`, top-3 any-hit `1.00`, effective rank `1.85`, and condition number `1.93e+03`.
Best deployable-generated NNLS row: `greedy_condition` with mean graph error `0.00`, top-3 any-hit `1.00`, effective rank `1.85`, and condition number `1.93e+03`.
Best overall placement/solver row: `greedy_condition` (`deployable_generated`) + `nnls` with mean graph error `0.00` and top-3 any-hit `1.00`.
Current metadata sensor rows versus the recomputed all-node sensitivity cache differ by max absolute `A` entry `3.06e-09`.

## Node 56 Ambiguity

Tracked node-56 ambiguity family: 43, 17, 10, 21, 19, 8, 35.
Interpret this as a configured fixed-ID diagnostic unless the node-56 family has been re-derived for the current graph; on expanded graph sizes, matching node IDs do not by themselves prove the same physical ambiguity as the original n60 case.

Lowest node-56-family correlation rows:
- `degree` + `nnls`: family max corr `nan`, family top-1-to-56 rate `0.00`, attractor `35` count `1`.
- `degree` + `nnls`: family max corr `nan`, family top-1-to-56 rate `0.00`, attractor `35` count `1`.
- `greedy_condition` + `nnls`: family max corr `nan`, family top-1-to-56 rate `0.00`, attractor `35` count `1`.
- `greedy_rank` + `nnls`: family max corr `nan`, family top-1-to-56 rate `0.00`, attractor `35` count `1`.
- `random` + `nnls`: family max corr `nan`, family top-1-to-56 rate `0.00`, attractor `35` count `1`.
- `degree` + `nnls`: family max corr `nan`, family top-1-to-56 rate `0.00`, attractor `35` count `1`.
- `degree` + `ols_pinv_clipped`: family max corr `nan`, family top-1-to-56 rate `0.00`, attractor `35` count `1`.
- `degree` + `ols_pinv_raw`: family max corr `nan`, family top-1-to-56 rate `0.00`, attractor `35` count `1`.

Interpretation: if node-56-family max correlation drops but a different top-1 attractor appears, the ambiguity has shifted rather than disappeared. Treat lower correlation plus improved graph error/top-k rates as stronger evidence than residual reduction alone.

## Output Tables

- `sensor_sweep_summary.csv`: one row per placement/repeat/model.
- `sensor_placement_strategy_summary.csv`: repeat-aggregated strategy summary.
- `sensor_placement_singular_values.csv`: singular-value decay per placement/repeat.
