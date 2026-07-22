# EPANET matched-equation validation report

## 1. Executive summary

EPANET closed the frozen Phase 3 large-network sensitivity-generation gap under
a deliberately matched hydraulic contract. The v2 study completed all 25
networks (five seeds at n45, n60, n75, n100, and n150) and all 2,125 declared
finite-difference columns. The later datum validation established that the
universal EPANET warning code 6 was caused by the artificial zero-head datum:
positive source-head shifts cleared every warning without materially changing
flows, source-referenced heads, or sensitivities. Exact-matrix clean NNLS was
strong, especially at n150, but the numerical-observation perturbation stress
showed a sharp stability boundary at `1e-8 m`. These clean results are therefore
an `exact_matrix_noiseless_identifiability_ceiling`, not robust or operational
localisation performance.

| Study | Network scope | Hydraulic engines | Main diagnostic | Primary result | Evidence boundary |
| --- | --- | --- | --- | --- | --- |
| v1 pilot | selected n45/n100/n150 | local zero-start, local flow-initialised, EPANET | matrix completion and common-success comparison | EPANET completed selected large matrices where local paths were partial | pilot only |
| v2 | 25 frozen networks, 80 sensor designs | matched EPANET | all-column completion and inverse diagnostics | 25/25 matrices, 2,125/2,125 columns | exact-matrix synthetic evidence |
| Datum/fragility | same family | matched EPANET | datum invariance and perturbation curve | code 6 clears under a constant datum shift; Top-1 declines at `1e-8 m` | numerical stress, not instrument realism |

## 2. Why EPANET was introduced

The frozen Phase 3 local hydraulic solver could not generate complete n100 or
n150 sensitivity families. EPANET 2.2 through WNTR was introduced as an
external engine while preserving the frozen topology, demands, pipes,
candidates, sensor configurations, and `1e-5 m3/s` perturbation. It did not
overwrite or retroactively repair Phase 3: the new full-family matrix package
is a separately labelled matched-equation diagnostic.

## 3. Matched-equation hydraulic contract

The contract used steady-state, demand-driven, Hazen-Williams hydraulics; zero
junction elevations; one reservoir/reference node; an artificial zero-metre
source-head datum; and no pumps, tanks, valves, emitters, pressure-dependent
demand, or pressure-dependent leaks. Each all-junction matrix was formed from
baseline and one-node perturbation solves, then each sensor matrix was an exact
deterministic row slice. Head comparisons use source-referenced changes. This
was designed for algebraic comparability, not for operational pressure realism.

## 4. Experimental progression

### 4.1 Initial pilot

The v1 pilot used n45, n100, and n150 with local zero-start, local
flow-initialised, and EPANET paths. It first showed that EPANET could complete
large matrices that remained incomplete through local solves. Common-success
comparisons supported the matched implementation; the pilot’s ambiguity and
NNLS results remained explicitly preliminary pending all frozen seeds.

### 4.2 Full frozen-family closure

V2 ran five seeds at all five sizes. Every baseline and all 2,125 perturbation
columns completed, all 80 sensor slices passed row/column/node alignment, and
no network or candidate was removed from denominators. The retained warning
ledger contains 2,150 code-6 solve rows, independently of matrix completion.

![Figure 1. Full-family EPANET matrix completion: five seeds per size, 25 networks total; matched-equation completion evidence from v2.](figures/epanet_matched_equation_validation/figure_01_full_family_matrix_completion.png)

### 4.3 Datum-shift validation

The minimum pressure-clearing offset was defined before evaluation as
`max(0, -minimum pressure + 1e-6 m)`. Across all 25 networks, original minima
ranged from `-0.182768` to `-0.043802 m`; offsets from `0.043803` to
`0.182769 m` produced code 0 and roughly `1e-6 m` minimum pressure. The full
family maximum flow difference was `1.76e-11` normalized L1, flow-direction
agreement was 1.0, and selected-column sensitivity differences were at most
`8.03e-10` relative Frobenius.

![Figure 2. Minimum pressure by source-head offset on the five representative networks; code-6 removal is a datum result under the matched DD contract.](figures/epanet_matched_equation_validation/figure_03_minimum_pressure_by_source_head_offset.png)

### 4.4 Numerical fragility validation

The `numerical_observation_perturbation_stress` used the frozen absolute grid
from zero to `1e-2 m`, with three deterministic non-zero repeats. Material
Top-1 decline began at `1e-8 m` in every size. Median top-rank flip rates first
reached 0.5 at `1e-6 m` (n150), `1e-5 m` (n60–n100), and `1e-4 m` (n45);
performance approached the degraded plateau around `1e-3–1e-2 m`.

## 5. Main hydraulic findings

EPANET completed the full frozen family, whereas flow-derived local
initialisation improved but did not close the historical local-solver gap. On
common successful pilot cases, EPANET and local transformed heads/flows agreed
under the matched assumptions. The datum experiment then separated numerical
continuity completion from absolute-pressure interpretation: warning code 6 is
not evidence of a changed flow state here, but neither is its removal evidence
of calibrated real pressures.

![Figure 3. Common-success EPANET/local head agreement from the v1 pilot; external completion did not use a materially different matched system.](figures/epanet_matched_equation_validation/figure_02_epanet_local_head_agreement.png)

## 6. Sensitivity-matrix findings

Exact sensor slices, reconstruction checks, and negative alignment controls
ruled out obvious indexing defects. Where local matrices were valid, EPANET
agreement was close; under a source datum shift, representative sensitivity
relative Frobenius difference was at most `2.21e-6` and minimum column cosine
was `0.999999238`. Nevertheless, normalised effective ranks were low and many
nearest column cosines and ambiguity families were near one. Matrix completion
therefore removed a solver-completeness barrier, not structural ambiguity.

## 7. Leak-localisation findings

At highest sensor count, clean NNLS Top-1 was 0.800, 0.852, 0.830, 0.899, and
0.988 for n45 through n150 in the datum validation’s all-node summaries. These
rows are an `exact_matrix_noiseless_identifiability_ceiling`: the same EPANET
matrix creates and inverts the observation. Matched sensor-fraction summaries
preserve the n150 pattern, while Positive Ridge remains a controlled secondary
diagnostic rather than a tuned noisy winner.

![Figure 4. Clean all-node NNLS at highest sensor count, 25 seed-level network points; exact-matrix noiseless identifiability ceiling from v2.](figures/epanet_matched_equation_validation/figure_04_clean_localisation_highest_sensor_count.png)

At only `1e-8 m`, Top-1 fell to 0.603, 0.569, 0.570, 0.556, and 0.555. Sensor
nodes remained easier than non-sensor candidates, but both degraded sharply.
This is a numerical stress result, not realistic instrumentation validation.

![Figure 5. Top-1 fragility curve over the frozen perturbation grid, five networks per size; numerical-observation perturbation stress from datum/fragility v1.](figures/epanet_matched_equation_validation/figure_05_top1_fragility_curve.png)

## 8. Interpretation of the n150 result

The high clean n150 result is reproducible across seeds, remains visible under
matched sensor fractions, and passed alignment/reconstruction checks. It is not
in conflict with high ambiguity: clean observations lie exactly on their own
matrix columns, while the columns can still have narrow ranking margins.
Minute perturbations break these ties. High clean accuracy is consequently an
identifiability ceiling, not evidence that n150 is intrinsically easy or that
exact-node field localisation is robust.

## 9. Evidence boundaries and limitations

This closeout does not establish stored-elevation realism, calibrated reservoir
levels, realistic pressure distributions, pressure-dependent demand or leaks,
emitters, independent nonlinear truth, demand/roughness uncertainty, SCADA or
field performance, or operational exact-node localisation. It also does not
replace the frozen Phase 3 failed-large-family boundary; it documents a separate
external-engine, matched-equation completion.

## 10. Final conclusion

EPANET demonstrated that the earlier large-network matrix-generation gap was
primarily associated with the local solver. A constant source-head shift removed
the universal negative-pressure warning without material flow or
source-referenced sensitivity change. Exact clean localisation is reproducible
but exceptionally numerically fragile. The completed work is closed as
matched-equation algebraic and numerical sensitivity evidence only.

## 11. Recommended next research stage

Use a separate workstream for stored elevations, defensible source water levels,
pressure-plausibility gates, nonlinear EPANET leak generation, nominal versus
held-out hydraulic states, and physically justified sensor uncertainty. Do not
extend the present evidence package with those modelling assumptions.
