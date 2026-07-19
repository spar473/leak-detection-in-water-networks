# EPANET large-network closure v2 protocol

Status: configuration frozen before noisy aggregate evaluation.

The declared family is five seeds (20260721, 20260722, 20260723, 20260724, 20260725) by five sizes
(45, 60, 75, 100, 150), denominator 25 networks. EPANET uses the frozen Phase 3
topology, demands, pipe properties, epsilon `1e-05 m3/s`, and all
non-source junctions in deterministic node order. Sensor matrices are exact row
slices of one all-junction matrix.

Clean observations use `A_epanet @ x_true` and the same `A_epanet` for inverse
solution and are labelled `exact_matrix_noiseless_identifiability_ceiling`.
Noise conditions are `noiseless, independent_sensor_noise, common_pressure_drift, combined_noise_and_drift` with independent and common
standard deviations of `1.0e-04 m`, frozen in
`config/noise_stress_config.json`. They are linear stress tests, not nonlinear
EPANET truth. Positive Ridge uses fixed alpha `1.0e-12` and is
not tuned on noisy labels.

Sensor-fraction bands are fixed at `(0.0, 0.15, 0.2, 0.25, 1.0)` before localisation
aggregation. Failed networks and cases remain in completion/failure ledgers.
V1 is read-only and protected by `manifests/v1_preservation_hashes.json`.

EPANET warning codes are retained independently of the frozen completion gate.
Warning code 6 denotes negative pressure at one or more positive-demand
junctions. Such cases can complete this algebraic diagnostic when their states
are finite and continuity is at most
`1.0e-08 m3/s`, but cannot support physical
feasibility or operational claims.
