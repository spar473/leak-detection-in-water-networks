# Final report and poster figure package

This package responds to the conference presentation, the supplied ENGSCI 700
poster brief, and the draft poster prose. It is an additive, notebook-generated
figure set from retained evidence. Earlier result packages remain authoritative
for their experiments; this package does not replace their protocols or evidence.

## Assessment of the proposed framing

The research question is the right organising principle: **How reliably can
sparse pressure measurements localise leaks, and which modelling, numerical and
experimental choices control that reliability?** It connects the project beyond
a list of algorithms. Use the conference presentation's clear network, equation
and hydraulic-comparison ideas as the visual baseline. Simplify the final
figures around specific research questions and use the caption for technical
detail. Keep the full-year experimental programme as a short supporting scope
statement rather than a large chronological results wall.

The main refinements to the supplied brief are scientific as well as editorial:

- Delete the repeated motivation paragraphs. Explain buried assets, sparse
  measurements and similar hydraulic responses in one paragraph. The claim that
  leaks cause loss of life would need a relevant cited example; it adds little
  to this project's actual research gap.
- Use **ranked candidate shortlist**. The stored top-k result does not require
  a connected region, and candidate scores are not calibrated leak probabilities.
- Draw Exact and Map as **separate reductions of Parent**. The numerical sizes
  770, 179 and 45 should not imply that Map is a subsequent exact reduction.
- Say **full candidate search at selected truth sites**, rather than claim
  network-wide localisation accuracy. The density comparison always includes
  the true site in both pools and tests nine selected truth sites.
- Specify the runtime workload. Approximately 76-fold speedup describes the
  matched 40-solve forward benchmark; other retained speedups measure other work.
- Specify **pipe length incident to the shortlist**. It is a search-extent
  proxy, not observed inspection cost, travel distance or crew workload.
- Qualify the solver finding as a two-network controlled pilot. The displayed
  main effect averages the three primary layouts. It does not establish a
  universal solver or placement winner. Practical-effect verdict thresholds
  still await supervisor ratification.
- Avoid a blanket statement that every failure is in every performance
  denominator. Failures remain in retained ledgers; scored-trial and usable-state
  denominators follow each study's protocol and are stated in each caption.
- Preserve the EPANET distinction: fresh sensitivities agreed closely, but the
  historical saved-cache reproduction gate failed. The validation establishes
  agreement under matched equations, not field calibration.

## Suggested poster prose

**Motivation.** Water leaks are difficult to locate because networks are buried,
sparsely monitored and hydraulically interconnected. Different leak locations
can produce similar pressure changes. We investigate which modelling and
inference choices make those measurements useful for narrowing the search.

**Setup and assumptions.** We represent a GIS-informed water network as pipes
and junctions with aggregated nodal demands, prescribed supply conditions and
selected pressure-sensor locations. Hydraulics, demands, leaks and observations
are controlled research constructions. The model uses steady-state,
demand-driven flow and Hazen-Williams pipe losses. A leak is an additional
withdrawal; pumps, tanks, valves and transient behaviour are outside this model.

**Methodology.** A forward hydraulic model predicts sensor head changes for
candidate leaks. Finite differences form a sensitivity matrix, giving a local
linear approximation between withdrawals and sensor changes. Inverse methods
compare the observations with these signatures, with nonlinear hydraulic
comparisons where applicable, and rank candidate locations. Evaluation measures
exact recovery, distance error, shortlist coverage, search extent, numerical
validity and explicitly defined runtime workloads.

**Key findings.** Matched EPANET comparisons support the hydraulic implementation.
Exact reduction substantially reduces forward computation while preserving
the controlled problem. Expanding the candidate search reduces exact recovery
at the selected truth sites. Changing the inverse solver improves near-location
success and tail error on both tested pilot networks. Longer shortlists expose
the trade-off between coverage and search extent.

**Conclusion.** Reliable localisation depends on the information in the pressure
measurements and on the hydraulic representation, candidate space and inference
method together. Accurate forward hydraulics alone do not remove ambiguity.
The retained studies support reporting ranked shortlists with explicit coverage
and search extent; field accuracy and operational inspection benefits remain
to be established.

**Future work.** Replicate the solver result across more independent networks,
develop sensor placement and inference jointly, test realistic candidate
construction and model uncertainty, and validate against measured pressures
and confirmed leak locations. Use the numerical-audit and bounded nonlinear/ML
results as supporting callouts if space permits.

## Figure register

| Figure | Question and form | Suggested placement |
| --- | --- | --- |
| 01 methodology | How do sparse measurements become a ranked shortlist? Equation-led workflow. | Poster methodology; report methods |
| 02 network reduction | What computation can be removed while preserving the controlled problem? Common-scale maps and matched-runtime bars. | Main engineering contribution |
| 03 candidate pool | How does expanding candidate search change exact recovery? Paired endpoint comparison and retained contrast intervals. | Main interpretation result |
| 04 solver effect | Does the solver help across both tested networks? Paired-effect interval plots for success and tail error. | Main inference result |
| 05 shortlist tradeoff | What does a longer shortlist buy? Full retained coverage-versus-pipe-length curve. | Practical conclusion |
| 06 hydraulic validation | Does the implementation agree with an independent solver? Head and signed-flow parity plots. | Report validation; compact poster callout or figure |
| 07 distance error | How far away are missed point predictions? Full empirical distance-error distributions. | Report results or supporting figure |

Use figures 01-05 as the core poster set. If space is tight, present hydraulic
validation as a short quantitative callout and retain figure 06 in the report.
Do not combine the 44-candidate coverage rates with the separate 178-candidate
study. These are distinct experiments with different truth distributions.

## Style and exports

The renderer uses the existing UoA/P4P project palette: navy and blue for the
two compared inference methods, azure sensor squares, coral selected-leak-site
circles and Mahina supply triangles. Open versus filled markers distinguish
candidate pools; circle versus square and solid versus dashed distinguish
methods or datasets. Bar order and direct labels do not depend on colour.

`poster/` contains figures rendered at 240 mm width, with 16 pt base text.
`report/` contains figures at 144 mm width, with 8.7 pt base text and a 7.5 pt
minimum for small annotations. Both profiles have fixed physical canvases,
white backgrounds, embedded TrueType PDF fonts, editable SVG text and 350-dpi
PNG previews. Change `POSTER_WIDTH_MM` in the notebook to match the eventual
poster column; inspect the final placed poster/report pages before submission.
Standalone figure checks do not establish readability after arbitrary resizing.

Each figure has a `.source.csv` of plotted values and a `.caption.json` with
sources, hashes, scope, uncertainty, alt text and a longer description.
`CAPTIONS.md` collects full report captions. `manifest.json` indexes the whole
package; each surface has its own manifest. `figure_review.pdf` is a convenient
seven-page gallery with review titles; use the individual files for placement.

## Reproduction and checks

Entry point:
`inverse-model/notebooks/final_report_poster_figures.ipynb`.
Reusable plotting support:
`scripts/visual_reports/final_report_poster.py`.

From the repository root, use the notebook kernel with Matplotlib, NumPy,
Pandas, IPython and nbconvert installed, and run every cell in order. The
executed package records the actual Python executable and library versions.
For command-line execution in that same environment:

```powershell
python -m jupyter nbconvert --to notebook --execute --inplace inverse-model/notebooks/final_report_poster_figures.ipynb --ExecutePreprocessor.timeout=180
```

The loader reconciles network inventories and runtime ratios, candidate-density
primary values against retained trials, solver effects against independent arm
summaries, shortlist values against the headline table, and EPANET error metrics
against the saved comparison rows. Finalisation verifies all retained input
hashes are unchanged. Only this package's own exports may be replaced on rerun.
No hydraulic simulations, inverse fits, training or bootstraps are executed.

Fresh-kernel execution, export-integrity checks and focused existing style
tests are recorded in `verification.json`. Repository-wide Ruff findings are
reported separately from the clean new plotting module. The full research test
suite is not rerun for this figure-only task because it includes hydraulic and
inverse executions beyond rendering the retained evidence; no full-suite
success is claimed.

## Literature connection

Pressure-sensitivity signatures and spatial localisation measures are
established in [Methodology for leakage isolation using pressure sensitivity
analysis (2011)](https://doi.org/10.1016/j.conengprac.2011.06.004),
[Optimal pressure sensor placement minimizing leak location uncertainty
(2015)](https://doi.org/10.1016/j.proeng.2015.08.979), and
[Pressure sensor placement using information theory
(2022)](https://www.mdpi.com/1424-8220/22/2/443).
These motivate signatures, spatial-error reporting and explicit dependence on
sensor/inference choices. They do not supply this project's values, define its
incident-pipe-length measure, or imply that the specific chart layouts were
copied from those papers. The notebook uses familiar statistical chart forms
and the project's own retained records.
