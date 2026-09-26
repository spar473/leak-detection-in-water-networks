# Validation Contracts

This is the single active guide to the project's frozen evaluation protocols,
phase closeouts, numerical gates, and result schemas. It is written for normal
reading; the exact preregistered source documents are preserved byte-for-byte
under `archive/frozen_validation/` and remain the authority when an exact
threshold, hash, denominator, or historical decision is required.

The canonical reading path remains:

1. `../README.md`
2. `PROJECT_GUIDE.md`
3. `REPRODUCTION.md`
4. `RESEARCH_LOG.md`
5. `COMPLETE_DOCUMENTATION.md`

Read this document only when checking why a validation gate passed or failed,
which evidence can support a claim, or where an exact frozen contract is kept.

## Rules shared by every validation

- Freeze calibration and untouched-test roles before parameter selection.
- Keep alternate views of the same scenario in the same split.
- Never select a method, candidate rule, or regularisation value using test
  labels.
- Keep clean, scenario-noisy, oracle-diagnostic, and deployable-style evidence
  visibly separate.
- Retain failed hydraulic and inverse solves in the declared denominator.
- Do not replace failed large networks with easier networks or new seeds.
- Report localisation, support coverage, and inspection burden before using
  residual norm as supporting evidence.
- Preserve frozen inputs and outputs. Reproductions write to a new named
  directory and never overwrite an evidence package.

## Combined validation sequence

| Validation | Question | Frozen decision rule | Current outcome |
| --- | --- | --- | --- |
| Grouped Phase 0 evaluation | Do calibration-selected parameter and candidate policies transfer to untouched scenarios? | Use 13 calibration and 12 test scenarios per dataset, group all views of one scenario, and persist selections before test access. | Graph-primary selection did not consistently beat residual-minimum selection; the independent Python 3.12 audit changed 179 of 864 selections, so it remains a separate environment audit. |
| Phase 1 external hydraulics | Does the simplified local solver agree with EPANET 2.2 under matched assumptions, and do external sensitivities change localisation? | Pass equation/sign checks before canonical and sensitivity checks; retain the expected legacy-cache mismatch rather than weakening its threshold. | Matched hydraulic and fresh-sensitivity checks passed. EPANET sensitivities improved all-node NNLS Top-1 but did not remove structural ambiguity. |
| Phase 2 numerical stability | Where does zero-start hydraulic convergence fail, and which declared intervention recovers failures? | Run all 77 cases without retries, retain every failure, and compare named interventions without silently replacing the historical comparator. | Zero-start failed 18 cases; flow-derived initial heads recovered all 18 without losing a prior success. It remains a labelled intervention. |
| Phase 3 cross-seed generalisation | Do conclusions transfer across independent generated networks and sizes? | Freeze five seeds and all 25 planned networks; failed sensitivity generations remain in the denominator and block full-family claims. | All n100 and n150 sensitivity generations failed. Evidence is restricted to successful n45-n75 families and does not support full-family generalisation. |
| Historical Phase 4 graph comparison | Does Graph Positive Ridge improve on matched baselines? | Compare on the frozen successful Phase 3 subset with calibration/test separation. | The original bounded-solver result is numerically invalidated and is retained only as historical provenance. |
| Numerically verified topology-prior replication | Does the graph prior provide a reproducible and practically meaningful improvement after independent numerical validation? | Gate 1 validates solvers before calibration/test; Gate 2 checks experimental integrity; Gate 3 requires the preregistered practical benefit across spaces, modes, and seeds. | Gate 1 passed 79,450 pre-test cases. Two primary test KKT failures were retained. Gate 2 passed, Gate 3 failed: **No Defensible Graph-Prior Benefit**. |

## How the three topology-prior gates fit together

```text
Gate 1: Are the numerical solvers independently valid?
  -> yes: 79,450 / 79,450 pre-test cases passed

Gate 2: Was the frozen experiment conducted without test-informed repair?
  -> yes: selections and hashes were frozen; two test failures were retained

Gate 3: Did Graph Positive Ridge meet the practical benefit contract?
  -> no: the only positive matched-distance effect was below the threshold

Final decision
  -> No Defensible Graph-Prior Benefit
```

Gate 1 does not mean every later test solve must pass. It means the declared
solver implementation passed the pre-test validation surface. The two failures
seen only after opening the primary test partition were therefore kept as test
findings rather than used to tune or rerun the experiment.

## S2 branch workstreams

`s2-research-final`'s network-redesign, point-vs-set estimation, and
point-estimation-model-validation workstreams — plus the final packed-network
nonlinear-versus-linear comparison that combines the first and third without
altering either's evidence — are not part of the frozen Phase 0-4 /
topology-prior protocol system above — none has a corresponding file under
`archive/frozen_validation/`, and they are governed instead by their own
retained pre-registration and manifest artifacts plus the branch-level rules
in `docs/S2_RESEARCH_SCOPE.md` (fixed test partitions, predeclared metrics,
no silent retuning). Network-redesign is the one workstream here with a
formally staged gate structure comparable in spirit to the topology-prior
gates above: its `PREREGISTRATION.json`, `DECISION_CRITERIA.json`, and
`gate_results.json` were fixed before its Phase-9 benchmark ran
(`data/network_design/titahi_bay_gloaming_hill/`). Point-vs-set estimation is
evaluation-only per `S2_RESEARCH_SCOPE.md` rather than gate-structured; the
packed-network comparison is explicitly exploratory (see its own
"Interpretation boundary" in `results/final/nonlinear_vs_linear_packed_network/README.md`)
and has no gate or pre-registration of its own beyond that. Current outcomes
for all three except point-estimation-model-validation are summarised in
`PROJECT_GUIDE.md`'s "Current evidence-backed conclusions"; that document's
point-estimation-model-validation section will be added once written (held
pending the `phase6_merge` delta
question — see `docs/RESEARCH_LOG.md`).

## Representation study: execution status, not an amendment

The separate authority is `docs/STAGE1_PREDECLARATION.md`, SHA-256
`b4ce5b62caeec3d533a26bc8e4242400bc2d3c8f8ae6acce9d9c646c606ac88d`.
Its bytes and criteria remain unchanged. On 2026-09-12 the user approved the
`e3_equivalence` and `resume_environment_changed` implementations. E1-E4 are
complete; `results/representation/execution_20260912/phase2_completion_audit.json`
records the arm inventories and hashes. E3 passes at R=1 and R=3; Map recovery
is a descriptive outcome, not an E2-style noiseless acceptance gate.

The execution brief's structural staircase does not fulfil predeclared E5's
hydraulic identity and intermediate-rung localisation experiments. E5 remains
unexecuted. Signature-family accuracy and Top-5 are explicitly post-hoc and do
not amend the predeclaration's metric list. No locked partition was rerun.

**Update 2026-09-16 — E5 Stage 1 executed; the paragraph above is superseded on
the execution-status point only.** Predeclared E5 ran on 2026-09-15/16; evidence
is in `results/representation/e5_20260915/`. The predeclaration's bytes are
still unchanged and its SHA-256 is still the value recorded above; E5 was
executed against it, not amended. Where E5's text is silent, four interpretation
decisions were taken and are recorded separately in
`docs/archive/E5_INTERPRETATION_NOTE.md` (written 2026-09-16, after execution,
and not presented as pre-registered). The historical execution record is
`docs/archive/E5_CLOSEOUT.md`.

Gate status. The predeclared forward-map identity gate — sensor ΔH for all 108
cases matching `k = 610` within 1e-9 m at verification tolerance — **passed at
all six rungs**, worst case 4.163e-17 m against the 1e-9 m threshold, over
7,776 comparisons (6 rungs × 108 cases × 12 sensors). The aggregation applied
is the strictest available reading, max over all 1,296 values per rung, since
the predeclaration does not specify one; it is decision 1 of the interpretation
note and is recorded in the gate artifact itself. The k=0 value,
`4.163336342344337e-17 m`, is bit-identical to the `maximum_clean_error_m`
already recorded by the approved `e3_equivalence` gate, computed there by a
different implementation. No new gate was introduced, no threshold was
relaxed, and no locked partition was rerun. Per-rung structural assertions
(candidates, sensors and source alive; 770-row crosswalk without duplicates)
passed at every rung and are recorded in each `rungs/k<k>/rung_manifest.json`.

**Historical status at 2026-09-16:** Stage 1 (A–G) had executed, the
magnitude-error reporting item was resolved without redefining the unconditional
headline metric, and the one-time sequential k=0 re-measurement was classified
`NOT_CLEAN`. At that date the remaining tractability item meant E5 was not yet
closed. The remaining diagnostics and runtime question were superseded by the
2026-09-21 full-ladder closeout below.

**Historical E5 closeout update (2026-09-16; superseded 2026-09-21).** The
2026-09-16 closeout retained `NOT_CLEAN` for a prior parent-scale measurement
and did not establish a clean parent-scale runtime. Its evidence remains at
`results/representation/e5_closeout_20260916/`, but that runtime status was
superseded by the uncapped sequential full-ladder run.

**Current E5 runtime authority (2026-09-21).** The retained nonlinear one-sparse
per-trial full-ladder protocol completed 9/9 clean and correct trials at each
of six rungs (54/54 overall). Mean time was 9.77 s at 179 nodes and 1,366.01 s
at 770 nodes, a 140x Parent/179-node nonlinear per-trial ratio. Separately, the
sequential full linear sweep pipeline measured 450.1 s at 770 nodes and 5.0 s
at 179 nodes, a 90.7x full-pipeline ratio over 1,728 scored trials per rung.
These are distinct workloads. Evidence and per-trial records:
`results/representation/e5_rungs_clean_20260921/`; linear timing authority:
`results/representation/e5_rerun_noisebank_20260916/`.

## Exact archived authorities

These files were moved on 2026-07-19 without changing their contents:

| Archived file | Exact role |
| --- | --- |
| `archive/frozen_validation/EVALUATION_PROTOCOL.md` | Grouped calibration/test, selection, candidate-policy, and evidence-role contract |
| `archive/frozen_validation/EVALUATION_BASELINE_FREEZE.md` | Phase 0 environment, test, artifact, and source freeze |
| `archive/frozen_validation/EXTERNAL_HYDRAULIC_VALIDATION_PROTOCOL.md` | Phase 1 EPANET translation, equation, sensitivity, inverse, and tolerance contract |
| `archive/frozen_validation/HYDRAULIC_NUMERICAL_STABILITY_PROTOCOL.md` | Phase 2 case family, solver, intervention, and acceptance contract |
| `archive/frozen_validation/CROSS_SEED_GENERALISATION_PROTOCOL.md` | Phase 3 seeds, sizes, split order, failure gate, and transfer contract |
| `archive/frozen_validation/GRAPH_STRUCTURED_INVERSE_PROTOCOL.md` | Historical Phase 4 objective, grid, comparison, and reporting contract |
| `archive/frozen_validation/NUMERICALLY_VERIFIED_TOPOLOGY_PRIOR_REPLICATION_PROTOCOL.md` | Corrected solver-validation, replication, sensitivity, and decision-gate contract |
| `archive/frozen_validation/PHASE1_CLOSEOUT.md` | Exact Phase 1 outcomes and artifact map |
| `archive/frozen_validation/PHASE2_CLOSEOUT.md` | Exact Phase 2 outcomes, failures, interventions, and artifact map |
| `archive/frozen_validation/PHASE3_CLOSEOUT.md` | Exact Phase 3 denominators, scope boundary, and artifact map |
| `archive/frozen_validation/PHASE4_CLOSEOUT.md` | Historical Phase 4 claim and correction history; now numerically invalidated |
| `archive/frozen_validation/RESULT_SCHEMAS.md` | Detailed CSV/JSON field definitions and machine-readable output contracts |

## Path migration and historical references

Maintained phase runners now read the exact protocol bytes from
`docs/archive/frozen_validation/`. Historical result manifests and generated
reports are frozen evidence and may still name the former paths directly under
`docs/`. Those recorded strings describe the repository layout at the time of
the run and must not be rewritten in place.

Resolve a historical reference such as
`docs/CROSS_SEED_GENERALISATION_PROTOCOL.md` by inserting
`archive/frozen_validation/` after `docs/`. The filename itself is unchanged.

Previously tracked result evidence remains at its established versioned paths.
Local result-archive moves are not part of this publication and must not be
represented as remote evidence locations. If a scientific protocol is amended
in future, create a new versioned protocol and record the relationship in
`RESEARCH_LOG.md` rather than changing an archived authority.

## Where to read next

- Current results and interpretation: `PROJECT_GUIDE.md`.
- Exact supported commands and expected nonzero exits: `REPRODUCTION.md`.
- Chronology, failed attempts, and decisions: `RESEARCH_LOG.md`.
- Long-form implementation history: `COMPLETE_DOCUMENTATION.md`.
- Generated numerical reports: beside the corresponding package under
  `results/`.
