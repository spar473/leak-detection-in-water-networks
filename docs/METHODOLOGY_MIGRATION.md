# Methodology Migration Notes

This branch ports the modelling improvements from `Cleaned` into the
`kevin-test` structure without replacing the existing experiment scripts.

## Imported Improvements

1. Core nodal-leak dataset generation
   - Added `generate_core_dataset.py`.
   - Leaks are direct nodal outflows, not pipe events mapped onto nodes.
   - Sensor measurements are pressure residuals generated as `y = A @ x + noise`.
   - The generation-time sensitivity matrix is saved as `sensitivity_A.npy` and
     reused by the comparison script by default.

2. Demeaned sensor preprocessing
   - Added reusable `preprocess_sensor_space(..., method="demean")`.
   - Applies `y <- y - mean(y)` for each sample and
     `A <- A - column_mean(A)` for every leak column.
   - This removes the common pressure-drop mode so inverse solvers use relative
     spatial pressure patterns.

3. Candidate refinement
   - Added reusable residual refinement in `inverse-model/refinement.py`.
   - LASSO/Ridge/Elastic Net are treated as candidate generators.
   - Top-k candidate nodes are re-tested against the hydraulic forward model.
   - Single-leak refinement uses scalar least squares.
   - Multi-leak refinement tests candidate combinations and solves small NNLS
     problems by active-set enumeration.

4. Validation-based lambda selection
   - Added `compare_lasso_ridge_classification.py`.
   - Lambda and threshold selection are based on validation classification or
     ranking metrics: F1, expected cost, recall, precision, top1, or top3.
   - This replaces reconstruction-only model selection in the controlled
     comparison path.

5. Sensor-count sweeps
   - Added `run_sensor_count_sweep.py`.
   - The sweep regenerates controlled datasets with fixed seeds and aggregates
     top-1, top-3, NRMSE, selected lambda, and refinement settings.

## Why These Changes Matter

The experiment log showed that sensitivity columns are highly correlated. Raw
LASSO can pick the wrong correlated column, and Ridge can spread the signal
across many nodes. Demeaning improves the ranking signal by removing a common
pressure-drop component. Candidate refinement gives the largest gain because it
turns the inverse solver into a candidate-ranking stage, then makes the final
decision by direct forward-model consistency:

```text
y ~= A[:, candidate_nodes] @ leak_rates
```

This better matches the actual localisation question than treating regression
coefficients as the final decision.

## Compatibility Notes

- Existing scripts keep their default behaviour unless new flags are supplied.
- `scripts/visualize_single_leak_results.py` now accepts:
  - `--sensor-preprocess none|demean`
  - `--candidate-refine-k K`
  - `--candidate-refine-leaks M`
- `data/real_life_like/generate_scenario_from_real.py` now writes sparse
  sensor scenarios by default (`--sensor-count 10`) and stores the selected
  sensors plus generation-time `sensitivity_A.npy`.
- `scripts/visualize_single_leak_results.py` prefers scenario `metadata.json`
  sensor nodes and saved `sensitivity_A.npy` before falling back to legacy
  full-node behaviour.
- The new comparison script is the recommended controlled experiment harness
  for Cleaned-style methodology.
