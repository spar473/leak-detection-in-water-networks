# Report-development records

Historical working records from preparing the mid-year and final reports
written by `spar473` (Sooyoung Park). They were previously loose at the
repository root. They are retained, byte for byte,
because retained provenance records cite them; they are **not** active guides
and are not scientific evidence authorities. Current claims live in
`docs/PROJECT_GUIDE.md`, `docs/RESEARCH_LOG.md` and the result packages they cite.

Files were moved with `git mv`, so `git log --follow <new path>` shows their
full history. Older provenance records (for example
`canvas-submissions-spar473/report_figures/archive_references.csv`,
`canvas-submissions-spar473/report_figures/VERIFICATION.md`,
`results/final/report_figures_pass02_20261013/release/FIGURE_PROVENANCE.md`, and
the 2026-09-12 representation audit CSVs) keep the root-level path strings they
were generated with. Those strings are historical provenance and were
deliberately not rewritten; use the table below to resolve them.

| Former root path | Current path | What it is |
| --- | --- | --- |
| `P4P_CH3_COMPRESSION_PLAN.md` | `chapter3_compression/P4P_CH3_COMPRESSION_PLAN.md` | Chapter 3 compression plan, revision 2 (measured) |
| `P4P_CH3_COMPRESSION_PLAN_v1_superseded.md` | `chapter3_compression/P4P_CH3_COMPRESSION_PLAN_v1_superseded.md` | Earlier, superseded compression and figure-planning memo |
| `P4P_CH3_EDIT_LEDGER.csv` | `chapter3_compression/P4P_CH3_EDIT_LEDGER.csv` | Per-unit edit ledger (word counts, actions, targets) for the compression plan |
| `P4P_CH3_STAGING_ESB_v0_1.pdf` | `chapter3_compression/P4P_CH3_STAGING_ESB_v0_1.pdf` | Baseline Chapter 3 staging PDF named in the compression plan |
| `P4P_S34_SOURCE_AUDIT.md` | `source_audits/P4P_S34_SOURCE_AUDIT.md` | Source audit: 3.4 Observation and Sensitivity Models |
| `P4P_S35_SOURCE_AUDIT.md` | `source_audits/P4P_S35_SOURCE_AUDIT.md` | Source audit: 3.5 Inverse Leak Estimation |
| `P4P_S36_SOURCE_AUDIT.md` | `source_audits/P4P_S36_SOURCE_AUDIT.md` | Source audit: 3.6 Hydraulic Network Reduction |
| `P4P_S37_SOURCE_AUDIT.md` | `source_audits/P4P_S37_SOURCE_AUDIT.md` | Source audit: 3.7 Experimental Design, Metrics, Statistics and Numerical Validation |
| `_evidence_second_pass/*` | `evidence_extracts_second_pass/*` | Nine flattened copies of retained result files, named by their original path with `__` for `/` |
| `P4P-evidence-raw.zip` | `evidence_extracts_second_pass/P4P-evidence-raw.zip` | ZIP of the same nine extracts (members are byte-identical to the loose copies) |
| `P4P-evidence-review.zip` | `evidence_extracts_second_pass/P4P-evidence-review.zip` | Manifest and caption files for four report figures (fig04, fig05, fig09, sfig01) |
| `.codex_review_midyear/*` | `midyear_review_media/*` | Image media (`word/media/`, `docProps/`) left from an unzipped Word review file; no document text is present |
| `STAGE0_INVENTORY.md` | `../representation_study/STAGE0_INVENTORY.md` | Stage 0 read-only inventory for the network-representation study (2026-09-12) |

The evidence extracts are copies. The authoritative data are the result files
named in each extract's filename; verify against those, not these copies.
