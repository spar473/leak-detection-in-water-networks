# P4P Water Leak Localisation

P4P is a final-year research project for physics-based leak localisation in
water distribution networks. It combines a simplified steady-state hydraulic
model, finite-difference sensitivity matrices, regularised inverse solvers,
nonlinear hydraulic refinement, and controlled benchmark studies.

The repository contains synthetic research evidence, not an operational water
network model. Its demands, sensors, leaks, boundaries, and several pipe
attributes are modelled assumptions. Do not treat the outputs as field-validated
predictions.

**Who did what.** Completed work is tagged with the Auckland UPI of the team
member who did it: `spar473` (Sooyoung Park) and `tpil529` (Tharun Pillay);
shared work carries both. The tags below follow the contribution summary in
`compendium/project-administration/TEAM_AND_CONTRIBUTIONS.md`, the final-report
planning notes, and Git authorship of the files named. The fuller table is in
`compendium/README.md` ("Who did what").

## Research question and claim boundary

The project asks whether sparse pressure/head residuals can localise one or
more synthetic leaks on a water-network graph. It is best understood as an
inverse-problem methodology study with bounded algorithm case studies.

The current evidence supports comparisons between hydraulic solvers,
sensitivity constructions, inverse methods, sensor configurations, candidate
policies, and regularisation choices under controlled synthetic conditions. It
does not establish field accuracy, calibrated leak probabilities, operational
alarm thresholds, SCADA integration, or a deployable exact-node detector.

## How the system works

```text
network and demand assumptions
-> steady-state Hazen-Williams hydraulic solve
-> finite-difference leak-to-sensor sensitivity matrix A
-> synthetic leak vector x and sensor residual y
-> regularised or constrained inverse solver
-> optional graph/nonlinear refinement
-> localisation, coverage, burden, fit, and uncertainty metrics
```

The linearised inverse relation is `y = A @ x + noise`. The problem is usually
underdetermined because there are fewer sensors than candidate leak nodes, and
many columns of `A` are strongly correlated. A small residual therefore does
not by itself mean that the correct leak node was found.

Maintained methods include OLS diagnostics, Ridge, LASSO, Elastic Net, NNLS,
TSVD, Positive Ridge, regional/effective-network refinement, nonlinear
hydraulic reranking, stacked reranking, and Graph Positive Ridge. Primary
evidence uses graph/geographic distance, within-hop success, Top-k support,
exact support/count recovery, ambiguity-family coverage, and inspection
burden. Residual norm and condition diagnostics are supporting measures.

## Quick start

Use CPython 3.12. Install the full test/development environment, then run the
test and lint checks:

```bash
python -m pip install --upgrade pip
python -m pip install -r requirements-external-validation.lock.txt
python -m pip install -r requirements-dev.txt
python -m pytest
python -m ruff check .
```

`requirements.txt` records supported runtime minimums.
`requirements-lock.txt` is the separate CPython 3.12 benchmark-reproduction
lock; do not layer the external-validation lock over it before reproducing
benchmark selections.
`requirements.lock.txt` is a historical environment snapshot retained because
older baseline manifests cite it.

## Primary commands

Print the dependency-ordered baseline command map without writing outputs
(`spar473`):

```bash
python scripts/reproduce_current_baseline.py
```

Run the canonical linear and nonlinear benchmarks (`tpil529`):

```bash
python scripts/run_canonical_benchmark.py
python scripts/run_nonlinear_refinement_benchmark.py
```

Run the current tuning and stacked-reranker studies (`tpil529`):

```bash
python scripts/run_optuna_tuning.py
python scripts/run_stacked_reranker_benchmark.py
```

These commands write to existing default result locations. For a fresh research
run, use the output options documented in `docs/REPRODUCTION.md` and choose a new
named directory rather than overwriting retained evidence.

Additional maintained commands include:

```bash
# Map-backed network generation (spar473)
python scripts/generate_realistic_map_network.py --help

# Cross-network inverse diagnostics (spar473)
python scripts/run_inverse_diagnostics.py --help

# Focused ambiguity, regularisation, and topology analysis (spar473, tpil529)
python scripts/run_research_analysis_suite.py --help

# Frozen Phase 2-4 runners (spar473)
python scripts/run_phase2_numerical_stability.py --help
python scripts/run_phase3_cross_seed_validation.py --help
python scripts/run_phase4_graph_structured_inverse.py --help
```

The exact safe command order, output-directory rules, expected nonzero phase
gate, and phase-specific commands are in `docs/REPRODUCTION.md`.

## Current evidence in brief

- The 2026-09-12 representation follow-up completed E1-E4 with linear nearest
  signature and nonlinear one-sparse estimation. Parent-to-Exact matched the
  Exact-to-Exact baseline across the approved equivalence check; Parent-to-Map
  is the approximation-cost counterfactual. The study has three selected demand
  states, nine candidate locations, 12 sensors, and three noisy replicates.
  It is separate from the locked point-estimation evaluation. Results, scope
  limits, and the excluded environment-mismatch attempt are documented in
  `docs/PROJECT_GUIDE.md` and `docs/REPRODUCTION.md`. (`spar473`)
- Phase 0 showed that calibration-selected graph-primary settings did not
  consistently beat residual-minimum selection on untouched test scenarios.
  (`spar473`)
- Phase 1 found close agreement with EPANET 2.2 under matched simplified
  assumptions, while external sensitivities improved but did not solve
  structural localisation ambiguity. (`spar473`)
- Phase 2 found 18 zero-start failures in the frozen large-network family;
  flow-derived initial heads recovered all 18 without losing a prior success.
  (`spar473`)
- Phase 3 could not support full n45-n150 generalisation because every n100 and
  n150 sensitivity generation failed. Claims are restricted to successful
  n45-n75 families. (`spar473`)
- A separate EPANET closure follow-up completed matched matrices for all 25
  frozen Phase 3 networks. Its unusually strong n150 clean NNLS result is
  reproducible only as an exact-matrix noiseless ceiling and collapses under
  the preregistered fixed linear noise/drift stress. All EPANET solves also
  retained warning code 6 (negative pressures), so completion is only under the
  frozen finite-state/continuity gate. This does not revise the frozen Phase 3
  result; see
  `results/workstreams/epanet_large_network_closure_v2/RESULT_INDEX.md`.
  (`spar473`)
- A later numerical audit invalidated the Phase 4 bounded-solver evidence:
  15,081 of 23,040 reconstructed selected test solves fail the frozen numerical
  contract despite backend-success flags. (`spar473`)
- The numerically verified topology-prior replication passed its 79,450-case
  pre-test validity gate but found two primary test KKT failures and no
  reproducible, practically meaningful graph-prior benefit. The authoritative
  result is under `results/workstreams/numerically_verified_topology_prior_replication_v1/`;
  its required 25-section final report is
  `completion_supplement_v3/FINAL_WORKSTREAM_REPORT.md`. (`spar473`)
- The parallel nonlinear/ML track contains promising synthetic case studies,
  but it remains separate from the frozen Phase 0-4 linear evidence chain.
  (`tpil529`)
- The adaptive staged shortlist, graph-aware inspection zones, time-series
  testing, and Bayesian passive/active follow-up localisation were completed as
  an independently packaged extension; see
  [`extensions/localisation/`](extensions/localisation/) and
  `docs/GRAPH_AWARE_ZONE_RESULTS.md`. (`tpil529`)
- A network-redesign workstream built a 770-node canonical Parent network and
  validated an exact 179-node hydraulic reduction (`2.602e-18 m` equivalence
  error) with no measured localisation cost; the exact-reduced representation
  is recommended for downstream controlled work and a further heuristic
  reduction arm was judged unnecessary. (`spar473`)
- A point-versus-set estimation workstream found that moving from a single
  candidate to a small set materially raises coverage at a rising inspection-
  burden cost; one discussion figure (`dfig01`) currently states two
  different operating points (k=4 and k=10) as "the" headline value with no
  recorded rationale for the split — an open internal-consistency question,
  not a data error. (`spar473`)
- An exploratory post-merge comparison on a packed version of the network-
  redesign network found linear and nonlinear point estimators close on
  exact-location accuracy under noise, with nonlinear inversion recovering
  leak magnitude substantially better; this does not replace the locked
  point-estimation matrix. (`spar473`)

Exact values, intervals, denominators, and caveats are summarised in
`docs/PROJECT_GUIDE.md`. `docs/VALIDATION_CONTRACTS.md` maps each validation to
its byte-preserved protocol and closeout in the documentation archive.

## Repository map

The October 2026 wrap-up combines the research, network, report-figure, and
adaptive-ML branches. The independently packaged localisation implementation
is retained under [`extensions/localisation/`](extensions/localisation/), with
its own environment, tests, and provenance. See
[`docs/BRANCH_CONSOLIDATION_20261017.md`](docs/BRANCH_CONSOLIDATION_20261017.md)
for source commits, conflict decisions, verification, and remaining limitations.

| Path | Purpose | Done by |
| --- | --- | --- |
| `forward-model-refined/` | Network, hydraulic, sensitivity, and measurement code | `spar473`, `tpil529` |
| `inverse-model/` | Inverse solvers, metrics, refinement, experiments, and notebooks | `spar473`, `tpil529` |
| `scripts/` | Maintained entry points plus shared script support such as `network_generator.py` and `project_paths.py`. Per-script attribution is in `compendium/README.md` | `spar473`, `tpil529` |
| `tests/` | Unit, integration, schema, and scientific regression tests | `spar473`, `tpil529` |
| `extensions/localisation/` | Independently packaged compact baseline, Bayesian and active/passive localisation, and L-Town adapter | `tpil529` |
| `canvas-submissions-spar473/` | Canvas submissions of `spar473` (literature review, mid-year report, final report and declaration), the joint poster, the course handbook (reference only), and the final-report figure package `report_figures/` (code, input lock, export QA) | `spar473`; poster `spar473`, `tpil529` |
| `mid-year-report/` | Mid-year report LaTeX source, figures, and exports | `spar473` (report); `spar473`, `tpil529` (joint conference figure series) |
| `compendium/` | Joint research-compendium guide, Canvas compliance map, meeting records, and submission controls | `tpil529` (builder, structure), `spar473` (cleanup, meeting notes) |
| `data/current/` | Active canonical datasets and sensor-density grid | `spar473` |
| `results/current/` | Current benchmark and analysis outputs | `spar473`, `tpil529` |
| `results/representation/` | Representation-study results, audit, and candidate paper figures; see `results/README.md` | `spar473` |
| `results/next_phase/` | Frozen Phase 0-4 evidence packages and retained attempts | `spar473` |
| `results/final/`, `results/additional_report_figures/` | Report figure and report-support packages (`final_report_figures_*`, `report_support_20260928/`). The figure input lock `canvas-submissions-spar473/report_figures/input_lock.json` hashes their contents at these paths | `spar473` |
| `docs/archive/report_development/` | Historical report-development records formerly loose at the repository root, with an index from former to current paths | `spar473` |
| `data/archive/`, `results/archive/` | Historical evidence not used for new claims | `spar473`, `tpil529` |

The repository root intentionally contains no Python source files. Only files
that conventionally or contractually belong at the root remain: this README,
the small agent-discovery file `AGENTS.md`, Git attributes/ignore rules,
`pyproject.toml`, and dependency files whose exact paths are used by CI, frozen
protocols, hashes, or retained result manifests. Detailed maintenance
instructions live in `docs/REPOSITORY_MAINTENANCE.md`. Historical report
working files that used to sit loose at the root now live in
`docs/archive/report_development/`; older provenance records keep their
original root-level path strings, which that folder's index resolves.

Retired working files may be kept in ignored local `archive/` folders beside
their former locations. Previously tracked result evidence remains versioned at
its established paths when those local archive moves are excluded from a
publication.

## Research compendium

The repository is larger than the Canvas 2 GB submission limit. The maintained
builder creates a curated, auditable submission archive without moving or
renaming the frozen evidence paths used by protocols and manifests:

```bash
python scripts/build_research_compendium.py
```

Start with [`compendium/README.md`](compendium/README.md). The build records
every included file and every omission, checks ZIP integrity and size, excludes
Git LFS payloads that cannot fit within Canvas's limit, and produces one joint
team archive. The expected final filename is
`070_tpil529_spar473-Compendium.zip`.

The root dependency files are intentionally not moved. CI and frozen research
records refer to their exact paths, and several phase packages record their
hashes. Detailed phase protocols, closeouts, freeze notes, and result schemas
are versioned under `docs/archive/frozen_validation/`. Maintained runners
resolve those archived authorities directly; frozen result manifests may retain
their original pre-migration path strings as historical provenance.

## Data and evidence policy

- `data/current/` and `results/current/` are the active working references.
- `results/next_phase/` contains frozen Phase 0-4 packages, failed or superseded
  attempts, and reproduction records.
- `previous_generated/` and tracked archive trees are historical evidence, not
  substitutes for current inputs.
- New experiments should write to a new named output directory. Do not
  overwrite current datasets, current results, or a frozen phase package.
- Keep calibration, untouched test, diagnostic/oracle, and deployment-like
  roles explicit. Failed hydraulic cases stay in the denominator.

## Verification and development environment

The maintained interpreter is CPython 3.12. `pyproject.toml` defines pytest,
Ruff, Pyright, and packaging/tool settings. The full maintained test command is:

```bash
python -m pytest
```

CI additionally compiles the maintained source trees and runs a focused clean
Ruff/Pyright regression surface. `python -m ruff check .` is the broader
repository check; legacy style debt outside the focused surface is tracked as
a separate cleanup decision and must not be confused with scientific test
failure.

## Documentation

- `docs/PROJECT_GUIDE.md` — aim, method, evidence-backed conclusions,
  limitations, and next research decisions.
- `docs/REPRODUCTION.md` — environments, canonical inputs, safe commands, and
  artifact locations.
- `docs/RESEARCH_LOG.md` — dated decisions, completed phases, and failed
  approaches.
- `docs/COMPLETE_DOCUMENTATION.md` — intentionally comprehensive long-form
  reference retained alongside the concise guides.
- `docs/FIGURE_GUIDE.md` — optional specialist design and QA standard for new
  discussion, paper, report, and presentation figures; it is not a scientific
  evidence authority.
- `docs/VALIDATION_CONTRACTS.md` — single combined validation overview and map
  to exact archived protocols, closeouts, freezes, and schemas.
- `docs/REPOSITORY_MAINTENANCE.md` — detailed cleanup, Git safety, evidence,
  verification, and future-agent instructions loaded through root `AGENTS.md`.
- `docs/Point-Estimation Model Validation.md` — full validation writeup for the
  `point_estimation_model_validation_v1` workstream (numerical correctness,
  structural identifiability, noise, and linear-versus-nonlinear error
  decomposition); a generated workstream report beside its evidence package,
  not one of the five canonical documents listed above.

The five canonical documents remain the normal reading path. Exact
preregistration sources are archival authorities rather than additional active
guides; generated result reports stay beside their corresponding evidence
packages.

## Main limitations

The completed EPANET follow-up is reported in
[EPANET matched-equation validation](docs/reports/EPANET_MATCHED_EQUATION_VALIDATION_REPORT.md):
under the matched demand-driven contract, code 6 is an artificial zero-head
datum warning, while exact-matrix clean localisation is numerically fragile from
`1e-8 m` observation perturbations.

- All pressure measurements, demands, sensors, and leak labels are synthetic or
  hypothetical.
- Public GIS geometry provides context but is not an operationally calibrated
  water model.
- The hydraulic model omits pumps, valves, tanks, transients, pressure-dependent
  demand/leaks, controls, and multiple fixed-head sources.
- Sensitivity matrices are local linear approximations and may not transfer to
  larger leaks or changed operating states.
- Sensor scarcity and correlated sensitivity columns create unavoidable
  ambiguity; exact-node accuracy should not be treated as the sole result.
- Field pressure and confirmed-leak data are required before operational claims
  are defensible.
