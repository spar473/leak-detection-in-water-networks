# Robustness Experiment

This experiment evaluates the current scenario sensitivity matrix under synthetic measurement noise and a reduced demand-perturbation mode.

- Network: `data/current/titahi_bay_gloaming_hill_n45_sensors12/network.json`.
- Scenario directory: `data/current/titahi_bay_gloaming_hill_n45_sensors12/scenario_2leaks`.
- Rows: `80`.
- Summary rows: `80`.
- Seed: `20260606`.
- Repeats per setting: `1`.
- Solver failure rows: `19`.
- Best mean graph error row: `nnls` `clean` noise `0.0` demand `0.0` at `0.040` hops.
- Models with at least one failed setting: `positive_ridge`.

## Outputs

- `robustness_rows.csv`: one row per model, perturbation setting, and repeat.
- `robustness_summary.csv`: mean metrics by model and perturbation setting.
- `noise_vs_graph_error.png`.
- `demand_perturbation_vs_graph_error.png`.
- `noise_vs_within_2_hop.png`.

## Limitations

Demand perturbation is implemented as a reduced leak-magnitude perturbation in the measurement generator. It does not recompute the hydraulic baseline or sensitivity matrix `A`; use it as a model-mismatch stress test, not as a full demand-uncertainty hydraulic rerun.
Rows with both nonzero noise and demand perturbation use `measurement_mode=demand_perturbed_plus_noise`.
