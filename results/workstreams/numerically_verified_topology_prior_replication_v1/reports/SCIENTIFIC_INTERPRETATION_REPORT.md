# Scientific interpretation report

## 1. Executive summary

The corrected frozen replication does **not** establish a defensible and
practically meaningful graph-Laplacian-prior benefit. Gate 1 passed on all
79,450 predeclared validation cases, and Gate 2 passes because
the calibration/test boundary and complete evidence contract were preserved.
Gate 3 fails: two primary baseline test solves fail the frozen numerical
contract, the matched-baseline distance threshold is not met across clean and
noisy conditions, seed/space consistency fails, and the separate sensitivity
study shows composition-dependent reversals.

**Outcome: No Defensible Graph-Prior Benefit.**

## 2. Background

Phase 4 used a bounded TRF solver that could report success while returning
materially inaccurate non-negative solutions. This research workstream audits
that failure and asks what changes when only the bounded inverse solver is
corrected. It is not a new method and is not Phase 5.

## 3. Frozen inputs and provenance

The Phase 4 parent is `c9320bd6a15d17dca6d21f505f8db74ae90aa6a6`; the
invalidated implementation commit is
`27ce09c028bbace14d2264b4b4467f042617e5ea`. Forty successful sensor
configurations from 12 networks and 13 failed Phase 3 networks remain in the
accounting. The committed Phase 3 manifest bytes and the legacy expected hashes
are both retained.

## 4. Formal objectives and solver contract

NNLS, Positive Ridge, Graph Positive Ridge, and unrestricted Ridge use the
equations and common sensitivity scaling frozen in the protocol. Production
bounded solves use dedicated NNLS; independent bounded references use
common-scaled BVLS. Unrestricted production/reference solves use common-scaled
pivoted QR/SVD with the pre-test `cond=1e-10` rank cutoff.

## 5. Gate 1 numerical validity

Gate 1 passed 79,450/79,450 cases. The
maximum bounded production KKT diagnostic was
`2.696e-16`; maximum unrestricted production
and reference stationarity were `3.913e-09`
and `1.523e-09`; maximum clean
exact-fit residual was `4.027e-14`.

## 6. Calibration and test separation

Both views froze 640 selections before test access. Calibration validity was
230,880/230,880 for the primary view and 461,760/461,760 for the derived view.
Selection hashes were verified at test authorization. No test-informed solver,
grid, tie-break, threshold, or practical-significance change occurred.

## 7. Corrected-test numerical outcome

The primary test completed 7,680 solves: 7,678 passed and two failed. Both
failures are the same noisy n45/s15 all-node scenario under NNLS and
zero-penalty Positive Ridge, with normalised KKT stationarity `1.94e-07`
against the frozen `1e-08` limit. They remain in denominators and exclude one
matched pair where relevant. The derived test passed all 15,360 solves. The
test was not rerun or used to tune the solver.

## 8. Statistical structure

Five seeds are the independent generalisation clusters. Individual seed
effects are primary; case rows remain paired within seed. Reported intervals
are 5,000-replicate deterministic seed-cluster percentile bootstraps and are
descriptive with only five clusters. Common-support summaries use n60 with 8,
12, and 16 sensors, the configurations present in all five seeds.

## 9. Primary two-leak results

Effects below are Graph Positive Ridge minus matched Positive Ridge, oriented
so positive is better.

| Space | Measurement | Metric | Equal-seed effect | Descriptive 95% interval | Positive seeds | Valid/attempted |
|---|---|---|---:|---:|---:|---:|
| all_node | clean | matched distance (hops) | -2.240 | [-2.842, -1.788] | 0/5 | 480/480 |
| all_node | clean | complete-support Top-5 | -0.081 | [-0.170, -0.021] | 0/5 | 480/480 |
| all_node | clean | inspection burden | 9.383 | [5.305, 13.460] | 5/5 | 480/480 |
| all_node | scenario_noisy | matched distance (hops) | -0.428 | [-0.671, -0.183] | 0/5 | 479/480 |
| all_node | scenario_noisy | complete-support Top-5 | 0.040 | [-0.016, 0.119] | 3/5 | 479/480 |
| all_node | scenario_noisy | inspection burden | 5.131 | [2.621, 7.695] | 5/5 | 479/480 |
| candidate | clean | matched distance (hops) | -0.639 | [-0.960, -0.306] | 1/5 | 480/480 |
| candidate | clean | complete-support Top-5 | -0.022 | [-0.068, 0.024] | 2/5 | 480/480 |
| candidate | clean | inspection burden | -0.104 | [-1.131, 0.924] | 2/5 | 480/480 |
| candidate | scenario_noisy | matched distance (hops) | 0.203 | [-0.026, 0.431] | 3/5 | 480/480 |
| candidate | scenario_noisy | complete-support Top-5 | 0.072 | [0.027, 0.127] | 4/5 | 480/480 |
| candidate | scenario_noisy | inspection burden | 1.100 | [0.223, 1.898] | 4/5 | 480/480 |

The only primary condition with a positive mean matched-distance effect is
noisy candidate-constrained inversion (`+0.203` hops), below the frozen `0.25`
threshold, with only three of five seeds positive and a descriptive interval
including zero. Clean effects are negative in both spaces. The +7.24 percentage
point noisy candidate Top-5 effect meets its isolated magnitude threshold, but
does not satisfy the joint distance, seed, clean/noisy, and burden/spread
contract.

## 10. Absolute performance and comparators

Absolute NNLS, Positive Ridge, unrestricted Ridge, and Graph Positive Ridge
metrics are retained in `pooled_method_summary.csv`. Graph regularisation is
reported against all three comparators. It cannot be declared beneficial from
one matched-baseline metric while the joint operational and numerical contract
fails.

## 11. Network-size, common-support, and composition checks

Size-, dataset-, seed-, and common-support effect tables are retained. The
benefit is not consistent across every size, clean/noisy measurement, space,
or four of five seeds. Incomplete n45/n75 seed coverage is not treated as a
balanced sample.

## 12. Calibration-to-test transfer

Dataset-level calibration and test effects, selected parameters, and boundary
selections are retained in `calibration_test_transfer.csv` and
`selection_distribution.csv`. Several calibration effects do not transfer in
direction or magnitude; no post-test reselection occurred.

## 13. Derived one-leak results

| Space | Measurement | Metric | Equal-seed effect | Descriptive 95% interval | Positive seeds | Valid/attempted |
|---|---|---|---:|---:|---:|---:|
| all_node | clean | matched distance (hops) | -0.639 | [-0.822, -0.466] | 0/5 | 960/960 |
| all_node | clean | complete-support Top-5 | 0.118 | [0.043, 0.164] | 4/5 | 960/960 |
| all_node | clean | inspection burden | 7.432 | [5.249, 9.614] | 5/5 | 960/960 |
| all_node | scenario_noisy | matched distance (hops) | 0.059 | [-0.041, 0.182] | 2/5 | 960/960 |
| all_node | scenario_noisy | complete-support Top-5 | 0.204 | [0.127, 0.294] | 5/5 | 960/960 |
| all_node | scenario_noisy | inspection burden | 4.914 | [1.905, 7.218] | 4/5 | 960/960 |
| candidate | clean | matched distance (hops) | -0.290 | [-0.392, -0.199] | 0/5 | 960/960 |
| candidate | clean | complete-support Top-5 | -0.007 | [-0.032, 0.011] | 3/5 | 960/960 |
| candidate | clean | inspection burden | -0.017 | [-0.302, 0.225] | 3/5 | 960/960 |
| candidate | scenario_noisy | matched distance (hops) | 0.060 | [-0.003, 0.125] | 3/5 | 960/960 |
| candidate | scenario_noisy | complete-support Top-5 | 0.049 | [0.028, 0.069] | 5/5 | 960/960 |
| candidate | scenario_noisy | inspection burden | 1.800 | [1.034, 2.791] | 5/5 | 960/960 |

These results are derived from two-leak cases and are secondary. They cannot
support a headline benefit regardless of their direction.

## 14. Support spreading and oversmoothing

The frozen oversmoothing event occurred 14/1919
primary matched pairs (0.73%), below the isolated 5%
rate limit. However, 292 companion cases combined graph-distance
worsening with the same spread pattern. Clean Graph Positive Ridge generally
increased effective support while worsening matched distance relative to
Positive Ridge. Neighbourhood diffusion is not interpreted as exact leak
identification.

## 15. Invalidated-versus-corrected consequences

The replay found 15,081 invalid
legacy solves despite 23,040 backend-success
flags. 19,248 coefficient vectors and
13,312 Top-1 rankings materially changed;
736 selections changed. Old outputs
remain invalidated diagnostic artefacts.

## 16. Separate sensitivity-matrix robustness

The separate study generated 45 alternative
matrices. It retained 4 hydraulic
failures, a median local-linearity mismatch of
2.51%, and a maximum of
29.93%. Alternative
matrix results vary with step, size, and operating demand and do not reverse the
negative primary decision.

## 17. Decision Gate 2

**PASS.** Gate 1 passed; inputs, deviations, coefficients, diagnostics,
calibration failures, selections, manifests, hashes, metrics, and corrected
test outputs are retained; selection preceded test; no test-informed retuning
occurred. The two test failures are disclosed evidence, not concealed or
silently repaired.

## 18. Decision Gate 3

**FAIL.** The solver-validity requirement is incomplete on two primary test
rows; the +0.25-hop matched-baseline threshold is not met across clean and
noisy conditions; direction is not consistent in four of five seeds and across
spaces/sizes; and sensitivity-matrix choices materially change effects.

## 19. Claim classification

- The Phase 4 bounded-solver conclusions are invalidated: **Fully Supported**.
- Dedicated NNLS fixes the original clean exact-fit failure in Gate 1:
  **Fully Supported**, limited by two frozen test KKT failures.
- A broad or conditional graph-prior efficacy benefit: **Unsupported**.
- The noisy candidate Top-5 improvement: **Preliminary**, because the joint
  contract and distance criterion fail.
- Sensitivity-matrix convergence or field transfer: **Unsupported**.

## 20. Limitations

Only five seeds and 12 successful synthetic networks are available; n100/n150
networks failed upstream; the one-leak view is derived; hydraulic physics are
simplified; no field leaks validate the inverse; two primary baseline test
solves are numerically unacceptable; and finite-difference matrices are not
uniformly converged across operating conditions.

## 21. Final decision

> The corrected frozen replication did not establish a reproducible and
> practically meaningful benefit from graph-Laplacian regularisation under the
> tested assumptions.

This outcome does not show that topology priors can never help. It shows that
the tested implementation, data design, and frozen thresholds do not support
that claim.

## 22. Evidence boundary

Confirmed findings, invalidated claims, and unresolved questions are separated
in `CLAIM_CLASSIFICATIONS.csv`. No operational, field, or broad
cross-network-family claim is made.
