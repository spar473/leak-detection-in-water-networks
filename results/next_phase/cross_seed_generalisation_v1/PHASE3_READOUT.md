# Phase 3 Cross-Seed Generalisation — Evidence Readout

Phase 3 is complete within a partial generated scope. The frozen experiment
retained all 25 expected network attempts; 12 succeeded and 13 failed during
sensitivity generation. Every n100 and n150 case failed, so no cross-seed
inverse claim is supported at those sizes.

The successful n45–n75 cases contain 40 sensor configurations and 1,000 grouped
scenarios: 520 calibration and 480 untouched test. Calibration selections were
written and hashed before test access. Oracle diagnostics are separate and
non-deployable.

The residual-minimum minus graph-primary mean graph-distance contrast is
`-0.047` hops with seed-clustered 95% interval `[-0.241, 0.167]`; graph-primary
is favoured in 2/5 seeds. The deployable test-to-oracle gap is positive in all
five seeds and pools to `0.423` hops `[0.230, 0.578]`. Ridge has the best
graph-primary solver result at `0.986` mean hops.

Candidate target transfer remains conditional and costly. For calibration
targets 0.80 and 0.90, test coverage is `0.799` and `0.886`, mean candidate
burden is 17.9 and 20.1 nodes, and target transfer rates are `0.598` and `0.743`.
Sensitivity ambiguity remains high.

The clean reproduction matches scientific tables and arrays. Tied nonhydraulic
material labels and elapsed times are not byte deterministic, and selection
CSV text differs only at machine-precision floating-point digits. The audit is
in `reproduction_audit.json`.

Use `FIGURE_GUIDE.md` for captions and `docs/PHASE3_CLOSEOUT.md` for the complete
methodological interpretation and claim boundary.
