# Leak Detection (Inverse Model)

This folder now follows the same usage style as forward-model.

## Structure

- leak-detection/src/networks.py
- leak-detection/src/network_generator.py
- leak-detection/src/sensors.py
- leak-detection/src/generate.py
- leak-detection/src/models.py
- leak-detection/src/eval.py
- leak-detection/src/run_experiment.py

## Scope

This pipeline is **steady-state synthetic inversion**.
No transient dynamics are used yet.

## Run

From workspace root:

```bash
python3 -m leak-detection.src.run_experiment
```

Defaults are now aligned with forward-model style:
- random graph mode by default
- `--random-graphs 10`
- `--random-nodes 10`
- train/val/test defaults: `1000/200/200`

Outputs:
- per-case datasets in `leak-detection/data/synthetic/<case_name>/`
- network JSONs in `leak-detection/networks/`
- run summary in `leak-detection/data/synthetic/summary.csv`
- run metadata in `leak-detection/data/synthetic/run_meta.json`

## Common options

```bash
python3 -m leak-detection.src.run_experiment --random-graphs 10 --random-nodes 12 --seed 42
python3 -m leak-detection.src.run_experiment --graph-mode fixed
python3 -m leak-detection.src.run_experiment --train 5000 --val 1000 --test 1000
```
