# SNR detectability execution

Approved V2 pre-declaration is pinned in the manifest. Execution order: G-head, pilot, then full grid only after passing gates. No existing anchor inference is rerun. `01_g_head/` retains both signal vectors, physical-unit differences and all diagnostics/verdicts. A failure stops inference. Production and tight solver instances are isolated. Runtime is not citable.

## Completed delivery (2026-09-27)

All 4,752 paired trials completed: 162 reused GF1 anchors, 36 corrected pilot pairs and 4,554 full-stage pairs. Both estimators have 4,752 rows, each with 178 candidates (1,691,712 candidate records overall). All selected winners and declared execution gates passed.

- [Final verification](07_verification/delivery_verification.json): authoritative completion status, checks, sources and limitations.
- [Stored inference audit](07_verification/validated/inference_verification.json): grid, candidate, common-noise, units, winner and hash checks.
- [Tables and raw density values](05_analysis/manifest.json): all five metrics, hierarchical bootstrap 2,000 resamples with seed 20260802, and 8,458,560 per-trial analytic density rows. Tie-sensitive values are intervals.
- Final figures: [paper manifest](06_figures_v3/paper/manifest.json) and [presentation manifest](06_figures_v3/presentation/manifest.json), 26 figures / 56 exports. All PNGs reviewed via contact sheets with individual inspection of paper and representative slides. PDF/SVG files and hashes checked; those formats were not separately visually rendered.

`06_figures/` is the failed filename-collision attempt; `06_figures_v2/` completed but had overlapping SNR slide labels. Both are retained; use `06_figures_v3/`. Earlier failed audit implementations remain under `07_verification/`; use `validated/inference_verification.json` and the final delivery report.

The 35,244 reused nonlinear candidate records lack auxiliary raw optimizer status/messages and backend flags. No refits or invented diagnostics were added. Search diagnostics include 453 hydraulically unacceptable fits, two independently rejected candidates and three bounded fallbacks; every selected winner passed. Accuracy characterizes nine selected truth sites in three states. Interrupted/resumed wall times are not continuous cold-run benchmarks. The original root manifest remains the initial execution snapshot; the final delivery report links the completed inference, analysis and figure manifests.

## Git payload exclusions

At the user's request, four new artifacts of at least 50 MiB remain local: the full-stage paired journal, analysis candidate JSONL, compressed candidate table and compressed raw analytic density table. Their paths, sizes and SHA-256 values are recorded in [the exclusion inventory](../commit_preparation_20260927/excluded_large_files.json). They are required to repeat raw-record verification and must be supplied separately after cloning. Averaged tables, figures, manifests, source snapshots and verification reports are committed; the numerical manifests still describe the complete local package.
