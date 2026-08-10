# Solver–Placement Generalisation Pilot v1 — Report

Protocol: `PREREGISTRATION.md` (SHA-256 `5414184fe469b33a39f1adf3d8c9f28cb5ae83e7bed3c01b8dcd1e7809bff1b7`, verified at run time)
Git commit: `ffb4238b1350cb47deb319f0c7a97f2f636849f7`
Seeds: `20260804` (n45/12), `20260805` (n60/12)
Bootstrap: 2,000 state-clustered resamples, 95% two-sided intervals

> **Threshold rule not yet ratified.** The practical-effect thresholds were frozen
> and checksummed before any locked-test state was generated, which is the
> statistical requirement, but supervisor sign-off is still open — see
> `THRESHOLD_RATIFICATION.md`. Every *verdict* below therefore carries that label.
> The *estimates and intervals* do not: they are computed independently of the rule
> and are unaffected by any later change to it.

## What this study is, and is not

It estimates the **solver main effect** and **solver-by-placement interactions**.
It is not a placement-objective selection study. It cannot rank placements, promote
an objective, revive the coherence objectives rejected in the rejection pilot v2, or
authorise the sensor-count/objective sweep. Any placement decision requires a
separate protocol.

## Headline findings

**1. The solver main effect replicates across both networks, and clears both
thresholds on both.** Within-two-hop success rises by +0.209 [+0.169, +0.241] on n45/12 and +0.209 [+0.138, +0.282] on n60/12. The adverse tail improves by -4.0 [-5.333, -3.000] and -5.7 [-7.667, -4.000] hops respectively. The point estimates on the two networks agree to
three decimal places; that precise an agreement is a coincidence of rounding, but the
intervals overlap across most of their range, which is the claim that matters: **the
solver advantage is not a property of one network.**

**2. There is no layout on which NNLS wins.** Every placement's solver contrast is
positive on both networks, and every one of them clears the primary threshold. The
direction of the effect is invariant to layout; only its size moves.

**3. The adverse-tail safeguard bites, and it bites on the condition-number layout.**
`greedy_condition` is a **trade-off** on both networks: its p90 interval is [-3.000, +0.000] on n45 and [-4.000, +1.000] on n60, neither of which clears -0.5.
The solver makes the typical case better there without establishing that it makes the
worst decile better. Had the protocol used a primary-only rule, this would have been
reported as a clean win on all four layouts. It is not one.

**4. One interaction replicates: `nearest_competitor` × solver.** +0.220 [+0.166, +0.258] on n45 and +0.157 [+0.115, +0.196] on n60 — same sign, both clearing +0.05, intervals well clear of zero.
This confirms on fresh states and a second network what the rejection pilot v2 could only
hypothesise: the amplitude-adjusted separation objective helps specifically the solver
whose assumptions it encodes. Objective and solver share a model, and the benefit lives
in that pairing rather than in either component alone.

**5. The other interaction does not replicate.** `current_reference` × solver is -0.034 [-0.066, -0.005] on n45 and +0.037 [-0.010, +0.080] on n60 — **the sign flips**. Neither clears the practical threshold.
The n45 interval excludes zero while remaining far below +0.05, which is exactly the case
the practical-effect rule exists to catch: statistically distinguishable from zero,
operationally irrelevant.

**6. The v2 D-optimality duplication is network-dependent.** The rejection pilot v2
found that the regularised log-det objective selected exactly the condition-number
layout on n45/12. On the fresh states here it did **not** duplicate on `n45_sensors12`, differing by one sensor, but it duplicated
exactly on `n60_sensors12` (interaction identically zero).
The v2 finding was therefore a property of that network *and those states*, not a
stable fact about the objective. `d_optimal` remains diagnostic-only either way.

**7. Both datasets landed exactly on the feasibility floor.** Each generated 12
locked-test states and retained 10, against a floor of 10. Verdicts are
therefore issued, but this study is running at its minimum admissible power and the
intervals should be read with that in mind. The failures were not replaced, and they
disturbed the matched/mismatch balance in *opposite* directions on the two networks
(n45 lost two mismatch states, n60 lost two matched states) — which makes the
agreement between the two networks a little more convincing, not less.

## 1. Primary result: the solver main effect

Solver contrast is `nearest_signature - nnls_bvls`. The main effect is the
equal-weighted mean of that contrast over the three primary placements
(`current_reference`, `greedy_condition`, `nearest_competitor`). `d_optimal` is excluded.

| Dataset | Metric | Estimate | 95% CI | Threshold | Clears |
|---|---|---|---|---|---|
| `n45_sensors12` | within_2_hop | +0.209 | [+0.169, +0.241] | CI low >= +0.05 | yes |
| `n45_sensors12` | p90_graph_distance | -4.000 | [-5.333, -3.000] | CI high <= -0.5 | yes |
| `n60_sensors12` | within_2_hop | +0.209 | [+0.138, +0.282] | CI low >= +0.05 | yes |
| `n60_sensors12` | p90_graph_distance | -5.667 | [-7.667, -4.000] | CI high <= -0.5 | yes |

## 2. Solver contrast by placement

One row per (dataset, placement). Every arm saw the same hydraulic states,
the same scenarios, and the same noise field, so these are paired contrasts.

| Dataset | Placement | Role | Δ within-2-hop | 95% CI | Δ p90 GD | 95% CI | Verdict |
|---|---|---|---|---|---|---|---|
| `n45_sensors12` | `current_reference` | primary | +0.113 | [+0.062, +0.147] | -2.0 | [-4.000, -1.000] | **meaningful improvement** |
| `n45_sensors12` | `greedy_condition` | primary | +0.147 | [+0.115, +0.178] | -1.0 | [-3.000, +0.000] | **trade-off** |
| `n45_sensors12` | `nearest_competitor` | primary | +0.367 | [+0.310, +0.410] | -9.0 | [-9.000, -7.000] | **meaningful improvement** |
| `n45_sensors12` | `d_optimal` | diagnostic | +0.181 | [+0.155, +0.213] | -2.0 | [-4.000, -1.000] | **meaningful improvement** |
| `n60_sensors12` | `current_reference` | primary | +0.181 | [+0.112, +0.243] | -8.0 | [-9.000, -5.000] | **meaningful improvement** |
| `n60_sensors12` | `greedy_condition` | primary | +0.145 | [+0.068, +0.223] | -1.0 | [-4.000, +1.000] | **trade-off** |
| `n60_sensors12` | `nearest_competitor` | primary | +0.302 | [+0.212, +0.390] | -8.0 | [-10.000, -6.000] | **meaningful improvement** |
| `n60_sensors12` | `d_optimal` | diagnostic | +0.145 | [+0.068, +0.223] | -1.0 | [-4.000, +1.000] | **trade-off** |

## 3. Solver-by-placement interactions

Each interaction is that placement's solver contrast minus the
`greedy_condition` solver contrast. A positive interaction means the
solver change helps *more* on that layout than on the reference layout.

| Dataset | Placement | Role | Δ within-2-hop | 95% CI | Δ p90 GD | 95% CI | Verdict |
|---|---|---|---|---|---|---|---|
| `n45_sensors12` | `current_reference` | primary | -0.034 | [-0.066, -0.005] | -1.0 | [-2.000, +0.900] | no meaningful effect |
| `n45_sensors12` | `nearest_competitor` | primary | +0.220 | [+0.166, +0.258] | -8.0 | [-8.000, -5.000] | **meaningful improvement** |
| `n45_sensors12` | `d_optimal` | diagnostic | +0.034 | [+0.019, +0.052] | -1.0 | [-2.000, +1.000] | no meaningful effect |
| `n60_sensors12` | `current_reference` | primary | +0.037 | [-0.010, +0.080] | -7.0 | [-9.000, -4.000] | no meaningful effect |
| `n60_sensors12` | `nearest_competitor` | primary | +0.157 | [+0.115, +0.196] | -7.0 | [-9.000, -4.000] | **meaningful improvement** |
| `n60_sensors12` | `d_optimal` | diagnostic | +0.000 | [+0.000, +0.000] | +0.0 | [+0.000, +0.000] | no meaningful effect |

## 4. Pooled locked-test metrics

### n45_sensors12

| Placement | Solver | Exact top-1 | Within 2 hop | Median GD | p90 GD | Top-5 | Burden | Abstain |
|---|---|---|---|---|---|---|---|---|
| `current_reference` | `nearest_signature` | 0.343 | 0.772 | 1.0 | 5.0 | 0.762 | 4.77 | 0.100 |
| `current_reference` | `nnls_bvls` | 0.205 | 0.659 | 2.0 | 7.0 | 0.291 | 17.91 | 0.100 |
| `d_optimal` | `nearest_signature` | 0.418 | 0.791 | 1.0 | 4.0 | 0.771 | 4.68 | 0.099 |
| `d_optimal` | `nnls_bvls` | 0.253 | 0.610 | 2.0 | 6.0 | 0.292 | 17.69 | 0.099 |
| `greedy_condition` | `nearest_signature` | 0.422 | 0.771 | 1.0 | 5.0 | 0.753 | 4.77 | 0.095 |
| `greedy_condition` | `nnls_bvls` | 0.275 | 0.624 | 2.0 | 6.0 | 0.315 | 17.65 | 0.095 |
| `nearest_competitor` | `nearest_signature` | 0.460 | 0.840 | 1.0 | 3.0 | 0.839 | 3.80 | 0.100 |
| `nearest_competitor` | `nnls_bvls` | 0.174 | 0.473 | 3.0 | 12.0 | 0.257 | 19.63 | 0.100 |

### n60_sensors12

| Placement | Solver | Exact top-1 | Within 2 hop | Median GD | p90 GD | Top-5 | Burden | Abstain |
|---|---|---|---|---|---|---|---|---|
| `current_reference` | `nearest_signature` | 0.222 | 0.676 | 2.0 | 6.0 | 0.666 | 7.94 | 0.159 |
| `current_reference` | `nnls_bvls` | 0.134 | 0.495 | 3.0 | 14.0 | 0.208 | 25.94 | 0.159 |
| `d_optimal` | `nearest_signature` | 0.258 | 0.621 | 2.0 | 7.0 | 0.591 | 9.14 | 0.157 |
| `d_optimal` | `nnls_bvls` | 0.186 | 0.476 | 3.0 | 8.0 | 0.216 | 24.39 | 0.157 |
| `greedy_condition` | `nearest_signature` | 0.258 | 0.621 | 2.0 | 7.0 | 0.591 | 9.14 | 0.157 |
| `greedy_condition` | `nnls_bvls` | 0.186 | 0.476 | 3.0 | 8.0 | 0.216 | 24.39 | 0.157 |
| `nearest_competitor` | `nearest_signature` | 0.278 | 0.655 | 2.0 | 7.0 | 0.609 | 8.32 | 0.136 |
| `nearest_competitor` | `nnls_bvls` | 0.112 | 0.353 | 4.0 | 15.0 | 0.169 | 27.29 | 0.136 |

Abstention is identical across solvers within a placement by construction: it is
decided by the observed residual norm against the detection floor, before any
solver runs. It is reported so that the localisation denominators stay visible.

## 5. Frozen layouts

Built from the design partition only, before the locked test was opened.

### n45_sensors12

| Placement | Role | Sensor nodes |
|---|---|---|
| `current_reference` | primary | `2;4;8;9;19;20;26;28;35;36;37;43` |
| `greedy_condition` | primary | `1;4;7;10;14;20;29;31;32;35;41;44` |
| `nearest_competitor` | primary | `1;3;4;7;16;17;20;23;27;32;41;44` |
| `d_optimal` | diagnostic_only | `1;4;7;10;20;27;29;31;32;35;41;44` |

> `d_optimal` did **not** reproduce the `greedy_condition` layout on this network.
> It remains a labelled diagnostic and is excluded from the main effect regardless.

### n60_sensors12

| Placement | Role | Sensor nodes |
|---|---|---|
| `current_reference` | primary | `1;3;6;11;16;25;26;29;31;45;47;55` |
| `greedy_condition` | primary | `3;4;6;9;26;40;47;49;53;55;58;59` |
| `nearest_competitor` | primary | `1;6;9;18;23;26;29;32;34;40;44;59` |
| `d_optimal` | diagnostic_only | `3;4;6;9;26;40;47;49;53;55;58;59` |

> `d_optimal` selected exactly the `greedy_condition` layout on this network.
> Per the protocol this is reported as a **duplicate layout**, not as independent
> corroborating evidence. Its contrast against the reference is identically zero
> by construction.

## 6. Feasibility, failures, and denominators

Failed states are retained in their denominators and were never replaced by a
fresh draw, as the protocol requires.

| Dataset | Attempted | Usable | Usable locked-test | Floor | Feasible | NNLS→BVLS fallbacks |
|---|---|---|---|---|---|---|
| `n45_sensors12` | 24 | 21 | 10 | 10 | yes | 1,972 |
| `n60_sensors12` | 24 | 22 | 10 | 10 | yes | 4,668 |

### Failed states

| Dataset | State | Partition | Demand period | Reason |
|---|---|---|---|---|
| `n45_sensors12` | `validation_00` | validation | low | RuntimeError: Hydraulic solve did not converge for sensitivity column 42 |
| `n45_sensors12` | `locked_test_09` | locked_test | low | RuntimeError: nominal baseline solve did not converge; cannot build the design sensitivity matrix |
| `n45_sensors12` | `locked_test_10` | locked_test | medium | RuntimeError: nominal baseline solve did not converge; cannot build the design sensitivity matrix |
| `n60_sensors12` | `locked_test_03` | locked_test | low | RuntimeError: Hydraulic solve did not converge for sensitivity column 46 |
| `n60_sensors12` | `locked_test_04` | locked_test | medium | RuntimeError: Hydraulic solve did not converge for sensitivity column 1 |

## 7. Matched versus model-mismatch strata (secondary, descriptive)

Secondary outcomes cannot overturn the frozen primary decision logic. They are
reported because the mismatch balance was disturbed by state failures, in
opposite directions on the two networks.

| Dataset | Placement | Solver | Matched within-2-hop | Mismatch within-2-hop |
|---|---|---|---|---|
| `n45_sensors12` | `current_reference` | `nearest_signature` | 0.800 | 0.730 |
| `n45_sensors12` | `current_reference` | `nnls_bvls` | 0.661 | 0.656 |
| `n45_sensors12` | `d_optimal` | `nearest_signature` | 0.832 | 0.729 |
| `n45_sensors12` | `d_optimal` | `nnls_bvls` | 0.652 | 0.546 |
| `n45_sensors12` | `greedy_condition` | `nearest_signature` | 0.816 | 0.703 |
| `n45_sensors12` | `greedy_condition` | `nnls_bvls` | 0.660 | 0.570 |
| `n45_sensors12` | `nearest_competitor` | `nearest_signature` | 0.877 | 0.784 |
| `n45_sensors12` | `nearest_competitor` | `nnls_bvls` | 0.478 | 0.466 |
| `n60_sensors12` | `current_reference` | `nearest_signature` | 0.787 | 0.603 |
| `n60_sensors12` | `current_reference` | `nnls_bvls` | 0.532 | 0.471 |
| `n60_sensors12` | `d_optimal` | `nearest_signature` | 0.750 | 0.535 |
| `n60_sensors12` | `d_optimal` | `nnls_bvls` | 0.487 | 0.469 |
| `n60_sensors12` | `greedy_condition` | `nearest_signature` | 0.750 | 0.535 |
| `n60_sensors12` | `greedy_condition` | `nnls_bvls` | 0.487 | 0.469 |
| `n60_sensors12` | `nearest_competitor` | `nearest_signature` | 0.811 | 0.551 |
| `n60_sensors12` | `nearest_competitor` | `nnls_bvls` | 0.355 | 0.352 |

## 8. Frozen decision rule as applied

- Primary: `within_2_hop`, 95% CI lower bound >= +0.05.
- Co-primary adverse-tail safeguard: `p90_graph_distance`, 95% CI upper bound <= -0.5 hops.
- `meaningful_improvement` requires both. `trade_off` means the primary cleared but
  the safeguard did not, and the protocol forbids reporting that as a clear
  improvement. `no_meaningful_effect` means the primary did not clear.
- Feasibility floor: 10 usable locked-test states.

Bootstrap construction: whole hydraulic states are drawn with replacement, and every
scenario, noise replicate, placement, and both solvers inside a drawn state come
along intact. Resampling below the state level would break the solver pairing this
study depends on. All estimands are evaluated on the same draw, so the main effect's
interval is coherent with the component contrasts it averages.

## 9. Reproduction

```bash
python scripts/benchmarks/run_solver_placement_pilot.py
python scripts/benchmarks/write_solver_placement_pilot_report.py
```

The runner verifies the protocol checksum before generating any state and exits
without writing anything if it does not match.
