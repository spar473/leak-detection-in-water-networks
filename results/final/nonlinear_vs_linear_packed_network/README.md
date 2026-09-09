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
3 noise realizations per case at each of 0.1 mm
and 0.05, 0.2, 0.5, 1 mm sensor noise. The 0.1 mm condition uses
the retained Phase-8 noise draws shared with the rest of the S2 evaluation
chain; the 0.05, 0.2, 0.5, 1 mm conditions are new, freely-generated exploratory
noise added only to this package (see `extra_noise_vector()` in the runner
script) and are not part of that frozen comparability set. Both estimators
receive the same parent-truth observation and noise vector within every
condition.

| Condition | Linear exact accuracy | Nonlinear exact accuracy | Linear within 1 hop | Nonlinear within 1 hop |
| --- | ---: | ---: | ---: | ---: |
| No sensor noise | 1.000 | 1.000 | 1.000 | 1.000 |
| 0.05 mm sensor noise | 0.679 | 0.687 | 0.679 | 0.687 |
| 0.1 mm sensor noise | 0.630 | 0.626 | 0.630 | 0.626 |
| 0.2 mm sensor noise | 0.514 | 0.490 | 0.514 | 0.490 |
| 0.5 mm sensor noise | 0.387 | 0.387 | 0.387 | 0.387 |
| 1 mm sensor noise | 0.350 | 0.354 | 0.350 | 0.354 |

## Contents

- `tables/case_results.csv`: auditable case-level results for both estimators,
  across every noise condition above.
- `tables/method_summary.csv`: magnitude- and noise-stratified results.
- `tables/paired_case_deltas.csv`: paired nonlinear-minus-linear comparisons.
- `figures/fig01`-`fig03`: aggregate accuracy, paired-state delta, and
  magnitude recovery, each faceted across every noise condition above.
- `figures/fig04`: the packed-network node map (local coordinates).
- `figures/fig05_worked_example`: one fixed, pre-specified case (see its own
  footer for the selection rule) shown clean and under the retained 0.1 mm
  noise -- illustrative only, not aggregate evidence.
- `figures/fig06_parent_network_map`: the same packed network on a real
  OpenStreetMap basemap, for physical/geographic context.
- `sources/`: the exact retained table used by each figure.
- `CHART_MAP.csv`: question, chart family, and plot-time source mapping.
- `RUN_METADATA.json`: network identities, hashes, settings, commit, and scope.

## Interpretation boundary

This is a deterministic, post-merge **exploratory** package on three
representative operating states. It does not alter the locked S2 evaluation,
the k=4 versus k=10 question, or the support-threshold tolerance. Results are
synthetic controlled-network evidence, not field-calibrated performance.
`fig05_worked_example` is a single fixed case chosen by a rule stated before
its outcome was inspected; it illustrates the mechanism behind fig01-fig03,
it is not additional statistical evidence. `fig06_parent_network_map` depends
on a live OpenStreetMap tile fetch at generation time; if tiles were
unavailable that run, the figure and `sources/fig06_basemap_status.json`
both record `basemap_status: unavailable` rather than silently failing. The
0.05, 0.2, 0.5, 1 mm noise levels are new synthetic draws generated only for this
package to characterise the noise-sensitivity trend beyond the single
established 0.1 mm point; they carry no calibration against a real sensor
specification, same as the retained 0.1 mm level.
