# Superseded completion-supplement readout

This directory is preserved as the second non-retuning completion-report
attempt. It adds every required main-figure facet, but visual inspection found
that exact numerical zeros stretched the solver-validity axes to approximately
`1e-308` and compressed the acceptance-relevant evidence.

It is therefore not the authoritative readout. The successor at
`../completion_supplement_v3/` uses the same frozen values and an explicitly
labelled `1e-18` display floor for the solver-validity panels. This display-only
change does not alter a diagnostic, acceptance decision, frozen selection, or
corrected test result.
