# Incomplete analysis packaging attempt

The statistical tables in this directory were generated from the frozen test
outputs, but the packaging run failed when Matplotlib attempted to initialise a
Tk interactive window in the headless execution environment. No scientific
setting, threshold, data row, or test output changed.

This directory is preserved as a failed packaging attempt. The authoritative
rerun uses the non-interactive Agg backend and writes to `../analysis_final/`.
