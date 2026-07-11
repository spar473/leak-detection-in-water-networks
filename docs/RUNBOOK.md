# Runbook

This runbook documents the safe baseline workflow order for the P4P water leak localisation research repository. Commands that write outputs should be pointed at a new named output folder unless a task explicitly requires refreshing the current baseline.

## Environment Setup

Install dependencies:

```bash
python -m pip install -r requirements.txt
```

Create or refresh the environment lockfile:

```bash
python -m pip freeze > requirements.lock.txt
```

Run tests:

```bash
python -m unittest discover -s tests -p "test_*.py"
```

Print the dependency-ordered baseline command map without running the expensive
or overwrite-prone jobs:

```bash
python scripts/reproduce_current_baseline.py
```

## Documentation Map

Use these final-report-oriented docs before interpreting current results:

- `docs/METHOD.md`: modelling method, sensitivity matrix, inverse formulation, and solver summary.
- `docs/EXPERIMENT_DESIGN.md`: datasets, scenario types, measurement modes, evidence classes, metrics, and fairness rules.
- `docs/RESULTS_SUMMARY.md`: cautious headline findings with pointers to result CSVs.
- `docs/RESULT_SCHEMAS.md`: expected CSV/JSON schemas for important outputs.
- `docs/LIMITATIONS.md`: explicit modelling, validation, metric, and packaging limitations.
- `docs/SUPERVISOR_MEETING_READOUT.md`: concise supervisor-facing readout.

## Baseline Dataset Generation

Generate a map-backed Titahi Bay / Gloaming Hill network:

```bash
python scripts/generate_realistic_map_network.py --target-nodes 45 --sensor-count 12 --seed 20260606 --population 270 --output-dir data/current/titahi_bay_gloaming_hill_n45_sensors12 --make-html
```

Generate a residual-measurement scenario from a generated network folder:

```bash
python data/real_life_like/generate_scenario_from_real.py --real-folder data/current/titahi_bay_gloaming_hill_n45_sensors12 --out-dir data/current/titahi_bay_gloaming_hill_n45_sensors12/scenario_2leaks --train-samples 150 --test-samples 25 --leak-count 2 --noise-scale 0.001 --sensor-placement network --leak-source candidates --exclude-source --measurement-type residual --epsilon 1e-5 --seed 20260606
```

For any new baseline refresh, replace the output paths with a new named folder and document the change.

## Core Experiments

Run the full physics-based experiment pipeline:

```bash
python scripts/run_full_experiment.py --network data/current/titahi_bay_gloaming_hill_n45_sensors12/network.json --n_trials 10 --sensor_counts 12 --noise_levels 0.0 0.01 --leak_counts 1 2 --seed 42 --results_dir results/current/titahi_bay_gloaming_hill_n45_sensors12/full_experiment/tables --figures_dir results/current/titahi_bay_gloaming_hill_n45_sensors12/full_experiment/figures --html_dir results/current/titahi_bay_gloaming_hill_n45_sensors12/full_experiment/html --cache_dir results/current/titahi_bay_gloaming_hill_n45_sensors12/full_experiment/cache
```

Run the research analysis suite on scenario files:

```bash
python scripts/run_research_analysis_suite.py --network data/current/titahi_bay_gloaming_hill_n45_sensors12/network.json --scenario-dir data/current/titahi_bay_gloaming_hill_n45_sensors12/scenario_2leaks --output-dir results/current/titahi_bay_gloaming_hill_n45_sensors12/research_analysis --seed 42
```

Run the legacy generated-scenario evaluator:

```bash
python scripts/evaluate_generated_scenarios.py --network data/current/titahi_bay_gloaming_hill_n45_sensors12/network.json --scenario-dir data/current/titahi_bay_gloaming_hill_n45_sensors12/scenario_2leaks --output-dir results/current/titahi_bay_gloaming_hill_n45_sensors12/model_run --seed 20260521
```

Run inverse diagnostics across the three current baseline datasets:

```bash
python scripts/run_inverse_diagnostics.py --data-root data/current --results-root results/current --datasets titahi_bay_gloaming_hill_n45_sensors8,titahi_bay_gloaming_hill_n45_sensors12,titahi_bay_gloaming_hill_n60_sensors12 --seed 42 --make-plots
```

## Sensor-Density Benchmark

Run the full scenario-grid benchmark:

```bash
python scripts/benchmarks/run_sensor_density_full_scenario_grid.py --version sensor_density_full_scenario_grid_v1 --seed 20260606
```

Create scenario-grid visuals:

```bash
python scripts/benchmarks/create_sensor_density_full_scenario_grid_visuals.py --results-root results/current/sensor_density_full_scenario_grid_v1 --output-dir results/current/sensor_density_full_scenario_grid_v1_visual_summary
```

## Visual Summaries

Create the three-dataset engineering metric visual summary:

```bash
python scripts/visual_reports/create_engineering_metric_visual_summary.py --results-root results/current --output-dir results/current/engineering_metric_visual_summary
```

Create engineering-metric visuals for the sensor-density grid:

```bash
python scripts/visual_reports/create_sensor_density_engineering_metric_visuals.py --results-root results/current/sensor_density_full_scenario_grid_v1 --output-dir results/current/sensor_density_full_scenario_grid_v1_engineering_metric_visual_summary
```

Create inverse-diagnostics presentation plots:

```bash
python scripts/create_inverse_diagnostics_presentation_plots.py
```

## Next-Phase Consolidation Outputs

Run the grouped calibration/test parameter, candidate-set, and hydraulic-failure
evaluation without changing current baselines:

```bash
python scripts/build_evaluation_protocol.py --output-dir results/next_phase/evaluation_protocol_20260711
```

This command is governed by `docs/EVALUATION_PROTOCOL.md` and writes exactly
the configured YAML, split manifest, three consolidated result CSVs, and one
readout to the named `results/next_phase/` directory. It does not enable
hydraulic retries by default.

Build the final-report consolidation tables:

```bash
python scripts/build_next_phase_research_outputs.py
```

Expected CSV outputs:

- `results/current/final_benchmark_scorecard.csv`;
- `results/current/regional_refinement_validation.csv`;
- `results/current/ambiguity_threshold_sweep.csv`;
- `results/current/sensor_placement_fairness_audit.csv`.

Expected Markdown outputs:

- `results/current/final_benchmark_scorecard.md`;
- `results/current/regional_refinement_validation.md`;
- `results/current/ambiguity_threshold_sweep.md`;
- `results/current/sensor_placement_fairness_audit.md`.

The command reads existing fixed-baseline, regional-refinement, sensor-density-grid, and placement-summary outputs. It also runs lightweight direct inverse solves for the ambiguity threshold sweep. It does not regenerate networks, hydraulic scenarios, or sensitivity matrices.

Run the controlled all-fixed-dataset regional-validation harness:

```bash
python scripts/validate_regional_refinement.py --network data/current/titahi_bay_gloaming_hill_n45_sensors8/network.json --scenario-dir data/current/titahi_bay_gloaming_hill_n45_sensors8/scenario_2leaks --output-dir results/current/regional_refinement_validation/controlled_all_fixed/n45_sensors8 --models ridge nnls positive_ridge --measurement-modes scenario_noisy --refinement-methods effective_network regional_v2 --top-k-values 3 5 --seed 42 --overwrite
```

```bash
python scripts/validate_regional_refinement.py --network data/current/titahi_bay_gloaming_hill_n45_sensors12/network.json --scenario-dir data/current/titahi_bay_gloaming_hill_n45_sensors12/scenario_2leaks --output-dir results/current/regional_refinement_validation/controlled_all_fixed/n45_sensors12 --models ridge nnls positive_ridge --measurement-modes scenario_noisy --refinement-methods effective_network regional_v2 --top-k-values 3 5 --seed 42 --overwrite
```

```bash
python scripts/validate_regional_refinement.py --network data/current/titahi_bay_gloaming_hill_n60_sensors12/network.json --scenario-dir data/current/titahi_bay_gloaming_hill_n60_sensors12/scenario_2leaks --output-dir results/current/regional_refinement_validation/controlled_all_fixed/n60_sensors12 --models ridge nnls positive_ridge --measurement-modes scenario_noisy --refinement-methods effective_network regional_v2 --top-k-values 3 5 --seed 42 --overwrite
```

Build the controlled validation, confidence-interval, and ambiguity-policy summaries:

```bash
python scripts/build_validation_improvements.py
```

Expected additional outputs:

- `results/current/controlled_regional_refinement_validation.csv`;
- `results/current/controlled_regional_refinement_validation.md`;
- `results/current/validation_confidence_intervals.csv`;
- `results/current/validation_confidence_intervals.md`;
- `results/current/ambiguity_threshold_policy.csv`;
- `results/current/ambiguity_threshold_policy.md`.

## Safe Workflow Order

1. Generate network.
2. Generate scenario.
3. Compute/check sensitivity matrix.
4. Run inverse experiments.
5. Run diagnostics.
6. Run sensor placement.
7. Generate visual summaries.
8. Update documentation.

The script `scripts/reproduce_current_baseline.py` keeps this same order in an
executable command map. It is dry-run by default and refuses to run commands
that write under `data/current/` or `results/current/` unless a single step is
explicitly selected with `--run-step` and `--allow-current-overwrite`.

## Common Mistakes To Avoid

- Comparing clean rows to noisy rows.
- Using residual norm as localisation success.
- Treating diagnostic/oracle placement as deployable evidence.
- Using Top-1 alone as the headline success metric.
- Overwriting current results.
- Hiding evidence_class or measurement_mode labels when summarising benchmark rows.
- Including source/reference node 0 in generated sensor placements or leak candidates.

## Future Packaging Cleanup

The current repo keeps historical folders such as `forward-model-refined/` and `inverse-model/` for backwards-compatible script paths. A future cleanup should move toward a canonical importable package only after the final-report baseline is frozen, with compatibility wrappers and no result-folder renames.
