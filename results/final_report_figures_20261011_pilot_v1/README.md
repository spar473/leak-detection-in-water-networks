# F2/F5 final-report refinement pilot

Recommendation: **F2 B + F5 A**. Both use the University of Auckland palette in
`docs/FIGURE_GUIDE.md`, Inter inside the figures, 144 mm natural width and labels
of at least 8 pt. This pairing preserves the original combined graphic height
(134 mm) and saves approximately **5.3 mm including the measured captions** in
the 12 pt Times New Roman staging build. It does not save a whole page in this
incomplete manuscript.

Start with [the review and recommendations](FINAL_REVIEW.md), then inspect the
[true-size comparison](COMPARISON_TRUE_SIZE_A3.pdf) and
[grayscale comparison](COMPARISON_GRAYSCALE_A3.pdf). Print these A3 landscape at
100%: each half is an A4 portrait placement column, with a 144 mm figure. The
[A4 placement sheets](PLACEMENT_A4_12pt_TIMES.pdf) provide ordinary A4 pages with
12 pt Times New Roman captions. The [recommended manuscript staging PDF](integration/times12_recommended/main_stage.pdf)
shows the exact recommended pairing in the available report source, with the
supplied Section 4.1/4.2 wording restored in staging.

## Exact vector output paths

| Figure/version | PDF | SVG | Natural size |
|---|---|---|---|
| F2 current, byte-preserved | [PDF](retained_reference/fig02_exactness_and_cost.pdf) | [SVG](retained_reference/fig02_exactness_and_cost.svg) | 144 × 66 mm |
| F2 A, state dots and separate timing rows | [PDF](figures/fig02_exactness_and_cost_A.pdf) | [SVG](figures/fig02_exactness_and_cost_A.svg) | 144 × 66 mm |
| **F2 B, recommended, state ranges and timing table** | [PDF](figures/fig02_exactness_and_cost_B.pdf) | [SVG](figures/fig02_exactness_and_cost_B.svg) | 144 × 58 mm |
| F5 current, byte-preserved | [PDF](retained_reference/fig05_candidate_density.pdf) | [SVG](retained_reference/fig05_candidate_density.svg) | 144 × 68 mm |
| **F5 A, recommended, two estimator panels** | [PDF](figures/fig05_candidate_density_A.pdf) | [SVG](figures/fig05_candidate_density_A.svg) | 144 × 76 mm |
| F5 B, metrics separated into four panels | [PDF](figures/fig05_candidate_density_B.pdf) | [SVG](figures/fig05_candidate_density_B.svg) | 144 × 100 mm |

All alternatives also have 400 dpi PNG exports. `reference/figures/` contains
fresh reference renders from the approved generator; their plotted CSV values
match the retained package. `retained_reference/` contains exact copies of the
original exports used for comparison and manuscript reference builds.

## Captions and supporting evidence

- [Manuscript-ready captions](CAPTIONS.md), with individual LaTeX caption files
  in `captions/`.
- [Stage A audit of F2/F5/F8/F6](STAGE_A_AUDIT.md), recorded before alternatives
  were generated.
- [F2 supporting reference](supporting/F2_E5_gates_and_full_timing_ladders.pdf):
  retains the E5 prefix/sensor gates, numerical bounds and full timing ladders.
- [F5 full-range reference](supporting/F5_full_range_pool_policy_reference.pdf):
  preserves P=1–8 and the original policy comparisons. P=1 is trivial because
  the truth is forced into the candidate pool.
- [Separate workflow asset repair](staging_asset_repair/README.md): actual
  `methodology_workflow.pdf`/SVG and generator copied from the confirmed source;
  no placeholder or new schematic substituted.
- [Integration scope and patches](integration/README.md). Latest local source
  has placeholder Results and is not the exact source of `main-7.pdf`.

## Preservation and verification

The original 57-file A4 package, all 13 numerical inputs and all 266 files in
the user-confirmed manuscript tree pass SHA-256 preservation checks. The two
approved plotted CSVs are byte-identical copies. The retained-input ledger
identifies individual state points, range inputs, timing-table inputs, analytic
curves and seeded-chain ranges. Its rows reconcile to the approved CSVs.
No simulations, inverse fits, bootstrap draws, new observations or changed
statistical definitions were used.

- [Final checks](qa/final_checks.json)
- [Export dimensions/fonts/vector checks](qa/pdf_checks.json)
- [Canvas and label checks](qa/render_checks.json)
- [Measured manuscript footprints](qa/integration_measurements.json)
- [All seven successful builds](integration/build_results.json)
- [Input/output hashes](manifest.json)
- [Verification script](qa/verify_pilot.py)

Relevant existing figure tests: **21 passed**. Both pilot scripts pass Ruff;
`git diff --check` passes. Full-repository Ruff reports **623 unrelated existing
errors**, recorded in `qa/full_repository_ruff.json`; these were not edited.
Full pytest was not run because it executes hydraulic/inverse calculations and
this pilot explicitly excludes scientific reruns. No clean full-suite claim is
made. No tracked repository files were changed, and nothing was committed or
pushed. Work remains on `s2-research-final`.

## Reproduction

From the repository root, using an environment with Matplotlib, NumPy, pandas
and PyMuPDF:

```powershell
python scripts/visual_reports/refine_report_figures_pilot.py --out results/final_report_figures_NEW_VERSION
```

Create its Stage A audit before rendering; the new directory must be fresh.
The review/staging script pins this pilot directory and the user-confirmed
manuscript path near its top. For this local environment:

```powershell
$env:PYTHONIOENCODING = 'utf-8'
$env:PYTHONPATH = "$PWD/.tmp/figure_pilot_tools"
$env:PATH = "$PWD/.tmp/figure_pilot_tex/bin;$env:PATH"
$env:LC_ALL = 'C'
$env:LC_CTYPE = 'C'
$env:LANG = 'C'
python scripts/visual_reports/review_report_figure_pilot.py prepare
python scripts/visual_reports/review_report_figure_pilot.py compile
python results/final_report_figures_20261011_pilot_v1/qa/verify_pilot.py
```

The isolated local tool directory contains Tectonic 0.17.0 and **Biber 2.17**,
matching the bundle's biblatex 3.17. Newer Biber versions were incompatible and
are not used by the successful builds. Biber 2.17 came from the
[TeX Live 2021 final archive](https://ftp.math.utah.edu/pub/tex/historic/systems/texlive/2021/tlnet-final/archive/).
PyMuPDF is installed in `.tmp/figure_pilot_tools`. Actual local Times New Roman
fonts are copied only into temporary build folders. Windows sandbox ACLs
required elevated access to these locally installed tools during this run.

`--rerender` archives this pilot's own draft figure exports under
`qa/layout_attempt_*`; those are development history, not recommended assets.
Only `figures/` holds the final alternatives. **F6/F8 were audited only and were
not rebuilt. The pilot stops here for style review.**
