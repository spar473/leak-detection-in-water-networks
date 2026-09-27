# Stored-score wrap-up, 2026-09-26

Everything here is **post-hoc descriptive**. No inference was run.

`analysis_plan.json` fixed the approved rules before calculation; its hash is in `manifest.json`.
`acceptance.json` and `chain_validation.csv` retain the approved endpoint and chain-sampling gates.
`raw_*.csv.gz` contains every trial, P or Z, metric and tie endpoint. `curves.csv` and `per_site_curves.csv` contain averaged curves; `shortlist_curve.csv`, `distance_ecdf.csv` and `distance_thresholds.csv` provide A3/A4.
`partition_assignments.csv`, `partition_linkage.csv` and `partition_sizes.csv` preserve the fixed average-linkage zones.
`site_map.csv` uses matched 54-trial denominators at all 45 sites. `tie_order_audit.csv` and `tie_audit_scope.json` identify changed retained rank-based numbers and the endpoint convention.
`caption_audit.json` records the retained chain-band labelling review. Figures are generated solely from these files.

CIs: 95% hierarchical percentile bootstrap, 2,000 draws, seed 20260802, state → case → (sigma, replicate). Chain p5–p95 ranges are chain percentiles, not confidence intervals. Only three state clusters. Raw 1% magnitude rows are exploratory; headline curves use 5/10/20%. Analytic bold lines use the optimistic tie endpoint; both endpoint means and CIs are retained. Nearest zones are centred on truth and constitute a hard case, not an operational estimator. Runtime is not citable.

Run: `python scripts/representation_study/candidate_density/wrapup_density.py --out <new-directory>`. Use system Python and the repository's documented PYTHONPATH. Existing packages are never overwritten.
