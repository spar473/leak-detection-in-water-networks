# Figure-specific guide

This package follows `docs/FIGURE_GUIDE.md` and uses
`scripts/visual_reports/p4p_figure_style.py` for typography, palette, axes, and
exports.

| Figure | Analytical question | Evidence status | Essential qualification |
| --- | --- | --- | --- |
| 01 | How do method, magnitude, and noise interact, including 1%? | E3 candidate synthesis | 1% and all noise levels except 0.1 mm are exploratory |
| 02 | What does approximate Map reduction cost? | Paired candidate contrast | 95% paired case-bootstrap CI; not a network-transfer interval |
| 03 | Does nonlinear fidelity help a matched one-leak estimator? | Historical validation | Separate 45-node / 44-candidate experiment |
| 04 | What does returning a set buy and cost? | Historical locked test | Nearest signature; original v1 burden routes |
| 05 | What changes along the E5 exact-reduction ladder? | E5 retained evidence | Sequential runtime is observational; predictions are paired |
| 06 | What does moving from Top-1 to Top-3 add in both datasets? | Cross-study descriptive synthesis | Separate panels; 9 versus 44 candidates; no pooled level claim |
| 07 | How does Top-3 change the E3 magnitude/noise result? | E3 saved-rank synthesis | Top-3 is set coverage; 1% and non-0.1 mm noise are exploratory |

Recurring methods retain the same identity: navy circles for linear nearest
signature and coral squares for nonlinear one-sparse. A pale band and italic
tick mark the 1% exploratory magnitude, so evidence status does not depend on
colour.

Never pool absolute accuracy values across the selected-state E3/E4 study and
the historical 45-node studies. Figure 6 uses aligned but explicitly separate
panels so each curve is read within its own candidate universe and population;
it is descriptive coordination, not a replication or transfer test.

Figure 7 uses `exact_location_correct` and `top3_correct`, already retained in
every E3 case row. It does not rerun an estimator or reconstruct a ranking.
Top-1 is the selected point prediction; Top-3 means the true location occurs
anywhere in the first three ranked candidates.
