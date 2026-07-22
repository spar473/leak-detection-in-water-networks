# Freeze amendment 3: derived-view unrestricted rank

After expanded Gate 1 version 3 passed and the two-leak calibration completed,
the derived one-leak calibration exposed 43 invalid unrestricted Ridge solves
among 461,760 attempts. Every failure was at `lambda = 0` in noisy candidate
space: 31 failed production stationarity and 12 failed both production and
reference stationarity. The worst production and reference normalised
stationarity values were `2.621261603917175e-06` and
`1.1281326247669138e-05`. No corrected test file was read.

A calibration-only numerical-rank sweep, followed by a complete audit of all
unrestricted calibration cases in both views, froze `cond=1e-10` for the
common-scaled pivoted-QR production solve and divide-and-conquer-SVD reference.
Across 62,400 cases this gave:

- validity failures: zero;
- production normalised stationarity maximum: `3.9132777217634206e-09`;
- reference normalised stationarity maximum: `1.5227180468514306e-09`;
- protocol objective-gap maximum: `1.1213947156409382e-23`;
- problem-scaled objective-gap maximum: `8.563040791488278e-09`;
- production/reference rank disagreements: zero.

Gate 1 is expanded to include both views. Calibration now writes a separate
validity record and refuses to freeze selections if any solve is invalid. This
amendment changes no inverse objective, bounded solver, parameter grid,
diagnostic threshold, performance threshold, or selection rule.
