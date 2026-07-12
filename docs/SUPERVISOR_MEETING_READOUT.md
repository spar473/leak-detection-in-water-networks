# Supervisor Meeting Readout

## 60-Second Status

The 16-case sensor-density study now has a reproducible grouped calibration/test
protocol: 13 calibration and 12 untouched test scenarios per dataset. The
result is cautionary. Calibration graph-primary selection did not reliably beat
residual-minimum on test, and candidate rules frequently lost their calibration
coverage while retaining high inspection burden.

The exact baseline also passed all 144 tests in the declared Python 3.12 lock,
but its parameter and candidate-policy outputs were not environment equivalent
to the recorded Python 3.11 baseline. The original package remains frozen, and
the Python 3.12 run is reported separately as an environment-sensitivity audit.

The strongest overall narrative remains that measurement residual and leak
localisation are different objectives. The newest evidence shows that this
affects parameter choice, uncertainty reporting, and iterative stopping, not
only raw OLS.

The hydraulic audit also narrows all 135 saved n100/n150 failures to optimiser
stagnation on connected, source-reachable, balanced networks. This supports a
targeted numerical diagnostic next, not a change to the hydraulic equations.

External hydraulic validation has now completed all frozen Phase 1 stages. A
hand-checkable micro-network and the canonical zero-elevation n45 baseline agree
closely with EPANET 2.2; the canonical head normalised MAE is 0.146%, flow
normalised L1 error is 0.0045%, and all active pipe directions agree.
Representative leaks and the fresh full sensitivity matrix also agree: matrix
relative Frobenius error is 0.201% and minimum column cosine similarity exceeds
0.999999997. The legacy cache was preserved rather than overwritten, and a
separate versioned current-solver matrix completed the external-truth inverse
test. All-node NNLS Top-1 was 43.2% with the local matrix versus 68.2% with the
EPANET matrix; candidate-constrained Top-1 was 90% versus 100%. Phase 1 is now
complete within its frozen zero-elevation, noiseless, single-leak scope.
The post-hoc pairwise comparison gives an off-diagonal cosine-structure
correlation of 0.9999999997 and identical threshold ambiguity sets, reinforcing
the structural-ambiguity interpretation without changing the frozen gates.

Phase 2 is also complete and reviewed. In the retry-disabled seven-size
study, convergence is 100% through n75, first degrades at n90, and falls to
9.1% at n150. The original EPANET diagnostic contains 33 fixed cases; the
separately preregistered all-size supplement converges on all 77 cases,
including all 18 local failures. Flow-derived initial heads recover all 18
controlled failures and reach 77/77 convergence; explicit scaling is
inconsistent and zero-start least squares fails all 77 at high cost. The
supported diagnosis is local numerical stagnation interacting with topology and
initialization, not shared hydraulic infeasibility.

## Recent Evidence

| Question | Result | Interpretation |
| --- | --- | --- |
| Does residual-min tuning select the best locator? | No. It is worse than the retrospective best-graph lambda in 83.3% of 48 comparisons, with a typical 0.4-0.5 hop penalty. | Parameter selection must be treated as a modelling decision. The best-graph row is an oracle upper bound. |
| Are the clean inverse solvers robust to severe synthetic mismatch? | NNLS, Positive Ridge, and Ridge lose 4.68, 5.07, and 5.63 graph hops at maximum combined stress. | Strong clean performance does not imply robustness. The current mismatch axis is still a leak-magnitude proxy. |
| Is LASSO robust? | Its maximum-stress graph error improves by 1.05 hops, but its clean baseline is already 8.15 hops and Top-5 is about 1.6%. | The delta alone is misleading; absolute baseline performance must be shown. |
| Can candidate sets provide 90% complete-support coverage? | Only 7 of 54 valid noisy dataset/model groups reach 90%; successful operating points require a median 82.1 candidates overall. | Synthetic uncertainty is now measurable, but no practical universal operating point exists. |
| Is the local sensitivity matrix valid? | Accepted hydraulic comparisons are available for 46% of 250 attempts. The converged `n45`/`n75` controls have 4.2% median mismatch at 1x. | Small-control evidence is useful, but `n100` has no accepted comparison and `n150` is sparse. |
| Why do large local hydraulic solves fail? | In the controlled Phase 2 baseline, convergence first degrades at n90 and falls to 1/11 at n150; all failures are finite stagnations. EPANET converges on every fixed diagnostic case. | The failure is local numerical/topological, led by zero-head initialization rather than disconnected or infeasible hydraulics. |
| Does a targeted numerical intervention work? | Flow-derived initial heads recover 18/18 failures with no lost success; explicit scaling reaches 55/77 and least squares 0/77. | Initialization is supported as a bounded intervention, but remains separate from the historical zero-start baseline until cross-seed transfer. |
| Does the local baseline agree with an independent hydraulic engine? | Yes under the preregistered zero-elevation equivalence contract: n45 head normalised MAE is 0.146%, flow L1 error is 0.0045%, and 61/61 active directions agree. | The simplified baseline equations are externally corroborated; absolute pressure, real elevations, and field pressure remain untested. |
| Do external leak responses and sensitivity columns agree? | Yes for three representative leaks and the fresh 12-by-44 matrix: relative Frobenius error is 0.201%, maximum column normalised MAE is 0.185%, and minimum cosine similarity is 0.999999998. | External physics agrees. The historical cache remains a separate legacy artifact rather than being silently refreshed. |
| What happens with EPANET-generated inverse observations? | All-node NNLS Top-1 is 43.2% with the current local matrix and 68.2% with the EPANET matrix; candidate-constrained Top-1 is 90% and 100%. | Model-form mismatch matters, but exact EPANET-matrix NNLS still misses 31.8% of all-node Top-1 cases, exposing structural ambiguity. |
| Is the ambiguity structure engine dependent? | Pairwise cosine structures correlate at 0.9999999997; all threshold sets match at 0.95, 0.98, 0.995, and 0.999, and nearest neighbours match for 42/44 nodes. | The ambiguity geometry is effectively preserved across engines; this is a post-hoc diagnostic, not a retroactive gate. |
| Do structured refinements help? | Top-k improves graph error by 1.76 hops on average; `regional_v2` and `effective_network` improve by 0.72 and 0.64. | Promising but configuration dependent; these are refinements rather than formal structured regularisation. |
| Is there semi-convergence-like behaviour? | Yes in 70% of dataset/leak-count configurations, with 27 settings where residual improves while graph error worsens. | Candidate budget behaves like a regularisation/stopping choice. |

## Positives

- The full forward-to-inverse chain is reproducible and documented.
- The inverse-problem narrative is supported by spectral diagnostics and
  localisation metrics, not only qualitative argument.
- The repeated robustness matrix is complete and reports empirical variation.
- Oracle, proxy, diagnostic, and deployable evidence are now labelled.
- Failed nonlinear solves remain visible in convergence rates.
- The micro-network, canonical baseline, representative leaks, and fresh full
  sensitivity matrix pass their EPANET 2.2 physics criteria.
- The preregistered external-truth inverse comparison completed all 216 rows
  without overwriting historical artifacts.
- Phase 2 retains all 77 baseline and 231 intervention attempts, independently
  diagnoses failures with EPANET, and reproduces every scientific output.
- The results can support a coherent paper sequence: identifiability,
  parameter-choice mismatch, robustness, uncertainty burden, validity, then
  refinement.

## Negatives And Risks

- The grouped protocol is in place, but only 13 calibration and 12 test
  scenarios are available per dataset and they share one generator seed.
- Candidate uncertainty is synthetic, same-grid, and expensive at high
  coverage; it is not a posterior or field confidence set.
- The demand-perturbation label represents a leak-magnitude proxy, not a full
  demand/roughness hydraulic rerun.
- Large-case nonlinear hydraulic convergence is too weak for broad
  local-linearity claims.
- The saved inverse-pipeline sensitivity cache predates current solver changes
  and failed the strict reproduction criterion (`1.36e-7` versus `1e-8`). It
  must remain clearly separated from the Phase 1 current-solver artifact.
- All-node localisation remains ambiguous even with exact external sensitivities
  and noiseless measurements.
- External agreement is still zero-elevation equation equivalence, not
  absolute-pressure or field-pressure validation.
- Regional and iterative gains are not universal, and residual improvement can
  worsen localisation.
- Cross-network sensor-density trends are confounded by graph and placement
  differences.

## Decisions Needed From The Supervisor

1. Confirm whether the paper should be framed primarily as an inverse-problem
   methodology study rather than a competition to identify one best solver.
2. Approve the primary metric hierarchy: mean/median graph distance,
   within-2-hop success, Top-5 coverage, geographic error, and inspection
   burden.
3. Ratify graph-primary and residual-minimum as separate evidence classes;
   L-curve is currently a weak label-free comparator.
4. Choose an uncertainty operating target and acceptable candidate burden.
5. Decide whether the frozen protocol must be repeated on new scenario seeds
   before the final submission.
6. Carry flow-derived initialization into Phase 3 as a separately labelled
   intervention while retaining zero-start as the historical comparator.
7. Approve realistic ranges for demand, roughness, source-head, and pressure
   drift perturbations.
8. Confirm that Phase 1 should be reported as controlled equation and model-form
   validation, not absolute-pressure, field, or operational validation.
9. Decide whether a formal graph-Laplacian/graph-TV method is necessary, or
   whether regional refinement should remain a case study.
10. Confirm whether the residual-versus-localisation stopping conflict should
    be a headline result.

## Recommended Next Work

1. Ratify the frozen selection hierarchy and choose an operational candidate
   coverage/burden target without using the new test rows to retune it.
2. Begin Phase 3 by repeating the frozen evaluation and the Phase 2
   initialization comparison across independent generation seeds.
3. Keep zero-start and flow-derived initialization as separate evidence classes;
   do not rewrite the historical solver baseline.
4. Replace the leak-magnitude proxy with one controlled full-hydraulic mismatch
   experiment using supervisor-approved perturbation ranges.
5. Repeat the frozen candidate-set policy on new generation seeds; do not tune
   the rule grid from the current test rows.
6. Add at most one formal graph-structured regulariser and compare it under the
   same evidence harness.
7. Define an early-stopping rule using calibration localisation metrics and test
   it without retuning.

Do not prioritise PINNs, full Bayesian inference, optional `n200+` cases, or
general UI work until the validation protocol and hydraulic scope are settled.

## Meeting Figures

Use `results/current/methodology_deep_dive_20260710/figures/FIGURE_GUIDE.md`.
Recommended order:

1. `fig06_observability_landscape`;
2. `fig01_regularisation_parameter_choice`;
3. `fig02_noise_and_proxy_robustness`;
4. `fig03_uncertainty_coverage_burden`;
5. `fig04_local_linear_validity`;
6. `fig05_structured_and_iterative_refinement`.
