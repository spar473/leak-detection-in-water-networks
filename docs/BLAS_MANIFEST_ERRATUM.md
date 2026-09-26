# BLAS flag and manifest erratum

**Date:** 2026-09-26  
**Scope:** retained E5 parent-scale run and the two maintained clean nonlinear
runners.

The `--pin-blas` option in `run_k0_parent_clean.py` and
`run_rung_nonlinear_clean.py` is a compatibility no-op. It registers in
`argparse`, but the flag does not set BLAS thread environment variables. To pin
BLAS, export the thread variables in the launching shell before starting the
runner. The CLI help now states this behaviour.

For the retained 2026-09-19 parent-scale run,
`results/representation/parent_nonlinear_clean_20260919/manifest.json` records
`"blas_threads_pinned": false` because the flag was not passed. That field
does not describe the actual thread policy. The retained
`execution_environment_override.json` records that the launching shell set the
thread variables and that the spawned worker observed the pinned environment.
Read the override file for the actual execution policy. The manifest and all
other retained package files remain unchanged.

The manifest field must not be quoted by itself as evidence that this run was
un-pinned. Conversely, this erratum applies to that run and does not infer the
thread policy of other runs from its override record.

Evidence:

- `results/representation/parent_nonlinear_clean_20260919/manifest.json`
- `results/representation/parent_nonlinear_clean_20260919/execution_environment_override.json`
- `scripts/representation_study/run_k0_parent_clean.py`
- `scripts/representation_study/run_rung_nonlinear_clean.py`
- `docs/RESEARCH_LOG.md`, 2026-09-21 parent-scale runtime audit.
