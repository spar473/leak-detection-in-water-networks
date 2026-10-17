# P4P compact leak-localisation and L-Town time-series testing

This branch extends the small, runnable P4P baseline without adding dataset or
result-management infrastructure. It includes a compact in-code version of the
45-node Titahi Bay case so every extension can be exercised on the same network:

```text
in-memory water network
-> steady-state Hazen-Williams hydraulic solve
-> finite-difference leak-to-sensor sensitivity matrix
-> implicit-autodiff sensitivity verification
-> synthetic nonlinear leak residual
-> LASSO and Ridge estimates
-> exhaustive single-leak nonlinear inversion
-> point, distance, calibrated-set, and bootstrap uncertainty helpers
```

It intentionally contains no committed research datasets, retained results,
reports, notebooks, graph/ML refinements, or multiple-leak nonlinear search.
This branch adds a small WNTR/EPANET adapter while keeping the BattLeDIM files
external. See [BRANCH_SCOPE.md](BRANCH_SCOPE.md) for the exact boundary
and [docs/PROVENANCE.md](docs/PROVENANCE.md) for the source ledger.

## Quick start

Use CPython 3.12:

```bash
python -m venv .venv
python -m pip install --upgrade pip
python -m pip install -e ".[dev]"
python examples/run_baseline.py
python examples/run_titahi_bay.py
python -m pytest
python -m ruff check .
```

The baseline and Titahi Bay examples are deterministic, construct their networks
in memory, and write no files. `run_titahi_bay.py` runs finite differences, autodiff, LASSO, Ridge,
nonlinear inversion, distance scoring, held-out top-k calibration, the labelled
true-state oracle, and bootstrap uncertainty on 45 nodes and 12 sensors. Its
clean 132-case sweep separates leak-size-dependent linearisation error from the
later held-out sweep, which reports nonlinear robustness separately at three
leak magnitudes (0.018, 0.070, and 0.140 L/s) under 10% nodal demand-allocation
error and uniform pressure noise of +/-0.025 m. Total DMA demand and the supplied
sensor placement remain fixed. It evaluates
exact-node success separately from a declared 500 m network-distance local-area
target. A paired error-ablation keeps the 12 supplied sensors fixed and compares
clean data, measurement noise only, demand error only, and both errors together.

The same example also applies the mean-normalised first day of L-Town's public
residential pattern to the existing Titahi Bay demands. It localises one
persistent nodal leak at each of 24 hourly operating points, stacks all hours
into one common-node/common-magnitude fit, and reports the comparison under
clean and deterministic demand/measurement-error regimes.

The original demand vector remains the default for reproducibility. A separate
`build_titahi_bay_network(demand_case="population_scaled")` configuration
preserves its relative nodal allocation while scaling the residential total to
the 2023 Titahi Bay census population of 6,453 at 220 L/person/day: 16.43125 L/s.
This is a population-scaled synthetic demand case, not calibrated nodal demand.
It is available for subsequent experiment comparisons without changing the
previous results implicitly.

## L-Town hourly benchmark

Download the public [BattLeDIM dataset](https://doi.org/10.5281/zenodo.4017659)
into the ignored `data/ltown/` directory. Detection uses 2018 to fit a compact
Ridge normal model from AMR demands and tank level, calibrates lagged-residual
change alarms on 2018 only, and treats 2019 as held out:

```bash
python examples/run_ltown.py data/ltown
```

All-junction finite-difference localisation is explicit because it is
computationally expensive:

```bash
python examples/run_ltown.py data/ltown --localize --max-events 1 --jobs 8
```

Because BattLeDIM labels leaks by pipe, those labels are used only for
location-free detection scoring. Localisation instead injects a controlled
synthetic leak at one L-Town junction, ranks every junction, and measures
node-to-node distance along network links. Pass `--true-node` to select the
truth; otherwise the example deterministically chooses the middle non-sensor
junction in INP order. Nonlinear reranking is opt-in with
`--nonlinear-top-n`. The fixed-size candidate set remains uncalibrated until
independent nodal event rankings are passed to `calibrate_node_top_k`.

`--evaluate` reads 2019 leakage truth only after predictions are created.

## Additional passive and active tests

Two small, deterministic scripts select one follow-up test on the in-memory
Titahi Bay network and print JSON without writing results:

```bash
python examples/run_passive_test.py
python examples/run_active_test.py
python examples/run_active_test.py --true-node 30 --test-flow-lps 0.1
```

Both start with the supplied 12 sensors and score all 44 non-source nodes at
three fixed leak flows: 0.04, 0.08, and 0.12 L/s. They select the most similar
pair of fitted hypotheses among the three best-ranked nodes. Passive testing
adds the sensor with the largest predicted pair difference. Active testing
tries a known extra withdrawal at each non-source node and selects the largest
pair separation at the existing sensors, compared with repeating measurements
without intervention. The source supplies the additional withdrawal.

The final ranking combines both sets of measurements for the **same node and
magnitude**, retaining all original hypotheses. The active output includes a
paired repeat-only control with the same measurement count and noise draw.
JSON includes before/after rankings, numerical ties, distance to synthetic
truth, and the top five test locations. Scores are squared residuals divided
by the assumed noise variance; they are not leak probabilities.

The default node-27 case demonstrates a structural limit: the extra sensor
separates candidates that withdrawals cannot distinguish at the existing
sensors. The active script reports `repeat_only_no_predicted_gain` in that
case. The node-30 example selects an actual simulated withdrawal; increased
pair separation need not improve the noisy final ranking.

Options include `--true-node`, `--leak-lps`, `--noise-std-m`, and `--seed`;
active testing also accepts `--test-flow-lps` (zero gives a repeat-only check).
Defaults are 0.08 L/s leak flow, independent Gaussian noise with 0.001 m standard
deviation, seed 7, and 0.1 L/s test withdrawal. These are demonstration settings,
not measured sensor specifications. Off-grid truth, for example `--leak-lps 0.07`,
does not change the inference grid.

This first implementation assumes an exact hydraulic model, a persistent
fixed-flow leak, and access to all non-source nodes. The shortlist is heuristic
and uncalibrated; magnitude-grid and shortlist errors can impair selection.
It models successive steady states, not pressure-dependent leaks, physical
valve controls, or transients. Absolute service-pressure limits cannot be
checked with this relative-head model. These scripts simulate tests only.

For the larger paired evaluation, run `python examples/run_additional_test_sweep.py`.
It evaluates 12,320 trials (44 truth nodes, 20 replicates, three on-grid
magnitudes, two off-grid magnitudes, three noise levels, and 10% demand
allocation error) and prints method summaries plus node-cluster bootstrap
comparisons. The sweep uses the same inference and selection rules as the
single-case scripts and writes no output files.

To separate localisation score from additional-sensor placement, run
`python examples/run_passive_method_comparison.py`. Its exact-model, 1 mm-noise
comparison crosses the fixed supplied sensors, a Cholewa-style sensor placed at
the current top-ranked node, and the existing pair-separation sensor with three
scores: catalogue squared residual, its ranking-equivalent RMSE transform, and
Casillas-style cosine similarity to fixed 0.08 L/s pressure signatures. It does
not implement the Casillas sensor-placement optimiser. The Cholewa method is
adapted to one steady-state reading rather than reproducing its time-series
experiment.

For a focused low-flow comparison at one explicitly selected node on the
population-scaled demand case, run
`python examples/run_low_flow_passive_comparison.py --true-node 10`. It fixes the
leak at 0.005 L/s and the Gaussian pressure-noise standard deviation at
`0.025 / sqrt(3) = 0.0144338 m`, the variance-equivalent translation of the
cited uniform `[-0.025, 0.025] m` simulation error. At one true node it compares
1,000 paired noise replicates for: (a) an uninstrumented node that maximises the
predicted difference between the closest pair in the initial top-three, and
(b) the exact initial top-ranked candidate node. The latter can duplicate an
existing sensor and is then treated as an independent co-located reading.
Localisation summaries are printed both unconditionally and only for replicates
passing the pre-placement 12-sensor, 1% false-alarm detection gate. The known
leak magnitude deliberately isolates location discrimination; this remains an
exact-model, single-node synthetic test rather than field evidence.

The network-wide sensor-count question is tested with
`python examples/run_network_sensor_budget.py`. It gives every one of the 44
non-source nodes equal weight, uses 100 paired noise replicates per truth node,
and sequentially adds up to all 32 currently uninstrumented candidate nodes.
After every addition it redesigns from the current ranking and reports exact,
top-three, within-500 m, and network-distance performance. Temporary sensors
cannot duplicate a permanent or previously added sensor. The default definition
of good localisation is at least 80% top-three inclusion and 80% within 500 m,
reported both as a pooled target and as coverage across individual truth nodes.
The original 12-sensor detection gate is reported separately because sensors
chosen after an alarm cannot improve whether that initial alarm occurred.
Use `python examples/run_noise_free_sensor_budget.py` for the corresponding
deterministic structural control with zero measurement noise. Head differences
below `1e-7 m` are treated as hydraulically indistinguishable rather than being
amplified by division by zero.

To search leak magnitude while holding the adaptive temporary-sensor budget at
five, run `python examples/run_sensor_budget_leak_threshold.py`. The ascending
grid keeps noise fixed, crosses all 44 truth nodes with paired replicates, and
reports both the pooled 80% localisation threshold and the stricter magnitude
where at least 80% of individual nodes each meet both targets. These are tested
grid thresholds, not interpolated field limits. An 80% fractional exact-node
reference threshold is reported separately.

To distinguish declaring a leak from forcing a best localisation, run
`python examples/run_detection_limit.py`. It starts at 0.20 L/s and works down
to 0.001 L/s. For each magnitude and all 44 nodes, it computes ideal Gaussian
detection power for the supplied 12 sensors at a 1% false-alarm threshold. The
known no-leak baseline, nominal nodal demands, and exact hydraulic model make
this an optimistic synthetic detection limit, not a field detection threshold.

To test traditional candidate search with leak magnitude hidden from the
locator, run `python examples/run_traditional_search.py --summary-only`. On the
population-scaled network it fits a continuous bounded magnitude independently
at every node for the exhaustive reference. A classical best-first variant
orders nodes using a cheap fitted linearised residual, then applies the same
nonlinear fit to only the first five candidates by default. It reports exact
location, top-three inclusion, agreement with exhaustive search, and search
effort across every non-source truth node. The finite best-first budget has no
global-optimality guarantee; truth is used only after inference for scoring.

For the first active-search extension, run
`python examples/run_active_binary_search.py --true-node 10`. It fits unknown
magnitude before and after a known controlled withdrawal, exhaustively checks
all feasible withdrawal nodes, and chooses the action whose predicted shortlist
signatures admit the strongest balanced binary partition. Final localisation
uses both hydraulic states and retains all 44 candidates. A paired repeat-only
control uses the same follow-up noise so improvement from another measurement
is not attributed automatically to the intervention. This is a Farghadan-style
synthetic controlled-withdrawal experiment, not a reproduction of that study.
Use `python examples/run_active_binary_search.py --all-nodes --summary-only`
for the paired active-versus-repeat pass across all 44 possible truth nodes;
no passive result is included.

For the direct blind follow-up comparison, run:

```bash
python examples/run_paired_followup_validation.py --n-jobs 8 --summary-only
```

It runs passive and active policies on identical hidden leak cases, initial
noise, and persistent demand error. The passive arm compares a selected
temporary sensor with a random temporary sensor using one new reading each.
The active arm compares a selected controlled withdrawal with a random feasible
withdrawal and repeat-only sensing using 12 follow-up readings each. Leak
magnitude is fitted continuously and is hidden from every design rule.

The default headline grid is defined as 1%, 2%, and 3% of the population-scaled
16.43125 L/s nominal DMA demand: 0.1643125, 0.328625, and 0.4929375 L/s. The
continuous locator permits magnitudes up to 4% of nominal demand. The earlier
0.003--0.0075 L/s values belong to the separately labelled low-flow and
detection-limit stress tests; they are not used as the default method comparison.

The output keeps the cross-method resource distinction explicit. One temporary
sensor and one withdrawal each count as one field action, but they do not have
the same measurement budget: the sensor arm adds one pressure value and the
withdrawal arm rereads all 12 fixed sensors. Their direct comparison is labelled
as field-action-matched but not measurement-matched. Paired exact-node gains
include node-cluster bootstrap intervals, and failures of a simulated hydraulic
action count as unsuccessful trials.

To ask how many follow-ups are needed rather than stopping after one, run:

```bash
python examples/run_followup_budget_validation.py --max-actions 5 --n-jobs 8
```

It reports curves after zero through five selected passive sensors and selected
active withdrawals, alongside sequential random controls and repeat-only
measurements. The tested requirement is at least 80% top-three localisation and
80% within 500 m. Counts are field-action budgets, not measurement-matched
budgets: each sensor adds one pressure value, whereas each withdrawal or repeat
round adds 12 pressure values.

For a fixed physical passive budget matching the mobile-sensor idea more
closely, run `python examples/run_mobile_sensor_validation.py --n-jobs 8`. It
keeps the supplied 12 sensors fixed, repeatedly places the same thirteenth
sensor nearest the current top-ranked candidate, rereads the fixed sensors, and
retains all historical readings. Random-mobile and fixed-sensor repeat-only
controls use the same follow-up noise rounds.

To isolate the effect of localisation method from the active experiment, run:

```bash
python examples/run_bayesian_withdrawal_test.py --all-nodes --n-jobs 8
```

It gives an exhaustive least-squares locator and a finite-grid Bayesian locator
the same selected withdrawal and exactly the same noisy observations. The
Bayesian locator assigns uniform prior mass to every candidate node and to a
declared non-zero leak-magnitude grid, then marginalises magnitude rather than
choosing only its best-fitting value. This first comparison models independent
Gaussian measurement noise only: demands and pipe parameters remain exact in
the likelihood, the action still comes from the existing least-squares
shortlist, and the output is not a reproduction of a literature classifier.

For the matched five-arm Bayesian follow-up comparison, run:

```bash
python examples/run_bayesian_followup_validation.py --all-nodes --n-jobs 8
```

Every arm uses the same pressure-dependent emitter truth, initial 12-sensor
observation, and paired fixed-sensor noise. It compares repeat-only, 12 fixed
sensors plus one mobile sensor at the current top candidate, selected withdrawal,
selected inlet-pressure change, and an exhaustive selected pressure-plus-
withdrawal combination. Repeat and the single active arms collect 12 follow-up
values, the passive arm collects 13, and the combined arm requires two field
actions. The pressure heads, zero elevations, feasible action set, and controls
remain synthetic. Emitter coefficients are calibrated separately by candidate
node so the discrete prior represents the same normal-state leak-flow grid at
every location.

## Package map

| Path | Purpose |
| --- | --- |
| `src/p4p/forward/` | Network validation, hydraulics, solver, measurements, and sensitivities |
| `src/p4p/inverse/` | Shared solver interface, LASSO, and Ridge |
| `src/p4p/inverse/nonlinear.py` | Exhaustive nonlinear single-leak inversion and bootstrap |
| `src/p4p/evaluation.py` | Point/set estimates, node distance, and set calibration |
| `src/p4p/baseline.py` | Deterministic end-to-end demonstration |
| `src/p4p/additional_testing.py` | One-step temporary-sensor and withdrawal selection |
| `src/p4p/paired_followup_validation.py` | Runs blind paired passive, repeat-only, random, and active follow-up controls |
| `src/p4p/inverse/bayesian.py` | Finite-grid Bayesian single-leak probabilities under a declared Gaussian-noise likelihood |
| `src/p4p/bayesian_active_validation.py` | Gives Bayesian and least-squares locators identical withdrawal-test evidence |
| `src/p4p/bayesian_followup_validation.py` | Compares repeat, mobile-sensor, withdrawal, pressure, and combined Bayesian follow-ups |
| `src/p4p/titahi_bay.py` | Compact 45-node Titahi Bay integration experiment |
| `src/p4p/ltown.py` | External BattLeDIM loading and WNTR hydraulic snapshots |
| `src/p4p/timeseries.py` | Hourly baseline, detection, nodal localisation, and uncertainty |
| `examples/run_baseline.py` | Thin executable entry point |
| `examples/run_passive_test.py`, `examples/run_active_test.py` | Print synthetic additional-test results |
| `examples/run_passive_method_comparison.py` | Crosses two passive placement rules with residual and cosine localisation |
| `examples/run_low_flow_passive_comparison.py` | Compares two adaptive one-sensor rules at a fixed 0.005 L/s population-scaled case |
| `examples/run_network_sensor_budget.py` | Builds an all-44-node sequential temporary-sensor budget curve |
| `examples/run_noise_free_sensor_budget.py` | Runs the matching all-node zero-noise structural control |
| `examples/run_sensor_budget_leak_threshold.py` | Searches leak magnitude at a fixed adaptive sensor budget |
| `examples/run_detection_limit.py` | Sweeps ideal no-leak rejection power from large leaks downward |
| `examples/run_traditional_search.py` | Compares exhaustive unknown-magnitude localisation with a classical best-first candidate queue |
| `examples/run_active_binary_search.py` | Runs unknown-magnitude active localisation with exhaustive withdrawal and balanced-partition search |
| `examples/run_paired_followup_validation.py` | Compares passive and active follow-ups on identical hidden synthetic cases |
| `examples/run_followup_budget_validation.py` | Builds zero-to-five passive-sensor and active-withdrawal budget curves |
| `examples/run_mobile_sensor_validation.py` | Tests 12 fixed sensors plus one repeatedly relocated sensor |
| `examples/run_bayesian_withdrawal_test.py` | Compares Bayesian and least-squares ranking on matched active and repeat evidence |
| `examples/run_bayesian_followup_validation.py` | Runs the matched five-arm Bayesian follow-up comparison |
| `examples/run_titahi_bay.py` | Prints all Titahi Bay results as JSON |
| `examples/run_ltown.py` | Runs held-out L-Town detection and optional localisation |
| `tests/` | Focused equation, solver, inverse, and pipeline checks |

## Important interpretation limits

- The physics are steady-state, demand-driven Hazen-Williams with one fixed
  source/reference head. The returned heads are relative to that zero datum.
- The population-scaled Titahi Bay case changes only the demand total. It does
  not resolve the simplified topology, common temporal multiplier, pressure-zone
  boundaries, or synthetic spatial demand allocation.
- Pumps, valves, tanks, controls, transients, pressure-dependent demand,
  elevations/reservoir pressure, and multiple fixed-head sources are absent.
- Sensitivities may be evaluated by finite differences or implicit autodiff at
  an explicit operating point.
- The source/reference column is excluded from inverse candidates.
- LASSO and Ridge are underdetermined baselines; a low residual does not prove
  unique or correct localisation.
- Nonlinear inversion assumes exactly one unknown leak and does not remove
  ambiguity caused by limited sensors.
- A true-state operating point is an explicitly labelled oracle diagnostic.
- Bootstrap candidate sets are not coverage guarantees; held-out rank
  calibration is required for a calibrated top-k set.
- `non_negative=True` performs post-hoc clipping after an unconstrained fit. It
  is not a genuinely constrained non-negative solve.
- LASSO and Ridge use different scaling/selection conventions. The included
  example is a smoke test, not a fair algorithm benchmark.

The Titahi Bay topology and pipe attributes provide realistic GIS context, but
the demands, sensors, leak events, noise, and model error are synthetic. This is
not field validation, leak probability estimation, SCADA integration, or an
operational detector.

L-Town is a virtual benchmark. Its SCADA-like measurements and deliberately
imperfect nominal model support reproducible testing, not Titahi Bay field
validation.

The L-Town localisation is a controlled nodal test using the real network,
hourly operating inputs, and 33 pressure-sensor placements. It is not a
localisation evaluation against BattLeDIM's pipe-labelled truth.
For the deterministic default case (`n389`, 20 m³/h), all-node linear finite
differences ranked the true node second, selected adjacent `n346` at 41.99 m,
and estimated 16.18 m³/h. Nonlinear reranking of that independently selected
top-10 recovered exact node `n389` and 19.99996 m³/h. The top-10 set contained
the truth but remains uncalibrated from this single event.
On the frozen 2019 detector test, 18 of 19 new leak events were matched, but 50
additional alarms yielded precision 0.265, recall 0.947, F1 0.414, and median
detection delay 66 hours. This detector is therefore a tested baseline, not a
reliable operational alarm system.
