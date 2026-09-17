# E1-E5 cross-study figure candidates

This fresh package updates the recent E1-E5 figure story without changing any
retained result package. Every plotted value is read from saved CSV evidence;
no hydraulic simulation, inversion, or locked test is rerun.

## Contents

- `fig01_accuracy_with_1pct`: the packed-network accuracy figure expanded with
  the saved 1% cases. The 1% group is banded and labelled exploratory.
- `fig02_representation_penalty`: paired E4 Map-minus-E3 Exact accuracy
  contrasts, with retained 5%, 10%, and 20% magnitudes and 95% paired
  case-bootstrap intervals.
- `fig03_model_fidelity_validation`: the separate 45-node validation result for
  matched linear nearest-signature and nonlinear one-sparse estimators.
- `fig04_point_set_tradeoff`: nearest-signature point-to-set coverage and
  field-survey burden on the historical locked test.
- `fig05_e5_speed_accuracy`: E5 exact-reduction runtime and prediction
  invariance across six network rungs.
- `fig06_cross_dataset_point_set`: faceted Top-1 versus Top-3 coverage for the
  E3 packed-network study and the historical n45 locked test. The panels
  preserve their different candidate universes and are not pooled.
- `fig07_packed_topk_by_noise`: the Figure-1-style E3 magnitude/noise grid
  expanded from point accuracy (Top-1) to a three-location candidate set
  (Top-3), for both linear and nonlinear estimators.

Discussion exports are PDF plus 180-dpi PNG. Paper exports are PDF, editable
SVG, and 350-dpi PNG. Figure-specific source tables and manifests sit beside
the exports.

## Interpretation boundary

The E3/E4 selected-state experiment and the historical 45-node workstreams use
different networks, candidate universes, state populations, and denominators.
They are coordinated here as separate evidence panels, not pooled or treated as
numeric replications. Synthetic controlled-network evidence does not establish
field-calibrated performance.

This is a mixed-provenance synthesis rather than a wholesale new experimental
run. Figures 1, 2, 6, and 7 derive from saved E3/E4 rows; Figure 5 uses the
September 16 E5 retained-noise-bank rerun; Figures 3 and 4 restyle historical
45-node evidence. Figure 1 adds saved 1% rows to the earlier packed-network
comparison, but its retained 5%, 10%, and 20% cells are unchanged.

Regenerate with:

```powershell
python scripts/visual_reports/create_e1_e5_cross_study_figures.py
```

Use `--overwrite` only for deliberate revision of this candidate package.
