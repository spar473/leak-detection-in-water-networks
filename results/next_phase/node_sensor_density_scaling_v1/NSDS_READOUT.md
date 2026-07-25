# Node-Sensor Density Scaling — Densification Grid Readout

## Scope

This closes out the densification tier only (10 sizes x 10 seeds, 100 networks, 2,200 primary attempts), authorised 2026-07-24. The large-scale tier (150-700 node, 550 attempts) remains deferred and is not covered here.

## Convergence by policy

| Policy | Converged / attempted | Rate |
| --- | ---: | ---: |
| flow_derived | 1100 / 1100 | 100.0% |
| zero_start | 939 / 1100 | 85.4% |

First degraded size (frozen definition): zero_start = 65, flow_derived = None.

## Rescue

zero_start failures: 161; recovered by flow_derived: 161; lost successes: 0.

## Sensitivity-eligibility and B-eligibility

100/100 cells reached a converged flow_derived baseline and were attempted for sensitivity eligibility. 61/100 cells (rate 61.0%) are B-eligible: every non-source candidate-node finite-difference column converged. This is the realised rate that supersedes the pilot's 4-cell (25%) estimate.

## Claim boundary

Controlled synthetic numerical behaviour of the current local head-based solver across independently generated seeds on the densified 45-90 node family only; not field, absolute-pressure, operational, or large-scale (150-700 node) validity. The large-scale tier is deferred and unresolved.
