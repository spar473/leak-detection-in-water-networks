# Conference figure series — conference_series_complete

Twenty-seven presentation figures covering all 20 slides.
Each PNG uses an exact white slide canvas at 300 dpi; PDFs are vector.
Slide titles are intentionally omitted so the figures sit cleanly beneath deck headings.

## Provenance

- Figures 1–11, 16, 17, 19, and 24 are based on retained repository evidence.
- Figures 12 and 27 use the retained public PCC/Wellington Water GIS extract.
  Figure 12 adds street-map context; Figure 27 is the separate full asset-network view.
  Both are indicative public asset layouts, not operationally calibrated hydraulic models.
- Figures 13–15, 18, and 26 are conceptual or definition diagrams.
- Figures 20–23 and 25 use values transcribed from the supplied presentation script.
  Reconcile these values with a retained machine-readable export before external publication.

Except for Figures 12 and 27's public-GIS asset layouts, the evidence is synthetic, map-backed, or matched-equation.
No figure is field validation or an operational hydraulic model.
Exact plotted values, input hashes, qualifications, and the slide mapping are in
`figure_manifest.json`.

## Slide coverage

- Slide 1: Leak localisation in water networks — `fig_12_actual_map_network`
- Slide 2: Why this problem matters — `fig_13_buried_access`
- Slide 3: Scope — `fig_14_scope_boundary`
- Slide 4: Public network and research reduction — `fig_27_full_network`, `fig_01_network`
- Slide 5: General methodology — `fig_15_methodology_flow`
- Slide 6: Forward solver — `fig_16_forward_solver`
- Slide 7: EPANET parity — `fig_04_epanet_parity`
- Slide 8: Inverse problem — `fig_17_inverse_problem`
- Slide 9: Localisation metrics — `fig_18_localisation_metrics`
- Slide 10: Identifiability — `fig_05_near_twin_signatures`, `fig_08_pca_signature_collapse`, `fig_09_singular_value_spectrum`
- Slide 11: Asset-informed prior — `fig_19_asset_prior`
- Slide 12: Asset-prior performance — `fig_20_asset_prior_performance`
- Slide 13: Candidate refinement — `fig_06_refinement_ceiling`
- Slide 14: Unknown leak count — `fig_21_unknown_count`
- Slide 15: Adaptive shortlist — `fig_22_adaptive_shortlist`
- Slide 16: Inspection zones — `fig_23_inspection_zones`
- Slide 17: Numerical stability — `fig_10_solver_convergence`, `fig_24_pipeline_completion`
- Slide 18: Robustness — `fig_25_robustness`
- Slide 19: Practicality and limits — `fig_26_evidence_boundary`
- Slide 20: Closing message — `fig_26_evidence_boundary`, `fig_12_actual_map_network`

## Editing

Run the shared foundation cells and Setup once, edit the relevant figure cell,
then rerun this finalisation cell. Existing conference-series folders are preserved.
