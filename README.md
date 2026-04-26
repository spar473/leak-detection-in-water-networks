# P4P Water Leak Detection System

This repository combines a forward hydraulic model with inverse sparse recovery to localize leaks in water distribution networks.

The current shape of the project is a runnable research prototype:

- Phase 1: simulate heads and flows with Hazen-Williams physics
- Phase 2: recover likely leak locations from noisy sensor measurements

## Architecture

```text
Network generation -> Forward solve -> Sensitivity matrix A -> Inverse solver -> Leak localization
```

## Install

```bash
pip install -r requirements.txt
```

## Quick Start

Generate a network:

```bash
python network_generator.py --type random --nodes 15 --edges 0.3 --seed 42
```

Run the forward model on one network:

```bash
python run_forward_model.py --network data/networks_generated/network_n10_e13_4408.json --plot
```

Generate training scenarios for one network:

```bash
python forward-model-refined/generate_scenarios.py --network data/networks_generated/network_n10_e13_4408.json --output data/synthetic/generated_scenarios
```

Run the end-to-end leak-detection benchmark:

```bash
python run_leak_detection_batch.py --networks-dir data/networks_generated --sensor-count 8
```

Run the main validation scripts:

```bash
python forward-model-refined/tests/validate_final.py
python inverse-model/tests/test_simple.py
```

## What Lives Where

- `network_generator.py`
  Creates synthetic network JSON files with balanced demand profiles.

- `run_forward_model.py`
  Solves the hydraulic model and optionally writes plots.

- `run_leak_detection_batch.py`
  Runs the forward-plus-inverse benchmark across one or more networks.

- `forward-model-refined/`
  Forward hydraulics, sensitivity analysis, measurement simulation, and forward-model tests.

- `inverse-model/`
  LASSO/Ridge solvers, inverse-model metrics, data loading, and inverse-model tests.

- `data/`
  Bundled generated networks and a home for synthetic scenario CSVs.

- `plots/`
  Output from batch runs and visualizations.

- `PROJECT_MAP.md`
  A fuller walkthrough of what each file and folder is for.

## Core Concepts

Networks are stored as JSON with nodes, edges, and pipe parameters.

The forward model solves:

- continuity: `B @ q = d`
- head loss: Hazen-Williams on each pipe

The inverse model uses a finite-difference sensitivity matrix `A` and solves:

- LASSO: sparse leak recovery
- Ridge: smoother baseline recovery

## Typical Workflow

1. Generate or choose a network JSON.
2. Run the forward model to verify the network converges.
3. Compute or cache the sensitivity matrix.
4. Generate synthetic leak scenarios.
5. Fit inverse solvers and compare localization metrics.

## Status

The repo is set up to run locally from this checkout, with scripts and tests using repo-relative paths.
