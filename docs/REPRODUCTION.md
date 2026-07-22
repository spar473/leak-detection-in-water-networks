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
| `generate_core_dataset.py` | `scripts/generate_core_dataset.py` | Maintained controlled nodal regression-data generator |
| `compare_lasso_ridge_classification.py` | `scripts/compare_lasso_ridge_classification.py` | Maintained scenario-level OLS/LASSO/Ridge comparison |
| `run_sensor_count_sweep.py` | `scripts/benchmarks/run_sensor_count_sweep.py` | Maintained controlled sensor-count regression sweep |
| `analyze_sensitivity_correlation.py` | `scripts/diagnostics/analyze_sensitivity_correlation.py` | Maintained correlation, rank, and effective-rank diagnostic |
| `plot_lambda_sweep.py` | `scripts/visual_reports/plot_lambda_sweep.py` | Maintained lambda/L-curve report builder |

These restored commands preserve the defensible parts of the controlled-nodal
workflow without restoring Python files at repository root. Frozen artifacts
may still name historical root or archive paths; those strings are provenance
and must not be rewritten in place.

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

## Current benchmark commands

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

## Defensible inverse regression workflows

Run the controlled nodal workflow into fresh data and result directories:

```bash
python scripts/run_defensible_inverse_workflow.py \
  --nodes 40 \
  --sensor-count 10 \
  --leak-count 1 \
  --noise-scale 0.001 \
  --data-root <new-controlled-data-output> \
  --results-root <new-controlled-results-output>
```

This workflow uses random non-source junction sensors, reports an unconstrained
OLS baseline beside validation-selected LASSO and Ridge, selects candidate
refinement on validation scenarios, and writes lambda/L-curve plus sensitivity
rank and correlation diagnostics. It is a controlled synthetic regression
surface, not a replacement for the frozen Phase 0-4 evidence.

Run the multi-network identifiability sweep into a fresh directory:

```bash
python scripts/benchmarks/run_rank_sweep_40node_networks.py \
  --networks 20 \
  --nodes 40 \
  --sensor-counts 5,10,20,39 \
  --sensor-preprocess demean \
  --output-dir <new-rank-sweep-output>
```

The sweep reports hard rank, candidate-space nullity, entropy/stable/
participation effective ranks, energy ranks, nonzero-spectrum condition number,
and sensitivity-column correlation. Use
`scripts/benchmarks/run_sensor_count_sweep.py` for the corresponding controlled
localisation sweep. Use
`scripts/diagnostics/analyze_ridge_lasso_correlation_hypothesis.py` only on a
saved controlled result package; its historical values are diagnostic case
studies rather than a frozen generalisation claim.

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

## Artifact and schema rules

- Every new result package should record dataset, model, measurement mode,
  evidence class, seed, role, selection method, and source pointers where they
  apply.
- Keep oracle/diagnostic rows visibly non-deployable.
- Persist failed cases and convergence denominators.
- Record network, sensitivity, protocol, and selection hashes when a phase
  contract requires them.
- Keep result reports and figure guides beside the corresponding machine-
  readable artifacts.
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
