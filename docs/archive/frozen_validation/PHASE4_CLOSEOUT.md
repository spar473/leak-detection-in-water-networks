# Phase 4 Closeout — Graph-Structured Inverse Method

**Protocol:** `docs/GRAPH_STRUCTURED_INVERSE_PROTOCOL.md`  
**Evidence:** `results/next_phase/graph_structured_inverse_v1/`  
**Frozen parent:** `c9320bd6a15d17dca6d21f505f8db74ae90aa6a6`  
**Status:** complete and reviewed

## Scientific question and decision

Can explicit pipe-network topology improve localisation under the validated
grouped evaluation protocol?

The scientific answer is conditional. Graph Positive Ridge improves all-node
one-leak mean distance under clean and scenario-noisy measurements, with seed-
clustered intervals below zero. It does not show a reliable two-leak improvement:
all four primary two-leak space/noise intervals cross zero. It also produces
documented oversmoothing patterns and is slower than closed-form Ridge.

## Completed stages

| Stage | Status |
| --- | --- |
| Mathematical and implementation contract | Complete and preregistered before result inspection |
| Small-graph analytic tests | Complete; 5 passed |
| Full two-leak calibration | Complete; 17,760 aggregate grid rows and 640 frozen selections |
| Untouched two-leak test | Complete; 7,680 rows |
| Derived one-leak calibration | Complete; separate 640-selection hash |
| Untouched one-leak test | Complete; 15,360 rows |
| Paired/seed/pooled synthesis | Complete; 5,760 Graph-versus-Positive-Ridge pairs |
| Publication suite | Complete; six figures in PNG, PDF, and SVG |
| Clean reproduction | Complete; 11 scientific tables equivalent with timing fields excluded |

## Headline quantitative result

Graph Positive Ridge versus Positive Ridge paired mean graph-distance contrasts:

| Leak view | Space | Measurement | Delta hops | 95% seed-cluster interval |
| --- | --- | --- | ---: | ---: |
| One leak | All node | Clean | -0.269 | [-0.497, -0.086] |
| One leak | All node | Scenario noisy | -0.123 | [-0.252, -0.025] |
| One leak | Candidate | Clean | -0.044 | [-0.210, 0.133] |
| One leak | Candidate | Scenario noisy | -0.047 | [-0.143, 0.049] |
| Two leaks | All node | Clean | -0.043 | [-0.180, 0.065] |
| Two leaks | All node | Scenario noisy | -0.040 | [-0.153, 0.056] |
| Two leaks | Candidate | Clean | +0.115 | [-0.015, 0.238] |
| Two leaks | Candidate | Scenario noisy | -0.025 | [-0.102, 0.043] |

Across all 5,760 pairs there are 469 graph wins, 4,925 ties, and 366 graph
losses. There are 183 cases where graph distance worsens while effective support
increases. No selected test solve failed.

## Failed attempts and amendments

Calibration attempt 1 stopped before writing results because the metric helper
received an embedded full-node prediction and restricted-space matrix. Only the
metric matrix embedding was corrected. Test attempt 1 contained correct
coefficients and metrics but a zero Ridge runtime placeholder; it is preserved,
and the final test rerun changes only timing persistence. Neither amendment
changed parameters, thresholds, cases, predictions, or denominators.

## Claim boundary

The supported claim is limited to linear, zero-reference, controlled synthetic
n45–n75 cases inherited from successful Phase 3 generation. The one-leak view is
derived from two-leak scenarios with inherited noise, not a new hydraulic solve.
The phase does not establish n100/n150 performance, nonlinear or pressure-
dependent leakage validity, real elevations, field/SCADA transfer, operational
thresholds, or deployment readiness.

## Reproduction and tests

The complete workflow was rerun under `/tmp/p4p-phase4-reproduction`, including
both full calibration grids, both untouched test views, synthesis, and all six
figures. Eleven scientific tables reproduce within `rtol=1e-12` and
`atol=1e-14`. Runtime fields are environment dependent and explicitly excluded
from scientific equivalence; their presence and magnitude remain audited.

The Phase 4 analytic suite passes 5 tests. The final full-repository test and
lint results are recorded at handoff. The audit is `reproduction_audit.json`.

## Artifact map

- Protocol: `docs/GRAPH_STRUCTURED_INVERSE_PROTOCOL.md`.
- Solver: `scripts/research_pipeline/graph_structured_inverse.py`.
- Runner: `scripts/run_phase4_graph_structured_inverse.py`.
- Synthesis/figures: `scripts/build_phase4_evidence.py`.
- Calibration: `calibration_grid_summary.csv`,
  `calibration_selections.csv`, and the separate one-leak equivalents.
- Test: `test_results.csv` and `one_leak_test_results.csv`.
- Analysis: `controlled_comparison_summary.csv`,
  `paired_graph_comparison.csv`, `seed_level_graph_comparison.csv`, and
  `pooled_graph_comparison.csv`.
- Figures and captions: `figures/` and `FIGURE_GUIDE.md`.

No historical evidence and no file under `data/current/` or `results/current/`
was modified.
