# Forward Model (Steady-State)

This folder mirrors the inverse model style:

- forward-model/src/networks.py
- forward-model/src/generate.py
- forward-model/src/models.py
- forward-model/src/eval.py
- forward-model/src/viz.py
- forward-model/src/run_experiment.py

## Scope

This is **steady-state only**.
No transient dynamics are implemented yet.

## Run

From workspace root:

```bash
python3 forward-model/src/run_experiment.py
```

Defaults:
- `--cases 10` (10 random inputs)
- `--n-nodes 10`
- output summary: `forward-model/data/synthetic/summary.csv`
- per-case outputs in `forward-model/data/synthetic/<case_name>/`
- network json in `forward-model/networks/`

## Common options

```bash
python3 forward-model/src/run_experiment.py --cases 10 --n-nodes 12 --seed 42
python3 forward-model/src/run_experiment.py --cases 3 --n-nodes 8 --plot
python3 forward-model/src/run_experiment.py --n-edges 20
```

## Easy to change defaults

Edit parser defaults in:
`forward-model/src/run_experiment.py`

- `--cases` default is currently `10`
- `--n-nodes` default is currently `10`
