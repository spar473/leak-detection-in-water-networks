# Experiment Log

This file records the modelling choices, experiments, failures, and next steps
while developing the leak-localisation inverse model.

## Project Goal

Use a physics-based hydraulic model and sparse pressure measurements to detect
and localise leaks in a water pipe network.

The core inverse problem is:

```text
pressure residual at sensors ~= sensitivity matrix @ nodal leak vector
y ~= A x
```

where:

- `y` is measured pressure minus no-leak baseline pressure at sensor nodes.
- `A` is the sensitivity matrix from the forward hydraulic model.
- `x` is the unknown nodal leak-rate vector.

## Core Simplification

### What We Changed

We separated the core project from realism extensions.

The original real-life-like pipeline included:

- pipe-level leak events,
- pipe material and age,
- soil type,
- valves and hydrants,
- leakage fraction calibration,
- pipe leaks mapped onto nodes.

These are useful later, but they made the core inverse problem harder to reason
about.

### Current Core Dataset

We added `generate_core_dataset.py`, which keeps only:

- generated network topology,
- known nodal demands,
- selected sensor nodes,
- no-leak hydraulic baseline,
- sensitivity matrix `A`,
- random direct nodal leak vectors,
- sensor pressure residuals `y = A x + noise`.

Leaks are now modelled directly as nodal outflows, matching the project brief.

## Sensor Nodes

Initially all nodes were effectively treated as sensors. We added explicit
control over the number of sensor nodes.

Current behaviour:

```text
--sensor-count 0  -> all nodes are sensors
--sensor-count 10 -> choose 10 sensor nodes
```

The core generator now uses random sensor placement by default when
`--sensor-count` is smaller than the total number of nodes. This better matches
the project assumption that real utility sensor layouts are sparse and
irregular.

Current behaviour:

```text
--sensor-count 0                         -> all nodes are sensors
--sensor-count 10                        -> random 10-node sensor layout
--sensor-count 10 --sensor-placement even -> evenly spaced control layout
```

Next step:

- Repeat experiments over many random placements and report mean/std.

## LASSO vs Ridge

### Why We Tried Them

The inverse problem is underdetermined when there are fewer sensors than possible
leak nodes.

Example:

```text
10 sensors, 40 possible leak nodes
A shape = 10 x 40
```

So regularisation is needed.

LASSO:

```text
min ||A x - y||^2 + lambda ||x||_1
```

Reason to try:

- promotes sparse leak vectors,
- matches the assumption that only a few nodes leak.

Ridge:

```text
min ||A x - y||^2 + lambda ||x||_2^2
```

Reason to try:

- more stable under noise/correlation,
- useful baseline comparison.

## Lambda Selection

### First Attempt

The solver originally selected lambda by reconstructing held-out sensor
equations. This asks:

```text
Which lambda best reconstructs sensor readings?
```

But the project question is:

```text
Which lambda best identifies leak nodes?
```

### Change Made

We changed `compare_lasso_ridge_classification.py` so lambda is selected using
validation leak-detection performance.

Current process:

```text
1. Reserve part of train.csv as validation.
2. Try each lambda.
3. For each lambda, sweep classification thresholds.
4. Score F1 / recall / precision / expected cost.
5. Pick lambda + threshold using the selected validation metric.
6. Evaluate on test.csv.
```

Default selection metric:

```text
--lambda-selection-metric f1
```

Other options:

```text
expected_cost
recall
precision
top1
top3
```

For single-leak localisation, `top1` and `top3` are often more appropriate
than F1 because they tune the model to rank the true leak node highly instead
of thresholding every node independently.

## Reconstruction Plot Failure

### Observation

For test sample 0, the true leak was at node 27. The reconstruction plot showed:

- true leak spike at node 27,
- LASSO spike at node 1,
- Ridge small spread across multiple nodes.

This was bad and not acceptable as a final result.

### Debugging Step 1: Sensitivity Matrix Consistency

We noticed the dataset was generated with one finite-difference perturbation
`epsilon`, while the comparison script could recompute `A` with another.

Change made:

- Core datasets now save `sensitivity_A.npy` and `sensitivity_A.csv`.
- The comparison script uses saved `A` by default.

### Debugging Step 2: Is the True Node Identifiable?

We added `example_sensitivity_match.csv`, which checks each node independently:

```text
For each possible node:
  find best leak rate at that node only
  compute residual norm
```

Result:

```text
Node 27 was the best single-node match.
Relative residual was approximately zero.
```

Interpretation:

The generated data and sensitivity matrix are consistent. The sensor readings
do contain enough information to identify the correct node for that sample.

### Debugging Step 3: LASSO Normalisation

We suspected LASSO column normalisation might distort physical leak-rate
recovery, so we added:

```text
--disable-lasso-normalization
```

Result:

LASSO still selected the wrong node.

Interpretation:

Column normalisation was not the main cause.

## Single-Node Least Squares Diagnostic

### Why We Tried It

The current core dataset uses single nodal leaks by default. For a one-leak
scenario, a natural baseline is:

```text
Try each node as the only leak location.
Pick the node whose sensitivity column best explains y.
```

This is not LASSO or Ridge. It is a one-sparse matching method.

### Result

The one-sparse diagnostic correctly recovered node 27 and the leak magnitude.

### Interpretation

This confirms:

- the data generation is correct,
- the sensitivity matrix is correct,
- the leak is recoverable,
- plain LASSO/Ridge are struggling because of the optimisation/regularisation
  formulation, not because the signal is absent.

Likely cause:

```text
Sensitivity columns are highly correlated.
```

LASSO can choose the wrong correlated column. Ridge tends to spread the signal.

### Current Status

We removed single-node LS from the main comparison outputs because the modelling
focus is LASSO/Ridge/Elastic Net. The diagnostic remains conceptually useful,
but it is not included as a competing model in the plots or summary tables.

## Current Interpretation

For exact single-node localisation, plain LASSO/Ridge may not be the strongest
methods when sensor measurements are sparse and sensitivity columns are highly
correlated.

However, they remain useful baselines.

The stronger sparse methods to consider are:

- single-node least squares for one-leak cases,
- Orthogonal Matching Pursuit for multi-leak cases,
- Elastic Net as a LASSO/Ridge hybrid,
- non-negative least squares followed by top-k sparsification.

## Elastic Net

### Why It Is Worth Trying

Elastic Net combines LASSO and Ridge:

```text
min ||A x - y||^2 + lambda1 ||x||_1 + lambda2 ||x||_2^2
```

or, in scikit-learn terms:

```text
alpha = total regularisation
l1_ratio = balance between LASSO and Ridge
```

Reason it may help:

- LASSO gives sparsity,
- Ridge stabilises correlated columns,
- Elastic Net can behave better than LASSO when predictors are highly
  correlated.

Expected benefit:

- may improve top-k accuracy,
- may improve F1,
- may be more stable under random sensor placement.

It may still not give perfect exact-node recovery.

### Implementation

We added Elastic Net to `compare_lasso_ridge_classification.py`.

It is tuned using the same validation procedure as LASSO/Ridge:

```text
for each alpha/lambda:
  for each l1_ratio:
    solve Elastic Net
    sweep classification thresholds
    score F1 / recall / precision / expected cost
select best alpha, l1_ratio, and threshold on validation data
```

Current defaults:

```text
Elastic Net alpha/lambda range: 1e-10 to 1e0
l1_ratio grid: 0.1, 0.3, 0.5, 0.7, 0.9
```

Command:

```powershell
python compare_lasso_ridge_classification.py `
  --network data/core_nodal/network/network.json `
  --scenario-dir data/core_nodal/scenario `
  --output-dir results/core_nodal_lasso_ridge
```

## Next Planned Experiments

1. Run sensor-count sweeps using random sensor placement.
2. Repeat each experiment across multiple random sensor layouts.
3. Compare:

```text
LASSO
Ridge
Elastic Net
OMP
```

4. Report metrics across:

```text
sensor count
noise level
leak count
random sensor placement seed
```

## Sensor Count Sweep

We added `run_sensor_count_sweep.py`.

It runs the core dataset generator and model comparison for multiple sensor
counts, then writes one combined summary:

```text
results/sensor_count_sweep/sensor_count_sweep_summary.csv
```

Default command:

```powershell
python run_sensor_count_sweep.py
```

Default settings:

```text
sensor counts: 5, 10, 15, 20, 40
sensor placement: random
noise scale: 0
models: LASSO, Ridge, Elastic Net
```

To tune lambdas directly for localisation ranking:

```powershell
python run_sensor_count_sweep.py --lambda-selection-metric top1
python run_sensor_count_sweep.py --lambda-selection-metric top3
```

## Sensitivity Correlation Analysis

We added `analyze_sensitivity_correlation.py` to quantify whether different
leak nodes produce nearly identical sensor signatures.

For each saved sensitivity matrix `A`, it computes:

```text
abs cosine similarity between A[:, i] and A[:, j]
```

Outputs:

```text
sensitivity_column_correlation_heatmap.png
sensitivity_correlation_summary.csv
top_correlated_node_pairs.csv
```

Run on one scenario:

```powershell
python analyze_sensitivity_correlation.py `
  --scenario-dir data/core_nodal/scenario `
  --output-dir results/sensitivity_correlation/core_nodal
```

Run across a whole sensor sweep:

```powershell
python analyze_sensitivity_correlation.py `
  --scenario-dir data/sensor_count_sweep_top1 `
  --output-dir results/sensitivity_correlation/sensor_count_sweep_top1
```

Result from the top-1 sensor sweep:

```text
sensors  mean off-diagonal |corr|  p95 |corr|  nodes with neighbour |corr| >= 0.999
5        0.9497                    1.0000      38
10       0.9500                    1.0000      39
15       0.9500                    1.0000      39
20       0.9499                    1.0000      39
40       0.9499                    1.0000      39
```

Interpretation:

The sensitivity columns are almost parallel. This means leaks at many
different nodes produce nearly the same pressure-residual pattern at the
sensors. That explains why LASSO, Ridge, and Elastic Net can rank the wrong
node highly even when the data generation itself is working.

This is not just a sparse-sensor problem, because the same issue appears even
with 40 sensors. The next thing to test is whether the sensitivity matrix is
dominated by a common pressure-drop mode. A possible fix is to compare relative
pressure patterns by de-meaning the sensor residual vector and each column of
`A` before fitting the inverse model.

## De-Meaned Sensor Residuals

Implemented `--sensor-preprocess demean` in
`compare_lasso_ridge_classification.py`.

This transforms the inverse problem from:

```text
y = A x
```

to:

```text
y - mean(y) = (A - column_mean(A)) x
```

The idea is to remove the global pressure-drop component and make the models
use relative pressure patterns across sensors.

Run:

```powershell
python run_sensor_count_sweep.py `
  --lambda-selection-metric top1 `
  --sensor-preprocess demean `
  --results-root results/sensor_count_sweep_top1_demean `
  --data-root data/sensor_count_sweep_top1_demean
```

Result:

```text
sensors  model        raw top-1  demean top-1  raw top-3  demean top-3
5        lasso        0.04       0.08          0.16       0.24
5        ridge        0.04       0.04          0.04       0.04
5        elastic_net  0.08       0.08          0.12       0.20
10       lasso        0.00       0.04          0.16       0.32
10       ridge        0.20       0.24          0.28       0.28
10       elastic_net  0.00       0.04          0.12       0.12
15       lasso        0.08       0.32          0.24       0.52
15       ridge        0.20       0.20          0.48       0.64
15       elastic_net  0.24       0.32          0.36       0.48
20       lasso        0.04       0.32          0.32       0.48
20       ridge        0.24       0.24          0.48       0.52
20       elastic_net  0.08       0.28          0.36       0.36
40       lasso        0.12       0.36          0.52       0.84
40       ridge        0.28       0.60          0.44       0.80
40       elastic_net  0.08       0.36          0.36       0.52
```

Interpretation:

De-meaning makes the inverse models substantially better, especially once
there are enough sensors to describe a spatial pressure pattern. Ridge with 40
sensors improves from 28% top-1 to 60% top-1, and from 44% top-3 to 80% top-3.
This is a useful core-method improvement because it does not rely on time
steps or changing where sensors are placed.

The de-meaned correlation heatmap is still highly correlated, so the exact
localisation problem remains difficult. However, the improved rankings show
that removing the common-mode pressure signal helps the optimiser use the
remaining spatial pattern more effectively.

## 10-Sensor Lambda Sweep

Ran a denser LASSO/Ridge-only lambda sweep on the existing 10-sensor,
de-meaned dataset:

```powershell
python compare_lasso_ridge_classification.py `
  --network data/sensor_count_sweep_top1_demean/sensors_10/network/network.json `
  --scenario-dir data/sensor_count_sweep_top1_demean/sensors_10/scenario `
  --output-dir results/lambda_sweep_10_demean_lasso_ridge `
  --lambda-selection-metric top1 `
  --sensor-preprocess demean `
  --n-lambdas 120 `
  --n-thresholds 80 `
  --skip-elastic-net
```

Then plotted the lambda sweep:

```powershell
python plot_lambda_sweep.py `
  --input results/lambda_sweep_10_demean_lasso_ridge/lambda_selection.csv `
  --output-dir results/lambda_sweep_10_demean_lasso_ridge
```

Result:

```text
model  selected lambda  test top-1  test top-3
lasso  1.0              0.04        0.32
ridge  1e-8             0.24        0.28
```

Interpretation:

For 10 sensors, changing lambda alone does not rescue exact localisation.
Ridge has a broad low-lambda region with validation top-1 around 0.263, while
LASSO remains low across the sweep. This supports the view that the main
limitation is identifiability from only 10 sensor residuals, not simply a bad
regularisation parameter.

## Candidate Refinement

Implemented `--candidate-refine-k` in
`compare_lasso_ridge_classification.py`.

The method is:

```text
1. Fit LASSO/Ridge as before.
2. Rank nodes by absolute predicted leak score.
3. Keep the top k candidate nodes.
4. For each candidate node, fit the best one-node leak magnitude:

   y ~= A[:, node] * leak_rate

5. Pick the candidate with the smallest pressure-residual mismatch.
```

This turns LASSO/Ridge into candidate generators rather than final leak
deciders. It is closer to the project brief because the final choice is made
by testing which candidate best matches the hydraulic pressure residuals.

Run on the 10-sensor de-meaned dataset:

```powershell
python compare_lasso_ridge_classification.py `
  --network data/sensor_count_sweep_top1_demean/sensors_10/network/network.json `
  --scenario-dir data/sensor_count_sweep_top1_demean/sensors_10/scenario `
  --output-dir results/candidate_refine_10_demean_k10 `
  --lambda-selection-metric top1 `
  --sensor-preprocess demean `
  --candidate-refine-k 10 `
  --n-lambdas 80 `
  --n-thresholds 80 `
  --skip-elastic-net
```

Results:

```text
method              top-1
lasso               0.04
ridge               0.24
lasso refined k=3   0.32
ridge refined k=3   0.28
lasso refined k=5   0.40
ridge refined k=5   0.28
lasso refined k=10  0.48
ridge refined k=10  0.80
```

Interpretation:

This is a major improvement for the 10-sensor case. Ridge alone only gets
24% exact localisation, but Ridge as a candidate generator followed by a
hydraulic residual check gets 80% exact localisation with `k=10`.

For refined outputs, top-3 is not very meaningful because the refinement
returns one final node rather than a ranked list. The useful metric is exact
top-1 hit rate, plus the candidate-refinement CSV showing which candidates
were tested and their residual errors.

Important robustness note:

The first `k=3,5,10` comparison above was exploratory. To make the method
defensible, `k` should not be chosen from test-set performance. The code now
supports validation selection of `k` using:

```text
--candidate-refine-k-values
--candidate-refine-selection-metric
```

Validation-selected single-leak run:

```powershell
python compare_lasso_ridge_classification.py `
  --network data/sensor_count_sweep_top1_demean/sensors_10/network/network.json `
  --scenario-dir data/sensor_count_sweep_top1_demean/sensors_10/scenario `
  --output-dir results/candidate_refine_10_demean_validation_k `
  --lambda-selection-metric top1 `
  --sensor-preprocess demean `
  --candidate-refine-k-values 3,5,10,20 `
  --candidate-refine-selection-metric exact_support `
  --candidate-refine-leaks 1 `
  --n-lambdas 80 `
  --n-thresholds 80 `
  --skip-elastic-net
```

Validation selected `k=20` for both LASSO and Ridge.

```text
method                  validation exact  test exact
lasso refined k=20,m=1  0.658             0.760
ridge refined k=20,m=1  0.974             1.000
```

This replaces the test-picked `k=10` result as the more defensible result.

## Two-Leak Candidate Refinement

Extended `--candidate-refine-k` with `--candidate-refine-leaks`.

For two leaks, the refinement tests pairs of candidate nodes:

```text
y ~= A[:, i] q_i + A[:, j] q_j
```

For each candidate pair, the code fits leak magnitudes on that fixed pair by
least squares and rejects the pair if the non-negative fit would require a
negative leak rate. It then picks the pair with the lowest pressure residual.

Generated a 10-sensor, 2-leak dataset:

```powershell
python generate_core_dataset.py `
  --nodes 40 `
  --sensor-count 10 `
  --sensor-placement random `
  --leak-count 2 `
  --train-samples 150 `
  --test-samples 25 `
  --leak-min 0.001 `
  --leak-max 0.01 `
  --noise-scale 0 `
  --seed 20260507 `
  --output-root data/two_leak_10_demean
```

Validation-selected best run:

```powershell
python compare_lasso_ridge_classification.py `
  --network data/two_leak_10_demean/network/network.json `
  --scenario-dir data/two_leak_10_demean/scenario `
  --output-dir results/two_leak_10_demean_validation_k `
  --lambda-selection-metric top3 `
  --sensor-preprocess demean `
  --candidate-refine-k-values 10,20 `
  --candidate-refine-selection-metric exact_support `
  --candidate-refine-leaks 2 `
  --n-lambdas 80 `
  --n-thresholds 80 `
  --skip-elastic-net
```

For a cleaner reconstruction figure showing only the candidate-refined models:

```powershell
python compare_lasso_ridge_classification.py `
  --network data/two_leak_10_demean/network/network.json `
  --scenario-dir data/two_leak_10_demean/scenario `
  --output-dir results/two_leak_10_demean_refine_k20_nnls_refined_plot `
  --lambda-selection-metric top3 `
  --sensor-preprocess demean `
  --candidate-refine-k 20 `
  --candidate-refine-leaks 2 `
  --n-lambdas 80 `
  --n-thresholds 80 `
  --skip-elastic-net `
  --plot-models lasso_refined_k20_m2,ridge_refined_k20_m2
```

Results:

```text
method                   validation exact  test exact  test at least one leak found
lasso                    -                 0.00        0.04
ridge                    -                 0.00        0.32
lasso refined k=20, m=2  0.316             0.24        0.44
ridge refined k=20, m=2  0.526             0.48        0.80
```

Interpretation:

Two-leak localisation is much harder than one-leak localisation with only 10
sensors. The base models do not recover the exact pair at all. However, Ridge
still works well as a candidate generator: with `k=20`, both true leak nodes
are in the Ridge candidate set in 52% of test cases, and at least one true
leak is in the candidate set in 100% of test cases. After pairwise hydraulic
residual refinement, exact pair recovery reaches 48%, and at least one leak is
found in 80% of cases.

## Useful Commands

Generate core single-leak dataset:

```powershell
python generate_core_dataset.py --nodes 40 --sensor-count 10 --leak-count 1 --noise-scale 0
```

Compare inverse methods:

```powershell
python compare_lasso_ridge_classification.py `
  --network data/core_nodal/network/network.json `
  --scenario-dir data/core_nodal/scenario `
  --output-dir results/core_nodal_lasso_ridge
```

View main outputs:

```text
results/core_nodal_lasso_ridge/leak_reconstruction.png
results/core_nodal_lasso_ridge/classification_thresholds.csv
results/core_nodal_lasso_ridge/lambda_selection.csv
results/core_nodal_lasso_ridge/example_sensitivity_match.csv
results/core_nodal_lasso_ridge/example_reconstruction_ranking.csv
```

## Defensible Core Workflow Update

The meeting notes shifted the emphasis from "make LASSO work" to "characterise
the inverse problem and compare methods fairly." The current workflow now
implements that directly.

Changes made:

- `generate_core_dataset.py` now keeps random sparse sensors on junction nodes
  by default. Node 0 is still included when all nodes are sensors, and it can
  be opted into for sparse layouts using `--allow-source-sensor`.
- `data/real_life_like/generate_scenario_from_real.py` now chooses random
  junction sensors using `--seed`, records `random_junction_nodes` in metadata,
  and uses the same seeded RNG for measurement noise.
- `compare_lasso_ridge_classification.py` now supports `--include-ols` so
  ordinary least squares can be reported as the unregularised baseline.
- `lambda_selection.csv` now includes residual norm, relative residual norm,
  solution L1 norm, solution L2 norm, and mean number of non-zero nodes for
  each lambda. These are the quantities needed for L-curve-style diagnostics.
- `plot_lambda_sweep.py` now writes L-curve plots:

```text
l_curve_l2_solution_norm.png
l_curve_l1_solution_norm.png
lambda_sweep_residual_norm.png
lambda_sweep_nonzero_nodes.png
```

- `analyze_sensitivity_correlation.py` now also reports matrix rank,
  candidate-space nullity, condition number over non-zero singular values,
  singular values, and entropy effective rank.
- `run_defensible_inverse_workflow.py` was added as a one-command workflow for
  the core single-network experiment.

Recommended core command:

```powershell
python run_defensible_inverse_workflow.py `
  --nodes 40 `
  --sensor-count 10 `
  --leak-count 1 `
  --noise-scale 0.001
```

This produces:

```text
data/defensible_inverse_workflow/
results/defensible_inverse_workflow/reconstruction_summary.csv
results/defensible_inverse_workflow/lambda_selection.csv
results/defensible_inverse_workflow/l_curve_l2_solution_norm.png
results/defensible_inverse_workflow/l_curve_l1_solution_norm.png
results/defensible_inverse_workflow/sensitivity_diagnostics/sensitivity_correlation_summary.csv
results/defensible_inverse_workflow/sensitivity_diagnostics/sensitivity_singular_values.png
```

Supervisor-facing interpretation:

```text
OLS is the unregularised baseline. Ridge and LASSO are regularised inverse
solvers applied to the linear sensitivity approximation y ~= A x. Lambda is
selected on validation scenarios using leak-localisation metrics, not test
performance. Candidate refinement treats Ridge/LASSO as shortlisting methods
and then chooses the candidate support whose sensitivity prediction best
matches the measured residual. Matrix rank, singular values, and column
correlation are reported to show whether exact localisation is identifiable
from the available sensors.
```

## Multi-Network Rank / Effective Parameter Sweep

Added `run_rank_sweep_40node_networks.py`.

Purpose:

```text
Estimate how many independent leak-location parameters are actually visible
from the sensitivity matrix A across many 40-node network topologies.
```

Why plain rank is not enough:

```text
rank(A) <= number of sensors
```

So with 10 sensors and 40 candidate leak nodes, the rank can never exceed 10.
However, rank only counts mathematically non-zero singular values. If one
singular value dominates and the rest are tiny, the inverse problem may behave
like it has far fewer than 10 useful dimensions. That is why the sweep also
reports softer effective-parameter metrics.

Metrics now reported:

```text
matrix_rank
nullity_candidate_space = 40 - rank(A)
numerical_rank_relative = number of singular values above relative cutoff
entropy_effective_rank
stable_rank
participation_rank
energy_rank_90 / 95 / 99
condition_number_nonzero_singulars
mean/p95/max sensitivity-column correlation
```

Recommended command:

```powershell
python run_rank_sweep_40node_networks.py `
  --networks 20 `
  --nodes 40 `
  --sensor-counts 5,10,20,39 `
  --sensor-preprocess demean `
  --output-dir results/rank_sweep_40node_networks
```

Interpretation guide:

```text
matrix_rank:
  The hard upper bound on independent leak combinations visible to sensors.

nullity_candidate_space:
  Number of leak-vector directions that are invisible or unresolved.

entropy_effective_rank / stable_rank:
  Softer estimates of how many dimensions are meaningfully active.

energy_rank_95:
  Number of singular directions needed to explain 95% of A's energy.

numerical_rank_relative:
  Number of singular values above a chosen fraction of the largest singular value.
```

This gives a better answer to "how many parameters are we actually using?"
than simply saying "there are 40 possible leak nodes." In a 40-node network
with 10 pressure sensors, the model has 40 candidate parameters, but the data
can only constrain a much smaller effective number of independent pressure
patterns.

## Ridge vs LASSO Correlated-Column Hypothesis

Question tested:

```text
Does Ridge work more reliably because it is less brittle when A columns are
highly correlated, while LASSO chooses arbitrary sparse representatives?
```

Added `test_ridge_lasso_correlation_hypothesis.py`.

The test compares each model prediction with the sensitivity-column correlation
neighbourhood of the true leak node(s). For each sample it reports:

```text
top1_exact
top1_in_corr_neighbourhood
top1_wrong_but_corr
score_mass_true_nodes
score_mass_corr_neighbourhood
top-k true-leak containment
effective_prediction_support
```

Single-leak 10-sensor result using the validation-selected run:

```text
model  exact top1  top1 is wrong-but-correlated  top10 contains true  score mass on true node  effective support
LASSO  0.04        0.96                          0.40                 0.052                    2.98
Ridge  0.24        0.76                          0.80                 0.228                    6.22
```

Two-leak 10-sensor result:

```text
model  exact top1  top1 is wrong-but-correlated  top10 contains any true  score mass on true nodes  effective support
LASSO  0.00        1.00                          0.48                     0.0068                    3.57
Ridge  0.28        0.72                          0.80                     0.280                     6.06
```

Interpretation:

The hypothesis is partly confirmed, but the wording needs to be precise.
LASSO is not just "bad"; it often chooses a node whose pressure signature is
almost perfectly correlated with the true leak signature. This supports the
idea that LASSO is brittle under collinear sensitivity columns. Ridge is less
sparse and has higher effective prediction support, so it keeps more candidate
nodes alive. It also assigns much more score mass to the actual true leak
nodes and has better top-k containment. That explains why Ridge is a stronger
candidate generator for the residual-refinement stage.
