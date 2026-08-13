# P4P forward + LASSO/Ridge baseline

This orphan branch is a small, runnable statement of the P4P modelling chain:

```text
in-memory water network
-> steady-state Hazen-Williams hydraulic solve
-> finite-difference leak-to-sensor sensitivity matrix
-> synthetic nonlinear leak residual
-> LASSO and Ridge estimates
```

It intentionally contains no research datasets, retained results, reports,
notebooks, EPANET validation, graph/ML refinements, or inverse methods beyond
LASSO and Ridge. See [BRANCH_SCOPE.md](BRANCH_SCOPE.md) for the exact boundary
and [docs/PROVENANCE.md](docs/PROVENANCE.md) for the source ledger.

## Quick start

Use CPython 3.12:

```bash
python -m venv .venv
python -m pip install --upgrade pip
python -m pip install -e ".[dev]"
python examples/run_baseline.py
python -m pytest
python -m ruff check .
```

The example is deterministic, constructs its network in memory, and writes no
files. It prints convergence diagnostics, the sensitivity shape, the known
synthetic leak, and both inverse estimates.

## Package map

| Path | Purpose |
| --- | --- |
| `src/p4p/forward/` | Network validation, hydraulics, solver, measurements, and sensitivities |
| `src/p4p/inverse/` | Shared solver interface, LASSO, and Ridge |
| `src/p4p/baseline.py` | Deterministic end-to-end demonstration |
| `examples/run_baseline.py` | Thin executable entry point |
| `tests/` | Focused equation, solver, inverse, and pipeline checks |

## Important interpretation limits

- The physics are steady-state, demand-driven Hazen-Williams with one fixed
  source/reference head. The returned heads are relative to that zero datum.
- Pumps, valves, tanks, controls, transients, pressure-dependent demand,
  elevations/reservoir pressure, and multiple fixed-head sources are absent.
- Sensitivities are local finite differences around one operating point.
- The source/reference column is excluded from inverse candidates.
- LASSO and Ridge are underdetermined baselines; a low residual does not prove
  unique or correct localisation.
- `non_negative=True` performs post-hoc clipping after an unconstrained fit. It
  is not a genuinely constrained non-negative solve.
- LASSO and Ridge use different scaling/selection conventions. The included
  example is a smoke test, not a fair algorithm benchmark.

Everything here is synthetic methodology code. It is not field validation,
leak probability estimation, SCADA integration, or an operational detector.
