# Solver-Validity Final Attempt 1

This package passed the frozen Gate 1 thresholds, but a stronger mandatory
diagnostic found one small-scale noisy NNLS case where the independent BVLS
reference stopped with a problem-scaled objective gap of `1.143e-3` and a
prediction difference of `3.382e-2`. The production NNLS solution had the lower
objective and substantially stronger KKT diagnostics.

Before any corrected test access, the independent reference call was made
scale stable by dividing both augmented sides by `max(||b||_2, tiny)`. This
does not change the optimisation problem or any acceptance threshold. This
package is retained but superseded by `solver_validity_final_v2/`.
