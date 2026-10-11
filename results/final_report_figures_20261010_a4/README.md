# Final-report figure package — A4 LaTeX suite (2026-10-10)

This is the consolidated, audited figure suite for the ENGSCI 700 final report, rendered for an A4 LaTeX document under docs/FIGURE_GUIDE.md: 144 mm canvases, Inter, the UoA/P4P palette and fixed encodings. It supersedes `final_report_figures_20261010_v3` (same content, older layouts). Nothing outside this folder was changed, and no experiment, solve, fit or bootstrap was run.

| File | Purpose |
|---|---|
| `FIGURE_AUDIT.md` | Repository state, authorities read, every figure package inventoried, problems found |
| `FINAL_FIGURE_PLAN.md` | Main-text / appendix / poster / omit decisions and placement map |
| `FIGURE_REGISTER.csv` | Traceability: placement, RQ, sources, evidence status, denominators, limitations |
| `FIGURE_CAPTIONS.md` | Manuscript captions, alt text, LaTeX and Word insertion notes |
| `FIGURE_QA.md` | Numerical and visual checks; unresolved items |
| `figures/` | All main-text figures (fig01, fig02, fig04, fig05, fig07, fig08, fig09) plus appendix fig06 and sfig07, each as PDF (TrueType-embedded), SVG (editable text) and 400-dpi PNG, at 144 mm wide |
| `source/` | Exact plotted values for every figure (fig04–fig08 equal the 29 Sep sources), plus the sfig07 derivation tables |
| `generator/` | `p4p_style.py` (A4 profile), `fonts/` (Inter TTF, OFL), `derive_sfig07_curves.py`, `build_figures.py`, `qa_checks.py`, `build_manifest.json` (input/output SHA-256) |
| `qa/` | `qa_results.json`, colour and grayscale contact sheets of the proposed suite |

**Reused without changes** (not copied here; the original paths are the authority): `results/report_support_20260928/figures/paper/` sfig01–06, and the historical `network_45` / `epanet_validation_45` from `results/final_report_figures_20261007_v1/report/`.

## Reproduce (CPython 3.12, numpy, pandas, matplotlib ≥ 3.9, pillow; poppler for QA)

Run from the repository root. The build refuses to overwrite existing exports, so write a fresh package directory:

```powershell
$pkg = "results/final_report_figures_20261010_a4"
python $pkg/generator/derive_sfig07_curves.py . <new_pkg>/source
python $pkg/generator/build_figures.py . <new_pkg>
python $pkg/generator/qa_checks.py . <new_pkg>
```

`derive_sfig07_curves.py` reads the 7 Oct package's retained `rankings.npy`, `scores.npy`, `repair_common_seed_order.npy` and `locked_trial_index.csv.gz`, the repaired historical `scores.npy` (79 MB), and the SNR-grid `trial_rows.csv`. All of these must exist locally. The 7 Oct package and the new builders are currently **untracked** in Git.

## Insert in LaTeX

```latex
\usepackage{graphicx}
\graphicspath{{results/final_report_figures_20261010_a4/figures/}}
...
\includegraphics{fig05_candidate_density}   % natural size = 144 mm, 100 % scale
```

Do not pass `width=\textwidth`, because that rescales the 7.5–9 pt type. `FIGURE_CAPTIONS.md` has every caption, the alt text and each figure's height.
