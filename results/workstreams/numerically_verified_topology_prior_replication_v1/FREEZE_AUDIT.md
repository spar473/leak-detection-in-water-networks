# Repository and Protocol Freeze Audit

**Workstream:** Numerically Verified Topology-Prior Replication  
**Status:** frozen before solver implementation changes and corrected test access  
**Current feature branch at audit start:** `kevin-test`

## Source revisions

- `c9320bd6a15d17dca6d21f505f8db74ae90aa6a6` is the Phase 4 protocol's
  frozen Phase 3 parent and the commit containing the retained Phase 3 inputs.
- `27ce09c028bbace14d2264b4b4467f042617e5ea` introduced the Phase 4 protocol,
  bounded solver implementation, runner, synthesis, tests, closeout, readouts,
  and tracked figures. It is the exact source revision associated with the
  stored topology-prior claim.
- `fa90f9267c59e2102f3f0011ab5e27d6f82afd5a` was the checked-out source at
  audit start. The Phase 4 implementation files are unchanged from `27ce09c`;
  only shared test-path boilerplate was later consolidated.

## Confirmed frozen boundary

The committed inputs contain 40 successful sensor configurations from 12
networks, five seeds, n45/n60/n75 successful families, 520 calibration and 480
test two-leak scenarios, all-node and candidate-constrained spaces, clean and
scenario-noisy measurements, and the documented ten-value lambda/gamma grid.
The derived one-leak view is constructed from each two-leak component while
retaining the parent noise vector and group.

Every file under the Phase 3 source package, every tracked invalidated Phase 4
artifact, and the relevant protocol/source/schema files is hashed by
`freeze_input_manifest.csv`. The environment, branch, commits, package
versions, expected legacy hashes, and actual byte hashes are recorded in
`freeze_audit.json` and `environment.json`.

## Discrepancy table

| Documented requirement | Implemented/stored behaviour | Scientific consequence | Replication treatment |
| --- | --- | --- | --- |
| Solver success requires the stated optimum | The TRF result passed when `success`, finiteness, and a loose coefficient lower bound passed | False-success solutions entered calibration and test comparisons | Replace only the bounded backend; enforce recomputed objectives, scale-aware KKT/projected-gradient diagnostics, exact-fit checks, and an independent reference |
| Clean exact-fit NNLS should interpolate feasible `y=A x` | In 1,040 retained clean calibration solves, all production calls reported success; 1,039 had relative residual above `1e-3`, 892 exceeded `1e-1`, and the maximum was `7309.30` | NNLS, Positive Ridge, and Graph Positive Ridge evidence is invalidated; benefit and no-benefit claims are undetermined | Gate 1 blocks all corrected performance analysis until exhaustive validation passes |
| Independent solver agreement | No independent solver or objective gap was retained | Backend status could not establish correctness | Dedicated NNLS production, BVLS reference, analytic/adversarial authorities, objective/prediction/ranking/support comparisons |
| Per-solve coefficients and diagnostics retained | Phase 4 retained aggregate calibration rows and metric-only test rows; coefficients were temporary | Optimisation, support geometry, and rankings cannot be audited from stored tables | Retain coefficients and full diagnostics for every calibration and test solve |
| Permanent output inventory includes CSV/JSON tables and reproduction audit | Git contains Phase 4 Markdown/PDF artifacts but none of the named machine-readable CSV/JSON outputs | The claimed reproduction and invalidated-versus-corrected comparison cannot be independently checked from the repository | Reconstruct the unchanged invalidated backend as a labelled diagnostic package; never treat agreement as correctness |
| Protocol hashes identify the Phase 3 manifests | Protocol/figure manifest record dataset hash `7cc0...` and scenario hash `81db...`; committed bytes at the frozen parent hash to dataset `033316...` and scenario `c63749...` | Byte-level provenance is internally inconsistent even though Git blobs did not later change | Preserve both expected and actual hashes and use current frozen-parent bytes without silent repair |
| Candidate terminology is explicit | Phase 4 optimisation restricts variables to candidate columns and uses a Laplacian principal submatrix | It is a candidate-constrained inversion, not candidate-filtered ranking | Use the accurate term throughout corrected outputs |
| Primary evidence is two-leak; one-leak is derived | Implementation follows this contract | One-leak improvements cannot establish the headline two-leak claim | Keep distinct tables, figures, decisions, and claim classifications |
| Calibration/test separation | Stage-specific selections and hash snapshots were implemented | Methodological separation is recoverable | Rebuild selections from corrected calibration, freeze/hash them, and only then permit corrected test reads |
| Same historical environment | Historical Phase 3 declares Python 3.11.5/NumPy 2.4.6/SciPy 1.17.1; maintained environment is CPython 3.12 with the external-validation lock | Solver behaviour may be environment sensitive | Declare the maintained lock authoritative and report a separate environment-sensitivity check |

## Numerical invalidation evidence

The read-only pre-edit audit used only clean calibration rows. Stored truth
relative residuals were at most `2.55e-13`. The dedicated independent NNLS
residual was at most `4.04e-14`. The Phase 4 TRF production median relative
residual was `0.485`, its 95th percentile was `93.14`, and its maximum was
`7309.30`, despite `success=True` in all 1,040 cases.

This confirms that the old Graph Positive Ridge conclusion is **Invalidated**,
not contradicted. Whether topology helps is **Undetermined** until the corrected
frozen replication passes Gates 1 and 2.

## Frozen treatment

No network, sensitivity matrix, scenario row, role, seed, candidate space,
all-node space, leak view, measurement mode, grid, or selection ordering is
changed in the primary replication. Unavoidable deviations are recorded in the
new protocol before corrected test evaluation. Historical files remain
unchanged and all new artifacts stay within the versioned workstream boundary.
