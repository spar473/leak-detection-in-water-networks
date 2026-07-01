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

Best NNLS placement by mean graph error across all labelled rows: `degree` (`deployable_generated`) with mean graph error `0.58`, top-3 any-hit `0.84`, effective rank `1.06`, and condition number `3.25e+05`.
Best deployable-generated NNLS row: `degree` with mean graph error `0.58`, top-3 any-hit `0.84`, effective rank `1.06`, and condition number `3.25e+05`.
Best diagnostic/oracle NNLS row: `ambiguity_family_cover` (`diagnostic_oracle`) with mean graph error `1.20` and top-3 any-hit `0.68`; this row is not deployable evidence.
Best overall placement/solver row: `degree` (`deployable_generated`) + `nnls` with mean graph error `0.58` and top-3 any-hit `0.84`.
Current NNLS placement has mean graph error `0.60` and top-3 any-hit `0.88`; the best all-labelled NNLS row changes mean graph error by `0.02` hops.
Against deployable-generated NNLS rows only, the change from current NNLS is `0.02` hops.
Current placement with actual scenario noisy measurements has NNLS mean graph error `2.38` and top-3 any-hit `0.44`.
Within the current placement, the best solver is `nnls` with mean graph error `0.60`. Solver-only gain from current NNLS is `0.00` hops; deployable placement-plus-solver gain is `0.02` hops.
Deployable placement and solver changes are comparable or both small in this sweep.
Current metadata sensor rows versus the recomputed all-node sensitivity cache differ by max absolute `A` entry `0`.

## Node 56 Ambiguity

Tracked node-56 ambiguity family: 43, 17, 10, 21, 19, 58, 8, 55, 35.
Interpret this as a configured fixed-ID diagnostic unless the node-56 family has been re-derived for the current graph; on expanded graph sizes, matching node IDs do not by themselves prove the same physical ambiguity as the original n60 case.
Node-56-family max absolute correlation is `0.999994` for current clean NNLS and `0.999986` for the lowest-correlation clean row (`ambiguity_family_cover` + `nnls`), so the ambiguity is `essentially unchanged` by placement alone.
The dominant node-56-family top-1 attractor in that row is node `35`, so any improvement should be read as a shifted ambiguity unless graph error and top-k rates also improve.

Lowest node-56-family correlation rows:
- `ambiguity_family_cover` + `nnls`: family max corr `0.999986`, family top-1-to-56 rate `0.00`, attractor `35` count `3`.
- `ambiguity_family_cover` + `ols_pinv_raw`: family max corr `0.999986`, family top-1-to-56 rate `0.00`, attractor `35` count `3`.
- `ambiguity_family_cover` + `ridge`: family max corr `0.999986`, family top-1-to-56 rate `0.00`, attractor `35` count `3`.
- `ambiguity_family_cover` + `ols_pinv_clipped`: family max corr `0.999986`, family top-1-to-56 rate `0.00`, attractor `35` count `3`.
- `ambiguity_family_cover` + `tsvd_k8_clipped`: family max corr `0.999986`, family top-1-to-56 rate `0.00`, attractor `45` count `3`.
- `greedy_condition` + `nnls`: family max corr `0.999987`, family top-1-to-56 rate `0.00`, attractor `44` count `4`.
- `greedy_rank` + `nnls`: family max corr `0.999987`, family top-1-to-56 rate `0.00`, attractor `44` count `4`.
- `greedy_condition` + `ols_pinv_raw`: family max corr `0.999987`, family top-1-to-56 rate `0.00`, attractor `44` count `3`.

Interpretation: if node-56-family max correlation drops but a different top-1 attractor appears, the ambiguity has shifted rather than disappeared. Treat lower correlation plus improved graph error/top-k rates as stronger evidence than residual reduction alone.

## Output Tables

- `sensor_sweep_summary.csv`: one row per placement/repeat/model.
- `sensor_placement_strategy_summary.csv`: repeat-aggregated strategy summary.
- `sensor_placement_singular_values.csv`: singular-value decay per placement/repeat.
