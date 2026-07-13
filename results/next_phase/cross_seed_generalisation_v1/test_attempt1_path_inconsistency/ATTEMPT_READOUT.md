# Phase 3 test attempt 1 — path inconsistency

This attempt is not authoritative. Calibration selections remained frozen and
unchanged, but test evaluation recomputed each selected LASSO/Elastic-Net lambda
as a one-value path while the oracle used the complete frozen 80-lambda path.
Coordinate-descent warm-start behaviour made nominally identical lambdas differ,
allowing some oracle graph distances to appear worse than deployable rows.

The invariant failure was detected before cross-seed synthesis. Both generated
tables are retained here. The amendment evaluates every test model on the same
complete 80-lambda path and indexes the already frozen calibration selection by
its stored `parameter_order`. No dataset, seed, lambda grid, selection, metric,
threshold, or denominator changed.
