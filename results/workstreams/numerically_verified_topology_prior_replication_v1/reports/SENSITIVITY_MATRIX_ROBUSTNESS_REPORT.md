# Sensitivity-matrix robustness report

This study is separate from the primary frozen replication. No frozen primary
sensitivity matrix was replaced or modified.

## Design

- representative datasets: seed_20260723:n45:s15, seed_20260723:n60:s16, seed_20260723:n75:s20;
- finite-difference steps: 0.001, 0.00316228, 0.01, 0.0316228, 0.1 L/s;
- operating demand multipliers: 0.8, 1.0, 1.2;
- retained alternative matrix packages: 45;
- independent hydraulic-response checks: 540.

The steps span 0.001--0.1 L/s and are reported relative to the minimum, median,
and maximum nominal leak magnitudes in `perturbation_summary.csv`.

## Hydraulic failures

There were 4 failed hydraulic
generation attempts among 2745 retained
attempts. The affected matrices were:

- n60, demand x0.8, step 0.1 L/s: 1 failed column;
- n60, demand x1.2, step 0.01 L/s: 1 failed column;
- n60, demand x1.2, step 0.0316228 L/s: 1 failed column;
- n60, demand x1.2, step 0.1 L/s: 1 failed column;

Unavailable inverse checks are retained as failures rather than omitted:
232/4320.

## Local linearity and convergence

The median independently simulated response mismatch was
2.515%; the maximum was
29.926%. Matrix-norm and
column-correlation changes grow at the largest perturbation and vary by network
size and operating demand. One perturbation size or one engine comparison is
therefore not evidence of Jacobian convergence.

## Frozen-selection inverse effects

| Size | Space | Distance-effect range (hops) | Top-5-effect range | Direction changed |
|---:|---|---:|---:|---|
| 45 | all_node | [-1.958, -0.167] | [0.500, 0.833] | no |
| 45 | candidate | [-0.500, 0.167] | [0.083, 0.250] | yes |
| 60 | all_node | [-2.773, -1.083] | [-0.091, 0.545] | no |
| 60 | candidate | [-0.375, 1.182] | [0.000, 0.545] | yes |
| 75 | all_node | [-1.292, -0.542] | [0.083, 0.667] | no |
| 75 | candidate | [-0.500, 0.667] | [0.000, 0.333] | yes |

Distance-effect direction changed across step/operating combinations in
3/6 size-space groups. The robustness study
does not rescue the primary claim; instead it adds sensitivity-matrix choice
and hydraulic convergence as material limitations.
