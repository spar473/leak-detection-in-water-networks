# Invalidated-versus-corrected audit

The Phase 4 machine-readable outputs named by its closeout were absent from the
repository. They were reconstructed from the frozen Phase 4 source and the
committed Phase 3 bytes in `invalidated_reconstruction/`. The known Phase 3
manifest-hash inconsistency is retained. These outputs are invalidated
diagnostic artefacts, not evidence of correctness.

## Numerical consequences

- legacy backend successes: 23,040/23,040;
- legacy solves passing the frozen numerical contract: 7,959/23,040;
- legacy numerically invalid solves: 15,081;
- corrected test solves failing the frozen contract: 2;
- materially changed coefficient vectors: 19,248;
- changed Top-1 rankings: 13,312;
- changed full rankings: 20,817;
- changed selected configurations: 736/1,280;
- aggregate effect-direction reversals: 28.

## Method-level audit

| View | Method | Rows | Legacy valid | Material coefficient changes | Top-1 changes |
|---|---|---:|---:|---:|---:|
| one_leak | graph_positive_ridge | 3840 | 1174 | 3816 | 2589 |
| one_leak | nnls | 3840 | 0 | 3840 | 3154 |
| one_leak | positive_ridge | 3840 | 1036 | 3840 | 2651 |
| one_leak | ridge | 3840 | 3048 | 1298 | 320 |
| two_leak | graph_positive_ridge | 1920 | 672 | 1916 | 1354 |
| two_leak | nnls | 1920 | 0 | 1920 | 1667 |
| two_leak | positive_ridge | 1920 | 533 | 1920 | 1418 |
| two_leak | ridge | 1920 | 1496 | 698 | 159 |

## Interpretation

Backend success was not a numerical-validity result. Correcting the solver
materially changed coefficients, rankings, parameter selections, and several
effect directions. The corrected workstream nevertheless does not establish a
graph-prior benefit; agreement or disagreement with the invalidated replay is
not used as evidence for that conclusion.
