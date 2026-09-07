# hydraulic_comparison

Head comparisons between the three arms under the same 336 controlled demand
states, produced by `scripts/network_design/build_exact_reduced.py`.

`parent` vs `exact_reduced`
: expected to be exact. Differences are numerical-solver noise and are checked
  against a strict precision-derived threshold, not an engineering tolerance.

`parent` vs `map_reduced`
: **not** expected to be exact. This is the first quantitative measurement of
  the distortion introduced by the existing map/topology reduction. It is
  measurement only - `map_reduced` is not changed because of these numbers.

| file | what it is |
| --- | --- |
| `hydraulic_comparison_summary.json` | headline statistics for both comparisons |
| `parent_vs_exact_reduced_state_errors.csv` | per-state exactness errors |
| `parent_vs_map_reduced_state_errors.csv` | per-state distortion errors |
| `parent_vs_map_reduced_anchor_errors.csv` | per-anchor distortion errors |
