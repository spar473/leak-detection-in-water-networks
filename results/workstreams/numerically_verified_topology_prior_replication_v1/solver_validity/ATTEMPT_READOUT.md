# Solver-Validity Attempt 1

This attempt stopped at Gate 1 before any corrected test access. All 1,040
retained exact-fit cases and all 16,000 retained matrix/grid cases passed. The
zero-observation adversarial case produced a nonfinite normalised
complementarity diagnostic because the product of two float64 `tiny` scale
floors underflowed to zero.

The diagnostic denominator was corrected to
`max(x_scale * gradient_scale, tiny)`, which implements the already frozen
scale floor without changing any acceptance threshold, solver, input, or
scientific metric. The authoritative rerun is written separately under
`solver_validity_final/`; this failed attempt is preserved and is not
overwritten.
