# Final-report figure package v3 (2026-10-10)

This is a consolidated, audited figure suite for the ENGSCI 700 final report. Nothing outside this folder was changed, and no experiment, solve, fit or bootstrap was run.

| File | Purpose |
|---|---|
| `FIGURE_AUDIT.md` | Repository state, authorities read, every figure package inventoried, problems found |
| `FINAL_FIGURE_PLAN.md` | Main-text / appendix / poster / omit decisions and placement map |
| `FIGURE_REGISTER.csv` | Traceability: placement, RQ, sources, evidence status, denominators, limitations |
| `FIGURE_CAPTIONS.md` | Manuscript captions, alt text, LaTeX and Word insertion notes |
| `FIGURE_QA.md` | Numerical and visual checks; unresolved items |
| `figures/` | **New files:** `fig01_network_and_reduction`, `fig02_exactness_and_cost`, `fig09_sensor_count`, `sfig07_method_shortlist` (PDF, SVG, 400-dpi PNG; 144 mm wide) |
| `source/` | Exact plotted values for each new figure, plus the sfig07 derivation tables |
| `generator/` | `p4p_style.py`, `derive_sfig07_curves.py`, `build_figures.py`, `qa_checks.py`, `build_manifest.json` (input/output SHA-256) |
| `qa/` | `qa_results.json`, colour and grayscale contact sheets of the proposed suite |

**Reused without changes** (not copied here; the original paths are the authority): `results/report_support_20260928/figures/paper/` fig04, fig05, fig06, fig07, fig08 and sfig01–06, and the historical `network_45` / `epanet_validation_45` from `results/final_report_figures_20261007_v1/report/`.

## Reproduce (CPython 3.12, numpy, pandas, matplotlib ≥ 3.9, pillow; poppler for QA)

Run from the repository root. The build refuses to overwrite existing exports, so write a fresh package directory:

```powershell
$pkg = "results/final_report_figures_20261010_v3"
python $pkg/generator/derive_sfig07_curves.py . <new_pkg>/source
python $pkg/generator/build_figures.py . <new_pkg>
python $pkg/generator/qa_checks.py . <new_pkg>
```

`derive_sfig07_curves.py` reads the 7 Oct package's retained `rankings.npy`, `scores.npy`, `repair_common_seed_order.npy` and `locked_trial_index.csv.gz`, the repaired historical `scores.npy` (79 MB), and the SNR-grid `trial_rows.csv`. All of these must exist locally. The 7 Oct package and the new builders are currently **untracked** in Git.
