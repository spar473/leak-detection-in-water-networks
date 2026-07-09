# P4P Water Leak Localisation

This repository is a research prototype for physics-based leak localisation in
water distribution networks. It combines map-backed synthetic network scenarios,
a simplified steady-state hydraulic model, finite-difference sensitivity
matrices, linear inverse solvers, nonlinear hydraulic refinement, and benchmark
analysis scripts.

The outputs are synthetic research evidence only. Demands, sensors, leaks,
boundary behaviour, and several pipe attributes are modelled assumptions, so the
results must not be treated as field-validated operational predictions.

## Setup

Use CPython 3.12 for the current locked benchmark environment.

```bash
python -m pip install --upgrade pip
python -m pip install -r requirements-dev.txt
python -m pytest -q
```

`requirements.txt` records supported runtime minimums.
`requirements-lock.txt` records the environment used for the current benchmark.

## Recommended Commands

Run the current unit/regression tests:

```bash
python -m pytest -q
```

Run the canonical linear benchmark:

```bash
python scripts/run_canonical_benchmark.py
```

Run the nonlinear hydraulic refinement benchmark:

```bash
python scripts/run_nonlinear_refinement_benchmark.py
```

Run Optuna tuning with held-out testing:

```bash
python scripts/run_optuna_tuning.py
```

Run the stacked reranker benchmark:

```bash
python scripts/run_stacked_reranker_benchmark.py
```

Run the focused inverse diagnostics and research-analysis suite:

```bash
python scripts/run_research_analysis_suite.py \
  --network data/current/titahi_bay_gloaming_hill_n45_sensors12/network.json \
  --scenario-dir data/current/titahi_bay_gloaming_hill_n45_sensors12/scenario_2leaks \
  --output-dir results/current/titahi_bay_gloaming_hill_n45_sensors12/research_analysis
```

Print the baseline reproduction command map:

```bash
python scripts/reproduce_current_baseline.py
```

## Current Research Tracks

The linear inverse-model track evaluates OLS instability, NNLS, positive Ridge,
Elastic Net, topology-vs-error relationships, ambiguity metrics, sensor
placement, graph/top-k/within-hop metrics, regional/effective-network
refinement, robustness, and final-report scorecards.

The nonlinear and ML track adds a canonical benchmark, nonlinear hydraulic
shortlist refinement, Optuna tuning, unknown leak-count selection, PCA signature
analysis, within-cluster search, maintenance-priority outputs, and a stacked
reranker trained from linear and nonlinear candidate features.

Important current findings:

- OLS can achieve near-zero residuals while localising poorly because the
  inverse problem is underdetermined and sensitivity signatures are correlated.
- Distance to the nearest sensor is a strong predictor of localisation error.
- Regional/effective-network modelling can reduce the search space and improve
  difficult cases, but success is configuration-dependent.
- Residual norm is not a sufficient headline metric; graph error, top-k hit
  rates, exact support recovery, and within-hop metrics are more meaningful.
- Nonlinear hydraulic refinement improved exact leak-set recovery from 39.7% to
  66.1% in the held-out benchmark.
- Unknown leak-count selection reached 35.0% exact support recovery and 65.0%
  count accuracy.
- The stacked reranker improved exact support recovery from 30.0% to 50.0% on a
  30-case test.

## Repository Structure

| Path | Purpose |
| --- | --- |
| `data/current/` | Active generated datasets and scenario folders |
| `forward-model-refined/` | Graph, hydraulic, sensitivity, and measurement utilities |
| `inverse-model/` | Inverse solvers, metrics, refinement, and experiment code |
| `scripts/` | Main orchestration scripts |
| `scripts/diagnostics/` | Standalone diagnostic analysis entry points |
| `scripts/benchmarks/` | Benchmark and scenario-grid runners |
| `scripts/visual_reports/` | Figure/report bundle generators |
| `scripts/research_pipeline/` | Shared benchmark, nonlinear, reranker, and reporting modules |
| `tests/` | Unit and regression tests |
| `docs/` | Active method, status, result, limitation, schema, and runbook docs |
| `docs/archive/` | Historical notes, audits, and long-form reports kept for provenance |
| `results/current/` | Current benchmark outputs, visual summaries, manifests, and readouts |

## Documentation

Start with:

- `docs/README.md`
- `docs/CURRENT_STATUS.md`
- `docs/METHOD.md`
- `docs/EXPERIMENT_DESIGN.md`
- `docs/RESULTS_SUMMARY.md`
- `docs/LIMITATIONS.md`
- `docs/RUNBOOK.md`

Archived long-form reports remain in `docs/archive/`.
