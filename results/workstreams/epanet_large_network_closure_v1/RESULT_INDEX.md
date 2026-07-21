# Result index

Status: infrastructure/pilot workstream. See `summaries/headline_results.json`
for the machine-readable execution status.

- `inventory/`: frozen family, sensor, and asset-candidate inventories.
- `hydraulics/`: baseline, perturbation, failure, and common-success comparisons.
- `matrices/`: all-junction matrices, deterministic sensor slices, and metadata.
- `identifiability/`: rank, singular-value, cosine, and ambiguity diagnostics.
- `inverse/`: labelled linear-identifiability cases and aggregates.
- `summaries/`: summaries regenerated from row-level ledgers.
- `figures/` and `tables/`: derived publication/report/presentation artifacts.
- `manifests/`: environment, command, input, and output provenance.

Any current figures are preliminary and reflect only the networks listed in the
headline manifest. Unexecuted frozen networks remain outside the pilot numerator;
the full 25-network family and full 10-network n100/n150 denominator have not been
completed unless the headline manifest explicitly says otherwise. This workstream
cannot yet establish corrected Phase 3, operational, or field conclusions.

## Executed pilot

Executed networks: `seed_20260721:n100`, `seed_20260721:n150`, `seed_20260721:n45`.

| Network | Engine | Baseline | Columns | Matrix |
|---|---|---:|---:|---|
| seed_20260721:n45 | `epanet_matched` | True | 44/44 | complete_matrix |
| seed_20260721:n45 | `local_flow_initialised` | True | 44/44 | complete_matrix |
| seed_20260721:n45 | `local_zero_start` | True | 44/44 | complete_matrix |
| seed_20260721:n100 | `epanet_matched` | True | 99/99 | complete_matrix |
| seed_20260721:n100 | `local_flow_initialised` | True | 20/99 | partial_matrix |
| seed_20260721:n100 | `local_zero_start` | False | 0/99 | failed_matrix |
| seed_20260721:n150 | `epanet_matched` | True | 149/149 | complete_matrix |
| seed_20260721:n150 | `local_flow_initialised` | True | 143/149 | partial_matrix |
| seed_20260721:n150 | `local_zero_start` | True | 96/149 | partial_matrix |

All ten declared figures are pilot/preliminary until the remaining frozen seeds are run.

## Final status

`closed_as_pilot_evidence`

This preserved pilot established the first selected n45/n100/n150 EPANET
large-network completion result and motivated the frozen full-family v2 study.
Closure applies only to matched-equation algebraic and numerical sensitivity
evidence; it does not establish calibrated absolute pressures, operational
hydraulic validity, field performance, or independent nonlinear leak
generalisation. See the v2 and datum/fragility closeouts for the completed
family and reference-datum result.
