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

Best NNLS placement by mean graph error across all labelled rows: `current` (`current_reference`) with mean graph error `0.14`, top-3 any-hit `1.00`, effective rank `1.53`, and condition number `1.72e+03`.
Best deployable-generated NNLS row: `degree` with mean graph error `0.40`, top-3 any-hit `0.92`, effective rank `1.20`, and condition number `9.67e+03`.
Best diagnostic/oracle NNLS row: `ambiguity_family_cover` (`diagnostic_oracle`) with mean graph error `1.50` and top-3 any-hit `0.72`; this row is not deployable evidence.
Best overall placement/solver row: `current` (`current_reference`) + `nnls` with mean graph error `0.14` and top-3 any-hit `1.00`.
Current NNLS placement has mean graph error `0.14` and top-3 any-hit `1.00`; the best all-labelled NNLS row changes mean graph error by `0.00` hops.
Against deployable-generated NNLS rows only, the change from current NNLS is `-0.26` hops.
Current placement with actual scenario noisy measurements has NNLS mean graph error `1.42` and top-3 any-hit `0.72`.
Within the current placement, the best solver is `nnls` with mean graph error `0.14`. Solver-only gain from current NNLS is `0.00` hops; deployable placement-plus-solver gain is `-0.26` hops.
Solver choice is larger than deployable placement changes for this sweep.
Current metadata sensor rows versus the recomputed all-node sensitivity cache differ by max absolute `A` entry `3.06e-09`.

## Node 56 Ambiguity

Tracked node-56 ambiguity family: 43, 17, 10, 21, 19, 8, 35.

Lowest node-56-family correlation rows:
- `current` + `nnls`: family max corr `nan`, family top-1-to-56 rate `0.00`, attractor `34` count `1`.
- `degree` + `nnls`: family max corr `nan`, family top-1-to-56 rate `0.00`, attractor `36` count `1`.
- `spread` + `nnls`: family max corr `nan`, family top-1-to-56 rate `0.00`, attractor `35` count `1`.
- `random` + `nnls`: family max corr `nan`, family top-1-to-56 rate `0.00`, attractor `35` count `1`.
- `ambiguity_family_cover` + `nnls`: family max corr `nan`, family top-1-to-56 rate `0.00`, attractor `35` count `1`.
- `spread` + `ols_pinv_clipped`: family max corr `nan`, family top-1-to-56 rate `0.00`, attractor `41` count `1`.
- `spread` + `ols_pinv_raw`: family max corr `nan`, family top-1-to-56 rate `0.00`, attractor `41` count `1`.
- `spread` + `ridge`: family max corr `nan`, family top-1-to-56 rate `0.00`, attractor `41` count `1`.

Interpretation: if node-56-family max correlation drops but a different top-1 attractor appears, the ambiguity has shifted rather than disappeared. Treat lower correlation plus improved graph error/top-k rates as stronger evidence than residual reduction alone.

## Output Tables

- `sensor_sweep_summary.csv`: one row per placement/repeat/model.
- `sensor_placement_strategy_summary.csv`: repeat-aggregated strategy summary.
- `sensor_placement_singular_values.csv`: singular-value decay per placement/repeat.
