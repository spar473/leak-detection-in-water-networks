# Figure captions

### fig01_methodology

From sparse head changes to a ranked shortlist

Conceptual diagram of the implemented workflow. GIS informs network geometry; demands, sensors and observations are synthetic. The sensitivity matrix is a local linear approximation. Nonlinear hydraulic comparisons use the full forward model. A shortlist is a set of candidates and need not be a connected region. The solver head variable is a source-referenced head drop; an increase in that variable corresponds to lower absolute head.

### fig02_network_reduction

Two network reductions with different fidelity

Parent (770 nodes, 869 pipes), Exact (179 nodes, 259 equivalent links), and the separate approximate Map arm (45 nodes, 61 links) at common spatial scale. Exact is drawn using its contributing Parent pipe segments; other edges are schematic endpoint connections, not surveyed pipe alignments. Exact and Map both descend from Parent. Exact removes 76.8% of nodes. Across 336 controlled states the retained maximum head discrepancy is 2.602e-18 m, with no measured primary localisation cost in the retained closeout. Bars are median times for a matched 40-solve forward workload over three repetitions; Exact is 75.95× faster. This is a forward workload, separate from inverse-estimator trials and the later full linear pipeline. Map is faster but not hydraulically equivalent. GIS context and synthetic experimental roles do not establish field calibration.

### fig03_candidate_pool

Expanding the candidate search lowers exact recovery

Predeclared H1 comparison: inherited 9-site pool versus all 178 non-source nodes of Exact. Each pool always includes the true leak. Both estimators use 1,296 headline trials per pool: 9 selected truth sites × 3 selected demand states × 3 leak sizes (5/10/20% of demand) × 16 noise/repeat conditions. Endpoints use the retained seeded tie-breaking rule; displayed intervals are 95% hierarchical paired-bootstrap intervals on the P=178 minus P=9 contrast (2,000 resamples; state → case → noise/replicate). These intervals are not endpoint uncertainty bars or tie bounds. Full candidate search at selected truth sites is not network-wide accuracy.

### fig04_solver_effect

Changing the solver improves both tested networks

Amplitude-adjusted nearest-signature minus NNLS/BVLS on fresh 45- and 60-node networks, each with 12 sensors. (a) Change in within-two-hop success; (b) change in 90th-percentile graph-distance error. Positive values in (a) and negative values in (b) favour nearest-signature. Each main effect is the equal-weighted mean of paired contrasts across three primary placements; diagnostic D-optimal rows are excluded. Intervals are the retained 95% whole-state clustered bootstrap intervals (2,000 resamples). Each dataset retained 10 of 12 attempted locked-test states; failed states were recorded without replacement. Arm summaries contain 8,620 trials per arm for n45 and 10,740 for n60, including recorded abstentions. These are two controlled network studies, not universal solver superiority. Practical-effect verdicts remain subject to supervisor threshold ratification; the numerical estimates and intervals are independent of that ratification.

### fig05_shortlist_tradeoff

Larger shortlists improve coverage at higher search extent

Nearest-signature inversion on the historical 45-node network with 44 candidate locations and 12 sensors, locked-test partition only (42,840 retained trials across 11 usable locked-test states). The retained curve spans shortlist sizes 1–44; markers identify k=1 and the formally retained headline sizes k=5 and k=10. k=4 is not proposed as an operating recommendation. The horizontal measure is the total length of pipes incident to at least one shortlisted node, averaged over trials: it is a search-extent proxy, not measured crew travel, cost, a connected region, or a guaranteed field survey. No confidence interval is supplied for this retained curve, so none is invented. The source study records 41 hydraulic scenario failures across all partitions; these are retained in the source ledger and are not silently relabelled as scored trials. This is a separate study from the 178-candidate result; its rates must not be combined with that study's rates.

### fig06_hydraulic_validation

Independent hydraulic comparison under matched assumptions

Canonical historical n45/12 baseline: 45 nodal heads and 61 signed pipe flows. Identity lines denote agreement. Head is plotted as drop from the common source datum, not calibrated absolute pressure. Normalised mean head error is 0.146%: mean absolute disagreement divided by maximum absolute EPANET source-referenced head. Normalised flow L1 error is 0.0045%: summed absolute flow disagreement divided by summed absolute EPANET flow. All 61 active flow directions agree. The separate freshly constructed 12×44 sensitivity comparison has 0.201% relative Frobenius difference, but its historical saved-cache reproduction gate failed; do not describe that entire gate as passed. This validates matched steady-state demand-driven, zero-elevation Hazen–Williams equations and implementation, not field calibration or operational performance.

### fig07_distance_error

How far wrong are the point predictions?

Empirical cumulative distance-error distributions for P=178, using 1,296 headline trials per estimator (9 selected truth sites, 3 demand states, 5/10/20% leaks, all retained noise/repeat conditions). Distance is the stored length-weighted shortest path on the common Parent pipe network, not straight-line geographic separation or a count of reduced-network edges. The step at zero is exact-location recovery under the seeded tie rule. Failed or missing winners would remain in the denominator and beyond every finite threshold; none occurs in this retained subset. All tails are displayed. No confidence bands were recomputed: these are descriptive empirical distributions conditional on the selected sites and states.
