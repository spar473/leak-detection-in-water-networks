# Phase 2E EPANET Attempt 1 — Failed Before Hydraulic Execution

- EPANET cases run: 0 of 33.
- Failure: the standalone Phase 2 runner had not added the repository root to
  `sys.path`, so it could not import the already validated Phase 1 translation
  helper as `scripts.validate_external_hydraulics`.
- Amendment: add the repository root to the runner import path.

No network, case, translation, engine, threshold, metric, or classification
rule changed. This implementation amendment was made before an EPANET result
was generated.
