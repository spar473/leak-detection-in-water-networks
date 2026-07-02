# Supervisor Meeting Readout

## What Is Done

The project now has a reproducible physics-based inverse-modelling baseline for synthetic leak localisation. It includes map-backed Titahi Bay / Gloaming Hill network generation, finite-difference sensitivity matrices, synthetic leak scenarios, OLS/Ridge/LASSO/NNLS/TSVD/constrained solvers, engineering metrics, robustness checks, sensor-placement diagnostics, regional-refinement validation, visual summaries, and current result manifests.

## Strongest Result

The strongest result is the OLS instability finding: raw OLS can fit the sensor residual almost exactly while localising poorly. This supports using graph/geographic/Top-k/inspection/ambiguity-aware metrics as primary engineering metrics instead of residual norm.

## Biggest Issue

The biggest issue is validation. Current sensors, leaks, and demands are synthetic, and the hydraulic model is simplified and steady-state. Sensor-placement and regional-refinement findings are promising under these synthetic scenarios, but they are not field validated.

## Next Proposed Technical Steps

1. Decide the primary report metric hierarchy: mean/median graph distance, within-hop, geographic error, Top-k, and inspection cost.
2. Validate constrained solvers and regional refinement on the same dataset/model/measurement-mode rows.
3. Add noise-consistent measurements for alternative sensor placements so placement comparisons are fair under noisy scenarios.
4. Investigate whether WNTR/EPANET comparison is feasible for a small subset of networks.
5. Convert the strongest ambiguity cases into a clear final-report case study.

## Questions For Supervisors

- Are graph-distance and within-hop metrics acceptable as primary engineering metrics?
- Should we prioritise EPANET/WNTR comparison or constrained solvers next?
- How much demand uncertainty is realistic for the final experiments?
- Should sensor placement be treated as a main result or an extension?
- Is a simple user interface still worth doing, or should validation take priority?
