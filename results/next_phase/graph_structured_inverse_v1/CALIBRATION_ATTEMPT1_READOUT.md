# Phase 4 calibration attempt 1

The first calibration attempt stopped before writing a calibration grid or
selection file. The inherited metric helper was passed a full-node embedded
prediction and a restricted-space matrix, producing a dimension mismatch on the
first configuration.

The amendment embeds the restricted matrix columns into the identical full-node
space used for truth and predictions. It changes no matrix value, prediction,
metric definition, parameter grid, solver setting, case, threshold, or
denominator. The failed attempt is retained as implementation provenance.
