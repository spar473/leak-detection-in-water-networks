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
- Two additional no-write synthetic test-selection scripts: one temporary
  pressure sensor or one known nodal withdrawal, selected to distinguish a
  shortlisted pair using a finite node/fixed-flow catalogue and the existing
  in-memory forward solver. Final scoring retains the entire catalogue and a
  common leak hypothesis across measurements; active testing includes an
  equal-measurement repeat-only control.
- A paired 12,320-trial no-write sweep over all 44 leak nodes, three on-grid
  magnitudes, two off-grid magnitudes, three noise levels, and 10% demand
  allocation error, with random-sensor and random-withdrawal controls.
- A no-write, exact-model comparison that crosses the supplied sensor set and
  two one-sensor follow-up rules with catalogue residual/RMSE and fixed-signature
  cosine localisation. Casillas-style sensor-placement optimisation is excluded.
- A no-write, paired one-node passive comparison on the population-scaled
  demand case at a known 0.005 L/s leak and fixed variance-equivalent Gaussian
  pressure noise. It contrasts closest-pair separation with an independent
  reading exactly at the initial top-ranked candidate and reports results both
  before and after the initial detection gate.
- A no-write all-44-node sensor-budget curve that sequentially adds each
  uninstrumented node under the same low-flow and noise conditions. It reports
  pooled and per-node target attainment without using truth in placement.
- A matching zero-measurement-noise structural control with an explicit
  hydraulic head tolerance, so numerical differences are not called physical
  distinguishability.
- An ascending, no-write leak-magnitude threshold search at a fixed adaptive
  sensor budget, with pooled and per-node coverage targets and no interpolation
  beyond the tested grid.
- A no-write descending leak-magnitude sweep that separates ideal chi-square
  no-leak rejection power from localisation, with an explicit false-alarm rate.
- A no-write classical search evaluation that hides leak magnitude from the
  locator, uses exhaustive nonlinear node-wise fitting as the reference, and
  tests a finite best-first queue based on fitted linearised residuals.
- A no-write, one-step active binary-partition search that fits one common
  unknown leak across normal and controlled-withdrawal states and includes a
  paired repeat-only control. Infeasible simulated actions are reported.
- A no-write blind paired follow-up validation that shares hidden truth,
  initial noise, and persistent demand error across passive and active arms.
  It includes random-sensor, random-withdrawal, and repeat-only controls and
  distinguishes one-field-action comparisons from unequal measurement counts.
- Zero-to-five sequential field-action curves for selected and random passive
  sensors, repeat-only sensing, and selected and random controlled withdrawals.
- A no-write 12-fixed-plus-one-mobile passive test that relocates the same
  sensor to the current top candidate and retains cumulative noisy readings.
- A no-write finite-grid Bayesian single-leak locator and matched-evidence
  comparison against exhaustive least squares. It uses explicit uniform node
  and leak-magnitude priors and a Gaussian measurement-noise likelihood; demand
  and pipe-parameter uncertainty are not yet integrated into the posterior.
- A no-write matched five-arm Bayesian comparison using pressure-dependent
  emitter truth: repeat-only, 12 fixed plus one mobile sensor, withdrawal,
  inlet-pressure control, and exhaustive pressure-plus-withdrawal selection.
  Candidate emitter coefficients are hydraulically calibrated to a common
  normal-state flow grid; action and measurement budgets remain explicit.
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
- An opt-in population-scaled Titahi Bay demand case that retains the original
  nodal proportions while scaling the residential total to 6,453 people at
  220 L/person/day. The original demand case remains the reproducible default.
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

The population-scaled demand case is still synthetic. Census population and a
regional per-person use reference determine only its aggregate residential
volume; neither source identifies the population or consumption served by each
model node.
