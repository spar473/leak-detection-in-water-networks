# EPANET large-network closure v1 protocol draft

Status: working protocol draft; not a frozen authority and not a completed study.

## Scientific questions

1. Can EPANET generate complete matrices for frozen n100/n150 networks?
2. Does frozen flow-derived initialisation close the local-solver gap?
3. Where both local starts succeed, are states and matrices equivalent?
4. Where local and EPANET succeed, do heads, flows, and sensitivities agree?
5. Do larger networks have worse rank, column ambiguity, or linear localisation?

## Frozen inputs and matched assumptions

Inputs are read from `results/next_phase/cross_seed_generalisation_v1` for seeds
20260721, 20260722, 20260723, 20260724, 20260725. The study retains topology, demands, pipe
properties, sensor sets, and declared asset candidates. Hydraulics are steady
state, demand driven, Hazen-Williams, zero junction elevation, zero-metre source
reference, and EPANET 2.2. No frozen input or closeout is modified.

## Matrix contract

One baseline and one perturbation per non-source junction are solved at
`epsilon = 1e-05 m^3/s`. `A_all` contains all non-source observation
rows by all non-source candidate columns in deterministic node order, in
`m per (m^3/s)`. Sensor matrices are exact row slices of `A_all`.

## Hydraulic paths and acceptance

The paths are `local_zero_start`, `local_flow_initialised`, and
`epanet_matched`. Local solver settings remain 200 iterations/evaluations,
project tolerance `1.0e-06 m^3/s`, and root tolerance
`1.0e-09`. EPANET must return a backend code below 100, finite
states, and continuity L-infinity at most
`1.0e-08 m^3/s`. A matrix is complete only when
the baseline and every declared column are valid and finite. Warnings and
failures are retained, never converted to successes.

## Metrics and inverse scope

Hydraulic and matrix agreement, numerical rank, entropy effective rank,
singular spectra, column cosines, graph distance, and ambiguity families at
0.95, 0.98, and 0.999 are computed only where their prerequisites exist.
The inverse stage is a noiseless single-leak `A @ x` identifiability ceiling
using validated NNLS and fixed positive Ridge; all-node and asset-candidate
conditional scopes are reported separately. Residual is supporting evidence.

## Failure handling, outputs, and claim boundary

Every attempt remains in ledgers and incomplete matrices retain NaN columns.
Summaries use declared attempts as denominators. Figures read saved CSV/JSON/NPY
evidence and never rerun hydraulics. Conclusions are restricted to these frozen,
matched-equation synthetic networks; no field, SCADA, pressure-calibration,
operational, or realistic multi-state claim is authorised.
