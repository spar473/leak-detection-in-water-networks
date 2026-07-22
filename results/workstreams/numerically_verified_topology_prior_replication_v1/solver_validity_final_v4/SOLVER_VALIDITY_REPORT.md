# Solver Validity Report

**Decision Gate 1:** PASSED  
**Corrected test files read:** no

The production bounded solver is SciPy's dedicated NNLS implementation on the
augmented system. The independent reference is SciPy BVLS. Every objective
component, residual, scale-aware KKT diagnostic, projected-gradient diagnostic,
coefficient vector, reference vector, and gradient is recomputed and retained.

## Coverage

- retained clean exact-fit NNLS cases: 1040;
- retained regularised matrix/grid cases: 16000;
- retained unrestricted Ridge grid cases: 62400;
- adversarial synthetic cases: 10;
- failed validity gates: 0.

## Maximum diagnostics

- exact-fit relative data residual: `4.026736e-14`;
- production normalised KKT diagnostic: `2.696102e-16`;
- reference normalised KKT diagnostic: `7.814586e-14`;
- unrestricted production stationarity: `3.913278e-09`;
- unrestricted reference stationarity: `1.522718e-09`;
- protocol objective gap: `1.121395e-23`;
- stronger problem-scaled objective gap: `8.563041e-09`.

## Decision

All frozen Gate 1 requirements pass. Corrected calibration may proceed, but corrected test access remains blocked until selections and their hashes are frozen.
