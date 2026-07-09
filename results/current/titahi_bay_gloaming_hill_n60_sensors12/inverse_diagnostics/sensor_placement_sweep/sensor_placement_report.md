# Sensor Placement Sweep

This sweep reuses the scenario leak vectors and recomputes ideal clean measurements from the all-node sensitivity matrix for each sensor placement. Optional `scenario_noisy` rows are included only for the current placement because alternative sensor layouts do not have observed test CSV measurements.

## Scope

- Primary dataset: current scenario passed to the runner.
- Current placement is compared with random, degree, greedy-rank, greedy-conditioning, topology-spread, and node-56 ambiguity-reduction placements when requested.
- Graph localisation error and top-k hit rates are computed on the same test leak samples.
- The headline comparison below uses `measurement_mode=clean` unless only another mode is available.

## Key Result

Best NNLS placement by mean graph error: `ambiguity_family_cover` with mean graph error `0.30`, top-3 any-hit `1.00`, effective rank `1.11`, and condition number `inf`.
Best overall placement/solver row: `ambiguity_family_cover` + `nnls` with mean graph error `0.30` and top-3 any-hit `1.00`.
Current NNLS placement has mean graph error `1.84` and top-3 any-hit `0.48`; the best NNLS placement changes mean graph error by `1.54` hops.
Current placement with actual scenario noisy measurements has NNLS mean graph error `5.08` and top-3 any-hit `0.08`.
Within the current placement, the best solver is `nnls` with mean graph error `1.84`. Solver-only gain from current NNLS is `0.00` hops; placement-plus-solver gain is `1.54` hops.
Placement changes are larger than solver-only changes for this sweep.
Current metadata sensor rows versus the recomputed all-node sensitivity cache differ by max absolute `A` entry `1.3e-05`.

## Node 56 Ambiguity

Tracked node-56 ambiguity family: 43, 17, 10, 21, 19, 58, 8, 55, 35.
Node-56-family max absolute correlation is `0.999993` for current clean NNLS and `0.999958` for the lowest-correlation clean row (`greedy_condition` + `nnls`), so the ambiguity is `essentially unchanged` by placement alone.
The dominant node-56-family top-1 attractor in that row is node `26`, so any improvement should be read as a shifted ambiguity unless graph error and top-k rates also improve.

Lowest node-56-family correlation rows:
- `greedy_condition` + `nnls`: family max corr `0.999958`, family top-1-to-56 rate `0.00`, attractor `26` count `7`.
- `greedy_rank` + `nnls`: family max corr `0.999958`, family top-1-to-56 rate `0.00`, attractor `26` count `7`.
- `greedy_condition` + `ols_pinv_clipped`: family max corr `0.999958`, family top-1-to-56 rate `0.00`, attractor `19` count `6`.
- `greedy_condition` + `ridge`: family max corr `0.999958`, family top-1-to-56 rate `0.00`, attractor `19` count `6`.
- `greedy_rank` + `ols_pinv_clipped`: family max corr `0.999958`, family top-1-to-56 rate `0.00`, attractor `19` count `6`.
- `greedy_rank` + `ridge`: family max corr `0.999958`, family top-1-to-56 rate `0.00`, attractor `19` count `6`.
- `greedy_condition` + `ols_pinv_raw`: family max corr `0.999958`, family top-1-to-56 rate `0.00`, attractor `19` count `7`.
- `greedy_rank` + `ols_pinv_raw`: family max corr `0.999958`, family top-1-to-56 rate `0.00`, attractor `19` count `7`.

Interpretation: if node-56-family max correlation drops but a different top-1 attractor appears, the ambiguity has shifted rather than disappeared. Treat lower correlation plus improved graph error/top-k rates as stronger evidence than residual reduction alone.

## Output Tables

- `sensor_sweep_summary.csv`: one row per placement/repeat/model.
- `sensor_placement_strategy_summary.csv`: repeat-aggregated strategy summary.
- `sensor_placement_singular_values.csv`: singular-value decay per placement/repeat.
