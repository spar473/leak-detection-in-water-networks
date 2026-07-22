# Engineering Stabilization Note

Date: 2026-06-29.

Scope: code/test/doc cleanup after task 3 regional-refinement v2 and task 4 sensor-placement sweep work. Existing research outputs were inspected but not regenerated.

## Code Changes

- Moved sensor-placement sweep helpers out of `scripts/run_research_analysis_suite.py` into `scripts/research_pipeline/sensor_placement.py`.
- Kept the suite runner as the top-level orchestration entry point; it now delegates sensor sweep execution to the dedicated module.
- Added `sensor_placement_candidates(...)`, which excludes node 0, the fixed source/reference node, from generated sensor-placement candidates.
- Future sensor sweep rows include `fixed_source_reference_node`, `eligible_sensor_candidate_count`, and `includes_fixed_source_reference_node0` so current or historical placements that include node 0 are explicit.
- Added clearer empty-config errors for sensor sweeps.
- Added `MPLCONFIGDIR` and `XDG_CACHE_HOME` defaults before matplotlib-heavy imports to avoid fatal cache setup issues in restricted environments.
- Fixed unittest discovery by making `tests/` a package, adapting existing pytest-style diagnostics tests to `unittest`, and making legacy `inverse-model` package imports safe during discovery.

## Preserved Output Caveat

The existing sensor-placement sweep CSVs were not rerun. They still reflect the previous candidate policy and include node 0 in some rows:

- `titahi_bay_gloaming_hill_n45_sensors8`: 45 rows, placements `degree` and `random`.
- `titahi_bay_gloaming_hill_n45_sensors12`: 70 rows, placements `degree` and `random`.
- `titahi_bay_gloaming_hill_n60_sensors12`: 65 rows, placements `ambiguity_family_cover`, `degree`, `random`, and `spread`.

Future runs exclude node 0 from generated candidates. If a `current` placement includes node 0, it is preserved for comparison and flagged in the output columns.

## Test Coverage Added

- Sensor count parsing for `all`, `current`, clamping, and missing-current cases.
- Node-56 family parsing for duplicate, target-node, and unavailable-node filtering.
- Placement candidate exclusion for node 0, including ambiguity-family-cover placement.
- Regional-refinement node-56 family parsing from explicit and correlation-derived sources.
- Regional-refinement summary behavior for node-56-family subset counts and rates.

## Verification

- `python -m py_compile inverse-model/__init__.py inverse-model/experiments/__init__.py tests/__init__.py tests/test_inverse_diagnostics.py tests/test_research_stabilization.py scripts/research_pipeline/sensor_placement.py scripts/run_research_analysis_suite.py scripts/analyze_regional_refinement_v2.py` passed.
- `python -m unittest discover` passed: 21 tests.
- `python -m unittest discover -s tests` passed: 21 tests.
- `python -m pytest -q` passed: 21 tests.

No matplotlib/font cache warnings appeared in the final unittest or pytest verification runs. If a future environment ignores the configured cache directories, those warnings are nonfatal cache-performance warnings, not analysis failures.
