# Freeze Amendment 1 — Independent Reference Scaling

**Timing:** before corrected calibration and corrected test access  
**Scope:** independent numerical reference only

The first formally passing Gate 1 package exposed an additional problem-scaled
disagreement in one tiny-objective noisy NNLS validation case. BVLS terminated
with a materially worse objective than the production dedicated NNLS solution,
even though both met the preregistered loose reference threshold. Production
KKT diagnostics were substantially stronger.

The independent BVLS call now divides both augmented matrix and right-hand side
by `max(||b||_2, tiny)`. This common positive scaling leaves the constrained
minimum, coefficients, rankings, and original objective unchanged. It only
removes absolute-scale dependence from the reference termination. Production
settings, inputs, grids, acceptance thresholds, practical-significance
thresholds, and all scientific metrics remain frozen. Corrected test files had
not been read.
