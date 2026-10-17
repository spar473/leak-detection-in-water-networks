# Independently packaged localisation work

`localisation/` retains the entire `localisation-extensions` tree at
`cb99a8486efd2707191a4d356ff3f7ad0e5aa044`, including its ancestor
`baseline-forward-lasso-ridge`. Source commits and integration checks are recorded
in `../docs/BRANCH_CONSOLIDATION_20261017.md`.

This subproject has its own `pyproject.toml`, source package, test suite, and
scientific scope. Its compact historical Titahi Bay fixture is distinct from
the controlled Parent/Exact/Map study. Its examples do not establish independent
reproduction of the main repository's retained evidence.

Use a separate CPython 3.12 environment. From `extensions/localisation/`:

```bash
python -m venv .venv
# Activate this environment before the commands below.
python -m pip install -e ".[dev]"
python -m pytest
python -m ruff check .
python -m compileall -q src examples
python examples/run_baseline.py
```

The root pytest command covers the research suite. Run this suite separately;
the root CI workflow includes a separate localisation job. External BattLeDIM
files remain external and are not needed for the in-memory baseline example.

The nested README, branch scope, agent instructions, and provenance ledger are
preserved from the source branch. Read them before changing this subproject.
