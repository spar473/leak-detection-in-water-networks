# Branch scope: `baseline-forward-lasso-ridge`

This is a curated orphan branch containing only the minimal forward model and
the LASSO/Ridge inverse baseline. It does not inherit the large research history
or evidence trees of the other branches.

## Included

- Structural validation for an in-memory pipe network.
- Steady-state, demand-driven Hazen-Williams head-loss equations.
- A SciPy HYBR nonlinear hydraulic solve with convergence and residual output.
- One fixed source/reference index with demand compensation and relative head.
- Deterministic pressure/head measurement selection with optional synthetic
  noise.
- Forward or central finite-difference leak sensitivities.
- A common inverse-solver interface, LASSO, and Ridge.
- Explicit regularisation metadata and optional post-hoc clipping.
- One no-write deterministic end-to-end example and focused tests.
- Minimal NumPy, SciPy, and scikit-learn runtime dependencies.

## Excluded

- `data/`, `results/`, frozen protocols, archives, figures, and reports.
- GIS/random network generators, CSV scenario pipelines, and external fixtures.
- OLS, TSVD, NNLS, Elastic Net, Positive Ridge, graph regularisation, regional
  search, nonlinear reranking, adaptive ML, and leak-count models.
- Automatic research parameter-selection workflows and retained benchmarks.
- EPANET/WNTR validation and large-network closure studies.
- Notebooks, plotting, presentations, and report builders.

## Scientific boundary

The model excludes elevations/reservoir pressure, pumps, valves, tanks,
controls, transients, pressure-dependent demand/leaks, and multiple fixed-head
sources. Node and sensor arguments are positional indices; the example uses
contiguous node IDs with source index `0`. The source column is computed for
diagnosis but removed before inversion.

The sensitivity matrix is a local approximation, and correlated columns can
make the inverse problem non-unique. A small measurement residual is not proof
of correct localisation. Optional non-negativity is post-hoc coefficient
clipping, not constrained optimisation.

This branch contains code and tests, not migrated evidence. Presence here does
not reproduce or replace the Phase 0-4, topology-prior, EPANET, scaling,
placement, or adaptive-ML findings retained on other branches.
