# Phase 2 Hydraulic Numerical-Stability Readout

## Outcome

Phase 2 is complete and reviewed. Controlled retry-disabled convergence first degrades at n90 and declines to 1/11 at n150. The mechanism is local numerical stagnation interacting with topology and zero-head initialisation, not disconnected data or shared hydraulic infeasibility.

## Baseline convergence

| Size | Converged / attempted | Rate |
| ---: | ---: | ---: |
| 45 | 11 / 11 | 100.0% |
| 60 | 11 / 11 | 100.0% |
| 75 | 11 / 11 | 100.0% |
| 90 | 9 / 11 | 81.8% |
| 100 | 9 / 11 | 81.8% |
| 125 | 7 / 11 | 63.6% |
| 150 | 1 / 11 | 9.1% |

All 77 cases are retained. Eighteen fail: 17 MINPACK status-5 stagnations and one status-4 stagnation.

## Mechanism evidence

- Every graph is connected, source-reachable, and demand-balanced.
- Every final approximate MINPACK R factor is numerically full rank.
- Approximate condition number alone does not separate success from failure.
- Ten of 18 failures remain within `1e-3` of the zero-head initial state.
- Size correlates with lower convergence (Spearman `-0.614`) and higher evaluation count (`+0.881`).
- The seed-20260606 n150 no-leak baseline stagnates, while the historical seed-20260609 baseline converged; topology and size are interacting rather than size acting alone.

## Interventions

| Intervention | Converged | Recovered failures | Lost successes | Total runtime |
| --- | ---: | ---: | ---: | ---: |
| flow_derived_initial_heads | 77/77 | 18 | 0 | 1.52 s |
| minpack_diag_scaling | 55/77 | 4 | 8 | 1.53 s |
| least_squares_trf_jac | 0/77 | 0 | 59 | 865.27 s |

Flow-derived initial heads recover all 18 baseline failures without losing a success. Explicit MINPACK variable scaling is inconsistent. Zero-start trust-region least squares fails every case at very high cost.

## Independent engine

EPANET converges on 33/33 fixed n75/n100/n150 cases. It converges on all 12 local failures in the compared n100/n150 subset. Maximum independently recomputed EPANET continuity residual is `5.558e-15 m^3/s`.

The separately preregistered completeness supplement expands the same contract to all seven sizes: EPANET converges on 77/77 cases and on all 18 local failures. The original 33-case table is retained unchanged.

This classifies the disagreements as local numerical failures. It does not justify silently replacing the baseline solver; the improved initialization remains a tested intervention.

## Claim boundary

Controlled synthetic numerical stability for the current zero-reference-head, demand-driven local solver; not field, absolute-pressure, operational, pressure-dependent, multi-boundary, or time-dynamic validation.
