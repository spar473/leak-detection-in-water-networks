# Numerically Verified Topology-Prior Replication Protocol

**Workstream:** Numerically Verified Topology-Prior Replication  
**Protocol ID:** `numerically_verified_topology_prior_replication_v1`  
**Status:** frozen before corrected test evaluation  
**Source workstream:** Topology-Prior Inverse Reconstruction  
**Invalidated implementation/result commit:** `27ce09c028bbace14d2264b4b4467f042617e5ea`  
**Phase 4 frozen parent:** `c9320bd6a15d17dca6d21f505f8db74ae90aa6a6`  
**Output boundary:** `results/workstreams/numerically_verified_topology_prior_replication_v1/`

This is a numerical validation and frozen replication workstream. It is not a
new-method workstream and must not be called Phase 5. No corrected test result
may be read until the solver settings, validity thresholds, practical-
significance thresholds, calibration selection, and their hashes are frozen.

## Research questions

The primary question is what graph-Laplacian regularisation does to
localisation, support recovery, inspection burden, coefficient spreading, and
reconstruction stability when every inverse method satisfies its stated
optimisation problem.

The confirmatory question is whether Graph Positive Ridge produces a
reproducible, predefined, practically meaningful improvement on primary
two-leak outcomes across the retained seed/network structure.

The mechanistic question separates useful topology information from support
spreading, graph/sparsity mismatch, calibration instability, sensitivity-
matrix approximation error, and numerical optimisation behaviour.

## Evidence vocabulary and decision order

- **Confirmed:** directly reproduced or measured.
- **Invalidated:** the existing evidence cannot support the prior claim.
- **Undetermined:** corrected re-estimation is required.
- **Conditionally supported:** supported only under explicit conditions.

The workstream proceeds through three gates. Failure of an earlier gate blocks
later scientific analysis.

1. Gate 1: numerical validity.
2. Gate 2: methodological validity of the frozen replication.
3. Gate 3: scientific and practical support for a graph-prior claim.

## Frozen experimental estimand

The corrected primary replication changes only the bounded inverse solver and
adds diagnostics/retention required to verify it. It preserves:

- the 40 successful Phase 3 sensor configurations from 12 n45-n75 networks;
- seeds `20260721` through `20260725` and all 13 failed Phase 3 networks in the
  generation denominator;
- 520 two-leak calibration rows and 480 untouched two-leak test rows;
- the same all-node and candidate-constrained inverse spaces;
- the same derived one-leak component construction and parent grouping;
- clean and frozen scenario-noisy measurements;
- the Phase 4 lambda and gamma grids;
- calibration/test roles, selection order, tie breaking, metrics, truth,
  matrices, sensor placements, candidates, and noise draws.

No new hydraulic network is generated for the primary replication. The
separate sensitivity-matrix robustness study may generate alternative finite-
difference matrices only after the frozen replication and must write them to a
separate subdirectory.

## Formal optimisation contract

For a matrix with `m` sensor rows and `p` active variables, retain the Phase 4
scaling

```text
s_A = ||A||_F / sqrt(m p)
A_s = A / (sqrt(m) s_A)
y_s = y / (sqrt(m) s_A).
```

The methods are:

```text
NNLS:
  min_{x >= 0} ||A_s x - y_s||_2^2

Positive Ridge:
  min_{x >= 0} ||A_s x - y_s||_2^2 + lambda ||x||_2^2

Graph Positive Ridge:
  min_{x >= 0} ||A_s x - y_s||_2^2
                + lambda ||x||_2^2 + gamma x^T L_s x

Unrestricted Ridge (diagnostic comparator):
  min_x ||A_s x - y_s||_2^2 + lambda ||x||_2^2.
```

NNLS is non-negative unregularised least squares, not a sparse method.
Unrestricted Ridge is never clipped and relabelled Positive Ridge.

`L_s` remains the symmetric positive-semidefinite, spectral-radius-normalised,
unweighted combinatorial Laplacian frozen by the source protocol. The graph
penalty is recomputed as `x.T @ L_s @ x`. If `B.T @ B = L_s`, bounded
regularised methods use

```text
M = [A_s; sqrt(lambda) I; sqrt(gamma) B]
b = [y_s; 0; 0]
min_{x >= 0} ||M x - b||_2^2.
```

Every objective component is recomputed from returned coefficients.

## Solver implementations

The corrected production bounded solver is SciPy's dedicated `nnls`
implementation applied to the augmented system. Settings are:

- float64 inputs and outputs;
- `maxiter = max(10000, 50 * p)`;
- no warm start, retry, parameter-specific threshold, or post-hoc fallback;
- finite, non-negative output required.

The independent reference is `scipy.optimize.lsq_linear` with `method="bvls"`,
`tol=1e-14`, `max_iter=10000`, and bounds `[0, +infinity)`. It is a materially
different bounded-variable active-set implementation. Dedicated NNLS and BVLS
coefficient, prediction, objective, ranking, and support differences are all
retained. Small analytic/enumerated and adversarial cases provide an additional
independent authority where non-uniqueness can make coefficients differ.

Before the final Gate 1 rerun and before any corrected test access, validation
showed that BVLS's absolute-scale termination could stop early when `||b||` was
very small. The reference call therefore divides both `M` and `b` by
`max(||b||_2, tiny)`. This common positive scaling leaves the coefficient
optimum and all objective comparisons unchanged while making the independent
termination check scale stable. No acceptance threshold or production solver
changed.

The first two-leak calibration attempt then exposed a separate scale-sensitive
numerical-rank choice for the unrestricted Ridge comparator at `lambda = 0`.
All bounded solves in that attempt remained valid, and no corrected test file
was read. An initial pre-test amendment used common-scaled
`scipy.linalg.lstsq`, pivoted QR in production and divide-and-conquer SVD as the
reference, with `cond=1e-12`, and added the full retained two-leak unrestricted
calibration grid to Gate 1.

The subsequent derived one-leak calibration showed that `cond=1e-12` was not
sufficient for 43 noisy candidate-space cases. Before any corrected-test
access, a calibration-only sweep across both leak views froze `cond=1e-10` for
both the QR (`lapack_driver="gelsy"`) production solve and SVD
(`lapack_driver="gelsd"`) reference. Both continue to divide `M` and `b` by
`max(||b||_2, tiny)`. Gate 1 now includes all 62,400 retained unrestricted
calibration cases across both views. This amendment changes no objective,
bounded solver, diagnostic threshold, parameter grid, or selection rule.

The invalidated comparator is the frozen Phase 4 TRF call: `lsq_linear`,
`method="trf"`, `lsq_solver="exact"`, `tol=1e-10`, and `max_iter=1000`. It is
retained only to quantify invalidated-versus-corrected changes.

## Numerical diagnostics

For each solve, retain identity, coefficients, objective components, residuals,
gradient, absolute and normalised KKT diagnostics, projected-gradient
diagnostics, backend metadata, runtime, validity state, and failure reason.

Let `r = Mx-b`, `g = 2 M.T r`, `eps` be float64 machine epsilon, and

```text
x_scale = max(||x||_inf, ||b||_2 / max(||M||_2, eps), tiny)
g_scale = max(2 ||M||_2 (||Mx||_2 + ||b||_2), tiny)
tau_x   = sqrt(eps) x_scale.
```

Record:

```text
primal_abs          = max(0, -min(x))
stationarity_abs    = max |g_i|       for x_i > tau_x
dual_abs            = max max(0,-g_i) for x_i <= tau_x
complementarity_abs = max |x_i g_i|
projected_grad_abs  = ||x - Pi_+(x-g)||_inf
```

Normalise the first four by `x_scale`, `g_scale`, `g_scale`, and
`x_scale*g_scale`. The acceptance projected-gradient diagnostic uses a
Lipschitz-scaled step `1 / max(2||M||_2^2, tiny)` and divides the resulting
infinity norm by `x_scale`; the unscaled requested form is retained too.

The data relative residual denominator is

```text
max(||y||_2, 100 eps max(1, ||A||_F ||x||_2)).
```

The augmented relative residual uses the corresponding `M`, `b` expression.
This floor is tied to propagated float64 scale rather than a standalone raw
residual tolerance.

Record both the protocol objective gap

```text
abs(f(x)-f(x_ref)) / max(1, abs(f(x_ref)))
```

and the stronger problem-scaled gap using denominator
`max(||b||_2^2, |f(x)|, |f(x_ref)|, tiny)`.

## Frozen Gate 1 acceptance contract

A production solve passes only when all applicable checks pass:

- coefficients and every required diagnostic are finite;
- `primal_abs / x_scale <= 1e-12`;
- normalised stationarity, active-coordinate dual feasibility,
  complementarity, and Lipschitz projected gradient are each `<= 1e-8`;
- recomputed augmented residual squared and the sum of objective components
  agree within `1e-12` relative to the problem objective scale;
- the protocol objective gap against the independent reference is `<= 1e-10`;
- the reference solution is finite, feasible, reports success, and has each
  normalised KKT diagnostic `<= 1e-6`;
- clean exact-fit NNLS has relative data residual `<= 1e-10` for both stored
  truth and the production solution;
- no backend success flag can override any failed check.

For unrestricted Ridge, non-negativity KKT checks do not apply. Production
normalised stationarity must be `<= 1e-8`, independent-reference normalised
stationarity must be `<= 1e-6`, and the same finite-value, objective-consistency,
protocol objective-gap, and backend-success rules apply.

Coefficient, prediction, ranking, support, and problem-scaled objective gaps
remain mandatory diagnostics. They do not individually reject a valid
non-unique NNLS optimum when objective and KKT gates pass. Any systematic
material disagreement is investigated and reported.

Gate 1 passes only if the full adversarial suite and every retained clean
calibration exact-fit case pass, all bounded regularised validation cases and
all 62,400 retained unrestricted calibration-grid cases across both views pass, and no
scale-dependent false-success behaviour remains unexplained.

## Frozen parameter grids and selection

Lambda and gamma both use:

```text
0, 1e-12, 3.1622776602e-11, 1e-9, 3.1622776602e-8,
1e-6, 3.1622776602e-5, 1e-3, 3.1622776602e-2, 1.
```

Graph Positive Ridge uses the 90 rows with `gamma > 0`. Ridge and Positive
Ridge use all ten lambda rows; NNLS uses zero penalties. Selection remains
independent by dataset, inverse space, measurement mode, method, and leak view:

1. minimise mean Top-1 graph distance;
2. maximise within-two-hop Top-1 success;
3. maximise complete-support Top-5 recovery;
4. minimise original-system residual norm;
5. minimise effective support size;
6. smaller gamma, then smaller lambda.

All calibration candidates and failures are retained. Selection files and
their hashes are frozen before any corresponding corrected test file is read.

## Frozen practical-significance contract

A headline graph-prior benefit requires all of the following on the primary
two-leak view:

- equal-seed mean graph-distance improvement of at least `0.25` hops;
- complete-support Top-5 improvement of at least `0.05` (five percentage
  points);
- mean nodes inspected before finding all leaks must not increase by more than
  `1` node or `5%`, whichever is stricter;
- effective support size and mass outside two hops must each increase by no
  more than `10%` relative to Positive Ridge;
- the predefined oversmoothing-event rate must be at most `5%` and no more
  than five percentage points above Positive Ridge;
- direction must agree in at least four of five seeds, in clean and noisy
  measurements, and across every retained network size with complete support;
- the seed-clustered descriptive 95% interval for the primary distance effect
  must exclude zero in the beneficial direction;
- unrestricted Ridge must not remain materially stronger on the same primary
  outcomes;
- a benefit limited to the derived one-leak view cannot support a headline
  efficacy claim.

An oversmoothing event is frozen as a case where graph distance improves or is
unchanged while exact true-node mass falls, effective support grows by more
than 10%, false-positive mass grows, and complete-support recovery or
inspection burden worsens. A stricter companion event records graph-distance
worsening with the same spread pattern.

## Statistical contract

The seed/network structure is the unit of generalisation. Report every seed,
dataset, size, sensor count, measurement mode, inverse space, and failure.
Primary summaries equal-weight seeds; paired cases remain nested within seed.
Five-thousand deterministic percentile bootstrap resamples move all rows from
a sampled seed together. With five seeds, individual seed estimates are the
primary evidence and intervals are descriptive.

Report wins, ties, losses, means, medians, seed effects, size-stratified
effects, complete-support effects, inspection burden, composition, common
support, and incomplete coverage explicitly. Pooled case rows never masquerade
as independent replications.

## Gate decisions and final language

Gate 2 requires Gate 1 plus complete frozen-input accounting, separated
calibration/test roles, frozen selections, retained coefficients/diagnostics,
complete manifests/hashes, declared deviations, and complete metric/output
contracts.

Gate 3 applies the practical-significance, seed-consistency, comparator,
oversmoothing, absolute-performance, and sensitivity requirements above. The
final report uses exactly one of the five outcome classes specified by the
workstream brief: Numerically Invalid, Methodologically Incomplete, No
Defensible Graph-Prior Benefit, Conditional Graph-Prior Benefit, or Broadly
Supported Graph-Prior Benefit.

## Declared deviations from the invalidated workstream

1. The bounded TRF backend is replaced by dedicated NNLS; this is the sole
   change to the primary inverse estimand.
2. Solver diagnostics, gradients, coefficients, objectives, support/burden
   metrics, manifests, and hashes are added without changing calibration
   selection definitions.
3. The old machine-readable Phase 4 CSV/JSON outputs named in its closeout are
   absent from Git. The invalidated baseline must therefore be reconstructed
   from the frozen inputs and unchanged legacy source into a separately
   labelled diagnostic subpackage.
4. The Phase 4 protocol's recorded Phase 3 manifest hashes do not match the
   committed manifest bytes at its frozen parent. Both expected and actual
   hashes are retained; the current committed inputs are not silently changed.
5. The authoritative replication environment is the maintained CPython 3.12
   external-validation/test lock. Its difference from the historical Phase 3
   Python 3.11 environment is recorded and later checked as an environment
   sensitivity, not hidden.

## Required output groups

The versioned workstream package retains the freeze audit, solver-validity
report, frozen manifest, per-solve diagnostic/coefficient package,
calibration-grid outputs, selection snapshots, corrected test outputs,
seed/size/common-support/pooled summaries, invalidated-versus-corrected audit,
scientific interpretation report, figures, reproduction audit, and a separate
sensitivity-matrix robustness subpackage. No prior evidence package is
overwritten.
