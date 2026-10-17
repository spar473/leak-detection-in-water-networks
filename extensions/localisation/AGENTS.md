# Baseline branch instructions

Read `README.md`, `BRANCH_SCOPE.md`, and `docs/PROVENANCE.md` before changing
this branch. Begin repository work with `git status --short --branch`.

Keep this branch limited to the in-memory forward model, measurement helper,
finite-difference sensitivity construction, LASSO, Ridge, their focused tests,
and the deterministic example. Do not merge research datasets, retained result
packages, notebooks, reports, EPANET/WNTR workflows, or other inverse methods
into this branch.

Treat numerical behaviour and provenance as part of the contract. Do not call
post-hoc coefficient clipping a constrained solver, and do not broaden the
synthetic claim boundary. Before committing, run:

```bash
python -m pytest
python -m ruff check .
python -m compileall -q src examples
python examples/run_baseline.py
git diff --check
```

The example must remain deterministic and must not write generated outputs.
Do not push without explicit user permission.
