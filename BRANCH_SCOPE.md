# Branch scope: `localisation-extensions`

This branch builds compact localisation experiments on the curated forward,
LASSO, and Ridge baseline. It keeps all cases deterministic and in memory.

It carries the compact Titahi Bay work forward and adds an external-data L-Town
time-series benchmark. BattLeDIM data remain downloaded, ignored, and outside
the repository.

## Included

- Structural validation for an in-memory pipe network.
- Steady-state, demand-driven Hazen-Williams head-loss equations.
- A SciPy HYBR nonlinear hydraulic solve with convergence and residual output.
- One fixed source/reference index with demand compensation and relative head.
- Deterministic pressure/head measurement selection with optional synthetic
  noise.
- Forward or central finite-difference leak sensitivities.
- A common inverse-solver interface, LASSO, and Ridge.
- Implicit automatic differentiation of the hydraulic residual equations.
- Sensitivity evaluation at explicit operating points, including labelled
  true-state oracle diagnostics.
- Exhaustive single-leak nonlinear node and magnitude inversion.
- Point estimates, pipe-length distance, top-k candidate sets, and held-out
  rank calibration.
- Bootstrap magnitude intervals and candidate sets under declared measurement
  and model-error samples.
- Explicit regularisation metadata and optional post-hoc clipping.
- Three no-write end-to-end examples, including a deterministic compact 45-node
  Titahi Bay fixture and an external-data L-Town workflow, plus focused tests.
- A clean all-node, three-magnitude sweep that isolates linearisation error
  before introducing measurement noise and demand/model error.
- A held-out all-node, three-magnitude nonlinear robustness breakdown using
  separate exact-node and 500 m network-distance local-area targets under
  deterministic demand/model error and measurement noise.
- A paired clean, measurement-only, demand-only, and combined-error ablation
  that keeps the supplied Titahi Bay sensor placement fixed.
- A mean-preserving 24-hour L-Town residential pattern applied uniformly to the
  existing Titahi Bay demands, with individual and stacked single-node fits.
- Compact Autograd, NumPy, pandas, SciPy, scikit-learn, and WNTR runtime dependencies.
- Loading and hourly alignment of public BattLeDIM demand, flow, pressure,
  level, and optional leakage-truth files.
- WNTR hydraulic snapshots of the nominal L-Town EPANET model, including AMR
  demand overrides and fixed-flow junction leak hypotheses.
- Demand-conditioned Ridge residuals, calibrated lagged-change detection,
  pressure-only all-junction finite-difference ranking with measured-background
  bias removal,
  nonlinear top-candidate reranking, bootstrap diagnostics, and event metrics.

## Excluded

- Full `data/` or `results/` packages, frozen protocols, archives, figures, and
  reports. Only the network constants required by the compact Titahi Bay test
  are retained in code.
- GIS/random network generators, CSV scenario pipelines, and external fixtures.
- OLS, TSVD, NNLS, Elastic Net, Positive Ridge, graph regularisation, adaptive
  ML, multiple-leak nonlinear inversion, and leak-count models.
- Broad automatic research parameter-selection workflows beyond the focused,
  labelled 2018 detector grid; retained benchmark/result packages.
- Committed BattLeDIM files, retained result packages, and large-network closure
  claims beyond the focused L-Town workflow.
- Notebooks, plotting, presentations, and report builders.

## Scientific boundary

The compact in-memory model excludes elevations/reservoir pressure, pumps, valves, tanks,
controls, transients, pressure-dependent demand/leaks, and multiple fixed-head
sources. Node and sensor arguments are positional indices; the example uses
contiguous node IDs with source index `0`. The source column is computed for
diagnosis but removed before inversion.

The sensitivity matrix remains a local approximation, and correlated columns can
make the inverse problem non-unique. A small measurement residual is not proof
of correct localisation. Optional non-negativity is post-hoc coefficient
clipping, not constrained optimisation.

The L-Town adapter is a separate WNTR snapshot path that includes the nominal
EPANET components. Its inference leak is a fixed extra junction demand, not a
pressure-dependent reconstruction of the benchmark's pipe leak. BattLeDIM pipe
labels are used only for location-free detection evaluation; nodal localisation
uses controlled synthetic junction truth.
Fixed top-k and bootstrap sets are not coverage guarantees until calibrated on
independent nodal event rankings. Large all-node sweeps are suitable for offline
testing, not a real-time operational claim.

The deterministic L-Town smoke case is model-consistent by construction: it
adds a simulated nodal pressure change to the measured hourly background and
removes that background bias during inversion. It verifies node-only numerical
behaviour and sensor placement, not robustness to structural hydraulic error.

The Titahi Bay hourly experiment transfers only a normalised public benchmark
pattern. Applying one multiplier uniformly to every demand node preserves the
spatial demand allocation but cannot represent independently changing
neighbourhood demand. Stacking such snapshots can average error, but it need
not add independent spatial information.

This branch contains code and tests, not migrated evidence. The Titahi Bay case
uses realistic GIS-derived topology and pipe context with synthetic demands,
sensors, and leaks. Its presence here does not reproduce or replace the Phase
0-4, topology-prior, EPANET, scaling, placement, or adaptive-ML findings retained
on other branches.
