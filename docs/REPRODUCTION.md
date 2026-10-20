# Reproduction Guide

This guide defines the supported environment, canonical inputs, safe command
order, and exact entry points for retained P4P evidence. Commands that write
outputs should use a new named directory unless a task explicitly authorises
refreshing a current or frozen package.

`VALIDATION_CONTRACTS.md` is the single active overview of validation rules and
gates. Exact preregistered protocols, closeouts, freeze notes, and result schemas
are preserved under `archive/frozen_validation/`; maintained runners read those
archived files directly.

## Supported environments

The maintained interpreter series is CPython 3.12. The full test/development
environment uses the external-validation numerical lock so the Phase 1 NNLS
integration test runs under its declared NumPy/SciPy authority:

```bash
python -m pip install --upgrade pip
python -m pip install -r requirements-external-validation.lock.txt
python -m pip install -r requirements-dev.txt
```

Create a separate environment for benchmark reproduction:

```bash
python -m venv <benchmark-environment>
<benchmark-python> -m pip install -r requirements-lock.txt
```

Do not upgrade that benchmark environment with the external-validation lock.
The project has retained evidence that parameter selections can change across
these dependency sets.

Dependency files have distinct roles:

| File | Role |
| --- | --- |
| `requirements.txt` | Supported runtime minimum versions |
| `requirements-lock.txt` | Current CPython 3.12 benchmark-reproduction lock; keep isolated from the full-test environment |
| `requirements-dev.txt` | Pytest, Ruff, and Pyright on top of runtime dependencies |
| `requirements-external-validation.lock.txt` | WNTR/EPANET authority and numerical base for the full test/development environment |
| `requirements.lock.txt` | Historical broad environment snapshot cited by older baseline artifacts; do not refresh in place |

These dependency files intentionally remain at repository root. CI, protocol
snapshots, source hashes, and retained manifests refer to the exact root paths;
moving them into another folder would change the reproduction contract.

The original grouped Phase 0 result package was generated under Python 3.11.
Its independent Python 3.12 audit passes tests but does not reproduce every
parameter-selection result. Keep both packages and their environment labels.

## Verification

Run the complete maintained checks from the repository root:

```bash
python -m pytest
python -m ruff check .
git diff --check
```

The test configuration is declared in `pyproject.toml`; `pytest` is the primary
test runner because the suite includes both unittest classes and pytest-style
functions. CI uses CPython 3.12 with the full-test environment for pytest,
compilation, and its focused Ruff/Pyright regression surface. Run the broader
Ruff command locally before a cleanup commit as required by root `AGENTS.md`
and its authoritative `docs/REPOSITORY_MAINTENANCE.md` guide.

On some local machines the default temp directory (`%TEMP%\pytest-of-<user>`
on Windows) accumulates unreadable sibling entries from prior sandboxed
sessions; pytest then reports dozens of spurious `PermissionError`s while
enumerating it, not real test failures. If a full run reports many more
failures than expected, rerun with an explicit clean temp directory before
assuming a regression:

```bash
python -m pytest --basetemp=<a-fresh-empty-directory>
```

## Canonical inputs

The active fixed-network datasets are:

- `data/current/titahi_bay_gloaming_hill_n45_sensors8/`;
- `data/current/titahi_bay_gloaming_hill_n45_sensors12/`;
- `data/current/titahi_bay_gloaming_hill_n60_sensors12/`.

The active cross-network grid is:

- `data/current/sensor_density_full_scenario_grid_v1/`.

The canonical network is the 45-node, 12-sensor Titahi Bay / Gloaming Hill
folder. Its normal scenario input is `scenario_2leaks/`. Dataset cards and
metadata inside each folder define the generated assumptions.

The Option B network-reduction study is a separate experimental arm:

- `data/network_design/titahi_bay_gloaming_hill/parent/` — canonical parent;
- `data/network_design/titahi_bay_gloaming_hill/map_reduced/` — controlled arm;
- `data/network_design/titahi_bay_gloaming_hill/parent_experiment/` — shared
  experimental roles in parent coordinates.

It is built from the frozen raw-GIS snapshot
`data/previous_generated/map_backed_titahi_bay_20260613/raw_gis/`, which is used
here as an immutable, checksum-verified *source* rather than as a substitute
dataset. That snapshot reproduces every raw/pre-reduction statistic in the
n45/s12 `metadata.json` exactly, but is not a proven byte-exact ancestor of that
dataset's 45-node/12-sensor selection, so the parent's reductions and the
n45/s12 baseline must not be presented as the same lineage.

Do not use `data/previous_generated/` or `data/archive/` as a silent replacement
for a current dataset. Do not overwrite a historical sensitivity matrix when a
fresh computation differs; write a versioned artifact and retain both hashes.

## Safe workflow order

1. Select or generate the network into a new directory.
2. Generate scenarios and record the seed, sensor policy, leak policy, and
   measurement mode.
3. Compute or validate the sensitivity matrix and its metadata hash.
4. Freeze training/calibration/test roles before selection.
5. Run inverse experiments and retain failures in the denominator.
6. Generate diagnostic and presentation outputs beside the result package.
7. Update `PROJECT_GUIDE.md`, `RESEARCH_LOG.md`, and the comprehensive reference
   only after checking the machine-readable artifacts.

## Baseline command map

Print the dependency-ordered current workflow without running write-prone jobs:

```bash
python scripts/reproduce_current_baseline.py
```

The script is dry-run by default. It refuses to write under `data/current/` or
`results/current/` unless one step and `--allow-current-overwrite` are supplied
explicitly.

## Script locations and historical migrations

All active Python files now live in a named source or script directory. The
shared synthetic topology generator and path helper moved without changing
their import names:

| Previous path | Current path | Status |
| --- | --- | --- |
| `network_generator.py` | `scripts/network_generator.py` | Maintained support module and optional CLI |
| `project_paths.py` | `scripts/project_paths.py` | Maintained repository-path helper |

The former root commands `generate_core_dataset.py`,
`compare_lasso_ridge_classification.py`, and `run_sensor_count_sweep.py` belong
to the superseded April controlled-nodal workflow. They are preserved only in
the ignored local `archive/` directory and are not supported reproduction entry
points. Use the current map generator, scenario generator, canonical benchmark,
research analysis suite, and sensor-density benchmark documented below. Frozen
artifacts may still name the historical paths; those strings are provenance and
must not be rewritten in place.

The optional synthetic topology CLI is now:

```bash
python scripts/network_generator.py --type random --nodes 15 --sources 2 --demand-nodes 10 --edges 24 --seed 42
```

## Generate a fresh map-backed dataset

Use a new output directory for any changed assumptions:

```bash
python scripts/generate_realistic_map_network.py \
  --target-nodes 45 \
  --sensor-count 12 \
  --seed 20260606 \
  --population 270 \
  --output-dir <new-data-output> \
  --make-html
```

Generate a two-leak residual scenario:

```bash
python data/real_life_like/generate_scenario_from_real.py \
  --real-folder <new-data-output> \
  --out-dir <new-data-output>/scenario_2leaks \
  --train-samples 150 \
  --test-samples 25 \
  --leak-count 2 \
  --noise-scale 0.001 \
  --sensor-placement network \
  --leak-source candidates \
  --exclude-source \
  --measurement-type residual \
  --epsilon 1e-5 \
  --seed 20260606
```

## Rebuild the canonical parent network

The Option B parent network is a checked-in generated artifact. Rebuild and
verify it with:

```bash
python scripts/network_design/build_parent_network.py --determinism-check
```

It reads only the frozen raw-GIS snapshot
`data/previous_generated/map_backed_titahi_bay_20260613/raw_gis/` (never a live
ArcGIS service), sha256-verifies every layer file against that snapshot's
`PROVENANCE.md`, and rewrites
`data/network_design/titahi_bay_gloaming_hill/parent/` in place. The build is
deterministic: `--determinism-check` performs a second independent build and
asserts byte-identical artefacts and identical `PN####`/`PP####` identities.
`--dry-run` validates without writing.

The snapshot is immutable. Do not modify or overwrite it, and do not point the
builder at `data/current/**/raw_gis/` (which `.gitignore` excludes by design).

Contract tests: `pytest tests/test_canonical_parent_network.py`.

## Rebuild the controlled map_reduced arm

The controlled comparator and the shared parent-coordinate experimental roles
are rebuilt together:

```bash
python scripts/network_design/build_map_reduced_controlled.py --determinism-check
```

Its only graph input is `data/network_design/titahi_bay_gloaming_hill/parent/`,
whose package is re-verified against its own `MANIFEST.json` before anything is
produced. No GIS reconstruction and no live ArcGIS access occur. It writes
`map_reduced/` (controlled network, crosswalks, hydraulic validation) and
`parent_experiment/` (roles in parent coordinates). `--dry-run` validates
without writing.

The reduction and experiment stages call the existing
`generate_realistic_map_network` functions directly, so scientific behaviour is
unchanged. This arm is **not** an attempt to reproduce
`data/current/titahi_bay_gloaming_hill_n45_sensors12/`, which is a separate
historical arm from an uncommitted GIS fetch and must not be treated as this
dataset's parent.

Contract tests: `pytest tests/test_controlled_map_reduced_arm.py`.

## Reproduce the Option B exact, sensitivity, and Phase 8 localisation arms

These commands are the authoritative build order for the remaining controlled
Option B evidence. They write the named generated packages in place. Do not run
them casually over retained evidence: first verify the current manifests and
use a clean worktree or an explicitly authorized regeneration workflow.

```bash
python scripts/network_design/build_exact_reduced.py --determinism-check
pytest tests/test_exact_network_reduction.py
python scripts/network_design/build_sensitivity_validation.py --determinism-check
pytest tests/test_sensitivity_preservation.py
```

Phase 8 is deliberately staged so its preregistration and numerical gates exist
before the full nonlinear run:

```bash
python scripts/network_design/build_localisation_validation.py --stage preregister
pytest tests/test_localisation_validation.py
python scripts/network_design/build_localisation_validation.py --stage gates
python scripts/network_design/build_localisation_validation.py --stage full
python scripts/network_design/build_localisation_validation.py --stage finalize
python scripts/network_design/build_localisation_validation.py --stage determinism-check
```

The full stage checkpoints canonical-parent truth by state and reuses validated
gate states, but remains expensive: the retained run performed 9,072 nonlinear
leak scenarios before inverse estimation. Do not change the preregistration
between stages. `--stage all` is available for a deliberate fresh end-to-end
build, but the explicit sequence above makes the frozen-before-results boundary
auditable.

The Phase 8 output is
`data/network_design/titahi_bay_gloaming_hill/localisation_validation/`.
Verify `MANIFEST.json`, `gate_results.json`, `determinism_check.json`, and
`validation_summary.json` before citing results. The package uses nonlinear
Parent truth and shared noise for all arms; it does not provide the optional
within-arm nonlinear runtime comparison.

Phase 9 closes that runtime gap with a small matched benchmark and then builds
the decision package from frozen evidence. Run the stages in this order so the
criteria exist before timing:

```bash
python scripts/network_design/build_phase9_decision.py criteria
python scripts/network_design/build_phase9_decision.py benchmark --repetitions 3
python scripts/network_design/build_phase9_decision.py finalize
python scripts/network_design/build_phase9_decision.py determinism-check
python scripts/network_design/build_phase9_decision.py manifest
python scripts/network_design/build_phase9_decision.py workstream-closeout
pytest tests/test_phase9_decision.py
```

The benchmark covers the reference/base state and controlled states 195
(minimum demand), 34 (median demand), and 114 (peak demand), using one baseline
plus all nine unique 10%-leak locations. It does not rerun Phase 8 or rebuild a
sensitivity tensor. The output is
`data/network_design/titahi_bay_gloaming_hill/phase9_decision/`. Outcome A is
the generated result: stop at Exact; do not run Phase 10.

`artifact.json` is the canonical portable-report input. Creating `report.html`
also requires Node.js and the Data Analytics report packager. Node.js is not a
declared project dependency and was unavailable for the retained build, so
`REPORT_BUILD_STATUS.json` records the blocker and `README.md` is the readable
report. Do not replace the packager with hand-written HTML.

## Option B verification-first reproduction path

Use this ten-step map when auditing the completed workstream. Verification of
retained manifests and contract tests is normally sufficient; the regeneration
commands above are only for a deliberate clean rebuild. One builder can produce
more than one package, as noted below.

1. Verify the frozen source snapshot without writing:
   `python -c "from scripts.network_design.source_snapshot import verify_snapshot; assert verify_snapshot()['all_files_match_expected']"`.
2. Verify Parent with `pytest tests/test_canonical_parent_network.py`; rebuild
   only when authorised with
   `python scripts/network_design/build_parent_network.py --determinism-check`.
3. Build/verify controlled Map with
   `python scripts/network_design/build_map_reduced_controlled.py --determinism-check`
   and `pytest tests/test_controlled_map_reduced_arm.py`.
4. The same controlled-Map command creates `parent_experiment/`; its manifest
   and role crosswalks are covered by the same contract test.
5. `python scripts/network_design/build_exact_reduced.py --determinism-check`
   creates the retained `parent_hydraulic/` case.
6. The same exact builder creates `exact_reduced/`.
7. The same exact builder creates `hydraulic_comparison/`; verify all three
   outputs with `pytest tests/test_exact_network_reduction.py`.
8. Build/verify sensitivity with
   `python scripts/network_design/build_sensitivity_validation.py --determinism-check`
   and `pytest tests/test_sensitivity_preservation.py`.
9. Run localisation only through the preregister/gates/full/finalize sequence
   shown above, then verify with `pytest tests/test_localisation_validation.py`.
   The retained full stage is expensive and should not be rerun merely to read
   its already-manifested results.
10. Inspect `phase9_decision/decision_summary.json`, verify with
    `pytest tests/test_phase9_decision.py`, and regenerate only the compact
    repository index with
    `python scripts/network_design/build_phase9_decision.py workstream-closeout`.

The final index is
`data/network_design/titahi_bay_gloaming_hill/NETWORK_REDESIGN_MANIFEST.json`;
the companion `NETWORK_REDESIGN_CLOSEOUT.csv` is the report-ready comparison.
A clone with Git LFS materialised contains the frozen GIS, small manifests and
summaries, and the four large Phase 8 arrays needed for full audit. The
`truth_observations_checkpoint.npz` file is a retained frozen restart aid, not a
source of final reported values. Future equivalent checkpoints should remain
local-only unless a frozen manifest explicitly requires them.

## Current benchmark commands

### Solver–placement generalisation pilot (run 2026-08-10)

Do not reuse the rejection-pilot runner to extend its objective sweep. The
solver–placement generalisation pilot defined in
`results/current/solver_placement_generalisation_pilot_v1/PREREGISTRATION.md`
has been run under its frozen protocol on both n45/12 and n60/12.

```bash
python scripts/benchmarks/run_solver_placement_pilot.py
python scripts/benchmarks/write_solver_placement_pilot_report.py
```

The runner verifies `PREREGISTRATION.sha256` before generating any state and
exits without writing anything if the protocol has drifted, so the staged
contract is enforced by the code rather than by convention. It retains only the
current-reference, condition-number, and nearest-competitor placements as primary
arms; D-optimality is a labelled diagnostic, and both coherence objectives are
out of active follow-on work. `tau=1.0` and `prior_variance=0.1` are fixed
constants here, not selections: nothing is tuned inside this study.

The report is regenerated from the run's own CSV/JSON artefacts, so it cannot
drift from the evidence. The practical-effect thresholds remain **unratified**
(`THRESHOLD_RATIFICATION.md`); the estimates and intervals are independent of
that rule, and a threshold change re-applies to the stored contrasts without
re-running the pilot.

Canonical linear benchmark:

```bash
python scripts/run_canonical_benchmark.py
```

Nonlinear hydraulic refinement benchmark:

```bash
python scripts/run_nonlinear_refinement_benchmark.py
```

Optuna tuning and unknown-count evaluation:

```bash
python scripts/run_optuna_tuning.py
```

Stacked reranker:

```bash
python scripts/run_stacked_reranker_benchmark.py
```

Focused research analysis on the canonical scenario:

```bash
python scripts/run_research_analysis_suite.py \
  --network data/current/titahi_bay_gloaming_hill_n45_sensors12/network.json \
  --scenario-dir data/current/titahi_bay_gloaming_hill_n45_sensors12/scenario_2leaks \
  --output-dir <new-research-analysis-output> \
  --seed 42
```

Inverse diagnostics across the three fixed networks:

```bash
python scripts/run_inverse_diagnostics.py \
  --data-root data/current \
  --results-root <new-results-root> \
  --datasets titahi_bay_gloaming_hill_n45_sensors8,titahi_bay_gloaming_hill_n45_sensors12,titahi_bay_gloaming_hill_n60_sensors12 \
  --seed 42 \
  --make-plots
```

Sensor-density grid:

```bash
python scripts/benchmarks/run_sensor_density_full_scenario_grid.py \
  --version <new-grid-version> \
  --seed 20260606
```

## Grouped Phase 0 evaluation

Build the frozen grouped calibration/test evaluation into a new package:

```bash
python scripts/build_evaluation_protocol.py \
  --output-dir <new-evaluation-output>
```

Audit an independent Python 3.12 package without modifying either input:

```bash
python scripts/audit_phase0_py312_reproduction.py \
  --original-dir results/next_phase/evaluation_protocol_20260711 \
  --reproduced-dir <independent-python312-output> \
  --output-dir <new-audit-output>
```

The combined explanation is in `VALIDATION_CONTRACTS.md`. Exact rules, hashes,
split contract, and expected inventory are in
`archive/frozen_validation/EVALUATION_PROTOCOL.md` and
`archive/frozen_validation/EVALUATION_BASELINE_FREEZE.md`.

## Phase 1 external hydraulic validation

Create an isolated environment using
`requirements-external-validation.lock.txt`. Run each gate in order:

```bash
python scripts/validate_external_hydraulics.py \
  --stage micro \
  --output-dir <new-phase1-baseline-output>
python scripts/validate_external_hydraulics.py \
  --stage canonical \
  --output-dir <new-phase1-baseline-output>
python scripts/validate_external_leak_sensitivity.py \
  --stage representative \
  --output-dir <new-phase1-sensitivity-output>
python scripts/validate_external_leak_sensitivity.py \
  --stage full \
  --output-dir <new-phase1-sensitivity-output>
python scripts/validate_external_inverse_localisation.py \
  --output-dir <new-phase1-inverse-output>
python scripts/build_phase1_ambiguity_supplement.py \
  --output-dir <new-phase1-ambiguity-output>
```

The Phase 1D full command is expected to exit nonzero at the retained legacy
cache check while its external-physics checks pass. Do not weaken the threshold
or overwrite the historical cache. See `VALIDATION_CONTRACTS.md`; exact details
remain in `archive/frozen_validation/EXTERNAL_HYDRAULIC_VALIDATION_PROTOCOL.md`
and `archive/frozen_validation/PHASE1_CLOSEOUT.md`.

## Phase 2 numerical stability

Use the isolated external-validation environment plus the project-locked
`requests==2.32.3`. Run into a fresh directory:

```bash
python scripts/run_phase2_numerical_stability.py --stage all --output-dir <new-phase2-output>
python scripts/run_phase2_numerical_stability.py --stage interventions --output-dir <new-phase2-output>
python scripts/run_phase2_numerical_stability.py --stage epanet --output-dir <new-phase2-output>
python scripts/run_phase2_numerical_stability.py --stage epanet-full --output-dir <new-phase2-output>
python scripts/run_phase2_numerical_stability.py --stage finalize --output-dir <new-phase2-output>
```

Audit against the retained authority:

```bash
python scripts/audit_phase2_reproduction.py \
  --authority results/next_phase/hydraulic_numerical_stability_v1 \
  --reproduction <new-phase2-output> \
  --output <new-phase2-audit-json>
```

Preserve zero-start rows as the historical comparator. The combined explanation
is in `VALIDATION_CONTRACTS.md`; the exact intervention contract and closeout are
`archive/frozen_validation/HYDRAULIC_NUMERICAL_STABILITY_PROTOCOL.md` and
`archive/frozen_validation/PHASE2_CLOSEOUT.md`.

## Phase 3 cross-seed generalisation

The stages are separate so selections are written and hashed before test data
are read:

```bash
python scripts/run_phase3_cross_seed_validation.py --stage generate --output-dir <new-phase3-output>
python scripts/run_phase3_cross_seed_validation.py --stage audit-failures --output-dir <new-phase3-output>
python scripts/run_phase3_cross_seed_validation.py --stage calibrate --output-dir <new-phase3-output>
python scripts/run_phase3_cross_seed_validation.py --stage test --output-dir <new-phase3-output>
python scripts/run_phase3_cross_seed_validation.py --stage candidate-calibrate --output-dir <new-phase3-output>
python scripts/run_phase3_cross_seed_validation.py --stage candidate-test --output-dir <new-phase3-output>
python scripts/run_phase3_cross_seed_validation.py --stage ambiguity --output-dir <new-phase3-output>
python scripts/run_phase3_cross_seed_validation.py --stage synthesize --output-dir <new-phase3-output>
python scripts/build_phase3_publication_figures.py --evidence-dir <new-phase3-output> --output-dir <new-phase3-output>/figures
```

Do not substitute failed n100/n150 families, change the epsilon/tolerance, or
relax the generation gate. See `VALIDATION_CONTRACTS.md`; exact details remain
in `archive/frozen_validation/CROSS_SEED_GENERALISATION_PROTOCOL.md` and
`archive/frozen_validation/PHASE3_CLOSEOUT.md`.

## Phase 4 graph-structured inverse method

Phase 4 is retained for historical reconstruction only. Its bounded TRF solver
is numerically invalidated, so these commands do not reproduce authoritative
scientific evidence. They are used only under a new output directory for the
formal invalidated-versus-corrected audit:

```bash
python scripts/run_phase4_graph_structured_inverse.py --stage prepare --output-dir <new-phase4-output>
python scripts/run_phase4_graph_structured_inverse.py --stage calibrate --output-dir <new-phase4-output>
python scripts/run_phase4_graph_structured_inverse.py --stage test --output-dir <new-phase4-output>
python scripts/run_phase4_graph_structured_inverse.py --stage one-leak-calibrate --output-dir <new-phase4-output>
python scripts/run_phase4_graph_structured_inverse.py --stage one-leak-test --output-dir <new-phase4-output>
python scripts/build_phase4_evidence.py --evidence-dir <new-phase4-output>
```

Do not rerun or substitute missing Phase 3 hydraulic families. The combined
status is in `VALIDATION_CONTRACTS.md`. The exact historical contract and
closeout remain in
`archive/frozen_validation/GRAPH_STRUCTURED_INVERSE_PROTOCOL.md` and
`archive/frozen_validation/PHASE4_CLOSEOUT.md`; the evidence package is
`results/next_phase/graph_structured_inverse_v1/`.

## Numerically verified topology-prior research workstream

The authoritative result index is
`results/workstreams/numerically_verified_topology_prior_replication_v1/RESULT_INDEX.md`.
Never rerun into an existing evidence directory. The maintained CPython 3.12
environment and `requirements-external-validation.lock.txt` are authoritative.

Run the frozen numerical gate before calibration:

```bash
python scripts/audit_topology_prior_freeze.py --output-dir <new-freeze-audit-output>
python scripts/run_topology_prior_solver_validation.py --output-dir <new-gate1-output>
```

For a replication copy, the maintained runner reads the authoritative Gate 1
summary and writes to a fresh directory. Keep this order exactly:

```bash
python scripts/run_verified_topology_prior_replication.py --stage prepare --output-dir <new-replication-output>
python scripts/run_verified_topology_prior_replication.py --stage calibrate-two --output-dir <new-replication-output>
python scripts/run_verified_topology_prior_replication.py --stage calibrate-one --output-dir <new-replication-output>
python scripts/run_verified_topology_prior_replication.py --stage test-two --output-dir <new-replication-output>
python scripts/run_verified_topology_prior_replication.py --stage test-one --output-dir <new-replication-output>
```

The frozen primary `test-two` stage writes complete outputs and then exits
nonzero because two of 7,680 solves fail the numerical contract. This is the
expected reproduced finding, not permission to change the solver or rerun the
test. Verify both calibration-validity records and selection hashes before test
access. The combined gate explanation is in `VALIDATION_CONTRACTS.md`; the exact
contract is
`archive/frozen_validation/NUMERICALLY_VERIFIED_TOPOLOGY_PRIOR_REPLICATION_PROTOCOL.md`.

Build summaries and the separate robustness/audit packages only after the
frozen tests are complete:

```bash
python scripts/analyse_verified_topology_prior_replication.py --replication-dir <new-replication-output> --output-dir <new-analysis-output>
python scripts/run_phase4_graph_structured_inverse.py --stage prepare --output-dir <new-invalidated-reconstruction>
python scripts/run_phase4_graph_structured_inverse.py --stage calibrate --output-dir <new-invalidated-reconstruction>
python scripts/run_phase4_graph_structured_inverse.py --stage one-leak-calibrate --output-dir <new-invalidated-reconstruction>
python scripts/run_phase4_graph_structured_inverse.py --stage test --output-dir <new-invalidated-reconstruction>
python scripts/run_phase4_graph_structured_inverse.py --stage one-leak-test --output-dir <new-invalidated-reconstruction>
python scripts/audit_invalidated_vs_corrected_topology_prior.py --invalidated-dir <new-invalidated-reconstruction> --corrected-dir <new-replication-output> --output-dir <new-audit-output>
python scripts/run_topology_prior_sensitivity_robustness.py --output-dir <new-sensitivity-output>
python scripts/build_topology_prior_replication_reports.py --output-dir <new-report-output>
python scripts/build_topology_prior_completion_supplement.py --output-dir <new-completion-output>
```

The report builder defaults to the authoritative package when verifying hashes;
use its default only for repository reconciliation. Alternative sensitivity
matrices remain separate and never replace the primary frozen matrices. The
completion-supplement builder consumes only existing frozen outputs, refuses to
overwrite a prior supplement, and does not rerun calibration, test, hydraulics,
or any solver.

## Representation E1-E4 and saved-result audit (2026-09-12)

This study used CPython **3.12.10**, NumPy **2.5.1**, SciPy **1.18.1**,
pandas **3.0.3**, Matplotlib **3.11.1**, and NetworkX **3.6.1**, matching the
original E2 pilot. This is a separately recorded study environment; do not
assume the repository `.venv` or a different benchmark lock reproduces it.
The manifests record the versions and source hashes actually used. Source edits
after the run, including audit/reporting edits, can make a resume fail its source
hash check; that is expected. Use a fresh named output rather than bypassing it.

The completed result roots are:

- `results/representation/E2_matched_20260912/` (E2; original pilot prefix plus
  the missing trials, all in the pilot environment);
- `results/representation/execution_20260912/comparison/Parent_truth/` (saved
  Parent observations, shared by E3 and E4);
- `results/representation/execution_20260912/comparison/E3/` and `E4/`;
- `results/representation/execution_20260912/metrics/` (full saved-row summaries).

The aborted `E2_extended_20260912/` package is excluded. Its 260 added rows are
also stored separately in `execution_20260912/excluded_extension_rows.csv`.
Do not use the earlier pilot-only Phase-1 tables as the full three-replicate
baseline. `phase2_completion_audit.json` records all three completed CSV hashes.

From PowerShell at repository root, these commands consume saved results only.
Replace each `<fresh-...>` placeholder with a new directory under
`results/representation/`; never point them at retained outputs:

```powershell
$env:PYTHONPATH='scripts;forward-model-refined;inverse-model'
$env:MPLCONFIGDIR="$PWD/.pytest_cache/matplotlib"
$env:MPLBACKEND='Agg'
python -m representation_study.audit_execution --output results/representation/<fresh-audit>
python -m representation_study.summarize_execution --sources results/representation/E2_matched_20260912/case_results.csv results/representation/execution_20260912/comparison/E3/case_results.csv results/representation/execution_20260912/comparison/E4/case_results.csv --output results/representation/<fresh-metrics>
python -m representation_study.build_execution_figures structure --output results/representation/<fresh-structure>
python -m representation_study.build_publication_figures --output results/representation/<fresh-paper-figures>
```

The publication builder writes source tables before plotting, then PDF, SVG,
350-dpi PNG, JSON captions/provenance, and `captions.csv`. It refuses existing
figure outputs. The nine paper candidates complement the original discussion
curves; use `docs/FIGURE_GUIDE.md` for layout selection and manuscript caveats.

For a deliberately authorised **fresh scientific run**, the existing stages are
shown below. These are not audit commands and were not rerun during the blindspot
pass. The toy and precision packages must be siblings of the fresh E2 package:

```powershell
python -m representation_study.cli e1 --output-root results/representation/<fresh-study>
python -m representation_study.cli e2-precision --output-root results/representation/<fresh-study>
python -m representation_study.cli e2 --replicates 1 --workers 24 --output-root results/representation/<fresh-study>
python -m representation_study.cli e2 --replicates 3 --workers 24 --output-root results/representation/<fresh-study>
python -m representation_study.experiments.cross_representation truth --output-root results/representation/<fresh-study>/comparison --e2-output results/representation/<fresh-study>/E2_pilot --workers 24
python -m representation_study.experiments.cross_representation e3 --output-root results/representation/<fresh-study>/comparison --e2-output results/representation/<fresh-study>/E2_pilot --workers 24
python -m representation_study.experiments.cross_representation e4 --output-root results/representation/<fresh-study>/comparison --e2-output results/representation/<fresh-study>/E2_pilot --workers 24
```

The audit repaired the `e2-precision` CLI route to generate the cache in its own
`E2/` package, using the existing precision routine. The previous route read a
required cache before generating one. Routing tests cover fresh output and
failure recording; no tolerance or scientific acceptance criterion changed.
The original extension reused the verified pilot through `run(..., seed_source=...)`;
the fresh commands above deliberately generate an independent full grid.
The E5 hydraulic/rung runner is implemented at
`scripts/representation_study/run_rung_nonlinear_clean.py`; retained clean
full-ladder evidence is under `results/representation/e5_rungs_clean_20260921/`.

The latest retained full-suite execution (2026-09-27, after the
candidate-density relocation path fixes) is 811 passed / 8 failed, recorded in
`results/candidate_density/commit_preparation_20260927/pytest.log`. One of the
eight, `tests/test_representation_results.py::test_manifest_required_provenance_and_segments`,
failed only because Git LFS metadata access was denied inside the sandbox; its
single-test rerun passed (`pytest_manifest_rerun.log`). The earlier 809 passed /
10 failed review run (`results/candidate_density/candidate_density_review_20260926_v2/pytest_full.txt`)
included three relocation-path failures that are now fixed.

**Known failing tests (7, inherited).** These are WNTR/EPANET environment or
retained-evidence availability failures and frozen Phase-2/3 source-hash
mismatches. Do not alter frozen expectations to reconcile them.

- `tests/test_epanet_large_network_closure.py::test_epanet_translation_and_all_junction_matrix_work_on_small_network`
- `tests/test_epanet_large_network_closure.py::test_empty_figure_evidence_is_skipped_and_manifest_names_are_unique`
- `tests/test_epanet_large_network_closure.py::test_figure_builder_uses_saved_values_and_writes_all_paper_formats`
- `tests/test_epanet_large_network_closure_v2.py::test_v1_pilot_values_reproduce_from_retained_evidence`
- `tests/test_epanet_large_network_closure_v2.py::test_independent_reconstruction_retained_rankings_are_present`
- `tests/test_phase2_numerical_stability.py::test_frozen_phase2_sources_match_preregistration`
- `tests/test_phase3_cross_seed_validation.py::test_phase3_sources_and_protocol_are_frozen`

## Candidate-density study and follow-up (2026-09-21 to 2026-09-23)

The environment is the representation study's: CPython 3.12.10, NumPy 2.5.1,
SciPy 1.18.1. Every runner asserts it and refuses to run inside `.venv`.

**Protocols.**
- `docs/CANDIDATE_DENSITY_PREDECLARATION.md` and Addenda 01–02 for the parent
  study.
- `docs/CANDIDATE_DENSITY_FOLLOWUP_PREDECLARATION.md` and Addenda 01–02 for
  the follow-up.

**Relocated result roots.** The dated packages sit under
`results/candidate_density/`; their retained READMEs index each result:
- `results/candidate_density/candidate_density_20260921/`, including the
  figures and post-hoc `08_posthoc_blindspot/`.
- `results/candidate_density/candidate_density_followup_20260923/`.
- `results/candidate_density/candidate_density_wrapup_20260926_completion/`.
- `results/candidate_density/candidate_density_review_20260926_v2/`.
- `results/candidate_density/sensor_count_20260926/`.

From PowerShell at the repository root:

```powershell
$env:PYTHONPATH='scripts;forward-model-refined;inverse-model'
# Read-only over retained Stage 2 records (post-hoc):
python scripts/representation_study/candidate_density/posthoc_blindspot.py
# Follow-up inference (Parent truth, P = 178); each stage checks its gates:
python scripts/representation_study/candidate_density/followup.py design
python scripts/representation_study/candidate_density/followup.py gf1 --workers 22
python scripts/representation_study/candidate_density/followup.py gf1-reeval   # Addendum 2 criterion, from stored records
python scripts/representation_study/candidate_density/followup.py run --workers 22
python scripts/representation_study/candidate_density/followup.py derive
# Follow-up Addendum 1, linear state diversity:
python scripts/representation_study/candidate_density/state_diversity.py --workers 4
```

- **Resume.** `followup.py gf1` and `followup.py run` resume from their
  committed trial rows.
- **Pinned hashes.** The follow-up pins the SHA-256 of its pre-declaration and
  Addendum 1. Editing either document makes every stage refuse to run, which is
  intended: write a new addendum instead.
- **Runtime is not citable.** It was measured under 22-way parallel execution.
- **Tests.** The candidate-density tests need a writable pytest base
  directory. Where the default temp directory is locked, pass
  `--basetemp=<writable dir>`.

## SNR grid large files and report-support package (2026-09-27/28)

**Large files outside Git.** Four SNR payloads of 50 MiB or more are excluded
from Git and are not in Git LFS. A fresh clone therefore cannot repeat the
raw-record audits of the SNR grid; derived tables, figures and verification
reports are committed. The SHA-256 inventory is
`results/candidate_density/commit_preparation_20260927/excluded_large_files.json`.

| Excluded payload | Bytes | SHA-256 |
| --- | ---: | --- |
| `results/candidate_density/snr_detectability_20260926_v2/04_full/trial_bundles.jsonl` | 1,486,518,023 | `153d4cc060ca4a4109ee9422c5e8ebc0ca20ed68eb6ffccb26e4ab6683a110ea` |
| `results/candidate_density/snr_detectability_20260926_v2/05_analysis/candidate_records.csv.gz` | 103,592,275 | `a1376413b0e552f813055349a56f7800ecd23b73a86846b18d18681ca70c4be9` |
| `results/candidate_density/snr_detectability_20260926_v2/05_analysis/candidate_records.jsonl` | 1,510,986,415 | `168102862723bb1133b4ca662fb31f42061a51fc982c219742a220932cb753ab` |
| `results/candidate_density/snr_detectability_20260926_v2/05_analysis/raw_random177.csv.gz` | 65,148,765 | `9474b6333f312cec3c1083bc35187b6a73cf815a5f13bd5443531f635f9ab337` |

**Storage decision (D13, 2026-09-29): local storage with a verified backup and
a committed regeneration method.** The payloads stay at the paths above and out
of Git and Git LFS. Roles differ:

- `04_full/trial_bundles.jsonl` is primary inference output. It can be
  recovered only from a copy, or by rerunning the approved full-stage inference
  (`continue_snr.ps1`; the retained run spanned about a day of wall time).
  Keep at least one second copy.
- The three `05_analysis` payloads are derived from the trial journals by the
  unchanged `snr_derive.py` and can be regenerated. Gzip headers store a
  timestamp and filename, so a faithful regenerated `.csv.gz` matches in content
  but not in raw bytes; its check uses the SHA-256 of the decompressed stream.

`scripts/representation_study/candidate_density/snr_large_files.py` implements
the method (read-only unless stated):

```powershell
$env:PYTHONPATH='scripts;forward-model-refined;inverse-model'
$tool = 'scripts/representation_study/candidate_density/snr_large_files.py'
python $tool verify                  # hash-check the four payloads in place
python $tool pin                     # once: write results/candidate_density/snr_large_files_register.json
python $tool backup --dest <second location outside the repository>
python $tool verify --root <second location>
python $tool regenerate              # rebuild the derived payloads in .tmp/ and compare
python $tool regenerate --restore    # also move regenerated payloads into missing paths
```

- `pin` writes the register once, adding the decompressed-content SHA-256 of
  each `.csv.gz`. Run it while the originals are byte-exact, then commit the
  register (a small JSON file).
- `backup` refuses to overwrite a different file at the destination and
  re-hashes every copy.
- `regenerate` needs the three trial journals to match the input hashes in
  `05_analysis/manifest.json`. It runs `snr_derive.py` in a new scratch
  package under `.tmp/` (Git-ignored) and compares every regenerated output
  with that manifest's `output_sha256`. `--restore` fills only empty paths and
  never touches the primary journal. The original derivation took about six
  minutes (2026-09-27). Use the representation-study interpreter (CPython
  3.12.10, NumPy 2.5.1, SciPy 1.18.1); the command prints a note when the
  environment differs.

Options not adopted: adding the payloads to Git LFS (about 3.2 GB against the
10 GiB storage and 10 GiB monthly bandwidth included with personal GitHub
accounts, which the repository's existing LFS objects already use), and a DVC
remote (a new tool for four files). A public DOI deposit (Zenodo or the
University of Auckland's institutional Figshare) remains open if the work is
published; the register and inventory are the file list for it.

**Report-support package.** `results/additional_report_figures/report_support_20260928/` contains
post-hoc descriptive tables and report figures built from stored rows only (no
solve, inference, refit or rerun), with input and output SHA-256 values in its
`manifest.json`. Regenerate it into a fresh directory; both scripts refuse to
overwrite existing outputs:

```bash
python scripts/representation_study/candidate_density/report_support.py --out <new-directory>
python scripts/representation_study/candidate_density/report_support_figures.py --out <new-directory>
python scripts/representation_study/candidate_density/report_paper_figures.py --out <new-directory>
```

The third command writes the final paper figure suite to `figures/paper/`
(`figNN` / `sfigNN`); see `docs/FIGURE_GUIDE.md`.

The scripts pin CPython 3.12.10, NumPy 2.5.1 and SciPy 1.18.1 and refuse to run
inside `.venv`. The retained package was built on Linux with those pinned
versions (approved deviation from the Windows representation-study interpreter,
2026-09-28); the manifest records the platform. They also reproduce the stored
`accuracy_by_snr.csv` bin values and CIs exactly as a bootstrap check.

## Artifact and schema rules (all workstreams)

- Every new result package should record dataset, model, measurement mode,
  evidence class, seed, role, selection method, and source pointers where they
  apply.
- Keep oracle/diagnostic rows visibly non-deployable.
- Persist failed cases and convergence denominators.
- Record network, sensitivity, protocol, and selection hashes when a phase
  contract requires them.
- Use `FIGURE_GUIDE.md` for the shared discussion, paper, and presentation
  design/QA standard. Keep each result-specific figure guide and manifest beside
  the corresponding machine-readable artifacts.
- Use `VALIDATION_CONTRACTS.md` for the schema overview and
  `archive/frozen_validation/RESULT_SCHEMAS.md` for exact CSV/JSON fields.

## Common mistakes

- Comparing clean rows with scenario-noisy rows.
- Selecting a parameter using test leak labels.
- Reporting residual norm as localisation success.
- Treating diagnostic/oracle placement as deployable evidence.
- Omitting failed hydraulic cases from denominators.
- Including source node `0` in generated sensors or leak candidates.
- Overwriting `data/current/`, `results/current/`, or a frozen phase package.
- Treating synthetic bootstrap intervals as field confidence intervals.

## Closed EPANET matched-equation evidence

Read and verify the completed evidence without rerunning hydraulics:

```bash
python -m pytest tests/test_epanet_large_network_closure.py tests/test_epanet_large_network_closure_v2.py tests/test_epanet_datum_and_fragility_validation.py
python -m scripts.epanet_datum_and_fragility_validation --postprocess
```

The second command validates and refreshes retained datum/fragility exports;
it is not a new scientific experiment. The concise closeout is
`docs/reports/EPANET_MATCHED_EQUATION_VALIDATION_REPORT.md`.
