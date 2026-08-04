# Figure guide - sensor-placement rejection pilot v2

Every figure is derived from artefacts already written under
`results/current/sensor_placement_rejection_pilot_v2/`. The locked test was not rerun,
no hyperparameter was retuned, and no threshold was changed to produce any figure here.

Three figures need the *design* sensitivity matrices, which are not CSV artefacts.
They are regenerated deterministically from the network file using the seed recorded in
`config.json`, so they match the matrices the pilot selected on. That is re-deriving a
recorded input rather than re-running the experiment, and it never reads the locked-test
partition. `figS06` additionally runs fresh hydraulic solves as a standalone diagnostic;
it is labelled as such and contributes to no verdict.

Regenerated with git commit `2d0c1862b418fb525831968ffff43992f9b90489`, seed `20260802`.

## Reading conventions

- Each method keeps one fixed colour in every figure. Colours were checked for lightness
  spread and for deuteranope/protanope separation rather than chosen by eye.
- `within-2-hop` is a success rate: **higher is better**.
- `graph distance`, `median GD` and `p90 GD` are errors in hops: **lower is better**.
  Because they are errors, their adverse tail is the **upper** percentile, which is why the
  tail metric is p90 and never a low percentile.
- The primary solver is NNLS with a bounded-least-squares fallback; the secondary is an
  amplitude-adjusted nearest-signature matcher.

## Method colours

| Method | Colour | Final verdict |
|---|---|---|
| Current (deployed) | `#0C0C48` | pareto inconclusive |
| Condition number | `#1F2BD4` | baseline |
| D-optimal (log-det) | `#00CAEF` | pareto inconclusive |
| Max coherence | `#7A2E8E` | reject |
| Mean coherence | `#5C3A1E` | reject |
| Nearest competitor | `#D8572A` | pareto inconclusive |

## Figures

### `fig01_selected_sensor_layouts`

- **Source(s):** layouts.csv, staged_verdicts.csv, network.json (node coordinates and pipes)
- **Filtering:** The six deterministic layouts only; the 30 random layouts are excluded.
- **Metric:** Physical sensor position. No performance metric is encoded.
- **Direction:** n/a - this figure is geometry, not performance.
- **Supports:** Shows what each objective physically changed, and that D-optimal and the condition-number heuristic chose an identical set.
- **Does not prove:** Does not show whether any layout localises better. Position alone does not imply performance.

### `fig02_random_within2_ecdf`

- **Source(s):** random_layout_distribution.csv, method_summary_pooled.csv
- **Filtering:** solver = primary (NNLS/BVLS); 30 random layouts; pooled over all locked-test trials.
- **Metric:** Within-2-hop success: share of trials whose top-1 prediction is within 2 hops of the true leak node.
- **Direction:** Higher is better. A method to the right of most of the ECDF beats most random layouts.
- **Supports:** Shows that only the deployed layout sits in the upper tail, and that both coherence objectives fall below every random draw.
- **Does not prove:** A percentile against 30 draws is coarse; it does not establish a significant difference on its own. See fig03 for intervals.

### `fig03_paired_effects_within2`

- **Source(s):** paired_contrasts.csv
- **Filtering:** solver = primary; baseline = greedy_condition; the three decision metrics.
- **Metric:** Difference between the method and the condition-number baseline, with a 95% clustered bootstrap interval over the 12 states.
- **Direction:** For within-2-hop, right is better. For the two graph-distance metrics, left is better.
- **Supports:** Shows effect size and uncertainty together, and that the three genuinely new objectives are significantly worse.
- **Does not prove:** Intervals describe variation across these 12 synthetic states only. They are not field confidence.

### `fig04_solver_placement_interaction`

- **Source(s):** method_summary_pooled.csv
- **Filtering:** Both solvers; the six deterministic layouts; pooled over locked-test trials.
- **Metric:** Within-2-hop success under each solver.
- **Direction:** Higher is better. Non-parallel lines indicate a solver x placement interaction.
- **Supports:** Shows the largest effect in the pilot: swapping the solver moves accuracy more than any placement change, and nearest-competitor placement reverses rank between solvers.
- **Does not prove:** Two solvers on one network at one sensor budget. It does not establish that the secondary solver generalises.

### `fig05_exact_vs_within2_pareto`

- **Source(s):** method_summary_pooled.csv
- **Filtering:** solver = primary; deterministic layouts plus the 30 random layouts as context.
- **Metric:** Exact top-1 accuracy against within-2-hop success; marker area grows with p90 graph distance.
- **Direction:** Up and to the right is better; a larger marker is a worse tail.
- **Supports:** Shows the current-versus-condition trade-off explicitly: neither dominates on both axes.
- **Does not prove:** Does not weight the two axes. Which corner matters depends on an inspection policy that has not been set.

### `fig06_objective_vs_localisation`

- **Source(s):** method_summary_pooled.csv plus design sensitivity matrices regenerated deterministically from config.json's seed
- **Filtering:** solver = primary; all 36 layouts scored on four design-time objectives. Max pairwise coherence is reported as text rather than a panel because it is exactly 1.0 for 35 of 36 layouts.
- **Metric:** Design-time matrix score against realised localisation accuracy.
- **Direction:** Direction is annotated per panel. A useful objective would show a clear monotone relationship.
- **Supports:** Directly tests the pilot's central question: improving the matrix score does not reliably improve localisation.
- **Does not prove:** Correlation across layouts is not causal, and each panel scores a single objective in isolation.

### `figS01_graph_distance_ecdf`

- **Source(s):** trials_raw.csv.gz
- **Filtering:** solver = primary; the six deterministic layouts; every locked-test trial.
- **Metric:** Full distribution of graph distance between predicted and true leak node.
- **Direction:** Lower is better. A curve that rises earlier is better.
- **Supports:** Separates typical performance from tail performance; the nearest-competitor tail is far heavier than its median suggests.
- **Does not prove:** Pools all states and leak sizes, so it hides per-state and per-magnitude structure.

### `figS02_per_state_performance`

- **Source(s):** per_state_variation.csv, pilot_states.csv
- **Filtering:** solver = primary; the 12 locked-test states; the six deterministic layouts.
- **Metric:** Within-2-hop success computed within each state separately.
- **Direction:** Higher is better. A method holding the same rank across states means its result is not a one-state artefact.
- **Supports:** Shows the coherence rejections hold in all 12 states, while the deployed-versus-condition ordering does not, so only the former is treated as settled.
- **Does not prove:** Twelve states is a small basis. Stability here is not evidence of stability across networks.

### `figS03_ambiguity_vs_error`

- **Source(s):** trials_raw.csv.gz (leak-node level aggregation)
- **Filtering:** solver = primary; per candidate leak node, per method.
- **Metric:** Design-time nearest-competitor separation against realised mean graph-distance error.
- **Direction:** A negative correlation means low separation predicts high error, i.e. the diagnostic is informative.
- **Supports:** Shows the design diagnostic does identify which nodes localise badly, even though optimising it did not help overall.
- **Does not prove:** Diagnosing which nodes are hard is a different claim from being able to fix them by placement.

### `figS04_signature_similarity_heatmaps`

- **Source(s):** Design sensitivity matrices regenerated deterministically from config.json's seed
- **Filtering:** Design state 0; four representative layouts; candidates in one shared order.
- **Metric:** Absolute cosine similarity between whitened candidate leak signatures.
- **Direction:** Bright off-diagonal structure is bad: those candidate leaks look alike to the sensors.
- **Supports:** Explains physically what ambiguity is, and that near-duplicate signature blocks survive every layout.
- **Does not prove:** One design state and a single similarity threshold-free view; it is illustrative rather than a metric.

### `figS05_layout_overlap`

- **Source(s):** layouts.csv
- **Filtering:** The six deterministic layouts.
- **Metric:** Jaccard overlap between the selected sensor sets.
- **Direction:** 1.00 means identical sets; 0.00 means disjoint.
- **Supports:** Confirms the objectives genuinely selected different sensors, so the poor results are not a degenerate search.
- **Does not prove:** Overlap says nothing about quality; two very different layouts can perform identically.

### `figS06_linearity_direction_amplitude`

- **Source(s):** Fresh hydraulic solves on locked-test state 0, using the recorded seed and network
- **Filtering:** Eight probe leak nodes across seven leak sizes.
- **Metric:** Cosine similarity and relative amplitude error between the linear prediction and the nonlinear solve.
- **Direction:** Cosine near 1 means the signature shape is preserved; a rising relative error means the scale is not.
- **Supports:** Explains mechanistically why an amplitude-optimising matcher can outperform a sparse solver on this network.
- **Does not prove:** A separate diagnostic, not part of the locked test, and computed on one state.

## Caveats inherited from the pilot

1. Twelve locked-test hydraulic states back every interval. The trial count is large but
   nested, so the honest sample size is closer to the state count.
2. All leaks, demands, sensors and noise are synthetic. Nothing here is field validation.
3. Sensor noise and leak sizes are assumptions selected on the validation partition.
4. Rejection thresholds are defaults and were not ratified before the locked test was opened.
