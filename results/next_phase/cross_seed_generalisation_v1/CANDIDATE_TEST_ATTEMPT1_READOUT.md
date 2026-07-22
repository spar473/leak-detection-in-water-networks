# Candidate test attempt 1

Candidate test attempt 1 stopped before writing either candidate result table.
The calibration-selection CSV was deliberately read with string preservation;
its numeric `rule_order` value therefore appeared as `"7.0"`, which the direct
integer parser rejected.

The parser was amended to convert through `float` before `int`. The frozen
selection file and hash, rule grid, targets, test rows, metrics, thresholds, and
denominators were not changed.
