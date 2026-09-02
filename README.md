# P4P compact leak-localisation and L-Town time-series testing

This branch extends the small, runnable P4P baseline without adding dataset or
result-management infrastructure. It includes a compact in-code version of the
45-node Titahi Bay case so every extension can be exercised on the same network:

```text
in-memory water network
-> steady-state Hazen-Williams hydraulic solve
-> finite-difference leak-to-sensor sensitivity matrix
-> implicit-autodiff sensitivity verification
-> synthetic nonlinear leak residual
-> LASSO and Ridge estimates
-> exhaustive single-leak nonlinear inversion
-> point, distance, calibrated-set, and bootstrap uncertainty helpers
```

It intentionally contains no committed research datasets, retained results,
reports, notebooks, graph/ML refinements, or multiple-leak nonlinear search.
This branch adds a small WNTR/EPANET adapter while keeping the BattLeDIM files
external. See [BRANCH_SCOPE.md](BRANCH_SCOPE.md) for the exact boundary
and [docs/PROVENANCE.md](docs/PROVENANCE.md) for the source ledger.

## Quick start

Use CPython 3.12:

```bash
python -m venv .venv
python -m pip install --upgrade pip
python -m pip install -e ".[dev]"
python examples/run_baseline.py
python examples/run_titahi_bay.py
python -m pytest
python -m ruff check .
```

The baseline and Titahi Bay examples are deterministic, construct their networks
in memory, and write no files. `run_titahi_bay.py` runs finite differences, autodiff, LASSO, Ridge,
nonlinear inversion, distance scoring, held-out top-k calibration, the labelled
true-state oracle, and bootstrap uncertainty on 45 nodes and 12 sensors. Its
clean 132-case sweep separates leak-size-dependent linearisation error from the
later held-out sweep, which reports nonlinear robustness separately at three
leak magnitudes (0.018, 0.070, and 0.140 L/s) under 10% nodal demand-allocation
error and uniform pressure noise of +/-0.025 m. Total DMA demand and the supplied
sensor placement remain fixed. It evaluates
exact-node success separately from a declared 500 m network-distance local-area
target. A paired error-ablation keeps the 12 supplied sensors fixed and compares
clean data, measurement noise only, demand error only, and both errors together.

The same example also applies the mean-normalised first day of L-Town's public
residential pattern to the existing Titahi Bay demands. It localises one
persistent nodal leak at each of 24 hourly operating points, stacks all hours
into one common-node/common-magnitude fit, and reports the comparison under
clean and deterministic demand/measurement-error regimes.

## L-Town hourly benchmark

Download the public [BattLeDIM dataset](https://doi.org/10.5281/zenodo.4017659)
into the ignored `data/ltown/` directory. Detection uses 2018 to fit a compact
Ridge normal model from AMR demands and tank level, calibrates lagged-residual
change alarms on 2018 only, and treats 2019 as held out:

```bash
python examples/run_ltown.py data/ltown
```

All-junction finite-difference localisation is explicit because it is
computationally expensive:

```bash
python examples/run_ltown.py data/ltown --localize --max-events 1 --jobs 8
```

Because BattLeDIM labels leaks by pipe, those labels are used only for
location-free detection scoring. Localisation instead injects a controlled
synthetic leak at one L-Town junction, ranks every junction, and measures
node-to-node distance along network links. Pass `--true-node` to select the
truth; otherwise the example deterministically chooses the middle non-sensor
junction in INP order. Nonlinear reranking is opt-in with
`--nonlinear-top-n`. The fixed-size candidate set remains uncalibrated until
independent nodal event rankings are passed to `calibrate_node_top_k`.

`--evaluate` reads 2019 leakage truth only after predictions are created.

## Package map

| Path | Purpose |
| --- | --- |
| `src/p4p/forward/` | Network validation, hydraulics, solver, measurements, and sensitivities |
| `src/p4p/inverse/` | Shared solver interface, LASSO, and Ridge |
| `src/p4p/inverse/nonlinear.py` | Exhaustive nonlinear single-leak inversion and bootstrap |
| `src/p4p/evaluation.py` | Point/set estimates, node distance, and set calibration |
| `src/p4p/baseline.py` | Deterministic end-to-end demonstration |
| `src/p4p/titahi_bay.py` | Compact 45-node Titahi Bay integration experiment |
| `src/p4p/ltown.py` | External BattLeDIM loading and WNTR hydraulic snapshots |
| `src/p4p/timeseries.py` | Hourly baseline, detection, nodal localisation, and uncertainty |
| `examples/run_baseline.py` | Thin executable entry point |
| `examples/run_titahi_bay.py` | Prints all Titahi Bay results as JSON |
| `examples/run_ltown.py` | Runs held-out L-Town detection and optional localisation |
| `tests/` | Focused equation, solver, inverse, and pipeline checks |

## Important interpretation limits

- The physics are steady-state, demand-driven Hazen-Williams with one fixed
  source/reference head. The returned heads are relative to that zero datum.
- Pumps, valves, tanks, controls, transients, pressure-dependent demand,
  elevations/reservoir pressure, and multiple fixed-head sources are absent.
- Sensitivities may be evaluated by finite differences or implicit autodiff at
  an explicit operating point.
- The source/reference column is excluded from inverse candidates.
- LASSO and Ridge are underdetermined baselines; a low residual does not prove
  unique or correct localisation.
- Nonlinear inversion assumes exactly one unknown leak and does not remove
  ambiguity caused by limited sensors.
- A true-state operating point is an explicitly labelled oracle diagnostic.
- Bootstrap candidate sets are not coverage guarantees; held-out rank
  calibration is required for a calibrated top-k set.
- `non_negative=True` performs post-hoc clipping after an unconstrained fit. It
  is not a genuinely constrained non-negative solve.
- LASSO and Ridge use different scaling/selection conventions. The included
  example is a smoke test, not a fair algorithm benchmark.

The Titahi Bay topology and pipe attributes provide realistic GIS context, but
the demands, sensors, leak events, noise, and model error are synthetic. This is
not field validation, leak probability estimation, SCADA integration, or an
operational detector.

L-Town is a virtual benchmark. Its SCADA-like measurements and deliberately
imperfect nominal model support reproducible testing, not Titahi Bay field
validation.

The L-Town localisation is a controlled nodal test using the real network,
hourly operating inputs, and 33 pressure-sensor placements. It is not a
localisation evaluation against BattLeDIM's pipe-labelled truth.
For the deterministic default case (`n389`, 20 m³/h), all-node linear finite
differences ranked the true node second, selected adjacent `n346` at 41.99 m,
and estimated 16.18 m³/h. Nonlinear reranking of that independently selected
top-10 recovered exact node `n389` and 19.99996 m³/h. The top-10 set contained
the truth but remains uncalibrated from this single event.
On the frozen 2019 detector test, 18 of 19 new leak events were matched, but 50
additional alarms yielded precision 0.265, recall 0.947, F1 0.414, and median
detection delay 66 hours. This detector is therefore a tested baseline, not a
reliable operational alarm system.
