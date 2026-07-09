# Titahi Bay Public Source Review Notes

This note records the actionable conclusions from the external deep-research report
`deep-research-report(1).md` supplied on 2026-06-09. The report reviewed the public
PCC/Wellington Water `PCC_3_Waters_Underground_Services` MapServer, the project
GIS extract, and public Porirua/Wellington Water context.

## Scope Decision

- Keep `PCC_PWRS261` Gloaming Hill as the default source node for the current
  single-source Titahi Bay / Gloaming Hill research graph.
- Treat `PCC_PWRS263` Tuna Terrace / Pikarere as a separate pressure-zone
  scenario or a later multi-boundary extension. It should not silently replace
  Gloaming Hill in the current single-source graph.
- Public sources verified the asset service and reservoir/tank layer schema, but
  no public DMA boundary polygon was found in the reviewed material. The exact
  Gloaming/Tuna feature values therefore come from the project-captured extract
  of the official public service.

## Graph Reduction Rules

- Preserve the selected reservoir boundary, downstream trunk/distribution paths,
  major intersections, and nodes where diameter, material, age class, or elevation
  changes meaningfully.
- Collapse only redundant interior degree-two chains within the same pressure-zone
  context.
- Keep valves/fittings as interface context only when the model explicitly treats
  them as boundaries. Do not infer live valve state, PRV settings, or SCADA
  behavior from static public asset markers.

## Sensors

- Describe sensors as hypothetical topology-aware pressure logger placements, not
  real deployed sensors.
- Twelve sensors across a 45-node graph is plausible for a dense research pilot
  and inverse-identifiability testing.
- Six to eight sensors is a more conservative sparse-deployment comparison range.

## Leak Rates

The current 45-node graph demand is about 0.7 L/s, so leak rates that are modest
in a citywide model can be too large for this reduced local model.

- Slow leak class: 0.002-0.01 L/s.
- Moderate leak class: 0.01-0.03 L/s.
- Burst-like stress class: 0.03-0.08 L/s.
- Values above 0.1 L/s should be treated as burst stress tests, not normal
  training data for the linearized inverse model.

The map-backed generator now exposes these assumptions through
`--candidate-leak-rate-min-lps`, `--candidate-leak-rate-median-lps`, and
`--candidate-leak-rate-max-lps`.

## Data Hygiene

- Keep public-source verified and engineering-imputed attributes distinguishable
  in generated metadata.
- Derived research CSVs should omit SCADA-like identifiers, exact address/location
  text, and free-text notes because they add little to leak-localization research.
- Raw public GIS snapshots, when retained, are provenance artifacts only and
  should not be described as an operational model or a live control dataset.
