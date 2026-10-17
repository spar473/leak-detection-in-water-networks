# Branch consolidation: 17 October 2026

This wrap-up brings the existing P4P research, report figures, adaptive ML,
compact baseline, and localisation extensions together for `main`.
It introduces no new research experiments or numerical results. Verification
runs unit/integration tests and the deterministic compact baseline example.
The original working checkout stays on `report-figures-final`; integration is
prepared in an isolated checkout on the same feature branch.

## Sources and decisions

One configured repository was found: `https://github.com/tpil529/P4P.git`.
All configured remote branches and tags were fetched before the inventory.
The user confirmed that the requested additional names were branches of this
repository. No separate external repository was supplied.

| Branch | Fetched source commit | Integration decision |
| --- | --- | --- |
| `main` | `9e19028bda32a1525c65198eb9ce88fc4ac47b5e` | Already an ancestor of report-figures-final; retain without replaying or reverting newer work. |
| `report-figures-final` | `7eacf2660a4415d3f71a40d6248b9df0fff7b93a` | Integration base: latest report figures and combined research history; 61 commits beyond old main. |
| `Regression` | `4ec64efd448cf2cda3203860982beb83da7de139` | Already an ancestor of report-figures-final; retain without replaying or reverting newer work. |
| `Cleaned` | `bd946c7210f1f05fecf6912ee7676829a2181da6` | Already an ancestor of report-figures-final; retain without replaying or reverting newer work. |
| `integration/final-project-baseline` | `9e19028bda32a1525c65198eb9ce88fc4ac47b5e` | Already an ancestor of report-figures-final; retain without replaying or reverting newer work. |
| `kevin-test` | `4eee323bb803856b74a566ca4b61c17a17692128` | Research commits already present; preserve its remaining historical branch audit in the dated documentation archive. |
| `codex/adaptive-ml-pipeline-v2` | `7ffe99591c3840e1c0f8e7dcfc22cb884753f0ab` | Merge adaptive shortlist, graph-aware zones, robustness code/tests and retained results; archive superseded branch prose. |
| `s2-research` | `1ed38774d787ca3d8dae0c782cf425f4ac7cf80e` | Already an ancestor of report-figures-final; retain without replaying or reverting newer work. |
| `s2-research-network` | `1c665a9cbb8aabefae0d884ec314c9f81924f917` | Already an ancestor of report-figures-final; retain without replaying or reverting newer work. |
| `s2-research-final` | `33bde9dfb0c29ff4643a482b08c5eecc50884d73` | Already an ancestor of report-figures-final; retain without replaying or reverting newer work. |
| `baseline-forward-lasso-ridge` | `869c4160fc235480b96c240428245d7164b23a1e` | Ancestor of localisation-extensions; preserved through its complete history and latest tree. |
| `localisation-extensions` | `cb99a8486efd2707191a4d356ff3f7ad0e5aa044` | Complete source tree imported unchanged under extensions/localisation/; independent environment and CI job. |

`origin/copilot/point-and-set-estimation` also points to old `main` at
`9e19028`. The local `phase8-pre-integrity-rewrite` branch is a superseded
pre-integrity backup; the corrected Phase 8 commits are already included via
`s2-research-network`. That backup, all source branches, and both local GitHub
Desktop stashes remain available. No branch, stash, dataset, or result is
deleted or rewritten by the wrap-up.

## Conflict resolution and source preservation

- Keep the current root README and current canonical guides. Archive the exact
  adaptive branch README, experiment log, and old current-status document under
  `docs/archive/branch_wrapup_20261017/`. These retain dated historical claims;
  they do not supersede current corrections or scientific authorities.
- Keep the current shared pytest import setup while adding the incoming
  `COUNT_MODEL_NAMES` import and incoming test cases. Adapt one incoming fixture
  import to `tests.test_stacked_reranker`. No numerical assertion, tolerance,
  frozen expectation, or recorded research result is adjusted.
- Merge the adaptive shortlist, staged refiner, count-model and graph-aware zone
  implementations and their tests. Retain 96 incoming result files at their
  original paths with exactly the source Git blobs and file modes.
- Import the unrelated-history `localisation-extensions` tree under
  `extensions/localisation/`, preserving all 79 source files and modes exactly.
  Its compact network, dependencies, tests, agent instructions, provenance, and
  claim boundaries remain separate. Its root configuration does not replace
  the main research environment. A separate root CI job validates it.
- All 6,305 pre-existing tracked paths under `data/`, `results/`,
  `docs/archive/frozen_validation/`, and `report_figures/` retain their original
  Git blobs and modes. All four archived source documents also match exactly.
  These checks compare Git objects; they do not certify every historical file's
  pre-existing line-ending policy or numerical validity.

The revised report folder `ENGSCI700-Final-Report-revised-2026-10-16/` and
the pre-existing pytest scratch under the Pass 02A release are untracked local
work and are excluded. The four deliberately unversioned large SNR payloads
remain local under the existing D13 storage contract. No report build,
pagination, manuscript integration, or scientific freeze certification is made.

## Verification

Python: local project CPython 3.12.10 environment, NumPy 2.0.0, SciPy 1.14.0,
scikit-learn 1.5.1, pytest 8.0.2, and Ruff 0.15.20. This is not the pinned
representation-study numerical environment. The compact subproject additionally
uses Autograd 1.9.1 installed into an isolated temporary dependency directory;
the project environment and dependency locks are unchanged.

| Check | Result |
| --- | --- |
| Adaptive/zone/robustness/refiner/count-model/shortlist tests | 24 passed |
| Existing CI focused Ruff surface | Passed |
| Existing CI focused Pyright surface | 0 errors, 0 warnings |
| Compile maintained trees and compact source/examples | Passed |
| Full candidate research pytest | 845 passed, 18 failed, 13 setup errors, 1 skipped |
| Candidate failure comparison against pre-merge source | All 31 failing/error test IDs reproduce; zero candidate-only failures |
| Full original working-checkout research pytest | 853 passed, 6 failed |
| Full Ruff, original and candidate | Same 623 inherited findings across 79 files |
| Compact subproject Ruff and deterministic baseline example | Passed |
| Compact subproject full pytest | 141 passed, 14 warnings in 590.80 s |
| Protected Git blobs, imported results, archived docs, compact subtree | All match; zero mismatches |
| Wrap-up whitespace diff against `7eacf26` | Passed |

The working checkout has ignored/local retained files and byte representations
that differ from a fresh Git checkout. The candidate's additional pre-existing
failures involve missing report-support and point/set evidence, and retained
noise-metadata hash differences. These also reproduce with the original source
code in the isolated checkout. The original working checkout's six failures are
the required NumPy environment pin, two missing historical EPANET v1 evidence
files, an NNLS iteration failure, and two frozen Phase 2/3 source-hash contracts.
They are reported as failures, without modifying their expected values.

No clean full-suite or repository-wide lint claim is made. Addressing the
pre-existing evidence distribution, numerical environment, frozen-source
contracts, or NNLS iteration policy requires a separate research decision.
The full comparison against old `main` also reports inherited whitespace in
historical Markdown, extracted text, patches, and PDF artifacts treated as text.
The wrap-up introduces none of these findings; retained evidence is not changed
to suppress them.

## Local verification receipts

Detailed logs and JSON receipts are retained outside the versioned source tree,
under the original checkout's `.tmp/`, with the prefix `wrapup-` and date
`20261017`. They include the full candidate and original-checkout pytest logs,
the pre-merge failure comparison, original/candidate Ruff JSON, preservation
checks, and compact-subproject pytest logs. These are machine-specific
verification receipts, not additional research evidence.
