# Phase 2C Baseline Readout — Retry-Disabled Scaling Study

## Scientific decision

The first degraded size is n90 under the frozen definition. Deterioration is
progressive overall rather than an abrupt n100-only transition:

| Size | Converged / attempted | Rate |
| ---: | ---: | ---: |
| 45 | 11 / 11 | 100.0% |
| 60 | 11 / 11 | 100.0% |
| 75 | 11 / 11 | 100.0% |
| 90 | 9 / 11 | 81.8% |
| 100 | 9 / 11 | 81.8% |
| 125 | 7 / 11 | 63.6% |
| 150 | 1 / 11 | 9.1% |

All 77 attempts are retained. There are 17 MINPACK status-5 stagnations, one
status-4 stagnation, and no exception, nonfinite-state, disconnected, or
source-unreachable case.

## Diagnostic interpretation

- Network size has Spearman correlation `-0.614` with convergence and `+0.881`
  with function-evaluation count across the 77 controlled cases.
- All 77 final MINPACK R factors are numerically full rank.
- Median approximate R-factor condition number is `1.58e6` for failures and
  `1.77e6` for successes. Conditioning alone does not separate outcomes.
- Median maximum absolute final head is `4.98e-4` for failures versus `9.43e-2`
  for successes. Ten of 18 failures remain below `1e-3`, close to the zero-head
  initial state.
- All failures are finite but miss the unchanged scaled-residual acceptance
  threshold. They are not hidden near-successes.
- The n150 no-leak baseline itself stagnates for the seed-20260606 controlled
  topology, while the historical seed-20260609 n150 baseline converged. Size is
  therefore interacting with generated topology; it is not an isolated causal
  variable.
- Bridges rise to 84 and maximum source distance to 30 hops at n150, but these
  descriptive changes are confounded with the generated topology.

## Failure classification

The Phase 2C decision is `local_numerical_failure_with_topology_interaction`.
The evidence does not indicate disconnected graphs, source imbalance,
nonfinite hydraulics, or a rank-deficient final approximate Jacobian. The
leading mechanism is stagnation from the zero-head/zero-flow initial region in
an increasingly costly, topology-dependent nonlinear solve. This remains a
diagnostic interpretation until interventions and EPANET comparisons are run.

## Frozen evidence

- `attempt_diagnostics.csv` SHA-256:
  `6ae1c9f7331f60616511cc6a7286ec65da10226b3109c525719bf20391a147ad`.
- `case_manifest.csv` SHA-256:
  `ff80d70ba71e8e57c9bda94c59e49e845c9d1c8d82350ddc09960dea50110155`.
- `baseline_summary.json` SHA-256:
  `772e1845f4ef1979e4c6216e6c4a04d20c538e9f176d62393acb82cb25748935`.

No baseline threshold, case, denominator, or solver setting was changed after
inspection.
