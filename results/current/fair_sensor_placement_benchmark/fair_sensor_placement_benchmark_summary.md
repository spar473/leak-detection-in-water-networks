# Fair Sensor-Placement Benchmark

This ranking is deployable-only by default: `diagnostic_ambiguity_targeted` and `diagnostic_oracle` rows are excluded.

Rows are ranked only within the same dataset, sensor count, measurement mode, and model. Clean rows are not compared against scenario-noisy rows.

- Source rows loaded: `1360`.
- Deployable ranking rows written: `800`.
- Fair comparison groups: `160`.

Ranking order: mean graph error ascending, within-2-hop accuracy descending when available, Top-3 and Top-5 shortlist success descending, geographic error ascending when available, and residual norm only as a diagnostic tiebreaker.
