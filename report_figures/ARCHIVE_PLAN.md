# Proposed figure archive plan

**Proposal only. No folders have been moved, renamed or deleted.**

Potential destination: results/archive/figures_pre_final/. Preserve each package intact with its manifests and original hashes. A folder being superseded visually does not mean its retained data, fonts or provenance may be discarded.

| Folder | Size (MiB) | Files | Current package dependency | References found |
|---|---:|---:|---|---:|
| `results/final/report_figures_pass02_20261013` | 7.04 | 99 | authority_2 | 4 |
| `results/final/report_poster_figures_20261007` | 6.52 | 83 | No direct input in this package | 11 |
| `results/final/report_poster_figures_20261007_v2` | 22.72 | 127 | No direct input in this package | 9 |
| `results/final_report_figures_20261007_v1` | 29.37 | 138 | No direct input in this package | 21 |
| `results/final_report_figures_20261010_a4` | 10.11 | 58 | discharge, groups, subsets, authority_0 | 14 |
| `results/final_report_figures_20261010_v3` | 5.32 | 32 | No direct input in this package | 12 |
| `results/final_report_figures_20261011_pilot_v1` | 54.85 | 311 | workflow | 6 |
| `results/final_report_figures_20261011_stage2_final_v1` | 46.27 | 214 | fidelity, pool, snr, support, coverage, font_times, font_timesbd, font_timesbi, font_timesi, authority_1, workflow_reference | 11 |
| `results/final_report_figures_20261011_stage2_v1` | 54.41 | 253 | No direct input in this package | 3 |
| `results/previous_generated` | 9.33 | 119 | No direct input in this package | 6 |

## References and conditions

archive_references.csv contains every literal-path reference found in Markdown, Python, TeX, JSON and notebooks outside each candidate folder. Self-references are excluded. Dynamic or backslash-constructed paths can escape this scan; review the original manifests before any move.

Do not move packages listed as direct dependencies while using this figure package. The corrected four-figure package supplies retained CSVs and Times fonts; the A4 package supplies the error, cohort and subset CSVs. Moving either would break the hash-checked runtime paths. Authority manifests also remain runtime dependencies.

The pass02 package was untracked at task start and must remain untouched without a separate user decision. Its source manifest is a retained authority dependency, even though the network drawing reads original network files directly.

results/previous_generated is a broad research archive, not solely a figure folder. Only identify genuinely superseded generated graphics inside it for a later move; keep data, protocols and frozen numerical packages at their established paths.

The report-support package contains numerical tables and active source dependencies; do not archive that whole package as obsolete graphics. Its old rendered figures can be reviewed separately.

Before any approved move: inventory inbound references, preserve a path-compatible alias or update approved consumers, reverify hashes, and record the move separately. This plan authorizes none of those actions.
