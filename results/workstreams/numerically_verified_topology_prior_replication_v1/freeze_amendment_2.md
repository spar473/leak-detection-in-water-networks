# Freeze amendment 2: unrestricted Ridge numerical rank

The first two-leak calibration attempt exposed scale-sensitive numerical-rank
choices for the unrestricted Ridge comparator at `lambda = 0`. The attempt had
105 invalid unrestricted solves across 17 configuration rows; every bounded
solve passed. No corrected test file was read, and the superseded attempt is
preserved under `replication/`.

Before restarting calibration, the unrestricted production implementation was
frozen as common-scaled `scipy.linalg.lstsq` with pivoted QR
(`lapack_driver="gelsy"`, `cond=1e-12`). Its independent reference was frozen as
common-scaled divide-and-conquer SVD (`lapack_driver="gelsd"`, `cond=1e-12`).
Both divide the augmented matrix and observation by
`max(||b||_2, float64 tiny)`. This common positive scaling and shared numerical
rank cutoff do not change the stated objective.

A calibration-only audit of all 20,800 retained unrestricted two-leak cases
gave:

- production normalised stationarity maximum: `2.1168373238587785e-09`;
- reference normalised stationarity maximum: `2.997564711156755e-09`;
- protocol objective-gap maximum: `3.6550092138210793e-19`;
- problem-scaled objective-gap maximum: `7.07558421848368e-11`;
- relative prediction-difference maximum: `6.3725e-06`;
- validity failures: zero.

The complete unrestricted calibration grid is consequently added to Gate 1.
No bounded solver, objective, grid, performance threshold, selection rule, or
test-access rule changes. Authoritative replication outputs begin in the new
`replication_final_v2/` version only after the expanded Gate 1 passes. The
intermediate `replication_final/` directory is a separately retained execution
attempt terminated by the command wrapper before calibration completed.
