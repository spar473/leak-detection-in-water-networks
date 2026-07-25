# Node-Sensor Density Scaling — Pilot Readout

**Protocol:** `node_sensor_density_scaling_v1` (Protocol A)
**Scope:** the frozen "Pilot dependency" section only — 110 attempts, in two
labelled parts. No attempt outside this scope was generated.
**Status:** pilot complete; awaiting the user's two separate go/no-go
authorisations before either tier's remaining cells may be generated.

## What was run

- **Densification probe:** sizes 45 and 90, seeds `20260801`/`20260802`, both
  initialization policies, all 11 cases = **88 primary attempts**, plus the
  sensitivity-eligibility pass on all 4 cells (all 4 reached a converged
  `flow_derived` baseline).
- **Large-scale probe:** size 400, seed `20260801`, both initialization
  policies, all 11 cases = **22 primary attempts**. Its `flow_derived`
  baseline did not converge, so its sensitivity-eligibility pass was correctly
  skipped and recorded as `hydraulic_generation_failed`, per the frozen rule.
- Combined: **110/110 primary attempts generated**, all retained regardless of
  outcome. All 7 frozen source hashes and all 5 GIS snapshot hashes were
  verified unchanged before generation. `requirements-lock.txt`'s primary
  environment (NumPy 2.0.0/SciPy 1.14.0/pandas 2.2.2/Matplotlib 3.9.0) was
  confirmed installed before any solve.

## Primary convergence results

| Probe | Policy | Converged / attempted |
| --- | --- | ---: |
| Densification (n45, n90 × 2 seeds) | `zero_start` | 39 / 44 |
| Densification (n45, n90 × 2 seeds) | `flow_derived` | **44 / 44** |
| Large-scale (n400 × 1 seed) | `zero_start` | 0 / 11 |
| Large-scale (n400 × 1 seed) | `flow_derived` | **0 / 11** |

At the densification extremes, `flow_derived` initialization fully rescues
every `zero_start` failure without losing a success (5 recovered, 0 lost),
reproducing Phase 2's finding on genuinely independent seeds at a finer size
step. At n400, **neither policy converges on any of the 11 cases**; both
stagnate or exhaust `maxfev=4000` with residuals just above tolerance
(`optimizer_stagnation_status_4/5`, `maximum_evaluations_status_2`,
`continuity_residual_failed`) — the same finite-stagnation signature Phase 2
classified at n150, not disconnection or non-finite states. This is a direct,
if narrow (n=1 network), answer to the protocol's second question: the
flow-derived intervention does not transfer to n400 under this frozen
zero-retry, zero-continuation contract.

## Sensitivity-eligibility pass (densification only)

| Cell | Flow-derived baseline converged | Columns converged / attempted | B-eligible |
| --- | :---: | ---: | :---: |
| n45 / seed 20260801 | yes | 44 / 44 | **yes** |
| n45 / seed 20260802 | yes | 7 / 44 | no |
| n90 / seed 20260801 | yes | 80 / 89 | no |
| n90 / seed 20260802 | yes | 15 / 89 | no |
| n400 / seed 20260801 | no | 0 / 0 | no |

Only **1 of the 4** densification cells reached full B-eligibility (every
non-source candidate column converged), even though all 4 flow-derived
baselines converged. This is a materially different — and much lower — yield
than "baseline converges implies eligible." It is the single most consequential
finding for downstream planning: Protocol B1/B2's own stated ceiling of "up to
100 × 2 × 2 = 400 configurations, if every Protocol A cell were B-eligible" is
likely a substantial overestimate. Treat this as directional, not a validated
rate: it comes from 4 trials at the grid's own extremes, with the 8 interior
sizes (50–85) completely unsampled.

## Measured wall-clock (seconds; see `wallclock_summary.csv`)

| Probe | Stage | n | mean | median | sum |
| --- | --- | ---: | ---: | ---: | ---: |
| Densification | network generation | 4 | 6.83 | 6.97 | 27.32 |
| Densification | hydraulic solve (`zero_start`) | 44 | 0.0090 | 0.0072 | 0.394 |
| Densification | hydraulic solve (`flow_derived`) | 44 | 0.0100 | 0.0074 | 0.440 |
| Densification | sensitivity column | 266 | 0.0031 | 0.0027 | 0.824 |
| Large-scale | network generation | 1 | 26.97 | 26.97 | 26.97 |
| Large-scale | hydraulic solve (`zero_start`) | 11 | 0.320 | 0.317 | 3.517 |
| Large-scale | hydraulic solve (`flow_derived`) | 11 | 1.582 | 1.622 | 17.404 |
| Large-scale | sensitivity column | 0 | — | — | 0 (baseline never converged) |

Large-scale generation and per-attempt solve cost is not assumed linear from
the 45–90 range, and was measured directly at n400 as the protocol requires.

## CPU-hour projections (`cpu_hour_projection.json`/`.csv`)

**Densification grid — remaining 2,112 attempts across 96 networks:**

| Component | Projected CPU-hours |
| --- | ---: |
| Network generation (linear interpolation, n45↔n90 measured means) | 0.182 |
| Hydraulic solves (both policies) | 0.0056 |
| Sensitivity-eligibility pass (upper bound: assumes every remaining baseline converges and every column is attempted) | 0.0050 |
| **Total (upper bound)** | **≈ 0.19 CPU-hours (≈ 12 minutes)** |

**Large-scale tier — remaining 528 attempts across 24 networks:**

| Model | Projected CPU-hours |
| --- | ---: |
| Flat rate at n400's measured mean | 0.319 |
| Linear-in-node-count anchored at n400 | 0.328 |
| Sensitivity-eligibility pass | **not projectable** — zero columns were measured, because the one probed cell's baseline never converged, and none of the other four frozen sizes (150, 250, 550, 700) were sampled |

**Compute cost is not the constraint for either tier** — both remaining
tiers are sub-hour on a single machine. The real gating question is
scientific yield, not affordability.

## Downstream Protocol B1/B2 cost projection (`protocol_b_cost_projection.json`)

Protocol B1/B2 do not re-solve hydraulics; they read rows of the
all-candidate-node sensitivity matrix this protocol already produces for
B-eligible cells, then run comparatively cheap linear inverse-method sweeps.
Using the pilot's observed B-eligibility rate (1/4 = 25%, **not** a validated
rate — see caveat above):

| Quantity | At protocol's stated ceiling (100% B-eligible) | Projected at pilot's observed 25% rate |
| --- | ---: | ---: |
| B-eligible cells (of 100) | 100 | ~25 |
| B1/B2 configurations (`cells × 2 leak counts × 2 sensor tiers`) | 400 | ~100 |
| Scenarios (`configurations × 25`) | 10,000 | ~2,500 |

The binding constraint on B1/B2's realised scope is the measured
B-eligibility rate, not compute cost.

## Go/no-go recommendations

**Densification grid (remaining 2,112 attempts): recommend GO.**
Compute cost is negligible (≈12 minutes projected), `flow_derived`
initialization continues to work as a full rescue at these sizes on
independent seeds, and the low, uncertain B-eligibility rate (1/4 pilot cells)
is itself a reason to run the full grid rather than stop early — with only 4
of 100 cells sampled, the full grid is the cheapest way to get a real
B-eligibility rate instead of a 4-trial guess, and every attempt is retained
in the denominator regardless of outcome per the frozen contract.

**Large-scale tier (remaining 528 attempts): recommend caution / lean
NO-GO pending your review.**
The pilot's only large-scale cell failed primary convergence under both
policies on all 11 cases — including the `flow_derived` intervention that
fully rescued the densification tier. Compute cost to run the remaining 24
networks is also cheap (≈0.32–0.33 CPU-hours), so there is no affordability
reason not to proceed, but with this single frozen zero-retry, zero-continuation
contract there is a real prospect the entire 550-attempt tier returns 0
B-eligible cells, exactly mirroring Phase 3's n100/n150 sensitivity-generation
failure at a size four times larger. Two honest options, both consistent with
the protocol's stage gates:
1. **No-go for now**: do not spend the tier's remaining budget under the
   current contract; consider this an early, cheap signal that the large-scale
   tier likely needs a design change (e.g., retry/continuation, a different
   intervention, or a smaller large-scale floor) before further generation is
   worthwhile.
2. **Go anyway**: since cost is trivial and a documented full-family failure
   is itself acceptable, preregistered evidence (as Phase 3's partial no-go
   was for Phase 4), you may prefer to complete all 25 large-scale networks
   now to get the complete picture across all five sizes (150/250/400/550/700)
   in one pass rather than pausing again.

Both tiers' sign-offs are independent; you may authorise one without the
other, per the frozen stage-gate contract.

## Claim boundary

This pilot supports only a cost/feasibility estimate and a narrow numerical
snapshot at the grid's extremes (n45, n90, two seeds each) and one large-scale
midpoint (n400, one seed). It is not a claim about the full 100-network
densification grid or the 25-network large-scale tier, and per the protocol it
does not itself resolve Protocol A's scientific question or authorise Protocol
B1/B2 to begin.
