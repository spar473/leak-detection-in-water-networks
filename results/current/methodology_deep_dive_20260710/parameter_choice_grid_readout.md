# Parameter-Choice Grid Readout

This table compares residual-space and localisation-space lambda choices over the sensor-density grid.

- Dataset/model combinations: 48.
- Residual-min lambda has worse mean graph distance than best-graph lambda in 40 combinations.
- Treat residual-minimising lambdas as diagnostics, not final localisation choices.

## Key Output

- `parameter_choice_lambda_sweep.csv`: all lambda rows.
- `parameter_choice_grid_summary.csv`: selected rows by rule.
