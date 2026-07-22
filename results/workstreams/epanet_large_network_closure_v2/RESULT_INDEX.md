# EPANET large-network closure v2 result index

Machine-readable status is in `summaries/workstream_status.json`.

- `audit/`: v1 verification, alignment, margins, reconstruction, controls.
- `inventory/`: all 25 frozen networks and 80 sensor configurations.
- `hydraulics/`, `matrices/`: failure-aware matched EPANET generation.
- `identifiability/`: rank, cosine, ambiguity, and singular diagnostics.
- `inverse/clean/`: exact-matrix noiseless ceiling.
- `inverse/noise_stress/`: preregistered fixed linear perturbations.
- `comparisons/`: highest-count, matched-fraction, fixed-count, seed-paired views.
- `summaries/`, `figures/`, `tables/`: derived evidence only.

`summaries/backend_warning_audit.md` records the shared EPANET warning-code-6
boundary. Completion means passing the frozen finite-state/continuity matrix
gate; it does not mean pressure-feasible or operationally valid hydraulics.

The local warm-start/continuation stretch diagnostic is not executed unless the
status manifest explicitly records it as complete.

## Final status

`closed_as_full_family_matched_equation_evidence`

All 25 frozen networks and all 2,125 declared EPANET perturbation columns
completed. Exact-matrix noiseless localisation remains an
`exact_matrix_noiseless_identifiability_ceiling`: its clean performance is
fragile under fixed numerical perturbations. The subsequent datum validation
shows code 6 is a reference-datum artefact under this DD contract. Closure is
limited to matched-equation algebraic and numerical sensitivity evidence, not
calibrated absolute pressures, operational hydraulics, field performance, or
independent nonlinear leak generalisation.
