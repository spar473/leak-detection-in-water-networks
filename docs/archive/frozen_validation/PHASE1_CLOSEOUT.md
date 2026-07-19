# Phase 1 Closeout — External Hydraulic Validation

**Completed:** 2026-07-11  
**Scope:** demand-driven, steady-state, zero-elevation, Hazen-Williams,
single-source, single fixed-demand leak  
**Independent engine:** EPANET 2.2 through WNTR 1.5.0  
**Baseline commit:** `1975b05b356bdb0a885c2aa9fdf661d109b0cb99`

## Completion decision

Phase 1 is complete within its preregistered simplified-model scope. Every
roadmap stage has either a completed result or an explicit scope exclusion. The
historical sensitivity cache was not overwritten, no result under
`results/current/` was changed, and Phase 2 work has not started.

## Stage checklist

| Stage | Status | Evidence |
| --- | --- | --- |
| 1A equation and translation contract | Complete | Local equation, units, sign, source, head datum, elevation, engine, metric, and tolerance rules in `EXTERNAL_HYDRAULIC_VALIDATION_PROTOCOL.md` |
| 1B micro-network equivalence | Pass | Two-junction INP, analytic comparison, summary, and figures under `external_hydraulic_validation_v1/` |
| 1C canonical baseline | Pass | 45 nodes, 61 pipes, head/flow/continuity/source-supply comparison under `external_hydraulic_validation_v1/` |
| 1D representative leaks | Pass | Nodes 23, 41, and 4 at 1, 5, and 16 source hops |
| 1D full sensitivity physics | Pass | All 44 perturbations converged; every external-engine matrix criterion passed |
| 1D pairwise ambiguity structure | Post-hoc diagnostic complete | Local and EPANET pairwise cosine structures compared without changing a preregistered gate |
| 1D historical-cache reproduction | Closed, retained | `1.36e-7` relative difference exceeded the frozen `1e-8` limit; classified as a legacy provenance mismatch |
| 1E cache resolution | Complete | Legacy cache preserved; current local and EPANET matrices copied with hashes into a separate Phase 1E package |
| 1E external-truth inverse test | Pass completion gate | 216 finite, preregistered inverse rows; no localisation-accuracy threshold or retuning |

## Headline evidence

- Canonical transformed-head normalised MAE: 0.146%.
- Canonical flow normalised L1 error: 0.0045%; 61/61 active directions agree.
- Full sensitivity relative Frobenius error: 0.201%.
- Minimum sensitivity-column cosine similarity: 0.999999998.
- Pairwise cosine structures correlate at 0.9999999997; all ambiguity sets are
  identical at thresholds 0.95, 0.98, 0.995, and 0.999.
- The nearest ambiguity neighbour agrees for 42/44 nodes; nodes 14 and 27 are
  the two changed nearest-neighbour identities.
- All-node NNLS on EPANET measurements: 43.2% Top-1 with the current local
  matrix versus 68.2% with the EPANET matrix.
- Candidate-constrained NNLS: 90% versus 100% Top-1.
- Exact EPANET-matrix NNLS still reaches only 68.2% all-node Top-1 despite a
  maximum relative residual of `1.56e-14`; structural ambiguity remains after
  removing hydraulic model-form mismatch.

## Evidence packages

1. Baseline equation equivalence:
   `results/next_phase/external_hydraulic_validation_v1/` — 11 files.
2. Leak and sensitivity validation:
   `results/next_phase/external_hydraulic_validation_v1_leak_sensitivity/` —
   14 files.
3. External-truth inverse validation:
   `results/next_phase/external_hydraulic_validation_v1_inverse/` — 12 files.
4. Post-hoc pairwise ambiguity supplement:
   `results/next_phase/external_hydraulic_validation_v1_ambiguity/` — 11 files,
   including aligned matrices, pair tables, threshold comparisons, and two
   figures.
5. Publication and presentation figures:
   `results/next_phase/phase1_publication_figures/` — six figures in 450 dpi
   PNG and vector PDF/SVG formats, plus captions and a manifest.

The authoritative human-readable result files are `VALIDATION_READOUT.md` in
the first two packages, `PHASE1E_READOUT.md` in the third, and
`AMBIGUITY_READOUT.md` in the diagnostic supplement. The supplement is
explicitly post hoc and is not a retroactive Phase 1 gate.

## Final verification

- Full repository suite: 164 tests passed.
- Isolated external-validation suite: 17 tests passed, including the ambiguity
  supplement.
- Ruff checks: passed for all Phase 0/1 runners and their tests.
- Phase 1E clean reproduction: all 12 files byte-identical to the retained
  result package.
- Ambiguity-supplement clean reproduction: all 11 files byte-identical to the
  retained result package.
- Output inventories: 11 baseline files, 14 leak/sensitivity files, 12 inverse
  files, and 11 ambiguity files, exactly matching their declared inventories.
- Repository diff check: no whitespace errors.

## Reproduction order

Use the isolated Python 3.12 environment declared by
`requirements-external-validation.lock.txt`, then run:

```bash
python scripts/validate_external_hydraulics.py --stage micro \
  --output-dir <new-baseline-output>
python scripts/validate_external_hydraulics.py --stage canonical \
  --output-dir <new-baseline-output>
python scripts/validate_external_leak_sensitivity.py --stage representative \
  --output-dir <new-phase1d-output>
python scripts/validate_external_leak_sensitivity.py --stage full \
  --output-dir <new-phase1d-output>
python scripts/validate_external_inverse_localisation.py \
  --output-dir <new-phase1e-output>
python scripts/build_phase1_ambiguity_supplement.py \
  --output-dir <new-ambiguity-output>
```

The Phase 1D full command is expected to exit nonzero at the retained
historical-cache check. Phase 1E is permitted only through the explicitly
versioned current-matrix branch defined in the protocol.

The final ambiguity command is a derived, post-hoc diagnostic. Its thresholds
are established comparison levels, not preregistered pass/fail criteria.

## Claim boundary

Phase 1 supports close equation-level agreement and a controlled external-truth
model-form comparison. It does not establish absolute-pressure accuracy,
real-elevation validity, pressure-dependent leakage, multiple-leak external
performance, noisy external performance, operational boundary validity, field
accuracy, or SCADA readiness.

## Phase 2 handoff

The next scientific question is numerical stability: why controlled hydraulic
convergence drops between the n75 and n100 cases. Phase 2 should begin by
persisting iterations, scaled and unscaled residual histories, final heads,
flows, Jacobian/gradient diagnostics, and solver termination state before any
new retry or solver-improvement experiment is attempted.
