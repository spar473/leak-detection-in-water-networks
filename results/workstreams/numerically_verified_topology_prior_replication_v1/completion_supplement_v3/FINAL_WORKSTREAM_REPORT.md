# Final numerically verified topology-prior workstream report

## 1. Executive Summary

Gate 1 passed all 79,450 validation cases and Gate 2 passed the frozen
methodological contract. Gate 3 failed. The corrected replication therefore
has outcome **No Defensible Graph-Prior Benefit**. The exact required language
is given in section 22.

## 2. Research Questions

The primary question is whether correcting only the inverse solvers changes
the frozen two-leak conclusion. Confirmatory questions concern reproducible,
practically meaningful improvement over matched Positive Ridge and honest
comparison with NNLS and unrestricted Ridge. The mechanistic question is
whether any apparent improvement is genuine localisation or coefficient mass
spreading over graph neighbourhoods.

## 3. Workstream Scope

This is a research workstream, not a new sequential phase and not a new
algorithm. It covers 40 retained sensor configurations, 12 successful
networks, five seeds, candidate and all-node spaces, clean and frozen noisy
measurements, primary two-leak cases, and derived one-leak diagnostics. The 13
upstream failed networks remain accounted for.

## 4. Frozen Protocol

The protocol is `docs/NUMERICALLY_VERIFIED_TOPOLOGY_PRIOR_REPLICATION_PROTOCOL.md`
with executed SHA-256 `7130ade900957bd4aef68eefe6020907c7a33e12d0fe2a93ae2329413e9ee92c`.
The Phase 4 parent is `c9320bd6a15d17dca6d21f505f8db74ae90aa6a6` and the
invalidated implementation is `27ce09c028bbace14d2264b4b4467f042617e5ea`.

## 5. Protocol Deviations

Declared deviations are limited to replacing bounded TRF with dedicated NNLS,
retaining full coefficients/diagnostics, reconstructing absent invalidated
machine outputs separately, recording actual committed Phase 3 hashes beside
legacy expectations, and using the maintained CPython 3.12 validation lock.
Pre-test rank-cutoff amendments are versioned. No test-informed amendment was
made. Post-run typing changes are recorded as runtime-equivalent and did not
rerun outputs.

## 6. Formal Optimisation Problems

NNLS solves `min_{x>=0} ||Ax-y||_2^2`. Positive Ridge adds
`lambda||x||_2^2`. Graph Positive Ridge additionally adds
`gamma x^T L x`. Unrestricted Ridge removes the non-negativity constraint.
All implementations use the common sensitivity scaling and augmented systems
specified in the frozen protocol; NNLS is not described as sparse.

## 7. Solver Validity

Production bounded solves use SciPy NNLS and independent bounded references use
BVLS. Unrestricted production/reference solves use common-scaled pivoted
QR/SVD. Gate 1 passed 79,450/79,450 cases; maximum clean exact-fit residual was
`4.027e-14`, maximum production bounded KKT was `2.696e-16`, and maximum
problem-scaled objective gap was `8.563e-09`.

## 8. Numerical Acceptance Contract

Acceptance combines backend status, finiteness, non-negativity, objective
reconstruction, scale-normalised KKT or stationarity, projected-gradient
diagnostics, independent objective agreement, and exact-fit residual where
applicable. Backend success alone never passes. The frozen normalised KKT limit
is `1e-8`.

## 9. Frozen Replication

The exact retained inputs, networks, roles, seeds, spaces, measurements,
one-/two-leak views, grids, selection rules, and metric definitions were used.
The primary test has 7,680 rows and the derived test has 15,360 rows. No failed
network or unfavourable seed was replaced or removed.

## 10. Calibration and Model Selection

Primary calibration passed 230,880/230,880 solves; derived calibration passed
461,760/461,760. Each view froze 640 selections and its selection hash before
test authorization. Test data were not used for grid, solver, tie-break, or
threshold selection. Parameter surfaces are in
`figures/parameter_selection_surfaces.*`; the selected parameters, boundary
flags, and dataset-level transfer are in
`figures/calibration_test_transfer_complete.*`.

## 11. Experimental Validity

Frozen inputs and role separation are complete, all deviations and failures are
declared, per-case vectors and diagnostics are retained, and 336 reproduction
hash checks pass. Two primary test rows fail the numerical contract and remain
in denominators/exclusions; the test was not rerun.

## 12. Statistical Evidence

Five seeds are independent generalisation clusters. Comparisons are paired
within scenario and seed. Equal-seed effects and deterministic 5,000-replicate
seed-cluster percentile intervals are descriptive because five clusters are
small. Size, dataset, seed, common-support, and pooled summaries are retained;
dependent case rows are not represented as independent replications.

## 13. Primary Two-Leak Results

Protocol distance benefits (Positive Ridge minus Graph Positive Ridge) were
-2.240 hops (all-node clean), -0.428 (all-node noisy), -0.639 (candidate clean),
and +0.203
(candidate noisy). The sole positive mean is below the frozen +0.25-hop
threshold, has only three of five seeds positive, and its descriptive interval
includes zero. Candidate noisy Top-5 improves by 0.072, but the joint distance,
seed, clean/noisy, burden, and spreading contract fails.

## 14. Derived One-Leak Results

The one-leak view is derived from two-leak cases and remains secondary. Some
noisy Top-5 effects are positive, but distance improvements are small or
inconsistent and inspection burden often rises. These diagnostics cannot
support a headline claim.

## 15. Support Spreading and Oversmoothing

The strict oversmoothing event occurred 14/
1919 primary matched pairs, while companion
spread-and-worsening cases were more frequent. Clean graph regularisation often
increased effective support while worsening distance. Neighbourhood diffusion
is not treated as exact leak identification. See
`figures/support_spreading_oversmoothing_complete.*` and
`figures/representative_topology_overlay.*`.

## 16. Invalidated-Versus-Corrected Comparison

The invalidated replay had 15,081
numerically invalid solves despite backend success. It produced
19,248 material coefficient changes,
13,312 Top-1 changes, and
736 selection changes relative to the
corrected workstream. Invalidated outputs remain diagnostic artefacts only.

## 17. Sensitivity-Matrix Robustness

The separate study retained 45 alternative
matrices across five finite-difference steps and three demand multipliers. It
records 4 failed generations,
median local-linearity mismatch
2.51%, and
maximum mismatch 29.93%.
Effects vary by step, size, and operating condition but do not reverse the
negative primary decision.

## 18. Result Interpretation

The correction invalidates the earlier bounded-solver evidence but does not
establish graph-prior efficacy. A few isolated secondary gains coexist with
distance losses, burden increases, seed inconsistency, test numerical failures,
and sensitivity-dependent directions. This is evidence against the defined
claim, not evidence that every possible topology prior must fail.

## 19. Claim Classification

The Phase 4 numerical invalidation and Gate 1 correction are fully supported
within the tested synthetic scope. A broad or conditional efficacy benefit is
unsupported. The noisy candidate Top-5 effect is preliminary. Field transfer,
Jacobian convergence, and operational benefit are unsupported. Each claim's
evidence, validity, scope, limitation, and minimal improvement appear in
`../reports/CLAIM_CLASSIFICATIONS.csv`.

## 20. Limitations

| Issue | Why it matters | Severity | Affected conclusions | Minimal improvement required |
|---|---|---|---|---|
| Five synthetic seeds | Limits generalisation | high | consistency | more independent network families |
| Two test KKT failures | Breaks full test validity | high | baseline comparison | every held-out row passes |
| Derived one-leak view | Not an independent test | moderate | single leaks | independent one-leak data |
| No field leaks | Limits operational transfer | high | deployment | blinded field-like evidence |
| Jacobian non-convergence | Matrix choice changes effects | high | robustness | converged independent Jacobians |
| n100/n150 failures | Removes large sizes | moderate | scaling | unbiased successful large networks |

## 21. Decision Gates

Gate 1: **PASS** (79,450/79,450). Gate 2: **PASS** (complete frozen
methodological record). Gate 3: **FAIL** because complete test numerical
validity, practical distance magnitude, four-of-five-seed consistency,
clean/noisy joint benefit, operational burden, and sensitivity robustness are
not jointly satisfied.

## 22. Final Workstream Decision

**No Defensible Graph-Prior Benefit.**

> The corrected frozen replication did not establish a reproducible and practically meaningful benefit from graph-Laplacian regularisation under the tested assumptions.

## 23. Recommended Subsequent Research Direction

Open a distinct future workstream only after this record is frozen. Priorities
are: validate a solver contract that passes every held-out scale without
test-informed changes; establish finite-difference convergence across operating
conditions; expand independent network families and successful large-network
coverage; and use independently generated single-leak and blinded field-like
data. Do not reinterpret this negative result as method development evidence.

## 24. Reproduction Instructions

Use the locked CPython 3.12 environment documented in `environment.json` and
`docs/REPRODUCTION.md`. Verify Gate 1, then prepare/calibrate/freeze selections,
authorize test access, run each frozen test once, analyse, and build reports.
The command sequence and the expected non-zero primary-test exit caused by the
two retained invalid solves are documented there. Verify with `pytest`, the
workstream Ruff/Pyright commands, the reproduction audit, and Git LFS fsck.

## 25. Artifact Manifest

`FINAL_REPLICATION_MANIFEST.json` is the frozen top-level manifest;
`RESULT_INDEX.json` is the authoritative result index;
`completion_supplement_v3/SUPPLEMENT_MANIFEST.json` hashes this report, the
completion audit, and all required main and supplementary figures. Historical
and superseded
attempts remain versioned and clearly labelled. External publication of the
feature branch remains pending explicit user authorization and does not alter
the scientific decision.
