# Sensor-Placement Fairness Audit

CSV: `results/current/sensor_placement_fairness_audit.csv`.

Rows are classified into `current_reference`, `deployable_generated`, `diagnostic_ambiguity_targeted`, `diagnostic_oracle`, or `legacy_unclear`.

Fair comparisons must group on dataset, node_count, sensor_count, measurement_mode, model, and evidence_class.

## Evidence Classes

| evidence_class | rows |
| --- | --- |
| deployable_generated | 800 |
| current_reference | 240 |
| diagnostic_oracle | 160 |
| diagnostic_ambiguity_targeted | 160 |

## Measurement Modes

| measurement_mode | rows |
| --- | --- |
| clean | 640 |
| synthetic_noise | 640 |
| scenario_noisy | 80 |

## Flags

- Rows including node 0/source/reference as a sensor: `0`.
- Clean rows: `640`.
- Scenario-noisy rows: `80`.
- Legacy synthetic-noise rows: `640`.
- Deployable generated rows: `800`.
- Diagnostic/oracle rows: `320`.
- Rows invalid if measurement mode is ignored: `1360`.
- Rows invalid if evidence class is ignored: `1360`.

## Conclusion

Sensor placement materially affects identifiability and localisation. Deployable generated placement gains are currently modest or dataset-dependent. Diagnostic/oracle placements show upper bounds or failure-mode probes, not deployment recommendations.
