# Supervisor Meeting Readout

## What Is Done

The project now has a reproducible physics-based inverse-modelling baseline for synthetic leak localisation. It includes map-backed Titahi Bay / Gloaming Hill network generation, finite-difference sensitivity matrices, synthetic leak scenarios, OLS/Ridge/LASSO/NNLS/TSVD/constrained solvers, engineering metrics, robustness checks, sensor-placement diagnostics, regional-refinement validation, visual summaries, and current result manifests.

We now have a consolidated scorecard, all-dataset regional validation, controlled regional validation, bootstrap confidence intervals, ambiguity threshold sweep, ambiguity policy screen, and sensor-placement fairness audit.

## Strongest Result

The strongest result is the OLS instability finding: raw OLS can fit the sensor residual almost exactly while localising poorly. This supports using graph/geographic/Top-k/inspection/ambiguity-aware metrics as primary engineering metrics instead of residual norm.

The final benchmark scorecard preserves this result: fixed-baseline OLS has extremely small residual norms but does not dominate graph-distance, within-hop, or Top-k localisation metrics.

## Biggest Issue

The biggest issue is validation. Current sensors, leaks, and demands are synthetic, and the hydraulic model is simplified and steady-state. Sensor-placement and regional-refinement findings are promising under these synthetic scenarios, but they are not field validated.

The all-dataset regional validation is mixed: 160 of 340 saved broad regional configurations reduce mean graph error, but 180 are equal or worse, and many configurations do not always retain all true leak regions in the selected region set.

The stricter controlled harness improves 22 of 36 rows, worsens 13 rows, and leaves 1 unchanged. The strongest result is `n60_sensors12` with NNLS, where top-k 3 regional refinement reduces mean graph error by -3.48 hops with a bootstrap interval that stays below zero. This is strong evidence for one configuration, not a universal method claim.

## What Is Strong

- The baseline is reproducible and has explicit result schemas.
- The residual-versus-localisation finding is robust enough for the central narrative.
- The consolidated scorecard distinguishes fixed-baseline rows from sensor-density-grid rows.
- The sensor-placement audit prevents diagnostic/oracle rows from being used as deployable evidence.
- Confidence intervals now identify which apparent improvements are strong versus weak/mixed.

## What Remains Uncertain

- The default ambiguity threshold is not settled; higher thresholds improve coverage but increase inspection burden.
- Regional refinement is promising on selected configurations but is not universally better.
- The ambiguity policy screen does not produce a global threshold that works across all dataset/model pairs.
- Demand robustness remains a reduced diagnostic rather than full hydraulic reruns under perturbed demand.
- Sensor placement gains for deployable generated placements remain modest or dataset-dependent.

## Supervisor Decision Needed

The main decision is how to set the final-report operating point: a conservative ambiguity threshold and metric hierarchy that balances coverage against candidate inspection burden.

## Next Proposed Technical Steps

1. Decide the final-report metric hierarchy: mean/median graph distance, within-hop, geographic error, Top-k, candidate-set coverage, and inspection burden.
2. Decide whether the ambiguity threshold should be chosen for high coverage or a tighter inspection shortlist.
3. Select one or two regional-refinement configurations for narrative case studies, while reporting the mixed all-configuration result.
4. Keep WNTR/EPANET comparison and full demand uncertainty as optional future validation, not required scope.
5. Convert the strongest ambiguity and OLS-instability cases into final-report figures/tables.

## Questions For Supervisors

- Are graph-distance and within-hop metrics acceptable as primary engineering metrics?
- Should we prioritise EPANET/WNTR comparison or constrained solvers next?
- How much demand uncertainty is realistic for the final experiments?
- Should sensor placement be treated as a main result or an extension?
- Is a simple user interface still worth doing, or should validation take priority?
