# Graph-aware inspection zones

## Purpose

The inverse leak-localisation problem is ill posed: different nearby or hydraulically similar leak configurations can produce nearly indistinguishable sensor responses. The graph-aware zone layer therefore converts the adaptive shortlist into ordered inspection groups instead of presenting the highest-ranked node as a uniquely determined answer.

The exact-node prediction remains available as secondary evidence. The operational output is the complete adaptive shortlist, grouped and ordered for field inspection.

## Method

For each pair of shortlisted nodes, the zone layer combines:

- hydraulic similarity: absolute cosine similarity between the nodes' sensor-sensitivity signatures;
- topological proximity: shortest-path hop distance in the pipe graph; and
- geographic proximity: distance between the stored network coordinates.

The calibrated affinity weights are 0.60 hydraulic, 0.25 topological, and 0.15 geographic. Nodes must be within two graph hops and have combined affinity of at least 0.70 to be placed in the same connected inspection zone.

The grouping threshold was calibrated on seeds 11001–11006. All shortlisted nodes are retained; zones are prioritised but never pruned. This avoids losing coverage merely to save a negligible number of inspections.

## Fresh holdout result

The frozen zone policy was evaluated on 600 unseen synthetic cases from seeds 17001–17010.

| Measure | Result |
|---|---:|
| All true leaks contained in returned zones | 96.33% |
| At least one true leak contained in returned zones | 98.67% |
| Mean returned zones | 5.04 |
| Mean returned candidate nodes | 9.03 |
| Median nodes inspected before all true leaks were reached, among covered cases | 4 |
| 90th percentile nodes inspected before all true leaks were reached, among covered cases | 8 |
| All true leaks in first zone | 50.00% |
| All true leaks within first two zones | 80.33% |
| All true leaks within first three zones | 87.83% |
| Exact-node or exact-pair prediction, retained for reference | 43.50% |

The mean nodes-to-truth measure is a retrospective audit: in practice, a field team can stop only after it has physically confirmed all relevant leaks.

## Recommended claim

> Because the inverse problem is ill posed, the pipeline returns prioritised candidate zones rather than claiming a uniquely identifiable leak node. Across 600 unseen synthetic cases, the returned zones contained all true leak locations in 96.3% of cases. This is empirical coverage under the simulated evaluation conditions, not an unconditional guarantee for the real network.

## Remaining limitation

The weakest subgroup remains two simultaneous leaks at 1% noise, where complete shortlist and zone coverage is 92%. Graph-aware grouping makes the output more usable but cannot recover a true node that never entered the adaptive shortlist. Improving that subgroup requires better shortlist generation, multi-period measurements, or active hydraulic tests.
