# Final packed-network nonlinear vs linear comparison

This package combines the two merged S2 workstreams. Its observations come
from the **770-node / 869-edge canonical packed parent** built by the network
workstream. The nonlinear point estimator is the exhaustive one-sparse method
from the model-validation workstream and runs on the proven exact hydraulic
equivalent (179 nodes / 259 edges). The retained equivalence error at protected
nodes is 2.602e-18 m.

## Result scope

The comparison uses controlled minimum-, median-, and peak-demand states
(`195`, `34`, `114`), all nine distinct candidate locations, leak magnitudes of
5%, 10%, and 20% of state demand, one clean observation, and
3 retained 0.1 mm noise realizations per case. Both estimators
receive the same parent-truth observation and noise vector.

| Condition | Linear exact accuracy | Nonlinear exact accuracy | Linear within 1 hop | Nonlinear within 1 hop |
| --- | ---: | ---: | ---: | ---: |
| No noise | 1.000 | 1.000 | 1.000 | 1.000 |
| 0.1 mm noise | 0.630 | 0.626 | 0.630 | 0.626 |

## Contents

- `tables/case_results.csv`: auditable case-level results for both estimators.
- `tables/method_summary.csv`: magnitude- and noise-stratified results.
- `tables/paired_case_deltas.csv`: paired nonlinear-minus-linear comparisons.
- `figures/`: PNG and PDF exports.
- `sources/`: the exact retained table used by each figure.
- `CHART_MAP.csv`: question, chart family, and plot-time source mapping.
- `RUN_METADATA.json`: network identities, hashes, settings, commit, and scope.

## Interpretation boundary

This is a deterministic, post-merge **exploratory** package on three
representative operating states. It does not alter the locked S2 evaluation,
the k=4 versus k=10 question, or the support-threshold tolerance. Results are
synthetic controlled-network evidence, not field-calibrated performance.
