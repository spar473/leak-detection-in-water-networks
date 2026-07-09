# P4P Water Leak Localisation

This repository is a research prototype for physics-based leak localisation in water distribution networks. It builds map-backed synthetic network scenarios, solves a simplified steady-state hydraulic model, constructs finite-difference sensitivity matrices, generates synthetic leak residuals, runs inverse solvers, and reports localisation metrics and diagnostics. Current outputs are synthetic research evidence only and are not field validated operational data.

## Quickstart

Install dependencies:

```bash
python -m pip install -r requirements.txt
```

Run the unit tests:

```bash
python -m unittest discover -s tests -p "test_*.py"
```

Read the main workflow guide:

- `docs/RUNBOOK.md`
- `docs/README.md`

## Key Commands

Generate a map-backed network:

```bash
python scripts/generate_realistic_map_network.py --target-nodes 45 --sensor-count 12 --seed 20260606 --population 270 --output-dir data/current/titahi_bay_gloaming_hill_n45_sensors12 --make-html
```

Generate a residual-measurement scenario:

```bash
python data/real_life_like/generate_scenario_from_real.py --real-folder data/current/titahi_bay_gloaming_hill_n45_sensors12 --out-dir data/current/titahi_bay_gloaming_hill_n45_sensors12/scenario_2leaks --train-samples 150 --test-samples 25 --leak-count 2 --noise-scale 0.001 --sensor-placement network --leak-source candidates --exclude-source --measurement-type residual --epsilon 1e-5 --seed 20260606
```

Run inverse diagnostics:

```bash
python scripts/run_inverse_diagnostics.py --data-root data/current --results-root results/current --datasets titahi_bay_gloaming_hill_n45_sensors8,titahi_bay_gloaming_hill_n45_sensors12,titahi_bay_gloaming_hill_n60_sensors12 --seed 42 --make-plots
```

Print the baseline reproduction command map:

```bash
python scripts/reproduce_current_baseline.py
```

Run the full sensor-density scenario grid:

```bash
python scripts/benchmarks/run_sensor_density_full_scenario_grid.py --version sensor_density_full_scenario_grid_v1 --seed 20260606
```

## Repository Structure

| Path | Purpose |
| --- | --- |
| `data/current/` | Current generated datasets and scenario folders |
| `forward-model-refined/` | Graph, hydraulic, sensitivity, and measurement utilities |
| `inverse-model/` | Inverse solvers, metrics, refinement, and experiment code |
| `scripts/` | Main orchestration scripts |
| `scripts/diagnostics/` | Standalone diagnostic analysis entry points |
| `scripts/benchmarks/` | Benchmark and scenario-grid runners |
| `scripts/visual_reports/` | Figure/report bundle generators |
| `scripts/research_pipeline/` | Shared implementation modules used by scripts |
| `tests/` | Unit and smoke tests |
| `docs/` | Active method, experiment, result, limitation, schema, and runbook docs |
| `docs/archive/` | Historical notes, audits, and long-form reports kept for provenance |
| `results/current/` | Current benchmark outputs, visual summaries, manifests, and readouts |

## Main Datasets

- `data/current/titahi_bay_gloaming_hill_n45_sensors8/`
- `data/current/titahi_bay_gloaming_hill_n45_sensors12/`
- `data/current/titahi_bay_gloaming_hill_n60_sensors12/`
- `data/current/sensor_density_full_scenario_grid_v1/`

## Main Result Folders

- `results/current/titahi_bay_gloaming_hill_n45_sensors8/`
- `results/current/titahi_bay_gloaming_hill_n45_sensors12/`
- `results/current/titahi_bay_gloaming_hill_n60_sensors12/`
- `results/current/engineering_metric_visual_summary/`
- `results/current/inverse_diagnostics_presentation/`
- `results/current/stabilized_sensor_placement_visual_summary/`
- `results/current/sensor_density_full_scenario_grid_v1/`
- `results/current/sensor_density_full_scenario_grid_v1_visual_summary/`
- `results/current/sensor_density_full_scenario_grid_v1_engineering_metric_visual_summary/`

## Documentation Map

- `docs/README.md`: short documentation index.
- `docs/METHOD.md`: modelling method and inverse formulation.
- `docs/EXPERIMENT_DESIGN.md`: datasets, scenarios, solvers, metrics, fairness rules.
- `docs/RESULTS_SUMMARY.md`: cautious final-report-oriented result summary.
- `docs/LIMITATIONS.md`: explicit modelling, validation, and reporting limitations.
- `docs/RESULT_SCHEMAS.md`: expected result CSV/JSON schemas.
- `docs/SUPERVISOR_MEETING_READOUT.md`: concise meeting readout.
- `docs/RUNBOOK.md`: reproducible workflow commands.

## Research Status Warning

The current hydraulics are simplified and steady-state. Leaks, sensors, and demands are synthetic. Node `0` is currently the fixed source/reference node. Do not use these outputs for field deployment, construction decisions, or production utility operations without independent validation.
