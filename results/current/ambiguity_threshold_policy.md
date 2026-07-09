# Ambiguity Threshold Policy

CSV: `results/current/ambiguity_threshold_policy.csv`.

This table applies explicit policy screens to the threshold sweep. A threshold qualifies only if it meets both the coverage floor and mean candidate-count cap for that dataset/model pair.

## Policy Screens

| policy_name | coverage_floor | candidate_count_cap |
| --- | --- | --- |
| compact_min80 | 0.8 | 10 |
| moderate_min80 | 0.8 | 15 |
| wide_min80 | 0.8 | 25 |
| moderate_min90 | 0.9 | 15 |
| wide_min90 | 0.9 | 25 |

## Available Dataset/Model-Specific Thresholds

| policy_name | dataset | model | selected_threshold | coverage_rate | mean_candidate_count | p90_candidate_count |
| --- | --- | --- | --- | --- | --- | --- |
| moderate_min80 | n45_sensors12 | ridge | 0.95 | 0.88 | 12.6 | 18 |
| wide_min80 | n45_sensors12 | ols_pinv_raw | 0.95 | 0.88 | 22.9 | 29.6 |
| wide_min80 | n45_sensors12 | ridge | 0.95 | 0.88 | 12.6 | 18 |
| wide_min90 | n45_sensors12 | ridge | 0.995 | 0.96 | 19.2 | 24 |

## Global Default Check

| policy_name | status | notes |
| --- | --- | --- |
| compact_min80 | no_global_policy | No single policy produced qualifying thresholds for every dataset/model pair. |
| moderate_min80 | no_global_policy | No single policy produced qualifying thresholds for every dataset/model pair. |
| wide_min80 | no_global_policy | No single policy produced qualifying thresholds for every dataset/model pair. |
| moderate_min90 | no_global_policy | No single policy produced qualifying thresholds for every dataset/model pair. |
| wide_min90 | no_global_policy | No single policy produced qualifying thresholds for every dataset/model pair. |

## Recommendation

No global default threshold is recommended from the current evidence. The policy can support dataset/model-specific threshold choices, but final threshold selection should remain a supervisor/design decision because coverage and inspection burden trade off sharply.
