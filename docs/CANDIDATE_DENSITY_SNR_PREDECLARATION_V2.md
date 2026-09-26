# SNR detectability characterisation — draft pre-declaration

- **Status:** revised version approved by Kevin on2026-09-26. Send this
  working-tree file's SHA-256, then run G-head, pilot and full grid if the gates
  pass, without another approval stop. A commit is not required. The previous
  draft remains byte-preserved; future amendments require a new hashed version.
- **Base:** `4d77c84b10f6a401baa38acd08235a4df3d80e55`, branch
  `s2-research-final`; system Python 3.12.10, NumPy 2.5.1, SciPy 1.18.1.
- **Authority:** Kevin's superseding Stage 0 approval, and the candidate-density
  and follow-up protocols with their approved addenda. Existing packages stay
  read-only. Execution order is G-head, then pilot, then full grid; every gate must pass.
- **Evidence role:** prospective descriptive characterisation. No hypothesis
  thresholds, new confirmatory claims, or significance tests.

## 1. Question and prior information

How do localisation and shortlist accuracy at P=178 vary with sensor SNR,
and do different leak magnitudes produce a common accuracy–SNR relationship?
The existing primary/follow-up results, the GF1 anchors, and the 2026-09-26
stored-score wrap-up have already been inspected. The original nine sites are
selected research truths, including two sensor sites; they are not a random
sample of network leaks. Three selected demand states limit transfer claims.

## 2. Fixed grid and units

| Item | Design |
| --- | --- |
| Truth / inversion | Parent / `exact_reduced` |
| Candidates | unchanged canonical 178-candidate pool |
| Truth sites | original nine in `CONFIG.candidate_ids` order |
| Demand states | 195, 34, 114 |
| Sensors | unchanged 12 in canonical order |
| Magnitude, percent of Parent consumer demand | 0.1, 0.2, 0.5, 1, 2, 5, 10, 20% |
| Fractions used in code | 0.001, 0.002, 0.005, 0.01, 0.02, 0.05, 0.10, 0.20 |
| Sensor noise sigma, mm | 0, 0.01, 0.02, 0.05, 0.1, 0.2, 0.5, 1.0 |
| Repeats | one noiseless (replicate -1); three positive-noise (0, 1, 2) |
| Estimators | `linear_nearest_signature`, `nonlinear_one_sparse` |

The leak is an additional withdrawal `q = fraction * Parent consumer_total`
in m³/s. Convert sigma from mm to m before adding noise to sensor heads.
Truth is generated on Parent, including new forward solves for magnitudes
without retained Parent truth. Retained linear sensitivities are reused;
nonlinear fitting uses the existing candidate/magnitude search and independent
winner re-solve. No fit, bound, tie tolerance, or gate is relaxed in this draft.

There are 8 * 9 * 3 * (1 + 7 * 3) = **4,752 trials per estimator**, 9,504
paired-estimator result rows, and 1,691,712 full candidate records. There are
216 unique noiseless truth signatures; repeats/sigma levels share each signature.
Trial IDs encode fraction to at least four decimal places, since the existing
two-decimal case ID would collide for 0.1/0.2/0.5% leaks. Retained source case IDs
and new unique grid IDs are separate fields.

## 3. Common random numbers and tie keys

Source bank:
`data/network_design/titahi_bay_gloaming_hill/localisation_validation/noise_realizations.npy`.
It retains 0.1 mm independent normal sensor draws; the upstream bank seed is
20260814, with per-state seed construction retained in its source metadata.
Use the first three repeat rows. Do not regenerate the bank or use the old
sigma-specific `extra_noise_vector` generator.

For each state, truth slot, magnitude and repeat, choose one bank row and use
`noise_m = float64(bank_row) * (sigma_mm / 0.1)` at every positive sigma. This
scales the same retained standard-normal draw and preserves sigma0.1 bitwise
after float64 conversion. For 5/10/20%, source scenario is `site_slot*3 + 0/1/2`,
respectively. For all five smaller magnitudes, use `site_slot*3 + 0`, the retained
5% scenario. Correlation across magnitudes is intentional and recorded.
Noiseless observations use an explicit zero vector.

Record bank file hash, state position, source scenario, repeat, scaled vector
hash and canonical sensor order. Asserted noise pairing remains the inherited
checksum/reuse contract; no newly generated bank is substituted.

At retained anchor cells, use retained tie keys/seeds without alteration.
For new magnitudes, generate stable keys from the unique grid case ID, sigma,
repeat and estimator with the repository's deterministic `stable_rng` mechanism
and the existing estimator tie seeds; record the resulting keys. Positive
sigma levels share noise draws but need not share tie keys. Linear ranking keeps
the existing score tolerance and seeded priority; nonlinear ranking keeps
minimum-anchored relative-residual blocks at 1e-9 and the recorded winning-block
draw. Raw ranks and interval ends are both retained.

## 4. Anchor reuse and provenance

Authoritative anchors are
`results/candidate_density/candidate_density_followup_20260923/02_gf1_anchor/`:
sigma0 at 5/10/20%, and sigma0.1 mm repeat0 at those magnitudes. That is
162 trials per estimator, **324 reused rows / 57,672 candidate records**.
Reuse the complete original records with source hashes, Parent truth role,
noise/tie keys and original diagnostics; do not repeat locked inference.
Remaining work is **4,590 new trials per estimator**, 9,180 rows, and
1,634,040 new candidate records.

Primary-package `exact_reduced`-truth repeats are comparison evidence only.
They are never pooled into Parent-truth grid cells, SNR bins or density curves.
G-anchor references the GF1 records, including their retained original failed
verdict and approved Addendum 02 replacement; neither is rewritten.

## 5. Gates and stopping

All gates are evaluated and saved before an execution advances to the next
stage. Failed verdicts remain in a uniquely named result package. No assertion,
tolerance or acceptance rule is amended without Kevin's approval.

### G-anchor — inherited anchor rule

Reuse GF1 for the cells it covers. Compare current input hashes, clean/noisy
observation hashes, candidate identity/order, point predictions and tie metadata
with those records. For cross-source comparisons, untied predictions agree;
linear rank uses its existing rule; nonlinear truth rank is compared by its
Addendum 02 tie-block interval, not float order within a block. The primary
blindspot noiseless A4 tables provide a comparison-only aggregate cross-check
at 5/10/20%. They do not supply Parent rows to the curve.

### G-winner — inherited independent hydraulic verification

Use the density study's independent winner re-solve and relative continuity
criterion (`RELATIVE_CONTINUITY_TOLERANCE = 1e-9`). Keep original fit statuses,
absolute/relative residual diagnostics, optimiser status, iterations/evaluations,
fallback usage and verification result. Unacceptable candidate fits remain in
the full records. Failed or unacceptable selected fits score zero in every
accuracy denominator. The run stops at a failed winner gate and reports it;
failure records are not dropped. Do not substitute the solver's raw success
flag for the existing numerical verification.

### G-head - approved sensor-signal convergence contract

Run this gate **before the pilot**, at the smallest magnitude: 0.1% of Parent
consumer demand, for every original truth site crossed with states195/34/114.
For each of the27 truth/state cases, compute the noiseless12-sensor signal
`delta_h_s = leak_heads_s - baseline_heads_s` twice on Parent: at the production
solver tolerances and at tolerances tightened by at least1000. Repeat the same
comparison on the exact_reduced forward solve at the true candidate node,
using the same physical leak magnitude. This gives54 arm/case comparisons.

Production is the existing operational profile: tolerance1e-6 and relative
root_tolerance1e-12. The fixed tight profile divides **both** by1000:
tolerance1e-9, root_tolerance1e-15. Baseline and leak solves both use their
respective profile; isolated solver instances prevent cross-profile mutation.
The existing noiseless verification profile remains used for grid inference.

For each arm and case, pass exactly when

`max_s(abs(delta_h_s_production - delta_h_s_tight)) <= 0.01 * min_s(abs(delta_h_s_tight))`.

The maximum and minimum run across all12 sensors, in metres. Include zeros;
do not floor the minimum or substitute a norm. Record both signal vectors,
per-sensor differences, maximum difference, minimum tight signal, right-hand
side, ratio, solver tolerances, raw backend statuses/residuals and verdict.
Existing forward-solve finite/residual checks remain in force; raw MINPACK
success flags are recorded rather than substituted for those checks.

This smallest-magnitude check covers the larger magnitudes under Kevin's
approved worst-case contract. No additional head-precision certificate or
per-candidate all-magnitude gate is introduced. On **any** failure, save the
failed comparison/verdict and stop before pilot or full-grid inference. Do not
adapt tolerances, waive a zero signal or amend the criterion. Larger-magnitude
coverage is the approved design assumption, not an independently tested result.

### G-accounting — inherited completeness rule

Every declared grid key appears exactly once per estimator, with either a
reused record or a new attempt and its status. Candidate records cover all 178
nodes even when a candidate fails. Every attempted trial stays in denominators;
report counts of failed solves, unacceptable fits and rejected winners by cell.
Uncompleted cells after a stop are labelled unrun, never scored as observations.

## 6. Pilot, execution order and planning cost

After G-head passes all54 comparisons, use the following fixed pilot:
truths PN0048, PN0061, PN0609; all three states; magnitudes 0.1% and 20%;
sigma0, sigma0.1 and sigma1.0 mm, repeat0 at positive sigma. This is
54 paired trials (108 rows). Eighteen paired trials are GF1 anchors, leaving
36 paired trials new. PN0048 supplies a strong sensor-site contrast; PN0061
has retained collapsed-fit ties; PN0609 supplies a linearisation-sensitive case.
These choices use previously observed characteristics and are disclosed.

Run pilot jobs with six workers and one BLAS thread per worker. Before full
execution, report nonlinear wall time, evaluation/fallback distributions,
hydraulic residuals, G-head convergence comparisons, minimum-signal ratios,
failure counts and every gate verdict. Full execution is authorised only by
this approved version and passing G-head and the pilot gates; no new numerical wall-time
acceptance threshold is introduced. Retain passing pilot fits as the full-grid
prefix rather than refitting them. Use at most 22 workers for the remaining grid,
one BLAS thread each; record concurrent workloads and actual worker count.

Planning reference:
`results/candidate_density/candidate_density_followup_20260923/03_inference/manifest.json`
records 26,226.932 s (7.285 h), 22 workers, for 1,944 paired trials. At that
throughput, the elapsed wall contribution is 13.491 s per paired trial, or
6.746 s per estimator row **if equally allocated**. This allocation is not a
measured estimator latency. Retained worker records average about 0.00117 s for
linear and 287.5 s for nonlinear; nonlinear work dominates.

| Work | Planning estimate at comparable load |
| --- | --- |
| Gross 4,752 paired-trial grid | 17.81 h at historical 22-worker throughput |
| Incremental 4,590 paired trials after GF1 reuse | 17.20 h |
| Pilot, 36 new paired trials at six workers | approximately 0.5 h; reserve 0.5–1 h |
| G-head preflight (54 comparisons) | forward-check overhead; record separately, not citable |

The pilot is part of the incremental grid, not an additional grid. Smaller
magnitudes may change nonlinear cost substantially.
Update the projection from pilot diagnostics before advancing. These numbers
are scheduling estimates and must not be cited as research runtime results.

## 7. Stored outputs and uncertainty

Create a new named `results/candidate_density/snr_detectability_<execution-date>/` package; never
write inside existing packages. A manifest pins this approved draft's SHA-256,
base commit, dirty tree, Python/NumPy/SciPy versions, solver configuration,
candidate/sensor ordering, all input hashes, RNG keys and workload isolation.
Store one short README, the grid/pilot plan, gate verdicts, truth signatures,
noise identities/vectors, per-trial result rows and full 178-candidate records.
Candidate rows include score/objective/relative residual, fitted magnitude,
raw rank, tie-block ID/start/end, fit status and solver/verification diagnostics.

Per-trial SNR is
`norm(noiseless_Parent_delta_h_s_m, 2) / (sigma_m * sqrt(12))`.
Noiseless results are separate tables/panels, with SNR recorded as infinity;
they are excluded from finite-SNR axes and bins.

All five accuracy metrics are top-1, top-3, top-5, top-10 and within500 m on
the Parent shortest pipe-path graph. Top-1 is the actual seeded point winner;
top-k uses retained rank with both truth-block endpoints. Distances are actual
winner errors; failed winners remain beyond finite distance thresholds.
Localisation ECDF and fitted magnitude error are secondary outputs.

Use the density hierarchical bootstrap: 2,000 resamples, seed20260802,
state -> case -> (sigma, repeat), 95% percentile CIs. Case includes the unique
magnitude. Resample shared trial groups jointly across estimator comparisons
and density curves. Reused GF1 cells participate once with their proper keys.
With only three state clusters, CIs do not establish transfer to new states.

Store raw per-trial random177 analytic values for every P=1..178, metric,
estimator and (magnitude, sigma) cell, with both tie endpoints, plus averaged
curves/CIs. Additional pool types remain separate if derived. A1a endpoint
checks and inherited A1b comparisons, where applicable, use their already
approved rules. Retained chain p5–p95 bars remain chain percentiles, not CIs.

## 8. Fixed analysis and figures

Finite-SNR bin edges are
`[0, .01, .02, .05, .1, .2, .5, 1, 2, 5, 10, 20, 50, 100, 200, 500, 1000, inf]`.
Intervals are left-closed/right-open, except the final interval. Plot each
nonempty bin at its geometric mean finite SNR and retain bin count, participating
sites/states/magnitudes and failure count. Empty bins are missing, not zero.
Noiseless data are not mixed into the last finite bin. Report pooled results
and per-magnitude results; do not hide sparse support behind a smooth fit.

- F-snr: one panel per estimator, lines for all five metrics, CIs and tie bands.
- SNR-collapse: one panel per estimator and metric, accuracy against the same
  SNR bins, magnitude distinguished by colour and marker; explicit cell counts.
- Accuracy against sigma: per magnitude, all five metrics and both estimators.
- F-dens-snr: top-1 only, one panel per estimator and magnitude, random177
  density curves by sigma, with P9/P178 marked on their own curves. Sigma0 is
  a separate labelled noiseless reference.
- Secondary localisation ECDF and magnitude-error tables.

Report the first supported SNR bin whose point top-1 exceeds 0.5 and 0.9,
alongside its CI/support, per estimator (and magnitude where available).
These are descriptive readouts, not acceptance thresholds or tests; report
not reached where appropriate. No interpolation-based detectability threshold
or fitted collapse law is introduced.

Every plotted value is read from saved files at plot time. Follow the existing
`panel_*(axis, evidence, *, surface)`, `SURFACE_BUILDERS`, `build_manifest` and
estimator `STYLE` contracts. Separate report/slides manifests and exports;
no new Markdown reports. Append RESEARCH_LOG only after an executed stage.

## 9. Execution authority and failure stop

Kevin approved the grid/design otherwise as drafted, and replaced G-head with
section5's convergence contract. Send this version's SHA-256, then proceed with
G-head before the pilot, and the full grid after passing pilot gates. There is
no further approval pause. Any gate failure stops work and preserves the failed
verdict; changing that criterion still requires Kevin's approval. No locked
anchor inference or existing evidence package is re-run or overwritten.
