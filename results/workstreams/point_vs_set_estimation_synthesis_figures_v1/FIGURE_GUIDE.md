# Point-versus-set localisation: synthesis figure suite

Thirteen figures across three surfaces, covering the findings of the point-versus-set
localisation workstream. Built to the project standard in
[docs/FIGURE_GUIDE.md](../../../docs/FIGURE_GUIDE.md); that document is the
design authority, and the retained result packages remain the scientific
authority.

**Nothing in this package is new evidence.** Every quantitative value is read
from a retained CSV at plot time by
[create_point_vs_set_synthesis_figures.py](../../../scripts/visual_reports/create_point_vs_set_synthesis_figures.py).
No locked test was re-run, no inversion was re-solved, and nothing inside the
three evidence packages was modified. Source paths and SHA-256 hashes are
recorded per figure in the manifests.

## Contents

| Surface | Figures | Job |
|---|---|---|
| `figures/discussion/` | 5 | Supervisor and partner review: result, mechanism, robustness, decision |
| `figures/paper/` | 4 | One defensible claim each, at 180 mm full width |
| `figures/presentation/` | 4 | One message each, on a 9.0 x 4.2 in slide canvas |

Manifests: `figure_manifest_discussion.json`, `figure_manifest_paper.json`,
`figure_manifest_presentation.json`. Each carries the analytical question,
supported takeaway, claim boundary, evidence labels, layout contract, source
hashes, denominators, uncertainty method, alt text, caption, and
qualifications for every figure.

## Evidence packages read

| Package | What this suite takes from it |
|---|---|
| `point_vs_set_estimation_v1` | Coverage/burden curves, set components, adaptive-versus-fixed comparison, state-clustered bootstrap, conditioning slices, BVLS/NNLS fallback audit |
| `point_vs_set_estimation_v1_repaired` | Convergence census and locked-test deltas across four arms, plus the pre-declared claims table |
| `point_vs_set_estimation_v1_errsplit` | Three-arm error-source decomposition (N1 / N2 / N3) and its mismatch conditioning |

## Regenerating

```bash
python scripts/visual_reports/create_point_vs_set_synthesis_figures.py
python scripts/visual_reports/create_point_vs_set_synthesis_figures.py --surface paper
```

The generator refuses to overwrite an existing export unless `--overwrite` is
passed, so a published suite cannot be replaced by accident.

## Fixed visual identity

Assigned once and held across all thirteen figures, all three surfaces, and any deck
or report that reuses them. Do not recolour a method because its narrative role
changes in a later figure.

| Method | Colour | Marker | Line | Role |
|---|---|---|---|---|
| Nearest signature | Azure `#00CAEF` | circle | solid | Focal / leading deployable estimator |
| NNLS | Navy `#0C0C48` | square | dashed | Structural reference |
| Ridge | Mahina `#A5AAEE` | triangle | dotted | Comparator |
| LASSO | Blue `#1F2BD4` | diamond | dash-dot | Comparator |
| Known-magnitude matched filter | Grey navy `#62627A` | down-triangle | fine dotted | **Oracle, diagnostic only** |

Coral `#D8572A` carries exactly one attention role per figure and is named in
that figure's entry below. Colour never carries a distinction alone: marker
shape, dash pattern, hatch, or direct labelling backs it up everywhere, and the
suite passes a grayscale preview.

---

## Discussion figures

### dfig01 — Point versus set trade-off

~~~text
Figure ID: DFIGURE_01
Mode and final container: discussion; supervisor and partner review
Analytical question: Does reporting a candidate set instead of a point estimate
  change what an inspection crew can find, and at what survey cost?
One-sentence supported takeaway: Moving from one candidate to four raises
  nearest-signature coverage from 32% to 70% for about 1.4 km more survey; the
  sets stay in roughly one connected zone; adaptive set-sizing adds nothing at
  matched size.
Evidence status and role: SYNTHETIC, DIAGNOSTIC, ORACLE shown as a control;
  locked-test partition, adaptive rules tuned on validation only
Data grain and filters: locked_test rows, k = 1..20
Source files: analysis/coverage_burden_curve.csv, analysis/set_components.csv,
  analysis/adaptive_vs_fixed_locked_test.csv, run_config.json
Attempted / valid / failed: 449,250 / 449,250 / 41 hydraulic scenario failures
  retained in the denominator
Primary metric and unit: coverage (%) against mean survey burden (m of pipe)
Uncertainty method and clustering unit: not shown here; see dfig04
Chart family and panel plan: (a) coverage-burden frontier, (b) components per
  set against k, (c) adaptive-minus-fixed dot plot about zero
Colour policy: Coral marks an adverse adaptive result in (c), paired with a
  down-triangle marker so the sign survives grayscale
Required qualifications: burden exists for the v1 solver arm only; the oracle is
  not a ceiling
Export paths: figures/discussion/dfig01_point_vs_set_tradeoff_v01.{pdf,png}
~~~

**Discussion note**

- *What the figure supports:* the set-versus-point trade is favourable, and it is
  favourable specifically for nearest signature.
- *What varies and what is held fixed:* estimator and k vary; network, sensors,
  states, seeds and noise draws are fixed.
- *Most important counterexample:* Ridge overtakes nothing at k=1 but closes
  much of the gap by k=10 at a lower burden than NNLS — the ordering is not the
  same at every k.
- *Alternative explanation:* the burden metric counts incident pipe length, so a
  method returning geometrically compact sets is rewarded twice, once in
  coverage and once in metres. Panel (b) is what separates the two effects.
- *Decision this informs:* which operating k to standardise on for a field
  trial, and whether adaptive set-sizing is worth implementing.
- *Next plot if unresolved:* the same frontier on a second network.

### dfig02 — Error-source decomposition

~~~text
Figure ID: DFIGURE_02
Analytical question: What actually limits localisation on this sensor set?
One-sentence supported takeaway: Structural ambiguity is not the binding
  constraint; given the exact linear forward model and no noise NNLS recovers
  the true node in 88.3% of scenarios, and the dominant term is linearisation
  error plus model mismatch.
Evidence status and role: SYNTHETIC, DIAGNOSTIC; revises the v1 framing
Data grain and filters: locked_test rows, exact_accuracy, three matched arms
Source files: analysis/error_decomposition.csv,
  analysis/error_decomposition_by_mismatch.csv,
  analysis/error_decomposition_arm_metrics.csv
Attempted / valid / failed: 449,250 / 449,250 / 41 retained
Uncertainty: arm-ordering sanity gate, 0.005 tie-break tolerance; passed with
  two soft flags, both on the oracle's coverage, both under 0.0021
Colour policy: Coral marks the linearisation-plus-mismatch term, the finding
  the figure exists to surface, with a diagonal hatch as its grayscale backup
Required qualifications: the ambiguity term is per estimator; for Ridge and
  LASSO it is ambiguity plus their own shrinkage bias
Export paths: figures/discussion/dfig02_error_source_decomposition_v01.{pdf,png}
~~~

**Discussion note**

- *What the figure supports:* effort spent on the forward model buys more than
  effort spent on the inversion or on more sensors.
- *Most important counterexample:* Ridge and LASSO show the opposite pattern,
  and that is exactly why their ambiguity term cannot be read as geometry. If
  the panel is quoted without that caveat it says the opposite of the truth.
- *Alternative explanation:* N3 uses the same matrix the estimators invert, so
  it flatters any method that inverts it well. The estimator-independent floor
  is the best N3, not the column average.
- *Decision this informs:* whether the next experiment targets sensors and
  inversion, or the forward model.
- *Next experiment:* a fourth arm with matched parameters and a nonlinear solve,
  which would separate linearisation from mismatch by design.

### dfig03 — Solver audit and repair

~~~text
Figure ID: DFIGURE_03
Analytical question: Did a solver defect manufacture any of the results, and
  which published numbers must be withdrawn?
One-sentence supported takeaway: The published 82.1% NNLS fallback figure is
  withdrawn as a two-estimator sum (correct: 15.2% raw, 2.5% unit); repairing
  both solvers moves LASSO coverage down by up to 17 points; all 16
  pre-declared headline claims still hold.
Evidence status and role: SYNTHETIC, DIAGNOSTIC; withdraws a v1 figure
Source files: bvls_audit/failure_log_attribution.csv,
  bvls_audit/fallback_triggers.csv, analysis/repair_convergence_census.csv,
  analysis/repair_comparison_deltas.csv, analysis/repair_headline_claims.csv
Attempted / valid / failed: 89,850 NNLS solves per column parameterisation;
  13,702 raw-column fallbacks; census of 3,111 solves per cell
Uncertainty: census counts, not a resampling interval
Colour policy: Coral marks the withdrawn published sum in (a) and adverse
  deltas in (c), both with hatch or sign-position backup
Export paths: figures/discussion/dfig03_solver_audit_and_repair_v01.{pdf,png}
~~~

**Discussion note**

- *What the figure supports:* the substantive findings survive the repair, and
  they now rest on solvers that reach their optima.
- *Alternative explanation considered and rejected:* that the estimator itself
  changed. The fallback solved the same `[0, inf)` feasible set, so this is a
  labelling and reproducibility defect.
- *Decision this informs:* which v1 numbers can enter the report unqualified.
- *Question remaining:* the error-decomposition package ran under the repaired
  route only, so its solver dependence is untested.

### dfig04 — Uncertainty and the absent ceiling

~~~text
Figure ID: DFIGURE_04
Analytical question: How much of this survives honest resampling, and what may
  not be claimed?
One-sentence supported takeaway: The nearest-signature advantage excludes zero
  on every pre-declared contrast under a state-clustered bootstrap; precision is
  bound by 23 hydraulic states, not 449,250 rows; no candidate ceiling survived.
Evidence status and role: SYNTHETIC, DIAGNOSTIC, ORACLE as control
Source files: analysis/bootstrap_contrasts.csv,
  analysis/bootstrap_pairing_check.csv, analysis/conditioning_slices.csv
Uncertainty: state-clustered hierarchical bootstrap (states, then scenarios,
  then replicates), 1,000 resamples, pairing preserved at every level, 95%
  percentile intervals, 11 states in the resample
Colour policy: Coral marks the oracle's falling trend in (c), the mark that
  falsifies the ceiling claim, reinforced by a direct annotation
Required qualifications: synthetic bootstrap intervals are not field confidence
  and not posterior probability
Export paths: figures/discussion/dfig04_uncertainty_and_ceiling_v01.{pdf,png}
~~~

**Discussion note**

- *What the figure supports:* the ordering is real; the precision is not as good
  as the row count suggests.
- *Most important counterexample:* the Ridge-minus-NNLS contrast includes zero.
  Ridge and NNLS are not separated by this evidence on exact accuracy.
- *Decision this informs:* how many hydraulic states a follow-up study needs.
- *Claim boundary:* no closed-form ceiling is reported, so "X% is near-optimal
  given these sensors" is not supported by this package.

### dfig05 — Point versus set at three operating points

The discrete companion to dfig01: where dfig01 draws the whole frontier, this
reads as the reported table — k=1, k=5, k=10, coverage and burden, one row per
deployable estimator.

~~~text
Figure ID: DFIGURE_05
Mode and final container: discussion; supervisor and partner review
Analytical question: At the three operating points the workstream reports, what
  does a point estimate deliver against a set estimate, and what does each cost
  to survey?
One-sentence supported takeaway: The best deployable point estimate finds the
  leak 32% of the time for 756 m of survey; ten candidates from the same
  estimator find it 89% of the time for 4,637 m, and the estimator ranking at
  k=1 is not the ranking at k=10.
Evidence status and role: SYNTHETIC, DIAGNOSTIC; locked-test partition
Data grain and filters: locked_test rows at k = 1, 5 and 10; the four deployable
  estimators, ordered by coverage at k=10; the oracle is omitted
Source files: analysis/coverage_burden_curve.csv, run_config.json
Attempted / valid / failed: 449,250 / 449,250 / 41 hydraulic scenario failures
  retained in the denominator
Primary metric and unit: coverage (%) and mean survey burden (m of pipe)
Uncertainty method and clustering unit: not shown here; see dfig04
Chart family and panel plan: two row-aligned dot-and-arrow panels, coverage on
  the left and burden on the right, with the k=1 to k=10 gain and cost per row
Colour policy: method colours only; the filled marker is the point estimate and
  the arrow head gives the direction, so no attention colour is spent
Required qualifications: burden exists for the v1 solver arm only; Ridge is tied
  last at k=1 and second at k=10
Export paths: figures/discussion/dfig05_point_vs_set_operating_points_v01.{pdf,png}
~~~

**Discussion note**

- *What the figure supports:* the size of the point-to-set gain, per estimator,
  with its survey cost beside it.
- *Most important counterexample:* Ridge. It is tied last at k=1 and second at
  k=10, so quoting any single k as "the" estimator ranking is wrong. NNLS is the
  mirror image: it gains only 17 points for the largest burden increase of the
  four, because its sets scatter (see dfig01b).
- *Alternative explanation:* burden rewards geometric compactness, so part of
  nearest signature's advantage in panel (b) is that its sets are contiguous
  rather than that they are smaller.
- *Decision this informs:* which k to standardise on for a field trial.
- *Question remaining:* what survey burden per scenario is operationally
  acceptable. That number is an external input, and it — not the curve — picks
  the operating point.

---

## Paper figures

Three figures, one claim each, built and inspected at 180 mm (7.09 in) full
width. Realised exports are within 3% of nominal, so the paper typography
profile still holds after placement. Vector PDF and SVG plus a 350 dpi PNG
fallback; fonts embedded as TrueType type 42.

| File | Claim it supports |
|---|---|
| `fig01_point_vs_set_coverage_burden` | Set-valued output converts a 32% point-estimate hit rate into 89% coverage at ten candidates, and the nearest-signature advantage excludes zero on every pre-declared contrast |
| `fig02_error_source_decomposition` | Structural ambiguity is not the binding constraint on this sensor set |
| `fig03_solver_repair_invariance` | Repairing the solvers changes the numbers but not one conclusion |
| `fig04_point_vs_set_operating_points` | At k=1, 5 and 10: what each estimator finds against what that set costs to survey |

Full standalone captions are in `figure_manifest_paper.json` under each
figure's `caption` field. They carry the comparison, panel meanings, grain and
denominator, uncertainty method and clustering unit, the exact bounded claim,
and the material limitation. Use them verbatim rather than rewriting from
memory, and keep the `qualifications` list attached wherever the figure travels.

## Presentation figures

Built at an exact 9.0 x 4.2 in canvas, exported without tight-bbox resizing at
300 dpi plus vector PDF. **Measure the real slide placeholder before use**; if
it is not 9.0 x 4.2 in, rebuild at the measured box rather than scaling.

| File | Slide takeaway (goes in the slide title, not the asset) |
|---|---|
| `fig01_point_vs_set` | Four candidates instead of one more than doubles what a crew finds |
| `fig02_what_limits_localisation` | The forward model, not sensor geometry, is the constraint |
| `fig03_repair_changes_numbers_not_conclusions` | The solver repair changed numbers, not conclusions |
| `fig04_point_vs_set_operating_points` | One candidate finds a third of leaks; ten find nine in ten |

Each asset carries a short evidence footer. Put the full method and provenance
in speaker notes or an appendix slide, and take them from the manifest.

## Numbers that must never travel without their qualifier

Carried over from
[CLOSE_OUT.md](../point_vs_set_estimation_v1/CLOSE_OUT.md) section 3, because a
figure is the easiest place for a withdrawn number to reappear:

1. **"82.1% NNLS fallback rate"** — do not quote at all; it is a sum across two
   estimators and two failure modes. Correct: 15.2% raw, 2.5% unit.
2. **Any v1 LASSO coverage number** — biased upward; state the solver route or
   use the repaired arm.
3. **The ambiguity term for Ridge or LASSO** — it is ambiguity *plus*
   regularisation bias and the two are not separable from that term alone.
4. **Any NNLS raw-versus-unit contrast** — never describe it as an effect of
   column scaling; NNLS is exactly scale-equivariant and the gap is solver noise.
5. **The known-magnitude matched filter** — an oracle and a diagnostic control,
   never a deployable estimator and never a ceiling.
6. **Any exact-accuracy figure here** — locked test only, 23 usable hydraulic
   states, synthetic network. Between-state variance binds the precision, not
   the 449,250 row count.

## Known gaps in this suite

- **Burden in metres exists for the v1 solver arm only.** The coverage-burden
  frontier therefore carries the v1 route for NNLS and LASSO. Recomputing set
  geometry on the repaired arm would remove the qualification; it was out of
  scope here because figure generation must not re-run analysis.
- **No network map.** The workstream's spatial story — where confusions land on
  the network — has no figure in this suite. It needs geometry that this
  package does not read.
- **Status is `candidate`, not `final`,** in all three manifests. Promote to
  `final` only after the placed manuscript page or slide deck has been
  inspected, per the handoff standard.
